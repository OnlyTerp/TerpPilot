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


if __name__ == "__main__":
    test_clean_room_and_opt_in_default()
    test_survival_bridge_hotswap_and_crash_rescue()
    print("ALL SURVIVAL CEREBELLUM TESTS PASSED")
