"""Plain words in, pixels out: lets code that was written before anything was visible start on the first frame.

A plan made before a task starts knows from the text WHAT it will meet ("a falling stone") but not what that looks
like. It names those kinds in words; the moment the task starts one look (~0.1 s) finds each of them and the colour
that tells it apart. Kinds that are not on screen yet are looked for again, off-thread, until they turn up.
"""

from __future__ import annotations

import re
import threading
import time
from typing import Any, Callable

import numpy as np

from things import Things

MAX_NAMES = 8
PRESENT = 0.45
LOOK_EVERY_S = 0.35
MAX_LOOKS = 80
_SAME_THING_IOU = 0.6
_FOREGROUND = 36  # channel difference to the surroundings from which a pixel belongs to the thing
TOL = 30
MANY = 12  # of one kind are looked for one by one
SURE_OF_MORE = 0.75  # the first one of a kind was asked for and is likely there, a further one need not be
MIN_SHARE = 0.3  # of the first example's area; smaller patches in the same colour are mostly letters and specks
START_SCREEN_SHARE = 0.02  # start screens measured 0.004-0.005 of the picture apart from its main colour, games 0.010 and up
START_SCREEN_S = 1.5


def clean_names(raw: Any) -> dict[str, str]:
    """Keep what a model returned as `look_for` only if it is a small map of short names to descriptions."""
    if not isinstance(raw, dict):
        return {}
    out: dict[str, str] = {}
    for name, desc in raw.items():
        name, desc = str(name).strip(), " ".join(str(desc).split())[:160]
        if re.fullmatch(r"[A-Za-z_]\w{0,31}", name) and desc:
            out[name] = desc
        if len(out) == MAX_NAMES:
            break
    return out


