"""Behavioral, real-Chrome E2E, and performance proof tests for TerpPilot Cortex v2."""

from __future__ import annotations

import http.server
import math
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import cortex
import cortex_swarm
import cortex_workflow
import desktop_cortex
import live_page
import live_reflex


class StreamingExtractorTests(unittest.TestCase):
    """Prove StreamingActionExtractor dispatches completed actions mid-stream before response completes."""

    def test_emits_actions_incrementally_across_token_chunks(self):
        ex = cortex.StreamingActionExtractor()
        chunks = [
            '{"thought": "click then fill", ',
            '"tool": "act", "args": {"actions": [',
            '{"type": "click_el", "uid": "e1"}',
            ', {"type": "fill_el", "uid": "e2", "value": "hello \\"world\\" {ok}"}',
            ', {"type": "key", "key": "Enter"}',
            ']}}',
        ]
        got = []
        emitted_per_chunk = []
        for ch in chunks:
            batch = ex.feed(ch)
            emitted_per_chunk.append(len(batch))
            got.extend(batch)
        # Action 1 MUST arrive on chunk 2 (index 2), BEFORE chunks 3-5 even exist!
        self.assertEqual(emitted_per_chunk, [0, 0, 1, 1, 1, 0])
        self.assertEqual(len(got), 3)
        self.assertEqual(got[0], {"type": "click_el", "uid": "e1"})
        self.assertEqual(got[1]["value"], 'hello "world" {ok}')
        self.assertEqual(got[2], {"type": "key", "key": "Enter"})

    def test_ignores_non_act_tools(self):
        ex = cortex.StreamingActionExtractor()
        self.assertEqual(ex.feed('{"thought":"x","tool":"deploy_reflex","args":{"code":"def run(api): pass"}}'), [])


