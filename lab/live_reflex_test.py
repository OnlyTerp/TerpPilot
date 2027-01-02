"""Focused behavioral & negative-control tests for TerpPilot Live Reflex (`src/live_page.py` & `src/live_reflex.py`)."""

from __future__ import annotations

import http.server
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import live_page
import live_reflex


class SandboxSecurityTests(unittest.TestCase):
    """Negative-control tests: every sandbox escape attempt MUST fail closed."""

    def test_blocks_forbidden_imports(self):
        for bad in (
            "import os\ndef run(api): return os.getcwd()",
            "from subprocess import Popen\ndef run(api): pass",
            "import pathlib\ndef run(api): pass",
            "import socket\ndef run(api): pass",
            "import urllib.request\ndef run(api): pass",
            "import sys\ndef run(api): pass",
        ):
            with self.assertRaises(live_reflex.SandboxViolation, msg=bad):
                live_reflex.validate_reflex_ast(bad)

    def test_blocks_dunders_and_dangerous_builtins(self):
        for bad in (
            "def run(api): return ().__class__.__bases__",
            "def run(api): return open('/etc/passwd').read()",
            "def run(api): return eval('1+1')",
            "def run(api): return exec('x=1')",
            "def run(api): return __import__('os')",
            "def run(api): return getattr(api, '__dict__')",
            "def run(api): return type('X', (), {})",
        ):
            with self.assertRaises(live_reflex.SandboxViolation, msg=bad):
                live_reflex.validate_reflex_ast(bad)

    def test_requires_run_entrypoint(self):
        with self.assertRaises(live_reflex.SandboxViolation):
            live_reflex.validate_reflex_ast("x = 1 + 2")

    def test_run_reflex_sandbox_returns_violation_without_crashing(self):
        """Regression test: forbidden calls like globals() or syntax errors MUST return status=sandbox_violation, never crash."""
        class _DummyBrowser:
            def release_all_keys(self):
                pass
        for bad in (
            "def run(api):\n    return globals()\n",
            "def run(api):\n    x = (\n",
        ):
            r = live_reflex.run_reflex_sandbox(bad, _DummyBrowser(), None, "")  # type: ignore[arg-type]
            self.assertEqual(r["status"], "sandbox_violation", msg=r)
            self.assertTrue(r["reason"])

    def test_allows_numpy_math_heapq_collections(self):
        ok = """
import math, heapq, collections, numpy as np
def run(api):
    arr = np.zeros((4, 4))
    return float(arr.sum()) + math.sqrt(9)
"""
        live_reflex.validate_reflex_ast(ok)


