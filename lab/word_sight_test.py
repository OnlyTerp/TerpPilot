"""Plain words in, pixels out: what a plan may rely on when it starts on the first frame (src/word_sight.py)."""

from __future__ import annotations

import pathlib
import sys
import time
from typing import Any

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import live_reflex
import word_sight as ws

GROUND, WHITE, ORANGE, BLUE, BROWN = (10, 20, 30), (240, 240, 230), (250, 150, 40), (90, 220, 250), (150, 100, 80)


def _scene(*things: tuple[int, int, tuple[int, int, int]]) -> np.ndarray:
    img = np.full((300, 400, 3), GROUND, dtype=np.uint8)
    img[8:20, 10:120:2] = WHITE  # a line of score text in the same white as the character
    for x, y, rgb in things:
        img[y - 12 : y + 12, x - 12 : x + 12] = rgb
    return img


class _Eye:
    """Stands in for the model: knows where each name is, or that it is not there."""

    def __init__(self, where: dict[str, tuple[int, int, float]]) -> None:
        self.where, self.asked = where, []

    def locate(self, img: Any, targets: dict[str, str], **_kw: Any) -> dict[str, Any]:
        self.asked.append(sorted(targets))
        out: dict[str, Any] = {"_ok": True}
        for n in targets:
            x, y, p = self.where.get(n, (0, 0, 0.0))
            out[n] = {"present": p > 0, "p_present": p, "cx": x, "cy": y, "x0": x - 14, "y0": y - 14, "x1": x + 14, "y1": y + 14, "w": 28, "h": 28}
        return out


def test_binds_names_and_colours_on_the_first_frame() -> None:
    img = _scene((200, 250, WHITE), (80, 90, BLUE))
    img[244:250, 194:206] = ORANGE  # the character has a small orange part; its white is also in the score text
    eye = _Eye({"me": (200, 250, 0.9), "good": (80, 90, 0.9)})
    s = ws.WordSight(eye, {"me": "the thing I steer", "good": "a blue spark", "bad": "a falling stone"}, "task")
    assert s.look(img) and s.missing() == ["bad"]
    assert s.seen["good"]["rgb"] == BLUE and (s.seen["good"]["x"], s.seen["good"]["y"]) == (80, 90)
    blobs = live_reflex.VisionKit.color_blobs(img, s.seen["me"]["rgb"], tol=30)
    assert blobs and max(blobs, key=lambda b: b["area"])["cy"] > 200, "the chosen colour leads to the score text"
    api = live_reflex.ReflexAPI(None, None, "none", deadline=time.monotonic() + 9, stop_event=__import__("threading").Event(), judge_cache={}, sight=s)  # type: ignore[arg-type]
    both = _scene((200, 250, WHITE), (80, 90, BLUE), (330, 60, BLUE))
    assert sorted(round(b["cx"] / 10) for b in api.spot(both, "good")) == [8, 33], "one example must find all of its kind"
    assert api.spot(both, "bad") == [] and api.spot(both, "never named") == []
    assert all(b["cy"] > 200 for b in api.spot(img, "me")), "letters in the same colour were not left out"
    print("PASS binds_names_and_colours_on_the_first_frame")


def test_fills_in_what_turns_up_later_without_stopping_the_loop() -> None:
    eye = _Eye({"me": (200, 250, 0.9)})
    s = ws.WordSight(eye, {"me": "the thing I steer", "bad": "a falling stone"}, "task")
    s.look(_scene((200, 250, WHITE)))
    cfg = {"seen": s.seen}
    assert cfg["seen"]["bad"] is None
    eye.where["bad"] = (300, 40, 0.8)
    later = _scene((200, 250, WHITE), (300, 40, BROWN))
    s._last_look = 0.0
    t0 = time.perf_counter()
    s.offer(later)
    assert time.perf_counter() - t0 < 0.05
    for _ in range(100):
        if cfg["seen"]["bad"]:
            break
        time.sleep(0.01)
    assert cfg["seen"]["bad"]["rgb"] == BROWN, "the plan's own cfg did not fill in"
    assert eye.asked[-1] == ["bad"], "asked again for something already found"
    n = s.looks
    s._last_look = 0.0
    s.offer(later)
    assert s.looks == n, "keeps looking although nothing is missing"
    print("PASS fills_in_what_turns_up_later_without_stopping_the_loop")


