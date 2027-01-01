"""Object permanence for canvases: a thing turns up, gets one look, and keeps its name for as long as it exists.

A name bound to a colour breaks as soon as one kind comes in several colours, or a colour is there to mislead. Here
the empty scene is remembered instead. Whatever differs from it is a thing, followed from frame to frame; what it is
gets asked once per thing, off-thread, and a thing that looks just like an earlier one has its name at once.
"""

from __future__ import annotations

import itertools
import math
import threading
from collections.abc import Iterator
from typing import Any

import cv2
import numpy as np

NOTHING = "none_of_these"
APART = 26  # channel difference to the empty scene from which a pixel belongs to a thing
SETTLE_S = 0.6  # what has not changed for this long is scenery
MOVED_PX = 4.0
SURE = 0.5
SURE_IF_STILL = 0.85
_WORK_PX = 360  # longest side the scene is compared at
_MAX_SHARE = 0.35  # more of the picture changing than this is the view moving, not things in it
_LOST_S = 0.25
_FLASH = 5
_LOOK_PX = 10
_SAME_LOOK = 16.0


_NEAR = np.ones((3, 3), np.uint8)

Box = tuple[float, float, float, float, int]  # centre x, centre y, width, height, pixels


class Thing:
    __slots__ = ("id", "x", "y", "w", "h", "area", "vx", "vy", "x0", "y0", "born", "seen", "frames", "moved", "name", "asked")

    def __init__(self, id_: int, box: Box, now: float) -> None:
        self.id, self.born, self.seen, self.frames = id_, now, now, 1
        self.x, self.y, self.w, self.h, self.area = box
        self.x0, self.y0, self.vx, self.vy = self.x, self.y, 0.0, 0.0
        self.moved, self.asked = False, 0
        self.name: str | None = None

    def seen_as(self) -> dict[str, Any]:
        """The form in which plans get it."""
        return {
            "id": self.id, "cx": round(self.x, 1), "cy": round(self.y, 1), "vx": round(self.vx, 1), "vy": round(self.vy, 1),
            "w": round(self.w, 1), "h": round(self.h, 1), "area": self.area,
        }  # fmt: skip

    def covers(self, x: float, y: float) -> bool:
        return abs(x - self.x) <= 0.5 * self.w + 2 and abs(y - self.y) <= 0.5 * self.h + 2


class Follower:
    """Boxes of one frame after another become things with an id and a speed in px/s."""

    def __init__(self, ids: Iterator[int]) -> None:
        self.live: dict[int, Thing] = {}
        self._ids = ids

    def follow(self, boxes: list[Box], now: float) -> list[Thing]:
        """Returns one thing per box, in the order of `boxes`."""
        pairs = []
        for t in self.live.values():
            dt = now - t.seen
            reach = max(14.0, 0.8 * max(t.w, t.h))
            for i, b in enumerate(boxes):
                d = math.hypot(b[0] - t.x - t.vx * dt, b[1] - t.y - t.vy * dt)
                if d <= reach:
                    pairs.append((d, t.id, i))
        here: dict[int, Thing] = {}
        taken: set[int] = set()
        for _, tid, i in sorted(pairs):
            if tid in taken or i in here:
                continue
            taken.add(tid)
            t, (x, y, w, h, area) = self.live[tid], boxes[i]
            dt = now - t.seen
            if dt > 0:
                k = min(1.0, dt / 0.06)
                t.vx += k * ((x - t.x) / dt - t.vx)
                t.vy += k * ((y - t.y) / dt - t.vy)
            t.x, t.y, t.w, t.h, t.area, t.seen = x, y, w, h, area, now
            t.frames += 1
            t.moved = t.moved or max(abs(x - t.x0), abs(y - t.y0)) >= MOVED_PX
            here[i] = t
        for i, b in enumerate(boxes):
            if i not in here:
                here[i] = Thing(next(self._ids), b, now)
        kept = {t.id: t for t in self.live.values() if now - t.seen <= _LOST_S}
        kept.update((t.id, t) for t in here.values())
        self.live = kept  # replaced whole, so a look that ends off-thread never meets a half-changed dict
        return [here[i] for i in range(len(boxes))]


