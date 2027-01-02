"""Fast unit & clean-room tests for src/survival_cerebellum.py (30 Hz Never-Freeze SurvivalCerebellum + bridge)."""

from __future__ import annotations

import inspect
import pathlib
import re
import sys
import time
from typing import Any

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import live_reflex
import survival_cerebellum as sc


def test_clean_room_and_opt_in_default() -> None:
    src = (ROOT / "src" / "survival_cerebellum.py").read_text(encoding="utf-8")
    banned = (
        "cuewright", "labelcrest", "nightbell", "skyfold", "rushvale", "campfinch",
        "wrenfield", "hushgate", "tickmoor", "pingus", "quadrapassel", "nibbles",
        "frozen_bubble", "frozen-bubble", "aim_trainer", "click_grid", "neon_breakout",
        "realtime-bench", "realtimeagents",
    )
    for b in banned:
        assert not re.search(b, src, re.I), f"banned string found: {b}"
    assert r"T:\wt" not in src and "U:/scratch" not in src and r"U:\scratch" not in src
    sig = inspect.signature(live_reflex.LiveAgent.__init__)
    assert sig.parameters["survival_cerebellum"].default is False
    print("PASS clean_room_and_opt_in_default")


def test_survival_bridge_hotswap_and_crash_rescue() -> None:
    held: set[str] = set()
    W, H = 320, 220

    class _MiniWorldAPI:
        def __init__(self, stop_ev: Any, sig_fn: Any) -> None:
            self.stop_ev = stop_ev
            self.sig_fn = sig_fn
            self.px, self.py = 160.0, 140.0
            self.hx, self.hy = 60.0, 60.0
            self.logs: list[str] = []

        def log(self, msg: Any) -> None:
            self.logs.append(str(msg))

        def signal(self, kind: str, data: Any = None) -> None:
            self.sig_fn(kind, data)

        def key_down(self, k: str) -> dict[str, Any]:
            held.add(k)
            return {"ok": True}

        def key_up(self, k: str) -> dict[str, Any]:
            held.discard(k)
            return {"ok": True}

        def release_all_keys(self) -> None:
            held.clear()

        def frame(self) -> tuple[np.ndarray, dict[str, Any]]:
            vx = (8.0 if "ArrowRight" in held else 0.0) - (8.0 if "ArrowLeft" in held else 0.0)
            vy = (8.0 if "ArrowDown" in held else 0.0) - (8.0 if "ArrowUp" in held else 0.0)
            self.px = max(20.0, min(W - 20.0, self.px + vx))
            self.py = max(20.0, min(H - 20.0, self.py + vy))
            self.hx = (self.hx + 4.0) % (W - 30) + 15
            img = np.full((H, W, 3), 18, dtype=np.uint8)
            x0, y0 = int(self.px) - 10, int(self.py) - 10
            img[y0 : y0 + 20, x0 : x0 + 20] = (50, 180, 255)
            hx0, hy0 = int(self.hx) - 8, int(self.hy) - 8
            img[hy0 : hy0 + 16, hx0 : hx0 + 16] = (240, 70, 70)
            return img, {"page_ended": False}

    br = sc.SurvivalCortexBridge(
        api_factory=lambda ev, sig: _MiniWorldAPI(ev, sig),
        validate_fn=live_reflex.validate_reflex_ast,
        builtins_fn=live_reflex._make_safe_builtins,
        release_keys_fn=lambda: held.clear(),
        hz=60.0,
        max_seconds=5.0,
    )
    br.start()
    try:
        time.sleep(0.25)
        s0 = br.snapshot()
        assert s0["mode"] == "survival" and s0["survival_ticks"] >= 3, f"survival failed to tick: {s0}"

        # Reject forbidden AST patch without killing cerebellum!
        bad = br.patch_cortex(code="import os\ndef tick(api, state): pass\n")
        assert not bad["ok"] and br.runtime.is_alive()

        # Hot-swap a crashing policy that holds KeyZ -> must rescue cleanly with 0 stuck keys!
        ok_swap = br.patch_cortex(
            code=(
                "def tick(api, state):\n"
                "    api.key_down('KeyZ')\n"
                "    raise ValueError('boom')\n"
            ),
            state_updates={"custom": 7},
        )
        assert ok_swap["ok"]
        time.sleep(0.15)
        s1 = br.snapshot()
        assert s1["hot_swaps"] >= 1
        assert s1["fallback_rescues"] >= 1
        assert s1["mode"] == "survival"
        assert "KeyZ" not in held, f"stuck key after policy crash: {held}"
        print(f"PASS survival_bridge_hotswap_and_crash_rescue ({s1})")
    finally:
        br.stop()
    assert not held, f"stuck keys after stop: {held}"


def test_w3c_code_names_reach_the_page_as_real_keys() -> None:
    import live_page

    assert live_page._key_spec("KeyW") == live_page._key_spec("w") == ("w", "KeyW", 87, "w")
    assert live_page._key_spec("Digit1") == live_page._key_spec("1")
    for name in (*sc.DEFAULT_KEY_MAP.values(), *sc.WASD_KEY_MAP.values()):
        assert live_page._key_spec(name)[2] != 0, f"{name} would arrive as an empty key"
    print("PASS w3c_code_names_reach_the_page_as_real_keys")


