"""Counters a canvas paints onto itself ("tokens 3 / 15"), kept readable for code that must know what just counted.

The plan names each counter in words and says how high it goes. One look finds where it is painted; from then on a
background thread reads that strip whenever its pixels changed. Any font, and a thing flying across the label is fine.
"""

from __future__ import annotations

import re
import threading
import time
from typing import Any

import numpy as np

MAX_COUNTERS = 4
MAX_OF = 40
SURE = 0.9
BIG_JUMP = 2  # a count that moves by more than this at once has to be read twice
_READ_EVERY_S = 0.1
_REREAD_S = 1.0  # an unchanged strip is read again after this long, in case the last reading was unsure
_FIND_EVERY_S = 0.7
_PAD_PX = 10


def clean_counters(raw: Any) -> dict[str, tuple[str, int]]:
    """`{"good": {"what": "...", "of": 15}}` as a model returned it -> `{"good": ("...", 15)}`, anything odd dropped."""
    out: dict[str, tuple[str, int]] = {}
    for name, spec in raw.items() if isinstance(raw, dict) else ():
        if not isinstance(spec, dict) or not re.fullmatch(r"[A-Za-z_]\w{0,31}", str(name)):
            continue
        what, of = " ".join(str(spec.get("what") or "").split())[:160], spec.get("of")
        if what and isinstance(of, (int, float)) and not isinstance(of, bool) and 1 <= int(of) <= MAX_OF:
            out[str(name)] = (what, int(of))
        if len(out) == MAX_COUNTERS:
            break
    return out


class PaintedCounts:
    """`counts[name]` is the number last read for sure, or None. `changes()` hands out every change once."""

    def __init__(self, jev: Any, counters: dict[str, tuple[str, int]], task: str) -> None:
        self._jev = jev
        self.counters = counters
        self._task = task
        self.counts: dict[str, int | None] = {n: None for n in counters}
        self._rows: dict[str, tuple[int, int]] = {}
        self._doubt: dict[str, int] = {}
        self._changes: list[dict[str, Any]] = []
        self._t0 = time.monotonic()
        self._next = 0.0
        self._last_read = -1e9
        self._last_strip: np.ndarray | None = None
        self._running = threading.Lock()

    def changes(self) -> list[dict[str, Any]]:
        out, self._changes = self._changes, []
        return out

    def offer(self, img: np.ndarray) -> None:
        """Cheap to call with every frame; reads in the background when something may have changed."""
        now = time.monotonic()
        if not self.counters or now < self._next or not self._running.acquire(blocking=False):
            return
        self._next = now + _READ_EVERY_S
        frame = img.copy()

        def run() -> None:
            try:
                self.step(frame, now)
            except Exception:
                pass
            finally:
                self._running.release()

        threading.Thread(target=run, name="painted-counts", daemon=True).start()

    def step(self, img: np.ndarray, seen_at: float) -> None:
        if len(self._rows) < len(self.counters):
            self._find(img)
        if self._rows:
            self._read(img, seen_at)

    def _find(self, img: np.ndarray) -> None:
        todo = {n: f"the painted text that counts {what} (a number out of {of})" for n, (what, of) in self.counters.items() if n not in self._rows}
        res = self._jev.locate(img, todo, context=self._task, present_thresh=0.45, timeout_s=2.0)
        for n in todo:
            box = res.get(n)
            if isinstance(box, dict) and box.get("present"):
                self._rows[n] = (max(0, box["y0"] - _PAD_PX), min(img.shape[0], box["y1"] + _PAD_PX))
        if len(self._rows) < len(self.counters):
            self._next = time.monotonic() + _FIND_EVERY_S

    def _strip(self, img: np.ndarray) -> np.ndarray:
        rows: list[list[int]] = []
        for lo, hi in sorted(set(self._rows.values())):
            if rows and lo <= rows[-1][1]:
                rows[-1][1] = max(rows[-1][1], hi)
            else:
                rows.append([lo, hi])
        return np.concatenate([img[lo:hi] for lo, hi in rows], axis=0)

    def _read(self, img: np.ndarray, seen_at: float) -> None:
        strip = self._strip(img)
        same = self._last_strip is not None and self._last_strip.shape == strip.shape and np.array_equal(self._last_strip, strip)
        if same and seen_at - self._last_read < _REREAD_S:
            return
        names = list(self._rows)
        questions = {
            n: {
                "type": "choice",
                "instructions": f"`strip` shows painted counters. What is the current count of {self.counters[n][0]}, the number out of {self.counters[n][1]}?",
                "criteria": {f"n{k}": str(k) for k in range(self.counters[n][1] + 1)},
            }
            for n in names
        }
        res = self._jev.ask({"task": self._task}, questions, images={"strip": strip}, timeout_s=2.0)
        if not res.get("ok"):
            return
        self._last_strip, self._last_read = strip, seen_at
        doubt, self._doubt = self._doubt, {}
        for n in names:
            a = res["answers"].get(n) or {}
            if float(a.get("confidence") or 0.0) < SURE or not re.fullmatch(r"n\d+", str(a.get("choice"))):
                continue
            value, old = int(a["choice"][1:]), self.counts[n]
            if old is not None and abs(value - old) > BIG_JUMP and doubt.get(n) != value:
                self._doubt[n] = value
                self._last_strip = None  # look again at once, even if nothing moves
                continue
            if value != old:
                self.counts[n] = value
                if old is not None:
                    self._changes.append({"name": n, "from": old, "to": value, "at_s": round(seen_at - self._t0, 2)})