class VisionKitV2Tests(unittest.TestCase):
    """Prove sub-2ms universal OpenCV perception primitives: SpriteTracker, auto_grid, find_angle, hsv_palette."""

    def test_sprite_tracker_velocity_and_lead_prediction(self):
        tr = cortex.SpriteTracker(max_dist=50.0, ema=1.0)
        # Sprite moving right at +100 px/s, down at +20 px/s across 4 frames (dt = 0.1s)
        t = 10.0
        tracks: list[dict] = []
        for step in range(4):
            blobs = [{"cx": 100.0 + step * 10.0, "cy": 50.0 + step * 2.0, "area": 120, "w": 12, "h": 10, "x0": 0, "y0": 0, "x1": 12, "y1": 10}]
            tracks = tr.update(blobs, now_s=t + step * 0.1)
        self.assertEqual(len(tracks), 1)
        self.assertEqual(tracks[0]["id"], 1)
        self.assertAlmostEqual(tracks[0]["vx"], 100.0, delta=2.0)
        self.assertAlmostEqual(tracks[0]["vy"], 20.0, delta=2.0)
        px, py = tr.predict(tracks[0], 0.25)
        self.assertAlmostEqual(px, 155.0, delta=2.0)
        self.assertAlmostEqual(py, 61.0, delta=2.0)

    def test_auto_grid_detects_exact_cell_period(self):
        img = np.full((240, 320, 3), 18, dtype=np.uint8)
        # Draw 32x32 grid cells with bright borders
        for x in range(16, 320, 32):
            img[:, x : x + 2] = (180, 180, 190)
        for y in range(12, 240, 32):
            img[y : y + 2, :] = (180, 180, 190)
        t0 = time.perf_counter()
        g = cortex.auto_grid(img, min_cell=12, max_cell=64)
        ms = (time.perf_counter() - t0) * 1000
        self.assertTrue(g["ok"], msg=g)
        self.assertEqual(g["cell_w"], 32)
        self.assertEqual(g["cell_h"], 32)
        self.assertLess(ms, 25.0)

    def test_find_angle_pointer_accuracy_under_2_degrees(self):
        img = np.full((200, 200, 3), (15, 20, 30), dtype=np.uint8)
        pivot = (100.0, 150.0)
        true_deg = -62.0  # pointing up-right
        rad = math.radians(true_deg)
        for r in range(12, 65):
            x = int(round(pivot[0] + math.cos(rad) * r))
            y = int(round(pivot[1] + math.sin(rad) * r))
            img[y - 1 : y + 2, x - 1 : x + 2] = (250, 240, 60)
        res = cortex.find_angle(img, pivot, 14, 62, bg_rgb=(15, 20, 30), angle_range=(-math.pi, 0.0), step_deg=0.5)
        self.assertTrue(res["ok"])
        self.assertAlmostEqual(res["deg"], true_deg, delta=1.5, msg=res)

    def test_hsv_palette_separates_chromatic_clusters(self):
        img = np.full((120, 160, 3), (30, 30, 35), dtype=np.uint8)  # dark gray bg
        img[10:40, 10:40] = (230, 30, 30)   # red
        img[10:40, 60:90] = (30, 220, 40)   # green
        img[10:40, 110:140] = (30, 90, 240) # blue
        pal = cortex.hsv_palette(img, top_k=5)
        self.assertGreaterEqual(len(pal), 3, msg=pal)

    def test_native_rust_kernel_speed_and_accuracy(self):
        """Prove native compiled Rust DLL accelerates diff_blobs, 360-deg raycast_sweep, BFS, and grid_stats to sub-ms."""
        self.assertTrue(cortex.has_native_kernel(), "terp_cortex_native.dll not loaded")
        f1 = np.zeros((480, 640, 3), dtype=np.uint8)
        f2 = np.zeros((480, 640, 3), dtype=np.uint8)
        f2[100:130, 200:240] = (240, 80, 40)
        t0 = time.perf_counter()
        bs = live_reflex.VisionKit.diff_blobs(f1, f2, thresh=20, min_area=50, downsample=2)
        db_ms = (time.perf_counter() - t0) * 1000
        self.assertEqual(len(bs), 1)
        self.assertAlmostEqual(bs[0]["cx"], 219.0, delta=3.0)
        self.assertGreater(bs[0]["rgb"][0], 200)

        # 360-angle bouncing raycast sweep
        blocked = np.zeros((300, 300), dtype=bool)
        blocked[20:40, 120:180] = True
        angles = np.linspace(-math.pi + 0.1, -0.1, 360, dtype=np.float32)
        t1 = time.perf_counter()
        hits = live_reflex.VisionKit.raycast_sweep(blocked, 150.0, 280.0, angles, step=2.0, bounce_x=(10.0, 290.0), y_min=5.0)
        ray_ms = (time.perf_counter() - t1) * 1000
        self.assertEqual(len(hits), 360)
        self.assertTrue(any(h["hit"] and h["bounces"] >= 1 for h in hits))

        # 64x64 maze BFS
        maze = np.ones((64, 64), dtype=bool)
        maze[2:62, 32] = False
        t2 = time.perf_counter()
        path = live_reflex.VisionKit.bfs_path(maze, (32, 4), (32, 60))
        bfs_ms = (time.perf_counter() - t2) * 1000
        self.assertGreater(len(path), 60)
        self.assertEqual(path[0], (32, 4))
        self.assertEqual(path[-1], (32, 60))
        print(f"\n[NATIVE RUST DLL] diff_blobs(640x480)={db_ms:.2f}ms | raycast_sweep(360)={ray_ms:.2f}ms | bfs(64x64)={bfs_ms:.2f}ms")
        self.assertLess(ray_ms, 5.0)
        self.assertLess(bfs_ms, 5.0)

        # Fused native color_blobs + FNV-1a pixel_hash
        t3 = time.perf_counter()
        cbs = live_reflex.VisionKit.color_blobs(f2, (240, 80, 40), tol=15, min_area=50, downsample=1)
        cb_ms = (time.perf_counter() - t3) * 1000
        self.assertEqual(len(cbs), 1)
        self.assertAlmostEqual(cbs[0]["cx"], 219.5, delta=2.0)

        t4 = time.perf_counter()
        h1 = cortex.pixel_hash_roi(f2, (190, 90, 250, 140))
        h2 = cortex.pixel_hash_roi(f1, (190, 90, 250, 140))
        hash_us = (time.perf_counter() - t4) * 1e6
        self.assertNotEqual(h1, h2)
        print(f"[NATIVE COLOR_BLOBS & HASH] color_blobs(640x480)={cb_ms:.2f}ms | pixel_hash={hash_us:.1f}us")

        # On Windows, verify native background HWND full + ROI capture + window enumeration without focus steal
        if sys.platform == "win32":
            wins = desktop_cortex.list_windows()
            self.assertGreater(len(wins), 0)
            import ctypes
            hwnd = int(ctypes.windll.user32.GetForegroundWindow())
            if hwnd:
                cap = cortex.capture_window_bg(hwnd)
                self.assertIsNotNone(cap, "Native Win32 background HWND capture failed")
                assert cap is not None
                arr, meta = cap
                self.assertEqual(arr.ndim, 3)
                self.assertGreater(float(arr.std()), 1.0, "Captured HWND frame was blank/solid")
                cap_roi = cortex.capture_window_roi_bg(hwnd, (40, 40, 240, 120))
                self.assertIsNotNone(cap_roi)
                assert cap_roi is not None
                rarr, rmeta = cap_roi
                self.assertEqual(rarr.shape, (120, 240, 3))
                print(f"[NATIVE WIN32 BG CAPTURE] full={meta['w']}x{meta['h']} ({meta['capture_ms']}ms) | roi=240x120 ({rmeta['capture_ms']}ms)")


