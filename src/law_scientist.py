"""LawScientist: Online Track-to-Theory World-Model Discovery Engine (`law_scientist.py`).

Implements the closed-loop general intelligence cycle ("See -> Understand -> Verify -> Keep"):
1. Extracts compact numerical trajectories + 100% general kinematic/spatial/temporal/relational/
   pairwise diagnostics when `ShadowParliament` encounters an unexplained world (`best_err > thresh`).
2. Asks a frontier reasoning model to synthesize a general, AST-safe, self-measuring
   `EvolvedTheory(BaseTheory)` carrying BOTH:
   - `fit_analytic(X, me, W, H, dt, edge_mode, restitution) -> np.ndarray | None`
     (returns `None` quickly when its structural signature is absent so large libraries stay <5 ms!)
   - `step(x, v, me, p, W, H, t, dt, ...)` vectorized over `(M, N, 2)` (supporting Mirror & peer coupling).
3. Verifies every candidate through AST air-gap, NaN/Inf/shape/SLA fuzzing, Second-World transfer
   (fresh random parameters of the same law), and No-Harm regression gating on normal worlds, with
   one automated self-repair round before persisting to `TheoryEvolutionStore`.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any, Callable

import numpy as np

from shadow_mpc import BaseTheory, ShadowParliament
from theory_evolution import TheoryEvolutionStore, TheoryRecord, _eval_parliament_rmse, compile_theory_sandbox, fuzz_and_bench_theory


def build_kinematic_report(
    tracks: np.ndarray,
    me: np.ndarray,
    W: float,
    H: float,
    dt: float,
    parl: ShadowParliament,
    *,
    stride: int = 3,
    max_rows: int = 52,
    max_entities: int = 4,
) -> str:
    """Build a compact, anonymized numerical diagnostic + trajectory table for hidden-law discovery."""
    X = np.asarray(tracks, dtype=np.float64)
    M = np.asarray(me, dtype=np.float64)
    T, N, _ = X.shape
    jump_thr = max(25.0, min(W, H) * 0.085)

    # Unwrap single-step velocities cleanly (ignoring wraps/respawns)
    d1 = np.diff(X, axis=0)
    ok1 = np.abs(d1).max(axis=2) <= jump_thr
    v = np.where(ok1[..., None], d1 / dt, np.nan)  # (T-1, N, 2)
    sp = np.hypot(v[..., 0], v[..., 1])
    ok2 = ok1[:-1] & ok1[1:]
    acc = np.where(ok2[..., None], np.diff(v, axis=0) / dt, np.nan)  # (T-2, N, 2)
    xm = X[1:-1]  # (T-2, N, 2)
    vm = v[:-1]   # (T-2, N, 2)
    mem = M[1:-1] # (T-2, 2)

    # Filter strictly interior points away from outer walls so wall bounces don't pollute force stats
    margin = 22.0
    interior = (
        ok2
        & (xm[..., 0] > margin) & (xm[..., 0] < W - margin)
        & (xm[..., 1] > margin) & (xm[..., 1] < H - margin)
    )

    lines: list[str] = []
    sb = ", ".join(f"{r['name']}={r['err_px']}px" for r in parl.scoreboard()[:8])
    lines.append(
        f"WORLD SUMMARY: W={W:.0f}, H={H:.0f}, dt={dt:.5f}s (60Hz), T={T} ticks ({T*dt:.2f}s), "
        f"N={N} entities, edges={parl.edge_mode}, rest={np.round(parl.restitution, 2).tolist()}"
    )
    lines.append(f"EXISTING LIBRARY ERRORS (24-tick val): {sb}")

    valid_sp = sp[np.isfinite(sp)]
    if len(valid_sp):
        qs = np.percentile(valid_sp, [5, 25, 50, 75, 95])
        lines.append(f"SPEED px/s [p5,p25,p50,p75,p95]: {[round(float(q), 1) for q in qs]}")

    if interior.any():
        ax = acc[..., 0][interior]
        ay = acc[..., 1][interior]
        px = xm[..., 0][interior]
        py = xm[..., 1][interior]
        vx_i = vm[..., 0][interior]
        vy_i = vm[..., 1][interior]
        a_mag = np.hypot(ax, ay)
        lines.append(
            f"INTERIOR ACCEL px/s^2: mean=({float(np.mean(ax)):.1f},{float(np.mean(ay)):.1f}) "
            f"std=({float(np.std(ax)):.1f},{float(np.std(ay)):.1f}) p90_mag={float(np.percentile(a_mag, 90)):.1f}"
        )

        # 1. Spatial breakdown (4 quadrants + radial from screen center)
        q_stats = []
        for qname, mask in (
            ("TL", (px < W * 0.5) & (py < H * 0.5)),
            ("TR", (px >= W * 0.5) & (py < H * 0.5)),
            ("BL", (px < W * 0.5) & (py >= H * 0.5)),
            ("BR", (px >= W * 0.5) & (py >= H * 0.5)),
        ):
            if int(mask.sum()) >= 5:
                q_stats.append(f"{qname}=({float(np.mean(ax[mask])):.0f},{float(np.mean(ay[mask])):.0f})")
        cx, cy = W * 0.5, H * 0.5
        dc = np.column_stack([px - cx, py - cy])
        rc = np.hypot(dc[:, 0], dc[:, 1]) + 1e-6
        a_rad_c = (ax * dc[:, 0] + ay * dc[:, 1]) / rc
        a_tan_c = (-ax * dc[:, 1] + ay * dc[:, 0]) / rc
        inner = rc < min(W, H) * 0.28
        outer = rc >= min(W, H) * 0.28
        rad_s = (
            f"center_rad(in={float(np.mean(a_rad_c[inner])) if inner.any() else 0:.0f}, "
            f"out={float(np.mean(a_rad_c[outer])) if outer.any() else 0:.0f}) "
            f"center_tan={float(np.mean(a_tan_c)):.0f}"
        )
        lines.append(f"SPATIAL ACCEL: {' '.join(q_stats)} | {rad_s}")

        # 2. Actor-relative breakdown (near vs far from `me`, plus tangential & ship-velocity correlation)
        me_b = np.broadcast_to(mem[:, None, :], xm.shape)
        d_me = me_b[interior] - xm[interior]
        r_me = np.hypot(d_me[:, 0], d_me[:, 1]) + 1e-6
        a_me_rad = (ax * d_me[:, 0] + ay * d_me[:, 1]) / r_me
        a_me_tan = (-ax * d_me[:, 1] + ay * d_me[:, 0]) / r_me
        near_m = r_me < 95.0
        far_m = r_me >= 95.0
        lines.append(
            f"ACTOR-COUPLED ACCEL (toward me): near(<95px) rad={float(np.mean(a_me_rad[near_m])) if near_m.any() else 0:.0f}, "
            f"tan={float(np.mean(a_me_tan[near_m])) if near_m.any() else 0:.0f} | "
            f"far rad={float(np.mean(a_me_rad[far_m])) if far_m.any() else 0:.0f}, "
            f"tan={float(np.mean(a_me_tan[far_m])) if far_m.any() else 0:.0f}"
        )

        # 3. Pairwise peer-to-peer breakdown (nearest peer acceleration & velocity alignment)
        if N >= 2:
            pr_near_rad, pr_far_rad, pr_near_tan = [], [], []
            for t_i in range(0, T - 2, 2):
                for j in range(N):
                    if not interior[t_i, j]:
                        continue
                    dp = xm[t_i] - xm[t_i, j]
                    dist = np.hypot(dp[:, 0], dp[:, 1])
                    dist[j] = 1e9
                    k_nn = int(np.argmin(dist))
                    dn = float(dist[k_nn])
                    if dn < 1e8:
                        ux, uy = dp[k_nn, 0] / max(dn, 1e-6), dp[k_nn, 1] / max(dn, 1e-6)
                        ar = float(acc[t_i, j, 0] * ux + acc[t_i, j, 1] * uy)
                        at = float(-acc[t_i, j, 0] * uy + acc[t_i, j, 1] * ux)
                        if dn < 80.0:
                            pr_near_rad.append(ar)
                            pr_near_tan.append(at)
                        else:
                            pr_far_rad.append(ar)
            lines.append(
                f"PAIRWISE PEER ACCEL (toward nearest peer): near(<80px) n={len(pr_near_rad)} "
                f"rad={float(np.mean(pr_near_rad)) if pr_near_rad else 0:.0f}, tan={float(np.mean(pr_near_tan)) if pr_near_tan else 0:.0f} | "
                f"far rad={float(np.mean(pr_far_rad)) if pr_far_rad else 0:.0f}"
            )

        # 4. Temporal periodicity (FFT on mean interior ax, ay, speed) + sudden discrete velocity jumps
        cnt_t = np.maximum(1, interior.sum(axis=1))
        a_t_x = np.where(interior, np.nan_to_num(acc[..., 0], nan=0.0), 0.0).sum(axis=1) / cnt_t
        a_t_y = np.where(interior, np.nan_to_num(acc[..., 1], nan=0.0), 0.0).sum(axis=1) / cnt_t
        cnt_s = np.maximum(1, np.isfinite(sp).sum(axis=1))
        sp_t = np.nan_to_num(sp, nan=0.0).sum(axis=1) / cnt_s
        a_t_x = np.nan_to_num(a_t_x, nan=0.0)
        a_t_y = np.nan_to_num(a_t_y, nan=0.0)
        sp_t = np.nan_to_num(sp_t, nan=float(np.nanmedian(sp_t)) if np.isfinite(sp_t).any() else 0.0)
        if len(a_t_x) >= 64:
            freqs = np.fft.rfftfreq(len(a_t_x), d=dt)
            valid_f = (freqs >= 0.25) & (freqs <= 5.0)
            if valid_f.any():
                px_pow = np.abs(np.fft.rfft(a_t_x - a_t_x.mean()))[valid_f]
                py_pow = np.abs(np.fft.rfft(a_t_y - a_t_y.mean()))[valid_f]
                ps_pow = np.abs(np.fft.rfft(sp_t[: len(a_t_x)] - sp_t[: len(a_t_x)].mean()))[valid_f]
                vf = freqs[valid_f]
                lines.append(
                    f"DOMINANT PERIODS (FFT): ax={1.0/vf[int(np.argmax(px_pow))]:.2f}s, "
                    f"ay={1.0/vf[int(np.argmax(py_pow))]:.2f}s, speed={1.0/vf[int(np.argmax(ps_pow))]:.2f}s"
                )

        # Detect interior sudden heading/velocity discontinuities (barriers, portals, flashes, flips)
        dv_mag = np.hypot(np.diff(v[..., 0], axis=0), np.diff(v[..., 1], axis=0))
        j_mask = interior & np.isfinite(dv_mag) & (dv_mag > 45.0)
        j_coords = np.argwhere(j_mask)
        if len(j_coords):
            samp = j_coords[:10]
            j_desc = [
                f"t={int(ti)*dt:.2f}s e{int(ei)}@({xm[ti,ei,0]:.0f},{xm[ti,ei,1]:.0f}) dv=({(v[ti+1,ei,0]-v[ti,ei,0]):.0f},{(v[ti+1,ei,1]-v[ti,ei,1]):.0f})"
                for ti, ei in samp
            ]
            lines.append(f"INTERIOR SUDDEN VELOCITY JUMPS (count={len(j_coords)}): " + " ; ".join(j_desc))

        # Heading-perpendicular vs heading-parallel acceleration (curvature vs thrust/drag)
        vm_mag = np.hypot(vx_i, vy_i) + 1e-6
        a_par = (ax * vx_i + ay * vy_i) / vm_mag
        a_perp = (-ax * vy_i + ay * vx_i) / vm_mag
        lines.append(
            f"HEADING-FRAME ACCEL: parallel_mean={float(np.mean(a_par)):.1f} std={float(np.std(a_par)):.1f} | "
            f"perp_mean={float(np.mean(a_perp)):.1f} std={float(np.std(a_perp)):.1f}"
        )

    # 5. Raw numerical tracks (compact text table every `stride` ticks)
    st = max(1, int(stride))
    t_start = max(0, T - st * max_rows)
    idxs = list(range(t_start, T, st))[-max_rows:]
    n_show = min(max_entities, N)
    lines.append(f"TRACKS (every {st} ticks = {st*dt:.3f}s; pos & vel px/s for first {n_show} entities):")
    for k in idxs:
        ax_m, ay_m = M[k, 0], M[k, 1]
        k_v = min(k, T - 2)
        ents_s = []
        for j in range(n_show):
            vx_s = v[k_v, j, 0] if np.isfinite(v[k_v, j, 0]) else 0.0
            vy_s = v[k_v, j, 1] if np.isfinite(v[k_v, j, 1]) else 0.0
            ents_s.append(f"e{j}=({X[k,j,0]:.1f},{X[k,j,1]:.1f})[{vx_s:.0f},{vy_s:.0f}]")
        lines.append(f"  t={k*dt:5.2f} | me=({ax_m:.1f},{ay_m:.1f}) | " + " ".join(ents_s))

    return "\n".join(lines)


SYNTH_PROMPT = """You are a physicist and numerical systems engineer discovering a GENERAL dynamical law from observed entity trajectories.
All existing theories in `ShadowParliament` had high prediction error on this world.