def telling_colour(img: np.ndarray, box: tuple[int, int, int, int]) -> tuple[int, int, int] | None:
    """The colour inside `box` that best finds this thing again: common in it, rare outside it."""
    H, W = img.shape[:2]
    x0, y0, x1, y1 = max(0, box[0]), max(0, box[1]), min(W, box[2]), min(H, box[3])
    if x1 - x0 < 2 or y1 - y0 < 2:
        return None
    px0, py0, px1, py1 = max(0, x0 - 6), max(0, y0 - 6), min(W, x1 + 6), min(H, y1 + 6)
    around = np.ones((py1 - py0, px1 - px0), dtype=bool)
    around[y0 - py0 : y1 - py0, x0 - px0 : x1 - px0] = False
    ring = img[py0:py1, px0:px1][around]
    inside = img[y0:y1, x0:x1].reshape(-1, 3).astype(np.int16)
    ground = np.median(ring if len(ring) else inside, axis=0)
    thing = inside[np.abs(inside - ground).max(axis=1) > _FOREGROUND]
    if len(thing) < 4:
        return None
    buckets, which, counts = np.unique(thing // 24, axis=0, return_inverse=True, return_counts=True)
    which = which.reshape(-1)
    whole = img[::2, ::2].astype(np.int16)
    best, best_score = None, -1.0
    for k in np.argsort(-counts)[:4]:
        if counts[k] < 0.12 * len(thing):
            continue
        rgb = np.median(thing[which == k], axis=0)
        everywhere = 4.0 * float((np.abs(whole - rgb).max(axis=2) <= 26).sum())
        here = float((np.abs(inside - rgb).max(axis=1) <= 26).sum())
        score = here / max(here, everywhere) * (counts[k] / len(thing)) ** 0.5
        if score > best_score:
            best, best_score = rgb, score
    return None if best is None else (int(best[0]), int(best[1]), int(best[2]))


def _iou(a: dict[str, Any], b: dict[str, Any]) -> float:
    w = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
    h = min(a["y1"], b["y1"]) - max(a["y0"], b["y0"])
    if w <= 0 or h <= 0:
        return 0.0
    return w * h / max(1.0, a["w"] * a["h"] + b["w"] * b["h"] - w * h)


class WordSight:
    """`seen[name]` is `{x, y, w, h, rgb, at_s}` in frame pixels, or None while no such thing has been found."""

    def __init__(self, jev: Any, names: dict[str, str], task: str, things: Things | None = None) -> None:
        self._jev = jev
        self.things = things
        self.at_start: set[str] = set()  # kinds that were on the first picture of the game
        self.looks_of: dict[str, list[dict[str, Any]]] = {}  # one example for every colour a kind was seen in
        self._homes: list[tuple[str, tuple[int, int, int, int], np.ndarray]] = []  # where things of a name stood at the start
        self.names = clean_names(names)
        self._task = task
        self.seen: dict[str, dict[str, Any] | None] = {n: None for n in self.names}
        self.looks = 0
        self._t0 = time.monotonic()
        self._last_look = 0.0
        self._running = threading.Lock()

    def missing(self) -> list[str]:
        return [n for n, v in self.seen.items() if v is None]

    def look(self, img: np.ndarray, *, timeout_s: float = 1.5) -> list[str]:
        """Find what is still missing in `img` now; returns the names found."""
        ask = self.missing()
        if not ask or self._jev is None:
            return []
        self.looks += 1
        self._last_look = time.monotonic()
        res = self._jev.locate(
            img, {n: self.names[n] for n in ask}, context=self._task, present_thresh=PRESENT, timeout_s=timeout_s
        )
        if not res.get("_ok"):
            return []
        hits = sorted(
            ((n, res[n]) for n in ask if isinstance(res.get(n), dict) and res[n].get("present")),
            key=lambda kv: -float(kv[1].get("p_present", 0.0)),
        )
        found: list[str] = []
        taken: list[dict[str, Any]] = []
        for name, box in hits:
            # One thing cannot be two kinds: the surer name keeps it, the other is looked for again.
            if any(_iou(box, other) > _SAME_THING_IOU for other in taken):
                continue
            rgb = telling_colour(img, (box["x0"], box["y0"], box["x1"], box["y1"]))
            if rgb is None:
                continue
            taken.append(box)
            self.seen[name] = self._example(img, box, rgb)
            found.append(name)
        return found

    def _example(self, img: np.ndarray, box: dict[str, Any], rgb: tuple[int, int, int]) -> dict[str, Any]:
        patch = img[max(0, box["y0"]) : box["y1"], max(0, box["x0"]) : box["x1"]].astype(np.int16)
        return {
            "x": box["cx"], "y": box["cy"], "w": box["w"], "h": box["h"], "rgb": rgb,
            "area": int((np.abs(patch - np.array(rgb, dtype=np.int16)).max(axis=2) <= TOL).sum()),
            "at_s": round(time.monotonic() - self._t0, 2),
        }  # fmt: skip

    def begin(self, img: np.ndarray, found: list[str]) -> None:
        """The game's first picture. Its named things may come in several looks: find the rest off-thread, one by one."""
        self.at_start = set(found)
        boxes = {n: self._box(self.seen[n]) for n in found if self.seen[n]}
        self.looks_of = {n: [dict(self.seen[n] or {})] for n in boxes}
        self._homes = [(n, b, img[b[1] : b[3], b[0] : b[2]].copy()) for n, b in boxes.items()]
        if boxes and self._jev is not None:
            threading.Thread(target=self._find_rest, args=(img.copy(), boxes), name="find-rest", daemon=True).start()

    def _find_rest(self, img: np.ndarray, boxes: dict[str, tuple[int, int, int, int]]) -> None:
        left, ask = img.copy(), dict(boxes)
        for box in boxes.values():
            _cover(left, box)
        for _ in range(MANY):
            if not ask:
                return
            res = self._jev.locate(left, {n: self.names[n] for n in ask}, context=self._task, present_thresh=SURE_OF_MORE, timeout_s=1.5)
            for name in list(ask):
                b = res.get(name) or {}
                x0, y0, x1, y1 = boxes[name]
                size = b.get("w", 0) * b.get("h", 0) / max(1, (x1 - x0) * (y1 - y0))
                if not b.get("present") or not 1 / 2.2 < size < 2.2:
                    del ask[name]
                    continue
                box = (b["x0"], b["y0"], b["x1"], b["y1"])
                _cover(left, box)
                self._homes = [*self._homes, (name, box, img[box[1] : box[3], box[0] : box[2]].copy())]
                rgb = telling_colour(img, box)
                if rgb is not None and all(max(abs(c - k) for c, k in zip(rgb, e["rgb"])) > TOL for e in self.looks_of[name]):
                    self.looks_of[name] = [*self.looks_of[name], self._example(img, b, rgb)]

    @staticmethod
    def _box(e: dict[str, Any] | None) -> tuple[int, int, int, int]:
        e = e or {"x": 0, "y": 0, "w": 0, "h": 0}
        return max(0, int(e["x"] - e["w"] / 2)), max(0, int(e["y"] - e["h"] / 2)), int(e["x"] + e["w"] / 2) + 1, int(e["y"] + e["h"] / 2) + 1

    def belongs_elsewhere(self, img: np.ndarray, name: str, x: float, y: float) -> bool:
        """Is this patch part of a thing with another name that still stands where it stood at the start?"""
        for other, (x0, y0, x1, y1), then in self._homes:
            if other != name and x0 <= x < x1 and y0 <= y < y1:
                now = img[y0:y1, x0:x1]
                if now.shape == then.shape and float(np.abs(now.astype(np.int16) - then).mean()) < 12:
                    return not any(n == name and a0 <= x < a1 and b0 <= y < b1 for n, (a0, b0, a1, b1), _ in self._homes)
        return False

    def offer(self, img: np.ndarray) -> None:
        """Call with every frame: follows the things in it and starts a look in the background when one is due."""
        if self.things is not None:
            self.things.step(img, time.monotonic())
            self.things.name_new(img)
            for name in self.things.known:
                if self.seen.get(name) is None:
                    self._first_of(name, img)
        if (
            self.looks >= MAX_LOOKS
            or time.monotonic() - self._last_look < LOOK_EVERY_S
            or not self.missing()
            or not self._running.acquire(blocking=False)
        ):
            return
        self._last_look = time.monotonic()
        frame = img.copy()

        def run() -> None:
            try:
                self.look(frame)
            except Exception:
                pass
            finally:
                self._running.release()

        threading.Thread(target=run, name="word-sight", daemon=True).start()

    def _first_of(self, name: str, img: np.ndarray) -> None:
        for t in self.things.spot(name, [], there_at_start=False) if self.things is not None else []:
            box = (int(t["cx"] - t["w"] / 2), int(t["cy"] - t["h"] / 2), int(t["cx"] + t["w"] / 2), int(t["cy"] + t["h"] / 2))
            rgb = telling_colour(img, box)
            if rgb is not None:
                self.seen[name] = {
                    "x": t["cx"], "y": t["cy"], "w": t["w"], "h": t["h"], "rgb": rgb, "area": t["area"],
                    "at_s": round(time.monotonic() - self._t0, 2),
                }  # fmt: skip
                return


def _cover(img: np.ndarray, box: tuple[int, int, int, int]) -> None:
    """Paint over a thing with what is beside it, so that the next look finds another one."""
    x0, y0, x1, y1 = max(0, box[0] - 2), max(0, box[1] - 2), box[2] + 3, box[3] + 3
    beside = np.concatenate([img[y0:y1, max(0, x0 - 2) : x0 + 1].reshape(-1, 3), img[y0:y1, x1 : x1 + 3].reshape(-1, 3)])
    img[y0:y1, x0:x1] = np.median(beside, axis=0) if len(beside) else 0


def _share_apart(a: np.ndarray, b: np.ndarray) -> float:
    return float((np.abs(a[::2, ::2].astype(np.int16) - b).max(axis=2) > 24).mean())


def nearly_empty(img: np.ndarray) -> bool:
    """A start or loading screen: one flat colour with at most a few words on it."""
    middle = np.median(img[::2, ::2].reshape(-1, img.shape[2]), axis=0).astype(np.int16)
    return _share_apart(img, middle) < START_SCREEN_SHARE


def first_game_picture(
    frame: Any, grab: Callable[[], Any], look: Callable[[np.ndarray], list[str]] | None, wait_s: float = START_SCREEN_S
) -> tuple[Any, list[str]]:
    """Pages often paint "press start" or "loading" before the game: wait that out instead of planning on it.

    `frame` and what `grab` returns are `(picture, meta)`. A picture on which `look` finds something is the game,
    however little is on it; without that only a nearly empty one is waited out, and never longer than `wait_s`.
    """
    found = look(frame[0]) if look is not None else []
    until = time.monotonic() + wait_s
    while not found and nearly_empty(frame[0]) and time.monotonic() < until:
        time.sleep(0.03)
        try:
            fresh = grab()
        except Exception:
            continue
        same_size = fresh[0].shape == frame[0].shape
        if same_size and _share_apart(fresh[0], frame[0][::2, ::2].astype(np.int16)) < 0.005:
            continue
        frame = fresh
        if look is None:
            break
        found = look(frame[0])
    return frame, found


class Unnamed:
    """Things on a canvas that none of a plan's words cover, told apart by colour: one word can have several looks."""

    _MIN_SHARE = 0.25  # of the usual size of named things; smaller patches are letters and specks
    _SAME_COLOUR = 44
    _MOVED_PX = 3.0

    def __init__(self, sight: WordSight) -> None:
        import survival_cerebellum as _sc  # its tracker follows many small things per frame in under a millisecond

        self._sight = sight
        self._tracker = _sc.CanvasPerception(max_entities=48)
        self._kinds: list[np.ndarray] = []
        self._start: dict[int, tuple[float, float]] = {}
        self._moved: set[int] = set()

    def _kind(self, rgb: np.ndarray) -> int:
        for k, known in enumerate(self._kinds):
            if np.abs(known - rgb).max() <= self._SAME_COLOUR:
                return k
        self._kinds.append(rgb)
        return len(self._kinds) - 1

    def find(self, img: np.ndarray, now: float) -> list[dict[str, Any]]:
        named = [v for v in self._sight.seen.values() if v]
        least = self._MIN_SHARE * float(np.median([v["area"] for v in named])) if named else 40.0
        tracks = self._tracker.step(img, now, self_id=None, self_rgb=None, self_pred_pos=None, self_radius=12.0)["tracks"]
        self._start = {t.id: self._start.get(t.id, (t.x, t.y)) for t in tracks}
        self._moved &= self._start.keys()
        out = []
        for t in tracks:
            x0, y0 = self._start[t.id]
            if max(abs(t.x - x0), abs(t.y - y0)) >= self._MOVED_PX:
                self._moved.add(t.id)
            rgb = np.array(t.rgb, dtype=np.float64)
            if t.area < least or any(np.abs(np.array(v["rgb"]) - rgb).max() <= self._SAME_COLOUR for v in named):
                continue
            out.append(
                {
                    "cx": round(t.x, 1), "cy": round(t.y, 1), "vx": round(t.vx, 1), "vy": round(t.vy, 1),
                    "w": round(t.w), "h": round(t.h), "area": int(t.area), "kind": self._kind(rgb), "still": t.id not in self._moved,
                }
            )
        return out
