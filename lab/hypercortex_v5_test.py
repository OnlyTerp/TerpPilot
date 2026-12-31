"""Unit and behavioral regression tests for HyperCortex v5 (PhysicsDream, canvas_lost guard, shape-safe diff, zero-LLM calibrate+solve)."""

from __future__ import annotations

import sys
import time
import threading
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import physics_dream
import hyper_world
import live_reflex


def test_physics_dream_learns_gravity_bounce_and_beats_straight_line() -> None:
    """PhysicsDream discovers gravity + wall bounce restitution and beats straight-line 1s ahead."""
    W, H, DT = 400.0, 300.0, 1.0 / 60.0
    g_y = 260.0
    rest = 0.88
    rad = 12.0
    rng = np.random.default_rng(7)
    x = np.array([120.0, 90.0], dtype=np.float64)
    v = np.array([145.0, -40.0], dtype=np.float64)
    traj = []
    for _ in range(260):
        traj.append(x + rng.normal(0.0, 0.25, 2))
        v = v + np.array([0.0, g_y * DT])
        x = x + v * DT
        if x[0] < rad:
            x[0] = 2 * rad - x[0]
            v[0] = abs(v[0]) * rest
        elif x[0] > W - rad:
            x[0] = 2 * (W - rad) - x[0]
            v[0] = -abs(v[0]) * rest
        if x[1] < rad:
            x[1] = 2 * rad - x[1]
            v[1] = abs(v[1]) * rest
        elif x[1] > H - rad:
            x[1] = 2 * (H - rad) - x[1]
            v[1] = -abs(v[1]) * rest
    tr = np.asarray(traj, dtype=np.float64)

    t0 = time.perf_counter()
    laws = physics_dream.learn_laws([tr[:180]], width=W, height=H, dt=DT)
    learn_ms = (time.perf_counter() - t0) * 1000.0
    gx, gy = laws.pull_px_s2()
    assert abs(gx) < 25.0, f"Unexpected horizontal pull {gx}"
    assert abs(gy - g_y) < 35.0, f"Expected gravity ~{g_y}, got {gy}"
    assert laws.low[1] == "bounce", f"Expected Y bounce, got {laws.low}"
    assert abs(laws.restitution[1] - rest) < 0.08, f"Expected restitution ~{rest}, got {laws.restitution[1]}"

    # Compare 1-second (60-step) rollout error vs straight-line extrapolation
    v_est = physics_dream.law_speed(tr[:180], laws, dt=DT)
    pred_dream = physics_dream.ahead(laws, tr[179], v_est, 60)[-1]
    v_naive = (tr[179] - tr[175]) / (4 * DT)
    pred_line = tr[179] + v_naive * (60 * DT)
    truth = tr[239]
    err_dream = float(np.hypot(*(pred_dream - truth)))
    err_line = float(np.hypot(*(pred_line - truth)))
    assert err_dream < 12.0, f"Dream 1s error too high: {err_dream:.1f}px"
    assert err_dream < err_line * 0.25, f"Dream ({err_dream:.1f}px) did not crush straight-line ({err_line:.1f}px)"
    assert learn_ms < 150.0, f"Law learning too slow: {learn_ms:.1f}ms"


