"""ShadowMPC: Analytic-Warmstarted Parliament of Theories + Universal Action-ID + Obstacle-Aware Risk-Averse MPC.

100% general, pure numpy, zero benchmark/game hardcoding, drop-in compatible with TerpPilot HyperCortex.

Key capabilities unified in one <5 ms/tick engine:
1. `ActionID` (Universal Online Control Identifier):
   Automatically discovers how the user/agent's inputs affect the controlled entity within ~0.2-0.3s:
     - `affine` velocity-step (`drag~0`) or inertial glide (`drag~1`) + constant gravity/pull
     - `impulse_gravity` rising-edge impulse (jump/flap/thrust burst) against constant gravity
   Respects both outer bounds and arbitrary internal `wall_mask` obstacles.

2. `ShadowParliament` (Analytic-Warmstarted Multi-Theory World Model):
   Combines sub-millisecond closed-form IRLS seats (`AffineTheory`, `SpatialFieldTheory`,
   `RelationalTheory`, `CurvatureTheory`) with analytic-warmstarted CEM `PeriodicGateTheory`
   (measuring pulse/flip period+phase directly from trajectories, plus full 2-cycle phase parity!)
   AND pluggable transfer-verified evolved theories (`add_theory(...)`). Tracks honest uncertainty
   (`confident`), sudden world-law changes (`regime_shift`), and exports compact text trajectory
   digests (`format_tracks_for_llm`) so System 2 can discover unknown laws & numbers in text.

3. `ShadowMPC` (Risk-Averse CVaR / Minimax Multi-Theory Action Planner):
   Vectorized evaluation of candidate 2D or rising-edge impulse action plans across the top-K
   posterior-weighted Parliament theories in <3 ms, blending expected return with worst-case theory
   return so the agent plays razor-sharp when confident and defensively under uncertainty.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np


def _fit_irls(X: np.ndarray, Y: np.ndarray, *, iters: int = 8) -> np.ndarray:
    """Fast Iteratively Reweighted Least Squares robust to bounces, wraps, and collisions."""
    if len(X) == 0:
        return np.zeros((X.shape[1],) if Y.ndim == 1 else (X.shape[1], Y.shape[1]), dtype=np.float64)
    w = np.ones(len(X), dtype=np.float64)
    b = np.zeros((X.shape[1],) if Y.ndim == 1 else (X.shape[1], Y.shape[1]), dtype=np.float64)
    for _ in range(max(1, int(iters))):
        sw = np.sqrt(w)
        Xw = X * sw[:, None]
        Yw = Y * sw if Y.ndim == 1 else Y * sw[:, None]
        b = np.linalg.lstsq(Xw, Yw, rcond=None)[0]
        pred = X @ b
        e = np.abs(Y - pred) if Y.ndim == 1 else np.hypot(*(Y - pred).T)
        med = float(np.median(e)) + 1e-6
        w = np.where(e < 3.5 * med, 1.0, 1e-3)
    return b


def _estimate_jitter(X: np.ndarray, jump_thresh: float = 28.0) -> float:
    """Estimate 1D per-frame observation noise sigma from second-difference MAD."""
    if X.shape[0] < 6:
        return 0.0
    d1 = np.diff(X, axis=0)
    far = np.abs(d1).max(axis=-1) > jump_thresh
    d2 = np.diff(d1, axis=0)
    ok = ~(far[:-1] | far[1:])
    if not ok.any():
        return 0.0
    vals = np.abs(d2[ok])
    return float(np.median(vals) * 1.4826 / math.sqrt(6.0))


def _estimate_state_vel(
    X: np.ndarray,
    dt: float,
    W: float,
    H: float,
    *,
    jitter_px: float = 0.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Noise-adaptive position & velocity estimation at the latest frame for N entities `(T, N, 2)`."""
    T, N, _ = X.shape
    if T < 2:
        return X[-1].copy(), np.zeros((N, 2), dtype=np.float64)
    L = np.array([W, H], dtype=np.float64)
    win = 9 if jitter_px > 1.0 else 5
    win = min(win, T)
    x_out = np.empty((N, 2), dtype=np.float64)
    v_out = np.zeros((N, 2), dtype=np.float64)
    jump_thr = max(25.0, min(W, H) * 0.085)
    wrap_thr = L - max(45.0, min(W, H) * 0.14)
    for i in range(N):
        q = X[-win:, i].astype(np.float64, copy=True)
        d = np.diff(q, axis=0)
        wrap_jump = np.where(np.abs(d) > wrap_thr[None, :], np.sign(d) * L[None, :], 0.0)
        q[1:] -= np.cumsum(wrap_jump, axis=0)
        d2 = np.diff(q, axis=0)
        far = np.nonzero(np.abs(d2).max(axis=1) > jump_thr)[0]
        if len(far):
            q = q[far[-1] + 1 :]
        m = len(q)
        if m >= 3:
            k = np.arange(m, dtype=np.float64) - (m - 1) * 0.5
            mid = q.mean(axis=0)
            sl = (k[:, None] * q).sum(axis=0) / max(1e-9, float((k * k).sum()))
            x_est = mid + sl * ((m - 1) * 0.5)
            v_est = sl / dt
            x_out[i] = np.where((x_est < 0.0) | (x_est > L), np.mod(x_est, L), x_est)
            v_out[i] = v_est
        elif m == 2:
            x_out[i] = np.mod(q[-1], L)
            v_out[i] = (q[-1] - q[-2]) / dt
        else:
            x_out[i] = X[-1, i]
            v_out[i] = 0.0
    return x_out, v_out


