"""Structured, tamper-evident per-task action log with bound approvals and privacy redaction.

Every step of a task is written as a hash-chained JSONL entry so a user or auditor can inspect
what was planned, what approval was bound to each action, what read-back verified, and whether
any entry was edited, reordered, or deleted after the fact. All free-text fields are scrubbed
through privacy.clean() before hashing or hitting disk.
"""
import hashlib
import hmac
import json
import threading
import time
from pathlib import Path

import privacy

GENESIS_HASH = "0" * 64
VALID_KINDS = frozenset({
    "plan",
    "approval_req",
    "approval_dec",
    "action",
    "readback",
    "done",
    "fail",
    "stop",
})
REQUIRED_FIELDS = frozenset({
    "seq",
    "ts",
    "elapsed_ms",
    "kind",
    "tool",
    "target",
    "approval_hash",
    "verified",
    "outcome",
    "prev_hash",
    "entry_hash",
})


class ApprovalBindingError(ValueError):
    """Raised when an action's approval token is missing, mismatched, denied, or replayed."""


def _clean_text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return str(privacy.clean(value))
    return str(privacy.clean(json.dumps(value, sort_keys=True, ensure_ascii=False)))


def _normalize_amount(amount):
    if amount is None:
        return None
    if isinstance(amount, bool):
        raise ValueError("amount cannot be a boolean")
    if isinstance(amount, (int, float)):
        return f"{float(amount):.6f}"
    return _clean_text(str(amount)).strip()


