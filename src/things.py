"""Object permanence for canvases: a thing turns up, gets one look, and keeps its name for as long as it exists.

A name bound to a colour breaks as soon as one kind comes in several colours, or a colour is there to mislead. Here
the empty scene is remembered instead. Whatever differs from it is a thing, followed from frame to frame; things
of the same colour, size and shape are one kind. What a kind is called gets asked off-thread, its first three members
vote, and every later one has its name at once.
"""

from __future__ import annotations

import itertools
import math
import threading
from collections import deque
from collections.abc import Iterable, Iterator
from typing import Any

import cv2
import numpy as np

NOTHING = "none_of_these"
APART = 26  # channel difference to the empty scene from which a pixel belongs to a thing
SETTLE_S = 0.6  # what has not changed for this long is scenery
MOVED_PX = 4.0
SURE = 0.5
SURE_IF_STILL = 0.85
VOTES = 3
ASK_AGAIN_S = 0.12
_WORK_PX = 360  # longest side the scene is compared at
_MAX_SHARE = 0.35  # more of the picture changing than this is the view moving, not things in it
_LOST_S = 0.25
_SPEED_S = 0.25  # of its path are used for the speed: from frame to frame it is off by half
STOPPED_S = 0.15  # without a move, and a thing stands still
_FLASH = 5
_SAME_COLOUR = 34


_NEAR = np.ones((3, 3), np.uint8)

Box = tuple[float, float, float, float, int, float, float]  # centre x and y, width, height, pixels, middle of its pixels x and y


class Kind:
    """What things of one colour, size and shape are called."""

    def __init__(self, colour: np.ndarray, w: float, h: float, fill: float) -> None:
        self.colour, self.w, self.h, self.fill = colour, w, h, fill
        self.asked = 0
        self.asked_at = -9.0
        self.votes: dict[str, float] = {}
        self.name: str | None = None

    def fits(self, colour: np.ndarray, w: float, h: float, fill: float) -> bool:
        return (
            float(np.abs(self.colour - colour).max()) <= _SAME_COLOUR
            and max(w / self.w, self.w / w, h / self.h, self.h / h) <= 1.3
            and abs(self.fill - fill) <= 0.12  # a disc fills 0.79 of its box, a square all of it, a triangle half
        )

    def vote(self, answer: dict[str, Any], sure: float) -> None:
        for name, p in (answer.get("probabilities") or {}).items():
            self.votes[name] = self.votes.get(name, 0.0) + float(p)
        best = max(self.votes, key=lambda n: self.votes[n], default=None)
        if best is not None and self.votes[best] >= sure * sum(self.votes.values()):
            self.name = best