DIAGNOSTIC & NUMERICAL TRACKS:
{report}

EXISTING LIBRARY THEORY NAMES (do NOT duplicate these):
{existing_names}

YOUR TASK:
Deduce the **BROADEST GENERAL PHYSICAL MECHANISM FAMILY** governing how entities move in this world so that ONE clean, parameterized theory solves BOTH this world AND **OTHER UNSEEN LAWS IN THE SAME FAMILY**!
NEVER write an ultra-narrow single-trick detector that only fires on one exact shape/rule — prefer general, closed-form IRLS / spectral / kernel / multi-scale basis models (e.g. general 2D quadratic/radial spatial force field, general multi-scale pairwise radial+tangential+alignment+CoM interaction, general multi-scale actor distance+heading+velocity-coupled interaction, general Fourier temporal oscillation/field, general nonlinear speed-regulated heading dynamics, or general interior reflecting/refracting boundary)!

CRITICAL REQUIREMENTS:
1. **MANDATORY ANALYTIC MEASURING TOOL (`analytic = True`):**
   - Implement `fit_analytic(self, X, me, W, H, dt, edge_mode, restitution) -> np.ndarray | None`.
   - `X` has shape `(T, N, 2)`, `me` has shape `(T, 2)`.
   - NEVER hardcode specific centers, line coordinates, periods, radii, or force strengths from the sample world — **MEASURE THEM FROM `(X, me)` IN `fit_analytic()`** via fast pure-NumPy IRLS / ridge least-squares / FFT / median!
   - **SPARSE GATING (CRITICAL FOR SPEED):** `fit_analytic` MUST run in `< 5 ms` and return `None` ONLY when its fitted non-trivial terms are near-zero / explain `< 8%` of residual acceleration variance (broad enough to transfer to cousin laws in the same family, silent on unrelated normal/constant-velocity worlds!).
   - Return shape: `(K, D)` float64 array (`1 <= K <= 4`, `1 <= D <= 32`) with `len(low) == len(high) == D`.
