"""How true is what plans get from `api.spot`? Random little worlds whose truth is known, in simulated time, no model, no luck.

    python lab/eye_bench.py [worlds] [src folder of another version]

Every world mixes what hosted games and simulations do: patterned grounds, a clock and a legend in the same colours,
pieces that stood there from the start, lamps that flash in place, things that turn up later in one or several
colours, shots in the colour of who fires them, and pictures that move on only every 16 to 50 ms. The quick model is
played by an oracle that needs 0.15 s and is wrong once in twenty.
"""

from __future__ import annotations

import os
import pathlib
import sys
import threading
import time as real_time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from typing import Any

import cv2
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORLDS = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 48
SRC = sys.argv[2] if len(sys.argv) > 2 and sys.argv[1].isdigit() else os.environ.get("EYE_SRC", str(ROOT / "src"))
FIRST = int(os.environ.get("FIRST", "0"))  # other numbers are other worlds: tune on some, report on others
os.environ["EYE_SRC"] = SRC  # the worker processes measure the same version
sys.path.insert(0, SRC)

import live_reflex as lr  # noqa: E402
import word_sight as ws  # noqa: E402

try:
    import things as th

    th.Things
except (ModuleNotFoundError, AttributeError):  # a version from before there were things
    th = None  # type: ignore[assignment]

W, H, FPS, SECONDS = 480, 400, 80, 9.0
GRACE_S = 0.45  # a new thing may need this long to get its name
COLOURS = [(222, 70, 60), (70, 130, 235), (245, 200, 60), (90, 210, 120), (200, 110, 230), (250, 150, 60), (90, 225, 235), (245, 245, 240)]


class Clock:
    now = 100.0

    def monotonic(self) -> float:
        return Clock.now

    def sleep(self, _s: float) -> None:
        real_time.sleep(0.0005)


class Piece:
    def __init__(self, name: str, shape: str, colour: tuple[int, int, int], size: int, x: float, y: float, born: float = 0.0, v: tuple[float, float] = (0.0, 0.0), dies: float = 1e9) -> None:
        self.name, self.shape, self.colour, self.size, self.x0, self.y0, self.born, self.v, self.dies = name, shape, colour, size, x, y, born, v, dies
        self.flashes: list[float] = []
        self.turns: list[float] = []

    def at(self, t: float) -> tuple[float, float]:
        if not self.turns:
            return self.x0 + self.v[0] * (t - self.born), self.y0 + self.v[1] * (t - self.born)
        x, way, last = self.x0, 1.0, self.turns[0]
        for stop in [*self.turns[1:], 1e9]:  # walks to and fro from the first of its turns on
            if t <= last:
                break
            x += way * self.v[0] * (min(t, stop) - last)
            way, last = -way, stop
        return x, self.y0

    def speed(self, t: float) -> tuple[float, float] | None:
        """None where it is about to turn or has just turned: nobody can know it there."""
        if not self.turns:
            return self.v
        if t < self.turns[0] - 0.05:
            return 0.0, 0.0
        if any(-0.05 < t - k < 0.35 for k in self.turns):
            return None
        return (self.v[0] if sum(k <= t for k in self.turns) % 2 else -self.v[0]), 0.0

    def box(self) -> tuple[int, int]:
        return {"bar": (self.size * 6, self.size), "shot": (6, 14)}.get(self.shape, (self.size, self.size))