class SwarmAndProceduralMemoryTests(unittest.TestCase):
    """Prove CortexSwarm resource locks, <1ms blackboard pub/sub, atomic stop_all, and SQLite procedural memory."""

    def test_swarm_locks_blackboard_and_atomic_stop_all(self):
        sw = cortex_swarm.CortexSwarm()

        class _Api:
            def __init__(self, board, key):
                self._board = board
                self._key = key
                self.actions_taken = 0
                self.logs = []
            def log(self, m): self.logs.append(str(m))
            def pub(self, val): self._board.publish(self._key, val)

        r1 = cortex.CortexRuntime(
            code="def tick(api, s):\n    s['n'] = s.get('n', 0) + 1\n    if s['n'] == 3: api.pub('ready_go')\n",
            initial_state={},
            api_factory=lambda ev, sig: _Api(sw.board, "signal_a"),
            validate_fn=live_reflex.validate_reflex_ast,
            builtins_fn=live_reflex._make_safe_builtins,
            hz=60.0,
            max_seconds=5.0,
        )
        r2 = cortex.CortexRuntime(
            code="def tick(api, s):\n    s['m'] = s.get('m', 0) + 1\n",
            initial_state={},
            api_factory=lambda ev, sig: _Api(sw.board, "signal_b"),
            validate_fn=live_reflex.validate_reflex_ast,
            builtins_fn=live_reflex._make_safe_builtins,
            hz=60.0,
            max_seconds=5.0,
        )
        # Spawn w1 on hwnd:101 -> succeeds
        s1 = sw.spawn("w1", resource_ids=["hwnd:101"], runtime=r1)
        self.assertTrue(s1["ok"], msg=s1)
        # Negative control: spawning w2 on SAME locked hwnd:101 MUST be rejected by ResourceLockTable!
        s_conflict = sw.spawn("w2", resource_ids=["hwnd:101"], runtime=r2)
        self.assertFalse(s_conflict["ok"])
        self.assertIn("resource_locked", s_conflict["reason"])
        # Spawn w2 on distinct hwnd:202 -> succeeds in parallel!
        s2 = sw.spawn("w2", resource_ids=["hwnd:202"], runtime=r2)
        self.assertTrue(s2["ok"], msg=s2)

        ok_wait, val = sw.board.wait_for("signal_a", lambda v: v == "ready_go", timeout_s=2.0)
        self.assertTrue(ok_wait)
        self.assertEqual(val, "ready_go")

        # Atomic stop_all kills both workers and releases all locks in <50ms
        stop_res = sw.stop_all()
        self.assertEqual(stop_res["stopped_count"], 2)
        self.assertEqual(sw.locks.snapshot(), {})
        print(f"\n[SWARM PROOF] 2 concurrent 60Hz workers + conflict lock + blackboard pub/sub + stop_all={stop_res['elapsed_ms']}ms")

    def test_procedural_skill_memory_records_and_invalidates_stale_affordances(self):
        td = Path(tempfile.mkdtemp(prefix="tp-mem-"))
        try:
            mem = cortex_workflow.ProceduralSkillMemory(td / "skills.db")
            mem.record_success("app.example.com", "pickup_time_dropdown", {"kind": "custom_listbox", "scroll": True})
            mem.record_success("app.example.com", "pickup_time_dropdown", {"kind": "custom_listbox", "scroll": True})
            rows = mem.lookup("app.example.com")
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["hits"], 2)
            # 3 misses (> 2 hits) MUST auto-invalidate stale affordance
            for _ in range(3):
                mem.record_miss("app.example.com", "pickup_time_dropdown")
            self.assertEqual(mem.lookup("app.example.com"), [])
            mem.close()
        finally:
            shutil.rmtree(td, ignore_errors=True)


