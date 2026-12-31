"""Self-Improving Transfer-Gated General Lesson Engine (`lesson_evolution.py`).

Implements the core TerpPilot universal-learning loop:
  1. Distill a compact, privacy-scrubbed, domain-general candidate lesson from a failed episode.
  2. Test that lesson ONLY on OTHER tasks/worlds (`eval_task_id != origin_task_id`) against a
     no-lesson baseline.
  3. Promote the lesson ONLY if it achieves measurable positive transfer on OTHER tasks
     (`delta_transfer > 0`); prune any lesson that only helps on its origin task, hurts, or fails
     to earn its prompt tokens.

Privacy & generality guarantee: no URLs, emails, paths, proper-noun credentials, or hardcoded
pixel/color constants can pass `validate_lesson_generality()` — only compact universal principles
that benefit every TerpPilot user globally.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable


PROPOSE_LESSON_PROMPT = """A real-time computer-use agent failed an episode. Analyze the redacted failure summary below and propose AT MOST ONE short, universal engineering principle (<= 150 characters) that would help across MANY completely different applications or interactive canvases — NOT just this specific screen.

STRICT RULES:
- NEVER mention specific app names, website names, game titles, URLs, usernames, emails, or exact pixel/color numbers.
- Express a general real-time interaction, verification, or control principle useful to every user.
- If the failure was just random noise or lacks a general principle, return `{{"lesson": "", "domain": "general"}}`.

REDACTED FAILURE SUMMARY:
{failure_summary}