def apply_bounds_and_walls(
    x: np.ndarray,
    v: np.ndarray,
    W: float,
    H: float,
    edge_mode: tuple[str, str],
    restitution: np.ndarray,
    margin: float = 10.0,
    wall_mask: np.ndarray | None = None,
    wall_scale: float = 1.0,
    x_prev: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Apply outer boundary laws (bounce/wrap/stop/none) + optional internal binary `wall_mask` collisions."""
    L = np.array([W, H], dtype=np.float64)
    hit = np.zeros(x.shape[:-1], dtype=bool)
    x_out = x.copy()
    v_out = v.copy()

    for a in range(2):
        em = edge_mode[a]
        lo = margin
        hi = L[a] - margin
        if em == "wrap":
            x_out[..., a] = np.mod(x_out[..., a], L[a])
        elif em == "bounce":
            low_hit = x_out[..., a] < lo
            high_hit = x_out[..., a] > hi
            hit |= low_hit | high_hit
            e = float(restitution[a])
            v_out[..., a] = np.where(low_hit, np.abs(v_out[..., a]) * e, np.where(high_hit, -np.abs(v_out[..., a]) * e, v_out[..., a]))
            x_out[..., a] = np.clip(x_out[..., a], lo, hi)
        elif em == "stop":
            low_hit = x_out[..., a] < lo
            high_hit = x_out[..., a] > hi
            hit |= low_hit | high_hit
            v_out[..., a] = np.where(low_hit | high_hit, 0.0, v_out[..., a])
            x_out[..., a] = np.clip(x_out[..., a], lo, hi)

    if wall_mask is not None and wall_mask.size > 0:
        gh, gw = wall_mask.shape
        gx = np.clip((x_out[..., 0] * wall_scale).astype(np.int32), 0, gw - 1)
        gy = np.clip((x_out[..., 1] * wall_scale).astype(np.int32), 0, gh - 1)
        in_wall = wall_mask[gy, gx]
        if in_wall.any():
            hit |= in_wall
            if x_prev is not None:
                px = np.clip((x_prev[..., 0] * wall_scale).astype(np.int32), 0, gw - 1)
                py = np.clip((x_prev[..., 1] * wall_scale).astype(np.int32), 0, gh - 1)
                hit_x = wall_mask[py, gx]
                hit_y = wall_mask[gy, px]
                if edge_mode[0] == "bounce":
                    v_out[..., 0] = np.where(in_wall & hit_x, -v_out[..., 0] * float(restitution[0]), v_out[..., 0])
                else:
                    v_out[..., 0] = np.where(in_wall & hit_x, 0.0, v_out[..., 0])
                if edge_mode[1] == "bounce":
                    v_out[..., 1] = np.where(in_wall & hit_y, -v_out[..., 1] * float(restitution[1]), v_out[..., 1])
                else:
                    v_out[..., 1] = np.where(in_wall & hit_y, 0.0, v_out[..., 1])
                x_out[..., 0] = np.where(in_wall & hit_x, x_prev[..., 0], x_out[..., 0])
                x_out[..., 1] = np.where(in_wall & hit_y, x_prev[..., 1], x_out[..., 1])
                both = in_wall & (~hit_x) & (~hit_y)
                x_out = np.where(both[..., None], x_prev, x_out)
                v_out = np.where(both[..., None], 0.0, v_out)

    return x_out, v_out, hit


try:
    import cv2 as _cv2  # type: ignore[import-not-found]
except Exception:
    _cv2 = None


def compute_clearance_field(wall_mask: np.ndarray) -> np.ndarray:
    """Sub-0.1 ms 2D Euclidean/Chamfer clearance distance transform (cells to nearest wall)."""
    m = np.asarray(wall_mask, dtype=bool)
    if _cv2 is not None:
        return _cv2.distanceTransform((~m).astype(np.uint8), _cv2.DIST_L2, 3)
    h, w = m.shape
    dist = np.where(m, 0.0, 1e6).astype(np.float32)
    for y in range(1, h):
        dist[y] = np.minimum(dist[y], dist[y - 1] + 1.0)
    for y in range(h - 2, -1, -1):
        dist[y] = np.minimum(dist[y], dist[y + 1] + 1.0)
    for x in range(1, w):
        dist[:, x] = np.minimum(dist[:, x], dist[:, x - 1] + 1.0)
    for x in range(w - 2, -1, -1):
        dist[:, x] = np.minimum(dist[:, x], dist[:, x + 1] + 1.0)
    return dist


# ---- Component 1: Universal Online Action-ID -----------------------------------------------------

@dataclass
class ControlLaw:
    """Identified causal control kinematics of the agent's own controlled entity."""

    kind: str = "affine"  # "affine" | "impulse_gravity" | "heading_steer"
    width: float = 800.0
    height: float = 600.0
    dt: float = 1.0 / 60.0
    drag: np.ndarray = field(default_factory=lambda: np.array([0.9, 0.9], dtype=np.float64))
    pull_per_tick: np.ndarray = field(default_factory=lambda: np.zeros(2, dtype=np.float64))
    key_per_tick: np.ndarray = field(default_factory=lambda: np.array([25.0, 25.0], dtype=np.float64))
    impulse_vy: float = -300.0
    gravity_y: float = 900.0
    impulse_axis: int = 1
    impulse_trigger: str = "fire"  # "fire" | "ky_neg"
    cruise_speed: float = 180.0
    turn_rate: float = 3.0
    edge_mode: tuple[str, str] = ("stop", "stop")
    restitution: np.ndarray = field(default_factory=lambda: np.array([0.0, 0.0], dtype=np.float64))
    fit_err_px: float = 99.0
    confident: bool = False


class ActionID:
    """Online causal control-law identifier: discovers how keys move the controlled entity in <0.5 ms."""

    @staticmethod
    def _detect_edges(P: np.ndarray, W: float, H: float) -> tuple[tuple[str, str], np.ndarray]:
        L = np.array([W, H], dtype=np.float64)
        wrap_thr = L - max(45.0, min(W, H) * 0.14)
        d = np.diff(P, axis=0)
        modes = ["stop", "stop"]
        rest = np.array([0.0, 0.0], dtype=np.float64)
        for a in range(2):
            if np.any((np.abs(d[:, a]) > wrap_thr[a]) & (np.abs(d[:, 1 - a]) < 25.0)):
                modes[a] = "wrap"
        return (modes[0], modes[1]), rest

    @classmethod
    def fit(
        cls,
        pos_hist: np.ndarray,
        act_hist: np.ndarray,
        *,
        width: float,
        height: float,
        dt: float = 1.0 / 60.0,
    ) -> ControlLaw:
        """Fit competing control laws to `(T, 2)` positions and `(T, 3)` actions `(kx, ky, fire_edge)`."""
        P = np.asarray(pos_hist, dtype=np.float64)
        A = np.asarray(act_hist, dtype=np.float64)
        if A.ndim == 2 and A.shape[1] == 2:
            ky_neg = (A[:, 1] < -0.5).astype(np.float64)
            edge = np.zeros(len(A), dtype=np.float64)
            edge[1:] = np.maximum(0.0, ky_neg[1:] - ky_neg[:-1])
            edge[0] = ky_neg[0]
            A = np.column_stack([A, edge])

        law = ControlLaw(width=width, height=height, dt=dt)
        T = min(len(P), len(A))
        if T < 10:
            return law
        P = P[-T:]
        A = A[-T:]
        edge_mode, rest = cls._detect_edges(P, width, height)
        law.edge_mode = edge_mode
        law.restitution = rest

        jitter = _estimate_jitter(P[:, None, :])
        L = np.array([width, height], dtype=np.float64)
        jump_thr = max(25.0, min(width, height) * 0.085)
        edge_margin = max(18.0, min(width, height) * 0.04)

        step = 6 if (jitter > 1.0 and T >= 32) else (4 if T >= 22 else 2)
        drag = np.ones(2, dtype=np.float64)
        pull = np.zeros(2, dtype=np.float64)
        key_g = np.zeros(2, dtype=np.float64)
        d1 = np.diff(P, axis=0)
        far = np.abs(d1).max(axis=1) > jump_thr

        for a in range(2):
            rows_X, rows_Y = [], []
            for t in range(0, T - 2 * step - 1):
                if far[t : t + 2 * step].any():
                    continue
                k_win = A[t + step : t + 2 * step, a]
                if (k_win != k_win[0]).any():
                    continue
                q = P[t : t + 2 * step + 1, a]
                if q.min() < edge_margin or q.max() > L[a] - edge_margin:
                    continue
                v0 = (q[step] - q[0]) / (step * dt)
                v1 = (q[2 * step] - q[step]) / (step * dt)
                rows_X.append([v0, 1.0, float(k_win[0])])
                rows_Y.append(v1)
            if len(rows_X) >= 5:
                X = np.asarray(rows_X, dtype=np.float64)
                Y = np.asarray(rows_Y, dtype=np.float64)
                b = _fit_irls(X, Y)
                d_s = float(np.clip(b[0], 0.0, 1.01))
                d_tick = d_s ** (1.0 / step) if d_s > 0.02 else 0.0
                scale = (1.0 - d_s) / max(1e-6, 1.0 - d_tick) if abs(1.0 - d_tick) > 1e-3 else float(step)
                drag[a] = float(np.clip(d_tick, 0.0, 1.0))
                pull[a] = float(b[1] / scale)
                key_g[a] = float(b[2] / scale)
            else:
                nz = (np.abs(A[:-1, a]) > 0.5) & (~far)
                if int(nz.sum()) >= 3:
                    v_inst = (d1[nz, a] / dt) / A[:-1, a][nz]
                    k_est = float(np.median(v_inst))
                    if abs(k_est) > 5.0:
                        drag[a] = 0.0
                        pull[a] = 0.0
                        key_g[a] = float(np.clip(k_est, -1200.0, 1200.0))
                if abs(key_g[a]) < 1.0:
                    drag[a] = 0.0
                    key_g[a] = 200.0

        cand_affine = ControlLaw(
            kind="affine", width=width, height=height, dt=dt,
            drag=drag, pull_per_tick=pull, key_per_tick=key_g,
            edge_mode=edge_mode, restitution=rest,
        )

        # Candidate 2: Rising-Edge Impulse + Gravity
        vel_1 = d1 / dt
        cand_imp: ControlLaw | None = None
        for trig_name, trig_sig in (
            ("fire", A[:-1, 2] > 0.5),
            ("ky_neg", np.concatenate([[A[0, 1] < -0.5], (A[1:-1, 1] < -0.5) & (A[:-2, 1] >= -0.5)])),
        ):
            if int(trig_sig.sum()) < 2:
                continue
            free_accs, imp_vys = [], []
            for t in range(1, T - 2):
                if far[t - 1] or far[t]:
                    continue
                if P[t, 1] < edge_margin or P[t, 1] > height - edge_margin:
                    continue
                if trig_sig[t]:
                    v_after = min(vel_1[t, 1], vel_1[min(t + 1, T - 2), 1])
                    imp_vys.append(v_after)
                elif not trig_sig[t - 1]:
                    free_accs.append((vel_1[t, 1] - vel_1[t - 1, 1]) / dt)
            if len(free_accs) >= 6 and len(imp_vys) >= 2:
                g_y = float(np.median(free_accs))
                v_imp = float(np.median(imp_vys))
                if g_y > 60.0 and v_imp < -40.0:
                    cand_imp = ControlLaw(
                        kind="impulse_gravity", width=width, height=height, dt=dt,
                        drag=np.array([drag[0], 1.0]),
                        pull_per_tick=np.array([pull[0], g_y * dt]),
                        key_per_tick=np.array([key_g[0], 0.0]),
                        impulse_vy=v_imp,
                        gravity_y=g_y,
                        impulse_trigger=trig_name,
                        edge_mode=edge_mode,
                        restitution=rest,
                    )
                    break

        h_eval = 6
        starts = list(range(max(2, T - 90), T - h_eval - 1, 3))
        if not starts:
            return cand_affine

        def _score_law(cl: ControlLaw) -> float:
            errs = []
            for s0 in starts:
                if far[s0 : s0 + h_eval].any():
                    continue
                p0 = P[s0]
                v0 = (P[s0] - P[max(0, s0 - 1)]) / dt if cl.kind == "impulse_gravity" else (P[s0] - P[max(0, s0 - 2)]) / (2 * dt)
                seq = A[s0 : s0 + h_eval]
                traj = cls.rollout_single(cl, p0, v0, seq)
                e = float(np.hypot(*(traj[-1] - P[s0 + h_eval])))
                errs.append(min(e, 120.0))
            return float(np.median(errs)) if errs else 99.0

        err_aff = _score_law(cand_affine)
        cand_affine.fit_err_px = err_aff
        best = cand_affine

        if cand_imp is not None:
            err_imp = _score_law(cand_imp)
            cand_imp.fit_err_px = err_imp
            if err_imp < err_aff * 0.85:
                best = cand_imp

        null_errs = [float(np.hypot(*(P[s0] - P[s0 + h_eval]))) for s0 in starts if not far[s0 : s0 + h_eval].any()]
        null_e = float(np.median(null_errs)) if null_errs else 20.0
        best.confident = (best.fit_err_px < 12.0) or (best.fit_err_px < 0.65 * max(null_e, 1.0))
        return best

    @staticmethod
    def rollout_single(
        law: ControlLaw,
        pos0: np.ndarray,
        vel0: np.ndarray,
        act_seq: np.ndarray,
        wall_mask: np.ndarray | None = None,
        wall_scale: float = 1.0,
    ) -> np.ndarray:
        """Roll out one action sequence `(H, 3)` for the controlled entity."""
        out = ActionID.rollout_batch(
            law,
            np.asarray(pos0, dtype=np.float64)[None, :],
            np.asarray(vel0, dtype=np.float64)[None, :],
            np.asarray(act_seq, dtype=np.float64)[:, None, :],
            wall_mask=wall_mask,
            wall_scale=wall_scale,
        )
        return out[0][:, 0, :]

    @staticmethod
    def rollout_batch(
        law: ControlLaw,
        pos0: np.ndarray,
        vel0: np.ndarray,
        act_seqs: np.ndarray,
        *,
        step_mult: int = 1,
        wall_mask: np.ndarray | None = None,
        wall_scale: float = 1.0,
    ) -> tuple[np.ndarray, np.ndarray]:
        """Vectorized rollout of `B` action plans `(H, B, 3)` -> `(traj (H, B, 2), wall_hits (H, B))`."""
        H_steps, B, _ = act_seqs.shape
        dt = law.dt
        x = np.broadcast_to(pos0, (B, 2)).astype(np.float64, copy=True)
        v = np.broadcast_to(vel0, (B, 2)).astype(np.float64, copy=True)
        traj = np.empty((H_steps, B, 2), dtype=np.float64)
        hits = np.zeros((H_steps, B), dtype=bool)

        for t in range(H_steps):
            a_t = act_seqs[t]
            if law.kind == "impulse_gravity":
                h_step = np.zeros(B, dtype=bool)
                for sub in range(step_mult):
                    xp = x.copy()
                    trig = (a_t[:, 2] > 0.5) if law.impulse_trigger == "fire" else (a_t[:, 1] < -0.5)
                    if sub == 0:
                        v[:, 1] = np.where(trig, law.impulse_vy, v[:, 1] + law.gravity_y * dt)
                    else:
                        v[:, 1] = v[:, 1] + law.gravity_y * dt
                    v[:, 0] = v[:, 0] * law.drag[0] + law.pull_per_tick[0] + a_t[:, 0] * law.key_per_tick[0]
                    x = x + v * dt
                    x, v, h_sub = apply_bounds_and_walls(
                        x, v, law.width, law.height, law.edge_mode, law.restitution,
                        wall_mask=wall_mask, wall_scale=wall_scale, x_prev=xp,
                    )
                    h_step |= h_sub
                traj[t] = x
                hits[t] = h_step
            else:
                xp = x.copy()
                dt_c = dt * step_mult
                d_c = np.power(np.clip(law.drag, 0.0, 1.0), step_mult)
                scale = np.where(
                    np.abs(1.0 - law.drag) > 1e-3,
                    (1.0 - d_c) / np.maximum(1e-6, 1.0 - law.drag),
                    float(step_mult),
                )
                v = v * d_c[None, :] + (law.pull_per_tick * scale)[None, :] + a_t[:, :2] * (law.key_per_tick * scale)[None, :]
                x = x + v * dt_c
                x, v, h_step = apply_bounds_and_walls(
                    x, v, law.width, law.height, law.edge_mode, law.restitution,
                    wall_mask=wall_mask, wall_scale=wall_scale, x_prev=xp,
                )
                traj[t] = x
                hits[t] = h_step
        return traj, hits


# ---- Component 2: Analytic-Warmstarted Parliament of General Theories ----------------------------

class BaseTheory:
    """Universal dynamical theory interface (pure numpy, vectorized over M particles x N entities).

    Any theory may bring its own measuring tool (`fit_analytic(X, me, W, H, dt, edge_mode, restitution)`)
    which returns exact fitted parameters `(K, D)` — used either directly when `analytic=True` or
    as analytic warmstart seeds injected into CEM search when `analytic=False`.
    """

    name: str = "base"
    low: list[float] = []
    high: list[float] = []
    analytic: bool = False
    uses_actor: bool = False  # True if dynamics react to the controlled entity `me` (enables Mirror rollouts)
    uses_peers: bool = False  # True if entities interact pairwise with other entities (enables simultaneous-scene sit)

    def fit_analytic(
        self,
        X: np.ndarray,
        me: np.ndarray,
        W: float,
        H: float,
        dt: float,
        edge_mode: tuple[str, str],
        restitution: np.ndarray,
    ) -> np.ndarray | None:
        return None

    def step(
        self,
        x: np.ndarray,
        v: np.ndarray,
        me: np.ndarray,
        p: np.ndarray,
        W: float,
        H: float,
        t: float | np.ndarray,
        dt: float,
        edge_mode: tuple[str, str] = ("bounce", "bounce"),
        restitution: np.ndarray | None = None,
        wall_mask: np.ndarray | None = None,
        wall_scale: float = 1.0,
    ) -> tuple[np.ndarray, np.ndarray]:
        raise NotImplementedError


def _detect_entity_edges(X: np.ndarray, W: float, H: float) -> tuple[tuple[str, str], np.ndarray]:
    """Detect bounce vs wrap vs free edge modes directly from entity tracks `(T, N, 2)`."""
    L = np.array([W, H], dtype=np.float64)
    wrap_thr = L - max(45.0, min(W, H) * 0.14)
    edge_m = max(18.0, min(W, H) * 0.05)
    d = np.diff(X, axis=0)
    modes = ["none", "none"]
    rest = np.array([1.0, 1.0], dtype=np.float64)
    for a in range(2):
        wraps = int(np.sum((np.abs(d[:, :, a]) > wrap_thr[a]) & (np.abs(d[:, :, 1 - a]) < 25.0)))
        if wraps >= 1:
            modes[a] = "wrap"
            continue
        near_lo = X[1:-1, :, a] < edge_m
        near_hi = X[1:-1, :, a] > L[a] - edge_m
        v_pre = d[:-1, :, a]
        v_post = d[1:, :, a]
        flip_lo = near_lo & (v_pre < -0.5) & (v_post > 0.5)
        flip_hi = near_hi & (v_pre > 0.5) & (v_post < -0.5)
        flips = flip_lo | flip_hi
        if int(flips.sum()) >= 1:
            modes[a] = "bounce"
            ratios = np.abs(v_post[flips]) / np.maximum(np.abs(v_pre[flips]), 1e-3)
            rest[a] = float(np.clip(np.median(ratios), 0.3, 1.05))
        else:
            if float(X[:, :, a].min()) >= 0.0 and float(X[:, :, a].max()) <= L[a]:
                modes[a] = "bounce"
    return (modes[0], modes[1]), rest


def _extract_vel_samples(
    X: np.ndarray,
    me: np.ndarray,
    W: float,
    H: float,
    dt: float,
    *,
    stride: int = 4,
    max_samples: int = 240,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Extract clean interior `(x_mid, v0, v1, me_mid, t_mid)` acceleration samples in pure numpy."""
    T, N, _ = X.shape
    if T < 2 * stride + 2:
        empty = np.zeros((0, 2), dtype=np.float64)
        return empty, empty, empty, empty, np.zeros(0, dtype=np.float64)
    jump_thr = max(25.0, min(W, H) * 0.085)
    margin = max(16.0, min(W, H) * 0.045)

    d1 = np.abs(np.diff(X, axis=0)).max(axis=2) > jump_thr
    t_idx = np.arange(0, T - 2 * stride - 1, max(1, (T - 2 * stride - 1) // max(1, max_samples // max(1, N))))
    if len(t_idx) == 0:
        empty = np.zeros((0, 2), dtype=np.float64)
        return empty, empty, empty, empty, np.zeros(0, dtype=np.float64)

    p0 = X[t_idx]
    p1 = X[t_idx + stride]
    p2 = X[t_idx + 2 * stride]
    bad = np.zeros((len(t_idx), N), dtype=bool)
    for k in range(2 * stride):
        bad |= d1[t_idx + k]
    interior = (
        (p0[..., 0] > margin) & (p0[..., 0] < W - margin) & (p0[..., 1] > margin) & (p0[..., 1] < H - margin)
        & (p1[..., 0] > margin) & (p1[..., 0] < W - margin) & (p1[..., 1] > margin) & (p1[..., 1] < H - margin)
        & (p2[..., 0] > margin) & (p2[..., 0] < W - margin) & (p2[..., 1] > margin) & (p2[..., 1] < H - margin)
    )
    ok = (~bad) & interior
    if not ok.any():
        empty = np.zeros((0, 2), dtype=np.float64)
        return empty, empty, empty, empty, np.zeros(0, dtype=np.float64)

    dt_s = stride * dt
    v0 = (p1 - p0) / dt_s
    v1 = (p2 - p1) / dt_s
    me_mid = np.broadcast_to(me[t_idx + stride][:, None, :], p1.shape)
    t_mid = np.broadcast_to(((t_idx + stride) * dt)[:, None], (len(t_idx), N))
    return p1[ok], v0[ok], v1[ok], me_mid[ok], t_mid[ok]


class AffineTheory(BaseTheory):
    """Seat 1 (Analytic IRLS): Constant field acceleration + drag."""

    name = "affine_drag_gravity"
    analytic = True
    low = [0.0, 0.0, -900.0, -900.0]
    high = [1.0, 1.0, 900.0, 900.0]

    def fit_analytic(self, X, me, W, H, dt, edge_mode, restitution):
        jitter = _estimate_jitter(X)
        stride = 8 if (jitter > 1.0 and len(X) >= 32) else (4 if len(X) >= 16 else 2)
        _, v0, v1, _, _ = _extract_vel_samples(X, me, W, H, dt, stride=stride)
        if len(v0) < 6:
            return np.array([[1.0, 1.0, 0.0, 0.0]], dtype=np.float64)
        p = np.array([1.0, 1.0, 0.0, 0.0], dtype=np.float64)
        for a in range(2):
            Xm = np.column_stack([v0[:, a], np.ones(len(v0))])
            b = _fit_irls(Xm, v1[:, a], iters=6)
            d_s = float(np.clip(b[0], 0.1, 1.01))
            if abs(d_s - 1.0) < 0.025:
                d_s = 1.0
            d_tick = d_s ** (1.0 / stride)
            scale = (1.0 - d_s) / max(1e-6, 1.0 - d_tick) if abs(1.0 - d_tick) > 1e-3 else float(stride)
            p[a] = float(np.clip(d_tick, 0.5, 1.0))
            p[2 + a] = float(np.clip((b[1] / scale) / dt, -900.0, 900.0))
        return p[None, :]

    def step(self, x, v, me, p, W, H, t, dt, edge_mode=("bounce", "bounce"), restitution=None, wall_mask=None, wall_scale=1.0):
        rest = np.ones(2) if restitution is None else restitution
        drag = np.stack([p[:, 0], p[:, 1]], axis=-1)[:, None, :]
        acc = np.stack([p[:, 2], p[:, 3]], axis=-1)[:, None, :]
        d_eff = np.power(np.clip(drag, 1e-3, 1.0), dt * 60.0)
        v_n = v * d_eff + acc * dt
        xp = x.copy()
        x_n, v_n, _ = apply_bounds_and_walls(x + v_n * dt, v_n, W, H, edge_mode, rest, wall_mask=wall_mask, wall_scale=wall_scale, x_prev=xp)
        return x_n, v_n


class SpatialFieldTheory(BaseTheory):
    """Seat 2 (Analytic IRLS): Spatially varying force field a(x,y) = a0 + linear + half-plane split."""

    name = "spatial_vector_field"
    analytic = True
    low = [-900.0] * 10
    high = [900.0] * 10

    def fit_analytic(self, X, me, W, H, dt, edge_mode, restitution):
        jitter = _estimate_jitter(X)
        stride = 6 if (jitter > 1.0 and len(X) >= 28) else (4 if len(X) >= 16 else 2)
        xm, v0, v1, _, _ = _extract_vel_samples(X, me, W, H, dt, stride=stride)
        if len(xm) < 12:
            return None
        dt_s = stride * dt
        acc = (v1 - v0) / dt_s
        nx = (xm[:, 0] - 0.5 * W) / max(1.0, 0.5 * W)
        ny = (xm[:, 1] - 0.5 * H) / max(1.0, 0.5 * H)
        Phi = np.column_stack([np.ones(len(xm)), nx, ny, np.sign(nx), np.sign(ny)])
        bx = _fit_irls(Phi, acc[:, 0], iters=6)
        by = _fit_irls(Phi, acc[:, 1], iters=6)
        p = np.clip(np.concatenate([bx, by]), -900.0, 900.0)
        return p[None, :]

    def step(self, x, v, me, p, W, H, t, dt, edge_mode=("bounce", "bounce"), restitution=None, wall_mask=None, wall_scale=1.0):
        rest = np.ones(2) if restitution is None else restitution
        nx = (x[..., 0] - 0.5 * W) / max(1.0, 0.5 * W)
        ny = (x[..., 1] - 0.5 * H) / max(1.0, 0.5 * H)
        sx, sy = np.sign(nx), np.sign(ny)
        ax = p[:, 0:1] + p[:, 1:2] * nx + p[:, 2:3] * ny + p[:, 3:4] * sx + p[:, 4:5] * sy
        ay = p[:, 5:6] + p[:, 6:7] * nx + p[:, 7:8] * ny + p[:, 8:9] * sx + p[:, 9:10] * sy
        v_n = np.clip(v + np.stack([ax, ay], axis=-1) * dt, -2500.0, 2500.0)
        xp = x.copy()
        x_n, v_n, _ = apply_bounds_and_walls(x + v_n * dt, v_n, W, H, edge_mode, rest, wall_mask=wall_mask, wall_scale=wall_scale, x_prev=xp)
        return x_n, v_n


class RelationalTheory(BaseTheory):
    """Seat 3 (Analytic IRLS): Actor-coupled homing/fleeing + tangential orbit + constant pull."""

    name = "relational_chase_orbit"
    analytic = True
    uses_actor = True
    low = [-1500.0, -1500.0, -600.0, -600.0, 0.0]
    high = [1500.0, 1500.0, 600.0, 600.0, 3.0]

    def fit_analytic(self, X, me, W, H, dt, edge_mode, restitution):
        jitter = _estimate_jitter(X)
        stride = 6 if (jitter > 1.0 and len(X) >= 28) else (4 if len(X) >= 16 else 2)
        xm, v0, v1, mem, _ = _extract_vel_samples(X, me, W, H, dt, stride=stride)
        if len(xm) < 10:
            return None
        dt_s = stride * dt
        acc = (v1 - v0) / dt_s
        vm = 0.5 * (v0 + v1)
        d = mem - xm
        r = np.hypot(d[:, 0], d[:, 1])[:, None] + 8.0
        u = d / r
        perp = np.column_stack([-u[:, 1], u[:, 0]])
        n = len(xm)
        Phi_x = np.column_stack([u[:, 0], perp[:, 0], np.ones(n), np.zeros(n), -vm[:, 0]])
        Phi_y = np.column_stack([u[:, 1], perp[:, 1], np.zeros(n), np.ones(n), -vm[:, 1]])
        Phi = np.vstack([Phi_x, Phi_y])
        Y = np.concatenate([acc[:, 0], acc[:, 1]])
        b = _fit_irls(Phi, Y, iters=6)
        b[0] = float(np.clip(b[0], -1500.0, 1500.0))
        b[1] = float(np.clip(b[1], -1500.0, 1500.0))
        b[2] = float(np.clip(b[2], -600.0, 600.0))
        b[3] = float(np.clip(b[3], -600.0, 600.0))
        b[4] = float(np.clip(b[4], 0.0, 3.0))
        return b[None, :]

    def step(self, x, v, me, p, W, H, t, dt, edge_mode=("bounce", "bounce"), restitution=None, wall_mask=None, wall_scale=1.0):
        rest = np.ones(2) if restitution is None else restitution
        d = me - x
        r = np.hypot(d[..., 0], d[..., 1])[..., None] + 8.0
        u = d / r
        perp = np.stack([-u[..., 1], u[..., 0]], axis=-1)
        a0 = np.stack([p[:, 2], p[:, 3]], axis=-1)[:, None, :]
        acc = p[:, 0:1, None] * u + p[:, 1:2, None] * perp + a0
        v_n = (v + acc * dt) * np.exp(-p[:, 4:5, None] * dt)
        v_n = np.clip(v_n, -2500.0, 2500.0)
        xp = x.copy()
        x_n, v_n, _ = apply_bounds_and_walls(x + v_n * dt, v_n, W, H, edge_mode, rest, wall_mask=wall_mask, wall_scale=wall_scale, x_prev=xp)
        return x_n, v_n


class CurvatureTheory(BaseTheory):
    """Seat 4 (Analytic Closed-Form): Constant-speed heading rotation (curves, circles, spirals)."""

    name = "curvature_heading_turn"
    analytic = True
    low = [-6.0, -400.0, -400.0]
    high = [6.0, 400.0, 400.0]

    def fit_analytic(self, X, me, W, H, dt, edge_mode, restitution):
        jitter = _estimate_jitter(X)
        stride = 6 if (jitter > 1.0 and len(X) >= 28) else (4 if len(X) >= 16 else 2)
        _, v0, v1, _, _ = _extract_vel_samples(X, me, W, H, dt, stride=stride)
        if len(v0) < 8:
            return None
        s0 = np.hypot(v0[:, 0], v0[:, 1])
        s1 = np.hypot(v1[:, 0], v1[:, 1])
        ok = (s0 > 15.0) & (s1 > 15.0)
        if int(ok.sum()) < 6:
            return None
        cross = v0[ok, 0] * v1[ok, 1] - v0[ok, 1] * v1[ok, 0]
        dot = v0[ok, 0] * v1[ok, 0] + v0[ok, 1] * v1[ok, 1]
        ang = np.arctan2(cross, dot)
        omega = float(np.clip(np.median(ang) / (stride * dt), -6.0, 6.0))
        return np.array([[omega, 0.0, 0.0]], dtype=np.float64)

    def step(self, x, v, me, p, W, H, t, dt, edge_mode=("bounce", "bounce"), restitution=None, wall_mask=None, wall_scale=1.0):
        rest = np.ones(2) if restitution is None else restitution
        theta = p[:, 0:1] * dt
        co, si = np.cos(theta), np.sin(theta)
        vx = v[..., 0] * co - v[..., 1] * si
        vy = v[..., 0] * si + v[..., 1] * co
        v_n = np.stack([vx, vy], axis=-1)
        xp = x.copy()
        x_n, v_n, _ = apply_bounds_and_walls(x + v_n * dt, v_n, W, H, edge_mode, rest, wall_mask=wall_mask, wall_scale=wall_scale, x_prev=xp)
        return x_n, v_n


class PeriodicGateTheory(BaseTheory):
    """Seat 5 (Analytic-Warmstarted CEM): 2-phase periodic regime switcher (stop-go pulse, periodic flips).

    Parameters p = [period_s, phase_0_2, mode_kind (0..1: pulse stop/go, 1..2: x-flip, 2..3: y-flip)].
    Includes a 0.2 ms signal-processing `fit_analytic` measuring tool that reads exact period & phase
    directly from synchronized speed pauses and interior velocity reversals before CEM refinement.
    """

    name = "periodic_pulse_or_flip"
    analytic = False
    low = [0.22, 0.0, 0.0]
    high = [2.4, 2.0, 3.0]

    def fit_analytic(self, X, me, W, H, dt, edge_mode, restitution):
        T, N, _ = X.shape
        if T < 24 or N == 0:
            return None
        d1 = np.diff(X, axis=0)
        jump_thr = max(25.0, min(W, H) * 0.085)
        ok_step = np.abs(d1).max(axis=2) <= jump_thr
        vel = np.where(ok_step[..., None], d1 / dt, 0.0)
        sp = np.hypot(vel[..., 0], vel[..., 1])
        cands: list[list[float]] = []
        min_gap = max(3, int(round(0.16 / dt)))

        # Mode 0: Synchronized stop-go pulses (global median speed alternates low <-> high)
        med_sp = np.median(sp, axis=1)
        hi_sp = float(np.percentile(med_sp, 85))
        lo_sp = float(np.percentile(med_sp, 15))
        if hi_sp > 25.0 and lo_sp < 0.35 * hi_sp:
            moving = med_sp > 0.45 * hi_sp
            raw_tr = np.nonzero(moving[1:] != moving[:-1])[0] + 1
            tr: list[int] = []
            for idx in raw_tr:
                if not tr or (int(idx) - tr[-1]) >= min_gap:
                    tr.append(int(idx))
            if len(tr) >= 2:
                gaps = np.diff(tr) * dt
                period = float(np.clip(np.median(gaps), self.low[0], self.high[0]))
                t_last = tr[-1] * dt
                entering_go = bool(moving[tr[-1]])
                target_mod = 0.0 if entering_go else 1.0
                phase = (target_mod - (t_last / period) % 2.0) % 2.0
                cands.append([period, phase, 0.5])
                cands.append([period, (phase + 0.04) % 2.0, 0.5])
                cands.append([period, (phase - 0.04) % 2.0, 0.5])

        # Modes 1 & 2: Synchronized interior velocity sign flips along X or Y
        margin = max(18.0, min(W, H) * 0.05)
        L = (W, H)
        for axis, mode_val in ((0, 1.5), (1, 2.5)):
            interior = (X[1:-1, :, axis] > margin) & (X[1:-1, :, axis] < L[axis] - margin)
            vp = vel[:-1, :, axis]
            vn = vel[1:, :, axis]
            valid = interior & ok_step[:-1] & ok_step[1:] & (np.abs(vp) > 15.0) & (np.abs(vn) > 15.0)
            flips = valid & ((vp * vn) < 0.0)
            denom = np.maximum(1, valid.sum(axis=1))
            frac = flips.sum(axis=1) / denom
            hits = np.nonzero((frac >= 0.35) & (valid.sum(axis=1) >= max(2, N // 3)))[0]
            peaks: list[int] = []
            for idx in hits:
                if not peaks or (int(idx) - peaks[-1]) >= min_gap:
                    peaks.append(int(idx))
            if len(peaks) >= 2:
                gaps = np.diff(peaks) * dt
                period = float(np.clip(np.median(gaps), self.low[0], self.high[0]))
                t_last = (peaks[-1] + 1) * dt
                phase = (1.0 - (t_last / period) % 1.0) % 1.0
                cands.append([period, phase, mode_val])
                cands.append([period, (phase + 0.04) % 2.0, mode_val])
                cands.append([period, (phase - 0.04) % 2.0, mode_val])

        if not cands:
            return None
        return np.clip(np.asarray(cands, dtype=np.float64), self.low, self.high)

    def step(self, x, v, me, p, W, H, t, dt, edge_mode=("bounce", "bounce"), restitution=None, wall_mask=None, wall_scale=1.0):
        rest = np.ones(2) if restitution is None else restitution
        period = np.maximum(p[:, 0:1], 0.12)
        phase = p[:, 1:2]
        kind = p[:, 2:3]
        t_arr = np.asarray(t, dtype=np.float64)
        k_now = np.floor(t_arr / period + phase)
        k_next = np.floor((t_arr + dt) / period + phase)
        beat = k_next > k_now
        is_pulse = kind < 1.0
        is_xflip = (kind >= 1.0) & (kind < 2.0)
        is_yflip = kind >= 2.0

        frozen = is_pulse & ((k_now % 2.0) >= 1.0)
        vx = np.where(beat & is_xflip, -v[..., 0], v[..., 0])
        vy = np.where(beat & is_yflip, -v[..., 1], v[..., 1])
        v_n = np.stack([vx, vy], axis=-1)
        move_v = np.where(frozen[..., None], 0.0, v_n)
        xp = x.copy()
        x_n, v_out, _ = apply_bounds_and_walls(x + move_v * dt, v_n, W, H, edge_mode, rest, wall_mask=wall_mask, wall_scale=wall_scale, x_prev=xp)
        return x_n, v_out


class ShadowParliament:
    """Sub-5 ms Analytic-Warmstarted Parliament of Theories with Honest Uncertainty & Regime-Shift Detection."""

    def __init__(
        self,
        width: float,
        height: float,
        *,
        dt: float = 1.0 / 60.0,
        seed: int = 0,
        cem_particles: int = 24,
        extra_theories: list[BaseTheory] | None = None,
        enable_language_seat: bool = False,
    ) -> None:
        self.W = float(width)
        self.H = float(height)
        self.dt = float(dt)
        self.rng = np.random.default_rng(seed)
        self.M = max(12, int(cem_particles))
        self.theories: list[BaseTheory] = [
            AffineTheory(),
            SpatialFieldTheory(),
            RelationalTheory(),
            CurvatureTheory(),
            PeriodicGateTheory(),
        ]
        if extra_theories:
            self.theories.extend(extra_theories)

        self.params: list[np.ndarray | None] = []
        self.errors: list[np.ndarray] = []
        for th in self.theories:
            self._init_theory_slot(th)

        self.edge_mode: tuple[str, str] = ("bounce", "bounce")
        self.restitution = np.array([1.0, 1.0], dtype=np.float64)
        self.jitter_px = 0.0
        self.line_err = 99.0
        self.best_err = 99.0
        self.best_name = "affine_drag_gravity"
        self.confident = False
        self.regime_shift = False
        self._prev_best_err = 99.0
        self._sit_count = 0
        self._lang_seat: Any = None
        if enable_language_seat:
            try:
                from lang_seat import AsyncLanguageSeat
                self._lang_seat = AsyncLanguageSeat(self.W, self.H, dt=self.dt, margin_px=2.0)
            except Exception:
                self._lang_seat = None

    def _detect_uses_actor(self, th: BaseTheory) -> bool:
        """Auto-detect whether an arbitrary/evolved theory reacts to actor position `me` (<0.1 ms)."""
        if getattr(th, "uses_actor", False):
            return True
        if isinstance(th, (AffineTheory, SpatialFieldTheory, CurvatureTheory, PeriodicGateTheory)):
            return False
        try:
            lo = np.asarray(th.low, dtype=np.float64)
            hi = np.asarray(th.high, dtype=np.float64)
            p_mid = (0.5 * (lo + hi))[None, :]
            if np.allclose(p_mid, 0.0):
                p_mid = (0.25 * lo + 0.75 * hi)[None, :]
            x = np.array([[[0.5 * self.W, 0.5 * self.H]]], dtype=np.float64)
            v = np.array([[[40.0, -30.0]]], dtype=np.float64)
            m1 = np.array([[[0.15 * self.W, 0.15 * self.H]]], dtype=np.float64)
            m2 = np.array([[[0.85 * self.W, 0.85 * self.H]]], dtype=np.float64)
            x1, v1 = th.step(x, v, m1, p_mid, self.W, self.H, 0.5, self.dt * 3.0)
            x2, v2 = th.step(x, v, m2, p_mid, self.W, self.H, 0.5, self.dt * 3.0)
            return bool(np.max(np.abs(x1 - x2)) > 1e-4 or np.max(np.abs(v1 - v2)) > 1e-4)
        except Exception:
            return False

    def _detect_uses_peers(self, th: BaseTheory) -> bool:
        """Auto-detect whether an arbitrary/evolved theory has entity-to-entity pairwise coupling (<0.1 ms)."""
        if getattr(th, "uses_peers", False):
            return True
        if isinstance(th, (AffineTheory, SpatialFieldTheory, RelationalTheory, CurvatureTheory, PeriodicGateTheory)):
            return False
        try:
            lo = np.asarray(th.low, dtype=np.float64)
            hi = np.asarray(th.high, dtype=np.float64)
            p_mid = (0.5 * (lo + hi))[None, :]
            if np.allclose(p_mid, 0.0):
                p_mid = (0.25 * lo + 0.75 * hi)[None, :]
            x1 = np.array([[[0.5 * self.W, 0.5 * self.H], [0.5 * self.W + 28.0, 0.5 * self.H]]], dtype=np.float64)
            x2 = np.array([[[0.5 * self.W, 0.5 * self.H], [0.15 * self.W, 0.15 * self.H]]], dtype=np.float64)
            v = np.array([[[40.0, -30.0], [-25.0, 35.0]]], dtype=np.float64)
            me = np.array([[[0.8 * self.W, 0.8 * self.H], [0.8 * self.W, 0.8 * self.H]]], dtype=np.float64)
            nx1, nv1 = th.step(x1, v, me, p_mid, self.W, self.H, 0.5, self.dt * 3.0)
            nx2, nv2 = th.step(x2, v, me, p_mid, self.W, self.H, 0.5, self.dt * 3.0)
            return bool(np.max(np.abs(nx1[:, 0] - nx2[:, 0])) > 1e-4 or np.max(np.abs(nv1[:, 0] - nv2[:, 0])) > 1e-4)
        except Exception:
            return False

    def _init_theory_slot(self, th: BaseTheory) -> None:
        th.uses_actor = self._detect_uses_actor(th)
        th.uses_peers = self._detect_uses_peers(th)
        if th.analytic:
            self.params.append(None)
            self.errors.append(np.array([99.0], dtype=np.float64))
        else:
            lo = np.asarray(th.low, dtype=np.float64)
            hi = np.asarray(th.high, dtype=np.float64)
            self.params.append(self.rng.uniform(lo, hi, (self.M, len(lo))))
            self.errors.append(np.full(self.M, 99.0, dtype=np.float64))

    def add_theory(self, th: BaseTheory) -> None:
        """Hot-plug a newly evolved transfer-verified theory into the live Parliament."""
        self.theories.append(th)
        self._init_theory_slot(th)

    def _sample_segments(
        self,
        X: np.ndarray,
        me: np.ndarray,
        *,
        n_seg: int = 12,
        horizon_ticks: int = 24,
        stride: int = 2,
        t_offset_ticks: int = 0,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray] | None:
        """Sample recent jump-free trajectory segments `(x0, v0, obs_seq, me_seq, t0)` for fast validation."""
        T, N, _ = X.shape
        h_est = 4 if self.jitter_px > 1.0 else 2
        if T < horizon_ticks + 2 * h_est + 3 or N == 0:
            return None
        jump_thr = max(25.0, min(self.W, self.H) * 0.085)
        far = np.abs(np.diff(X, axis=0)).max(axis=2) > jump_thr
        lo_t = max(h_est, T - 140)
        hi_t = T - horizon_ticks - 1
        if hi_t <= lo_t:
            lo_t = h_est
        if hi_t <= lo_t:
            return None

        x0_l, v0_l, see_l, me_l, t0_l = [], [], [], [], []
        k_vec = np.arange(-h_est, h_est + 1, dtype=np.float64) * self.dt
        k_den = max(1e-9, float((k_vec * k_vec).sum()))
        steps_rel = np.arange(stride, horizon_ticks + 1, stride)
        for _ in range(n_seg * 5):
            if len(x0_l) >= n_seg:
                break
            b = int(self.rng.integers(lo_t, hi_t))
            i = int(self.rng.integers(0, N))
            if far[b - h_est : b + h_est, i].any():
                continue
            q = X[b - h_est : b + h_est + 1, i]
            v = (k_vec[:, None] * q).sum(axis=0) / k_den
            if float(np.hypot(v[0], v[1])) < 12.0 and b > 18:
                q_prev = X[b - 18 : b, i]
                dp = np.diff(q_prev, axis=0) / self.dt
                sp = np.hypot(dp[:, 0], dp[:, 1])
                fast_idx = np.nonzero((sp > 20.0) & (sp < 1200.0))[0]
                if len(fast_idx):
                    v = dp[fast_idx[-1]]
            x0_l.append(q.mean(axis=0))
            v0_l.append(v)
            see_l.append(X[b + steps_rel, i])
            me_l.append(me[b + steps_rel])
            t0_l.append((t_offset_ticks + b) * self.dt)
        if len(x0_l) < 4:
            return None
        return (
            np.asarray(x0_l, dtype=np.float64),
            np.asarray(v0_l, dtype=np.float64),
            np.transpose(np.asarray(see_l, dtype=np.float64), (1, 0, 2)),
            np.transpose(np.asarray(me_l, dtype=np.float64), (1, 0, 2)),
            np.asarray(t0_l, dtype=np.float64),
        )

    def _sample_scenes(
        self,
        X: np.ndarray,
        me: np.ndarray,
        *,
        n_scenes: int = 4,
        horizon_ticks: int = 24,
        stride: int = 2,
        t_offset_ticks: int = 0,
    ) -> list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]]:
        """Sample synchronized full-scene trajectories (all N peers at identical timestamps) for pairwise theories."""
        T, N, _ = X.shape
        h_est = 4 if self.jitter_px > 1.0 else 2
        if T < horizon_ticks + 2 * h_est + 3 or N == 0:
            return []
        jump_thr = max(25.0, min(self.W, self.H) * 0.085)
        far = np.abs(np.diff(X, axis=0)).max(axis=2) > jump_thr
        lo_t = max(h_est, T - 140)
        hi_t = T - horizon_ticks - 1
        if hi_t <= lo_t:
            lo_t = h_est
        if hi_t <= lo_t:
            return []

        k_vec = np.arange(-h_est, h_est + 1, dtype=np.float64) * self.dt
        k_den = max(1e-9, float((k_vec * k_vec).sum()))
        steps_rel = np.arange(stride, horizon_ticks + 1, stride)
        bs = np.linspace(lo_t, hi_t - 1, min(n_scenes, max(1, hi_t - lo_t)), dtype=int)
        scenes: list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]] = []
        for b in bs:
            b_i = int(b)
            x0 = np.empty((N, 2), dtype=np.float64)
            v0 = np.empty((N, 2), dtype=np.float64)
            for i in range(N):
                q = X[b_i - h_est : b_i + h_est + 1, i]
                if far[b_i - h_est : b_i + h_est, i].any():
                    x0[i] = X[b_i, i]
                    v0[i] = (X[b_i, i] - X[b_i - 1, i]) / self.dt
                else:
                    x0[i] = q.mean(axis=0)
                    v0[i] = (k_vec[:, None] * q).sum(axis=0) / k_den
            see = X[b_i + steps_rel]  # (S_steps, N, 2)
            me_seq = np.broadcast_to(me[b_i + steps_rel][:, None, :], see.shape).copy()
            scenes.append((x0, v0, see, me_seq, float((t_offset_ticks + b_i) * self.dt)))
        return scenes

    def _rollout_theory(
        self,
        th: BaseTheory,
        p: np.ndarray,
        x0: np.ndarray,
        v0: np.ndarray,
        me_seq: np.ndarray,
        t0: np.ndarray | float,
        n_steps: int,
        dt_step: float,
        wall_mask: np.ndarray | None = None,
        wall_scale: float = 1.0,
    ) -> np.ndarray:
        M = len(p)
        x = np.broadcast_to(x0[None, :, :], (M, x0.shape[0], 2)).copy()
        v = np.broadcast_to(v0[None, :, :], (M, v0.shape[0], 2)).copy()
        out = np.empty((n_steps, M, x0.shape[0], 2), dtype=np.float64)
        with np.errstate(all="ignore"):
            for j in range(n_steps):
                m_j = me_seq[j][None, :, :] if me_seq.ndim == 3 else np.broadcast_to(me_seq[None, None, :], x.shape)
                tj = t0 + j * dt_step
                x, v = th.step(
                    x, v, m_j, p, self.W, self.H, tj, dt_step,
                    edge_mode=self.edge_mode, restitution=self.restitution,
                    wall_mask=wall_mask, wall_scale=wall_scale,
                )
                out[j] = x
        return np.nan_to_num(out, nan=1e4, posinf=1e4, neginf=-1e4)

    def sit(
        self,
        X: np.ndarray,
        me: np.ndarray,
        *,
        wall_mask: np.ndarray | None = None,
        wall_scale: float = 1.0,
        cem_rounds: int = 1,
        t_total_ticks: int | None = None,
    ) -> None:
        """Update all analytic theories (<0.6 ms) + analytic-warmstarted strided CEM pass (<1.2 ms)."""
        self._sit_count += 1
        X_all = np.asarray(X, dtype=np.float64)
        me_all = np.asarray(me, dtype=np.float64)
        X_rec = X_all[-320:]
        me_rec = me_all[-len(X_rec):]
        t_offset = max(0, (int(t_total_ticks) if t_total_ticks is not None else len(X_all)) - len(X_rec))
        if X_rec.shape[0] < 12 or X_rec.shape[1] == 0:
            return
        self.jitter_px = _estimate_jitter(X_rec)
        self.edge_mode, self.restitution = _detect_entity_edges(X_rec, self.W, self.H)

        jump_thr = max(25.0, min(self.W, self.H) * 0.085)
        recent_far = float((np.abs(np.diff(X_rec[-26:], axis=0)).max(axis=2) > jump_thr).mean())
        if recent_far > 0.22:
            self.regime_shift = True
            self.confident = False
            self.best_err = 99.0
            return

        stride = 3 if X_rec.shape[0] >= 36 else 2
        horizon_ticks = min(24, max(12, (X_rec.shape[0] - 10) // 2))
        horizon_ticks = (horizon_ticks // stride) * stride
        seg = self._sample_segments(X_rec, me_rec, n_seg=10, horizon_ticks=horizon_ticks, stride=stride, t_offset_ticks=t_offset)
        if seg is None:
            self.regime_shift = self._prev_best_err < 16.0
            self.confident = False
            return
        x0, v0, see, me_seq, t0 = seg
        n_steps = see.shape[0]
        dt_step = stride * self.dt
        L = np.array([self.W, self.H], dtype=np.float64)

        p_line = np.array([[1.0, 1.0, 0.0, 0.0]], dtype=np.float64)
        f_line = self._rollout_theory(self.theories[0], p_line, x0, v0, me_seq, t0, n_steps, dt_step, wall_mask, wall_scale)[:, 0]
        dl = np.abs(f_line - see)
        dl = np.minimum(dl, np.abs(L - dl))
        el = float(np.mean(np.sort(np.minimum(np.hypot(dl[..., 0], dl[..., 1]), 70.0).mean(axis=0))[: max(3, int(x0.shape[0] * 0.8))]))
        self.line_err = el if self.line_err > 90.0 else 0.55 * self.line_err + 0.45 * el

        scenes_cache: list[tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]] | None = None
        for idx, th in enumerate(self.theories):
            if th.analytic:
                try:
                    p_fit = th.fit_analytic(X_rec, me_rec, self.W, self.H, self.dt, self.edge_mode, self.restitution)
                except Exception:
                    p_fit = None
                if p_fit is None or not np.isfinite(p_fit).all():
                    # Sparse library gating: silent theories do NOT speak or roll out!
                    self.params[idx] = None
                    self.errors[idx] = np.array([99.0], dtype=np.float64)
                    continue
                try:
                    if th.uses_peers:
                        if scenes_cache is None:
                            scenes_cache = self._sample_scenes(X_rec, me_rec, n_scenes=4, horizon_ticks=horizon_ticks, stride=stride, t_offset_ticks=t_offset)
                        if not scenes_cache:
                            self.params[idx] = None
                            self.errors[idx] = np.array([99.0], dtype=np.float64)
                            continue
                        e_acc = np.zeros(len(p_fit), dtype=np.float64)
                        for sx0, sv0, ssee, sme, st0 in scenes_cache:
                            f = self._rollout_theory(th, p_fit, sx0, sv0, sme, st0, len(ssee), dt_step, wall_mask, wall_scale)
                            d = np.abs(f - ssee[:, None, :, :])
                            d = np.minimum(d, np.abs(L - d))
                            e_sc = np.minimum(np.hypot(d[..., 0], d[..., 1]), 70.0).mean(axis=0)  # (M, N)
                            e_acc += np.median(e_sc, axis=1)
                        e_m = e_acc / float(len(scenes_cache))
                    else:
                        f = self._rollout_theory(th, p_fit, x0, v0, me_seq, t0, n_steps, dt_step, wall_mask, wall_scale)
                        d = np.abs(f - see[:, None, :, :])
                        d = np.minimum(d, np.abs(L - d))
                        e = np.minimum(np.hypot(d[..., 0], d[..., 1]), 70.0).mean(axis=0)
                        k_trim = max(3, int(e.shape[1] * 0.8))
                        e_m = np.sort(e, axis=1)[:, :k_trim].mean(axis=1)
                except Exception:
                    self.params[idx] = None
                    self.errors[idx] = np.array([99.0], dtype=np.float64)
                    continue
                best_j = int(np.argmin(e_m))
                e_val = float(e_m[best_j])
                self.params[idx] = p_fit[best_j : best_j + 1]
                old = float(self.errors[idx][0])
                self.errors[idx][0] = e_val if old > 90.0 else 0.45 * old + 0.55 * e_val
            else:
                lo = np.asarray(th.low, dtype=np.float64)
                hi = np.asarray(th.high, dtype=np.float64)
                p_cur = self.params[idx]
                assert p_cur is not None
                # Inject analytic warmstart candidates (e.g. measured pulse/flip period & phase) before CEM!
                try:
                    p_warm = th.fit_analytic(X_rec, me_rec, self.W, self.H, self.dt, self.edge_mode, self.restitution)
                except Exception:
                    p_warm = None
                if p_warm is not None and len(p_warm) > 0 and p_warm.shape[1] == len(lo) and np.isfinite(p_warm).all():
                    # Align warmstart phase with absolute time offset if needed
                    if isinstance(th, PeriodicGateTheory) and t_offset > 0:
                        pw = p_warm.copy()
                        dt_off = t_offset * self.dt
                        pw[:, 1] = (pw[:, 1] - dt_off / np.maximum(pw[:, 0], 0.12)) % 2.0
                        p_warm = pw
                    nw = min(len(p_warm), max(1, self.M // 3))
                    p_cur = p_cur.copy()
                    p_cur[4 : 4 + nw] = np.clip(p_warm[:nw], lo, hi)
                    self.errors[idx][4 : 4 + nw] = 99.0
                for _ in range(max(1, int(cem_rounds))):
                    try:
                        f = self._rollout_theory(th, p_cur, x0, v0, me_seq, t0, n_steps, dt_step, wall_mask, wall_scale)
                    except Exception:
                        self.errors[idx] = np.full(self.M, 999.0)
                        break
                    d = np.abs(f - see[:, None, :, :])
                    d = np.minimum(d, np.abs(L - d))
                    e = np.minimum(np.hypot(d[..., 0], d[..., 1]), 70.0).mean(axis=0)
                    k_trim = max(3, int(e.shape[1] * 0.8))
                    e_m = np.sort(e, axis=1)[:, :k_trim].mean(axis=1)
                    old_e = self.errors[idx]
                    blended = np.where(old_e > 90.0, e_m, 0.45 * old_e + 0.55 * e_m)
                    best_idx = np.argsort(blended)[:6]
                    elite = p_cur[best_idx]
                    sd = elite.std(axis=0) + (hi - lo) * 0.02
                    p_new = elite[self.rng.integers(len(elite), size=self.M)] + self.rng.normal(0.0, 1.0, (self.M, len(lo))) * sd * 0.75
                    p_new[:4] = elite[:4]
                    p_new[-5:] = self.rng.uniform(lo, hi, (5, len(lo)))
                    p_cur = np.clip(p_new, lo, hi)
                    e_new = np.full(self.M, float(blended[best_idx].mean()) + 3.0)
                    e_new[:4] = blended[best_idx[:4]]
                    self.params[idx] = p_cur
                    self.errors[idx] = e_new

        mins = [float(e.min()) for e in self.errors]
        b_i = int(np.argmin(mins))
        new_best = mins[b_i]
        self.regime_shift = (self._prev_best_err < 16.0) and (new_best > max(22.0, self._prev_best_err * 2.1))
        if self.regime_shift:
            for idx, th in enumerate(self.theories):
                if not th.analytic:
                    lo, hi = np.asarray(th.low, float), np.asarray(th.high, float)
                    self.params[idx] = self.rng.uniform(lo, hi, (self.M, len(lo)))
                    self.errors[idx] = np.full(self.M, 99.0)
        self._prev_best_err = new_best if self._prev_best_err > 90.0 else 0.7 * self._prev_best_err + 0.3 * new_best
        self.best_err = new_best
        self.best_name = self.theories[b_i].name
        self.confident = (new_best < 18.0) and (not self.regime_shift)
        if self._lang_seat is not None and len(X_rec) >= 135:
            def _eval_shadow_2s(X_s: np.ndarray, P_s: np.ndarray, t0_s: int, cs_list: list[int]) -> float:
                es = []
                for c in cs_list:
                    pc = P_s[c + 3 : c + 46 : 3][:15][:, None, :]
                    fl, ww, _, _ = self.predict_coupled(X_s[max(0, c - 23) : c + 1], pc, (t0_s + c) * self.dt, horizon_steps=15, step_mult=3, top_k=1, allow_language_seat=False)
                    pred_c = fl[int(np.argmax(ww))][-1, 0]
                    dc = np.abs(pred_c - X_s[c + 45])
                    dc = np.minimum(dc, np.abs(L - dc))
                    es.append(float(np.minimum(np.hypot(dc[:, 0], dc[:, 1]), 150.0).mean()))
                return float(np.mean(es)) if es else 999.0

            bnds = (10.0, 10.0, self.W - 10.0, self.H - 10.0)
            self._lang_seat.trigger_async(
                X_all, me_all, int(t_total_ticks) if t_total_ticks is not None else len(X_all),
                self.edge_mode, self.restitution, bnds, shadow_eval_fn=_eval_shadow_2s,
            )

    def _rollout_theory_mirror(
        self,
        th: BaseTheory,
        p_row: np.ndarray,
        x0: np.ndarray,
        v0: np.ndarray,
        ship_path_hb: np.ndarray,
        t0: float,
        dt_step: float,
        wall_mask: np.ndarray | None = None,
        wall_scale: float = 1.0,
    ) -> np.ndarray:
        """The Mirror: roll out one coupled reactive future PER candidate plan `b in 0..B-1` in parallel.

        Reuses the vectorized particle axis (`M = B`) with zero parameter duplication so actor-reactive
        theories answer "what will happen IF I follow plan b?" in ~1-2 ms.
        """
        n_steps, B, _ = ship_path_hb.shape
        N = x0.shape[0]
        p_b = np.broadcast_to(p_row, (B, p_row.shape[1]))
        x = np.broadcast_to(x0[None, :, :], (B, N, 2)).copy()
        v = np.broadcast_to(v0[None, :, :], (B, N, 2)).copy()
        out = np.empty((n_steps, B, N, 2), dtype=np.float64)
        with np.errstate(all="ignore"):
            for j in range(n_steps):
                m_j = np.broadcast_to(ship_path_hb[j][:, None, :], (B, N, 2))
                x, v = th.step(
                    x, v, m_j, p_b, self.W, self.H, t0 + j * dt_step, dt_step,
                    edge_mode=self.edge_mode, restitution=self.restitution,
                    wall_mask=wall_mask, wall_scale=wall_scale,
                )
                out[j] = x
        return np.nan_to_num(out, nan=1e4, posinf=1e4, neginf=-1e4)

    def _prepare_predict_state(
        self,
        X: np.ndarray,
        top_k: int,
    ) -> tuple[np.ndarray, np.ndarray, list[tuple[float, int, int]]]:
        x_now, v_now = _estimate_state_vel(X, self.dt, self.W, self.H, jitter_px=self.jitter_px)
        if X.shape[0] >= 20:
            sp_now = np.hypot(v_now[:, 0], v_now[:, 1])
            for i in range(X.shape[1]):
                if sp_now[i] < 12.0:
                    dp = np.diff(X[-20:, i], axis=0) / self.dt
                    sp = np.hypot(dp[:, 0], dp[:, 1])
                    ok = np.nonzero((sp > 20.0) & (sp < 1200.0))[0]
                    if len(ok):
                        v_now[i] = dp[ok[-1]]
        cands: list[tuple[float, int, int]] = []
        for i, (_, errs) in enumerate(zip(self.theories, self.errors)):
            if self.params[i] is None:
                continue
            j = int(np.argmin(errs))
            cands.append((float(errs[j]), i, j))
        cands.sort(key=lambda c: c[0])
        if not cands:
            return x_now, v_now, []
        low_e = cands[0][0]
        picked = [c for c in cands[:top_k] if (c[0] - low_e) < 6.0 or len(cands) == 1]
        if not picked:
            picked = [cands[0]]
        return x_now, v_now, picked

    @staticmethod
    def _normalize_ship_path(ship_path: np.ndarray, horizon_steps: int) -> np.ndarray:
        """Normalize `ship_path` from either `(H, B, 2)` or `(B, H, 2)` to `(H, B, 2)`."""
        sp = np.asarray(ship_path, dtype=np.float64)
        if sp.ndim != 3 or sp.shape[2] != 2:
            raise ValueError(f"ship_path must have shape (H, B, 2) or (B, H, 2), got {sp.shape}")
        if sp.shape[0] == horizon_steps:
            return sp
        if sp.shape[1] == horizon_steps:
            return np.transpose(sp, (1, 0, 2))
        raise ValueError(f"ship_path shape {sp.shape} does not match horizon_steps={horizon_steps}")

    def predict_coupled(
        self,
        X: np.ndarray,
        ship_path: np.ndarray,
        t_now: float,
        *,
        horizon_steps: int | None = None,
        step_mult: int = 3,
        top_k: int = 2,
        wall_mask: np.ndarray | None = None,
        wall_scale: float = 1.0,
        allow_language_seat: bool = True,
    ) -> tuple[list[np.ndarray], np.ndarray, list[str], list[bool]]:
        """Zero-copy Mirror rollout for planner inner loops.

        Returns `(futures_list, weights, names, coupled_flags)` where each entry is:
        - `(H, B, N, 2)` (`coupled=True`) when the theory reacts to the ship (`th.uses_actor`),
        - `(H, 1, N, 2)` (`coupled=False`) when non-reactive (broadcasts cleanly against `(H, B, 1)` at zero cost!).
        """
        sp_raw = np.asarray(ship_path, dtype=np.float64)
        h_s = int(horizon_steps) if horizon_steps is not None else int(sp_raw.shape[0])
        sp_hb = self._normalize_ship_path(sp_raw, h_s)
        if allow_language_seat and self._lang_seat is not None:
            l_res = self._lang_seat.predict_mirror(X, sp_hb, t_now, h_s, step_mult=step_mult)
            if l_res is not None:
                f_l, nm_l, c_l = l_res
                return [f_l], np.array([1.0], dtype=np.float64), [nm_l], [c_l]
        me_now = sp_hb[0, 0]
        x_now, v_now, picked = self._prepare_predict_state(X, top_k=top_k)
        dt_s = step_mult * self.dt
        if not picked:
            f0 = self._rollout_theory(self.theories[0], np.array([[1.0, 1.0, 0.0, 0.0]]), x_now, v_now, me_now, t_now, h_s, dt_s, wall_mask, wall_scale)
            return [f0], np.array([1.0]), ["straight_line"], [False]

        low_e = picked[0][0]
        futures, weights, names, coupled = [], [], [], []
        for err_val, ti, pi in picked:
            th = self.theories[ti]
            p_slot = self.params[ti]
            if p_slot is None:
                continue
            p_row = p_slot[pi : pi + 1]
            if th.uses_actor:
                f_b = self._rollout_theory_mirror(th, p_row, x_now, v_now, sp_hb, t_now, dt_s, wall_mask, wall_scale)
                futures.append(f_b)
                coupled.append(True)
            else:
                f_1 = self._rollout_theory(th, p_row, x_now, v_now, me_now, t_now, h_s, dt_s, wall_mask, wall_scale)
                futures.append(f_1)  # (H, 1, N, 2)
                coupled.append(False)
            weights.append(math.exp(-(err_val - low_e) / 2.5))
            names.append(th.name)
        w = np.asarray(weights, dtype=np.float64)
        w /= max(1e-9, float(w.sum()))
        return futures, w, names, coupled

    def predict(
        self,
        X: np.ndarray,
        me_now: np.ndarray,
        t_now: float,
        *,
        horizon_steps: int = 20,
        step_mult: int = 3,
        top_k: int = 3,
        wall_mask: np.ndarray | None = None,
        wall_scale: float = 1.0,
        ship_path: np.ndarray | None = None,
    ) -> tuple[np.ndarray, np.ndarray, list[str]]:
        """Return top-K weighted future trajectories.

        - When `ship_path is None` (open-loop): returns `(F (K, H, N, 2), weights (K,), names)`.
        - When `ship_path` is provided as `(H, B, 2)` or `(B, H, 2)` (The Mirror): rolls out
          plan-coupled reactive futures for `uses_actor` theories and returns `(F (K, H, B, N, 2), weights, names)`.
        """
        if ship_path is not None:
            sp_hb = self._normalize_ship_path(ship_path, horizon_steps)
            B = sp_hb.shape[1]
            f_list, w, names, _ = self.predict_coupled(
                X, sp_hb, t_now, horizon_steps=horizon_steps, step_mult=step_mult,
                top_k=top_k, wall_mask=wall_mask, wall_scale=wall_scale,
            )
            stacked = np.stack(
                [np.broadcast_to(f, (horizon_steps, B, f.shape[2], 2)) for f in f_list],
                axis=0,
            )
            return stacked, w, names

        x_now, v_now, picked = self._prepare_predict_state(X, top_k=top_k)
        dt_s = step_mult * self.dt
        if not picked:
            f0 = self._rollout_theory(self.theories[0], np.array([[1.0, 1.0, 0.0, 0.0]]), x_now, v_now, me_now, t_now, horizon_steps, dt_s, wall_mask, wall_scale)[:, 0]
            return f0[None], np.array([1.0]), ["straight_line"]

        low_e = picked[0][0]
        futures, weights, names = [], [], []
        for err_val, ti, pi in picked:
            th = self.theories[ti]
            p_slot = self.params[ti]
            if p_slot is None:
                continue
            p_row = p_slot[pi : pi + 1]
            f = self._rollout_theory(th, p_row, x_now, v_now, me_now, t_now, horizon_steps, dt_s, wall_mask, wall_scale)[:, 0]
            futures.append(f)
            weights.append(math.exp(-(err_val - low_e) / 2.5))
            names.append(th.name)
        w = np.asarray(weights, dtype=np.float64)
        w /= max(1e-9, float(w.sum()))
        return np.asarray(futures, dtype=np.float64), w, names

    def scoreboard(self) -> list[dict[str, Any]]:
        """Return theories sorted by validation prediction error."""
        rows = []
        for i, th in enumerate(self.theories):
            e = float(self.errors[i].min()) if len(self.errors[i]) else 99.0
            rows.append({"name": th.name, "err_px": round(e, 2), "analytic": bool(th.analytic)})
        rows.sort(key=lambda r: r["err_px"])
        return rows

    def format_tracks_for_llm(
        self,
        X: np.ndarray,
        me: np.ndarray,
        *,
        stride: int = 4,
        max_rows: int = 32,
        max_entities: int = 4,
    ) -> str:
        """Export compact text trajectory table + failed theory errors for System-2 law discovery.

        Empirically, feeding exact numerical `(t, actor, entities)` tracks as text lets frontier
        models identify unknown hidden dynamical laws and exact parameters far better than images.
        """
        X_arr = np.asarray(X, dtype=np.float64)
        me_arr = np.asarray(me, dtype=np.float64)
        T = min(len(X_arr), len(me_arr))
        if T == 0:
            return "NO TRACKS AVAILABLE"
        st = max(1, int(stride))
        idxs = list(range(max(0, T - st * max_rows), T, st))[-max_rows:]
        n_ent = min(max_entities, X_arr.shape[1]) if X_arr.ndim == 3 else 0
        sb = ", ".join(f"{r['name']}={r['err_px']}px" for r in self.scoreboard()[:5])
        lines = [
            f"SHADOW PARLIAMENT DIAGNOSTIC (W={self.W:.0f}, H={self.H:.0f}, dt={self.dt:.4f}s, edges={self.edge_mode}, "
            f"best={self.best_name}:{self.best_err:.1f}px, confident={self.confident}, regime_shift={self.regime_shift})",
            f"THEORY ERRORS: {sb}",
            "RECENT TRACKS (t_s | actor=(x,y) | entities=(x,y)...):",
        ]
        for k in idxs:
            ax, ay = me_arr[k, 0], me_arr[k, 1]
            ents = " ".join(f"e{j}=({X_arr[k, j, 0]:.1f},{X_arr[k, j, 1]:.1f})" for j in range(n_ent))
            lines.append(f"  t={k * self.dt:5.2f} | me=({ax:.1f},{ay:.1f}) | {ents}")
        return "\n".join(lines)


# ---- Component 3: Risk-Averse Multi-Theory Millisecond MPC (`ShadowMPC`) -------------------------

class ShadowMPC:
    """Unified real-time World Model + Action-ID + Risk-Averse CVaR MPC controller (<5 ms/tick)."""

    def __init__(
        self,
        width: float,
        height: float,
        *,
        dt: float = 1.0 / 60.0,
        seed: int = 0,
        risk_aversion: float = 0.35,
        extra_theories: list[BaseTheory] | None = None,
        theories_file: str | Path | None = None,
    ) -> None:
        self.W = float(width)
        self.H = float(height)
        self.dt = float(dt)
        self.risk_aversion = float(np.clip(risk_aversion, 0.0, 1.0))
        self.seed = int(seed)
        self._extra_theories: list[BaseTheory] = list(extra_theories or [])
        if theories_file is not None:
            try:
                from theory_evolution import TheoryEvolutionStore
                self._extra_theories.extend(TheoryEvolutionStore(theories_file).load_promoted_theories())
            except Exception:
                pass
        self.actor_pos_hist: list[np.ndarray] = []
        self.actor_act_hist: list[np.ndarray] = []
        self.group_hist: dict[str, list[np.ndarray]] = {}
        self._var_mode: dict[str, bool] = {}
        self._var_tracks: dict[str, dict[int, list[tuple[int, float, float]]]] = {}
        self._var_next_id: dict[str, int] = {}
        self.parliaments: dict[str, ShadowParliament] = {}
        self.control_law = ControlLaw(width=width, height=height, dt=dt)
        self.tick = 0
        self._wall_clearance: np.ndarray | None = None
        self._wall_hash: int = 0

        dirs_9 = [(a, b) for a in (-1.0, 0.0, 1.0) for b in (-1.0, 0.0, 1.0)]
        plans = []
        for k1 in dirs_9:
            for k2 in ((0.0, 0.0), k1, (-k1[0], k1[1]), (k1[0], -k1[1]), (-k1[1], k1[0])):
                seq = np.zeros((12, 3), dtype=np.float64)
                seq[:4, 0], seq[:4, 1] = k1
                seq[4:, 0], seq[4:, 1] = k2
                plans.append(seq)
        self._plans_2d = np.transpose(np.asarray(plans, dtype=np.float64), (1, 0, 2))

        imp_plans = []
        for t1 in (-1, 0, 1, 2, 3, 5, 7):
            for t2 in (-1, 4, 7, 10, 13):
                if t2 != -1 and (t1 == -1 or t2 <= t1 + 1):
                    continue
                seq = np.zeros((16, 3), dtype=np.float64)
                if t1 >= 0:
                    seq[t1, 2] = 1.0
                if t2 >= 0:
                    seq[t2, 2] = 1.0
                imp_plans.append(seq)
        self._plans_impulse = np.transpose(np.asarray(imp_plans, dtype=np.float64), (1, 0, 2))

    def add_theory(self, th: BaseTheory) -> None:
        """Hot-plug a newly evolved transfer-verified theory into all current and future Parliaments."""
        self._extra_theories.append(th)
        for parl in self.parliaments.values():
            parl.add_theory(th)

    def _get_clearance(self, wall_mask: np.ndarray | None) -> np.ndarray | None:
        if wall_mask is None or wall_mask.size == 0:
            return None
        h_val = hash((wall_mask.shape, int(wall_mask.sum()), int(wall_mask[::4, ::4].sum())))
        if h_val != self._wall_hash or self._wall_clearance is None:
            self._wall_clearance = compute_clearance_field(wall_mask)
            self._wall_hash = h_val
        return self._wall_clearance

    def observe(
        self,
        actor_pos: np.ndarray,
        last_action: tuple[float, float, float] | tuple[float, float],
        groups: dict[str, np.ndarray],
        *,
        wall_mask: np.ndarray | None = None,
        wall_scale: float = 1.0,
    ) -> None:
        """Record one live frame and update ActionID + Parliament incrementally (<2 ms amortized)."""
        self.tick += 1
        self.actor_pos_hist.append(np.asarray(actor_pos, dtype=np.float64).reshape(2))
        if len(last_action) == 2:
            a3 = np.array([float(last_action[0]), float(last_action[1]), 0.0], dtype=np.float64)
        else:
            a3 = np.array([float(last_action[0]), float(last_action[1]), float(last_action[2])], dtype=np.float64)
        self.actor_act_hist.append(a3)
        if len(self.actor_pos_hist) > 360:
            self.actor_pos_hist = self.actor_pos_hist[-360:]
            self.actor_act_hist = self.actor_act_hist[-360:]

        for gname, pts in groups.items():
            arr = np.asarray(pts, dtype=np.float64).reshape(-1, 2) if len(pts) else np.zeros((0, 2), dtype=np.float64)
            if gname not in self.group_hist:
                self.group_hist[gname] = []
                self._var_mode[gname] = False
                self._var_tracks[gname] = {}
                self._var_next_id[gname] = 1
                self.parliaments[gname] = ShadowParliament(
                    self.W, self.H, dt=self.dt, seed=self.seed + len(self.parliaments),
                    extra_theories=list(self._extra_theories) if self._extra_theories else None,
                )
            # Detect variable-count spawning/despawning groups without discarding track history!
            if (not self._var_mode[gname]) and self.group_hist[gname] and self.group_hist[gname][-1].shape != arr.shape:
                self._var_mode[gname] = True
                # Seed variable-mode tracks from existing fixed history
                hist_prev = self.group_hist[gname]
                n_prev = hist_prev[-1].shape[0] if hist_prev else 0
                base_t = self.tick - len(hist_prev)
                for j in range(n_prev):
                    tid = self._var_next_id[gname]
                    self._var_next_id[gname] += 1
                    self._var_tracks[gname][tid] = [(base_t + ti, float(hist_prev[ti][j, 0]), float(hist_prev[ti][j, 1])) for ti in range(len(hist_prev))]
            if self._var_mode[gname]:
                tr_map = self._var_tracks[gname]
                active_ids = [tid for tid, seq in tr_map.items() if seq and (self.tick - seq[-1][0]) <= 3]
                used_pts: set[int] = set()
                matched_tids: set[int] = set()
                # Greedy nearest-neighbor matching across spawns/despawns
                pairs: list[tuple[float, int, int]] = []
                for tid in active_ids:
                    _, px, py = tr_map[tid][-1]
                    for pi in range(arr.shape[0]):
                        d = float(math.hypot(float(arr[pi, 0]) - px, float(arr[pi, 1]) - py))
                        if d <= 95.0:
                            pairs.append((d, tid, pi))
                pairs.sort(key=lambda z: z[0])
                for _, tid, pi in pairs:
                    if tid in matched_tids or pi in used_pts:
                        continue
                    matched_tids.add(tid)
                    used_pts.add(pi)
                    tr_map[tid].append((self.tick, float(arr[pi, 0]), float(arr[pi, 1])))
                    if len(tr_map[tid]) > 120:
                        tr_map[tid] = tr_map[tid][-120:]
                for pi in range(arr.shape[0]):
                    if pi not in used_pts:
                        tid = self._var_next_id[gname]
                        self._var_next_id[gname] += 1
                        tr_map[tid] = [(self.tick, float(arr[pi, 0]), float(arr[pi, 1]))]
                # Prune long-dead tracks
                stale = [tid for tid, seq in tr_map.items() if not seq or (self.tick - seq[-1][0]) > 40]
                for tid in stale:
                    del tr_map[tid]
                # Build compact current dense window of tracks active RIGHT NOW (at least 2 recent ticks)
                live_now = [tid for tid, seq in tr_map.items() if seq and seq[-1][0] == self.tick]
                if live_now:
                    # Assemble a dense (L, M, 2) window over the last up to 24 ticks, edge-padding brand-new spawns
                    # so spawning one new object never blinds MPC to existing tracked hazards!
                    max_len = max(len(tr_map[tid]) for tid in live_now)
                    win_L = max(2, min(24, max_len))
                    M_arr = np.zeros((win_L, len(live_now), 2), dtype=np.float64)
                    for j, tid in enumerate(live_now):
                        seg = tr_map[tid][-win_L:]
                        pad_n = win_L - len(seg)
                        sx0, sy0 = seg[0][1], seg[0][2]
                        for ti in range(pad_n):
                            M_arr[ti, j, 0] = sx0
                            M_arr[ti, j, 1] = sy0
                        for oi, (_, sx, sy) in enumerate(seg):
                            M_arr[pad_n + oi, j, 0] = sx
                            M_arr[pad_n + oi, j, 1] = sy
                    self.group_hist[gname] = [M_arr[ti] for ti in range(win_L)]
                else:
                    self.group_hist[gname] = []
            else:
                self.group_hist[gname].append(arr)
                if len(self.group_hist[gname]) > 360:
                    self.group_hist[gname] = self.group_hist[gname][-360:]

        if self.tick in (12, 24, 40) or (self.tick > 40 and self.tick % 45 == 0):
            P_arr = np.asarray(self.actor_pos_hist, dtype=np.float64)
            A_arr = np.asarray(self.actor_act_hist[1:] + [self.actor_act_hist[-1]], dtype=np.float64)
            self.control_law = ActionID.fit(P_arr, A_arr, width=self.W, height=self.H, dt=self.dt)

        gnames = []
        for g in self.parliaments:
            if self._var_mode.get(g):
                if any(len(seq) >= 16 for seq in self._var_tracks.get(g, {}).values()):
                    gnames.append(g)
            elif len(self.group_hist[g]) >= 14:
                gnames.append(g)
        if gnames and (self.tick in (14, 18, 24, 38) or (self.tick > 38 and self.tick % 30 == 0)):
            target_gs = gnames if self.tick <= 38 else [gnames[(self.tick // 30) % len(gnames)]]
            me_arr = np.asarray(self.actor_pos_hist, dtype=np.float64)
            for gn in target_gs:
                if self._var_mode.get(gn):
                    long_tids = [tid for tid, seq in self._var_tracks[gn].items() if len(seq) >= 16]
                    if not long_tids:
                        continue
                    # Pick the longest mutually overlapping recent tracks (up to 8) for Parliament fitting
                    long_tids.sort(key=lambda tid: (self._var_tracks[gn][tid][-1][0], len(self._var_tracks[gn][tid])), reverse=True)
                    chosen = long_tids[:8]
                    t_end_max = self._var_tracks[gn][chosen[0]][-1][0]
                    same_end = [tid for tid in chosen if self._var_tracks[gn][tid][-1][0] == t_end_max]
                    L_fit = min(48, min(len(self._var_tracks[gn][tid]) for tid in same_end))
                    if L_fit < 16:
                        continue
                    X_arr = np.zeros((L_fit, len(same_end), 2), dtype=np.float64)
                    for j, tid in enumerate(same_end):
                        seg = self._var_tracks[gn][tid][-L_fit:]
                        for ti, (_, sx, sy) in enumerate(seg):
                            X_arr[ti, j, 0] = sx
                            X_arr[ti, j, 1] = sy
                    me_end_idx = max(L_fit, len(me_arr) - (self.tick - t_end_max))
                    me_slice = me_arr[max(0, me_end_idx - L_fit) : me_end_idx]
                    if len(me_slice) < L_fit:
                        continue
                else:
                    X_arr = np.asarray(self.group_hist[gn], dtype=np.float64)
                    me_slice = me_arr[-len(X_arr):]
                self.parliaments[gn].sit(
                    X_arr, me_slice,
                    wall_mask=wall_mask, wall_scale=wall_scale,
                    cem_rounds=2 if self.tick <= 24 else 1,
                    t_total_ticks=self.tick,
                )

    def surprise_report(self, *, group: str | None = None, stride: int = 4, max_rows: int = 32) -> dict[str, Any]:
        """Return uncertainty/regime-shift status + compact numerical text tracks for System-2 law discovery."""
        gnames = [group] if (group and group in self.parliaments) else list(self.parliaments.keys())
        surprised = False
        worst_err = 0.0
        digests: list[str] = []
        me_arr = np.asarray(self.actor_pos_hist, dtype=np.float64)
        for gn in gnames:
            parl = self.parliaments[gn]
            if parl.regime_shift or (self.tick >= 24 and not parl.confident):
                surprised = True
            worst_err = max(worst_err, float(parl.best_err))
            if self.group_hist.get(gn) and len(me_arr) >= 2:
                X_arr = np.asarray(self.group_hist[gn], dtype=np.float64)
                digests.append(f"[group={gn}]\n" + parl.format_tracks_for_llm(X_arr, me_arr[-len(X_arr):], stride=stride, max_rows=max_rows))
        return {
            "surprised": surprised,
            "worst_err_px": round(worst_err, 2),
            "control_kind": self.control_law.kind,
            "control_err_px": round(self.control_law.fit_err_px, 2),
            "tracks_text": "\n\n".join(digests),
        }

    def plan(
        self,
        *,
        hazard_group: str | None = "hazards",
        target_group: str | None = "targets",
        goal_point: tuple[float, float] | None = None,
        hazard_radius: float = 24.0,
        target_radius: float = 22.0,
        wall_mask: np.ndarray | None = None,
        wall_scale: float = 1.0,
        wall_penalty: float = 18.0,
        step_mult: int = 3,
    ) -> tuple[tuple[float, float, float], dict[str, Any]]:
        """Risk-Averse CVaR MPC: picks the optimal immediate action `(kx, ky, fire)` in <2.5 ms."""
        t0 = time.perf_counter()
        P_arr = np.asarray(self.actor_pos_hist[-12:], dtype=np.float64)
        pos_now = P_arr[-1]
        if len(P_arr) >= 2:
            if self.control_law.kind == "impulse_gravity":
                vel_now = (P_arr[-1] - P_arr[-2]) / self.dt
            else:
                win = min(len(P_arr), 5 if self.control_law.drag[0] > 0.35 else 2)
                vel_now = (P_arr[-1] - P_arr[-win]) / max(self.dt, (win - 1) * self.dt)
                if self.control_law.drag[0] <= 0.35:
                    vel_now = np.zeros(2, dtype=np.float64)
        else:
            vel_now = np.zeros(2, dtype=np.float64)

        plans = self._plans_impulse if self.control_law.kind == "impulse_gravity" else self._plans_2d
        H_steps, B, _ = plans.shape
        M_traj, M_wall_hits = ActionID.rollout_batch(
            self.control_law, pos_now, vel_now, plans,
            step_mult=step_mult, wall_mask=wall_mask, wall_scale=wall_scale,
        )
        discount = 1.0 - (np.arange(H_steps, dtype=np.float64) / (2.0 * H_steps))

        base_val = np.zeros(B, dtype=np.float64)
        if wall_mask is not None and wall_mask.size > 0:
            wall_first = (M_wall_hits * discount[:, None]).max(axis=0)
            base_val -= wall_penalty * wall_first
            clr = self._get_clearance(wall_mask)
            if clr is not None:
                gh, gw = clr.shape
                gx = np.clip((M_traj[..., 0] * wall_scale).astype(np.int32), 0, gw - 1)
                gy = np.clip((M_traj[..., 1] * wall_scale).astype(np.int32), 0, gh - 1)
                c_vals = clr[gy, gx] / max(1e-6, wall_scale)
                base_val += 0.04 * np.minimum(c_vals, 36.0).mean(axis=0)
                base_val -= 0.35 * np.maximum(0.0, 14.0 - c_vals).max(axis=0)

        if goal_point is not None:
            gp = np.asarray(goal_point, dtype=np.float64)
            dist_g = np.hypot(M_traj[..., 0] - gp[0], M_traj[..., 1] - gp[1])
            base_val -= 0.015 * dist_g.min(axis=0) + 0.008 * dist_g[-1]

        info_theories: dict[str, Any] = {}
        total_val = base_val.copy()

        if hazard_group and hazard_group in self.group_hist and len(self.group_hist[hazard_group]) >= 2:
            X_h = np.asarray(self.group_hist[hazard_group][-24:], dtype=np.float64)
            parl_h = self.parliaments[hazard_group]
            F_h, W_h, N_h, C_h = parl_h.predict_coupled(
                X_h, M_traj, self.tick * self.dt,
                horizon_steps=H_steps, step_mult=step_mult, top_k=2,
                wall_mask=None, wall_scale=wall_scale,
            )
            info_theories[hazard_group] = {"top": N_h[0], "err": round(parl_h.best_err, 2), "confident": parl_h.confident, "regime_shift": parl_h.regime_shift, "mirror": bool(any(C_h))}
            K = len(F_h)
            haz_scores = np.zeros((K, B), dtype=np.float64)
            for k in range(K):
                G = F_h[k]  # (H, B, N, 2) if reactive (Mirror) else (H, 1, N, 2)
                D = np.hypot(M_traj[:, :, None, 0] - G[:, :, :, 0], M_traj[:, :, None, 1] - G[:, :, :, 1])
                touch = (D < hazard_radius) * discount[:, None, None]
                pen = 12.0 * touch.max(axis=0).sum(axis=1) + 0.12 * np.maximum(0.0, (hazard_radius + 14.0) - D).max(axis=(0, 2))
                haz_scores[k] = -pen
            exp_h = (W_h[:, None] * haz_scores).sum(axis=0)
            worst_h = haz_scores.min(axis=0)
            ra = min(0.8, self.risk_aversion + (0.25 if not parl_h.confident else 0.0))
            total_val += (1.0 - ra) * exp_h + ra * worst_h

        if target_group and target_group in self.group_hist and len(self.group_hist[target_group]) >= 2:
            X_t = np.asarray(self.group_hist[target_group][-24:], dtype=np.float64)
            parl_t = self.parliaments[target_group]
            F_t, W_t, N_t, C_t = parl_t.predict_coupled(
                X_t, M_traj, self.tick * self.dt,
                horizon_steps=H_steps, step_mult=step_mult, top_k=1,
                wall_mask=None, wall_scale=wall_scale,
            )
            info_theories[target_group] = {"top": N_t[0], "err": round(parl_t.best_err, 2), "confident": parl_t.confident, "mirror": bool(any(C_t))}
            tgt_scores = np.zeros((len(F_t), B), dtype=np.float64)
            for k in range(len(F_t)):
                G = F_t[k]  # (H, B, N, 2) if reactive (Mirror) else (H, 1, N, 2)
                D = np.hypot(M_traj[:, :, None, 0] - G[:, :, :, 0], M_traj[:, :, None, 1] - G[:, :, :, 1])
                catch = (D < target_radius) * discount[:, None, None]
                tgt_scores[k] = 4.0 * catch.max(axis=0).sum(axis=1) - 0.006 * D.min(axis=(0, 2))
            total_val += (W_t[:, None] * tgt_scores).sum(axis=0)

        best_b = int(np.argmax(total_val))
        act0 = plans[0, best_b]
        ms = (time.perf_counter() - t0) * 1000.0
        return (float(act0[0]), float(act0[1]), float(act0[2])), {
            "ms": round(ms, 2),
            "control_kind": self.control_law.kind,
            "control_confident": self.control_law.confident,
            "theories": info_theories,
        }