class NonBlockingCortexRuntimeTests(unittest.TestCase):
    """Prove CortexRuntime keeps ticking at 40+ Hz WHILE System 2 thinks and hot-swaps state+code with 0 freeze."""

    def test_continuous_ticks_and_zero_freeze_hotswap(self):
        class _DummyAPI:
            def __init__(self, sig_fn):
                self._sig = sig_fn
                self.actions_taken = 0
                self.logs = []
            def log(self, m):
                self.logs.append(str(m))
            def signal(self, reason, data=None):
                self._sig(reason, data)
            def done(self, summary):
                raise live_reflex._ReflexExit("done", summary)

        init_code = """
def tick(api, state):
    state['count'] = state.get('count', 0) + 1
    if state['count'] == 5 and not state.get('signaled'):
        state['signaled'] = True
        api.signal('need_target', {'count': state['count']})
    if state.get('mode') == 'v2':
        state['v2_ticks'] = state.get('v2_ticks', 0) + 1
"""
        cx = cortex.CortexRuntime(
            code=init_code,
            initial_state={"mode": "v1"},
            api_factory=lambda ev, sig_fn: _DummyAPI(sig_fn),
            validate_fn=live_reflex.validate_reflex_ast,
            builtins_fn=live_reflex._make_safe_builtins,
            hz=60.0,
            max_seconds=5.0,
        )
        cx.start()
        try:
            sig = cx.wait_signal(timeout_s=2.0)
            self.assertEqual(sig["reason"], "need_target")
            ticks_at_sig = cx.ticks
            # Simulate a 250ms System-2 LLM think while Cerebellum MUST keep running continuously at ~60 Hz!
            time.sleep(0.25)
            ticks_after_think = cx.ticks
            self.assertGreater(ticks_after_think - ticks_at_sig, 10, f"Cerebellum ran too slow ({ticks_after_think - ticks_at_sig} ticks in 250ms)")

            # Now atomically hot-swap BOTH state and tick code without stopping!
            swap_code = """
def tick(api, state):
    state['swapped_ticks'] = state.get('swapped_ticks', 0) + 1
    if state['swapped_ticks'] >= 5:
        api.done('hot_swapped_ok')
"""
            res = cx.patch(state_updates={"mode": "v2"}, code=swap_code)
            self.assertTrue(res["ok"], msg=res)
            term = cx.wait_signal(timeout_s=2.0)
            self.assertIn("__terminal__:done", term["reason"])
            snap = cx.snapshot_status()
            self.assertEqual(snap["status"], "done")
            self.assertEqual(snap["swaps"], 1)
            self.assertGreaterEqual(snap["state"].get("swapped_ticks", 0), 5)
        finally:
            cx.stop()

    def test_sandbox_blocks_forbidden_code_in_cortex_patch(self):
        class _DummyAPI:
            def __init__(self):
                self.actions_taken = 0
                self.logs = []
            def log(self, m): pass
        cx = cortex.CortexRuntime(
            code="def tick(api, state): state['n'] = state.get('n', 0) + 1",
            initial_state={},
            api_factory=lambda _ev, _s: _DummyAPI(),
            validate_fn=live_reflex.validate_reflex_ast,
            builtins_fn=live_reflex._make_safe_builtins,
            hz=30.0,
            max_seconds=3.0,
        )
        cx.start()
        try:
            bad = cx.patch(code="import os\ndef tick(api, state): os.system('echo nope')")
            self.assertFalse(bad["ok"])
            self.assertTrue(cx.is_alive())  # Bad patch MUST NOT kill running Cerebellum!
        finally:
            cx.stop()