2. **VECTORIZED `step(...)` (PURE NUMPY, `< 1.2 ms`):**
   - Signature: `def step(self, x, v, me, p, W, H, t, dt, edge_mode=("bounce","bounce"), restitution=None, wall_mask=None, wall_scale=1.0):`
   - `x`, `v`, `me` have shape `(M, N, 2)`; `p` has shape `(M, D)`. Must work for ANY `M >= 1` (including `M=162` during Mirror rollouts!) and ANY `N >= 1` (including `N=1`!).
   - **CRITICAL `t` BROADCAST RULE:** `t` may be a scalar float OR a 1D array of shape `(N,)` (one start timestamp per entity along axis 1!). Convert via `t_arr = np.broadcast_to(np.asarray(t, dtype=np.float64), x.shape[:2])` so `t_arr` ALWAYS has exact shape `(M, N)`!
   - Always call `x_n, v_n, _ = apply_bounds_and_walls(x_new, v_new, W, H, edge_mode, rest, wall_mask=wall_mask, wall_scale=wall_scale, x_prev=x)` and return `(x_n, v_n)` with finite float64 arrays of shape `(M, N, 2)`.
   - Set `uses_actor = True` if `step` depends on `me`; set `uses_peers = True` if `step` computes pairwise interactions across axis `N` (handle `N == 1` safely!).
