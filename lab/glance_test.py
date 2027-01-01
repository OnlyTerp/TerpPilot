"""Tests for src/glance.py (api.glance, api.tell, GlanceGuard, and keyboard/steering guards)."""

from __future__ import annotations

import pathlib
import sys
import threading
import time
from typing import Any

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import glance as _glance
import live_reflex as _lr


class _StubJev:
    available = True

    def __init__(self, *, loc_p: float = 0.95, loc_xy: tuple[float, float] = (120.0, 200.0), choice: str = "left", noul: float = 0.92) -> None:
        self.loc_p = loc_p
        self.loc_xy = loc_xy
        self.choice = choice
        self.noul_val = noul
        self.loc_calls: list[dict[str, Any]] = []
        self.ask_calls: list[dict[str, Any]] = []

    def locate(self, img: np.ndarray, targets: dict[str, str], *, context: str = "", present_thresh: float = 0.5, **_kw: Any) -> dict[str, Any]:
        self.loc_calls.append({"targets": targets, "context": context, "thresh": present_thresh, "shape": img.shape})
        cx, cy = self.loc_xy
        ok = self.loc_p >= present_thresh
        return {"_ok": True, "t": {"present": ok, "p_present": self.loc_p, "cx": cx, "cy": cy, "w": 32, "h": 32}}

    def ask(self, state: Any, questions: dict[str, Any], *, images: dict[str, Any] | None = None, **_kw: Any) -> dict[str, Any]:
        self.ask_calls.append({"state": state, "questions": questions, "img_shapes": {k: v.shape for k, v in (images or {}).items()}})
        ans: dict[str, Any] = {}
        for qk, q in questions.items():
            if q["type"] == "noul":
                ans[qk] = {"noul": self.noul_val}
            else:
                ans[qk] = {"choice": self.choice, "probabilities": {self.choice: self.loc_p}}
        return {"ok": True, "answers": ans}


class _StubBrowser:
    def __init__(self, frames: list[np.ndarray], *, end_after_clicks: int = 2) -> None:
        self.frames = frames
        self.end_after = end_after_clicks
        self.clicks: list[tuple[float, float]] = []

    def sense_dom(self) -> dict[str, Any]:
        return {"page_ended": len(self.clicks) >= self.end_after}

    def sense_frame(self, canvas_direct: bool = True) -> tuple[np.ndarray, dict[str, Any]]:
        idx = min(len(self.clicks), len(self.frames) - 1)
        return self.frames[idx], {"origin_x": 10.0, "origin_y": 20.0, "scale_x": 2.0, "scale_y": 2.0}

    def click(self, x: float, y: float, **_kw: Any) -> dict[str, Any]:
        self.clicks.append((x, y))
        return {"ok": True}


def test_may_click_canvas_guards_key_only_games() -> None:
    assert _glance.may_click_canvas("Click the one tile that does not match the others.")
    assert _glance.may_click_canvas("Serve the waiting customers in ticket order, lowest number first.")
    assert _glance.may_click_canvas("Move the catcher with arrow keys and click four console warnings.")
    # Key-only steering / flapping / hopping / mazes must stay strictly off!
    assert not _glance.may_click_canvas("Tap Space or the Up arrow to flap through the reed pillars.")
    assert not _glance.may_click_canvas("Press Space or the Up arrow to hop each striped hurdle.")
    assert not _glance.may_click_canvas("Use the arrow keys to steer the board through the gates.")
    assert not _glance.may_click_canvas("Navigate the maze with WASD to reach the exit.")
    assert not _glance.may_click_canvas("Sort each parcel with Z for left or X for right while it is in the gate. Press Z or X.")
    assert not _glance.may_click_canvas("Click Start task, then complete:\n\nGuide your spark along the glowing tunnel to the exit gate.")
    assert _glance.is_watch_phase_task("Memorize the arrangement while the shapes are visible.")
    assert not _glance.is_watch_phase_task("Click the one tile that does not match the others.")
    print("PASS may_click_canvas_guards_key_only_games")


def test_glance_and_tell_surface() -> None:
    img = np.zeros((300, 400, 3), dtype=np.uint8)
    jev = _StubJev(loc_p=0.91, loc_xy=(80.0, 90.0), choice="7", noul=0.88)
    api = _lr.ReflexAPI(
        None, None, "none", deadline=time.monotonic() + 9, stop_event=threading.Event(), judge_cache={}, jev=jev, task_prompt="Click the odd tile"  # type: ignore[arg-type]
    )
    hit = api.glance(img=img)
    assert hit is not None and hit["x"] == 80.0 and hit["y"] == 90.0 and hit["p"] == 0.91
    assert jev.loc_calls[-1]["context"] == "Click the odd tile"
    assert jev.loc_calls[-1]["targets"]["t"] == _glance.GLANCE_DEFAULT

    # Low certainty returns None
    jev.loc_p = 0.3
    assert api.glance(img=img, min_p=0.5) is None

    # tell(): yes/no and multiple choice + small crop upscaling
    yn = api.tell("Is it green?", img=img, at=(100, 100, 15))
    assert yn["ok"] and yn["answer"] is True and yn["yes"] is True and yn["p"] == 0.88
    assert jev.ask_calls[-1]["img_shapes"]["screen"][0] >= 200, "tiny crop was not upscaled"

    mc = api.tell("Which number?", [str(n) for n in range(10)], img=img, at={"cx": 100, "cy": 100, "w": 24, "h": 24})
    assert mc["ok"] and mc["answer"] == "7" and mc["p"] == 0.3
    print("PASS glance_and_tell_surface")


