"""Clean-Room Integrity Audit + Cross-Model Rehearsal Behavioral Regression Tests."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import live_reflex
import sim_rehearsal as rehearsal


def test_adversarial_clean_room_audit() -> None:
    """Assert 0 benchmark task/game names, 0 single-game solvers, and 0 leaked prompt heuristics across src/ and native/."""
    banned = re.compile(
        r"(?:"
        r"quadrapassel|nibbles|pingus|frozen[_\s-]bubble|cuewright|labelcrest|nightbell|"
        r"skyfold|rushvale|campfinch|wrenfield|hushgate|tickmoor|automod|"
        r"aim_trainer|click_grid|neon_breakout|"
        r"polyomino_drop|tp_polyomino_best_drop|bounce_optics|tp_bounce_optics_sweep|"
        r"plan_safe_path|tp_plan_safe_path|actor_tool_driver|"
        r"dellacherie|el-tetris|renotify|is_spoiler|hidden route|"
        r"walk off cliffs|standby drifting|leave no order working|held/pending review queue|"
        r"translucent shadows/ghost previews|double-turn self-collisions"
        r")",
        re.I,
    )
    cortex_extra = re.compile(r"(?:banner overlays.*HURRY|HURRY,\s*countdowns)", re.I)
    scan_dirs = [ROOT / "src", ROOT / "native" / "terp_cortex_native" / "src"]
    hits: list[str] = []
    for sd in scan_dirs:
        if not sd.exists():
            continue
        for p in sorted(sd.rglob("*")):
            if not p.is_file() or p.suffix not in (".py", ".rs", ".toml"):
                continue
            txt = p.read_text(encoding="utf-8", errors="replace")
            for m in banned.finditer(txt):
                ln_no = txt.count("\n", 0, m.start()) + 1
                hits.append(f"{p.relative_to(ROOT)}:{ln_no}: {m.group(0)!r}")
            for m in cortex_extra.finditer(txt):
                ln_no = txt.count("\n", 0, m.start()) + 1
                hits.append(f"{p.relative_to(ROOT)}:{ln_no}: {m.group(0)!r}")
    assert not hits, "Clean-room contamination detected:\n" + "\n".join(hits)


def test_cross_model_rehearsal_fixes_buggy_solver_across_two_diverse_worlds() -> None:
    """Rehearsal detects a broken calibration/control solver across 2 distinct synthetic worlds and mends it to 100%."""
    world_dark = r"""
class PracticeEnv:
    def reset(self, seed):
        self.rng = random.Random(seed)
        self.w = 320 + (seed % 3) * 40
        self.h = 240 + (seed % 2) * 40
        self.hits = 0
        self.ticks = 0
        self._spawn()
        return self._render()
    def _spawn(self):
        self.tx = self.rng.randint(30, self.w - 30)
        self.ty = self.rng.randint(30, self.h - 30)
    def _render(self):
        fr = np.full((self.h, self.w, 3), 18, dtype=np.uint8)
        y0, y1 = max(0, self.ty - 12), min(self.h, self.ty + 12)
        x0, x1 = max(0, self.tx - 12), min(self.w, self.tx + 12)
        fr[y0:y1, x0:x1] = [245, 50, 50]
        return fr
    def step(self, action):
        self.ticks += 1
        if action.get("type") == "click":
            dx = float(action["x"]) - self.tx
            dy = float(action["y"]) - self.ty
            if math.hypot(dx, dy) <= 16.0:
                self.hits += 1
                if self.hits >= 3:
                    return self._render(), True, True, "won"
                self._spawn()
        done = self.ticks >= 40
        return self._render(), done, False, f"hits={self.hits}"
"""
    world_light = r"""
class PracticeEnv:
    def reset(self, seed):
        self.rng = random.Random(seed + 77)
        self.w = 400 + (seed % 2) * 60
        self.h = 300
        self.hits = 0
        self.ticks = 0
        self._spawn()
        return self._render()
    def _spawn(self):
        self.tx = self.rng.randint(40, self.w - 40)
        self.ty = self.rng.randint(40, self.h - 40)
    def _render(self):
        fr = np.full((self.h, self.w, 3), 235, dtype=np.uint8)
        y0, y1 = max(0, self.ty - 10), min(self.h, self.ty + 10)
        x0, x1 = max(0, self.tx - 10), min(self.w, self.tx + 10)
        fr[y0:y1, x0:x1] = [220, 35, 35]
        return fr
    def step(self, action):
        self.ticks += 1
        if action.get("type") == "click":
            dx = float(action["x"]) - self.tx
            dy = float(action["y"]) - self.ty
            if math.hypot(dx, dy) <= 15.0:
                self.hits += 1
                if self.hits >= 3:
                    return self._render(), True, True, "won"
                self._spawn()
        done = self.ticks >= 40
        return self._render(), done, False, f"hits={self.hits}"
"""
    # Initial buggy prelude assumes dark background (clicks wrong spot on light world and clicks hardcoded center)
    buggy_prelude = r"""