def test_physics_dream_key_control_and_surprise_detector() -> None:
    """DreamEngine learns player key control and fires surprise when reality abruptly teleports/breaks law."""
    W, H, DT = 640.0, 480.0, 1.0 / 30.0
    eng = physics_dream.DreamEngine()
    # Entity 1: player controlled by ArrowLeft/ArrowRight (step speed = 180 px/s)
    # Entity 2: autonomous ball moving constantly at (+120, +60) px/s
    px, py = 320.0, 420.0
    bx, by = 100.0, 100.0
    t = 0.0
    for step in range(90):
        key = "ArrowRight" if (step // 15) % 2 == 0 else "ArrowLeft"
        vx_p = 180.0 if key == "ArrowRight" else -180.0
        px = float(np.clip(px + vx_p * DT, 20.0, W - 20.0))
        bx = float(bx + 120.0 * DT)
        by = float(by + 60.0 * DT)
        if bx > W - 15:
            bx = 2 * (W - 15) - bx
        ents = [
            {"id": 1, "kind": "dynamic", "x": px, "y": py, "color": "cyan", "area": 400, "w": 80, "h": 14},
            {"id": 2, "kind": "dynamic", "x": bx, "y": by, "color": "white", "area": 64, "w": 10, "h": 10},
        ]
        eng.observe(ents, width=W, height=H, ts=t, active_keys=[key])
        t += DT

    laws = eng.learn(min_points=14, controlled_id=1)
    assert 1 in laws and abs(laws[1].key_per_tick[0] - 180.0) < 35.0, f"Key authority not learned: {laws.get(1)}"
    assert 2 in laws, "Autonomous entity law missing"
    # Batched counterfactual rollout (2 candidate plans: hold Left vs hold Right)
    fut = eng.rollout(entity_id=1, key_seq=[["ArrowLeft"], ["ArrowRight"]], steps=15, dt=DT)
    assert fut.shape == (15, 2, 2)
    assert fut[-1, 1, 0] > fut[-1, 0, 0] + 100.0, f"Counterfactual right plan should move right of left plan: {fut[-1]}"

    # Register forecast for autonomous ball (id=2), then inject sudden 160px regime shock -> must trigger surprise!
    eng.register_prediction(
        [{"id": 2, "kind": "dynamic", "x": bx, "y": by}],
        horizon_steps=6,
    )
    surprised_hit = False
    for _ in range(8):
        eng._frame_idx += 1
        res = eng.check_surprise([{"id": 2, "kind": "dynamic", "x": 40.0, "y": 420.0}], err_thresh_px=30.0)
        if res["surprised"]:
            surprised_hit = True
            assert res["entity_id"] == 2 and res["max_err_px"] > 100.0
            break
    assert surprised_hit, "Expected surprise detector to fire on sudden law divergence"


def test_shape_safe_diff_mask_and_canvas_lost_guard() -> None:
    """VisionKit.diff_mask handles shape changes without crashing and api.frame raises clean escalate on canvas_lost."""
    f1 = np.zeros((480, 640, 3), dtype=np.uint8)
    f2 = np.full((937, 1580, 3), 200, dtype=np.uint8)
    mask = live_reflex.VisionKit.diff_mask(f1, f2, thresh=25)
    assert mask.shape == (480, 640) and mask.all()

    # Fake browser simulating canvas_lost on frame 2 -> ReflexAPI.frame must raise clean escalate (not ValueError!)
    class _FakeBrowser:
        def __init__(self) -> None:
            self.calls = 0

        def sense_frame(self, **kwargs):
            self.calls += 1
            if self.calls == 1:
                return f1, {"source": "canvas", "canvas_lost": False}
            return f2, {"source": "cdp", "canvas_lost": True, "prev_canvas_shape": [480, 640]}

        def sense_dom(self):
            return {"url": "http://test", "page_ended": False, "elements": [], "text": ""}

        def release_all_keys(self):
            pass

    r = live_reflex.run_reflex_sandbox(
        "def run(api):\n    a, _ = api.frame()\n    b, _ = api.frame()\n    return api.cv.diff_mask(a, b)\n",
        _FakeBrowser(),  # type: ignore[arg-type]
        None,
        "test",
        max_seconds=5.0,
    )
    assert r["status"] == "escalate" and "canvas_lost" in r["reason"], f"Unexpected result: {r}"


def test_zero_llm_calibrate_and_solve_sandbox() -> None:
    """Pre-flight calibrate(frame) -> cfg feeds solve(api, cfg) inside sandbox with zero LLM calls."""
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    frame[80:110, 140:170] = [255, 40, 40]

    class _FakeBrowser:
        def __init__(self) -> None:
            self.clicks: list[tuple[float, float]] = []

        def sense_frame(self, **kwargs):
            return frame, {"source": "canvas", "canvas_lost": False, "origin_x": 10.0, "origin_y": 20.0, "scale_x": 1.0, "scale_y": 1.0}

        def sense_dom(self):
            return {"url": "http://test", "page_ended": False, "elements": [], "text": ""}

        def click(self, x, y, **kwargs):
            self.clicks.append((float(x), float(y)))
            return {"ok": True}

        def release_all_keys(self):
            pass

    prelude = """
def calibrate(frame):
    blobs = VisionKit.blobs(VisionKit.color_mask(frame, (255, 40, 40), tol=20), min_area=100)
    if not blobs:
        return None
    return {"tx": blobs[0]["cx"], "ty": blobs[0]["cy"]}

def solve(api, cfg):
    img, meta = api.frame()
    api.click_canvas(cfg["tx"], cfg["ty"], meta)
    api.done("clicked_calibrated_target")
"""
    entry = """
def run(api):
    img, meta = api.frame(canvas_direct=True)
    cfg = calibrate(img)
    if not isinstance(cfg, dict):
        api.escalate("calibrate_unsure")
    return solve(api, cfg)
"""
    fb = _FakeBrowser()
    r = live_reflex.run_reflex_sandbox(
        entry, fb, None, "test", max_seconds=5.0, prelude_code=prelude,  # type: ignore[arg-type]
    )
    assert r["status"] == "done", f"Expected done, got {r}"
    assert len(fb.clicks) == 1
    assert abs(fb.clicks[0][0] - (10.0 + 154.5)) < 2.0 and abs(fb.clicks[0][1] - (20.0 + 94.5)) < 2.0


def test_physics_dream_jitter_adaptive_step_and_honest_idk_fallback() -> None:
    """Above 1px jitter PhysicsDream widens STEP=12 to stay accurate, and sets confident=False on erratic chaos."""
    W, H, DT = 400.0, 300.0, 1.0 / 60.0
    rng = np.random.default_rng(19)
    x = np.array([60.0, 70.0], dtype=np.float64)
    v = np.array([120.0, -30.0], dtype=np.float64)
    noisy = []
    for _ in range(200):
        noisy.append(x + rng.normal(0.0, 1.6, 2))
        v = v + np.array([0.0, 220.0 * DT])
        x = x + v * DT
        if x[0] < 12 or x[0] > W - 12:
            x[0] = np.clip(x[0], 12, W - 12)
            v[0] = -v[0]
        if x[1] < 12 or x[1] > H - 12:
            x[1] = np.clip(x[1], 12, H - 12)
            v[1] = -v[1]
    laws_j = physics_dream.learn_laws([np.asarray(noisy)], width=W, height=H, dt=DT)
    assert laws_j.jitter_px > 1.0, f"Expected jitter > 1.0px, got {laws_j.jitter_px}"
    assert laws_j.confident, f"Expected confident law under 1.6px jitter with adaptive STEP=12: {laws_j}"
    assert abs(laws_j.pull_px_s2()[1] - 220.0) < 60.0, f"Expected ~220 gravity under 1.6px jitter, got {laws_j.pull_px_s2()}"

    # Pure random walk / chaotic motion -> must honestly report confident=False and fall back to straight line!
    chaos = np.cumsum(rng.normal(0.0, 8.0, (120, 2)), axis=0) + np.array([200.0, 150.0])
    chaos = np.clip(chaos, 30.0, np.array([W - 30.0, H - 30.0]))
    laws_c = physics_dream.learn_laws([chaos], width=W, height=H, dt=DT)
    assert not laws_c.confident, f"Expected confident=False on pure chaos, got {laws_c}"
    assert np.allclose(laws_c.drag, 1.0) and np.allclose(laws_c.pull_per_tick, 0.0)


def test_subpixel_weighted_centroid_precision() -> None:
    """HyperWorld full-res contrast-weighted centroid tracks an anti-aliased moving disc to <0.35 px."""
    if not hyper_world.has_hyper_native():
        return
    hw = hyper_world.HyperWorld(step_px=2)
    yy, xx = np.mgrid[0:240, 0:320].astype(np.float64)
    errs: list[float] = []
    for i in range(12):
        tx = 80.0 + i * 2.35
        ty = 110.0 + i * 1.15
        dist = np.hypot(xx - tx, yy - ty)
        alpha = np.clip(9.0 - dist, 0.0, 1.0)
        frame = np.full((240, 320, 3), 20, dtype=np.uint8)
        frame[:, :, 0] = np.clip(20 + alpha * 225, 0, 255).astype(np.uint8)
        frame[:, :, 1] = np.clip(20 + alpha * 40, 0, 255).astype(np.uint8)
        frame[:, :, 2] = np.clip(20 + alpha * 40, 0, 255).astype(np.uint8)
        snap = hw.step(frame, ts=i * (1.0 / 30.0))
        if i >= 2 and snap["moving"]:
            m = snap["moving"][0]
            errs.append(float(np.hypot(m["x"] - tx, m["y"] - ty)))
    assert errs and float(np.median(errs)) < 0.35, f"Sub-pixel centroid error too large: {errs}"


if __name__ == "__main__":
    test_physics_dream_learns_gravity_bounce_and_beats_straight_line()
    print("[PASS] test_physics_dream_learns_gravity_bounce_and_beats_straight_line")
    test_physics_dream_key_control_and_surprise_detector()
    print("[PASS] test_physics_dream_key_control_and_surprise_detector")
    test_physics_dream_jitter_adaptive_step_and_honest_idk_fallback()
    print("[PASS] test_physics_dream_jitter_adaptive_step_and_honest_idk_fallback")
    test_shape_safe_diff_mask_and_canvas_lost_guard()
    print("[PASS] test_shape_safe_diff_mask_and_canvas_lost_guard")
    test_zero_llm_calibrate_and_solve_sandbox()
    print("[PASS] test_zero_llm_calibrate_and_solve_sandbox")
    test_subpixel_weighted_centroid_precision()
    print("[PASS] test_subpixel_weighted_centroid_precision")
    print("ALL HYPERCORTEX V5 TESTS PASSED")