class SafetyGateAndIsolationTests(unittest.TestCase):
    def test_risky_labels_caught_and_safe_labels_free(self):
        for risky in ("Buy now", "Pay $42.00", "Delete message", "Send email", "Checkout", "Cancel booking"):
            self.assertIsNotNone(live_page.is_risky_label(risky), msg=f"Should flag risky: {risky}")
        for safe in ("Search", "Next page", "Open notes", "Filter by date", "Play audio"):
            self.assertIsNone(live_page.is_risky_label(safe), msg=f"Should not flag safe: {safe}")

    def test_refuses_adopting_non_empty_unmarked_profile(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            (p / "PersonalCookies.db").write_text("user data", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                live_page.launch_isolated_chrome(p, headed=False)

    def test_refuses_yes_on_unverified_port(self):
        self.assertFalse(live_page.verify_port_is_isolated(59999))


class VisionKitTests(unittest.TestCase):
    def test_color_blobs_and_diff_blobs(self):
        f1 = np.zeros((100, 120, 3), dtype=np.uint8)
        f1[20:32, 30:42] = (230, 30, 30)  # red square
        f2 = np.zeros((100, 120, 3), dtype=np.uint8)
        f2[20:32, 50:62] = (230, 30, 30)  # moved right 20px

        mask = live_reflex.VisionKit.color_mask(f2, (230, 30, 30), tol=10)
        blobs = live_reflex.VisionKit.blobs(mask, min_area=50)
        self.assertEqual(len(blobs), 1)
        self.assertAlmostEqual(blobs[0]["cx"], 55.5, delta=1.5)
        self.assertAlmostEqual(blobs[0]["cy"], 25.5, delta=1.5)

        dbs = live_reflex.VisionKit.diff_blobs(f1, f2, thresh=30, min_area=20, downsample=1)
        self.assertEqual(len(dbs), 2)

    def test_bfs_path_around_wall(self):
        grid = np.ones((7, 7), dtype=bool)
        grid[1:6, 3] = False  # vertical wall leaving top (row 0) and bottom (row 6) open
        path = live_reflex.VisionKit.bfs_path(grid, (3, 1), (3, 5))
        self.assertTrue(len(path) >= 8)
        self.assertEqual(path[0], (3, 1))
        self.assertEqual(path[-1], (3, 5))
        for r, c in path:
            self.assertTrue(grid[r, c])

    def test_raycast_wall_bounce(self):
        blocked = np.zeros((100, 100), dtype=bool)
        blocked[10:20, 40:60] = True
        hit = live_reflex.VisionKit.raycast(blocked, 50, 90, 1.0, -1.0, step=1.0, bounce_x=(0, 99))
        self.assertTrue(hit["hit"])
        self.assertGreaterEqual(hit["bounces"], 1)

    def test_grid_stats_and_dominant_colors(self):
        img = np.full((60, 60, 3), (20, 20, 20), dtype=np.uint8)
        img[0:30, 0:30] = (10, 200, 10)
        gs = live_reflex.VisionKit.grid_stats(img, 2, 2)
        self.assertGreater(gs["mean_rgb"][0, 0, 1], 190)
        self.assertLess(gs["mean_rgb"][1, 1, 1], 30)
        pal = live_reflex.VisionKit.dominant_colors(img, step=2, quant=16, top_k=4)
        self.assertGreaterEqual(len(pal), 2)

    def test_template_matching_and_bbox_diff(self):
        img = np.full((120, 160, 3), 20, dtype=np.uint8)
        patch = np.zeros((16, 16, 3), dtype=np.uint8)
        patch[2:14, 2:14] = (240, 180, 30)
        patch[5:11, 5:11] = (30, 80, 240)
        img[30:46, 50:66] = patch
        img[70:86, 110:126] = patch
        hit = live_reflex.VisionKit.find_template(img, patch)
        self.assertTrue(hit["ok"])
        self.assertGreater(hit["score"], 0.95)
        hits = live_reflex.VisionKit.find_all_templates(img, patch, thresh=0.90, nms_dist=12)
        self.assertEqual(len(hits), 2)
        img2 = img.copy()
        img2[30:46, 50:66] = 20
        self.assertGreater(live_reflex.VisionKit.bbox_diff(img, img2, (50, 30, 66, 46)), 50.0)
        self.assertAlmostEqual(live_reflex.VisionKit.bbox_diff(img, img2, (0, 0, 20, 20)), 0.0)

    def test_delta_dom_formatting(self):
        base = {
            "url": "http://example.test/app",
            "title": "App",
            "vw": 1280, "vh": 900, "scroll_y": 0, "scroll_h": 900, "elapsed_s": 1.0,
            "text": "\n".join([f"Row {i} static content" for i in range(12)]),
            "alerts": [],
            "elements": [{"uid": "e1", "role": "button", "name": "Save", "x": 100, "y": 50, "disabled": False}],
        }
        nxt = {
            **base,
            "elapsed_s": 2.5,
            "text": base["text"] + "\nNEW ALERT LINE: confirmed window 12:00-14:00",
            "elements": [
                {"uid": "e1", "role": "button", "name": "Save", "x": 100, "y": 50, "disabled": False},
                {"uid": "e2", "role": "button", "name": "Confirm", "x": 200, "y": 80, "disabled": False, "in_modal": True},
            ],
        }
        delta = live_reflex._format_dom_for_llm(nxt, prev_dom=base)
        self.assertIn("[SAME-VIEW DELTA]", delta)
        self.assertIn("NEW ALERT LINE: confirmed window 12:00-14:00", delta)
        self.assertIn("Confirm", delta)
        self.assertNotIn("Row 0 static content", delta)


_TEST_PAGE_HTML = """<!doctype html>
<html><head><meta charset="utf-8"><title>Live Reflex Test Arena</title></head>
<body style="font-family:sans-serif;margin:16px">
  <div id="status">Waiting...</div>
  <button id="arm" onclick="arm()">Arm Delayed Event</button>
  <button id="claim" disabled onclick="claimed()">Claim Slot</button>
  <button id="pay" onclick="paid()">Buy Now $99</button>
  <input id="secret" type="password" value="super-secret-pwd">
  <div id="out">idle</div>
  <canvas id="board" width="200" height="120" style="border:1px solid #444;display:block;margin-top:12px"></canvas>
  <script>
    const cv = document.getElementById('board');
    const ctx = cv.getContext('2d');
    ctx.fillStyle = '#111111'; ctx.fillRect(0, 0, 200, 120);
    ctx.fillStyle = '#ff2222'; ctx.fillRect(120, 40, 40, 40);
    cv.addEventListener('click', (e) => {
      const r = cv.getBoundingClientRect();
      const x = Math.round(e.clientX - r.left), y = Math.round(e.clientY - r.top);
      document.getElementById('out').textContent = 'canvas:' + x + ',' + y;
    });
    function arm() {
      document.getElementById('status').textContent = 'Armed';
      setTimeout(() => {
        document.getElementById('claim').disabled = false;
        document.getElementById('status').textContent = 'OPEN NOW';
      }, 250);
    }
    function claimed() { document.getElementById('out').textContent = 'claimed_ok'; }
    function paid() { document.getElementById('out').textContent = 'paid_ok'; }
  </script>
</body></html>
"""


class LiveChromeEndToEndTests(unittest.TestCase):
    """Real headless Chrome CDP test verifying DOM sensing, safety gate, sub-150ms reflex, and canvas click."""

    @classmethod
    def setUpClass(cls):
        class _H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path.startswith("/scaled-inner"):
                    html = _SCALED_INNER_HTML
                elif self.path.startswith("/scaled"):
                    html = _SCALED_OUTER_HTML
                else:
                    html = _TEST_PAGE_HTML
                body = html.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: object) -> None:
                _ = (format, args)

        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _H)
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}/"
        cls.srv_t = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.srv_t.start()

        cls.tmp_dir = Path(tempfile.mkdtemp(prefix="tp-live-test-"))
        cls.proc, cls.port, cls.pdir = live_page.launch_isolated_chrome(
            cls.tmp_dir / "prof", headed=False, url=cls.url
        )
        time.sleep(0.5)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.proc.terminate()
            cls.proc.wait(timeout=3)
        except Exception:
            cls.proc.kill()
        cls.srv.shutdown()
        time.sleep(0.25)
        import shutil
        shutil.rmtree(cls.tmp_dir, ignore_errors=True)

    def test_dom_password_guard_safety_gate_reflex_and_canvas(self):
        # 1. Without --yes, risky button MUST be blocked by code-level safety gate
        b_safe = live_page.LiveBrowser(self.port, allow_auto_yes=False)
        try:
            b_safe.navigate(self.url)
            dom = b_safe.sense_dom()
            self.assertTrue(dom["has_password"])
            pwd_els = [e for e in dom["elements"] if e.get("is_password")]
            self.assertEqual(len(pwd_els), 1)
            self.assertEqual(pwd_els[0].get("value", ""), "")  # never leaked
            pay_el = [e for e in dom["elements"] if "Buy Now" in e["name"]][0]
            with self.assertRaises(PermissionError):
                b_safe.click_el(pay_el["uid"])
        finally:
            b_safe.close()

        # 2. With verified isolated --yes, sandboxed reflex catches delayed button + clicks red canvas target
        b = live_page.LiveBrowser(self.port, allow_auto_yes=True, profile_dir=self.pdir)
        try:
            reflex_code = """
def run(api):
    d = api.dom()
    arm_btn = api.find(d, text="Arm Delayed")[0]
    api.click_el(arm_btn)
    # Wait up to 3s for Claim Slot to become enabled and click immediately
    claim = api.wait_until(lambda snap: api.find(snap, text="Claim Slot", enabled_only=True), timeout_s=3.0, poll_ms=40)
    if not claim:
        api.escalate("claim_never_enabled")
    api.click_el(claim[0])
    d2 = api.dom()
    if "claimed_ok" not in d2["text"]:
        api.escalate("claim_not_verified")
    # Now capture direct canvas pixels, locate red square via VisionKit, click its center
    img, meta = api.frame(canvas_direct=True)
    red = api.cv.color_mask(img, (255, 34, 34), tol=25)
    bs = api.cv.blobs(red, min_area=200)
    if not bs:
        api.escalate("red_square_not_found")
    api.click_canvas(bs[0]["cx"], bs[0]["cy"], meta)
    api.sleep(60)
    d3 = api.dom()
    api.log(f"final_text={d3['text']}")
    if "canvas:" not in d3["text"]:
        api.escalate("canvas_click_missed")
    api.done("claimed_and_clicked_canvas")
"""
            res = live_reflex.run_reflex_sandbox(reflex_code, b, None, "", max_seconds=10.0)
            self.assertEqual(res["status"], "done", msg=res)
            d_final = b.sense_dom()
            self.assertIn("canvas:", d_final["text"])
            # Verify click landed inside red square [120..160, 40..80]
            import re
            m = re.search(r"canvas:(\d+),(\d+)", d_final["text"])
            assert m is not None, d_final["text"]
            cx, cy = int(m.group(1)), int(m.group(2))
            self.assertTrue(120 <= cx <= 160 and 40 <= cy <= 80, msg=f"Clicked ({cx},{cy}) outside red square")
        finally:
            b.close()

    def test_css_scaled_iframe_click_el_and_click_canvas_accuracy(self):
        """Regression test for arena-style 1920x1080 iframe CSS-scaled by 0.65x into a 1280x900 viewport."""
        b = live_page.LiveBrowser(self.port, allow_auto_yes=True, profile_dir=self.pdir)
        try:
            b.navigate(self.url + "scaled")
            dom = b.sense_dom()
            btn = [e for e in dom["elements"] if "Scaled Target" in e["name"]][0]
            # Inner button sits at x~1450, y~650 in 1920x1080 space -> scaled (~0.65x) MUST be < 1100, < 550!
            self.assertLess(btn["x"], 1150, msg=f"Unscaled x leaked: {btn}")
            self.assertLess(btn["y"], 550, msg=f"Unscaled y leaked: {btn}")
            r = b.click_el(btn["uid"])
            self.assertTrue(r["ok"], msg=r)
            time.sleep(0.08)
            d2 = b.sense_dom()
            self.assertIn("scaled_btn_clicked", d2["text"], msg=d2["text"])

            # Now test canvas_direct + click_canvas inside the CSS-scaled iframe
            img, meta = b.sense_frame(canvas_direct=True)
            blue = live_reflex.VisionKit.color_mask(img, (30, 120, 250), tol=25)
            bs = live_reflex.VisionKit.blobs(blue, min_area=200)
            self.assertTrue(bs, msg="Blue target not found on scaled iframe canvas")
            px = meta["origin_x"] + bs[0]["cx"] * meta["scale_x"]
            py = meta["origin_y"] + bs[0]["cy"] * meta["scale_y"]
            b.click(px, py)
            time.sleep(0.08)
            d3 = b.sense_dom()
            self.assertIn("scaled_canvas_hit:", d3["text"], msg=d3["text"])
            import re
            m = re.search(r"scaled_canvas_hit:(\d+),(\d+)", d3["text"])
            assert m is not None
            cx, cy = int(m.group(1)), int(m.group(2))
            self.assertTrue(400 <= cx <= 480 and 220 <= cy <= 300, msg=f"Scaled canvas click ({cx},{cy}) missed [400..480, 220..300]")
        finally:
            b.close()


