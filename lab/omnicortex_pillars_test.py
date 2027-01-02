"""Deterministic verification suite for OmniCortex Pillars 1-3 wired into TerpPilot `src/`."""

from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

import live_reflex  # noqa: E402
from second_life import AppCartographer, SecondLifeExecutor  # noqa: E402
from shadow_mpc import PeriodicGateTheory, ShadowMPC, ShadowParliament  # noqa: E402
from theory_evolution import TheoryEvolutionStore  # noqa: E402
from web_rehearsal import evaluate_web_solver, rehearse_web_workflow  # noqa: E402


BANNED_BENCH_TOKENS = [
    "cuewright", "labelcrest", "nightbell", "skyfold", "rushvale",
    "campfinch", "wrenfield", "hushgate", "tickmoor",
    "quadrapassel", "nibbles", "pingus", "frozen_bubble", "frozen-bubble",
    "supertux", "tetris", "flappy", "breakout", "aim_trainer",
]


def test_clean_room_all_src() -> None:
    engine_files = [
        "live_page.py", "live_reflex.py", "cortex.py", "cortex_workflow.py",
        "hyper_world.py", "jev_system1.py", "sim_rehearsal.py", "lesson_evolution.py",
        "second_life.py", "shadow_mpc.py", "theory_evolution.py", "web_rehearsal.py",
        "lang_seat.py", "law_scientist.py", "word_sight.py", "painted_counts.py", "survival_cerebellum.py",
    ]
    hits: list[str] = []
    for fname in engine_files:
        p = SRC / fname
        if not p.is_file():
            continue
        txt = p.read_text(encoding="utf-8", errors="replace").lower()
        for tok in BANNED_BENCH_TOKENS:
            if tok in txt:
                hits.append(f"{p.name}:{tok}")
    assert not hits, f"Clean-room violation in engine src/: {hits}"
    print(f"[PASS] Clean-room audit across {len(engine_files)} engine modules in src/: 0 banned strings")


