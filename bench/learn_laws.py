"""40-Law Self-Discovery & Out-of-Family Generalization Curve Runner (`bench/learn_laws.py`).

Implements the pre-committed `LIMITS.txt` protocol over `U:/scratch/terppilot/laws/open/laws_0..4.py`:
- Learning set (25 laws): indices [0..4] per family, interleaved round-robin across all 5 families.
- Unseen Holdout set (15 laws): indices [5..7] per family (NEVER opened or shown to the learner).
- Evaluates 0.75s (45-tick) Mirror-coupled pixel prediction error on 15 x 3 = 45 unseen holdout
  worlds + 15 normal baseline worlds + median thought latency at checkpoints k = 0, 5, 10, 15, 20, 25.
"""

from __future__ import annotations

import argparse
import importlib.util
import inspect
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import law_scientist  # noqa: E402
import live_reflex  # noqa: E402
from shadow_mpc import BaseTheory, ShadowParliament  # noqa: E402
from theory_evolution import TheoryEvolutionStore, _eval_parliament_rmse  # noqa: E402

W_DEFAULT, H_DEFAULT, DT_DEFAULT = 400.0, 300.0, 1.0 / 60.0


def load_law_families(open_dir: Path) -> list[list[tuple[str, Any]]]:
    """Dynamically load the 5 law modules (`laws_0..4.py`) without printing or leaking holdout code."""
    families: list[list[tuple[str, Any]]] = []
    for fi in range(5):
        mod_path = open_dir / f"laws_{fi}.py"
        spec = importlib.util.spec_from_file_location(f"open_laws_{fi}", str(mod_path))
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        classes = [
            (f"f{fi}_{idx}_{name}", obj)
            for idx, (name, obj) in enumerate(
                [
                    (n, o)
                    for n, o in inspect.getmembers(mod, inspect.isclass)
                    if o.__module__ == mod.__name__ and hasattr(o, "act")
                ]
            )
        ]
        families.append(classes)
    return families


