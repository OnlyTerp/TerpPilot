"""Deterministic zero-network unit tests & negative controls for the v4b freeze bundle."""

from __future__ import annotations

import itertools
import json
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import continuity
import glance
import jev_system1
import live_page
import live_reflex
import prelude_lint
import rot_match
import second_life
import things
import word_sight


class TestV4bFreezeBundle(unittest.TestCase):
    def test_hold_mode_and_cx_before_x(self) -> None:
        self.assertIn("hold", glance.VALID_INPUT_MODES)
        self.assertEqual(glance.normalize_input_mode("HOLD"), "hold")
        self.assertEqual(glance._item_center({"x": 10, "y": 20, "cx": 50, "cy": 60}), (50.0, 60.0))
        img = np.zeros((120, 120, 3), dtype=np.uint8)
        img[40:80, 40:80] = (200, 120, 40)
        c = glance.crop_thing(img, {"x": 0, "y": 0, "cx": 60, "cy": 60, "w": 20, "h": 20}, pad=0)
        self.assertIsNotNone(c)
        assert c is not None
        self.assertGreater(float(c.mean()), 80.0)

    def test_visionkit_blobs_xy_and_continuity_cx_before_x(self) -> None:
        mask = np.zeros((80, 100), dtype=bool)
        mask[20:32, 30:46] = True
        b_cv = live_reflex.VisionKit.blobs(mask, min_area=10)
        self.assertEqual(len(b_cv), 1)
        self.assertEqual(b_cv[0]["x"], b_cv[0]["x0"])
        self.assertEqual(b_cv[0]["y"], b_cv[0]["y0"])
        self.assertEqual(b_cv[0]["x"], 30)
        self.assertEqual(b_cv[0]["y"], 20)
        with mock.patch.object(live_reflex, "cv2", None):
            b_py = live_reflex.VisionKit.blobs(mask, min_area=10)
        self.assertEqual(len(b_py), 1)
        self.assertEqual(b_py[0]["x"], 30)
        self.assertEqual(b_py[0]["y"], 20)
        # continuity initial lock uses cx before x
        img = np.zeros((120, 140, 3), dtype=np.uint8)
        img[20:36, 30:46] = (220, 80, 40)
        tr = continuity.Tracker()
        got = tr.follow({"x": 0, "y": 0, "cx": 38, "cy": 28}, img)
        self.assertIsNotNone(got)
        assert got is not None
        self.assertAlmostEqual(got["cx"], 38.0, delta=3.0)

    def test_canvas_changed_detects_small_moves_and_ignores_tiny_ticks(self) -> None:
        base = np.zeros((480, 640, 3), dtype=np.uint8)
        th = glance.thumb(base)
        # 1-digit tiny tick (3x3 px) should NOT trigger
        tick = base.copy()
        tick[4:7, 600:603] = 255
        self.assertFalse(glance.canvas_changed(th, tick))
        # 16x16 moving object MUST trigger
        moved = base.copy()
        moved[200:216, 300:316] = 255
        self.assertTrue(glance.canvas_changed(th, moved))

    def test_exact_pixel_caches_tell_and_judge(self) -> None:
        im1 = np.zeros((80, 120, 3), dtype=np.uint8)
        im1[20:40, 20:60] = 200
        im2 = im1.copy()
        im2[20:40, 20:60] = 50

        calls = [0]

        def fake_fast(prompt: str, b64: str | None) -> str:
            calls[0] += 1
            return f"v{calls[0]}"

        api = live_reflex.ReflexAPI(
            None, None, "m", fast_fn=fake_fast, deadline=time.monotonic() + 30.0, stop_event=threading.Event(), judge_cache={}
        )
        self.assertEqual(api.judge("rule?", img=im1), "v1")
        self.assertEqual(api.judge("rule?", img=im1.copy()), "v1")
        self.assertEqual(api.judge("rule?", img=im2), "v2")
        self.assertEqual(calls[0], 2)

        class _FakeJev:
            available = True

            def __init__(self) -> None:
                self.n = 0

            def ask(self, state: object, qs: dict, **kw: object) -> dict:
                self.n += 1
                if self.n == 1:
                    return {"ok": False, "answers": {}}
                return {"ok": True, "answers": {"q": {"noul": 0.9 if self.n == 2 else 0.1}}}

        fj = _FakeJev()
        # Failed call must NOT be cached
        r0 = glance.tell(fj, im1, "t", "lit?", at=(20, 20, 60, 40))
        self.assertFalse(r0["ok"])
        r1 = glance.tell(fj, im1, "t", "lit?", at=(20, 20, 60, 40))
        r1["probs"]["yes"] = -999.0  # mutating returned probs must not poison cache
        r2 = glance.tell(fj, im1.copy(), "t", "lit?", at=(20, 20, 60, 40))
        self.assertNotEqual(r2["probs"]["yes"], -999.0)
        r2["probs"]["yes"] = -888.0  # mutating cached return must not poison cache either
        r2b = glance.tell(fj, im1.copy(), "t", "lit?", at=(20, 20, 60, 40))
        self.assertNotEqual(r2b["probs"]["yes"], -888.0)
        r3 = glance.tell(fj, im2, "t", "lit?", at=(20, 20, 60, 40))
        self.assertTrue(r1["yes"] and r2["yes"])
        self.assertFalse(r3["yes"])
        self.assertEqual(fj.n, 3)

        # VS-0214: 1px minus on an odd row (+4 vs -4), 1px vertical stroke ('1') on an odd col,
        # reversed task context, and 60x identical 640x480 repeats (1 call, <1ms/call on aipc).
        class _CountJev:
            available = True

            def __init__(self) -> None:
                self.n = 0

            def ask(self, state: object, qs: dict, **kw: object) -> dict:
                self.n += 1
                return {"ok": True, "answers": {"q": {"choice": f"C{self.n}", "probabilities": {"F": 0.9, "J": 0.1}}}}

        cj = _CountJev()
        plus4 = np.zeros((64, 64, 3), dtype=np.uint8)
        plus4[20:44, 34:38] = 240  # base glyph '4'
        minus4 = plus4.copy()
        minus4[31, 18:28] = 240  # 1px-high minus on ODD row 31
        one_odd_col = plus4.copy()
        one_odd_col[20:44, 15] = 240  # 1px-wide '1' on ODD col 15

        a1 = glance.tell(cj, plus4, "match positive", "sign?", options={"F": "pos", "J": "neg"})
        a2 = glance.tell(cj, minus4, "match positive", "sign?", options={"F": "pos", "J": "neg"})
        self.assertEqual(cj.n, 2)
        self.assertNotEqual(a1["answer"], a2["answer"])

        cj2 = _CountJev()
        b1 = glance.tell(cj2, plus4, "match positive", "num?", options=["F", "J"])
        b2 = glance.tell(cj2, one_odd_col, "match positive", "num?", options=["F", "J"])
        self.assertEqual(cj2.n, 2)
        self.assertNotEqual(b1["answer"], b2["answer"])

        # Reversed task context on the exact same picture MUST miss cache
        cj3 = _CountJev()
        c1 = glance.tell(cj3, minus4, "press F for positive", "sign?", options={"F": "yes", "J": "no"})
        c2 = glance.tell(cj3, minus4, "press F for negative", "sign?", options={"F": "yes", "J": "no"})
        self.assertEqual(cj3.n, 2)
        self.assertNotEqual(c1["answer"], c2["answer"])

        # Same 1px odd-row / odd-col sensitivity in api.judge
        j_before = calls[0]
        self.assertNotEqual(api.judge("sign?", text="pos", img=plus4), api.judge("sign?", text="pos", img=minus4))
        self.assertEqual(calls[0], j_before + 2)
        self.assertNotEqual(api.judge("num?", text="pos", img=plus4), api.judge("num?", text="pos", img=one_odd_col))
        self.assertEqual(calls[0], j_before + 4)

        # Same 640x480 picture 60 times -> 1 eye call, <1ms per cached call
        cj60 = _CountJev()
        big = np.full((480, 640, 3), 42, dtype=np.uint8)
        big[100:200, 150:250] = 180
        glance.tell(cj60, big, "task", "same?", options=["F", "J"])
        t0 = time.perf_counter()
        for _ in range(60):
            glance.tell(cj60, big, "task", "same?", options=["F", "J"])
        dt_ms = (time.perf_counter() - t0) * 1000.0 / 60.0
        self.assertEqual(cj60.n, 1)
        self.assertLess(dt_ms, 1.5, f"640x480 cached tell too slow: {dt_ms:.3f}ms/call")

    def test_actions_taken_updates_silence_timer_and_held_lock(self) -> None:
        class _FakeB:
            def mouse_down(self, x: float, y: float) -> dict:
                return {"ok": True}

            def mouse_up(self) -> dict:
                return {"ok": True}

            def key_down(self, k: str) -> dict:
                return {"ok": True}

            def key_up(self, k: str) -> dict:
                return {"ok": True}

            def sense_dom(self) -> dict:
                return {"page_ended": False}

            def click(self, x: float, y: float, **kw: object) -> dict:
                return {"ok": True}

            def sense_frame(self, **kw: object) -> tuple[np.ndarray, dict]:
                img = np.zeros((100, 100, 3), dtype=np.uint8)
                img[30:50, 30:50] = 220
                return img, {"origin_x": 0.0, "origin_y": 0.0, "scale_x": 1.0, "scale_y": 1.0}

        api = live_reflex.ReflexAPI(
            _FakeB(), None, "m", deadline=time.monotonic() + 30.0, stop_event=threading.Event(), judge_cache={}, glance_rescue=True
        )
        api._last_plan_action_t = time.monotonic() - 10.0
        api.mouse_down(40, 40, {"origin_x": 0, "origin_y": 0, "scale_x": 1, "scale_y": 1})
        self.assertTrue(api._mouse_held)
        self.assertLess(time.monotonic() - api._last_plan_action_t, 1.0)
        # Even if stale, mouse_held blocks rescue
        api._last_plan_action_t = time.monotonic() - 10.0
        with mock.patch.object(glance, "which", side_effect=AssertionError("rescue must not fire while mouse held")):
            api.frame()
        api.mouse_up()
        self.assertFalse(api._mouse_held)
        api.key_down("Space")
        self.assertIn("Space", api._keys_held)
        api._last_plan_action_t = time.monotonic() - 10.0
        with mock.patch.object(glance, "which", side_effect=AssertionError("rescue must not fire while key held")):
            api.frame()
        api.key_up("Space")
        self.assertEqual(len(api._keys_held), 0)

    def test_rot_match_chiral_and_monochrome_disjoint(self) -> None:
        def _draw_L(color: tuple[int, int, int], rot_k: int = 0, mirror: bool = False) -> np.ndarray:
            im = np.full((96, 96, 3), (22, 28, 38), dtype=np.uint8)
            g = np.zeros((3, 3), dtype=np.uint8)
            g[0, 0] = g[1, 0] = g[2, 0] = g[2, 1] = 1
            if mirror:
                g = g[:, ::-1]
            g = np.rot90(g, k=rot_k)
            for r in range(3):
                for c in range(3):
                    if g[r, c]:
                        im[20 + r * 18 : 38 + r * 18, 20 + c * 18 : 38 + c * 18] = color
            return im

        sample = _draw_L((90, 210, 195), rot_k=0)
        rot_same_col = _draw_L((90, 210, 195), rot_k=1)
        mir_same_col = _draw_L((90, 210, 195), rot_k=1, mirror=True)
        self.assertGreaterEqual(rot_match.local_same_rotated(sample, rot_same_col, exact=True), 0.7)
        self.assertLess(rot_match.local_same_rotated(sample, mir_same_col, exact=True), 0.35)

        rot_diff_col = _draw_L((160, 210, 95), rot_k=3)
        mir_diff_col = _draw_L((235, 150, 75), rot_k=1, mirror=True)
        self.assertTrue(rot_match.is_monochrome_disjoint(sample, [rot_diff_col, mir_diff_col]))
        # Negative control: multi-colored sprite must NOT trigger monochrome disjoint fallback
        multi = sample.copy()
        multi[20:36, 20:36] = (240, 60, 60)
        multi[38:54, 20:36] = (60, 100, 240)
        self.assertFalse(rot_match.is_monochrome_disjoint(multi, [rot_diff_col, mir_diff_col]))
        self.assertGreaterEqual(rot_match.local_same_rotated(sample, rot_diff_col, exact=False), 0.7)
        self.assertLess(rot_match.local_same_rotated(sample, mir_diff_col, exact=False), 0.35)

    def test_prelude_lint_fixes_canvas_click_keeps_dom_click(self) -> None:
        bad = (
            "def solve(api, cfg):\n"
            "    img, meta = api.frame()\n"
            "    ts = api.things(img)\n"
            "    hit, p = api.match(ts[0], things=ts[1:], img=img, rotated=True)\n"
            "    if hit:\n"
            "        api.click(hit['x'], hit['y'])\n"
        )
        fixed = prelude_lint.lint(bad)
        self.assertIn("api.click_canvas(", fixed)

        dom_ok = (
            "def solve(api, cfg):\n"
            "    d = api.dom()\n"
            "    el = d['elements'][0]\n"
            "    api.click(el['x'], el['y'])\n"
        )
        self.assertEqual(prelude_lint.lint(dom_ok), dom_ok)

    def test_live_page_cdp_no_resend_on_mutating_input_and_before_press(self) -> None:
        b = object.__new__(live_page.LiveBrowser)
        b._lock = threading.Lock()
        b._cmd_id = 0
        sends = [0]

        class _TimeoutWs:
            def send(self, _s: str) -> None:
                sends[0] += 1

            def settimeout(self, _t: float) -> None:
                pass

            def recv(self) -> str:
                raise TimeoutError("simulated timeout after send")

            def close(self) -> None:
                pass

        b._ws = _TimeoutWs()
        b._connect = mock.MagicMock()  # type: ignore[method-assign]
        with self.assertRaises(TimeoutError):
            b.cdp("Input.dispatchMouseEvent", {"type": "mousePressed", "x": 10, "y": 10}, timeout=0.5)
        self.assertEqual(sends[0], 1)
        b._connect.assert_not_called()

        # VS-0202 before_press cancels cleanly after mouseMoved without mousePressed
        dispatched: list[str] = []
        b2 = object.__new__(live_page.LiveBrowser)
        b2.cdp = lambda m, p=None, **kw: dispatched.append(str((p or {}).get("type"))) or {}  # type: ignore[method-assign]
        b2._record = lambda *a, **kw: None  # type: ignore[method-assign]
        out = b2.click(10, 20, before_press=lambda: False)
        self.assertFalse(out["ok"])
        self.assertEqual(dispatched, ["mouseMoved"])

    def test_second_life_fail_closed_on_uncertain_risky_click(self) -> None:
        src = (ROOT / "src" / "second_life.py").read_text(encoding="utf-8")
        self.assertIn('r1.get("reason") not in ("cancelled_before_press", "not_found", "disabled", "eval_failed")', src)

    def test_things_velocity_spike_guard_and_pass2_fast_reach(self) -> None:
        f = things.Follower(itertools.count(1))
        # Fast small comet moving 24 px/frame in 0.05 s (480 px/s) -> Pass 2 keeps same ID!
        t1 = f.follow([(100.0, 100.0, 10.0, 10.0, 100, 100.0, 100.0)], 0.00)[0]
        t2 = f.follow([(112.0, 100.0, 10.0, 10.0, 100, 112.0, 100.0)], 0.03)[0]
        t3 = f.follow([(132.0, 100.0, 10.0, 10.0, 100, 132.0, 100.0)], 0.08)[0]
        self.assertEqual(t1.id, t2.id)
        self.assertEqual(t2.id, t3.id)

    def test_jev_402_sets_blocked_reason_and_refuses_start(self) -> None:
        j = jev_system1.JevSystemOne(api_key="", relay_url="http://127.0.0.1:1")
        self.assertEqual(j.eye_blocked_reason(), "")
        with mock.patch.object(j, "_get_session", return_value=None):
            fake_resp = mock.MagicMock()
            fake_resp.__enter__.return_value.read.return_value = json.dumps(
                {"ok": False, "error": "jev_http_402_out_of_credits", "status": 402, "answers": {}}
            ).encode("utf-8")
            with mock.patch("urllib.request.urlopen", return_value=fake_resp):
                r = j._ask_via_relay("ready", {"q": {"type": "noul", "instructions": "ok?"}})
        self.assertFalse(r["ok"])
        self.assertEqual(j.eye_blocked_reason(), "jev_402_out_of_credits")
        self.assertFalse(j.available)

        # Also verify raw HTTP 402 HTTPError from relay trips fail-closed breaker (not swallowed!)
        import urllib.error
        j2 = jev_system1.JevSystemOne(api_key="", relay_url="http://127.0.0.1:1")
        with mock.patch.object(j2, "_get_session", return_value=None):
            with mock.patch("urllib.request.urlopen", side_effect=urllib.error.HTTPError("http://x", 402, "Payment Required", {}, None)):
                r2 = j2._ask_via_relay("ready", {"q": {"type": "noul", "instructions": "ok?"}})
        self.assertFalse(r2["ok"])
        self.assertEqual(j2.eye_blocked_reason(), "jev_402_out_of_credits")
        self.assertFalse(j2.available)

        # Relay open-breaker HTTP 503 {"ok": false, "error": "jev_unavailable"} must trip breaker & refuse to Start!
        j3 = jev_system1.JevSystemOne(api_key="", relay_url="http://127.0.0.1:1")
        with mock.patch.object(j3, "_get_session", return_value=None):
            with mock.patch("urllib.request.urlopen", side_effect=urllib.error.HTTPError("http://x", 503, "Service Unavailable", {}, None)):
                r3 = j3._ask_via_relay("ready", {"q": {"type": "noul", "instructions": "ok?"}})
        self.assertFalse(r3["ok"])
        self.assertEqual(j3.eye_blocked_reason(), "jev_circuit_open")
        self.assertFalse(j3.available)

        # Negative control: benign error string containing digits "4021" must NOT false-trip the 402 breaker!
        j_benign = jev_system1.JevSystemOne(api_key="", relay_url="http://127.0.0.1:1")
        with mock.patch.object(j_benign, "_get_session", return_value=None):
            fake_b = mock.MagicMock()
            fake_b.__enter__.return_value.read.return_value = json.dumps(
                {"ok": False, "error": "temporary timeout on port 4021", "answers": {}}
            ).encode("utf-8")
            with mock.patch("urllib.request.urlopen", return_value=fake_b):
                rb = j_benign._ask_via_relay("ready", {"q": {"type": "noul", "instructions": "ok?"}})
        self.assertFalse(rb["ok"])
        self.assertEqual(j_benign.eye_blocked_reason(), "")
        self.assertTrue(j_benign.available)

        # End-to-end LiveAgent check: relay open breaker (503 jev_unavailable) -> refuses to click Start, returns infra_error (INVALID, never lost!)
        clicked_start: list[str] = []

        class _StubBrowser:
            def wait_ready(self, timeout_s: float = 6.0) -> None:
                pass

            def sense_dom(self) -> dict:
                return {
                    "url": "http://127.0.0.1:9/",
                    "text": "Start task",
                    "start_button": {"uid": "e_start", "x": 100, "y": 100},
                    "elements": [{"uid": "e_start", "tag": "button", "text": "Start task"}],
                }

            def click_el(self, uid: str, **kw: object) -> dict:
                clicked_start.append(uid)
                return {"ok": True}

            def release_all_keys(self) -> None:
                pass

        class _StubClaude:
            def __init__(self, *a: object, **kw: object) -> None:
                pass

            def ask(self, *a: object, **kw: object) -> str:
                return json.dumps({"plan": "stub", "prelude_code": "", "input_mode": "click", "wait_first": False})

            def close(self) -> None:
                pass

        agent = live_reflex.LiveAgent(_StubBrowser(), None, provider="claude", word_sight=True)
        agent.jev = jev_system1.JevSystemOne(api_key="", relay_url="http://127.0.0.1:1")
        with mock.patch.object(live_reflex, "ClaudeStreamSession", _StubClaude):
            with mock.patch.object(agent.jev, "_get_session", return_value=None):
                with mock.patch(
                    "urllib.request.urlopen",
                    side_effect=urllib.error.HTTPError("http://x", 503, "Service Unavailable", {}, None),
                ):
                    reason, summary = agent._run_claude_loop("Click Start task, then play.", time.monotonic(), time.monotonic() + 30.0)
        self.assertEqual(reason, "infra_error")
        self.assertIn("jev_circuit_open", summary)
        self.assertEqual(clicked_start, [])

    def test_vs0212_real_refusal_only_and_bounded_inflight_wait(self) -> None:
        """Exercise VS-0212 (warm, late, first, mid, healthy) + slow 5s healthy warm-up + bg open at exit + 402 inside 2s wait."""
        import textwrap
        from types import SimpleNamespace as N

        src = (ROOT / "src" / "live_reflex.py").read_text(encoding="utf-8")
        s0 = src.index("            def _eye_block_now() -> str:")
        s1 = src.index("            # Poll tightly", s0)
        env = {"time": time, "LiveBrowser": live_reflex.LiveBrowser}
        exec(
            "def _run_start_gate(self, _jev_warm_t, _warm_threads, sb, deadline):\n"
            + textwrap.indent(textwrap.dedent(src[s0:s1]), "    "),
            env,
        )
        gate_fn = env["_run_start_gate"]

        for stage in ("warm", "late", "first", "mid", "healthy", "slow_warm_5s", "bg_open_at_end", "late_402_in_2s"):
            clicks: list[str] = []
            eye = jev_system1.JevSystemOne(api_key="", relay_url="http://127.0.0.1:1")
            bg_release = threading.Event()
            bg_threads: list[threading.Thread] = []

            def _trip() -> dict:
                eye._mark_blocked(out_of_credits=True)
                return {"ok": False, "status": 402, "error": "jev_http_402_out_of_credits", "answers": {}}

            def _fake_ask(*a: object, **kw: object) -> dict:
                if stage == "first":
                    return _trip()
                return {"ok": True, "answers": {}, "img_sizes": {}, "model": "fake", "latency_ms": 0.0}

            eye.ask = _fake_ask  # type: ignore[method-assign]
            if stage == "warm":
                _trip()

            def _spawn_inflight(delay_s: float, *, trip_402: bool = False) -> threading.Thread:
                with eye._eye_cond:
                    eye._inflight += 1

                def _worker() -> None:
                    try:
                        bg_release.wait(timeout=delay_s)
                        if trip_402:
                            _trip()
                    finally:
                        with eye._eye_cond:
                            eye._inflight = max(0, eye._inflight - 1)
                            eye._eye_cond.notify_all()

                th = threading.Thread(target=_worker, daemon=True)
                th.start()
                bg_threads.append(th)
                return th

            def _loop(*_args: object) -> tuple[str, str]:
                pending: Any = N(join=lambda timeout=None: None)
                if stage == "slow_warm_5s":
                    pending = _spawn_inflight(5.0, trip_402=False)
                elif stage == "late_402_in_2s":
                    pending = _spawn_inflight(0.25, trip_402=True)
                warm_ts = [N(join=lambda timeout=None: _trip())] if stage == "late" else []
                ret = gate_fn(owner, pending, warm_ts, {"uid": "start_btn", "x": 4, "y": 5}, time.monotonic() + 15.0)
                if ret:
                    return ret
                sight = word_sight.WordSight(eye, {"dot": "the dot"}, "local fixture")
                self.assertEqual(sight.look(None), [])
                if stage == "mid":
                    _trip()
                if stage == "bg_open_at_end":
                    _spawn_inflight(3.0, trip_402=False)
                return "page_ended", "synthetic terminal"

            owner = N(
                stop_event=threading.Event(),
                word_sight=True,
                jev=eye,
                _trace=lambda *a: None,
                browser=N(actions=clicks, click_el=lambda uid, **kw: clicks.append(uid) or {"ok": True}),
                provider="claude",
                client=N(calls=0, total_input_tokens=0, total_output_tokens=0, total_cost_usd=0.0),
                _camera=None,
                _claude_main=None,
                _claude_spine=None,
                _claude_fast=None,
                _claude_canvas=None,
                _stop_cortex=lambda: None,
                _go_back=lambda: None,
                _last_rehearsal=None,
                _last_web_calibration=None,
                _run_claude_loop=_loop,
                max_seconds=15.0,
            )
            try:
                res = live_reflex.LiveAgent.run(owner, "local")
            finally:
                bg_release.set()
                for th in bg_threads:
                    th.join(timeout=1.0)

            if stage in ("warm", "late", "late_402_in_2s"):
                self.assertEqual(clicks, [], f"stage={stage} must not click Start")
                self.assertEqual(res["ended_reason"], "infra_error", f"stage={stage}")
                self.assertEqual(res["eye_blocked"], "jev_402_out_of_credits", f"stage={stage}")
                self.assertIsNotNone(res["eye_blocked_at"], f"stage={stage}")
            elif stage in ("first", "mid"):
                self.assertEqual(clicks, ["start_btn"], f"stage={stage}")
                self.assertEqual(res["ended_reason"], "page_ended", f"stage={stage} preserves raw terminal reason")
                self.assertEqual(res["eye_blocked"], "jev_402_out_of_credits", f"stage={stage}")
                self.assertIsNotNone(res["eye_blocked_at"], f"stage={stage}")
            else:
                # healthy, slow_warm_5s, bg_open_at_end: Start pressed once, eye_blocked is None (exit 0)!
                self.assertEqual(clicks, ["start_btn"], f"stage={stage} must press Start once")
                self.assertEqual(res["ended_reason"], "page_ended", f"stage={stage}")
                self.assertIsNone(res["eye_blocked"], f"stage={stage} open healthy request must not set eye_blocked")
                self.assertIsNone(res["eye_blocked_at"], f"stage={stage}")

    def test_word_sight_first_game_picture_sparse_motion(self) -> None:
        f0 = np.zeros((480, 640, 3), dtype=np.uint8)
        f0[100:112, 100:112] = 255
        f1 = np.zeros((480, 640, 3), dtype=np.uint8)
        f1[100:112, 130:142] = 255
        f2 = np.zeros((480, 640, 3), dtype=np.uint8)
        f2[100:112, 160:172] = 255
        frames = iter([(f1, {}), (f2, {}), (f2, {})])
        t0 = time.monotonic()
        (out_img, _), found = word_sight.first_game_picture((f0, {}), lambda: next(frames), lambda _im: [], wait_s=1.0)
        elapsed = time.monotonic() - t0
        self.assertEqual(found, [])
        self.assertIs(out_img, f2)
        self.assertLess(elapsed, 0.35)


if __name__ == "__main__":
    unittest.main()