def draw(img: np.ndarray, p: Piece, t: float) -> None:
    (x, y), (w, h) = p.at(t), p.box()
    cx, cy, r = round(x), round(y), p.size // 2
    lit = any(0 <= t - f < 0.35 for f in p.flashes)
    col = tuple(min(255, int(0.25 * c + 200)) for c in p.colour) if lit else p.colour
    dark = tuple(int(0.45 * c) for c in col)
    if p.shape == "round":
        cv2.circle(img, (cx, cy), r, col, -1, cv2.LINE_AA)
        cv2.circle(img, (cx - r // 3, cy - r // 3), max(1, r // 4), (255, 255, 255), -1, cv2.LINE_AA)
    elif p.shape == "square":
        cv2.rectangle(img, (cx - r, cy - r), (cx + r, cy + r), col, -1)
        cv2.rectangle(img, (cx - r, cy - r), (cx + r, cy + r), dark, 2)
    elif p.shape == "triangle":
        cv2.fillPoly(img, [np.array([(cx, cy - r), (cx + r, cy + r), (cx - r, cy + r)])], col, cv2.LINE_AA)
    elif p.shape == "ship":  # a body and a cabin in another colour, like most characters
        cv2.fillPoly(img, [np.array([(cx, cy - r), (cx + r, cy + r), (cx, cy + r // 2), (cx - r, cy + r)])], col, cv2.LINE_AA)
        cv2.circle(img, (cx, cy + 1), max(2, r // 3), dark, -1, cv2.LINE_AA)
    elif p.shape == "bar":  # a wide faint band with a bright line in it
        part = img[max(0, cy - h // 2) : cy + h // 2, max(0, cx - w // 2) : cx + w // 2]
        part[:] = (0.6 * part + 0.4 * np.array(col)).astype(np.uint8)
        cv2.line(img, (cx - w // 2, cy), (cx + w // 2, cy), col, 3)
    else:
        cv2.rectangle(img, (cx - w // 2, cy - h // 2), (cx + w // 2, cy + h // 2), col, -1)


class World:
    def __init__(self, seed: int) -> None:
        r = self.rng = np.random.default_rng(seed)
        self.step = float(r.choice([1 / 60, 1 / 30, 1 / 20]))  # how often the page moves things on
        pal = [COLOURS[i] for i in r.permutation(len(COLOURS))]
        self.ground = self._ground(r)
        self.pieces: list[Piece] = []
        self.words: dict[str, str] = {}
        size = int(r.integers(22, 34))
        if r.random() < 0.8:
            me = Piece("me", "ship", pal[0], size + 4, float(r.integers(120, 360)), 360.0, v=(float(r.integers(90, 260)), 0.0))
            x, way, t = me.x0, 1.0, float(r.uniform(0.5, 1.5))
            while t < SECONDS:  # to and fro, and never off the picture
                me.turns.append(t)
                room = (W - 30 - x) if way > 0 else (x - 30)
                d = min(float(r.uniform(0.4, 1.1)), room / me.v[0])
                x, way, t = x + way * me.v[0] * d, -way, t + d
            self.add(me, "the ship I steer")
            if r.random() < 0.6:
                for k in np.arange(1.2, SECONDS, 0.7):
                    self.add(Piece("shot", "shot", pal[0], 14, me.at(k)[0], 335.0, k, (0.0, -330.0), k + 1.1), "a shot fired by the ship")
        if r.random() < 0.6:
            shape, several = str(r.choice(["round", "square"])), r.random() < 0.5
            n = int(r.integers(3, 9))
            for k in range(n):
                lamp = Piece("lamp", shape, pal[1 + (k % 3 if several else 0)], size, 60 + k * 360 / max(1, n - 1), 70.0)
                lamp.flashes = [float(f) for f in np.sort(r.uniform(0.8, SECONDS, 3))]
                self.add(lamp, "a lamp that can light up")
        if r.random() < 0.4:
            self.add(Piece("band", "bar", pal[5], 34, W / 2, 290.0), "the band things fall through")
        several = r.random() < 0.5
        shape = str(r.choice(["round", "triangle", "square"]))
        for k in np.cumsum(r.uniform(0.35, 0.9, 16)) + 0.5:
            bad = r.random() < 0.35
            self.add(
                Piece("bad" if bad else "good", {"round": "square", "square": "triangle", "triangle": "round"}[shape] if bad else shape, pal[6 if not several else 2 + int(r.integers(0, 5))] if not bad else pal[7 if not several else 2 + int(r.integers(0, 5))], size, float(r.integers(30, W - 30)), -20.0, float(k), (float(r.integers(-30, 30)), float(r.integers(90, 240)))),
                f"a {shape} thing that falls" if not bad else "a falling thing of another shape",
            )
        self.legend = [Piece("", shape, pal[6], size - 6, 60.0, 388.0), Piece("", "square", pal[2], size - 6, 220.0, 388.0)] if r.random() < 0.5 else []

    def add(self, p: Piece, word: str) -> None:
        self.pieces.append(p)
        self.words.setdefault(p.name, word)

    @staticmethod
    def _ground(r: np.random.Generator) -> np.ndarray:
        a, b = (np.array(r.integers(10, 75, 3) if r.random() < 0.7 else r.integers(150, 205, 3)) for _ in range(2))
        img = np.zeros((H, W, 3), np.uint8)
        kind = r.integers(0, 4)
        img[:] = a if kind != 1 else (a + (b - a) * 0.5 * np.linspace(0, 1, H)[:, None, None]).astype(np.uint8)
        if kind == 2:
            img[:, ::24] = np.clip(a + 22, 0, 255)
        if kind == 3:
            for y in range(0, H, 26):
                img[y] = np.clip(a + 24, 0, 255)
                for x in range((y // 26 % 2) * 26, W, 52):
                    img[y : y + 26, x] = np.clip(a + 24, 0, 255)
        return img

    def shown(self, t: float) -> tuple[np.ndarray, list[Piece], float]:
        t = np.floor(t / self.step + 1e-6) * self.step
        img = self.ground.copy()
        here = [p for p in self.pieces if p.born <= t < p.dies]
        for p in [q for q in here if q.shape == "bar"] + self.legend + [q for q in here if q.shape != "bar"]:
            draw(img, p, t)
        cv2.putText(img, f"SCORE {int(t * 3)}", (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (235, 235, 235), 1, cv2.LINE_AA)
        cv2.putText(img, f"{SECONDS - t:.1f}", (430, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (235, 235, 235), 1, cv2.LINE_AA)
        return img, here, t


class Oracle:
    """Answers like the quick model: where things are on a picture, and what a thing in a crop is."""

    available = True
    LATENCY_S = 0.15

    def __init__(self, world: World, seed: int) -> None:
        self.world, self.rng, self.t = world, np.random.default_rng(seed), 0.0
        self.places: dict[int, list[tuple[float, float, float]]] = {}
        self.waits: dict[int, float] = {}
        self.lock = threading.Lock()

    def _wait(self) -> None:
        me, self.waits[threading.get_ident()] = threading.get_ident(), Clock.now + self.LATENCY_S
        while Clock.now < self.waits[me]:
            real_time.sleep(0.0002)
        del self.waits[me]

    def let_finish(self) -> None:
        """Answers that are due are in before the next picture, however busy this machine is."""
        end = real_time.monotonic() + 5
        while any(until <= Clock.now for until in list(self.waits.values())) and real_time.monotonic() < end:
            real_time.sleep(0.0002)
        real_time.sleep(0.0004)

    def locate(self, img: np.ndarray, targets: dict[str, str], **_kw: Any) -> dict[str, Any]:
        t = self.t
        _, here, shown_at = self.world.shown(t)
        fresh, *_ = self.world.shown(t)
        if t > 0:
            self._wait()
        out: dict[str, Any] = {"_ok": True}
        for n in targets:
            out[n] = {"present": False, "p_present": 0.05, "cx": 0, "cy": 0, "x0": 0, "y0": 0, "x1": 0, "y1": 0, "w": 0, "h": 0}
            for p in here:
                (x, y), (w, h) = p.at(shown_at), p.box()
                if p.name != n or not (8 < x < W - 8 and 8 < y < H - 8):
                    continue
                r, c = int(y), int(x)
                if np.abs(img[r, c].astype(int) - fresh[r, c]).max() > 30:
                    continue  # painted over, or no longer there
                jx, jy, jw, jh = self.rng.normal(0, 1.2, 4)
                x0, y0, x1, y1 = (int(max(0, q)) for q in (x - w / 2 + jx, y - h / 2 + jy, x + w / 2 + jx + jw, y + h / 2 + jy + jh))
                out[n] = {"present": True, "p_present": 0.93, "cx": (x0 + x1) / 2, "cy": (y0 + y1) / 2, "x0": x0, "y0": y0, "x1": x1, "y1": y1, "w": x1 - x0, "h": y1 - y0}
                break
        return out

    def ask(self, _state: Any, questions: dict[str, Any], **_kw: Any) -> dict[str, Any]:
        out = {}
        for q, (x, y, t) in zip(questions, self.places.get(threading.get_ident(), [])):
            _, here, shown_at = self.world.shown(t)
            near = min(here, key=lambda p: np.hypot(p.at(shown_at)[0] - x, p.at(shown_at)[1] - y), default=None)
            name = near.name if near is not None and np.hypot(near.at(shown_at)[0] - x, near.at(shown_at)[1] - y) < 0.5 * max(near.box()) + 3 else "none_of_these"
            with self.lock:
                if self.rng.random() < 0.05:
                    name = str(self.rng.choice([*self.world.words, "none_of_these"]))
            out[q] = {"choice": name, "probabilities": {name: 0.9}}
        self._wait()
        return {"ok": True, "answers": out}

    def noul(self, *_a: Any, **_k: Any) -> dict[str, Any]:
        return {"ok": True}


def play(seed: int) -> dict[str, list[float]]:
    world, clock = World(seed), Clock()
    Clock.now = 100.0 + 50 * seed
    start = Clock.now
    oracle = Oracle(world, seed)
    ws.time = clock  # type: ignore[attr-defined]
    eye = None
    if th is not None:
        eye = th.Things(oracle, world.words, "")
        answer = eye._ask

        def told_where(ask: Any) -> None:
            oracle.places[threading.get_ident()] = [(t.x, t.y, oracle.t) for t, *_ in ask]
            answer(ask)

        eye._ask = told_where  # type: ignore[method-assign]
    sight = ws.WordSight(oracle, world.words, "", eye) if eye is not None else ws.WordSight(oracle, world.words, "")
    api = lr.ReflexAPI(None, None, "none", deadline=real_time.monotonic() + 900, stop_event=threading.Event(), judge_cache={}, sight=sight)  # type: ignore[arg-type]
    M: dict[str, list[float]] = defaultdict(list)
    ids: dict[int, int] = {}
    paths: dict[int, list[tuple[float, float, float]]] = defaultdict(list)
    for k in range(int(SECONDS * FPS)):
        t = k / FPS
        Clock.now, oracle.t = start + t, t
        img, here, shown_at = world.shown(t)
        if k == 0:
            found = sight.look(img)
            if hasattr(sight, "begin"):
                sight.begin(img, found)
        a = real_time.perf_counter()
        sight.offer(img)
        got = {n: api.spot(img, n) for n in world.words}
        M["ms"].append((real_time.perf_counter() - a) * 1e3)
        oracle.let_finish()
        if t < 0.3:
            continue
        for n, items in got.items():
            left = list(items)
            for p in (q for q in here if q.name == n):
                (x, y), (w, h) = p.at(shown_at), p.box()
                if not (w / 2 < x < W - w / 2 and h / 2 < y < H - h / 2):
                    near = [b for b in left if np.hypot(b["cx"] - x, b["cy"] - y) < max(w, h)]
                    left = [b for b in left if all(b is not c for c in near)]
                    continue
                best = min(left, key=lambda b: np.hypot(b["cx"] - x, b["cy"] - y), default=None)
                hidden = any(q is not p and q.shape != "bar" and np.hypot(q.at(shown_at)[0] - x, q.at(shown_at)[1] - y) < 0.45 * (max(q.box()) + max(w, h)) for q in here + world.legend)
                hit = best is not None and np.hypot(best["cx"] - x, best["cy"] - y) < max(9, 0.5 * min(w, h))
                if hit:
                    assert best is not None
                    left = [b for b in left if b is not best and not (abs(b["cx"] - x) < w / 2 and abs(b["cy"] - y) < h / 2)]
                on = shown_at - p.born if p.born > 0 else t
                if hidden or on < (GRACE_S if p.born > 0 else 0):
                    continue
                M["found " + n].append(float(hit))
                if not hit and eye is not None:  # what the eye knows about the place, to see why
                    at = [q for q in eye._all.live.values() if q.covers(x, y)]
                    why = "nothing seen there" if not at else f"{'whole' if at[0].w * at[0].h < 1.7 * w * h else 'melted'}, called {at[0].name}"
                    M[f"why {n}: {why}"].append(1.0)
                if hit:
                    assert best is not None
                    M["off px"].append(float(np.hypot(best["cx"] - x, best["cy"] - y)))
                    M["size"].append(abs(np.log2(max(1, best["w"] * best["h"]) / (w * h))))
                    if "id" in best:
                        M["new id"].append(float(ids.get(id(p), best["id"]) != best["id"]))
                        ids[id(p)] = best["id"]
                    v = p.speed(shown_at)
                    path = paths[id(p)]
                    path.append((t, best["cx"], best["cy"]))
                    if v is not None and max(map(abs, v)) > 40 and on > GRACE_S + 0.2:
                        if "vx" in best:
                            M["speed"].append(float(np.hypot(best["vx"] - v[0], best["vy"] - v[1]) / np.hypot(*v)))
                        else:  # what a plan works out itself from the last ten frames
                            (t0, x0, y0), (t1, x1, y1) = path[-min(10, len(path))], path[-1]
                            if 0 < t1 - t0 < 0.3:
                                M["speed"].append(float(np.hypot((x1 - x0) / (t1 - t0) - v[0], (y1 - y0) / (t1 - t0) - v[1]) / np.hypot(*v)))
            M["invented " + n].append(float(len(left)))
            M["first is wrong " + n].append(float(bool(items) and any(b is items[0] for b in left)))
    ws.time = real_time  # type: ignore[attr-defined]
    Clock.now += 10
    return M


def main() -> dict[str, float]:
    total: dict[str, list[float]] = defaultdict(list)
    with ProcessPoolExecutor(int(os.environ.get("JOBS", "6"))) as ex:
        for world in ex.map(play, range(FIRST, FIRST + WORLDS)):
            for name, v in world.items():
                total[name] += v
    say = lambda key: [v for k, vs in sorted(total.items()) if k.startswith(key) for v in vs]
    res = {"found": 100 * float(np.mean(say("found"))), "invented": float(np.mean(say("invented"))), "first is wrong": 100 * float(np.mean(say("first"))), "off px": float(np.median(total["off px"])), "size off": 100 * float(2 ** np.mean(total["size"]) - 1), "new id": 100 * float(np.mean(total["new id"] or [0])), "speed off": 100 * float(np.median(total["speed"])), "speed off 9 of 10": 100 * float(np.percentile(total["speed"], 90)), "ms": float(np.median(total["ms"]))}
    print(f"{WORLDS} worlds, {len(total['ms'])} pictures, {SRC}")
    for n in sorted({k.split(" ", 1)[1] for k in total if k.startswith("found")}):
        print(f"  {n:5s} found {100 * np.mean(total['found ' + n]):5.1f}%   invented per picture {np.mean(total['invented ' + n]):.2f}   first one wrong {100 * np.mean(total['first is wrong ' + n]):4.1f}%")
    for n, k in sorted(((n, len(v)) for n, v in total.items() if n.startswith("why ")), key=lambda q: -q[1])[:12] if "WHY" in os.environ else []:
        print(f"     missed {k:5d}x  {n[4:]}")
    print("  " + "   ".join(f"{k} {v:.2f}" if v < 10 else f"{k} {v:.0f}" for k, v in res.items()))
    return res


if __name__ == "__main__":
    main()