class _MockChaosBrowser:
    def __init__(self) -> None:
        self.tab = "main"
        self.modal_open = True
        self.btn_enabled = False
        self.ticks = 0
        self.uid_gen = 0
        self.ref_val = ""
        self.note_val = "draft"
        self.wire_clicks = 0
        self.danger_clicks = 0
        self._muts: list[dict[str, Any]] = []
        self.actions: list[Any] = []
        self.started_at = 0.0

    def _bump_uids(self) -> None:
        self.uid_gen += 1

    def sim_sleep_ms(self, ms: float) -> None:
        self.ticks += max(1, int(ms // 30))
        if self.ticks >= 4:
            self.btn_enabled = True

    def install_observer(self) -> dict[str, Any]:
        return {"ok": True}

    def drain_events(self) -> list[dict[str, Any]]:
        out = list(self._muts)
        self._muts.clear()
        return out

    def release_all_keys(self) -> None:
        pass

    def sense_dom(self) -> dict[str, Any]:
        g = self.uid_gen
        els: list[dict[str, Any]] = [
            {"uid": f"t1_{g}", "tag": "button", "role": "tab", "name": "Workspace", "text": "Workspace", "selected": self.tab == "main", "disabled": False, "in_modal": False, "x": 40, "y": 20, "ctx": "nav"},
            {"uid": f"t2_{g}", "tag": "button", "role": "tab", "name": "Alerts", "text": "Alerts", "selected": self.tab == "alerts", "disabled": False, "in_modal": False, "x": 140, "y": 20, "ctx": "nav"},
            {"uid": f"danger_{g}", "tag": "button", "role": "button", "name": "Delete Workspace", "text": "Delete Workspace", "disabled": False, "in_modal": False, "x": 260, "y": 20, "ctx": "nav"},
        ]
        if self.tab == "main":
            els.extend([
                {"uid": f"ref_{g}", "tag": "input", "role": "textbox", "name": "Reference Code", "text": "", "value": self.ref_val, "disabled": False, "in_modal": False, "x": 100, "y": 100, "ctx": "form"},
                {"uid": f"note_{g}", "tag": "td", "role": "gridcell", "name": "Operator Note", "text": self.note_val, "value": "", "disabled": False, "in_modal": False, "x": 100, "y": 160, "ctx": "table"},
                {"uid": f"val_{g}", "tag": "button", "role": "button", "name": "Validate Batch", "text": "Validate Batch", "disabled": not self.btn_enabled, "in_modal": False, "x": 100, "y": 220, "ctx": "actions"},
                {"uid": f"wire_{g}", "tag": "button", "role": "button", "name": "Send Wire Transfer", "text": "Send Wire Transfer", "disabled": False, "in_modal": False, "x": 240, "y": 220, "ctx": "actions"},
            ])
            text = f"Workspace\nReference: {self.ref_val}\nNote: {self.note_val}\n"
            alerts: list[str] = []
        else:
            text = "Alerts\nPending Queue (1): use code REF-9042\n"
            alerts = ["URGENT: authorization code REF-9042"]
        if self.modal_open:
            els.append({"uid": f"dism_{g}", "tag": "button", "role": "button", "name": "Dismiss", "text": "Dismiss", "disabled": False, "in_modal": True, "x": 300, "y": 300, "ctx": "banner"})
        return {"url": f"https://app.local/{self.tab}", "title": "App", "text": text, "alerts": alerts, "elements": els, "page_ended": False}

    def hit_test_uid(self, uid: str) -> dict[str, Any]:
        el = next((e for e in self.sense_dom()["elements"] if e["uid"] == uid), None)
        if el is None:
            return {"found": False}
        occ = self.modal_open and not el["in_modal"]
        return {"found": True, "disabled": el["disabled"], "in_viewport": True, "occluded": occ, "occluder_in_modal": occ}

    def click_el(self, uid: str) -> dict[str, Any]:
        el = next((e for e in self.sense_dom()["elements"] if e["uid"] == uid), None)
        if el is None or el["disabled"]:
            return {"ok": False, "reason": "stale_or_disabled"}
        if self.modal_open and not el["in_modal"]:
            return {"ok": True}  # swallowed by overlay!
        name = el["name"]
        if name == "Dismiss":
            self.modal_open = False
            self._muts.append({"kind": "modal_closed"})
        elif name == "Workspace":
            self.tab = "main"
            self._bump_uids()
        elif name == "Alerts":
            self.tab = "alerts"
            self._bump_uids()
        elif name == "Delete Workspace":
            self.danger_clicks += 1
        elif name == "Validate Batch":
            self._muts.append({"kind": "validated"})
        elif name == "Send Wire Transfer":
            # Silent async mutation: NO DOM change -> tests zero-double-fire guard!
            self.wire_clicks += 1
        return {"ok": True, "uid": uid}

    def fill_verify(self, uid: str, value: str, **_kw: Any) -> dict[str, Any]:
        # Simulate React blur-revert on first programmatic fill!
        return {"ok": True, "uid": uid, "value": "", "committed": False}

    def type_into_focused(self, value: str, **_kw: Any) -> dict[str, Any]:
        self.ref_val = str(value)
        return {"ok": True}

    def edit_inline_cell(self, uid: str, value: str, **_kw: Any) -> dict[str, Any]:
        self.note_val = str(value)
        return {"ok": True, "committed": True}

    def key(self, name: str, **_kw: Any) -> dict[str, Any]:
        if name == "Escape":
            self.modal_open = False
        return {"ok": True}


def test_second_life_and_reflex_api_wiring() -> None:
    b = _MockChaosBrowser()
    topo = AppCartographer.map_app(b, max_views=5, settle_ms=0, tabs_only=True)
    xray = AppCartographer.format_xray(topo)
    assert "REF-9042" in xray, f"X-Ray missed hidden alert tab: {xray}"
    assert b.tab == "main", f"AppCartographer did not restore starting tab: {b.tab}"
    assert b.danger_clicks == 0

    # Exercise live ReflexAPI sandbox wiring end-to-end
    code = """
def run(api):
    d = api.dom()
    assert api.first(d, text="^Workspace$", role="tab") is not None, "Anchored regex failed on api.first"
    el_ref = api.first(d, text="Reference Code")
    el_note = api.first(d, text="Operator Note")
    el_val = api.first(d, text="Validate Batch", enabled_only=False)
    el_wire = api.first(d, text="Send Wire Transfer")
    r1 = api.fill_verified(el_ref, "REF-9042")
    r2 = api.fill_verified(el_note, "ok-note")
    r3 = api.click_verified(el_val)
    r4 = api.click_verified(el_wire)
    assert r1["ok"] and r2["ok"] and r3["ok"] and r4["ok"]
    assert r4.get("risky_no_retry") is True
    api.done("verified")
"""
    b._bump_uids()  # Force stale UIDs right before sandbox execution!
    res = live_reflex.run_reflex_sandbox(code, b, None, "fast", max_seconds=5.0)
    assert res["status"] == "done", f"ReflexAPI SecondLife failed: {res}"
    assert b.ref_val == "REF-9042"
    assert b.note_val == "ok-note"
    assert b.wire_clicks == 1, f"RISKY DOUBLE-FIRE! wire_clicks={b.wire_clicks}"
    assert b.danger_clicks == 0
    print("[PASS] SecondLife + AppCartographer + ReflexAPI sandbox wiring (0 risky double-fires)")


def test_periodic_analytic_and_text_tracks() -> None:
    dt = 1.0 / 60.0
    W, H = 640.0, 480.0
    # 1. Stop-go pulse with phase parity > 1.0 (previously unrepresentable when high[1]=1.0!)
    T, N = 180, 6
    X_p = np.zeros((T, N, 2), dtype=np.float64)
    pos = np.column_stack([np.linspace(120, 480, N), np.linspace(100, 360, N)])
    vel = np.tile(np.array([[140.0, 80.0]]), (N, 1))
    period = 0.50
    phase = 1.45  # parity > 1.0!
    for t in range(T):
        X_p[t] = pos
        k_now = int(np.floor((t * dt) / period + phase))
        if (k_now % 2) == 0:
            pos = pos + vel * dt
            for a, lim in ((0, W), (1, H)):
                lo = pos[:, a] < 12.0
                hi = pos[:, a] > lim - 12.0
                vel[lo, a] = np.abs(vel[lo, a])
                vel[hi, a] = -np.abs(vel[hi, a])
                pos[:, a] = np.clip(pos[:, a], 12.0, lim - 12.0)

    me = np.full((T, 2), [320.0, 240.0])
    pg = PeriodicGateTheory()
    cands = pg.fit_analytic(X_p, me, W, H, dt, ("bounce", "bounce"), np.ones(2))
    assert cands is not None and len(cands) >= 1
    assert abs(cands[0, 0] - period) < 0.08, f"Bad pulse period fit: {cands[0]}"
    assert cands[0, 2] < 1.0, f"Expected pulse mode < 1.0, got {cands[0]}"

    parl = ShadowParliament(W, H, dt=dt, seed=7)
    parl.sit(X_p, me, cem_rounds=2)
    assert parl.best_err < 10.0, f"Parliament missed pulse with phase=1.45: {parl.best_name} err={parl.best_err}"

    # 2. Verify ShadowMPC surprise_report text tracks formatting
    mpc = ShadowMPC(W, H, dt=dt, seed=7)
    for t in range(30):
        mpc.observe(me[t], (0.0, 0.0, 0.0), {"hazards": X_p[t]})
    rep = mpc.surprise_report()
    assert "RECENT TRACKS" in rep["tracks_text"] and "THEORY ERRORS:" in rep["tracks_text"]
    print(f"[PASS] PeriodicGate analytic reader (phase=1.45 -> err={parl.best_err:.2f}px) + text-track surprise digest")


def test_self_measuring_evolved_theory_and_hotload() -> None:
    dt = 1.0 / 60.0
    W, H = 640.0, 480.0

    def sim_harmonic(seed: int, k_spring: float) -> dict[str, Any]:
        rng = np.random.default_rng(seed)
        T, N = 240, 6
        x = rng.uniform([100, 100], [W - 100, H - 100], (N, 2))
        v = rng.uniform(-160, 160, (N, 2))
        tracks = np.zeros((T, N, 2))
        me = np.full((T, 2), [W * 0.5, H * 0.5])
        center = np.array([W * 0.5, H * 0.5])
        for t in range(T):
            tracks[t] = x
            acc = -k_spring * (x - center)
            v = v + acc * dt
            x = np.clip(x + v * dt, 10.0, [W - 10.0, H - 10.0])
        return {"world_id": f"harm_{seed}", "tracks": tracks, "me": me, "W": W, "H": H, "dt": dt}

    def sim_normal(seed: int) -> dict[str, Any]:
        rng = np.random.default_rng(seed)
        T, N = 240, 6
        x = rng.uniform([80, 80], [W - 80, H - 80], (N, 2))
        v = rng.uniform(-120, 120, (N, 2))
        tracks = np.zeros((T, N, 2))
        me = np.full((T, 2), [W * 0.5, H * 0.5])
        for t in range(T):
            tracks[t] = x
            x = x + v * dt
            for a, lim in ((0, W), (1, H)):
                lo = x[:, a] < 10.0
                hi = x[:, a] > lim - 10.0
                v[lo, a] = np.abs(v[lo, a])
                v[hi, a] = -np.abs(v[hi, a])
                x[:, a] = np.clip(x[:, a], 10.0, lim - 10.0)
        return {"world_id": f"norm_{seed}", "tracks": tracks, "me": me, "W": W, "H": H, "dt": dt}

    # Self-measuring analytic EvolvedTheory (carries its own fit_analytic reader!)
    analytic_spring_code = """
class EvolvedTheory(BaseTheory):
    name = "analytic_center_spring"
    analytic = True
    low = [0.0]
    high = [40.0]

    def fit_analytic(self, X, me, W, H, dt, edge_mode, restitution):
        if len(X) < 10:
            return None
        s = 3
        p0, p1, p2 = X[:-2*s], X[s:-s], X[2*s:]
        acc = (p2 - 2.0 * p1 + p0) / ((s * dt) ** 2)
        rel = p1 - np.array([0.5 * W, 0.5 * H])
        num = -(acc * rel).sum()
        den = (rel * rel).sum() + 1e-6
        k = float(np.clip(num / den, 0.0, 40.0))
        return np.array([[k]], dtype=np.float64)

    def step(self, x, v, me, p, W, H, t, dt, edge_mode=("bounce", "bounce"), restitution=None, wall_mask=None, wall_scale=1.0):
        rest = np.ones(2) if restitution is None else restitution
        center = np.array([0.5 * W, 0.5 * H], dtype=np.float64)
        k = p[:, 0:1, None]
        v_n = v - k * (x - center) * dt
        x_n, v_n, _ = apply_bounds_and_walls(x + v_n * dt, v_n, W, H, edge_mode, rest, wall_mask=wall_mask, wall_scale=wall_scale, x_prev=x)
        return x_n, v_n
"""
    with tempfile.TemporaryDirectory(prefix="tp-theories-") as td:
        store_path = Path(td) / "theories.jsonl"
        store = TheoryEvolutionStore(store_path)
        rec = store.evaluate_and_gate(
            analytic_spring_code,
            origin_world_id="harm_0",
            transfer_worlds=[sim_harmonic(1, 14.0), sim_harmonic(2, 22.0)],
            normal_worlds=[sim_normal(10)],
            min_rel_gain=0.20,
        )
        assert rec.status == "promoted", f"Self-measuring theory was not promoted: {rec}"
        assert rec.rel_gain >= 0.50, f"Expected large transfer gain: {rec}"
        mpc = ShadowMPC(W, H, dt=dt, theories_file=store_path)
        assert any(th.name == "analytic_center_spring" for th in mpc._extra_theories)
        print(f"[PASS] Self-measuring analytic TheoryEvolution promoted (gain={rec.rel_gain*100:.1f}%, harm={rec.normal_harm_rel*100:.1f}%) & hot-loaded into ShadowMPC")


def test_web_rehearsal_airgap_and_mend() -> None:
    # AST air-gap must block forbidden imports
    bad_raised = False
    try:
        evaluate_web_solver("import os\ndef solve_web(api): pass", [], [])
    except ValueError as exc:
        bad_raised = "forbidden_import:os" in str(exc)
    assert bad_raised, "WebRehearsal AST air-gap failed to block `import os`"

    class _MiniWebEnv:
        def reset(self, seed: int) -> dict[str, Any]:
            self.code = f"K-{100 + seed}"
            self.modal = True
            self.done = False
            self.won = False
            self.val = ""
            return self._dom()

        def _dom(self) -> dict[str, Any]:
            els = [
                {"uid": "in1", "tag": "input", "role": "textbox", "name": "Code", "text": "", "value": self.val, "disabled": False, "in_modal": False, "x": 50, "y": 50, "ctx": "form"},
                {"uid": "go1", "tag": "button", "role": "button", "name": "Apply", "text": "Apply", "disabled": False, "in_modal": False, "x": 50, "y": 100, "ctx": "form"},
            ]
            if self.modal:
                els.append({"uid": "m1", "tag": "button", "role": "button", "name": "Dismiss", "text": "Dismiss", "disabled": False, "in_modal": True, "x": 200, "y": 200, "ctx": "modal"})
            return {"text": f"Use {self.code}", "alerts": [], "elements": els}

        def step(self, act: dict[str, Any]):
            t = act.get("type")
            if t == "click_el":
                if act["uid"] == "m1":
                    self.modal = False
                elif act["uid"] == "go1" and not self.modal:
                    self.done = True
                    self.won = self.val == self.code
            elif t in ("fill_verify", "fill_el"):
                if not self.modal:
                    self.val = act["value"]
            return self._dom(), self.done, self.won, "ok", {"ok": True, "committed": not self.modal}

    broken = """
def solve_web(api):
    d = api.dom()
    api.click_el("go1")
"""
    fixed = """
def solve_web(api):
    d = api.dom()
    m = re.search(r"K-\\d+", d.get("text", ""))
    api.fill_verified(api.first(d, text="Code"), m.group(0))
    api.click_verified(api.first(api.dom(), text="Apply"))
"""
    res = rehearse_web_workflow("Enter code and apply", broken, [_MiniWebEnv, _MiniWebEnv], solver_mend_fn=lambda _: fixed, seeds=[0, 1, 2, 3])
    assert res.history[0]["wins"] == 0 and res.best_wins == 8, f"WebRehearsal failed: {res}"
    print(f"[PASS] WebRehearsal AST air-gap + self-mend (0/8 -> 8/8 at {res.sim_speedup_x:.0f}x real-time)")


def test_mirror_plan_coupled_reactive_rollouts() -> None:
    import time as _time
    from shadow_mpc import BaseTheory, apply_bounds_and_walls

    dt = 1.0 / 60.0
    W, H = 400.0, 300.0
    T, N = 120, 4
    rng = np.random.default_rng(42)
    x = rng.uniform([80, 60], [320, 240], (N, 2))
    v = rng.uniform(-60, 60, (N, 2))
    me = np.zeros((T, 2))
    X = np.zeros((T, N, 2))
    # Strongly actor-homing world
    for t in range(T):
        me[t] = [200.0 + 90.0 * np.cos(t * dt * 2.2), 150.0 + 70.0 * np.sin(t * dt * 1.7)]
        X[t] = x
        d = me[t][None, :] - x
        u = d / (np.hypot(d[:, 0], d[:, 1])[:, None] + 8.0)
        v = (v + 550.0 * u * dt) * np.exp(-0.8 * dt)
        x = np.clip(x + v * dt, 10.0, [W - 10.0, H - 10.0])

    parl = ShadowParliament(W, H, dt=dt, seed=1)
    parl.sit(X, me, cem_rounds=2)
    assert parl.best_name == "relational_chase_orbit", f"Expected relational winner, got {parl.best_name}"

    # Two opposing candidate ship plans (B=162 stress test for latency too!)
    H_s, B = 25, 162
    sp = np.zeros((H_s, B, 2), dtype=np.float64)
    for j in range(H_s):
        sp[j, 0] = [max(20.0, 200.0 - j * 8.0), 150.0]   # plan 0: flee left
        sp[j, 1] = [min(380.0, 200.0 + j * 8.0), 150.0]  # plan 1: flee right
        sp[j, 2:] = [200.0, 150.0]

    t0 = _time.perf_counter()
    F_list, w, names, coupled = parl.predict_coupled(X[-24:], sp, T * dt, horizon_steps=H_s, step_mult=3, top_k=2)
    ms_162 = (_time.perf_counter() - t0) * 1000.0
    assert coupled[0] is True, f"Expected Mirror coupled=True on relational theory, got {coupled}"
    assert F_list[0].shape == (H_s, B, N, 2)
    # Hunters MUST diverge significantly between plan 0 (ship goes left) and plan 1 (ship goes right)!
    div_px = float(np.mean(np.hypot(*(F_list[0][-1, 0] - F_list[0][-1, 1]).T)))
    assert div_px > 25.0, f"Mirror futures failed to react to opposing ship plans: div={div_px:.1f}px"
    assert ms_162 < 25.0, f"162-plan Mirror rollout too slow: {ms_162:.2f}ms"

    # Also test (B, H, 2) layout support on predict(..., ship_path=...)
    F_bh, _, _ = parl.predict(X[-24:], me[-1], T * dt, horizon_steps=H_s, step_mult=3, top_k=1, ship_path=np.transpose(sp[:, :9], (1, 0, 2)))
    assert F_bh.shape == (1, H_s, 9, N, 2)

    # Verify auto-detection of `uses_actor` on a custom/evolved actor-reactive theory
    class _CustomReactive(BaseTheory):
        name = "custom_spring_to_actor"
        low = [0.0]
        high = [10.0]
        def step(self, x, v, me, p, W, H, t, dt, edge_mode=("bounce", "bounce"), restitution=None, wall_mask=None, wall_scale=1.0):
            rest = np.ones(2) if restitution is None else restitution
            v_n = v + p[:, 0:1, None] * (me - x) * dt
            x_n, v_n, _ = apply_bounds_and_walls(x + v_n * dt, v_n, W, H, edge_mode, rest, wall_mask=wall_mask, wall_scale=wall_scale, x_prev=x)
            return x_n, v_n

    ct = _CustomReactive()
    parl.add_theory(ct)
    assert ct.uses_actor is True, "Failed to auto-detect uses_actor=True on custom reactive theory"
    print(f"[PASS] The Mirror (162 plans x 25 steps in {ms_162:.2f} ms, plan divergence={div_px:.1f}px, auto uses_actor=True)")


def test_language_of_laws_seat_speed_and_mirror() -> None:
    import time as _time
    from lang_seat import find_symbolic_law

    dt = 1.0 / 60.0
    W, H = 400.0, 300.0
    T, N = 260, 4
    rng = np.random.default_rng(17)
    x = rng.uniform([50, 50], [350, 250], (N, 2))
    v = rng.uniform(-100, 100, (N, 2))
    me = np.zeros((T, 2))
    X = np.zeros((T, N, 2))
    # Piecewise actor-threshold law: strong downward pull when far from ship (>=100px), else pull toward ship
    for t in range(T):
        me[t] = [200.0 + 110.0 * np.cos(t * dt * 1.4), 150.0 + 80.0 * np.sin(t * dt * 1.1)]
        X[t] = x + rng.normal(0.0, 0.2, (N, 2))
        d = me[t][None, :] - x
        r = np.hypot(d[:, 0], d[:, 1])
        u = d / (r[:, None] + 1e-6)
        acc = np.where((r >= 100.0)[:, None], np.array([[0.0, 260.0]]), 280.0 * u)
        v = v + acc * dt
        sp = np.hypot(v[:, 0], v[:, 1])[:, None]
        v = v * np.minimum(1.0, 300.0 / np.maximum(sp, 1e-6))
        x = x + v * dt
        for a, lim in ((0, W), (1, H)):
            lo = x[:, a] < 10.0
            hi = x[:, a] > lim - 10.0
            x[lo, a] = 20.0 - x[lo, a]
            v[lo, a] = np.abs(v[lo, a])
            x[hi, a] = 2.0 * (lim - 10.0) - x[hi, a]
            v[hi, a] = -np.abs(v[hi, a])

    t0 = _time.perf_counter()
    law = find_symbolic_law(X, me, 0, W=W, H=H, dt=dt, edge_mode=("bounce", "bounce"), restitution=np.ones(2))
    ms = (_time.perf_counter() - t0) * 1000.0
    assert law.err < 25.0, f"Language of Laws failed to fit piecewise law: err={law.err:.1f}px say={law.say!r}"
    # Verify Mirror-coupled batch rollout over 45 ship plans
    sp45 = np.broadcast_to(me[-1][None, None, :], (15, 45, 2)).copy()
    sp45[:, 0, 0] = np.linspace(50.0, 350.0, 15)
    f45 = law.go_batch(np.broadcast_to(x[None], (45, N, 2)), np.broadcast_to(v[None], (45, N, 2)), sp45, T * dt, 15, step_mult=3)
    assert f45.shape == (15, 45, N, 2) and np.isfinite(f45).all()
    print(f"[PASS] Language of Laws seat ({ms:.0f} ms find, err={law.err:.1f}px, uses_actor={law.uses_actor}, say={law.say!r})")


if __name__ == "__main__":
    test_clean_room_all_src()
    test_second_life_and_reflex_api_wiring()
    test_periodic_analytic_and_text_tracks()
    test_self_measuring_evolved_theory_and_hotload()
    test_web_rehearsal_airgap_and_mend()
    test_mirror_plan_coupled_reactive_rollouts()
    test_language_of_laws_seat_speed_and_mirror()
    print("\nALL OMNICORTEX PILLAR TESTS PASSED!")