class Things:
    def __init__(self, jev: Any, names: dict[str, str], task: str) -> None:
        self._jev, self._task = jev, task
        self.names = dict(names)
        self.known: set[str] = set()  # kinds of which at least one thing has been named
        self.asks = 0
        self.view_moves = False
        self._looks: list[tuple[np.ndarray, str]] = []
        self._ids = itertools.count(1)
        self._all = Follower(self._ids)
        self._by_colour: dict[str, Follower] = {}
        self._scene: np.ndarray | None = None
        self._last = self._calm = np.zeros((0, 0))
        self._now = 0.0
        self._busy = 0
        self._dull: list[tuple[float, float]] = []

    def step(self, img: np.ndarray, now: float) -> None:
        """Follow everything in this frame that is not scenery."""
        scale = min(1.0, _WORK_PX / max(img.shape[:2]))
        small = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else img
        if self._scene is None or self._scene.shape != small.shape:
            self._scene, self._last, self._now = small.copy(), small, now
            self._calm = np.zeros(small.shape[:2], np.float32)
            self._all.live = {}
            return
        dt, self._now = now - self._now, now
        if dt <= 0:
            return
        cv2.add(self._calm, dt, dst=self._calm)
        self._calm[_change(small, self._last) > 10] = 0.0
        self._last = small
        mask = (_change(small, self._scene) > APART).astype(np.uint8)
        self.view_moves = cv2.countNonZero(mask) > _MAX_SHARE * mask.size
        settled = (self._calm > SETTLE_S).astype(np.uint8)
        for t in self._all.live.values():  # a named thing that stands still is still a thing
            if t.name not in (None, NOTHING):
                x0, y0 = int((t.x - t.w / 2) * scale) - 1, int((t.y - t.h / 2) * scale) - 1
                settled[max(0, y0) : int((t.y + t.h / 2) * scale) + 2, max(0, x0) : int((t.x + t.w / 2) * scale) + 2] = 0
        cv2.copyTo(small, settled, self._scene)
        if self.view_moves:
            self._all.live = {}
            return
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, _NEAR)
        n, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        boxes: list[Box] = []
        for x, y, w, h, area in stats[1:n].tolist():
            if area >= 20 and min(w, h) >= 4 and area >= 0.12 * w * h:
                boxes.append(((x + w / 2) / scale, (y + h / 2) / scale, w / scale, h / scale, int(area / scale**2)))
        for t in self._all.follow(boxes, now):
            if t.frames == 2 and not t.moved:
                x0, x1 = max(0, int((t.x - t.w / 2) * scale)), int((t.x + t.w / 2) * scale) + 1
                y0, y1 = max(0, int((t.y - t.h / 2) * scale)), int((t.y + t.h / 2) * scale) + 1
                if _stands_out(self._scene, x0, y0, x1, y1) > 1.3 * _stands_out(small, x0, y0, x1, y1):
                    # Not a thing but the place one has left: the empty scene shows it, this frame does not.
                    self._scene[y0:y1, x0:x1] = small[y0:y1, x0:x1]
                    del self._all.live[t.id]

    def name_new(self, img: np.ndarray) -> None:
        """Give names: at once to what looks like an earlier thing, by one look in the background to the rest."""
        ask: list[tuple[Thing, np.ndarray, np.ndarray]] = []
        live = list(self._all.live.values())
        flash = sum(not t.moved and t.name is None for t in live) > _FLASH  # the whole picture changed, nothing turned up
        for t in live:
            if t.name is not None or t.asked >= 3 or t.frames < 3 or _at_edge(t, img):
                continue
            if not t.moved:  # mostly a clock or a score: one look says so for that place
                if any(math.hypot(t.x - x, t.y - y) < 14 for x, y in self._dull):
                    t.name = NOTHING
                if flash or t.name is not None or t.frames < 8:
                    continue
            look = cv2.resize(_crop(t, img, 0.0), (_LOOK_PX, _LOOK_PX), interpolation=cv2.INTER_AREA).astype(np.float32)
            same = next((name for known, name in reversed(self._looks) if _same_look(known, look)), None)
            if same is not None:
                t.name = same
            elif self._busy < 3 and len(ask) < 4:
                t.asked += 1
                ask.append((t, _crop(t, img, 0.25), look))
        if ask and self._jev is not None:
            self._busy += 1
            self.asks += 1
            threading.Thread(target=self._ask, args=(ask,), name="thing-names", daemon=True).start()

    def _ask(self, ask: list[tuple[Thing, np.ndarray, np.ndarray]]) -> None:
        try:
            kinds = {**self.names, NOTHING: "none of these: a label, a shadow, an effect or something else"}
            images, questions = {}, {}
            for i, (_, crop, _) in enumerate(ask):
                f = max(1.0, 120 / max(crop.shape[:2]))
                images[f"thing{i}"] = cv2.resize(crop, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
                questions[f"q{i}"] = {"type": "choice", "instructions": f"What is the object in the middle of `thing{i}`?", "criteria": kinds}
            res = self._jev.ask({"context": self._task}, questions, images=images, timeout_s=1.5)
            for i, (t, _, look) in enumerate(ask):
                a = (res.get("answers") or {}).get(f"q{i}") or {}
                name = a.get("choice")
                p = float((a.get("probabilities") or {}).get(name, 0.0))
                if name == NOTHING and not t.moved:
                    self._dull = self._dull[-40:] + [(t.x, t.y)]
                if name in kinds and p >= (SURE if t.moved or name == NOTHING else SURE_IF_STILL):
                    t.name = name
                    self._looks.append((look, name))
                    self.known.add(name)
        finally:
            self._busy -= 1

    def spot(self, name: str, colour_blobs: list[dict[str, Any]], *, there_at_start: bool) -> list[dict[str, Any]]:
        """Every thing of one kind now, biggest first.

        `colour_blobs` are patches in the colour of the first example. They count for kinds that were on screen from
        the start (several may never have moved), and for every kind while nothing else is known about it, but never
        where a thing is that has another name.
        """
        live = list(self._all.live.values())
        named = [t for t in live if t.name == name and t.seen == self._now]
        if there_at_start or self.view_moves or name not in self.known:
            free = [b for b in colour_blobs if not any(t.name is not None and t.covers(b["cx"], b["cy"]) for t in live)]
            boxes: list[Box] = [(b["cx"], b["cy"], b["w"], b["h"], b["area"]) for b in free]
            named += self._by_colour.setdefault(name, Follower(self._ids)).follow(boxes, self._now)
        return [t.seen_as() for t in sorted(named, key=lambda t: -t.area)]


def _change(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    r, g, bl = cv2.split(cv2.absdiff(a, b))
    return cv2.max(cv2.max(r, g), bl)


def _stands_out(img: np.ndarray, x0: int, y0: int, x1: int, y1: int) -> float:
    """How much what is inside the box differs from what is right around it."""
    around = img[max(0, y0 - 3) : y1 + 3, max(0, x0 - 3) : x1 + 3].astype(np.int16)
    edge = np.concatenate([around[:2].reshape(-1, 3), around[-2:].reshape(-1, 3), around[:, :2].reshape(-1, 3), around[:, -2:].reshape(-1, 3)])
    return float(np.abs(img[y0:y1, x0:x1] - np.median(edge, axis=0)).mean())


def _same_look(a: np.ndarray, b: np.ndarray) -> bool:
    off = np.abs(a - b).max(axis=2)
    return float(off.mean()) < _SAME_LOOK and float(np.percentile(off, 92)) < 2.5 * _SAME_LOOK  # a circle has other corners than a square


def _at_edge(t: Thing, img: np.ndarray) -> bool:
    h, w = img.shape[:2]
    return t.x - t.w / 2 < 2 or t.y - t.h / 2 < 2 or t.x + t.w / 2 > w - 2 or t.y + t.h / 2 > h - 2


def _crop(t: Thing, img: np.ndarray, margin: float) -> np.ndarray:
    r = (0.5 + margin) * max(t.w, t.h)
    x0, y0 = int(max(0, t.x - r)), int(max(0, t.y - r))
    return img[y0 : int(t.y + r) + 1, x0 : int(t.x + r) + 1].copy()