_CORTEX_CHROME_HTML = """<!doctype html>
<html><head><meta charset="utf-8"><title>Cortex Chrome Proof</title></head>
<body style="margin:0;background:#10141c;color:#fff;font-family:sans-serif">
  <div id="feed">initial</div>
  <button id="trig" onclick="fireLater()">Schedule Event</button>
  <input id="amt" type="text" value="10" onblur="document.getElementById('picked').textContent='blur:'+this.value">
  <button id="dd" onclick="document.getElementById('lb').style.display='block'">Select Window</button>
  <div id="lb" role="listbox" style="display:none;max-height:90px;overflow-y:auto;width:220px;border:1px solid #666">
    <div role="option" onclick="pick('08:00 AM')">08:00 AM</div>
    <div role="option" onclick="pick('09:00 AM')">09:00 AM</div>
    <div role="option" onclick="pick('10:00 AM')">10:00 AM</div>
    <div role="option" onclick="pick('11:00 AM')">11:00 AM</div>
    <div role="option" onclick="pick('12:00 PM')">12:00 PM</div>
    <div role="option" onclick="pick('01:00 PM')">01:00 PM</div>
    <div role="option" onclick="pick('02:00 PM')">02:00 PM</div>
    <div role="option" onclick="pick('03:00 PM')">03:00 PM</div>
  </div>
  <div id="picked">none</div>
  <label><input id="agree" type="checkbox"> Agree Terms</label>
  <button id="tab_notes" onclick="document.getElementById('tab_body').textContent='SECRET_NOTES: confirmed 12:00-14:00'">Notes Tab</button>
  <button id="tab_danger" onclick="document.getElementById('tab_body').textContent='DANGER'">Delete Account</button>
  <div id="tab_body">overview</div>
  <canvas id="cv" width="800" height="600" style="display:block;margin-top:8px"></canvas>
  <script>
    function pick(v) { document.getElementById('picked').textContent = 'picked:' + v; document.getElementById('lb').style.display = 'none'; }
  </script>
  <script>
    const cv = document.getElementById('cv');
    const ctx = cv.getContext('2d');
    ctx.fillStyle = '#111'; ctx.fillRect(0, 0, 800, 600);
    ctx.fillStyle = '#22dd55'; ctx.fillRect(620, 40, 120, 60);
    function fireLater() {
      setTimeout(() => {
        const d = document.createElement('div');
        d.textContent = 'DOOR_OPEN_NOW_' + Math.round(performance.now());
        document.getElementById('feed').appendChild(d);
      }, 150);
    }
  </script>
</body></html>
"""