def simulate_law_world(law_cls: Any, seed: int, *, world_id: str, ticks: int = 360) -> dict[str, Any]:
    """Simulate one world governed by `law_cls(rng)` using Opus's exact W=400, H=300, DT=1/60 rig."""
    r = np.random.default_rng(seed)
    n = int(r.integers(4, 8))
    law = law_cls(r)
    side = [str(r.choice(["bounce", "wrap"])) for _ in range(2)]
    rest_e = float(r.choice([1.0, float(r.uniform(0.82, 1.0))]))
    z = float(r.uniform(8.0, 13.0))

    p = np.array([W_DEFAULT * 0.5, H_DEFAULT * 0.5], dtype=np.float64)
    pv = np.zeros(2, dtype=np.float64)
    x = r.uniform([30.0, 30.0], [W_DEFAULT - 30.0, H_DEFAULT - 30.0], (n, 2))
    ang = r.uniform(0.0, 2.0 * np.pi, n)
    u = np.stack([np.cos(ang), np.sin(ang)], axis=1) * r.uniform(75.0, 220.0, (n, 1))
    keys = [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
    key = (0, 0)

    tracks = np.empty((ticks, n, 2), dtype=np.float64)
    me_hist = np.empty((ticks, 2), dtype=np.float64)

    for t in range(ticks):
        me_hist[t] = p + r.normal(0.0, 0.25, 2)
        tracks[t] = x + r.normal(0.0, 0.25, (n, 2))
        if t % 18 == 0:
            key = keys[int(r.integers(len(keys)))]
        pv = pv * 0.94 + np.asarray(key, dtype=np.float64) * 550.0 * DT_DEFAULT
        p = p + pv * DT_DEFAULT
        for a, lim in ((0, W_DEFAULT), (1, H_DEFAULT)):
            if p[a] < 12.0 or p[a] > lim - 12.0:
                p[a] = float(np.clip(p[a], 12.0, lim - 12.0))
                pv[a] = 0.0
        u = np.asarray(law.act(x.copy(), u.copy(), p.copy(), t * DT_DEFAULT, DT_DEFAULT), dtype=np.float64)
        x = x + u * DT_DEFAULT
        for a, lim in ((0, W_DEFAULT), (1, H_DEFAULT)):
            if side[a] == "wrap":
                x[:, a] = np.mod(x[:, a], lim)
            else:
                lo = x[:, a] < z
                hi = x[:, a] > lim - z
                x[lo, a] = 2.0 * z - x[lo, a]
                u[lo, a] = np.abs(u[lo, a]) * rest_e
                x[hi, a] = 2.0 * (lim - z) - x[hi, a]
                u[hi, a] = -np.abs(u[hi, a]) * rest_e
                x[:, a] = np.clip(x[:, a], z, lim - z)

    return {"world_id": world_id, "tracks": tracks, "me": me_hist, "W": W_DEFAULT, "H": H_DEFAULT, "dt": DT_DEFAULT}


def simulate_normal_world(seed: int, *, ticks: int = 360) -> dict[str, Any]:
    """Standard affine/gravity/drag/bounce-or-wrap baseline world (for No-Harm regression gating)."""
    r = np.random.default_rng(seed)
    n = int(r.integers(4, 8))
    g = np.array([float(r.choice([0.0, 0.0, float(r.uniform(-220.0, 220.0))])), float(r.choice([0.0, 0.0, float(r.uniform(80.0, 380.0)), float(-r.uniform(80.0, 280.0))]))])
    drag = float(r.choice([1.0, 1.0, float(r.uniform(0.985, 0.998))]))
    side = [str(r.choice(["bounce", "wrap"])) for _ in range(2)]
    rest_e = float(r.choice([1.0, float(r.uniform(0.8, 1.0))]))
    z = float(r.uniform(8.0, 13.0))
    p = np.array([W_DEFAULT * 0.5, H_DEFAULT * 0.5], dtype=np.float64)
    x = r.uniform([30.0, 30.0], [W_DEFAULT - 30.0, H_DEFAULT - 30.0], (n, 2))
    ang = r.uniform(0.0, 2.0 * np.pi, n)
    u = np.stack([np.cos(ang), np.sin(ang)], axis=1) * r.uniform(75.0, 220.0, (n, 1))
    tracks = np.empty((ticks, n, 2), dtype=np.float64)
    me_hist = np.empty((ticks, 2), dtype=np.float64)
    for t in range(ticks):
        me_hist[t] = p + r.normal(0.0, 0.25, 2)
        tracks[t] = x + r.normal(0.0, 0.25, (n, 2))
        u = u * drag + g * DT_DEFAULT
        x = x + u * DT_DEFAULT
        for a, lim in ((0, W_DEFAULT), (1, H_DEFAULT)):
            if side[a] == "wrap":
                x[:, a] = np.mod(x[:, a], lim)
            else:
                lo = x[:, a] < z
                hi = x[:, a] > lim - z
                x[lo, a] = 2.0 * z - x[lo, a]
                u[lo, a] = np.abs(u[lo, a]) * rest_e
                x[hi, a] = 2.0 * (lim - z) - x[hi, a]
                u[hi, a] = -np.abs(u[hi, a]) * rest_e
                x[:, a] = np.clip(x[:, a], z, lim - z)
    return {"world_id": f"normal_{seed}", "tracks": tracks, "me": me_hist, "W": W_DEFAULT, "H": H_DEFAULT, "dt": DT_DEFAULT}


def eval_checkpoint(
    holdout_worlds: list[tuple[int, dict[str, Any]]],
    normal_worlds: list[dict[str, Any]],
    theories: list[BaseTheory],
    *,
    k: int,
    base_holdout_errs: list[float] | None = None,
) -> dict[str, Any]:
    """Evaluate 0.75s (45-tick) pixel error across all 45 unseen holdout worlds + 15 normal worlds + thought latency."""
    hold_errs: list[float] = []
    per_fam: dict[int, list[float]] = {i: [] for i in range(5)}
    lat_ms: list[float] = []
    sp_45 = np.broadcast_to(np.array([W_DEFAULT * 0.5, H_DEFAULT * 0.5]), (15, 45, 2)).copy()

    for idx, (fi, hw) in enumerate(holdout_worlds):
        err = _eval_parliament_rmse(
            hw["tracks"], hw["me"], hw["W"], hw["H"], hw["dt"],
            extra_theories=theories, seed=700 + idx, horizon_steps=15, step_mult=3,
        )
        hold_errs.append(err)
        per_fam[fi].append(err)
        # Measure realistic amortized thought latency (1 sit + 8 predict_coupled over 45 plans) on every 3rd world
        if idx % 3 == 0:
            parl = ShadowParliament(hw["W"], hw["H"], dt=hw["dt"], seed=idx, cem_particles=24, extra_theories=list(theories))
            parl.sit(hw["tracks"][:150], hw["me"][:150], cem_rounds=2)
            t_q = time.perf_counter()
            parl.sit(hw["tracks"][:180], hw["me"][:180], cem_rounds=1)
            for _ in range(7):
                parl.predict_coupled(hw["tracks"][156:180], sp_45, 180 * hw["dt"], horizon_steps=15, step_mult=3, top_k=2)
            lat_ms.append(((time.perf_counter() - t_q) * 1000.0) / 8.0)

    norm_errs = [
        _eval_parliament_rmse(
            nw["tracks"], nw["me"], nw["W"], nw["H"], nw["dt"],
            extra_theories=theories, seed=900 + i, horizon_steps=15, step_mult=3,
        )
        for i, nw in enumerate(normal_worlds)
    ]

    mean_h = float(np.mean(hold_errs))
    mean_n = float(np.mean(norm_errs))
    paired_diff = 0.0
    paired_se = 0.0
    if base_holdout_errs is not None and len(base_holdout_errs) == len(hold_errs):
        diffs = np.asarray(hold_errs) - np.asarray(base_holdout_errs)
        paired_diff = float(np.mean(diffs))
        paired_se = float(np.std(diffs, ddof=1) / np.sqrt(len(diffs)))

    return {
        "k": k,
        "library_extra": len(theories),
        "holdout_mean_px": round(mean_h, 2),
        "paired_diff_px": round(paired_diff, 2),
        "paired_se_px": round(paired_se, 2),
        "rel_drop_pct": round(100.0 * (-paired_diff) / max(1e-6, float(np.mean(base_holdout_errs))), 1) if base_holdout_errs else 0.0,
        "per_family_px": {f"f{fi}": round(float(np.mean(v)), 2) for fi, v in per_fam.items()},
        "normal_mean_px": round(mean_n, 2),
        "thought_ms_median": round(float(np.median(lat_ms)), 2) if lat_ms else 0.0,
        "thought_ms_p95": round(float(np.percentile(lat_ms, 95)), 2) if lat_ms else 0.0,
        "holdout_errs": [round(e, 2) for e in hold_errs],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run 25-learn / 15-holdout LawScientist generalization curve.")
    ap.add_argument("--open-dir", default=r"U:\scratch\terppilot\laws\open")
    ap.add_argument("--out-dir", default=r"U:\scratch\terppilot\laws_exp\run1")
    ap.add_argument("--model", default="claude-opus-5-6")
    ap.add_argument("--effort", default="low", choices=["low", "medium", "high"])
    ap.add_argument("--max-laws", type=int, default=25)
    ap.add_argument("--resume", action="store_true", help="Resume from existing progress.json and theories_evolved.jsonl in --out-dir.")
    args = ap.parse_args(argv)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    store_path = out_dir / "theories_evolved.jsonl"
    store = TheoryEvolutionStore(store_path)

    families = load_law_families(Path(args.open_dir))
    assert all(len(f) >= 8 for f in families), f"Expected >=8 laws per family, got {[len(f) for f in families]}"

    # Interleaved 25 learning laws (indices 0..4 per family)
    learn_queue: list[tuple[int, str, Any]] = []
    for li in range(5):
        for fi in range(5):
            lid, cls = families[fi][li]
            learn_queue.append((fi, lid, cls))
    learn_queue = learn_queue[: args.max_laws]

    # 15 unseen holdout laws (indices 5..7 per family) x 3 fresh seeds = 45 holdout worlds
    holdout_worlds: list[tuple[int, dict[str, Any]]] = []
    for fi in range(5):
        for li in (5, 6, 7):
            lid, cls = families[fi][li]
            for s in (5000, 5001, 5002):
                holdout_worlds.append((fi, simulate_law_world(cls, s + fi * 100 + li * 10, world_id=f"hold_{lid}_{s}")))

    normal_gate_worlds = [simulate_normal_world(6000 + i) for i in range(4)]
    normal_eval_worlds = [simulate_normal_world(6000 + i) for i in range(15)]

    client = live_reflex.ModelClient(usage_file=out_dir / "usage.jsonl")

    def _ask_opus(prompt: str) -> str:
        sess = live_reflex.ClaudeStreamSession(
            model=args.model,
            system_prompt="You are a world-class physicist and numerical engineer. Return ONLY one valid JSON object.",
            effort=args.effort,
            shared_stats=client,
        )
        try:
            return sess.ask(prompt, timeout=120.0)
        finally:
            sess.close()

    # Checkpoint k = 0 (baseline before any learned laws)
    theories: list[BaseTheory] = store.load_promoted_theories()
    curve: list[dict[str, Any]] = []
    cp0 = eval_checkpoint(holdout_worlds, normal_eval_worlds, [], k=0)
    base_errs = cp0["holdout_errs"]
    outcomes: list[dict[str, Any]] = []
    done_ids: set[str] = set()
    prog_path = out_dir / "progress.json"
    if args.resume and prog_path.is_file():
        prev_prog = json.loads(prog_path.read_text(encoding="utf-8"))
        outcomes = list(prev_prog.get("outcomes") or [])
        curve = list(prev_prog.get("curve") or [])
        done_ids = {str(o.get("law_id") or "") for o in outcomes}
        print(f"[RESUME] loaded {len(outcomes)} prior outcomes, {len(theories)} promoted theories, {len(curve)} checkpoints", flush=True)
    if not curve:
        curve.append({k: v for k, v in cp0.items() if k != "holdout_errs"})
        print(f"[CHECKPOINT k= 0] holdout={cp0['holdout_mean_px']:5.2f}px | normal={cp0['normal_mean_px']:5.2f}px | lat={cp0['thought_ms_median']:4.2f}ms | per_fam={cp0['per_family_px']}", flush=True)

    for step_i, (fi, lid, cls) in enumerate(learn_queue, start=1):
        if lid in done_ids:
            continue
        origin_w = simulate_law_world(cls, 1000 + step_i * 37, world_id=f"learn_{lid}_origin")
        verify_ws = [
            simulate_law_world(cls, 2000 + step_i * 37 + j, world_id=f"learn_{lid}_v{j}")
            for j in range(2)
        ]
        outcome, new_th = law_scientist.discover_and_gate_theory(
            lid,
            origin_w,
            verify_ws,
            normal_gate_worlds,
            store=store,
            existing_theories=theories,
            ask_fn=_ask_opus,
            skip_thresh_px=15.0,
            min_rel_gain=0.22,
            min_abs_drop_px=4.0,
            max_normal_harm_rel=0.05,
            max_repairs=1,
            horizon_steps=15,
            step_mult=3,
        )
        if new_th is not None:
            theories.append(new_th)
        rec_d = outcome.__dict__
        outcomes.append(rec_d)
        print(
            f"  [{step_i:02d}/{len(learn_queue)}] {lid:28s} -> {outcome.status:14s} "
            f"{outcome.baseline_err:5.1f}px -> {outcome.final_err:5.1f}px | "
            f"name={outcome.theory_name or '-':26s} ({outcome.elapsed_s:.1f}s) {outcome.reject_reason[:80]}",
            flush=True,
        )
        (out_dir / "progress.json").write_text(json.dumps({"outcomes": outcomes, "curve": curve, "cost_usd": round(client.total_cost_usd, 4)}, indent=2), encoding="utf-8")

        if step_i % 5 == 0 or step_i == len(learn_queue):
            cp = eval_checkpoint(holdout_worlds, normal_eval_worlds, theories, k=step_i, base_holdout_errs=base_errs)
            curve.append({k: v for k, v in cp.items() if k != "holdout_errs"})
            print(
                f"[CHECKPOINT k={step_i:2d}] holdout={cp['holdout_mean_px']:5.2f}px "
                f"(diff={cp['paired_diff_px']:+5.2f} +- {cp['paired_se_px']:.2f}px, {cp['rel_drop_pct']:+.1f}%) | "
                f"lib=+{cp['library_extra']} | normal={cp['normal_mean_px']:5.2f}px | "
                f"lat={cp['thought_ms_median']:4.2f}ms (p95={cp['thought_ms_p95']:4.2f}ms) | per_fam={cp['per_family_px']}",
                flush=True,
            )
            (out_dir / "progress.json").write_text(json.dumps({"outcomes": outcomes, "curve": curve, "cost_usd": round(client.total_cost_usd, 4)}, indent=2), encoding="utf-8")

    summary = {
        "curve": curve,
        "outcomes": outcomes,
        "promoted_count": len(theories),
        "already_solved_count": sum(1 for o in outcomes if o["status"] == "already_solved"),
        "rejected_count": sum(1 for o in outcomes if o["status"] == "rejected"),
        "llm_calls": client.calls,
        "cost_usd": round(client.total_cost_usd, 4),
        "store_path": str(store_path),
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\n=== GENERALIZATION CURVE COMPLETE ===", flush=True)
    print(json.dumps({"curve": curve, "promoted": len(theories), "already_solved": summary["already_solved_count"], "cost_usd": summary["cost_usd"]}, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