Return ONLY ONE JSON object: {{"lesson": "...", "domain": "web"|"canvas"|"general"}}."""


_PRIVATE_OR_SPECIFIC_RE = re.compile(
    r"(?:"
    r"https?://|www\.|[\w.+-]+@[\w-]+\.[\w.-]+|"
    r"[A-Za-z]:\\|/[a-z0-9_.-]+/[a-z0-9_.-]+|"
    r"\(\s*\d{2,4}\s*,\s*\d{2,4}\s*(?:,\s*\d{1,3}\s*)?\)|"
    r"#[0-9a-fA-F]{6}\b|"
    r"\brgb\s*\(\s*\d|"
    r"\b[a-z]{2,10}_[a-z0-9_]{3,}\b"
    r")",
    re.I,
)


def validate_lesson_generality(text: str) -> tuple[bool, str]:
    """Enforce privacy, compactness, and generality before any lesson can be tested or stored."""
    s = " ".join((text or "").strip().split())
    if len(s) < 16:
        return False, "too_short"
    if len(s) > 180:
        return False, "too_long"
    m = _PRIVATE_OR_SPECIFIC_RE.search(s)
    if m:
        return False, f"non_general_or_private_token:{m.group(0)}"
    return True, ""


def lesson_id(text: str) -> str:
    norm = " ".join(text.strip().lower().split())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:12]


@dataclass
class Lesson:
    id: str
    text: str
    domain: str  # "web" | "canvas" | "general"
    origin_task_id: str
    status: str = "candidate"  # "candidate" | "promoted" | "pruned"
    transfer_wins: int = 0
    transfer_trials: int = 0
    baseline_wins: int = 0
    baseline_trials: int = 0
    delta_transfer: float = 0.0
    created_at: float = 0.0
    updated_at: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Lesson":
        return cls(
            id=str(d["id"]),
            text=str(d["text"]),
            domain=str(d.get("domain") or "general"),
            origin_task_id=str(d.get("origin_task_id") or ""),
            status=str(d.get("status") or "candidate"),
            transfer_wins=int(d.get("transfer_wins") or 0),
            transfer_trials=int(d.get("transfer_trials") or 0),
            baseline_wins=int(d.get("baseline_wins") or 0),
            baseline_trials=int(d.get("baseline_trials") or 0),
            delta_transfer=float(d.get("delta_transfer") or 0.0),
            created_at=float(d.get("created_at") or 0.0),
            updated_at=float(d.get("updated_at") or 0.0),
        )


class LessonStore:
    """Durable JSONL store of transfer-verified universal lessons with bounded prompt rendering."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self._lessons: dict[str, Lesson] = {}
        self.load()

    def load(self) -> None:
        self._lessons.clear()
        if not self.path.is_file():
            return
        for ln in self.path.read_text(encoding="utf-8", errors="replace").splitlines():
            ln = ln.strip()
            if not ln:
                continue
            try:
                rec = Lesson.from_dict(json.loads(ln))
                self._lessons[rec.id] = rec
            except Exception:
                continue

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        lines = [json.dumps(l.to_dict(), ensure_ascii=True) for l in self._lessons.values()]
        tmp.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        tmp.replace(self.path)

    def add_candidate(self, text: str, *, domain: str = "general", origin_task_id: str) -> Lesson | None:
        ok, _ = validate_lesson_generality(text)
        if not ok:
            return None
        clean = " ".join(text.strip().split())
        dom = domain if domain in ("web", "canvas", "general") else "general"
        lid = lesson_id(clean)
        now = time.time()
        if lid in self._lessons:
            return self._lessons[lid]
        rec = Lesson(
            id=lid,
            text=clean,
            domain=dom,
            origin_task_id=str(origin_task_id),
            status="candidate",
            created_at=now,
            updated_at=now,
        )
        self._lessons[lid] = rec
        self.save()
        return rec

    def record_transfer_eval(
        self,
        lid: str,
        *,
        eval_task_ids: list[str],
        baseline_wins: int,
        transfer_wins: int,
        trials: int,
        min_delta: float = 0.05,
    ) -> Lesson:
        """Apply strict transfer gate: ONLY evaluations on tasks != origin_task_id may promote a lesson."""
        if lid not in self._lessons:
            raise KeyError(f"Unknown lesson id: {lid}")
        rec = self._lessons[lid]
        if rec.origin_task_id and any(str(t) == rec.origin_task_id for t in eval_task_ids):
            raise ValueError(f"Transfer gate violation: eval_task_ids includes origin_task_id={rec.origin_task_id!r}")
        if trials <= 0:
            raise ValueError("trials must be > 0")
        rec.baseline_wins += int(baseline_wins)
        rec.baseline_trials += int(trials)
        rec.transfer_wins += int(transfer_wins)
        rec.transfer_trials += int(trials)
        base_rate = rec.baseline_wins / max(1, rec.baseline_trials)
        trans_rate = rec.transfer_wins / max(1, rec.transfer_trials)
        rec.delta_transfer = round(trans_rate - base_rate, 4)
        rec.updated_at = time.time()
        if rec.delta_transfer >= float(min_delta):
            rec.status = "promoted"
        else:
            rec.status = "pruned"
        self.save()
        return rec

    def promoted(self, *, domain: str | None = None, max_lessons: int = 6) -> list[Lesson]:
        cands = [
            l for l in self._lessons.values()
            if l.status == "promoted" and (domain is None or l.domain in ("general", domain))
        ]
        cands.sort(key=lambda l: (-l.delta_transfer, -l.transfer_trials, l.id))
        return cands[: max(0, int(max_lessons))]

    def render_prompt_block(self, *, domain: str | None = None, max_lessons: int = 6) -> str:
        items = self.promoted(domain=domain, max_lessons=max_lessons)
        if not items:
            return ""
        lines = ["\n### Transfer-Verified Learned Principles"]
        for l in items:
            lines.append(f"- {l.text}")
        return "\n".join(lines) + "\n"


def propose_lesson_from_failure(
    failure_summary: str,
    *,
    ask_fn: Callable[[str], str],
    extract_json_fn: Callable[[str], dict[str, Any] | None],
) -> tuple[str, str]:
    """Ask a model to abstract ONE privacy-safe, domain-general principle from a redacted failure."""
    raw = ask_fn(PROPOSE_LESSON_PROMPT.format(failure_summary=failure_summary[:4000]))
    obj = extract_json_fn(raw) or {}
    text = str(obj.get("lesson") or "").strip()
    dom = str(obj.get("domain") or "general").strip().lower()
    if dom not in ("web", "canvas", "general"):
        dom = "general"
    ok, _ = validate_lesson_generality(text)
    if not ok:
        return "", dom
    return " ".join(text.split()), dom