def test_one_thing_is_never_two_kinds() -> None:
    eye = _Eye({"good": (80, 90, 0.9), "bad": (82, 91, 0.5)})
    s = ws.WordSight(eye, {"good": "a spark", "bad": "a stone"}, "task")
    s.look(_scene((80, 90, BLUE)))
    assert s.seen["good"] and s.seen["bad"] is None
    print("PASS one_thing_is_never_two_kinds")


def test_things_nobody_named_are_told_apart() -> None:
    eye = _Eye({"me": (200, 250, 0.9), "token": (80, 90, 0.9)})
    s = ws.WordSight(eye, {"me": "the thing I steer", "token": "a token"}, "task")
    s.look(_scene((200, 250, WHITE), (80, 90, ORANGE)))
    u = ws.Unnamed(s)
    for k in range(12):  # one kind of token is known; a second look drifts, a third stands still, score letters stay out
        got = u.find(_scene((200, 250, WHITE), (80, 90, ORANGE), (150 + 3 * k, 60, BLUE), (350 - 3 * k, 160, BLUE), (60, 200, BROWN)), k / 30)
    assert len(got) == 3, got
    at = lambda y: next(g for g in got if abs(g["cy"] - y) < 3)
    assert at(60)["kind"] == at(160)["kind"] != at(200)["kind"], got
    assert at(200)["still"] and not at(60)["still"] and not at(160)["still"] and at(60)["vx"] > 40, got
    print("PASS things_nobody_named_are_told_apart")


def test_a_start_screen_is_not_the_game() -> None:
    title = np.full((300, 400, 3), GROUND, dtype=np.uint8)
    title[145:155, 170:230:3] = WHITE  # "press start"
    sparse, busy = _scene((200, 250, ORANGE)), _scene(*[(x, y, BROWN) for x in range(30, 390, 40) for y in (60, 120, 180)])
    assert ws.nearly_empty(title) and not ws.nearly_empty(busy)
    look = lambda img: ["me"] if tuple(img[250, 200]) == ORANGE else []

    shown = iter([title, title, title, sparse])
    (img, _), found = ws.first_game_picture((title, {}), lambda: (next(shown), {}), look)
    assert found == ["me"] and img is sparse, "planned on the start screen"

    def never() -> Any:
        raise AssertionError("looked again although the game was already there")

    assert ws.first_game_picture((sparse, {}), never, look)[1] == ["me"]  # little on it, but it is the game
    t = time.monotonic()
    assert ws.first_game_picture((busy, {}), never, look) == ((busy, {}), [])  # the game, with nothing named in it yet
    assert time.monotonic() - t < 0.1
    shown = iter([title, busy])
    assert ws.first_game_picture((title, {}), lambda: (next(shown), {}), None)[0][0] is busy  # a plan without names
    t = time.monotonic()
    assert ws.first_game_picture((title, {}), lambda: (title, {}), look, wait_s=0.2)[1] == [] and time.monotonic() - t < 0.5
    print("PASS a_start_screen_is_not_the_game")


def test_all_of_a_kind_are_found_whatever_their_colour() -> None:
    lanes = ((100, 250, BLUE), (200, 250, ORANGE), (300, 250, BROWN))
    img = _scene(*lanes, (100, 290, BLUE))  # under the first ring a label in the ring's colour

    class _One:
        """Sees one ring at a time, as long as it has not been painted over, and the label."""

        def locate(self, pic: np.ndarray, targets: dict[str, str], **_kw: Any) -> dict[str, Any]:
            out: dict[str, Any] = {"_ok": True}
            for n in targets:
                spots = lanes if n == "ring" else ((100, 290, BLUE),)
                x, y, _ = next((s for s in spots if tuple(pic[s[1], s[0]]) == s[2]), (0, 0, GROUND))
                out[n] = {"present": x > 0, "p_present": 0.9 * (x > 0), "cx": x, "cy": y, "x0": x - 12, "y0": y - 12, "x1": x + 12, "y1": y + 12, "w": 24, "h": 24}
            return out

    names = {"ring": "the ring of a lane", "label": "the key under a lane"}
    s = ws.WordSight(_One(), names, "task", ws.Things(None, names, "task"))
    s.begin(img, s.look(img))
    end = time.monotonic() + 2
    while len(s.looks_of["ring"]) < 3 and time.monotonic() < end:
        time.sleep(0.005)
    api = live_reflex.ReflexAPI(None, None, "none", deadline=time.monotonic() + 9, stop_event=__import__("threading").Event(), judge_cache={}, sight=s)  # type: ignore[arg-type]
    s.things.step(img, 0.0)  # type: ignore[union-attr]
    assert sorted(round(b["cx"] / 10) for b in api.spot(img, "ring")) == [10, 20, 30], api.spot(img, "ring")
    assert [round(b["cy"] / 10) for b in api.spot(img, "ring")] == [25, 25, 25], "the label in the same colour was taken for a ring"
    assert [(round(b["cx"] / 10), round(b["cy"] / 10)) for b in api.spot(img, "label")] == [(10, 29)], api.spot(img, "label")
    moved = _scene(*lanes, (160, 290, BLUE))
    assert any(round(b["cy"] / 10) == 29 for b in api.spot(moved, "label")), "a thing that left its first place was lost"
    print("PASS all_of_a_kind_are_found_whatever_their_colour")