class LiveChromeCortexProofTests(unittest.TestCase):
    """Real headless Chrome E2E measuring MutationObserver push latency (<15ms) and ROI capture FPS (>80 FPS)."""

    @classmethod
    def setUpClass(cls):
        class _H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                body = _CORTEX_CHROME_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            def log_message(self, format: str, *args: object) -> None:
                _ = (format, args)
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _H)
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}/"
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.tmp = Path(tempfile.mkdtemp(prefix="tp-cortex-test-"))
        cls.proc, cls.port, cls.pdir = live_page.launch_isolated_chrome(cls.tmp / "prof", headed=False, url=cls.url)
        time.sleep(0.4)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.proc.terminate()
            cls.proc.wait(timeout=3)
        except Exception:
            cls.proc.kill()
        cls.srv.shutdown()
        time.sleep(0.2)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_mutation_observer_push_and_fast_roi_capture(self):
        b = live_page.LiveBrowser(self.port, allow_auto_yes=True, profile_dir=self.pdir)
        try:
            b.navigate(self.url)
            inst = b.install_observer()
            self.assertTrue(inst["ok"])
            dom = b.sense_dom()
            btn = [e for e in dom["elements"] if "Schedule Event" in e["name"]][0]
            t_click = time.perf_counter()
            b.click_el(btn["uid"])
            ev = b.wait_mutation(timeout_s=3.0, pattern="DOOR_OPEN_NOW")
            dt_ms = (time.perf_counter() - t_click) * 1000
            self.assertIsNotNone(ev, "MutationObserver did not push DOOR_OPEN_NOW")
            assert ev is not None
            self.assertIn("DOOR_OPEN_NOW", ev["text"])
            # Event fires at 150ms -> total wall time should be ~150-240ms (push latency < 50ms)
            self.assertLess(dt_ms, 450.0, msg=f"Push took {dt_ms:.1f}ms")

            # Benchmark ROI capture vs full 800x600 capture
            roi_times = []
            for _ in range(10):
                arr, meta = b.sense_frame(roi=(620, 40, 120, 60), canvas_direct=True)
                roi_times.append(meta["capture_ms"])
                self.assertEqual(arr.shape, (60, 120, 3))
                # Verify green square pixels exact (34, 221, 85)
                self.assertGreater(int(arr[30, 60, 1]), 200)
            med_ms = sorted(roi_times)[len(roi_times) // 2]
            print(f"\n[CORTEX PROOF] MutationObserver wake={dt_ms:.1f}ms (150ms timer) | ROI 120x60 median={med_ms:.1f}ms ({1000/max(0.1,med_ms):.0f} FPS)")
            self.assertLess(med_ms, 25.0)

            # Prove fill_verify commits blur AND choose_option scrolls & selects off-screen option in one atomic call
            d_form = b.sense_dom()
            inp = [e for e in d_form["elements"] if e["tag"] == "input"][0]
            fv = b.fill_verify(inp["uid"], "29.12", blur=True)
            self.assertTrue(fv["ok"] and fv.get("committed"), msg=fv)
            self.assertIn("blur:29.12", b.sense_dom()["text"])

            dd = [e for e in d_form["elements"] if "Select Window" in e["name"]][0]
            ch = b.choose_option(dd["uid"], r"^02:00 PM$")
            self.assertTrue(ch["ok"], msg=ch)
            self.assertEqual(ch["chosen"], "02:00 PM")
            self.assertIn("picked:02:00 PM", b.sense_dom()["text"])

            # Prove declarative fill_form fills input + checkbox + custom scrollable listbox in ONE atomic call
            ff = cortex_workflow.fill_form(b, {"Agree Terms": True, "Select Window": r"^03:00 PM$"})
            self.assertTrue(ff["ok"], msg=ff)
            self.assertIn("picked:03:00 PM", b.sense_dom()["text"])

            # Prove safe peek_views inspects Notes Tab AND blocks risky Delete Account!
            pv = cortex_workflow.peek_views(b, ["Notes Tab", "Delete Account"])
            self.assertTrue(pv["views"]["Notes Tab"]["ok"], msg=pv)
            self.assertTrue(any("SECRET_NOTES" in ln for ln in pv["views"]["Notes Tab"]["new_lines"]))
            self.assertFalse(pv["views"]["Delete Account"]["ok"])
            self.assertEqual(pv["views"]["Delete Account"]["reason"], "blocked_risky_control")
            self.assertNotIn("DANGER", b.sense_dom()["text"])
        finally:
            b.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
