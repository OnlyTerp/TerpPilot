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

import cv2
import numpy as np

from things import Things, stands_out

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


def word_key(name: Any) -> str:
    """How a name is kept: a plan may say "gold line" or "gold-line", and its code asks for exactly those words."""
    key = re.sub(r"\W+", "_", str(name).strip())[:32]
    return f"_{key[:31]}" if key[:1].isdigit() else key


class Seen(dict):
    """First sightings by name, found under the name as the plan wrote it."""

    def __getitem__(self, name: Any) -> Any:
        return super().__getitem__(word_key(name))

    def __contains__(self, name: Any) -> bool:
        return super().__contains__(word_key(name))

    def get(self, name: Any, default: Any = None) -> Any:
        return super().get(word_key(name), default)


def clean_names(raw: Any) -> dict[str, str]:
    """Keep what a model returned as `look_for` only if it is a small map of short names to descriptions."""
    if not isinstance(raw, dict):
        return {}
    out: dict[str, str] = {}
    for name, desc in raw.items():
        name, desc = word_key(name), " ".join(str(desc).split())[:160]
        if name.strip("_") and desc:
            out.setdefault(name, desc)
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
        self._first: np.ndarray | None = None
        self._frame: np.ndarray | None = None
        self._given: dict[str, list[dict[str, Any]]] = {}  # what was given out for this frame
        self._ours: dict[str, list[dict[str, Any]]] = {}  # where the ones from the start were seen last
        self._homes: list[tuple[str, tuple[int, int, int, int], np.ndarray]] = []  # where things of a name stood at the start
        self.names = clean_names(names)
        self._task = task
        self.seen: dict[str, dict[str, Any] | None] = Seen({n: None for n in self.names})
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
            if self._first is not None:  # overlooked in the first picture, or new: from now on its place is known too
                at = self._box(self.seen[name])
                self.looks_of[name] = [self._with_picture(img, self.seen[name] or {}, at)]
                self._homes = [*self._homes, (name, at, self.looks_of[name][0]["part"])]
            found.append(name)
        return found

    def _example(self, img: np.ndarray, box: dict[str, Any], rgb: tuple[int, int, int]) -> dict[str, Any]:
        part = img[max(0, box["y0"]) : box["y1"], max(0, box["x0"]) : box["x1"]].astype(np.int16)
        return {
            "x": box["cx"], "y": box["cy"], "w": box["w"], "h": box["h"], "rgb": rgb,
            "area": int((np.abs(part - np.array(rgb, dtype=np.int16)).max(axis=2) <= TOL).sum()),
            "at_s": round(time.monotonic() - self._t0, 2),
        }  # fmt: skip

    def begin(self, img: np.ndarray, found: list[str]) -> None:
        """The game's first picture. Its named things may come in several looks: find the rest off-thread, one by one."""
        self.at_start, self._first = set(found), img.copy()
        boxes = {n: self._box(self.seen[n]) for n in found if self.seen[n]}
        self.looks_of = {n: [self._with_picture(img, self.seen[n] or {}, boxes[n])] for n in boxes}
        self._homes = []
        for n, b in boxes.items():
            self._settle(n, b, img)
        if boxes and self._jev is not None:
            threading.Thread(target=self._find_rest, args=(img.copy(), boxes), name="find-rest", daemon=True).start()

    def _find_rest(self, img: np.ndarray, boxes: dict[str, tuple[int, int, int, int]]) -> None:
        left, ask = img.copy(), list(self.names)
        for box in boxes.values():
            _cover(left, box)
        for _ in range(MANY):
            if not ask:
                return
            res = self._jev.locate(left, {n: self.names[n] for n in ask}, context=self._task, present_thresh=PRESENT, timeout_s=1.5)
            for name in list(ask):
                b = res.get(name) or {}
                size = 1.0
                need_p = SURE_OF_MORE if name in boxes else PRESENT
                if name in boxes:
                    x0, y0, x1, y1 = boxes[name]
                    size = b.get("w", 0) * b.get("h", 0) / max(1, (x1 - x0) * (y1 - y0))
                if not b.get("present") or float(b.get("p_present", 0.0)) < need_p or not 1 / 2.2 < size < 2.2:
                    ask.remove(name)
                    continue
                box = (b["x0"], b["y0"], b["x1"], b["y1"])
                _cover(left, box)
                rgb = telling_colour(img, box)
                if name not in boxes:  # overlooked at first, among everything else
                    if rgb is None:
                        ask.remove(name)
                        continue
                    boxes[name] = box
                    self.seen[name] = self._example(img, b, rgb)
                    self.looks_of[name] = [self._with_picture(img, self.seen[name] or {}, box)]
                    self.at_start = self.at_start | {name}
                self._settle(name, box, img)
                if rgb is not None and all(max(abs(c - k) for c, k in zip(rgb, e["rgb"])) > TOL for e in self.looks_of[name]):
                    self.looks_of[name] = [*self.looks_of[name], self._with_picture(img, self._example(img, b, rgb), box)]

    def _settle(self, name: str, box: tuple[int, int, int, int], img: np.ndarray) -> None:
        """A thing of the first picture has its place here. What sets off from it later is that thing."""
        self._homes = [*self._homes, (name, box, img[box[1] : box[3], box[0] : box[2]].copy())]
        if self.things is not None:
            self.things.homes = self._homes

    @staticmethod
    def _with_picture(img: np.ndarray, e: dict[str, Any], box: tuple[int, int, int, int]) -> dict[str, Any]:
        part = img[box[1] : box[3], box[0] : box[2]].copy()
        mask = (np.abs(part.astype(np.int16) - np.array(e["rgb"], dtype=np.int16)).max(axis=2) <= TOL).astype(np.uint8)
        n, _, stats, mid = cv2.connectedComponentsWithStats(mask, connectivity=4)
        k = 1 + int(np.argmax(stats[1:, 4])) if n > 1 else 0
        rim = np.concatenate([part[:1].reshape(-1, 3), part[-1:].reshape(-1, 3), part[:, :1].reshape(-1, 3), part[:, -1:].reshape(-1, 3)])
        stands_out = float(np.abs(part - np.median(rim, axis=0)).mean()) if part.size else 0.0
        return {**e, "part": part, "near": min(24.0, 0.5 * stands_out), "patch": (int(stats[k][2]), int(stats[k][3]), float(mid[k][0]), float(mid[k][1]))}

    @staticmethod
    def _box(e: dict[str, Any] | None) -> tuple[int, int, int, int]:
        e = e or {"x": 0, "y": 0, "w": 0, "h": 0}
        return max(0, int(e["x"] - e["w"] / 2)), max(0, int(e["y"] - e["h"] / 2)), int(e["x"] + e["w"] / 2) + 1, int(e["y"] + e["h"] / 2) + 1

    def spot(self, img: np.ndarray, name: str, find: Callable[..., list[dict[str, Any]]]) -> list[dict[str, Any]]:
        """Everything of one kind in this frame, surest first. `find(img, rgb, tol=, min_area=)` gives the patches of a colour.

        What was there at the start comes first: its places and colours were learned in peace. What it takes is not
        given out under a word that came later, even where that has the same colour (a shot and who fires it).
        """
        name = word_key(name)
        if self._frame is not img:
            self._frame, self._given = img, {}
        if name not in self._given:
            self._given[name] = self._spot(img, name, find)
        return self._given[name]

    def _spot(self, img: np.ndarray, name: str, find: Callable[..., list[dict[str, Any]]]) -> list[dict[str, Any]]:
        first = self.seen.get(name)
        if not first:
            return []
        patches: list[dict[str, Any]] = []
        for e in self.looks_of.get(name, [first]):
            for b in find(img, tuple(e["rgb"]), tol=TOL, min_area=max(6, int(e["area"] * MIN_SHARE))):
                if not any(abs(b["cx"] - o["cx"]) < (b["w"] + o["w"]) / 2 and abs(b["cy"] - o["cy"]) < (b["h"] + o["h"]) / 2 for o in patches if o["look"] is not e):
                    patches.append({**b, "look": e})
        if self.things is None:
            return sorted(patches, key=lambda b: -b["area"])
        if name in self.looks_of and (name in self.at_start or name not in self.things.known):
            patches, in_place = self.standing(img, name, patches)
            there = self.things.spot(name, patches, there_at_start=True, in_place=in_place, later=self.things.known - self.at_start)
            return self._same_ones_first(name, there)
        taken: list[dict[str, Any]] = []
        for other in self.at_start - {name}:
            taken += self.spot(img, other, find)[: sum(n == other for n, _, _ in self._homes)]
        return self.things.spot(name, _whole_things(patches), there_at_start=False, taken=taken)

    def _same_ones_first(self, name: str, there: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """What was there at the start comes first in the list, and it is the one that was there a moment ago."""
        many = sum(n == name for n, _, _ in self._homes)
        rest, first, still = list(there), [], []
        for was in self._ours.get(name, []):
            near = min(rest, key=lambda b: (b["id"] != was["id"], abs(b["cx"] - was["cx"]) + abs(b["cy"] - was["cy"])), default=None)
            if near is not None and (near["id"] == was["id"] or abs(near["cx"] - was["cx"]) + abs(near["cy"] - was["cy"]) < 2.5 * max(was["w"], was["h"])):
                rest = [b for b in rest if b is not near]
                first.append(near)
                still.append(near)
            else:
                still.append(was)
        while len(still) < many and rest:
            first.append(rest.pop(0))
            still.append(first[-1])
        self._ours[name] = still
        return first + rest

    def standing(self, img: np.ndarray, name: str, patches: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
        """Where things of a kind from the first picture are now, and whether all still stand in their first place.

        `patches` are all patches in one of their colours.

        What still looks as it did in its first place is there, whatever else has its colour. Patches count for what
        has left its place, and until then only if they do not move and look like an example. Where the picture is the
        same as at the start there is only scenery or another thing, unless it looks like an example. Being inside the
        place of a thing proves nothing: a ball rolls along a beam.
        """
        here = [(n, box) for n, box, then in self._homes if _unchanged(img, box, then)]
        out, used = [], []
        for n, box in here:
            if n == name:
                own = max((p for p in patches if _inside(p, box)), key=lambda p: p["area"], default=None)
                x0, y0, x1, y1 = box
                if own is not None and own["w"] * own["h"] >= 0.5 * (x1 - x0) * (y1 - y0):
                    out.append(own)
                else:
                    out.append({"cx": (x0 + x1) / 2, "cy": (y0 + y1) / 2, "w": x1 - x0, "h": y1 - y0, "area": (x1 - x0) * (y1 - y0)})
                used.append(own)
        mine, others = [box for n, box in here if n == name], [box for n, box in here if n != name]
        free = []
        for p in patches:
            if any(p is o for o in used):
                continue
            if self._as_at_start(img, p):
                if any(_inside(p, box) for box in mine + others) or not any(_like(img, p, e) for e in self.looks_of[name]):
                    continue
            free.append(p)
        in_place = len(mine) == sum(n == name for n, _, _ in self._homes)
        if in_place:
            free = self._further_ones(img, name, free, mine)
        free = _whole_things(free)
        right = [{**p, "sure": True} for p in free if _right_size(p)]
        many = sum(n == name for n, _, _ in self._homes)
        if right and many > 0 and len(right) + len(out) >= many:
            free = right  # the rest is something small in the same colour, a shot of its own for instance
        else:
            free = right + [p for p in free if not _right_size(p)]
        # A lamp that lights up no longer looks as it did, yet it is the same lamp in the same place. A moving thing
        # that already rolled away into `free` (e.g. a bead rolling along a beam) has NOT lit up in its old box, even
        # when the beam behind its start box still stands out against the background.
        for n, box, then in self._homes:
            x0, y0, x1, y1 = box
            if n == name and name in self.at_start and (n, box) not in here and then.shape[0] > 4 and then.shape[1] > 4:
                cx, cy, w, h = (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0
                left = len(out) + len(right) >= many or any(
                    abs(p["cx"] - cx) < (p["w"] + w) / 2 and abs(p["cy"] - cy) < (p["h"] + h) / 2 for p in free
                )
                if not left and not in_place and stands_out(img, x0, y0, x1, y1) >= 0.6 * stands_out_then(then):
                    off = float(np.abs(img[y0:y1, x0:x1].astype(np.int16) - then).mean())
                    out.append({"cx": cx, "cy": cy, "w": w, "h": h, "area": w * h, "changed": off})
                    mine.append(box)
        if not in_place and len(mine) == many:
            free, in_place = self._further_ones(img, name, free, mine), True
        return sorted(out, key=lambda p: -p["area"]) + free, in_place

    def _further_ones(self, img: np.ndarray, name: str, patches: list[dict[str, Any]], places: list[tuple[int, int, int, int]]) -> list[dict[str, Any]]:
        """While all stand in their places, what moves is something else, and a patch in such a place is part of what stands there."""
        return [
            p for p in patches
            if any(_like(img, p, e) for e in self.looks_of[name])
            and not any(_inside(p, box) for box in places)
            and not (self.things is not None and self.things.moves_at(p["cx"], p["cy"]))
        ]  # fmt: skip

    def _as_at_start(self, img: np.ndarray, p: dict[str, Any]) -> bool:
        if self._first is None or self._first.shape != img.shape:
            return False
        x0, y0 = max(0, int(p["cx"] - p["w"] / 2)), max(0, int(p["cy"] - p["h"] / 2))
        box = (x0, y0, x0 + max(3, int(p["w"])), y0 + max(3, int(p["h"])))
        return _unchanged(img, box, self._first[box[1] : box[3], box[0] : box[2]], 6.0)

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


def _right_size(p: dict[str, Any]) -> bool:
    e = p.get("look") or {}
    if "part" not in e:
        return True
    h, w = e["part"].shape[:2]
    return p["w"] == w and p["h"] == h or 0.4 < (p["w"] * p["h"]) / max(1, e["patch"][0] * e["patch"][1]) < 2.5


def stands_out_then(part: np.ndarray) -> float:
    return stands_out(part, 2, 2, part.shape[1] - 2, part.shape[0] - 2)


def _whole_things(patches: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Patches as the things they are part of, biggest first.

    The telling colour may be a small part of a thing: the bright line in a band, the wing of a kite. Where that part
    sits and how big the whole is was seen with the first example; a patch of that size stands for a whole thing.
    """
    out: list[dict[str, Any]] = []
    for p in sorted(patches, key=lambda p: -p["area"]):
        e = p.get("look") or {}
        if "part" in e:
            h, w = e["part"].shape[:2]
            pw, ph, px, py = e["patch"]
            if pw * ph < 0.5 * w * h and max(p["w"] / pw, pw / p["w"], p["h"] / ph, ph / p["h"]) < 1.6:
                p = {**p, "cx": p["cx"] - px + w / 2, "cy": p["cy"] - py + h / 2, "w": w, "h": h}
        if not any(abs(p["cx"] - o["cx"]) < o["w"] / 2 and abs(p["cy"] - o["cy"]) < o["h"] / 2 and o.get("look") is p.get("look") for o in out):
            out.append(p)
    return out


def _inside(p: dict[str, Any], box: tuple[int, int, int, int]) -> bool:
    return box[0] <= p["cx"] < box[2] and box[1] <= p["cy"] < box[3]


def _like(img: np.ndarray, p: dict[str, Any], e: dict[str, Any]) -> bool:
    """Does the place around this patch look like the example, colours and shape?"""
    if not 1 / 1.6 < (p["w"] * p["h"]) / max(1, e["patch"][0] * e["patch"][1]) < 1.6:
        return False
    then = e["part"]
    x0, y0 = round(p["cx"] - e["patch"][2]), round(p["cy"] - e["patch"][3])
    now = img[max(0, y0) : y0 + then.shape[0], max(0, x0) : x0 + then.shape[1]]
    return now.shape == then.shape and float(np.abs(now.astype(np.int16) - then).mean()) < e["near"]


def _unchanged(img: np.ndarray, box: tuple[int, int, int, int], then: np.ndarray, less_than: float = 12.0) -> bool:
    now = img[box[1] : box[3], box[0] : box[2]]
    return now.shape == then.shape and now.size > 0 and float(np.abs(now.astype(np.int16) - then).mean()) < less_than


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
    changes = 0
    while not found and nearly_empty(frame[0]) and time.monotonic() < until:
        time.sleep(0.03)
        try:
            fresh = grab()
        except Exception:
            continue
        same_size = fresh[0].shape == frame[0].shape
        if same_size and int((np.abs(fresh[0][::2, ::2].astype(np.int16) - frame[0][::2, ::2].astype(np.int16)).max(axis=2) > 24).sum()) < 12:
            continue
        frame = fresh
        changes += 1
        if look is None:
            break
        found = look(frame[0])
        if changes >= 2:
            break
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