class Thing:
    __slots__ = ("id", "x", "y", "w", "h", "area", "vx", "vy", "x0", "y0", "w0", "h0", "born", "seen", "frames", "moved", "kind", "from_home", "path", "back", "changed")

    def __init__(self, id_: int, box: Box, now: float) -> None:
        self.id, self.born, self.seen, self.frames = id_, now, now, 1
        self.x, self.y, self.w, self.h, self.area, mx, my = box
        self.x0, self.y0, self.w0, self.h0 = self.x, self.y, self.w, self.h
        self.vx = self.vy = 0.0
        self.moved = False
        self.changed, self.back = 0.0, 0
        self.path: deque[tuple[float, float, float]] = deque([(now, mx, my)], maxlen=60)
        self.kind: Kind | None = None
        self.from_home: str | None = None  # what stood where this turned up: it is that, set in motion

    @property
    def name(self) -> str | None:
        return self.from_home or (self.kind.name if self.kind is not None else None)

    def walk(self, now: float, mx: float, my: float) -> None:
        """Speed from a straight line through the last stretch of its path.

        Pages often move things in jumps, 30-60 ms apart, while frames are read every 10: only the moments at which it
        had moved say how fast it is. The middle of its pixels moves smoothly, its edges do not.
        """
        last, x, y = self.path[-1]
        if abs(mx - x) + abs(my - y) < 0.4:
            if now - last > STOPPED_S:
                self.vx = self.vy = 0.0
                self.path = deque([(now, x, y)], maxlen=self.path.maxlen)
            return
        self.path.append((now, mx, my))
        self.back = self.back + 1 if (mx - x) * self.vx + (my - y) * self.vy < 0 else 0
        if self.back == 2:  # it turned round: how it moved before says nothing now
            self.path = deque(list(self.path)[-3:], maxlen=self.path.maxlen)
        while len(self.path) > 3 and now - self.path[1][0] >= _SPEED_S:
            self.path.popleft()
        n = len(self.path)
        mt = sum(q[0] for q in self.path) / n
        spread = sum((q[0] - mt) ** 2 for q in self.path)
        min_span = 0.055 if (n < 3 or self.back >= 2) else 0.025
        if spread > 0 and now - self.path[0][0] >= min_span:
            nvx = sum((q[0] - mt) * q[1] for q in self.path) / spread
            nvy = sum((q[0] - mt) * q[2] for q in self.path) / spread
            if math.hypot(nvx, nvy) <= 1800.0:
                self.vx, self.vy = nvx, nvy

    def is_whole(self) -> bool:
        """One thing, not several that touch."""
        return self.kind is not None and self.w * self.h <= 1.5 * self.kind.w * self.kind.h

    def doing(self) -> str:
        """What one picture of it cannot show."""
        if not self.moved:
            return "It has not moved since it turned up."
        dx, dy = self.x - self.x0, self.y - self.y0
        ways = [w for w, on in (("up", dy < -0.4 * abs(dx)), ("down", dy > 0.4 * abs(dx)), ("left", dx < -0.4 * abs(dy)), ("right", dx > 0.4 * abs(dy))) if on]
        return f"It turned up during the task and is moving {' and '.join(ways)}."

    def seen_as(self) -> dict[str, Any]:
        """The form in which plans get it."""
        return {
            "id": self.id, "cx": round(self.x, 1), "cy": round(self.y, 1), "vx": round(self.vx, 1), "vy": round(self.vy, 1),
            "w": round(self.w, 1), "h": round(self.h, 1), "area": self.area, "changed": round(self.changed),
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
            t, (x, y, w, h, area, mx, my) = self.live[tid], boxes[i]
            t.x, t.y, t.w, t.h, t.area, t.seen = x, y, w, h, area, now
            t.walk(now, mx, my)
            t.frames += 1
            t.moved = t.moved or max(abs(x - t.x0), abs(y - t.y0)) >= MOVED_PX
            here[i] = t
        # Pass 2 (unmatched tracks/boxes only): extend reach for fast moving targets gated by area/shape/direction
        pairs2 = []
        for tid, t in self.live.items():
            if tid in taken:
                continue
            dt = now - t.seen
            if dt <= 0.0 or dt > 0.25:
                continue
            base_r = max(14.0, 0.8 * max(t.w, t.h))
            ext_r = base_r + min(22.0, 280.0 * min(dt, 0.08))
            spd = math.hypot(t.vx, t.vy)
            for i, b in enumerate(boxes):
                if i in here:
                    continue
                bw, bh, barea = b[2], b[3], b[4]
                if t.area > 0 and not (0.5 * t.area <= barea <= 2.0 * t.area):
                    continue
                if max(bw / max(1.0, t.w), t.w / max(1.0, bw), bh / max(1.0, t.h), t.h / max(1.0, bh)) > 1.5:
                    continue
                dx_raw, dy_raw = b[0] - t.x, b[1] - t.y
                d_pred = math.hypot(b[0] - t.x - t.vx * dt, b[1] - t.y - t.vy * dt)
                if d_pred > ext_r:
                    continue
                if spd >= 30.0:
                    d_raw = math.hypot(dx_raw, dy_raw)
                    if d_raw > 1e-3 and (dx_raw * t.vx + dy_raw * t.vy) / (d_raw * spd) < 0.7:
                        continue
                pairs2.append((d_pred, tid, i))
        for _, tid, i in sorted(pairs2):
            if tid in taken or i in here:
                continue
            taken.add(tid)
            t, (x, y, w, h, area, mx, my) = self.live[tid], boxes[i]
            t.x, t.y, t.w, t.h, t.area, t.seen = x, y, w, h, area, now
            t.walk(now, mx, my)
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
        self.homes: list[tuple[str, tuple[int, int, int, int], np.ndarray]] = []  # name, place and picture of what was there at the start
        self.asks = 0
        self.view_moves = False
        self._kinds: list[Kind] = []
        self._ids = itertools.count(1)
        self._all = Follower(self._ids)
        self._by_colour: dict[str, Follower] = {}
        self._scene: np.ndarray | None = None
        self._last = self._calm = self._differs = np.zeros((0, 0))
        self._scale = 1.0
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
        n, _, stats, middle = cv2.connectedComponentsWithStats(mask, connectivity=8)
        boxes: list[Box] = []
        for (x, y, w, h, area), (mx, my) in zip(stats[1:n].tolist(), middle[1:n].tolist()):
            if area >= 9 and min(w, h) >= 3 and area >= 0.12 * w * h:
                boxes.append(((x + w / 2) / scale, (y + h / 2) / scale, w / scale, h / scale, int(area / scale**2), (mx + 0.5) / scale, (my + 0.5) / scale))
        self._differs, self._scale = mask, scale
        for t in self._all.follow(boxes, now):
            if t.frames in (2, 7, 20) and t.kind is None and not t.moved:
                x0, x1 = max(0, int((t.x - t.w / 2) * scale)), int((t.x + t.w / 2) * scale) + 1
                y0, y1 = max(0, int((t.y - t.h / 2) * scale)), int((t.y + t.h / 2) * scale) + 1
                if stands_out(self._scene, x0, y0, x1, y1) > 1.3 * stands_out(small, x0, y0, x1, y1):
                    # Not a thing but the place one has left: the empty scene shows it, this frame does not.
                    self._scene[y0:y1, x0:x1] = small[y0:y1, x0:x1]
                    del self._all.live[t.id]

    def _set_off(self, t: Thing, img: np.ndarray) -> str | bool:
        """The name of what stood at a place that is empty now, if this is it; True while that is not clear yet."""
        unclear = False
        for name, (x0, y0, x1, y1), then in self.homes:
            if _stands(img, (x0, y0, x1, y1), then):
                continue  # what came from here is something else, a shot for instance
            filled = stands_out(img, x0, y0, x1, y1) / max(1.0, stands_out(then, 2, 2, then.shape[1] - 2, then.shape[0] - 2))
            beside = abs(t.x0 - (x0 + x1) / 2) <= (t.w0 + x1 - x0) / 2 + 4 and abs(t.y0 - (y0 + y1) / 2) <= (t.h0 + y1 - y0) / 2 + 4
            size = t.w * t.h / max(1, (x1 - x0) * (y1 - y0))
            apart = abs(t.x - (x0 + x1) / 2) >= (t.w + x1 - x0) / 2 or abs(t.y - (y0 + y1) / 2) >= (t.h + y1 - y0) / 2
            if beside and apart and filled < 0.35 and 0.5 <= size <= 2.5:
                return name
            # Until the two have parted nobody can say. A lamp that lit up has not gone anywhere, its place stays filled.
            unclear = unclear or (beside and not apart and t.frames < 40)
            r, c = max(0, round(t.y - (y1 - y0) / 2)), max(0, round(t.x - (x1 - x0) / 2))
            here = img[r : r + then.shape[0], c : c + then.shape[1]]
            if filled < 0.35 and 0.5 <= size <= 2.0 and here.shape == then.shape and float(np.abs(here.astype(np.int16) - then).mean()) < 20:
                return name
        return unclear

    def name_new(self, img: np.ndarray) -> None:
        """Put every new thing with its kind and ask, in the background, what kinds without a clear name are."""
        ask: list[tuple[Thing, Kind, np.ndarray]] = []
        live = [t for t in self._all.live.values() if t.seen == self._now]
        flash = sum(not t.moved and t.kind is None for t in live) > _FLASH  # the whole picture changed, nothing turned up
        for t in live:
            if t.frames < (3 if t.moved else 8) or _at_edge(t, img):
                continue
            if t.from_home is not None:
                if all(_stands(img, box, then) for name, box, then in self.homes if name == t.from_home):
                    t.from_home = None  # it was only covered for a moment, and this is something else
                continue
            if t.kind is None and t.moved and self.homes:
                was = self._set_off(t, img)
                if was:
                    if isinstance(was, str):
                        t.from_home = was
                        k = self._kind_of(t, img)  # known by its look from now on, should it be lost from sight
                        k.name, k.asked = was, VOTES
                    continue
            if t.kind is None:
                if not t.moved and any(x0 <= t.x < x1 and y0 <= t.y < y1 for _, (x0, y0, x1, y1), _ in self.homes):
                    continue  # what stood here from the start looks different now, no more than that
                if not t.moved and (flash or any(math.hypot(t.x - x, t.y - y) < 14 for x, y in self._dull)):
                    continue  # mostly a clock or a score: one look says so for that place
                t.kind = self._kind_of(t, img)
            elif t.frames == 12 and not t.is_whole():
                t.kind = self._kind_of(t, img)  # at first only its edge was there
            k = t.kind
            if k.asked < VOTES and self._busy < 2 and len(ask) < 4 and self._now - k.asked_at > ASK_AGAIN_S and t.is_whole():
                k.asked, k.asked_at = k.asked + 1, self._now
                ask.append((t, k, _crop(t, img, 0.25)))
        if ask and self._jev is not None:
            self._busy += 1
            self.asks += 1
            threading.Thread(target=self._ask, args=(ask,), name="thing-names", daemon=True).start()

    def _kind_of(self, t: Thing, img: np.ndarray) -> Kind:
        k = self._scale
        x0, y0 = max(0, int((t.x - t.w / 2) * k)), max(0, int((t.y - t.h / 2) * k))
        inside = self._differs[y0 : int((t.y + t.h / 2) * k) + 1, x0 : int((t.x + t.w / 2) * k) + 1] > 0
        part = self._last[y0 : y0 + inside.shape[0], x0 : x0 + inside.shape[1]][inside]
        look = (part.mean(axis=0) if len(part) else np.zeros(3), t.w, t.h, t.area / max(1.0, t.w * t.h))
        kind = next((known for known in self._kinds if known.fits(*look)), None)
        if kind is None:
            kind = Kind(*look)
            self._kinds.append(kind)
        return kind

    def _ask(self, ask: list[tuple[Thing, Kind, np.ndarray]]) -> None:
        answers: dict[str, Any] = {}
        try:
            kinds = {**self.names, NOTHING: "none of these: a label, a shadow, an effect or something else"}
            images, questions = {}, {}
            for i, (t, _, crop) in enumerate(ask):
                f = max(1.0, 120 / max(crop.shape[:2]))
                images[f"thing{i}"] = cv2.resize(crop, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
                questions[f"q{i}"] = {"type": "choice", "instructions": f"What is the object in the middle of `thing{i}`? {t.doing()}", "criteria": kinds}
            answers = self._jev.ask({"context": self._task}, questions, images=images, timeout_s=1.5).get("answers") or {}
        finally:
            for i, (t, kind, _) in enumerate(ask):
                if f"q{i}" not in answers:
                    kind.asked -= 1
                    continue
                kind.vote(answers[f"q{i}"], SURE if t.moved else SURE_IF_STILL)
                if kind.name == NOTHING and not t.moved:
                    self._dull = self._dull[-40:] + [(t.x, t.y)]
            self.known = {k.name for k in self._kinds if k.name is not None} - {NOTHING}
            self._busy -= 1

    def spot(
        self, name: str, patches: list[dict[str, Any]], *, there_at_start: bool, in_place: bool = False, later: Iterable[str] = (), taken: Iterable[dict[str, Any]] = ()
    ) -> list[dict[str, Any]]:
        """Every thing of one kind now.

        `patches` are in the colours of its examples, best first. What was there at the start has been seen in peace,
        so its colours are right, and unlike a thing it cannot melt into what it touches: they decide, except where a
        whole thing of a kind that came `later` passes in the same colour. While all that was there still stands
        `in_place`, a thing that moves in under the same name is a further one.
        For kinds that turn up later the things decide; a patch adds to them where nothing has a name yet, unless it
        is part of the scenery (a legend shows the same colours). Nothing that is `taken` is one of them.
        """
        live = [] if self.view_moves else [t for t in self._all.live.values() if t.seen == self._now]
        named = [t for t in live if t.name == name]
        if there_at_start:
            whole = [t for t in live if t.name in later and t.is_whole()]
            patches = [b for b in patches if (b.get("sure") and not in_place) or not any(t.covers(b["cx"], b["cy"]) and b["area"] <= t.area for t in whole)]
            named = [t for t in named if in_place and t.moved and not any(t.covers(b["cx"], b["cy"]) for b in patches)]
        else:
            held = list(taken)
            named = [t for t in named if not any(_same_place(t.x, t.y, t.w, t.h, o) for o in held)]
            patches = [b for b in patches if not any(_same_place(b["cx"], b["cy"], b["w"], b["h"], o) for o in held)]
            if name in self.known and not self.view_moves:
                sizes = [(k.w, k.h) for k in self._kinds if k.name == name]
                patches = [
                    b for b in patches
                    if self._is_news(b["cx"], b["cy"]) and any(_fits_extent(b["w"], b["h"], w, h) for w, h in sizes)
                ]  # fmt: skip
                # Two that touch are one thing, but still two patches.
                named = [t for t in named if t.is_whole() or not any(t.covers(b["cx"], b["cy"]) for b in patches)]
                there = named + [t for t in live if t.name not in (None, NOTHING, name)]
                patches = [b for b in patches if not any(t.covers(b["cx"], b["cy"]) for t in there)]
        boxes: list[Box] = [(b["cx"], b["cy"], b["w"], b["h"], b["area"], b["cx"], b["cy"]) for b in patches]
        found = self._by_colour.setdefault(name, Follower(self._ids)).follow(boxes, self._now)
        for t, b in zip(found, patches):
            t.changed = float(b.get("changed", 0.0))
        if there_at_start:
            return [t.seen_as() for t in found + sorted(named, key=lambda t: -t.area)]
        return [t.seen_as() for t in sorted(named + found, key=lambda t: -t.area)]

    def moves_at(self, x: float, y: float) -> bool:
        return not self.view_moves and any(t.moved and t.seen == self._now and t.covers(x, y) for t in self._all.live.values())

    def _is_news(self, x: float, y: float) -> bool:
        r, c = int(y * self._scale), int(x * self._scale)
        return bool(self._differs[max(0, r - 1) : r + 2, max(0, c - 1) : c + 2].any())


def _change(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    r, g, bl = cv2.split(cv2.absdiff(a, b))
    return cv2.max(cv2.max(r, g), bl)


def stands_out(img: np.ndarray, x0: int, y0: int, x1: int, y1: int) -> float:
    """How much what is inside the box differs from what is right around it."""
    inner = img[y0:y1, x0:x1]
    if inner.size == 0:
        return 0.0
    around = img[max(0, y0 - 3) : y1 + 3, max(0, x0 - 3) : x1 + 3].astype(np.int16)
    edge = np.concatenate([around[:2].reshape(-1, 3), around[-2:].reshape(-1, 3), around[:, :2].reshape(-1, 3), around[:, -2:].reshape(-1, 3)])
    return 0.0 if edge.size == 0 else float(np.abs(inner - np.median(edge, axis=0)).mean())


def _fits_extent(bw: float, bh: float, kw: float, kh: float) -> bool:
    """Matches a known kind's size, allowing variable-length bars/pillars/walls along one axis."""
    if min(bw, bh) < 6:
        return False
    rw = max(bw / max(1.0, kw), kw / max(1.0, bw))
    rh = max(bh / max(1.0, kh), kh / max(1.0, bh))
    return (rw < 1.9 and rh < 6.0) or (rh < 1.9 and rw < 6.0)


def _same_place(x: float, y: float, w: float, h: float, o: dict[str, Any]) -> bool:
    """Is this the same thing as `o`, or a part of it? Something small in front of it is not."""
    return abs(x - o["cx"]) < o["w"] / 2 and abs(y - o["cy"]) < o["h"] / 2 and w * h >= 0.35 * o["w"] * o["h"]


def _stands(img: np.ndarray, box: tuple[int, int, int, int], then: np.ndarray) -> bool:
    """Does this place look as it did?"""
    now = img[box[1] : box[3], box[0] : box[2]]
    return now.shape != then.shape or float(np.abs(now.astype(np.int16) - then).mean()) < 12


def _at_edge(t: Thing, img: np.ndarray) -> bool:
    h, w = img.shape[:2]
    return t.x - t.w / 2 < 2 or t.y - t.h / 2 < 2 or t.x + t.w / 2 > w - 2 or t.y + t.h / 2 > h - 2


def _crop(t: Thing, img: np.ndarray, margin: float) -> np.ndarray:
    r = (0.5 + margin) * max(t.w, t.h)
    x0, y0 = int(max(0, t.x - r)), int(max(0, t.y - r))
    return img[y0 : int(t.y + r) + 1, x0 : int(t.x + r) + 1].copy()
