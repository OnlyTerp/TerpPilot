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


def test_input_mode_classification_has_no_word_list() -> None:
    assert _glance.normalize_input_mode("click") == "click"
    assert _glance.normalize_input_mode("KEYS") == "keys"
    assert _glance.normalize_input_mode("both") == "both"
    assert _glance.normalize_input_mode("drag") == "drag"
    assert _glance.normalize_input_mode("bogus") == ""

    # Fallback Jev classifier strips wrapper prefix and returns (mode, wait_first) without regex lists
    jev_click = _StubJev(choice="click", noul=0.1)
    mode, wait_first = _glance.classify_input_mode(jev_click, "Click Start task, then complete:\n\nPick the odd glyph.")
    assert mode == "click" and not wait_first
    assert jev_click.ask_calls[-1]["state"]["task"] == "Pick the odd glyph."

    jev_wait = _StubJev(choice="click", noul=0.91)
    mode2, wait2 = _glance.classify_input_mode(jev_wait, "Watch the glowing sequence then reproduce it.")
    assert mode2 == "click" and wait2

    # Doubt means act (p=0.58 <= 0.65 keeps active guard awake)
    jev_doubt = _StubJev(choice="click", noul=0.58)
    assert _glance.classify_input_mode(jev_doubt, "Click the moving target ten times.") == ("click", False)

    jev_drag = _StubJev(choice="drag", noul=0.05)
    assert _glance.classify_input_mode(jev_drag, "Guide your spark along the tunnel.") == ("drag", False)
    print("PASS input_mode_classification_has_no_word_list")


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


def test_vs0165_wait_first_latch_and_missing_flag() -> None:
    # 1. Explicit click + explicit wait_first=False -> zero Jev calls, allowed
    m, w, wk = _glance.parse_input_policy({"input_mode": "click", "wait_first": False})
    jev = _StubJev(choice="click", noul=0.95)
    assert _glance.resolve_input_policy(m, w, wk, jev, "Watch then click") == ("click", False)
    assert len(jev.ask_calls) == 0, "should not query Jev when both fields were explicitly parsed"

    # 2. Explicit click + MISSING wait_first -> queries Jev and picks up wait_first=True (prevents premature clicks!)
    m, w, wk = _glance.parse_input_policy({"input_mode": "click"})
    assert not wk
    jev_wait = _StubJev(choice="click", noul=0.92)
    assert _glance.resolve_input_policy(m, w, wk, jev_wait, "Watch then click") == ("click", True)
    assert len(jev_wait.ask_calls) == 1

    # 3. Explicit wait_first=True + MISSING input_mode -> queries Jev for mode, MUST keep wait_first=True latched even if eye says False!
    m, w, wk = _glance.parse_input_policy({"wait_first": True})
    assert m == "" and w is True and wk is True
    jev_nowait = _StubJev(choice="click", noul=0.05)
    assert _glance.resolve_input_policy(m, w, wk, jev_nowait, "Watch then click") == ("click", True)
    assert len(jev_nowait.ask_calls) == 1
    print("PASS vs0165_wait_first_latch_and_missing_flag")


