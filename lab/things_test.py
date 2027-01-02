"""What plans may rely on when `api.spot` follows things instead of colours (src/things.py)."""

from __future__ import annotations

import pathlib
import sys
import threading
import time
from typing import Any

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import live_reflex as lr
import word_sight as ws
from things import NOTHING, Things

RED, BLUE, GOLD = (210, 60, 50), (50, 90, 210), (230, 180, 40)
NAMES = {"round": "a round parcel", "square": "a square parcel"}


def _belt(*things: tuple[str, float, float, tuple[int, int, int]], clock: int = 0) -> np.ndarray:
    """A patterned scene in which the colour of a parcel says nothing about what it is."""
    img = np.zeros((300, 500, 3), np.uint8)
    img[:] = (190, 170, 140)
    img[:, ::40] = (150, 130, 100)
    img[10:22, 440 : 446 + clock % 5 * 8] = (30, 30, 30)  # a clock whose digits keep changing
    yy, xx = np.mgrid[:300, :500]
    for shape, x, y, rgb in things:
        r = np.hypot(xx - x, yy - y) if shape == "round" else np.maximum(abs(xx - x), abs(yy - y))
        img[r <= 14] = rgb
    return img


class _Eye:
    """Stands in for the model: tells a round crop from a square one by its corners."""

    available = True

    def __init__(self) -> None:
        self.asked = 0

    def ask(self, _state: Any, questions: dict[str, Any], *, images: dict[str, np.ndarray], **_kw: Any) -> dict[str, Any]:
        out = {}
        for q in questions:
            self.asked += 1
            c = images["thing" + q[1:]]
            mid = c[c.shape[0] // 2, c.shape[1] // 2].astype(int)
            full = float((np.abs(c.astype(int) - mid).max(axis=2) < 20).sum()) / max(c.shape[:2]) ** 2
            kind = NOTHING if mid.max() < 40 else "square" if full > 0.33 else "round"  # takes an empty place for a square
            out[q] = {"choice": kind, "probabilities": {kind: 0.97}}
        return {"ok": True, "answers": out}


def _at(things: list[dict[str, Any]], *xs: float) -> bool:
    return len(things) == len(xs) and all(abs(t["cx"] - x) < 4 for t, x in zip(sorted(things, key=lambda t: t["cx"]), xs))


def _settle(w: Things) -> None:
    end = time.monotonic() + 2
    while w._busy and time.monotonic() < end:
        time.sleep(0.005)


def _play(w: Things, frames: Any, start: int, count: int) -> None:
    for k in range(start, start + count):
        w.step(frames(k), k / 60)
        w.name_new(frames(k))
        _settle(w)


def test_kind_is_what_a_thing_is_not_its_colour() -> None:
    eye = _Eye()
    w = Things(eye, NAMES, "sort the parcels")
    frames = lambda k: _belt(("square", 20 + 3 * k, 150, RED), ("round", -100 + 3 * k, 150, RED), ("square", -220 + 3 * k, 150, BLUE), ("round", -340 + 3 * k, 150, GOLD), clock=k // 20)
    _play(w, frames, 0, 140)
    squares, rounds = (w.spot(n, [], there_at_start=False) for n in ("square", "round"))
    assert _at(squares, 197, 437), squares  # and not the place the first one left
    assert _at(rounds, 77, 317), rounds
    assert all(abs(t["vx"] - 180) < 25 and abs(t["vy"]) < 10 for t in squares + rounds), squares + rounds
    before = {t["id"]: t["cx"] for t in squares}
    _play(w, frames, 140, 5)
    after = {t["id"]: t["cx"] for t in w.spot("square", [], there_at_start=False)}
    assert after.keys() == before.keys() and all(after[i] > before[i] for i in before), "an id must stay with its thing"
    assert eye.asked <= 20, f"{eye.asked} looks for four parcels and a clock"


def test_a_named_thing_that_stops_is_still_there_and_gone_when_it_leaves() -> None:
    w = Things(_Eye(), NAMES, "")
    _play(w, lambda k: _belt(("square", 40 + 4 * min(k, 30), 100, BLUE)), 0, 240)  # three seconds standing still
    here = w.spot("square", [], there_at_start=False)
    assert len(here) == 1 and abs(here[0]["cx"] - 160) < 3, here
    _play(w, lambda _k: _belt(), 240, 30)
    assert w.spot("square", [], there_at_start=False) == []


def test_the_speed_is_true_when_the_page_moves_things_in_jumps() -> None:
    """Frames every 10 ms, the picture moves every 40 ms: between two frames the speed is nothing or four times too high."""
    w = Things(_Eye(), NAMES, "")
    at = lambda k: 40 + 0.15 * 40 * (k // 4)  # 150 px/s in jumps of 6
    off = []
    for k in range(170):
        x = at(k) if k < 120 else at(120) - (at(k) - at(120))
        w.step(_belt(("square", x, 60, BLUE)), k / 100)
        t = next(iter(w._all.live.values()), None)
        if t is not None and 40 <= k < 120:
            off.append(abs(t.vx - 150) / 150)
    assert max(off) < 0.15, f"off by up to {max(off):.0%}"
    assert next(iter(w._all.live.values())).vx < -120, "did not notice that it turned round"


def test_what_sets_off_from_a_known_place_is_what_stood_there() -> None:
    for hop in (4, 60):  # walks off, or is gone with one jump
        w = Things(_Eye(), {**NAMES, "me": "the thing I steer"}, "")
        start = _belt(("square", 200, 250, BLUE))
        w.homes = [("me", (185, 235, 216, 266), start[235:266, 185:216].copy())]
        mine = lambda k: 200 + (4 * max(0, k - 5) if hop == 4 else 60 * (k > 5) + 2 * max(0, k - 6))
        _play(w, lambda k: _belt(("square", mine(k), 250, BLUE), ("square", 40 + 3 * k, 60, GOLD)), 0, 40)
        assert _at(w.spot("square", [], there_at_start=False), 157), "my own piece was taken for one of the parcels"
        assert any(t.name == "me" and abs(t.x - mine(39)) < 4 for t in w._all.live.values()), [(t.name, t.x) for t in w._all.live.values()]


def test_what_is_fired_from_a_place_is_not_what_stands_there() -> None:
    w = Things(_Eye(), {**NAMES, "me": "the thing I steer"}, "")
    me = ("round", 200, 250, BLUE)
    w.homes = [("me", (185, 235, 216, 266), _belt(me)[235:266, 185:216].copy())]
    _play(w, lambda k: _belt(me, ("square", 200, 250 - 5 * max(0, k - 5), GOLD)) if k > 11 else _belt(me), 0, 42)
    assert w._all.live and not any(t.name == "me" for t in w._all.live.values()), "what was fired got the name of who fired it"


def test_colour_helps_only_where_nothing_better_is_known() -> None:
    w = Things(_Eye(), NAMES, "")
    frames = lambda k: _belt(("round", 40 + 3 * k, 60, RED), ("square", 300, 200, RED))
    _play(w, frames, 0, 40)
    printed = {"cx": 300.0, "cy": 200.0, "w": 29, "h": 29, "area": 841}
    flying = {"cx": 157.0, "cy": 60.0, "w": 29, "h": 29, "area": 640}
    assert len(w.spot("square", [printed, flying], there_at_start=True)) == 2, "what was there at the start is found by its colour alone"
    assert _at(w.spot("round", [printed, flying], there_at_start=False), 157), "a printed example was taken for a thing"
    _play(w, lambda k: _belt(("round", 40 + 3 * k, 60, RED), ("square", 300, 200, RED), ("round", 40 + 3 * (k - 38), 250, RED)), 40, 2)
    fresh = {"cx": 49.0, "cy": 250.0, "w": 29, "h": 29, "area": 640}
    assert _at(w.spot("round", [printed, fresh], there_at_start=False), 49, 163), "a new one in a known colour had to wait for its look"


def test_a_moving_view_hands_back_to_colour() -> None:
    w = Things(_Eye(), NAMES, "")
    rng = np.random.default_rng(1).integers(0, 255, (300, 900, 3), np.uint8)
    for k in range(20):
        w.step(rng[:, 8 * k : 8 * k + 500], k / 60)
    blob = [{"cx": 50.0, "cy": 50.0, "w": 20, "h": 20, "area": 300}]
    assert w.view_moves and [t["cx"] for t in w.spot("square", blob, there_at_start=False)] == [50.0]


def test_two_that_touch_are_two_again_by_their_colour() -> None:
    w = Things(_Eye(), NAMES, "")
    _play(w, lambda k: _belt(("square", 40 + 3 * k, 60, BLUE), ("square", 480 - 3 * k, 60, BLUE)), 0, 70)
    frames = lambda _k: _belt(("square", 244, 60, BLUE), ("square", 272, 60, BLUE))
    _play(w, frames, 70, 2)
    apart = [{"cx": 244.0, "cy": 60.0, "w": 29, "h": 29, "area": 800}, {"cx": 272.0, "cy": 60.0, "w": 29, "h": 29, "area": 800}]
    assert _at(w.spot("square", apart, there_at_start=False), 244, 272), w.spot("square", apart, there_at_start=False)


def test_what_is_taken_is_not_given_out_twice() -> None:
    w = Things(_Eye(), NAMES, "")
    _play(w, lambda k: _belt(("round", 40 + 3 * k, 60, RED)), 0, 30)
    me = {"cx": 127.0, "cy": 60.0, "w": 29, "h": 29}
    assert w.spot("round", [], there_at_start=False, taken=[me]) == []
    small = {"cx": 127.0, "cy": 55.0, "w": 5, "h": 12, "area": 60}
    w.known = set()
    assert len(w.spot("shot", [small], there_at_start=False, taken=[me])) == 1, "a shot in front of who fired it was swallowed"


def test_variable_length_obstacles_of_same_kind_are_both_kept() -> None:
    """A short top pillar (h=90) and tall bottom pillar (h=268) sharing width must both be kept once either is named."""
    from things import _fits_extent

    assert _fits_extent(68, 91, 75, 268), "3x shorter top pillar was wrongly filtered out"
    assert _fits_extent(68, 265, 70, 90), "3x taller bottom pillar was wrongly filtered out"
    assert not _fits_extent(8, 10, 75, 268), "tiny HUD speck wrongly matched a pillar"
    assert not _fits_extent(5, 12, 28, 28), "narrow shot wrongly matched a 28x28 enemy"


def test_plans_get_it_through_spot() -> None:
    eye = _Eye()
    sight = ws.WordSight(None, NAMES, "", Things(eye, NAMES, ""))

    class _Page:
        k = 0

        def sense_frame(self, **_kw: Any) -> tuple[np.ndarray, dict[str, Any]]:
            self.k += 1
            return _belt(("square", 20 + 2 * self.k, 150, RED if self.k < 90 else BLUE)), {}

    api = lr.ReflexAPI(_Page(), None, "none", deadline=time.monotonic() + 20, stop_event=threading.Event(), judge_cache={}, sight=sight)  # type: ignore[arg-type]
    img, got = np.zeros((1, 1, 3), np.uint8), []
    for _ in range(60):
        img, _meta = api.frame()
        got = api.spot(img, "square")
        time.sleep(0.004)
    assert len(got) == 1 and abs(got[0]["cx"] - 140) < 4 and got[0]["vx"] > 0 and api.seen["square"], got
    assert api.spot(img, "round") == []


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("PASS", name[5:])
    print("ALL THINGS TESTS PASSED")
