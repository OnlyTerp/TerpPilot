"""Repeat-click guard (TP-81): prevent accidental double-clicks / over-buys on late-rendering targets.

Inspired by FlashCUA issue #3 (36/36 over-buys without guard -> 0/12 with guard):
a repeated click or point at the same target in the same window is held until either
the visible window state changes OR ``window_sec`` (default 3.0 s) has elapsed so a
genuinely dropped click can still be retried.

Intentional stepper/navigation controls (+, -, Zoom, Next/Previous page, arrow keys)
are excluded so multi-tap steppers keep working without delay.
"""
from __future__ import annotations

import hashlib
import re
import time


STEPPER = re.compile(
    r"^\s*(?:[+\-\u2212\u25b2\u25bc\u25c0\u25b6<>]|"
    r"(?:increment|decrement|increase|decrease|plus|minus|zoom in|zoom out|"
    r"next page|previous page|prev|page up|page down|scroll up|scroll down|"
    r"step up|step down|add one|remove one|more|less))\s*$",
    re.I,
)


def _quantize_box(box) -> tuple[int, int, int, int] | None:
    if not isinstance(box, (list, tuple)) or len(box) != 4:
        return None
    try:
        a, b, c, d = (int(round(float(v) / 8.0)) * 8 for v in box)
        return (a, b, c, d)
    except (TypeError, ValueError):
        return None


def fingerprint(window) -> str:
    """Compact deterministic hash of a window's current visible state."""
    if window is None:
        return ""
    h = hashlib.blake2b(digest_size=12)
    h.update(str(getattr(window, "title", "") or "").encode("utf-8", "ignore"))
    h.update(b"\x00")
    h.update(str(getattr(window, "url", "") or "").encode("utf-8", "ignore"))
    h.update(b"\x00")
    rows = getattr(window, "rows", None) or {}
    if isinstance(rows, dict):
        items = sorted(rows.items(), key=lambda kv: str(kv[0]))
    else:
        items = list(enumerate(rows))
    h.update(f"n={len(items)}".encode("ascii"))
    for key, row in items[:250]:
        if not isinstance(row, dict):
            continue
        piece = (
            f"|{key}:{row.get('role', '')}:{str(row.get('label', ''))[:60]}:"
            f"{str(row.get('value', ''))[:40]}:{row.get('selected')}:{row.get('enabled', True)}"
        )
        h.update(piece.encode("utf-8", "ignore"))
    text = getattr(window, "text", None)
    if isinstance(text, str) and text:
        h.update(b"\x01")
        h.update(text[:1200].encode("utf-8", "ignore"))
    return h.hexdigest()


def is_stepper(row: dict | None, step: dict | None = None) -> bool:
    """True for intentional repeat-tap controls (steppers, zoom, pager arrows)."""
    label = ""
    if isinstance(row, dict):
        label = str(row.get("label") or "")
        if row.get("role") in ("Spinner", "ScrollBar"):
            return True
    if not label and isinstance(step, dict):
        label = str(step.get("target") or "")
    return bool(label and STEPPER.fullmatch(label))


def target_key(window, step: dict, row: dict | None = None) -> tuple | None:
    """Stable identity of a click/point target within a window."""
    do = step.get("do")
    if do not in ("click", "point"):
        return None
    if step.get("count", 1) != 1 or step.get("double"):
        return None
    if is_stepper(row, step):
        return None
    at = getattr(window, "at", None) or {}
    hwnd = at.get("window_id")
    if do == "click":
        rid = step.get("id")
        role = (row or {}).get("role", "")
        label = str((row or {}).get("label") or "").strip().casefold()[:80]
        box = _quantize_box((row or {}).get("at"))
        return (hwnd, "click", rid, role, label, box)
    target = str(step.get("target") or "").strip().casefold()[:80]
    box = _quantize_box((row or {}).get("at"))
    spot = step.get("spot")
    qspot = (int(round(spot[0] / 8.0)) * 8, int(round(spot[1] / 8.0)) * 8) if isinstance(spot, (list, tuple)) and len(spot) == 2 else None
    return (hwnd, "point", target, box, qspot)


class ClickGuard:
    """Holds duplicate same-target clicks until the screen changes or ``window_sec`` passes."""

    def __init__(self, window_sec: float = 3.0, clock=time.monotonic):
        self.window_sec = float(window_sec)
        self.clock = clock
        self._last: dict[tuple, tuple[float, str]] = {}

    def clear(self) -> None:
        self._last.clear()

    def check(self, window, step: dict, row: dict | None = None) -> str | None:
        """Return a hold reason if this repeats a recent click on an unchanged screen, else None."""
        key = target_key(window, step, row)
        if key is None:
            return None
        prev = self._last.get(key)
        if prev is None:
            return None
        ts, prev_fp = prev
        elapsed = self.clock() - ts
        if elapsed >= self.window_sec:
            self._last.pop(key, None)
            return None
        cur_fp = fingerprint(window)
        if cur_fp != prev_fp:
            self._last.pop(key, None)
            return None
        wait = max(0.1, self.window_sec - elapsed)
        name = str((row or {}).get("label") or step.get("target") or step.get("id") or "that control")[:60]
        return f'held repeat click on "{name}" because the screen has not changed yet (wait {wait:.1f}s or look again)'

    def record(self, window, step: dict, row: dict | None = None) -> None:
        """Record a dispatched click/point together with the window fingerprint before it settled."""
        key = target_key(window, step, row)
        if key is None:
            return
        now = self.clock()
        self._last[key] = (now, fingerprint(window))
        if len(self._last) > 64:
            cutoff = now - self.window_sec
            self._last = {k: v for k, v in self._last.items() if v[0] > cutoff}
