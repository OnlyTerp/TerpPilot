"""Fast unit & regression tests for src/watch_metrics.py (NumericShadowParliament + Smith-Predictor CVaR MPC)."""

from __future__ import annotations

import math
import pathlib
import re
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import watch_metrics as wm


def test_clean_room_and_parsing() -> None:
    banned = (
        "cuewright", "labelcrest", "nightbell", "skyfold", "rushvale", "campfinch",
        "wrenfield", "hushgate", "tickmoor", "pingus", "quadrapassel", "nibbles",
        "frozen_bubble", "frozen-bubble", "aim_trainer", "click_grid", "neon_breakout",
        "realtime-bench", "realtimeagents",
    )
    src = (ROOT / "src" / "watch_metrics.py").read_text(encoding="utf-8")
    for b in banned:
        assert not re.search(b, src, re.I), f"banned string found: {b}"

    assert wm.parse_numeric_value("-$120.50")[0] == -120.5
    assert wm.parse_numeric_value("-€42.75")[0] == -42.75
    assert abs((wm.parse_numeric_value("1.5e3")[0] or 0.0) - 1500.0) < 1e-6
    assert abs((wm.parse_numeric_value("-2.5e-2")[0] or 0.0) + 0.025) < 1e-9
    assert wm.parse_numeric_value("02:15")[0] == 135.0
    assert wm.parse_numeric_value("NaN")[0] is None
    assert wm.parse_numeric_value("Inf")[0] is None


def test_predictive_beats_reactive_under_lag_and_drift() -> None:
    rng = np.random.default_rng(42)
    dt = 0.1
    lag_steps = 8  # 0.8s actuator lag

    def run_sim(predictive: bool) -> int:
        y = 50.0
        vel = 0.0
        q_u: list[float] = [0.0] * lag_steps
        ctrl = wm.PredictiveMetricController(
            [
                wm.MetricConstraint(
                    name="temp",
                    target=50.0,
                    low=35.0,
                    high=65.0,
                    lead_s=1.0,
                    cooldown_s=0.05,
                    control_sign=1.0,
                    action_levels=(-1.0, 0.0, 1.0),
                )
            ],
            horizon_s=1.5,
        )
        viols = 0
        for step in range(250):
            t = step * dt
            drift = 16.0 if step < 120 else -18.0
            u_eff = q_u.pop(0)
            vel = 0.72 * vel + dt * (drift + 24.0 * u_eff)
            y = y + dt * vel
            obs = y + float(rng.normal(0.0, 0.4))
            if step in (60, 175):
                obs += 40.0  # 100-sigma sensor glitch spike
            if y < 35.0 or y > 65.0:
                viols += 1
            if predictive:
                decs = ctrl.step({"temp": wm.MetricSample("temp", obs, "", t)}, t=t, execute_callbacks=False)
                u = float(decs["temp"].u)
            else:
                u = -1.0 if obs > 65.0 else (1.0 if obs < 35.0 else 0.0)
            q_u.append(u)
        return viols

    v_pred = run_sim(True)
    v_react = run_sim(False)
    assert v_react >= 40, f"reactive baseline too easy: {v_react}"
    assert v_pred < v_react * 0.2, f"predictive ({v_pred}) did not crush reactive ({v_react})"
    print(f"PASS predictive_beats_reactive: predictive={v_pred} vs reactive={v_react}")


def test_reflex_api_wiring() -> None:
    import live_reflex
    assert hasattr(live_reflex.ReflexAPI, "extract_metrics")
    assert hasattr(live_reflex.ReflexAPI, "watch_metrics")
    print("PASS reflex_api_wiring")


if __name__ == "__main__":
    test_clean_room_and_parsing()
    test_predictive_beats_reactive_under_lag_and_drift()
    test_reflex_api_wiring()
    print("ALL WATCH_METRICS TESTS PASSED")