def test_a_part_stands_for_the_whole() -> None:
    def scene(x: int, y: int) -> np.ndarray:  # a wide grey band with one bright line above its middle
        img = np.full((300, 400, 3), GROUND, dtype=np.uint8)
        img[y - 20 : y + 20, x - 60 : x + 60] = (60, 60, 50)
        img[y - 10 : y - 6, x - 50 : x + 50] = ORANGE
        return img

    class _Band:
        def locate(self, _pic: Any, targets: dict[str, str], **_kw: Any) -> dict[str, Any]:
            first, self.locate = {"present": True, "p_present": 0.9, "cx": 200, "cy": 150, "x0": 140, "y0": 130, "x1": 260, "y1": 170, "w": 120, "h": 40}, lambda *_a, **_k: {"_ok": True}  # type: ignore[method-assign]
            return {"_ok": True, **{n: first for n in targets}}

    names = {"band": "the band"}
    s = ws.WordSight(_Band(), names, "task", ws.Things(None, names, "task"))
    img = scene(200, 150)
    s.begin(img, s.look(img))
    api = live_reflex.ReflexAPI(None, None, "none", deadline=time.monotonic() + 9, stop_event=__import__("threading").Event(), judge_cache={}, sight=s)  # type: ignore[arg-type]
    for at in ((200, 150), (230, 210)):  # in its place, and after it has moved
        img = scene(*at)
        s.things.step(img, at[0] / 100)  # type: ignore[union-attr]
        b = api.spot(img, "band")
        assert len(b) == 1 and abs(b[0]["cx"] - at[0]) < 2 and abs(b[0]["cy"] - at[1]) < 2 and b[0]["h"] == 40, (at, b)
    print("PASS a_part_stands_for_the_whole")