def calibrate(frame):
    return {"cx": frame.shape[1] // 2, "cy": frame.shape[0] // 2}

def solve(api, cfg):
    for _ in range(5):
        img, meta = api.frame()
        api.click_canvas(cfg["cx"], cfg["cy"], meta)
"""
    # Mended general prelude uses contrast against frame median background (works on BOTH dark & light themes!)
    fixed_prelude = r"""
def calibrate(frame):
    bg = np.median(frame[::4, ::4].reshape(-1, 3), axis=0)
    return {"bg": [int(bg[0]), int(bg[1]), int(bg[2])]}

def solve(api, cfg):
    bg = np.array(cfg["bg"], dtype=np.int16).reshape(1, 1, 3)
    for _ in range(12):
        img, meta = api.frame()
        diff = np.max(np.abs(img.astype(np.int16) - bg), axis=2) > 40
        blobs = api.cv.blobs(diff, min_area=50)
        if blobs:
            api.click_canvas(blobs[0]["cx"], blobs[0]["cy"], meta)
        else:
            api.sleep(35)
"""
    w_calls = [0]

    def _world_ask(_prompt: str) -> str:
        idx = w_calls[0]
        w_calls[0] += 1
        return json.dumps({"env_code": world_dark if idx == 0 else world_light})

    m_calls = [0]

    def _solver_ask(prompt: str) -> str:
        m_calls[0] += 1
        assert "hits=" in prompt or "REHEARSAL RESULTS" in prompt
        return json.dumps({"prelude_code": fixed_prelude})

    res = rehearsal.rehearse_prelude(
        "Click 3 red squares on the canvas as fast as possible.",
        buggy_prelude,
        solver_ask_fn=_solver_ask,
        world_ask_fn=_world_ask,
        extract_json_fn=live_reflex._extract_json_object,
        validate_ast_fn=live_reflex.validate_reflex_ast,
        safe_builtins_fn=live_reflex._make_safe_builtins,
        vision_kit=live_reflex.VisionKit,
        n_worlds=2,
        seeds_per_world=3,
        max_rounds=2,
        max_steps=60,
    )
    assert res.worlds_built == 2
    assert res.history[0]["wins"] < res.total_episodes, f"Buggy solver should fail initially: {res.history}"
    assert res.best_wins == res.total_episodes == 6, f"Mended solver must win 6/6 across dark+light worlds: {res}"
    assert m_calls[0] == 1, f"Should stop immediately after winning 100%, got {m_calls[0]} mend calls"


def test_synthetic_api_advances_time_on_back_to_back_frame_polls() -> None:
    """A reflex polling api.frame() in a tight loop without api.sleep() must still observe moving frames."""
    class _MovingEnv:
        def reset(self, seed: int):
            self.t = 0
            return self._img()
        def _img(self):
            fr = np.zeros((64, 64, 3), dtype=np.uint8)
            x = min(56, 8 + self.t * 4)
            fr[24:32, x : x + 6] = [0, 255, 0]
            return fr
        def step(self, action: dict):
            self.t += 1
            won = action.get("type") == "key" and self.t >= 5
            return self._img(), won or self.t >= 20, won, f"t={self.t}"

    prelude = """
def calibrate(frame):
    return {"x0": 8}

def solve(api, cfg):
    while True:
        img, _ = api.frame()
        xs = np.nonzero(img[:, :, 1] > 200)[1]
        if xs.size and float(xs.mean()) >= 26.0:
            api.key("Space")
            return
"""
    res = rehearsal.evaluate_prelude_on_env(
        prelude,
        _MovingEnv,
        [0],
        validate_ast_fn=live_reflex.validate_reflex_ast,
        safe_builtins_fn=live_reflex._make_safe_builtins,
        vision_kit=live_reflex.VisionKit,
        max_steps=40,
    )
    assert res and res[0]["won"] and res[0]["steps"] >= 5, f"Busy-polling frame() failed to advance sim: {res}"


def test_rehearsal_shadow_api_and_dead_env_rejection() -> None:
    """SyntheticAPI exposes api.shadow(), rejects tick-0 instant-death worlds, and reports visual failure diff."""
    dead_env_code = """
class PracticeEnv:
    def reset(self, seed):
        return np.zeros((64, 64, 3), dtype=np.uint8)
    def step(self, action):
        return np.zeros((64, 64, 3), dtype=np.uint8), True, False, "instant_dead"
"""
    rejected = False
    try:
        rehearsal._compile_practice_env(
            dead_env_code,
            live_reflex.validate_reflex_ast,
            live_reflex._make_safe_builtins,
        )
    except ValueError:
        rejected = True
    assert rejected, "PracticeEnv terminating on tick 0 noop must be rejected"

    class _ShadowEnv:
        def reset(self, seed: int):
            self.t = 0
            return np.zeros((64, 64, 3), dtype=np.uint8)
        def step(self, action: dict):
            self.t += 1
            fr = np.zeros((64, 64, 3), dtype=np.uint8)
            fr[10:20, min(50, 10 + self.t) : min(60, 20 + self.t)] = [255, 255, 255]
            return fr, self.t >= 6, False, f"t={self.t}"

    prelude_shadow = """
def calibrate(frame):
    return {}

def solve(api, cfg):
    mpc = api.shadow(64, 64, dt=1.0/30.0)
    api.log(f"shadow_ok={mpc is not None}")
    for _ in range(8):
        api.frame()
"""
    res = rehearsal.evaluate_prelude_on_env(
        prelude_shadow,
        _ShadowEnv,
        [0],
        validate_ast_fn=live_reflex.validate_reflex_ast,
        safe_builtins_fn=live_reflex._make_safe_builtins,
        vision_kit=live_reflex.VisionKit,
        max_steps=20,
    )
    assert res and not res[0]["error"], f"api.shadow() failed in SyntheticAPI: {res}"
    assert any("shadow_ok=True" in ln for ln in res[0]["logs"]), res[0]
    assert res[0].get("changed_px", 0) > 0 and "diff_center" in res[0], f"Missing visual failure diagnostic: {res[0]}"


def test_jev_single_key_dict_noul_flattens_top_level() -> None:
    """Single-key dict noul() exposes both top-level p/yes/no AND results[key] so scripts never KeyError on 'p'."""
    import jev_system1

    client = jev_system1.JevSystemOne(api_key="dummy-test-key")
    client.ask = lambda state, qs, **kw: {  # type: ignore[method-assign]
        "ok": True,
        "model": "jev-1.16.0",
        "latency_ms": 12.0,
        "answers": {"is_match": {"noul": 0.84}},
    }
    out = client.noul({"x": 1}, {"is_match": "Matches condition?"})
    assert out["ok"] is True
    assert out["p"] == 0.84 and out["yes"] is True and out["no"] is False
    assert out["results"]["is_match"]["p"] == 0.84


def test_rehearsal_virtual_clock_matches_30hz_physics() -> None:
    """Solvers using time.time()/time.monotonic()/time.sleep() inside 500x rehearsal observe exact 30Hz dt, not wall clock."""
    class _DriftEnv:
        def reset(self, seed: int):
            self.t = 0
            return self._img()
        def _img(self):
            fr = np.zeros((64, 128, 3), dtype=np.uint8)
            x = min(120, 10 + self.t * 3)  # exact 90 px/s at 30 Hz
            fr[24:32, x : x + 6] = [255, 255, 0]
            return fr
        def step(self, action: dict):
            self.t += 1
            return self._img(), self.t >= 20, False, f"t={self.t}"

    prelude = """
def calibrate(frame):
    return {}

def solve(api, cfg):
    t0 = time.time()
    m0 = time.monotonic()
    img0, _ = api.frame()
    x0 = float(np.nonzero(img0[:, :, 0] > 200)[1].mean())
    time.sleep(0.20)  # 6 ticks -> +18 px
    img1, _ = api.frame()
    x1 = float(np.nonzero(img1[:, :, 0] > 200)[1].mean())
    dt = time.time() - t0
    dm = time.monotonic() - m0
    vx = (x1 - x0) / max(1e-6, dt)
    api.log(f"dt={dt:.3f} dm={dm:.3f} vx={vx:.1f}")
    if 0.15 <= dt <= 0.30 and abs(dt - dm) < 1e-6 and 70.0 <= vx <= 110.0:
        api.done("clock_exact")
"""
    res = rehearsal.evaluate_prelude_on_env(
        prelude,
        _DriftEnv,
        [0],
        validate_ast_fn=live_reflex.validate_reflex_ast,
        safe_builtins_fn=live_reflex._make_safe_builtins,
        vision_kit=live_reflex.VisionKit,
        max_steps=40,
    )
    assert res and not res[0]["error"], f"Virtual clock test errored: {res}"
    assert res[0].get("stop_status") == "done" and res[0].get("stop_reason") == "clock_exact", f"Virtual clock wrong dt/vx: {res}"


if __name__ == "__main__":
    test_adversarial_clean_room_audit()
    print("[PASS] test_adversarial_clean_room_audit (0 banned task names, solvers, or prompt hints across src/ & native/)")
    test_cross_model_rehearsal_fixes_buggy_solver_across_two_diverse_worlds()
    print("[PASS] test_cross_model_rehearsal_fixes_buggy_solver_across_two_diverse_worlds (0/6 -> 6/6 across dark+light worlds)")
    test_synthetic_api_advances_time_on_back_to_back_frame_polls()
    print("[PASS] test_synthetic_api_advances_time_on_back_to_back_frame_polls")
    test_rehearsal_shadow_api_and_dead_env_rejection()
    print("[PASS] test_rehearsal_shadow_api_and_dead_env_rejection")
    test_jev_single_key_dict_noul_flattens_top_level()
    print("[PASS] test_jev_single_key_dict_noul_flattens_top_level")
    test_rehearsal_virtual_clock_matches_30hz_physics()
    print("[PASS] test_rehearsal_virtual_clock_matches_30hz_physics")
    print("ALL CLEAN-ROOM & REHEARSAL TESTS PASSED")