def approval_digest(task_id, tool, target, amount=None):
    """Deterministic SHA-256 token binding an approval to one exact (task_id, tool, target, amount)."""
    payload = {
        "task_id": _clean_text(task_id).strip(),
        "tool": _clean_text(tool).strip(),
        "target": _clean_text(target).strip(),
        "amount": _normalize_amount(amount),
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def compute_entry_hash(entry):
    """Compute the canonical SHA-256 hex digest of an entry excluding its entry_hash field."""
    body = {k: v for k, v in entry.items() if k != "entry_hash"}
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def verify_chain(entries_or_path, expected_head=None):
    """Verify SHA-256 hash chain integrity from entry 0 to N.

    Accepts a TaskActionLog, a file path (str/Path) to a JSONL file, or a sequence of entry dicts.
    Returns (ok: bool, error_detail: str). Fails closed on any edit, deletion, or reordering.
    """
    entries = []
    if isinstance(entries_or_path, TaskActionLog):
        entries = list(entries_or_path.entries)
    elif isinstance(entries_or_path, (str, Path)):
        path = Path(entries_or_path)
        try:
            raw_text = path.read_text("utf-8")
        except OSError as exc:
            return False, f"cannot read action log {path}: {exc}"
        for line_no, raw_line in enumerate(raw_text.splitlines(), 1):
            if not raw_line.strip():
                return False, f"line {line_no}: unexpected blank line in JSONL log"
            try:
                parsed = json.loads(raw_line)
            except ValueError as exc:
                return False, f"line {line_no}: malformed JSON ({exc})"
            if not isinstance(parsed, dict):
                return False, f"line {line_no}: entry is not a JSON object"
            entries.append(parsed)
    elif isinstance(entries_or_path, (list, tuple)):
        for idx, item in enumerate(entries_or_path):
            if isinstance(item, str):
                try:
                    item = json.loads(item)
                except ValueError as exc:
                    return False, f"entry {idx}: malformed JSON ({exc})"
            if not isinstance(item, dict):
                return False, f"entry {idx}: entry is not a dict"
            entries.append(item)
    else:
        return False, f"unsupported log source type: {type(entries_or_path).__name__}"

    prev_hash = GENESIS_HASH
    prev_elapsed = -1.0
    first_task_id = None

    for idx, entry in enumerate(entries):
        missing = sorted(REQUIRED_FIELDS - set(entry.keys()))
        if missing:
            return False, f"entry {idx}: missing required fields: {', '.join(missing)}"

        seq = entry["seq"]
        if type(seq) is not int or seq != idx:
            return False, f"entry {idx}: sequence mismatch (expected {idx}, got {seq!r})"

        kind = entry["kind"]
        if kind not in VALID_KINDS:
            return False, f"entry {idx}: invalid kind {kind!r}"

        elapsed = entry["elapsed_ms"]
        if not isinstance(elapsed, (int, float)) or isinstance(elapsed, bool) or elapsed < 0:
            return False, f"entry {idx}: invalid elapsed_ms {elapsed!r}"
        if elapsed + 1e-6 < prev_elapsed:
            return False, f"entry {idx}: non-monotonic elapsed_ms ({elapsed} < {prev_elapsed})"

        if "task_id" in entry:
            if first_task_id is None:
                first_task_id = entry["task_id"]
            elif entry["task_id"] != first_task_id:
                return False, f"entry {idx}: task_id mismatch ({entry['task_id']!r} != {first_task_id!r})"

        got_prev = entry["prev_hash"]
        if not isinstance(got_prev, str) or not hmac.compare_digest(got_prev, prev_hash):
            return False, f"entry {idx}: prev_hash mismatch (expected {prev_hash[:12]}..., got {str(got_prev)[:12]}...)"

        got_hash = entry["entry_hash"]
        expected_hash = compute_entry_hash(entry)
        if not isinstance(got_hash, str) or not hmac.compare_digest(got_hash, expected_hash):
            return False, f"entry {idx}: entry_hash mismatch (tampered entry)"

        prev_hash = expected_hash
        prev_elapsed = float(elapsed)

    if expected_head is not None and not hmac.compare_digest(prev_hash, str(expected_head)):
        return False, f"head_hash mismatch (expected {str(expected_head)[:12]}..., got {prev_hash[:12]}...)"

    return True, ""


class TaskActionLog:
    """Per-task hash-chained JSONL action log with deterministic single-use approval binding."""

    def __init__(self, task_id, path=None):
        self.task_id = _clean_text(task_id).strip() or "task"
        self.path = Path(path) if path is not None else None
        self._lock = threading.RLock()
        self._t0 = time.perf_counter()
        self._last_elapsed = 0.0
        self._entries = []
        self._head_hash = GENESIS_HASH
        # Approval tracking: deterministic token -> remaining single-use credits; implicit direct binds, consumed & denied sets.
        self._approval_credits = {}
        self._implicit_binds = set()
        self._consumed_approvals = set()
        self._denied_approvals = set()
        if self.path is not None:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text("", encoding="utf-8")

    @property
    def entries(self):
        with self._lock:
            return [dict(e) for e in self._entries]

    @property
    def head_hash(self):
        with self._lock:
            return self._head_hash

    def bind_approval(self, tool, target, amount=None):
        """Return a deterministic SHA-256 approval token bound to (task_id, tool, target, amount)."""
        token = approval_digest(self.task_id, tool, target, amount)
        with self._lock:
            if token not in self._consumed_approvals and token not in self._denied_approvals and token not in self._approval_credits:
                self._approval_credits[token] = 1
                self._implicit_binds.add(token)
        return token

    def record(self, kind, tool="", target="", *, approval_hash="", verified=None, outcome=""):
        """Append one privacy-scrubbed, hash-chained entry to memory and (if set) JSONL on disk."""
        if kind not in VALID_KINDS:
            raise ValueError(f"invalid action log kind: {kind!r}")
        if verified is not None and not isinstance(verified, bool):
            raise ValueError(f"verified must be bool or None, got {type(verified).__name__}")
        with self._lock:
            now_elapsed = round((time.perf_counter() - self._t0) * 1000.0, 3)
            elapsed_ms = max(self._last_elapsed, now_elapsed)
            self._last_elapsed = elapsed_ms
            entry = {
                "task_id": self.task_id,
                "seq": len(self._entries),
                "ts": round(time.time(), 6),
                "elapsed_ms": elapsed_ms,
                "kind": kind,
                "tool": _clean_text(tool),
                "target": _clean_text(target),
                "approval_hash": str(approval_hash or ""),
                "verified": verified,
                "outcome": _clean_text(outcome),
                "prev_hash": self._head_hash,
            }
            entry["entry_hash"] = compute_entry_hash(entry)
            self._entries.append(entry)
            self._head_hash = entry["entry_hash"]
            if self.path is not None:
                line = json.dumps(entry, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                with self.path.open("a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
            return dict(entry)

    def record_plan(self, target="", outcome="planned", tool="planner"):
        return self.record("plan", tool=tool, target=target, outcome=outcome)

    def record_approval_req(self, tool, target, amount=None, outcome="requested"):
        """Log an approval request without granting execution credit (fail-closed until decided)."""
        token = approval_digest(self.task_id, tool, target, amount)
        with self._lock:
            self._approval_credits.setdefault(token, 0)
        entry = self.record("approval_req", tool=tool, target=target, approval_hash=token, outcome=outcome)
        return entry, token

    def record_approval_dec(self, tool, target, approved, amount=None, how="", outcome=None):
        if not isinstance(approved, bool):
            raise ValueError("approved must be a boolean")
        token = approval_digest(self.task_id, tool, target, amount)
        with self._lock:
            if approved:
                self._denied_approvals.discard(token)
                if token in self._implicit_binds:
                    self._implicit_binds.discard(token)
                    self._approval_credits[token] = max(self._approval_credits.get(token, 0), 1)
                else:
                    self._approval_credits[token] = self._approval_credits.get(token, 0) + 1
            else:
                self._implicit_binds.discard(token)
                self._approval_credits[token] = 0
                self._denied_approvals.add(token)
        label = outcome if outcome is not None else (f"approved:{how}" if (approved and how) else "approved" if approved else f"denied:{how}" if how else "denied")
        return self.record("approval_dec", tool=tool, target=target, approval_hash=token, verified=approved, outcome=label)

    def record_action(self, tool, target, *, amount=None, approval_token=None, require_approval=False, verified=None, outcome="executed"):
        """Record an executed tool call, verifying any bound approval token (fail-closed)."""
        expected = approval_digest(self.task_id, tool, target, amount)
        bound_hash = ""
        if approval_token is not None or require_approval:
            if not approval_token or not isinstance(approval_token, str):
                raise ApprovalBindingError("missing required approval token")
            if not hmac.compare_digest(approval_token, expected):
                raise ApprovalBindingError("approval token does not match executed (tool, target, amount)")
            with self._lock:
                if approval_token in self._denied_approvals:
                    raise ApprovalBindingError("approval token was explicitly denied")
                credits = self._approval_credits.get(approval_token, 0)
                if approval_token in self._consumed_approvals and credits <= 0:
                    raise ApprovalBindingError("approval token was already consumed (replay rejected)")
                if credits <= 0:
                    raise ApprovalBindingError("approval token was not granted for this call")
                self._implicit_binds.discard(approval_token)
                self._approval_credits[approval_token] = credits - 1
                self._consumed_approvals.add(approval_token)
            bound_hash = approval_token
        return self.record("action", tool=tool, target=target, approval_hash=bound_hash, verified=verified, outcome=outcome)

    def record_readback(self, tool, target, verified, outcome=""):
        return self.record("readback", tool=tool, target=target, verified=bool(verified), outcome=outcome)

    def record_done(self, outcome="done", verified=True, target="", tool="pilot"):
        return self.record("done", tool=tool, target=target, verified=bool(verified), outcome=outcome)

    def record_fail(self, outcome="failed", target="", tool="pilot", verified=False):
        return self.record("fail", tool=tool, target=target, verified=bool(verified), outcome=outcome)

    def record_stop(self, outcome="stopped", target="", tool="pilot"):
        return self.record("stop", tool=tool, target=target, verified=None, outcome=outcome)

    def verify(self):
        with self._lock:
            return verify_chain(self._entries, expected_head=self._head_hash)

    def summary(self):
        with self._lock:
            entries = list(self._entries)
            head = self._head_hash
            duration_ms = entries[-1]["elapsed_ms"] if entries else round((time.perf_counter() - self._t0) * 1000.0, 3)
        ok, err = verify_chain(entries, expected_head=head)
        actions = sum(1 for e in entries if e["kind"] == "action")
        approvals_req = sum(1 for e in entries if e["kind"] == "approval_req")
        approvals_dec = [e for e in entries if e["kind"] == "approval_dec"]
        approvals_granted = sum(1 for e in approvals_dec if e["verified"] is True)
        approvals_denied = sum(1 for e in approvals_dec if e["verified"] is False)
        readbacks = [e for e in entries if e["kind"] == "readback"]
        verified_readbacks = sum(1 for e in readbacks if e["verified"] is True)
        failed_readbacks = sum(1 for e in readbacks if e["verified"] is False)
        return {
            "task_id": self.task_id,
            "entries": len(entries),
            "actions": actions,
            "approvals": approvals_granted,
            "approvals_requested": approvals_req,
            "approvals_decided": len(approvals_dec),
            "approvals_granted": approvals_granted,
            "approvals_denied": approvals_denied,
            "readbacks": len(readbacks),
            "verified_readbacks": verified_readbacks,
            "failed_readbacks": failed_readbacks,
            "done": sum(1 for e in entries if e["kind"] == "done"),
            "fail": sum(1 for e in entries if e["kind"] == "fail"),
            "stop": sum(1 for e in entries if e["kind"] == "stop"),
            "duration_ms": duration_ms,
            "chain_ok": ok,
            "chain_error": err,
            "head_hash": head,
        }