3. **SANDBOX RULES:**
   - Pre-imported in scope: `np`, `math`, `BaseTheory`, `apply_bounds_and_walls`.
   - ONLY `math` and `numpy` may be imported; NEVER use dunders (except `__init__` if needed), `getattr`, `setattr`, `eval`, `exec`, `open`, or file paths/URLs.
   - Give `EvolvedTheory` a descriptive snake_case `name` representing the GENERAL physical family (e.g. `radial_shell_attractor`, `pairwise_repulsion_flocking`, `internal_reflecting_line`, `actor_range_switch`, `periodic_oscillating_field`, etc.).

Return ONLY ONE valid JSON object:
{{"name": "...", "reason": "1-sentence general physical principle & activation signature", "code": "class EvolvedTheory(BaseTheory):\\n    ..."}}"""


REPAIR_PROMPT = """Your candidate `EvolvedTheory` failed verification on a second unseen world of the same law (different random parameters & positions).

FAILURE REASON:
{failure_reason}

ORIGINAL DIAGNOSTIC SUMMARY (first 25 lines):
{short_report}

YOUR PREVIOUS CODE:
```python
{prev_code}
```

Fix the bug (e.g. parameter estimation in `fit_analytic`, `None` threshold too strict/loose, shape broadcast for arbitrary `(M, N)`, `uses_actor`/`uses_peers` flag, speed clamping, or rollout physics) so it cuts 0.75s pixel error by >= 25% on fresh worlds of this law while remaining general and fast (`fit_analytic < 5ms`, `step < 1.2ms`, `<= 5%` normal harm).