def test_same_and_match_invariants() -> None:
    import cv2

    def _icon(sz: int, bg: tuple[int, int, int], shape: str, col: tuple[int, int, int], mark: str = "plain") -> np.ndarray:
        canvas = np.full((sz, sz, 3), bg, dtype=np.uint8)
        c = (sz // 2, sz // 2)
        r = max(8, int(round(sz * 0.34)))
        if shape == "circle":
            cv2.circle(canvas, c, r, col, -1, cv2.LINE_AA)
        elif shape == "square":
            cv2.rectangle(canvas, (c[0] - r, c[1] - r), (c[0] + r, c[1] + r), col, -1)
        ink = (30, 30, 38)
        dr = max(2, int(round(r * 0.14)))
        lw = max(2, int(round(r * 0.13)))
        if mark == "dot2":
            dx = int(round(r * 0.30))
            cv2.circle(canvas, (c[0] - dx, c[1]), dr, ink, -1, cv2.LINE_AA)
            cv2.circle(canvas, (c[0] + dx, c[1]), dr, ink, -1, cv2.LINE_AA)
        elif mark == "dot3":
            for ang in (-90, 30, 150):
                rad = np.deg2rad(ang)
                cv2.circle(canvas, (int(round(c[0] + r * 0.34 * np.cos(rad))), int(round(c[1] + r * 0.34 * np.sin(rad)))), dr, ink, -1, cv2.LINE_AA)
        elif mark == "hstripe":
            for sgn in (-1, 1):
                y = int(round(c[1] + sgn * r * 0.25))
                cv2.line(canvas, (int(round(c[0] - r * 0.45)), y), (int(round(c[0] + r * 0.45)), y), ink, lw, cv2.LINE_AA)
        elif mark == "vstripe":
            for sgn in (-1, 1):
                x = int(round(c[0] + sgn * r * 0.25))
                cv2.line(canvas, (x, int(round(c[1] - r * 0.45))), (x, int(round(c[1] + r * 0.45))), ink, lw, cv2.LINE_AA)
        return canvas

    # Positive: different size (40px vs 96px) + different background
    a = _icon(40, (24, 28, 38), "circle", (65, 195, 95), "dot2")
    b = _icon(96, (235, 232, 222), "circle", (65, 195, 95), "dot2")
    assert _glance.same(a, b, fast=True) >= 0.85, f"same icon across scale/bg scored {_glance.same(a, b, fast=True)}"

    # Negative controls: one_dot_more, near_color, diff_turn, diff_shape MUST all be < 0.5
    c_dot3 = _icon(96, (235, 232, 222), "circle", (65, 195, 95), "dot3")
    c_near = _icon(96, (235, 232, 222), "circle", (50, 195, 190), "dot2")
    c_sq = _icon(96, (235, 232, 222), "square", (65, 195, 95), "dot2")
    h_str = _icon(44, (24, 28, 38), "square", (235, 210, 50), "hstripe")
    v_str = _icon(92, (235, 232, 222), "square", (235, 210, 50), "vstripe")
    assert _glance.same(a, c_dot3, fast=True) < 0.5, "failed one_dot_more negative control"
    assert _glance.same(a, c_near, fast=True) < 0.5, "failed near_color negative control"
    assert _glance.same(a, c_sq, fast=True) < 0.5, "failed diff_shape negative control"
    assert _glance.same(h_str, v_str, fast=True) < 0.5, "failed diff_turn (hstripe vs vstripe) negative control"

    # Overlapping neighbor shoulder on striped bg matches clean larger copy
    yy, xx = np.mgrid[0:48, 0:48]
    ov = np.where((((xx + yy) // 8) % 2)[:, :, None] == 0, (42, 32, 26), (50, 38, 30)).astype(np.uint8)
    cv2.circle(ov, (6, 42), 22, (195, 160, 125), -1, cv2.LINE_AA)
    cv2.circle(ov, (26, 22), 11, (225, 80, 115), -1, cv2.LINE_AA)
    clean_pink = _icon(84, (235, 232, 222), "circle", (225, 80, 115), "plain")
    assert _glance.same(ov, clean_pink, fast=True) >= 0.75, "failed overlapping border-neighbor match"

    # ReflexAPI.crop + api.match skips self, picks exact match, and rejects when none matches
    scene = np.full((260, 420, 3), 232, dtype=np.uint8)
    scene[16:56, 16:56] = _icon(40, (232, 232, 232), "circle", (65, 195, 95), "dot2")  # sample top-left
    scene[110:190, 40:120] = _icon(80, (232, 232, 232), "circle", (65, 195, 95), "dot3")  # wrong (+1 dot)
    scene[110:190, 170:250] = _icon(80, (232, 232, 232), "circle", (65, 195, 95), "dot2")  # exact match
    scene[110:190, 300:380] = _icon(80, (232, 232, 232), "square", (65, 195, 95), "dot2")  # wrong shape
    api = _lr.ReflexAPI(
        None, None, "none", deadline=time.monotonic() + 9, stop_event=threading.Event(), judge_cache={}, jev=_StubJev(), task_prompt="Match sample"  # type: ignore[arg-type]
    )
    items = api.things(scene)
    sample = min(items, key=lambda o: o["y"])
    saved_crop = api.crop(sample, img=scene)
    assert saved_crop is not None
    hit, sc = api.match(sample, items, img=scene, fast=True)
    assert hit is not None and abs(hit["x"] - 210) < 12 and sc >= 0.8, f"wrong match: {hit}, {sc}"
    # Saved crop from earlier frame matches even on a new frame with the sample erased
    scene2 = scene.copy()
    scene2[16:56, 16:56] = 232
    hit2, sc2 = api.match(saved_crop, api.things(scene2), img=scene2, fast=True)
    assert hit2 is not None and abs(hit2["x"] - 210) < 12 and sc2 >= 0.8
    # When exact match is removed, match MUST return (None, <0.5)
    scene3 = scene2.copy()
    scene3[110:190, 170:250] = 232
    hit3, sc3 = api.match(saved_crop, api.things(scene3), img=scene3, fast=True)
    assert hit3 is None and sc3 < 0.5, f"false positive match when none present: {hit3}, {sc3}"

    # exact=False matches icons that have a printed overlay digit on the sample, while still rejecting wrong shape or wrong color
    plain_c = _icon(84, (28, 24, 22), "circle", (225, 80, 95), "plain")
    labeled_c = _icon(52, (40, 35, 30), "circle", (225, 80, 95), "plain")
    cv2.putText(labeled_c, "2", (20, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (20, 20, 20), 3, cv2.LINE_AA)
    cv2.putText(labeled_c, "2", (20, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (248, 252, 255), 1, cv2.LINE_AA)
    wrong_col = _icon(84, (28, 24, 22), "circle", (235, 140, 55), "plain")
    wrong_sh = _icon(84, (28, 24, 22), "square", (225, 80, 95), "plain")
    assert _glance.same(labeled_c, plain_c, exact=True, fast=True) < 0.5
    assert _glance.same(labeled_c, plain_c, exact=False, fast=True) >= 0.85
    assert _glance.same(labeled_c, wrong_col, exact=False, fast=True) < 0.5
    assert _glance.same(labeled_c, wrong_sh, exact=False, fast=True) < 0.5
    print("PASS same_and_match_invariants")


def test_follow_keeps_identity_through_crossing() -> None:
    import cv2
    import continuity as _continuity

    def _frame(x_a: float, y_a: float, x_b: float, y_b: float) -> np.ndarray:
        img = np.full((240, 360, 3), 24, dtype=np.uint8)
        cv2.circle(img, (int(round(x_a)), int(round(y_a))), 18, (165, 145, 138), -1, cv2.LINE_AA)
        cv2.circle(img, (int(round(x_b)), int(round(y_b))), 18, (165, 145, 138), -1, cv2.LINE_AA)
        return img

    # Two identical circles cross straight through full overlap (x_a: 60->300, x_b: 300->60)
    tr = _continuity.Tracker()
    dt = 0.05
    t = 10.0
    f0 = _frame(60.0, 120.0, 300.0, 120.0)
    tracked = tr.follow((60.0, 120.0), f0, now=t)
    assert tracked is not None and tracked["seen"] and abs(tracked["x"] - 60.0) < 5.0
    start_id = tracked["id"]
    coasted = False
    for step in range(1, 25):
        t += dt
        xa = 60.0 + step * 10.0
        xb = 300.0 - step * 10.0
        tracked = tr.follow(tracked, _frame(xa, 120.0, xb, 120.0), now=t)
        assert tracked is not None and tracked["id"] == start_id, f"lost ID at step {step}: {tracked}"
        if not tracked["seen"]:
            coasted = True
    assert coasted, "expected tracker to coast through exact fusion"
    assert tracked is not None and tracked["seen"] and abs(tracked["x"] - 300.0) < 8.0, f"swapped after crossing: {tracked}"

    # Verify ReflexAPI.follow wrapper returns the same structure
    api = _lr.ReflexAPI(
        None, None, "none", deadline=time.monotonic() + 9, stop_event=threading.Event(), judge_cache={}, jev=_StubJev(), task_prompt="Follow cup"  # type: ignore[arg-type]
    )
    a0 = api.follow((60.0, 120.0), img=f0)
    assert a0 is not None and a0["seen"] and abs(a0["x"] - 60.0) < 5.0
    print("PASS follow_keeps_identity_through_crossing")


def test_vs0176_terminal_click_guard() -> None:
    f0 = np.full((240, 320, 3), 20, dtype=np.uint8)
    f0[60:120, 60:120] = 240

    # 1. ReflexAPI.click and click_canvas MUST abort with _ReflexExit('page_ended') and dispatch 0 clicks once page_ended=True
    class _EndedBrowser(_StubBrowser):
        def sense_dom(self) -> dict[str, Any]:
            return {"page_ended": True}

    eb = _EndedBrowser([f0], end_after_clicks=99)
    api = _lr.ReflexAPI(
        eb, None, "none", deadline=time.monotonic() + 9, stop_event=threading.Event(), judge_cache={}, jev=_StubJev(), task_prompt="Click target"  # type: ignore[arg-type]
    )
    for fn in (lambda: api.click(50, 50), lambda: api.click_canvas(50, 50, {"origin_x": 0.0, "origin_y": 0.0, "scale_x": 1.0, "scale_y": 1.0})):
        raised = False
        try:
            fn()
        except _lr._ReflexExit as exc:
            raised = exc.status == "page_ended"
        assert raised, "expected _ReflexExit('page_ended') before stale click"
    assert len(eb.clicks) == 0, f"dispatched stale clicks on ended page: {eb.clicks}"

    # 2. GlanceGuard MUST abort without clicking if page_ended becomes True DURING slow Jev inference
    ended_flag = [False]

    class _MidEndBrowser(_StubBrowser):
        def sense_dom(self) -> dict[str, Any]:
            return {"page_ended": ended_flag[0]}

    class _FlippingJev(_StubJev):
        def ask(self, *a: Any, **kw: Any) -> dict[str, Any]:
            ended_flag[0] = True
            return super().ask(*a, **kw)

    mb = _MidEndBrowser([f0], end_after_clicks=99)
    g = _glance.GlanceGuard(mb, _FlippingJev(loc_p=0.99, choice="1"), "Click target", min_p=0.52, min_interval_s=0.05).start()
    deadline = time.monotonic() + 2.0
    while not g.page_ended and time.monotonic() < deadline:
        time.sleep(0.02)
    st = g.stop()
    assert st["page_ended"] and st["clicks"] == 0 and len(mb.clicks) == 0, f"GlanceGuard clicked after mid-inference end: {st} {mb.clicks}"
    print("PASS vs0176_terminal_click_guard")


def test_find_things_small_objects_and_hollow_ring_dedup() -> None:
    import cv2

    # 1. Small targets (18x18 circle + 28x16 ellipse) on >700px canvas (s=2 downsample) MUST be detected
    img_sm = np.full((540, 720, 3), 30, dtype=np.uint8)
    cv2.circle(img_sm, (140, 360), 9, (225, 70, 70), -1, cv2.LINE_AA)
    cv2.ellipse(img_sm, (480, 150), (14, 8), 0, 0, 360, (70, 170, 235), -1, cv2.LINE_AA)
    ts = _glance.find_things(img_sm)
    assert len(ts) == 2, f"expected 2 small targets on 720x540 canvas, got {ts}"

    # 2. Concentric outer ring + inner core MUST emit once per object, never double-counted
    img_ring = np.full((540, 720, 3), 24, dtype=np.uint8)
    for cx, cy in ((160, 240), (380, 140), (380, 340)):
        cv2.circle(img_ring, (cx, cy), 30, (220, 180, 70), 3, cv2.LINE_AA)
        cv2.circle(img_ring, (cx, cy), 22, (75, 85, 105), -1, cv2.LINE_AA)
    tr = _glance.find_things(img_ring)
    assert len(tr) == 3, f"expected 3 ringed objects (no inner dupes), got {len(tr)}: {tr}"
    print("PASS find_things_small_objects_and_hollow_ring_dedup")


if __name__ == "__main__":
    test_input_mode_classification_has_no_word_list()
    test_vs0165_wait_first_latch_and_missing_flag()
    test_vs0176_terminal_click_guard()
    test_find_things_small_objects_and_hollow_ring_dedup()
    test_glance_and_tell_surface()
    test_lineup_things_which_and_each()
    test_same_and_match_invariants()
    test_follow_keeps_identity_through_crossing()
    test_glance_guard_clicks_waits_for_change_and_stops_cleanly()
    print("ALL GLANCE TESTS PASSED")