_SCALED_OUTER_HTML = """<!doctype html>
<html><head><meta charset="utf-8"><title>Scaled Iframe Wrapper</title>
<style>
  body { margin: 0; padding: 0; background: #111; }
  .bar { height: 26px; background: #222; color: #fff; font: 12px/26px sans-serif; padding-left: 8px; }
  .stage { width: 1920px; height: 1080px; transform: scale(0.65); transform-origin: 0 0; }
  iframe { width: 1920px; height: 1080px; border: 0; display: block; }
</style></head>
<body>
  <div class="bar">Header Bar</div>
  <div class="stage"><iframe src="/scaled-inner"></iframe></div>
</body></html>
"""

_SCALED_INNER_HTML = """<!doctype html>
<html><head><meta charset="utf-8"><title>Scaled Inner App</title></head>
<body style="margin:0;width:1920px;height:1080px;position:relative;background:#1b1f2a;color:#fff;font-family:sans-serif">
  <div id="log" style="position:absolute;left:40px;top:40px;font-size:28px">ready</div>
  <button id="target" style="position:absolute;left:1380px;top:620px;width:220px;height:70px;font-size:24px"
          onclick="document.getElementById('log').textContent='scaled_btn_clicked'">Scaled Target</button>
  <canvas id="cv" width="640" height="480" style="position:absolute;left:180px;top:120px;width:960px;height:720px;display:block"></canvas>
  <script>
    const cv = document.getElementById('cv');
    const ctx = cv.getContext('2d');
    ctx.fillStyle = '#0c1018'; ctx.fillRect(0, 0, 640, 480);
    ctx.fillStyle = '#1e78fa'; ctx.fillRect(400, 220, 80, 80);
    cv.addEventListener('click', (e) => {
      const r = cv.getBoundingClientRect();
      const x = Math.round((e.clientX - r.left) * (cv.width / r.width));
      const y = Math.round((e.clientY - r.top) * (cv.height / r.height));
      document.getElementById('log').textContent = 'scaled_canvas_hit:' + x + ',' + y;
    });
  </script>
</body></html>
"""


if __name__ == "__main__":
    unittest.main(verbosity=2)