Return ONLY ONE valid JSON object:
{{"name": "...", "reason": "...", "code": "class EvolvedTheory(BaseTheory):\\n    ..."}}"""


def _extract_json(text: str) -> dict[str, Any] | None:
    s = (text or "").strip()
    if not s:
        return None
    if "```" in s:
        for blk in s.split("```"):
            b = blk.strip()
            if b.startswith("json"):
                b = b[4:].strip()
            if b.startswith("{") and b.endswith("}"):
                try:
                    obj = json.loads(b)
                    if isinstance(obj, dict):
                        return obj
                except Exception:
                    pass
    i0, i1 = s.find("{"), s.rfind("}")
    if i0 >= 0 and i1 > i0:
        try:
            obj = json.loads(s[i0 : i1 + 1])
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return None


@dataclass
class DiscoveryOutcome:
    law_id: str
    status: str  # "already_solved" | "promoted" | "rejected"
    baseline_err: float
    final_err: float
    theory_name: str = ""
    reason: str = ""
    reject_reason: str = ""
    attempts: int = 0
    elapsed_s: float = 0.0


def discover_and_gate_theory(
    law_id: str,
    origin_world: dict[str, Any],
    verify_worlds: list[dict[str, Any]],
    normal_worlds: list[dict[str, Any]],
    *,
    store: TheoryEvolutionStore,
    existing_theories: list[BaseTheory],
    ask_fn: Callable[[str], str],
    skip_thresh_px: float = 15.0,
    min_rel_gain: float = 0.22,
    min_abs_drop_px: float = 4.0,
    max_normal_harm_rel: float = 0.05,
    max_repairs: int = 1,
    horizon_steps: int = 15,
    step_mult: int = 3,
) -> tuple[DiscoveryOutcome, BaseTheory | None]:
    """Run one complete See -> Understand -> Verify -> Keep discovery cycle for a single unknown law."""
    t0 = time.perf_counter()
    W, H, dt = float(origin_world["W"]), float(origin_world["H"]), float(origin_world["dt"])
    X0, me0 = origin_world["tracks"], origin_world["me"]

    # 1. Measure current library on verify_worlds first (check if ALREADY generalized!)
    base_errs = [
        _eval_parliament_rmse(
            vw["tracks"], vw["me"], vw["W"], vw["H"], vw["dt"],
            extra_theories=existing_theories, seed=200 + i,
            horizon_steps=horizon_steps, step_mult=step_mult,
        )
        for i, vw in enumerate(verify_worlds)
    ]
    base_mean = float(np.mean(base_errs)) if base_errs else 99.0
    if base_mean <= skip_thresh_px:
        return DiscoveryOutcome(
            law_id=law_id,
            status="already_solved",
            baseline_err=round(base_mean, 2),
            final_err=round(base_mean, 2),
            reason="solved_by_existing_library",
            elapsed_s=round(time.perf_counter() - t0, 2),
        ), None

    # 2. Fit current ShadowParliament on origin_world to build exact failure report + tracks
    parl = ShadowParliament(W, H, dt=dt, seed=0, cem_particles=28, extra_theories=list(existing_theories))
    for tf in range(40, min(len(X0), 220), 25):
        parl.sit(X0[:tf], me0[:tf], cem_rounds=2 if tf == 40 else 1)
    report = build_kinematic_report(X0[:240], me0[:240], W, H, dt, parl)
    short_report = "\n".join(report.splitlines()[:26])
    existing_names = ", ".join(th.name for th in parl.theories)

    prompt = SYNTH_PROMPT.format(report=report, existing_names=existing_names)
    last_code = ""
    last_err = ""
    last_name = ""
    last_reason = ""
    attempts = 0

    for _rnd in range(max_repairs + 1):
        attempts += 1
        raw = ask_fn(prompt)
        obj = _extract_json(raw)
        if not obj or not str(obj.get("code") or "").strip():
            last_err = f"invalid_json_response:{(raw or '')[:160]}"
            prompt = REPAIR_PROMPT.format(
                failure_reason=last_err, short_report=short_report, prev_code=last_code or "# none"
            )
            continue
        code = str(obj["code"]).strip()
        last_code = code
        last_name = str(obj.get("name") or "evolved_theory").strip()
        last_reason = str(obj.get("reason") or "").strip()

        # Quick pre-check before full store gate so repair gets exact feedback
        inst, c_err = compile_theory_sandbox(code)
        if inst is None:
            last_err = f"compile_failed:{c_err}"
            prompt = REPAIR_PROMPT.format(failure_reason=last_err, short_report=short_report, prev_code=code)
            continue
        f_ok, f_err, _step_ms = fuzz_and_bench_theory(inst, max_step_ms=2.0, max_fit_ms=10.0)
        if not f_ok:
            last_err = f"fuzz_or_sla_failed:{f_err}"
            prompt = REPAIR_PROMPT.format(failure_reason=last_err, short_report=short_report, prev_code=code)
            continue

        # Full Gate 3: Second-world transfer + No-Harm check via TheoryEvolutionStore
        rec: TheoryRecord = store.evaluate_and_gate(
            code,
            origin_world_id=str(origin_world.get("world_id", f"{law_id}_origin")),
            transfer_worlds=verify_worlds,
            normal_worlds=normal_worlds,
            reason=last_reason,
            existing_theories=existing_theories,
            min_rel_gain=min_rel_gain,
            max_normal_harm_rel=max_normal_harm_rel,
            max_step_ms=2.0,
            horizon_steps=horizon_steps,
            step_mult=step_mult,
        )
        abs_drop = rec.baseline_err - rec.transfer_err
        if rec.status == "promoted" and abs_drop >= min_abs_drop_px:
            return DiscoveryOutcome(
                law_id=law_id,
                status="promoted",
                baseline_err=rec.baseline_err,
                final_err=rec.transfer_err,
                theory_name=rec.name,
                reason=last_reason,
                attempts=attempts,
                elapsed_s=round(time.perf_counter() - t0, 2),
            ), inst

        # Diagnose WHY transfer failed on verify_worlds[0] so the repair call is never blind!
        diag_note = ""
        try:
            tw0 = verify_worlds[0]
            p_diag = ShadowParliament(tw0["W"], tw0["H"], dt=tw0["dt"], seed=99, cem_particles=24, extra_theories=list(existing_theories) + [inst])
            p_diag.sit(tw0["tracks"][:180], tw0["me"][:180], cem_rounds=2)
            pf_exc = ""
            pf_res = None
            try:
                pf_res = inst.fit_analytic(tw0["tracks"][:180], tw0["me"][:180], tw0["W"], tw0["H"], tw0["dt"], p_diag.edge_mode, p_diag.restitution)
            except Exception as exc_fa:
                pf_exc = f"{type(exc_fa).__name__}:{exc_fa}"
            cand_e = float(p_diag.errors[-1].min()) if p_diag.errors else 99.0
            if pf_exc:
                diag_note = f" | DIAG: fit_analytic raised {pf_exc}"
            elif pf_res is None:
                diag_note = f" | DIAG: fit_analytic returned None on verify world (activation gate too strict!)"
            else:
                diag_note = f" | DIAG: fit_analytic fired shape={np.asarray(pf_res).shape}, sit_err={cand_e:.1f}px vs winner={p_diag.best_name}:{p_diag.best_err:.1f}px"
        except Exception:
            pass
        last_err = (
            f"transfer_gate_rejected: base={rec.baseline_err:.1f}px -> cand={rec.transfer_err:.1f}px "
            f"(gain={rec.rel_gain*100:.1f}%, abs_drop={abs_drop:.1f}px, normal_harm={rec.normal_harm_rel*100:.1f}%, "
            f"reason={rec.reject_reason or 'abs_drop_too_small'}){diag_note}"
        )
        prompt = REPAIR_PROMPT.format(failure_reason=last_err, short_report=short_report, prev_code=code)

    return DiscoveryOutcome(
        law_id=law_id,
        status="rejected",
        baseline_err=round(base_mean, 2),
        final_err=round(base_mean, 2),
        theory_name=last_name,
        reason=last_reason,
        reject_reason=last_err,
        attempts=attempts,
        elapsed_s=round(time.perf_counter() - t0, 2),
    ), None