def test_lineup_things_which_and_each() -> None:
    img = np.full((320, 420, 3), 25, dtype=np.uint8)
    # Three distinct colored shapes
    img[110:150, 70:110] = (230, 60, 60)
    img[110:150, 190:230] = (60, 220, 80)
    img[110:150, 310:350] = (60, 100, 240)
    jev = _StubJev(loc_p=0.96, choice="2", noul=0.81)
    api = _lr.ReflexAPI(
        None, None, "none", deadline=time.monotonic() + 9, stop_event=threading.Event(), judge_cache={}, jev=jev, task_prompt="Click the green tile"  # type: ignore[arg-type]
    )
    ts = api.things(img)
    assert len(ts) == 3, f"expected 3 tiles, got {ts}"
    assert [round(t["x"] / 10) for t in ts] == [9, 21, 33]
    ids1 = [t["id"] for t in ts]
    # Moving the middle tile slightly keeps its persistent ID
    img2 = img.copy()
    img2[110:150, 190:230] = 25
    img2[110:150, 196:236] = (60, 220, 80)
    ts2 = api.things(img2)
    assert [t["id"] for t in ts2] == ids1, f"IDs drifted: {ids1} -> {[t['id'] for t in ts2]}"

    picked, p = api.which("Which tile is green?", ts, img=img)
    assert picked is not None and abs(picked["x"] - 210) < 5 and p == 0.96
    marked_shape = jev.ask_calls[-1]["img_shapes"]["screen"]
    assert max(marked_shape[:2]) >= 880, f"marked image not upscaled cleanly: {marked_shape}"

    pairs = api.each("Is this green?", ts, img=img)
    assert len(pairs) == 3 and all(prob == 0.81 for _, prob in pairs)
    print("PASS lineup_things_which_and_each")


def test_glance_guard_clicks_waits_for_change_and_stops_cleanly() -> None:
    f0 = np.full((240, 320, 3), 20, dtype=np.uint8)
    f1 = np.full((240, 320, 3), 20, dtype=np.uint8)
    f1[50:120, 50:120] = 240  # board changed after click 1
    f2 = np.full((240, 320, 3), 200, dtype=np.uint8)

    # Low-certainty Jev: guard must NEVER click (negative control!)
    b_quiet = _StubBrowser([f0, f1, f2], end_after_clicks=2)
    g_quiet = _glance.GlanceGuard(b_quiet, _StubJev(loc_p=0.45), "Click the odd tile", min_p=0.52, wait_change_s=0.3).start()
    time.sleep(0.18)
    st_q = g_quiet.stop()
    assert st_q["clicks"] == 0 and st_q["looks"] >= 1, f"clicked on low certainty: {st_q}"

    # High-certainty Jev: clicks twice with viewport mapping (origin + scale*cx), detects page_ended
    b = _StubBrowser([f0, f1, f2], end_after_clicks=2)
    g = _glance.GlanceGuard(b, _StubJev(loc_p=0.96, loc_xy=(50.0, 60.0), choice="1"), "Click the odd tile", min_p=0.52, wait_change_s=0.5).start()
    deadline = time.monotonic() + 2.0
    while not g.page_ended and time.monotonic() < deadline:
        time.sleep(0.02)
    st = g.stop()
    assert st["page_ended"] and st["clicks"] == 2, st
    # f0 has no segmented objects -> falls back to glance box (50,60)->(110,140);
    # f1 has a bright 70x70 square centered at (85,85) -> Line-Up which() clicks exact center (180,190).
    assert b.clicks == [(110.0, 140.0), (180.0, 190.0)], f"wrong canvas->viewport mapping: {b.clicks}"
    print("PASS glance_guard_clicks_waits_for_change_and_stops_cleanly")


if __name__ == "__main__":
    test_may_click_canvas_guards_key_only_games()
    test_glance_and_tell_surface()
    test_lineup_things_which_and_each()
    test_glance_guard_clicks_waits_for_change_and_stops_cleanly()
    print("ALL GLANCE TESTS PASSED")