def test_a_lamp_that_lights_up_is_the_same_lamp() -> None:
    lamps = [(80, 120), (180, 120), (280, 120)]

    class _Lamps:
        def locate(self, pic: np.ndarray, targets: dict[str, str], **_kw: Any) -> dict[str, Any]:
            x, y = next((a for a in lamps if tuple(pic[a[1], a[0]]) == BROWN), (0, 0))
            return {"_ok": True, **{n: {"present": x > 0, "p_present": 0.9 * (x > 0), "cx": x, "cy": y, "x0": x - 16, "y0": y - 16, "x1": x + 16, "y1": y + 16, "w": 32, "h": 32} for n in targets}}

    scene = lambda lit=(), gone=(): _scene(*[(*a, ORANGE if k in lit else BROWN) for k, a in enumerate(lamps) if k not in gone])
    names = {"lamp": "a lamp"}
    s = ws.WordSight(_Lamps(), names, "task", ws.Things(None, names, "task"))
    s.begin(scene(), s.look(scene()))
    end = time.monotonic() + 2
    while len(s._homes) < 3 and time.monotonic() < end:
        time.sleep(0.005)
    api = live_reflex.ReflexAPI(None, None, "none", deadline=time.monotonic() + 9, stop_event=__import__("threading").Event(), judge_cache={}, sight=s)  # type: ignore[arg-type]
    ids: dict[int, int] = {}
    for k, img in enumerate([scene(), scene(), scene(lit=[1]), scene(lit=[1]), scene(), scene(lit=[2, 0]), scene()]):
        s.things.step(img, k / 30)  # type: ignore[union-attr]
        got = {round(b["cx"]) // 100: b for b in api.spot(img, "lamp")}
        lit = {2: [1], 3: [1], 5: [0, 2]}.get(k, [])
        assert len(got) == 3 and [n for n, b in sorted(got.items()) if b["changed"] >= 10] == lit, (k, got)
        assert all(ids.setdefault(n, b["id"]) == b["id"] for n, b in got.items()), "a lamp got a new number when it lit up"
    img = scene(gone=[1])
    s.things.step(img, 1.0)  # type: ignore[union-attr]
    assert sorted(round(b["cx"]) for b in api.spot(img, "lamp")) == [80, 280], "a lamp that was taken away is still reported"
    print("PASS a_lamp_that_lights_up_is_the_same_lamp")


def test_moving_thing_over_foreground_never_leaves_a_ghost_at_start() -> None:
    """A red bead rolling along a brown beam must stay tracked as it leaves its start box, not snap back to start."""
    def frame(bead_x: int) -> np.ndarray:
        img = np.full((300, 400, 3), GROUND, dtype=np.uint8)
        img[145:165, 40:360] = BROWN  # beam remains behind the bead's start box
        img[128:152, bead_x - 12 : bead_x + 12] = ORANGE  # bead sitting on the beam
        return img

    f0 = frame(210)
    jev = _Eye({"bead": (210, 140, 0.95)})
    eye = ws.Things(jev, {"bead": "the orange bead"}, "")
    sight = ws.WordSight(jev, {"bead": "the orange bead"}, "", eye)
    found = sight.look(f0)
    assert found == ["bead"]
    sight.begin(f0, found)
    # Roll the bead well past one body-width from its start box (210 -> 120)
    for x in (210, 195, 175, 150, 120):
        f = frame(x)
        sight.offer(f)
        got = sight.spot(f, "bead", live_reflex.VisionKit.color_blobs)
        assert len(got) == 1 and abs(got[0]["cx"] - x) < 4, f"at x={x} got {got}"
    print("PASS moving_thing_over_foreground_never_leaves_a_ghost_at_start")


def test_a_name_of_several_words_is_found_under_those_words() -> None:
    img = np.full((240, 400, 3), 30, np.uint8)
    img[60:180, 198:206] = (230, 190, 60)
    jev = _Eye({"gold_line": (202, 120, 0.95)})
    sight = ws.WordSight(jev, {"gold line": "the vertical gold line"}, "")
    sight.begin(img, sight.look(img))
    for name in ("gold line", "gold-line", "gold_line"):
        got = sight.spot(img, name, live_reflex.VisionKit.color_blobs)
        assert len(got) == 1 and abs(got[0]["cx"] - 201.5) < 3, (name, got)
        assert name in sight.seen and sight.seen[name] and sight.seen.get(name)
    assert ws.clean_names({"2nd bead": "b"}) == {"_2nd_bead": "b"} and "3rd" not in sight.seen
    print("PASS a_name_of_several_words_is_found_under_those_words")


def test_bad_answers_are_harmless() -> None:
    assert ws.clean_names(["a"]) == {} and ws.clean_names(None) == {}
    assert ws.clean_names({"ok": "x", "empty": " ", " - ": "y"}) == {"ok": "x"}
    assert len(ws.clean_names({f"n{i}": "d" for i in range(30)})) == ws.MAX_NAMES

    class _Down:
        def locate(self, *_a: Any, **_k: Any) -> dict[str, Any]:
            return {"_ok": False, "_error": "down"}

    s = ws.WordSight(_Down(), {"me": "x"}, "task")
    assert s.look(_scene()) == [] and s.missing() == ["me"]
    print("PASS bad_answers_are_harmless")


if __name__ == "__main__":
    test_binds_names_and_colours_on_the_first_frame()
    test_fills_in_what_turns_up_later_without_stopping_the_loop()
    test_one_thing_is_never_two_kinds()
    test_things_nobody_named_are_told_apart()
    test_a_start_screen_is_not_the_game()
    test_all_of_a_kind_are_found_whatever_their_colour()
    test_a_part_stands_for_the_whole()
    test_a_lamp_that_lights_up_is_the_same_lamp()
    test_moving_thing_over_foreground_never_leaves_a_ghost_at_start()
    test_a_name_of_several_words_is_found_under_those_words()
    test_bad_answers_are_harmless()
    print("ALL WORD SIGHT TESTS PASSED")