def _drift_game(find_self: Any, *, late_s: float = 0.0) -> tuple[sc.SurvivalCerebellum, tuple[float, float]]:
    """A heavy character (slow to answer keys) among score letters and falling objects."""
    held: set[str] = set()
    W, H = 420, 560
    me = {"x": 210.0, "y": 480.0, "vx": 0.0}
    falling = [[60.0 + 75 * i, 40.0 + 55 * i, 90.0 + 12 * i] for i in range(5)]

    def look(img: np.ndarray) -> Any:
        time.sleep(late_s)
        return find_self(img)

    cb = sc.SurvivalCerebellum(
        hz=30.0, key_down_fn=held.add, key_up_fn=held.discard, release_all_fn=held.clear,
        find_self_fn=look if find_self else None,
    )
    for k in range(75):
        ax = 340.0 * (("ArrowRight" in held) - ("ArrowLeft" in held))
        me["vx"] = (me["vx"] + ax / 30.0) * 0.93
        me["x"] = min(W - 20.0, max(20.0, me["x"] + me["vx"] / 30.0))
        img = np.full((H, W, 3), (8, 18, 30), dtype=np.uint8)
        for c in range(14):
            img[20:30, 20 + 16 * c : 28 + 16 * c] = (120, 190, 220)
        for f in falling:
            f[1] = (f[1] + f[2] / 30.0) % (H - 120)
            img[int(f[1]) : int(f[1]) + 22, int(f[0]) : int(f[0]) + 22] = (170, 110, 90)
        x, y = int(me["x"]), int(me["y"])
        img[y - 11 : y + 11, x - 11 : x + 11] = (240, 240, 220)
        cb.step_frame(img, t_now=k / 30.0)
        look_running = cb._look
        if look_running is not None and (late_s == 0.0 or k > 40):
            look_running.result(timeout=5.0)
    return cb, (me["x"], me["y"])


def test_sight_decides_who_i_am_even_when_it_comes_late() -> None:
    def near(cb: sc.SurvivalCerebellum, p: tuple[float, float]) -> bool:
        return cb.self_pos is not None and abs(cb.self_pos[0] - p[0]) < 24 and abs(cb.self_pos[1] - p[1]) < 24

    def sees(img: np.ndarray) -> tuple[float, float]:
        ys, xs = np.nonzero((img > 215).all(axis=2))
        return float(xs.mean()), float(ys.mean())

    for late in (0.0, 0.3):
        cb, truth = _drift_game(sees, late_s=late)
        assert near(cb, truth), f"late={late}: believes {cb.self_pos}, is at {truth}"
    # A look that fails must leave the old probing path working, never stop the loop.
    cb, _ = _drift_game(lambda img: None)
    assert cb.ticks_survived > 30
    movers, still = cb._split_others(list(cb.perception._tracks.values()), 75 / 30.0)
    assert still and not any(tr.y < 32 for tr in movers), "score letters are being treated as moving hazards"
    print("PASS sight_decides_who_i_am_even_when_it_comes_late")


def test_an_old_answer_is_asked_again_not_believed() -> None:
    img = np.zeros((40, 40, 3), dtype=np.uint8)
    asked: list[int] = []

    def look(_img: np.ndarray) -> tuple[float, float]:
        asked.append(1)
        return (10.0 * len(asked), 5.0)

    def answer(cb: sc.SurvivalCerebellum) -> None:
        running = cb._look
        assert running is not None
        running.result(timeout=5.0)

    cb = sc.SurvivalCerebellum(find_self_fn=look)
    assert cb._still_looking(img, 0.0)
    answer(cb)
    assert not cb._still_looking(img, 1.0), "past the budget the game must go on while it asks again"
    assert cb.locator.hint is None, "believed an answer about a picture one second old"
    answer(cb)
    cb._still_looking(img, 1.1)
    assert cb.locator.hint == (20.0, 5.0) and len(asked) == 2
    print("PASS an_old_answer_is_asked_again_not_believed")


def test_practice_chat_and_simulator_are_two_modules() -> None:
    import rehearsal
    import sim_rehearsal

    assert callable(rehearsal.command) and rehearsal.Room and rehearsal.TEXT["busy"]
    assert callable(sim_rehearsal.rehearse_prelude) and live_reflex._rehearsal is sim_rehearsal
    print("PASS practice_chat_and_simulator_are_two_modules")


if __name__ == "__main__":
    test_an_old_answer_is_asked_again_not_believed()
    test_practice_chat_and_simulator_are_two_modules()
    test_clean_room_and_opt_in_default()
    test_w3c_code_names_reach_the_page_as_real_keys()
    test_sight_decides_who_i_am_even_when_it_comes_late()
    test_survival_bridge_hotswap_and_crash_rescue()
    print("ALL SURVIVAL CEREBELLUM TESTS PASSED")
