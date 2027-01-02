"""The eye that stays open while the model thinks.

A model needs 5 to 30 s for an answer, and the picture it thinks about is that old when its code starts. What was
only shown for a moment is over by then. The camera keeps every picture that differed, so code can first go through
what happened meanwhile and then carry on live.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from collections.abc import Callable, Iterator
from typing import Any

import cv2
import numpy as np

_CHANGED = 14  # channel difference from which a pixel has changed


class Camera:
    def __init__(self, grab: Callable[[], np.ndarray], *, per_s: float = 10.0, keep: int = 1500) -> None:
        self._grab = grab
        self._gap = 1.0 / per_s
        self._film: deque[tuple[float, bytes]] = deque(maxlen=keep)
        self._last: np.ndarray | None = None
        self._next: tuple[float, np.ndarray] | None = None
        self._next_at = 0.0
        self._offered_at = 0.0
        self._looked_at = 0.0
        self._wake, self._stop = threading.Event(), threading.Event()
        threading.Thread(target=self._run, name="camera", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def model_looks(self) -> None:
        """The model gets its picture now: what it will have missed starts here."""
        self._looked_at = time.monotonic()

    def offer(self, img: np.ndarray) -> None:
        """A picture someone took anyway; while these come the camera takes none itself. One copy, ten times a second."""
        now = self._offered_at = time.monotonic()
        if now >= self._next_at:
            self._next_at = now + self._gap
            self._next = (now, img.copy())
            self._wake.set()

    def past(self, last_s: float | None = None) -> Iterator[dict[str, Any]]:
        """Every picture that differed since the model's picture was taken, or in the last `last_s` seconds, oldest first."""
        now = time.monotonic()
        since = self._looked_at - 0.15 if last_s is None else now - last_s
        for at, png in list(self._film):
            if at >= since:
                img = np.asarray(cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR))
                yield {"img": img[:, :, ::-1].copy(), "ago": round(now - at, 2)}

    def _run(self) -> None:
        while not self._stop.is_set():
            self._wake.wait(self._gap)
            self._wake.clear()
            shot, self._next = self._next, None
            if shot is None and time.monotonic() - self._offered_at > 2 * self._gap:
                try:
                    shot = (time.monotonic(), self._grab())
                except Exception:
                    continue
            if shot is not None:
                self._keep(*shot)

    def _keep(self, at: float, img: np.ndarray) -> None:
        if self._last is not None and self._last.shape == img.shape:
            if not (cv2.absdiff(img[::2, ::2], self._last[::2, ::2]) > _CHANGED).any():
                return
        ok, png = cv2.imencode(".png", img[:, :, ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 1])
        if ok:
            self._last = img
            self._film.append((at, png.tobytes()))
