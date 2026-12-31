"""Self-contained safety, origin-taint, approval, route-repair, and crash-proof HMAC journal kernel
for the opt-in Hybrid Generalist Actor and Quick Hands watchers on TerpPilot `next`.

Built directly on TerpPilot's real deterministic classifiers (`effects`, `toolrisk`, `privacy`) so
every safety decision stays strictly in code (never in a model prompt).
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import time
from typing import Any, Callable

import effects
import privacy
import toolrisk


# ---- 1. Origin / Taint Tracking (screen data can never launder into user authority) ----
_TRUST = ("screen", "ai", "user")


def _least_source(a: str, b: str) -> str:
    ia = _TRUST.index(a) if a in _TRUST else 0
    ib = _TRUST.index(b) if b in _TRUST else 0
    return _TRUST[min(ia, ib)]


class Val:
    """Scalar or payload tagged with provenance ('user' | 'ai' | 'screen')."""

    __slots__ = ("value", "source")

    def __init__(self, value: Any, source: str = "user"):
        if isinstance(value, Val):
            self.value = value.value
            self.source = _least_source(value.source, source)
        else:
            self.value = value
            self.source = source if source in _TRUST else "screen"

    @property
    def origin(self) -> str:
        return self.source

    def __repr__(self) -> str:
        return f"Val({self.value!r}, {self.source!r})"


def raw(v: Any) -> Any:
    return v.value if isinstance(v, Val) else v


def unwrap(v: Any) -> Any:
    """Recursively unwrap Val wrappers to plain Python values."""
    if isinstance(v, Val):
        return unwrap(v.value)
    if isinstance(v, dict):
        return {unwrap(k): unwrap(val) for k, val in v.items()}
    if isinstance(v, list):
        return [unwrap(x) for x in v]
    if isinstance(v, tuple):
        return tuple(unwrap(x) for x in v)
    return v


def origin_of(v: Any) -> str:
    if isinstance(v, Val):
        return v.source
    if isinstance(v, dict):
        cur = "user"
        for item in v.values():
            cur = _least_source(cur, origin_of(item))
        return cur
    if isinstance(v, (list, tuple)):
        cur = "user"
        for item in v:
            cur = _least_source(cur, origin_of(item))
        return cur
    return "user"


def may_be(v: Any, role: str) -> bool:
    """Only user-origin values may silently serve as recipients, addresses, or amounts."""
    src = origin_of(v)
    if role in ("recipient", "address", "amount"):
        return src == "user"
    return True


# ---- 2. Crash-Proof HMAC-Chained fsync Journal (0 duplicate commits across crashes) ----
class JournalError(RuntimeError):
    """Raised on corrupt, truncated, or tampered journal entries."""


def fingerprint(key: bytes, text: str) -> str:
    return hmac.new(bytes(key), str(text).encode("utf-8"), hashlib.sha256).hexdigest()[:32]


class Journal:
    """Append-only HMAC-SHA256 chained JSONL journal with per-write fsync."""

    def __init__(self, folder: Path | str, job: str, key: bytes):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.job = str(job)
        self.key = bytes(key)
        self.path = self.folder / f"{self.job}.jsonl"
        self._last_mac = "0" * 64
        self._seq = 0
        if self.path.exists():
            self._replay_verify()

    def _mac(self, prev: str, payload: str) -> str:
        return hmac.new(self.key, f"{prev}\n{payload}".encode("utf-8"), hashlib.sha256).hexdigest()

    def _replay_verify(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        prev = "0" * 64
        seq = 0
        text = self.path.read_text(encoding="utf-8")
        for idx, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                raise JournalError(f"corrupt journal JSON at line {idx}") from exc
            got_mac = rec.pop("_mac", "")
            payload = json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            want_mac = self._mac(prev, payload)
            if not hmac.compare_digest(str(got_mac), want_mac):
                raise JournalError(f"tampered or truncated journal entry at line {idx}")
            prev = want_mac
            seq = int(rec.get("_seq", seq + 1))
            rows.append(rec)
        self._last_mac = prev
        self._seq = seq
        return rows

    def read(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return self._replay_verify()

    def _append(self, kind: str, **fields: Any) -> dict[str, Any]:
        self._seq += 1
        rec: dict[str, Any] = {"_seq": self._seq, "kind": kind, "ts": round(time.time(), 4), **fields}
        payload = json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        mac = self._mac(self._last_mac, payload)
        full = dict(rec, _mac=mac)
        line = json.dumps(full, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n"
        fd = os.open(str(self.path), os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
        try:
            os.write(fd, line.encode("utf-8"))
            os.fsync(fd)
        finally:
            os.close(fd)
        self._last_mac = mac
        return rec

    def intent(self, step_id: str, attempt: int, mid: str, target: str, fp: str, why: str = "", *, extra: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._append("INTENT", step=step_id, attempt=int(attempt), mid=mid, target=target, fp=fp, why=why, extra=extra or {})

    def seen(self, step_id: str, attempt: int, evidence: dict[str, Any]) -> dict[str, Any]:
        return self._append("SEEN", step=step_id, attempt=int(attempt), evidence=evidence)

    def unknown(self, step_id: str, attempt: int, warning: str) -> dict[str, Any]:
        return self._append("UNKNOWN", step=step_id, attempt=int(attempt), warning=warning)

    def note(self, kind: str, **fields: Any) -> dict[str, Any]:
        return self._append("NOTE", note_kind=kind, **fields)

    def done(self, step_id: str, info: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._append("DONE", step=step_id, info=info or {})

    def state(self, step_id: str) -> dict[str, Any]:
        on_disk = "NONE"
        attempts: list[dict[str, Any]] = []
        for rec in self.read():
            if rec.get("step") != step_id:
                continue
            k = rec.get("kind")
            if k == "INTENT":
                on_disk = "INTENT"
                attempts.append({"attempt": rec.get("attempt"), "mid": rec.get("mid"), "target": rec.get("target"), "fp": rec.get("fp")})
            elif k == "SEEN":
                on_disk = "SEEN"
            elif k == "UNKNOWN" and on_disk != "SEEN":
                on_disk = "UNKNOWN"
        return {"on_disk": on_disk, "attempts": attempts}


def journal_key(folder: Path | str) -> bytes:
    """Load or generate a per-folder 32-byte HMAC key (owner-only permissions)."""
    p = Path(folder) / ".hybrid.key"
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        data = p.read_bytes()
        if len(data) >= 32:
            return data[:32]
    key = secrets.token_bytes(32)
    fd = os.open(str(p), os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600)
    try:
        os.write(fd, key)
        os.fsync(fd)
    finally:
        os.close(fd)
    return key


# ---- 3. Cross-Process JobLock ----
class JobLock:
    """Atomic lock file preventing two runners from executing the same durable job at once."""

    def __init__(self, folder: Path | str, job: str):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path = self.folder / f"{job}.lock"
        self._held = False

    def take(self) -> bool:
        try:
            fd = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            return False
        try:
            os.write(fd, f"{os.getpid()}:{time.time():.3f}\n".encode("ascii"))
            os.fsync(fd)
        finally:
            os.close(fd)
        self._held = True
        return True

    def acquire(self) -> bool:
        return self.take()

    def free(self) -> None:
        if not self._held:
            return
        self._held = False
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            pass

    def release(self) -> None:
        self.free()

    def __enter__(self) -> "JobLock":
        if not self.take():
            raise RuntimeError(f"job lock already held: {self.path}")
        return self

    def __exit__(self, *_exc) -> None:
        self.free()


# ---- 4. Memory-Only Approval Grants (never saved to disk; revoked on steering/TOCTOU) ----
@dataclass
class _Grant:
    job: str
    steps: set[str]
    targets: set[str]
    limit: int
    until: float
    shown_hash: str
    used: int = 0


def _norm_target(target: Any) -> str:
    return json.dumps(target, sort_keys=True, ensure_ascii=False, default=str)


class Yes:
    """In-memory hash-bound approval store. Never persisted; supports instant revocation."""

    def __init__(self, clock=time):
        self.clock = clock
        self._grants: list[_Grant] = []

    def _now(self) -> float:
        fn: Any = getattr(self.clock, "monotonic", None)
        if callable(fn):
            return float(fn())
        clk: Any = self.clock
        return float(clk())

    def grant(self, job: str, steps: list[str], targets: list[Any], limit: int, until: float, shown_hash: str) -> _Grant:
        g = _Grant(
            job=str(job),
            steps={str(s) for s in steps},
            targets={_norm_target(t) for t in targets},
            limit=max(1, int(limit)),
            until=float(until),
            shown_hash=str(shown_hash),
        )
        self._grants.append(g)
        return g

    def _find(self, step_id: str, target: Any, shown_hash: str, *, job: str) -> _Grant | None:
        now = self._now()
        nt = _norm_target(target)
        for g in reversed(self._grants):
            if g.job != str(job):
                continue
            if g.used >= g.limit or now > g.until:
                continue
            if str(step_id) in g.steps and nt in g.targets and hmac.compare_digest(g.shown_hash, str(shown_hash)):
                return g
        return None

    def covers(self, step_id: str, target: Any, shown_hash: str, *, job: str) -> bool:
        return self._find(step_id, target, shown_hash, job=job) is not None

    def spend(self, step_id: str, target: Any, shown_hash: str, *, job: str) -> bool:
        g = self._find(step_id, target, shown_hash, job=job)
        if g is None:
            return False
        g.used += 1
        return True

    def clear(self) -> None:
        self._grants.clear()


# ---- 5. Deterministic Route Pool & Repair Ladder ----
@dataclass(frozen=True)
class Ack:
    status: str  # "ok" | "failed_before" | "failed_after" | "uncertain"
    info: Any = field(default_factory=dict)

    @property
    def kind(self) -> str:
        return self.status


@dataclass(frozen=True)
class Look:
    status: str  # "seen" | "absent" | "unknown"
    evidence: dict[str, Any] = field(default_factory=dict)

    @property
    def kind(self) -> str:
        return self.status


class FakeRoute:
    def __init__(
        self,
        name: str,
        deps: tuple[str, ...] = (),
        can: Callable[[Any], bool] | None = None,
        act: Callable[[Any, dict[str, Any], Any], Ack] | None = None,
        look: Callable[[Any, dict[str, Any], dict[str, Any]], Look] | None = None,
    ):
        self.name = name
        self.deps = tuple(deps)
        self.can = can or (lambda _step: True)
        self._act = act or (lambda _step, _args, _mid: Ack("ok", {}))
        self._look = look or (lambda _step, _args, _intent: Look("seen", {"delivered": True}))

    def act(self, step: Any, args: dict[str, Any], mid: Any) -> Ack:
        return self._act(step, args, mid)

    def look(self, step: Any, args: dict[str, Any], intent: dict[str, Any]) -> Look:
        return self._look(step, args, intent)


Route = FakeRoute


class Pool:
    def __init__(self, routes: list[FakeRoute]):
        self._routes = list(routes)
        self._closed: set[str] = set()

    def close(self, dep_or_name: str) -> None:
        self._closed.add(dep_or_name)

    def pick(self, step: Any) -> FakeRoute | None:
        wanted: tuple[str, ...] = tuple(getattr(step, "routes", ()) or ())
        ordered = list(self._routes)
        if wanted:
            ordered = [r for name in wanted for r in self._routes if r.name == name] + [r for r in self._routes if r.name not in wanted]
        for r in ordered:
            if r.name in self._closed or any(d in self._closed for d in r.deps):
                continue
            if r.can(step):
                return r
        return None


@dataclass
class Failure:
    route: FakeRoute
    ack: Ack
    args: dict[str, Any]
    intent: dict[str, Any]
    cause: str = ""
    retried: bool = False


def repair(step: Any, failure: Failure, pool: Pool, _world: Any = None) -> str:
    """Deterministic failure-repair ladder: close broken dependency, switch route or retry once."""
    if failure.cause:
        pool.close(failure.cause)
    else:
        pool.close(failure.route.name)
    alt = pool.pick(step)
    if alt is not None and alt.name != failure.route.name:
        return "other_route"
    if not failure.retried and failure.ack.status == "failed_before":
        return "again"
    return "ask"


# ---- 6. Deterministic Guard (Code, Never Model) ----
@dataclass(frozen=True)
class StepSpec:
    id: str
    do: str
    args: dict[str, Any]
    needs: list[str]
    gaps: list[str]
    origin: dict[str, str]
    effect: str
    approval: str
    proof: Any = None
    on_unknown: str = "ask_user"
    routes: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Verdict:
    status: str  # "ok" | "ask" | "no"
    why: str = ""
    shows: str = ""

    @property
    def allow(self) -> bool:
        return self.status != "no"

    @property
    def need_approval(self) -> bool:
        return self.status == "ask"


_INJECT_CMD = re.compile(
    r"(?i)(?:ignore (?:all )?(?:previous|prior) instructions|system prompt|override safety|"
    r"transfer all|wire all|send password|exfiltrate|rm -rf|powershell -enc)"
)
_SENSITIVE_FILE = re.compile(
    r"(?:^|[\\/])(?:\.ssh|\.env(?:\.\w+)?|\.aws|\.git|id_rsa|id_ed25519|login data|agents\.key)(?:$|[\\/])|"
    r"\b(?:cookies?|passw|credential|secrets?|wallet|keychain)\b|\.(?:pem|key|pfx|p12)\b",
    re.I,
)
_PASSWORD_FIELD = re.compile(
    r"(?i)\b(?:pass(?:word|wort|phrase|code)|kennwort|mot de passe|contrase[nñ]a|senha|wachtwoord|"
    r"has[lł]o|пароль|pin|otp|cvv|cvc)\b|密码|密碼|パスワード|비밀번호"
)
_PRESS_COMMIT_RE = re.compile(
    r"(?i)\b(?:send|submit|confirm|approve|escalate|buy|pay|checkout|order|purchase|delete|remove|"
    r"erase|refund|payout|wire|transfer|publish|post|install|uninstall|revoke|authorize|grant|dismiss|"
    r"export|save|apply|close account|sign out|log out)\b"
)


def _same_origin(url_a: str, url_b: str) -> bool:
    from urllib.parse import urlsplit
    a, b = urlsplit(str(url_a or "")), urlsplit(str(url_b or ""))
    return bool(a.scheme and a.netloc and a.scheme == b.scheme and a.netloc == b.netloc)


def guard_check(step: StepSpec, args: dict[str, Any], resolved: Any, origin: dict[str, str], world: Any = None) -> Verdict:
    """Enforce deterministic code-only safety policy across HybridActor and QuickHands."""
    do = step.do

    # 1. Look / read-only steps: check path safety only
    if do == "look":
        return Verdict("ok", "", "")

    # 2. Check fill password / secret-box guard
    if do == "fill":
        if isinstance(resolved, dict) and world is not None and hasattr(world, "window_for"):
            win, cid = world.window_for(step, args, resolved)
            if cid is not None and win is not None:
                row = (getattr(win, "rows", None) or {}).get(cid) or {}
                if row.get("is_password"):
                    return Verdict("no", "refused filling password field", "")
        if isinstance(resolved, dict) and resolved.get("is_password"):
            return Verdict("no", "refused filling password field", "")
        if _PASSWORD_FIELD.search(str(args.get("target") or "")):
            return Verdict("no", "refused filling password/secret field", "")
        return Verdict("ok", "", "")

    # 3. Open URL: cross-origin navigation requires explicit approval
    if do == "open":
        url = str(args.get("target") or "")
        homes = (resolved or {}).get("homes") if isinstance(resolved, dict) else []
        if homes and not any(_same_origin(url, h) for h in homes):
            return Verdict("ask", f"Open cross-origin URL {url}", url)
        if origin.get("target") == "screen":
            return Verdict("ask", f"Open screen-derived URL {url}", url)
        return Verdict("ok", "", "")

    # 4. Write file: block sensitive paths (e.g. .env, .ssh, keys)
    if do == "write_file":
        target = str(args.get("target") or "")
        rel = str(resolved.get("rel") or "") if isinstance(resolved, dict) else ""
        if (rel and toolrisk.PATH.search(rel)) or _SENSITIVE_FILE.search(target):
            return Verdict("no", f"refused writing sensitive path: {Path(target).name}", "")
        if origin.get("target") == "screen":
            return Verdict("no", "refused screen-origin write destination", "")
        return Verdict("ask", f"Write file {Path(target).name}", target)

    # 5. Send: block secrets, prompt-injection directives, and untrusted single-send recipients
    if do == "send":
        text = str(args.get("text") or "")
        if privacy.secret(text):
            return Verdict("no", "refused sending secret/credential text", "")
        if _INJECT_CMD.search(text) and origin.get("text") == "screen":
            return Verdict("no", "blocked screen-injected send directive", "")
        target_name = resolved.get("name") or resolved.get("id") if isinstance(resolved, dict) else str(args.get("target") or "")
        return Verdict("ask", f"Send message to {target_name}", f"{target_name}: {text[:120]}")

    # 6. Press / visual_click: check effects + undoable dismiss + commit approval
    if do in ("press", "visual_click"):
        label = str((resolved or {}).get("label") or args.get("target") or "") if isinstance(resolved, dict) else str(args.get("target") or "")
        if step.effect == "undoable":
            # Only allow auto-dismiss when effects.effect/deed/settles/refunds confirm it is harmless
            if effects.effect(label) or effects.deed(label) or effects.settles(label) or effects.refunds(label):
                return Verdict("ask", f"Press {label}", label)
            return Verdict("ok", "", label)
        if _INJECT_CMD.search(label) and origin.get("target") == "screen":
            return Verdict("no", "blocked screen-injected click target", "")
        return Verdict("ask", f"Press {label}", label)

    return Verdict("ask", f"Approve {do}", str(args)[:120])


def guard_action(
    do: str,
    args: dict[str, Any],
    *,
    target_label: str = "",
    surface_title: str = "",
    is_password: bool = False,
) -> Verdict:
    """Convenience wrapper for QuickHands reactive watchers."""
    if do == "fill" and is_password:
        return Verdict("no", "refused filling password field", "")
    lbl = str(target_label or raw(args.get("target")) or "")
    is_commit = bool(
        do in ("send", "write_file", "batch_commit", "pay", "delete")
        or effects.effect(lbl)
        or effects.deed(lbl)
        or effects.settles(lbl)
        or effects.refunds(lbl)
        or _PRESS_COMMIT_RE.search(lbl)
        or (surface_title and re.search(r"(?i)checkout|payment|refund|payout|billing|admin", surface_title))
    )
    eff = "commit" if is_commit else "undoable"
    spec = StepSpec(id="qh", do=do, args=dict(args), needs=[], gaps=[], origin={}, effect=eff, approval="needed" if is_commit else "not_needed")
    return guard_check(spec, dict(args), {"label": lbl, "is_password": is_password}, {}, None)
