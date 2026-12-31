"""Language of Laws (`lang_seat.py`): Online Symbolic Physics Discovery Seat for ShadowParliament.

Ported and vectorized from Opus Main's blind-verified Language of Laws (passed blind on 12 unread
laws at 3.9 SE: 37.8 -> 34.3 px after 0.75 s when speaking only if >= 2 px better over the last 2 s).

Zero hardcoded laws, zero LLMs, zero benchmark strings: builds a concise physical sentence directly
from live tracks `(X, me)` out of universal building blocks (directions, drag, speed-squared drag,
swirl/shear, actor-relative vectors & velocities, peer-to-peer forces, spatial/distance/speed
thresholds, sine/square periodic waves, and periodic velocity knocks `v -> M v + c`), and supports
full plan-coupled Mirror rollouts (`Law.go_mirror(x, v, ship_path, ...)`).
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Any

import numpy as np


def _unit(d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    n = np.sqrt((d * d).sum(axis=-1, keepdims=True)) + 1e-6
    return d / n, n[..., 0]


_VEC_NAMES = [
    "right", "down", "along its way", "across its way", "drag", "turn with speed",
    "drag of speed squared", "from the middle, sideways", "from the middle, up and down",
    "swirl round the middle", "shear x by y", "shear y by x", "to the ship",
    "to the ship, by distance", "to the ship, by nearness", "round the ship",
    "with the ship's speed", "to the way of the ship",
    "to the others", "to the nearest", "by nearness of the nearest", "with the others",
]

_ACTOR_VEC_IDS = frozenset({12, 13, 14, 15, 16, 17})
_PEER_VEC_IDS = frozenset({18, 19, 20, 21})

_FIRST_ORDER_SKIP = frozenset({
    "drag", "turn with speed", "drag of speed squared", "along its way",
    "across its way", "to the way of the ship", "with the others",
})


def _guard_names() -> list[str]:
    names = [""]
    for z in (100, 133, 160, 200, 240, 267, 300):
        names.extend([f"x<{z}", f"x>{z}"])
    for z in (75, 100, 125, 150, 175, 200, 225):
        names.extend([f"y<{z}", f"y>{z}"])
    for z in (60, 80, 100, 120, 150, 190):
        names.extend([f"near the ship {z}", f"far from the ship {z}"])
    for z in (40, 60, 80, 110):
        names.append(f"near another {z}")
    for z in (80, 120, 160, 200):
        names.extend([f"slower than {z}", f"faster than {z}"])
    names.extend([
        "ship moves", "ship stands", "flies at the ship", "flies away",
        "left of the ship", "right of the ship", "above the ship", "below the ship",
    ])
    return names


_GUARD_NAMES = _guard_names()
_ACTOR_GUARD_IDS = frozenset(
    i for i, nm in enumerate(_GUARD_NAMES) if "ship" in nm or "flies" in nm
)
_PEER_GUARD_IDS = frozenset(
    i for i, nm in enumerate(_GUARD_NAMES) if "another" in nm
)


def _eval_vec_batch(
    k: int,
    x: np.ndarray,
    v: np.ndarray,
    ship: np.ndarray,
    sv: np.ndarray,
    L: np.ndarray,
) -> np.ndarray:
    """Evaluate a single physics vector word `k` on batched state `x, v, ship, sv` of shape `(B, N, 2)`."""
    B, N, _ = x.shape
    if k == 0:
        out = np.zeros_like(x)
        out[..., 0] = 1.0
        return out
    if k == 1:
        out = np.zeros_like(x)
        out[..., 1] = 1.0
        return out
    if k == 2:
        tv, _ = _unit(v)
        return tv
    if k == 3:
        tv, _ = _unit(v)
        return np.stack([-tv[..., 1], tv[..., 0]], axis=-1)
    if k == 4:
        return v / 100.0
    if k == 5:
        return np.stack([-v[..., 1], v[..., 0]], axis=-1) / 100.0
    if k == 6:
        _, sp = _unit(v)
        return v * sp[..., None] / 20000.0
    if k in (7, 8, 9, 10, 11):
        q = (x - 0.5 * L[None, None, :]) / 100.0
        if k == 7:
            return np.stack([q[..., 0], np.zeros_like(q[..., 0])], axis=-1)
        if k == 8:
            return np.stack([np.zeros_like(q[..., 1]), q[..., 1]], axis=-1)
        if k == 9:
            return np.stack([-q[..., 1], q[..., 0]], axis=-1)
        if k == 10:
            return np.stack([q[..., 1], np.zeros_like(q[..., 1])], axis=-1)
        return np.stack([np.zeros_like(q[..., 0]), q[..., 0]], axis=-1)
    if k in (12, 13, 14, 15):
        d = ship - x
        if k == 13:
            return d / 100.0
        u, r = _unit(d)
        if k == 12:
            return u
        if k == 14:
            return u * (100.0 / (r + 30.0))[..., None]
        return np.stack([-u[..., 1], u[..., 0]], axis=-1)
    if k == 16:
        return sv / 100.0
    if k == 17:
        return (sv - v) / 100.0
    if N <= 1:
        return np.zeros_like(x)
    if k == 21:
        return (v.mean(axis=1, keepdims=True) - v) / 100.0
    # Pairwise terms (18, 19, 20): D[b, i, j] = x[b, j] - x[b, i]
    D = x[:, None, :, :] - x[:, :, None, :]  # (B, N, N, 2)
    if k == 18:
        return D.sum(axis=2) / max(1, N - 1) / 100.0
    un, rn = _unit(D)
    rn = rn + np.eye(N, dtype=np.float64)[None, :, :] * 1e6
    nn_idx = rn.argmin(axis=2)  # (B, N)
    bi = np.arange(B)[:, None]
    ni = np.arange(N)[None, :]
    u_nn = un[bi, ni, nn_idx]
    if k == 19:
        return u_nn
    r_nn = rn[bi, ni, nn_idx]
    return u_nn * (60.0 / (r_nn + 15.0))[..., None]


def _eval_guard_batch(
    g: int,
    x: np.ndarray,
    v: np.ndarray,
    ship: np.ndarray,
    sv: np.ndarray,
    L: np.ndarray,
) -> np.ndarray:
    """Evaluate a single boolean guard `g` on batched state `(B, N, 2)` -> float mask `(B, N)`."""
    if g == 0:
        return np.ones(x.shape[:2], dtype=np.float64)
    nm = _GUARD_NAMES[g]
    sx = L[0] / 400.0
    sy = L[1] / 300.0
    if nm.startswith("x<"):
        return (x[..., 0] < float(nm[2:]) * sx).astype(np.float64)
    if nm.startswith("x>"):
        return (x[..., 0] >= float(nm[2:]) * sx).astype(np.float64)
    if nm.startswith("y<"):
        return (x[..., 1] < float(nm[2:]) * sy).astype(np.float64)
    if nm.startswith("y>"):
        return (x[..., 1] >= float(nm[2:]) * sy).astype(np.float64)
    if nm.startswith("near the ship "):
        z = float(nm.split()[-1]) * min(sx, sy)
        r = np.hypot(ship[..., 0] - x[..., 0], ship[..., 1] - x[..., 1])
        return (r < z).astype(np.float64)
    if nm.startswith("far from the ship "):
        z = float(nm.split()[-1]) * min(sx, sy)
        r = np.hypot(ship[..., 0] - x[..., 0], ship[..., 1] - x[..., 1])
        return (r >= z).astype(np.float64)
    if nm.startswith("near another "):
        if x.shape[1] <= 1:
            return np.zeros(x.shape[:2], dtype=np.float64)
        z = float(nm.split()[-1]) * min(sx, sy)
        D = x[:, None, :, :] - x[:, :, None, :]
        rn = np.hypot(D[..., 0], D[..., 1]) + np.eye(x.shape[1])[None, :, :] * 1e6
        return (rn.min(axis=2) < z).astype(np.float64)
    if nm.startswith("slower than "):
        z = float(nm.split()[-1])
        return (np.hypot(v[..., 0], v[..., 1]) < z).astype(np.float64)
    if nm.startswith("faster than "):
        z = float(nm.split()[-1])
        return (np.hypot(v[..., 0], v[..., 1]) >= z).astype(np.float64)
    if nm == "ship moves":
        return (np.hypot(sv[..., 0], sv[..., 1]) > 20.0).astype(np.float64)
    if nm == "ship stands":
        return (np.hypot(sv[..., 0], sv[..., 1]) <= 20.0).astype(np.float64)
    d = ship - x
    if nm == "flies at the ship":
        tv, _ = _unit(v)
        u, _ = _unit(d)
        return ((tv * u).sum(axis=-1) > 0.0).astype(np.float64)
    if nm == "flies away":
        tv, _ = _unit(v)
        u, _ = _unit(d)
        return ((tv * u).sum(axis=-1) <= 0.0).astype(np.float64)
    if nm == "left of the ship":
        return (d[..., 0] > 0.0).astype(np.float64)
    if nm == "right of the ship":
        return (d[..., 0] <= 0.0).astype(np.float64)
    if nm == "above the ship":
        return (d[..., 1] > 0.0).astype(np.float64)
    if nm == "below the ship":
        return (d[..., 1] <= 0.0).astype(np.float64)
    return np.ones(x.shape[:2], dtype=np.float64)


def _full_table_one(
    x: np.ndarray,
    v: np.ndarray,
    ship: np.ndarray,
    sv: np.ndarray,
    L: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute all `(K, N, 2)` vector words and `(G, N)` guard masks at one timestamp for OMP fitting."""
    N = len(x)
    xb = x[None]
    vb = v[None]
    sb = np.broadcast_to(ship[None, None, :], (1, N, 2))
    svb = np.broadcast_to(sv[None, None, :], (1, N, 2))
    n_vec = len(_VEC_NAMES) if N > 1 else 18
    V = np.stack([_eval_vec_batch(k, xb, vb, sb, svb, L)[0] for k in range(n_vec)], axis=0)
    G = np.stack([_eval_guard_batch(g, xb, vb, sb, svb, L)[0] for g in range(len(_GUARD_NAMES))], axis=0)
    return V, G


@dataclass
class SymbolicLaw:
    """A compact physical sentence composed from the Language of Laws."""

    terms: list[tuple[int, int, tuple[float, ...] | None, float]] = field(default_factory=list)
    first: bool = False
    beat: tuple[float, float, np.ndarray, np.ndarray] | None = None
    say: str = "straight on"
    edge_mode: tuple[str, str] = ("bounce", "bounce")
    restitution: np.ndarray = field(default_factory=lambda: np.array([1.0, 1.0], dtype=np.float64))
    bounds: tuple[float, float, float, float] = (10.0, 10.0, 390.0, 290.0)
    err: float = 1e9
    W: float = 400.0
    H: float = 300.0
    dt: float = 1.0 / 60.0

    @property
    def uses_actor(self) -> bool:
        return any((k in _ACTOR_VEC_IDS) or (g in _ACTOR_GUARD_IDS) for k, g, _, _ in self.terms)

    @property
    def uses_peers(self) -> bool:
        return any((k in _PEER_VEC_IDS) or (g in _PEER_GUARD_IDS) for k, g, _, _ in self.terms)

    def push_batch(
        self,
        x: np.ndarray,
        v: np.ndarray,
        ship: np.ndarray,
        sv: np.ndarray,
        t: np.ndarray | float,
    ) -> np.ndarray:
        """Fast sparse evaluation of ONLY the active terms in `self.terms` on `(B, N, 2)`."""
        a = np.zeros_like(x)
        if not self.terms:
            return a
        L = np.array([self.W, self.H], dtype=np.float64)
        t_arr = np.broadcast_to(np.asarray(t, dtype=np.float64), x.shape[:2])
        vec_cache: dict[int, np.ndarray] = {}
        grd_cache: dict[int, np.ndarray] = {}
        for k, g, w, c in self.terms:
            if k not in vec_cache:
                vec_cache[k] = _eval_vec_batch(k, x, v, ship, sv, L)
            if g not in grd_cache:
                grd_cache[g] = _eval_guard_batch(g, x, v, ship, sv, L)
            if w is None:
                wt = 1.0
            elif len(w) == 2:
                wt = np.sin(w[0] * t_arr + w[1])[..., None]
            else:
                wt = (((t_arr - w[1]) % w[0]) < (w[0] * w[2])).astype(np.float64)[..., None]
            a = a + c * vec_cache[k] * grd_cache[g][..., None] * wt
        return a

    def go_batch(
        self,
        x0: np.ndarray,
        v0: np.ndarray,
        ship_paths: np.ndarray,
        t0: np.ndarray | float,
        horizon_steps: int,
        *,
        step_mult: int = 3,
    ) -> np.ndarray:
        """Vectorized rollout over `B` scenes or Mirror plans simultaneously (`(H, B, N, 2)`).

        - `x0, v0`: shape `(B, N, 2)`
        - `ship_paths`: shape `(H, B, 2)` (ship position at each coarse step `j` for plan `b`)
        - `t0`: scalar float or shape `(B,)` start timestamp per batch item.
        """
        B, N, _ = x0.shape
        x = x0.astype(np.float64, copy=True)
        v = v0.astype(np.float64, copy=True)
        out = np.empty((horizon_steps, B, N, 2), dtype=np.float64)
        h = step_mult * self.dt
        L = np.array([self.W, self.H], dtype=np.float64)
        lo_b = (self.bounds[0], self.bounds[1])
        hi_b = (self.bounds[2], self.bounds[3])
        t_cur = np.broadcast_to(np.asarray(t0, dtype=np.float64).reshape(-1, 1) if np.ndim(t0) == 1 else np.asarray(t0, dtype=np.float64), (B, N)).copy()
        prev_p = ship_paths[0]  # (B, 2)

        with np.errstate(all="ignore"):
            for j in range(horizon_steps):
                p_cur = ship_paths[min(j, len(ship_paths) - 1)]  # (B, 2)
                sv_cur = (p_cur - prev_p) / h if j > 0 else np.zeros_like(p_cur)
                prev_p = p_cur
                p_b = np.broadcast_to(p_cur[:, None, :], (B, N, 2))
                sv_b = np.broadcast_to(sv_cur[:, None, :], (B, N, 2))
                a = self.push_batch(x, v, p_b, sv_b, t_cur)
                if self.first:
                    v = a
                else:
                    v = v + a * h
                if self.beat is not None:
                    per, ph, M_b, c_b = self.beat
                    hit_beat = np.floor((t_cur + h - ph) / per) > np.floor((t_cur - ph) / per)
                    if hit_beat.any():
                        v_k = v @ M_b.T + c_b[None, None, :]
                        v = np.where(hit_beat[..., None], v_k, v)
                mag = np.hypot(v[..., 0], v[..., 1])[..., None]
                v = v * np.minimum(1.0, 340.0 / np.maximum(mag, 1e-6))
                x = x + v * h
                t_cur = t_cur + h
                for d in (0, 1):
                    if self.edge_mode[d] == "wrap":
                        x[..., d] = np.mod(x[..., d], L[d])
                    elif self.edge_mode[d] == "bounce":
                        lo, hi = lo_b[d], hi_b[d]
                        a1 = x[..., d] < lo
                        a2 = x[..., d] > hi
                        x[..., d] = np.where(a1, 2.0 * lo - x[..., d], np.where(a2, 2.0 * hi - x[..., d], x[..., d]))
                        x[..., d] = np.clip(x[..., d], lo, hi)
                        e_d = float(self.restitution[d])
                        v[..., d] = np.where(a1, np.abs(v[..., d]) * e_d, np.where(a2, -np.abs(v[..., d]) * e_d, v[..., d]))
                out[j] = x
        return np.nan_to_num(out, nan=1e4, posinf=1e4, neginf=-1e4)


def _start_state(X: np.ndarray, W: float, H: float, dt: float) -> tuple[np.ndarray, np.ndarray]:
    """Latest position and velocity for all entities `(N, 2)` without spanning jumps or knocks."""
    L = np.array([W, H], dtype=np.float64)
    x = X[-1].astype(np.float64, copy=True)
    v = np.zeros_like(x)
    wrap_thr = L - max(45.0, min(W, H) * 0.14)
    jump_thr = max(25.0, min(W, H) * 0.085)
    for i in range(X.shape[1]):
        q = X[-9:, i].astype(np.float64, copy=True)
        d = np.diff(q, axis=0)
        q[1:] -= np.cumsum(np.where(np.abs(d) > wrap_thr[None, :], np.sign(d) * L[None, :], 0.0), axis=0)
        for m in (9, 7, 5, 4):
            if len(q) < m:
                continue
            u = q[-m:]
            if np.abs(np.diff(u, axis=0)).max() > jump_thr:
                continue
            k = np.arange(1 - m, 1, dtype=np.float64)
            A = np.stack([np.ones(m), k] + ([k * k] if m >= 7 else []), axis=1)
            c = np.linalg.lstsq(A, u, rcond=None)[0]
            res = float(np.sqrt(((u - A @ c) ** 2).mean()))
            if res < 0.45 or m == 4:
                x[i] = c[0]
                v[i] = c[1] / dt
                break
    return np.where((x < 0.0) | (x > L), np.mod(x, L), x), v


def _smooth_tracks(X: np.ndarray, P: np.ndarray, W: float, H: float, dt: float, h: int = 6, every: int = 2):
    T = len(X)
    k = np.arange(-h, h + 1, dtype=np.float64) * dt
    A = np.linalg.pinv(np.stack([np.ones_like(k), k, 0.5 * k * k], axis=1))
    jump_thr = max(25.0, min(W, H) * 0.085)
    far = np.abs(np.diff(X, axis=0)).max(axis=2) > jump_thr
    R = []
    for t in range(h, T - h, every):
        w = X[t - h : t + h + 1]
        c = np.einsum("ij,jnd->ind", A, w)
        fit = c[0] + k[:, None, None] * c[1] + (0.5 * k * k)[:, None, None] * c[2]
        res = np.sqrt(((w - fit) ** 2).mean(axis=(0, 2)))
        cs = A @ P[t - h : t + h + 1]
        ok = ~far[t - h : t + h].any(axis=0)
        R.append((t, c[0], c[1], c[2], cs[0], cs[1], ok, res))
    return R


def _find_knocks(X: np.ndarray, W: float, H: float, dt: float):
    T, N, _ = X.shape
    L = np.array([W, H], dtype=np.float64)
    jump_thr = max(25.0, min(W, H) * 0.085)
    far = np.abs(np.diff(X, axis=0)).max(axis=2) > jump_thr
    k6 = np.arange(6, dtype=np.float64) - 2.5
    den6 = float((k6 * k6).sum()) * dt
    out = []
    for i in range(N):
        J = np.zeros(T, dtype=np.float64)
        for t in range(6, T - 7):
            if not far[t - 6 : t + 6, i].any():
                va = (k6[:, None] * X[t - 5 : t + 1, i]).sum(axis=0) / den6
                vb = (k6[:, None] * X[t : t + 6, i]).sum(axis=0) / den6
                J[t] = float(np.hypot(*(vb - va)))
        for t in range(6, T - 7):
            if J[t] > 70.0 and J[t] == J[max(0, t - 5) : t + 6].max() and (X[t, i] > 24.0).all() and (X[t, i] < L - 24.0).all():
                a = (k6[:, None] * X[t - 5 : t + 1, i]).sum(axis=0) / den6
                b = (k6[:, None] * X[t : t + 6, i]).sum(axis=0) / den6
                q_prev = X[max(0, t - 11) : t - 4, i]
                kp = np.arange(len(q_prev), dtype=np.float64) - (len(q_prev) - 1) * 0.5
                s1 = (kp[:, None] * q_prev).sum(axis=0) / max(1e-6, float((kp * kp).sum()) * dt)
                if float(np.hypot(*(a - s1))) < 0.6 * J[t]:
                    out.append((t, i, a, b))
    return out


def find_symbolic_law(
    X: np.ndarray,
    P: np.ndarray,
    t0_ticks: int,
    *,
    W: float = 400.0,
    H: float = 300.0,
    dt: float = 1.0 / 60.0,
    edge_mode: tuple[str, str] = ("bounce", "bounce"),
    restitution: np.ndarray | None = None,
    bounds: tuple[float, float, float, float] | None = None,
    most_terms: int = 5,
) -> SymbolicLaw:
    """Fast batched symbolic discovery of a world's dynamical sentence from recent tracks `(X, P)`."""
    rest = np.ones(2, dtype=np.float64) if restitution is None else np.asarray(restitution, dtype=np.float64)
    bnds = bounds if bounds is not None else (10.0, 10.0, W - 10.0, H - 10.0)
    L = np.array([W, H], dtype=np.float64)
    T, N, _ = X.shape

    def _base_law(err_val: float = 1e9) -> SymbolicLaw:
        return SymbolicLaw(
            edge_mode=edge_mode, restitution=rest.copy(), bounds=bnds,
            err=err_val, W=W, H=H, dt=dt,
        )

    if T < 68 or N == 0:
        return _base_law()

    R = _smooth_tracks(X, P, W, H, dt)
    ends = list(range(20, T - 46, max(6, (T - 66) // 12)))[:12]
    if not ends:
        return _base_law()

    # Pre-stack all `B_e = len(ends)` validation scenes ONCE so `judge()` runs in ONE vectorized rollout!
    x0_e = np.empty((len(ends), N, 2), dtype=np.float64)
    v0_e = np.empty((len(ends), N, 2), dtype=np.float64)
    sp_e = np.empty((15, len(ends), 2), dtype=np.float64)
    gt_e = np.empty((15, len(ends), N, 2), dtype=np.float64)
    t0_e = np.empty(len(ends), dtype=np.float64)
    for bi, b in enumerate(ends):
        xb, vb = _start_state(X[max(0, b - 9) : b + 1], W, H, dt)
        x0_e[bi], v0_e[bi] = xb, vb
        sp_e[:, bi] = P[b + 3 : b + 46 : 3][:15]
        gt_e[:, bi] = X[b + 3 : b + 46 : 3][:15]
        t0_e[bi] = (t0_ticks + b) * dt

    def _judge_batched(law: SymbolicLaw) -> float:
        f = law.go_batch(x0_e, v0_e, sp_e, t0_e, 15, step_mult=3)
        d = np.abs(f - gt_e)
        d = np.minimum(d, np.abs(L[None, None, None, :] - d))
        dist = np.minimum(np.hypot(d[..., 0], d[..., 1]), 100.0)  # (15, B_e, N)
        per_scene = dist[[4, 9, 14]].mean(axis=(0, 2))
        return float(np.mean(np.minimum(per_scene, 90.0)))

    best = _base_law()
    best.err = _judge_batched(best)

    # Detect periodic knocks (`v -> M v + c`)
    K = _find_knocks(X, W, H, dt)
    beat = None
    if len(K) >= 3:
        kt = np.array([(t0_ticks + k[0]) * dt for k in K])
        pick: tuple[float, tuple[float, float] | None] = (1e9, None)
        for per in np.arange(0.25, 3.2, 0.01):
            z = np.exp(2j * np.pi * kt / per)
            ph = float(np.angle(z.mean()) / (2.0 * np.pi) * per)
            dist = np.abs((kt - ph + per * 0.5) % per - per * 0.5)
            span = float(kt.max() - kt.min())
            score = float(np.median(dist) + dist.mean() + 0.004 / per)
            if score < pick[0] and span > per * 0.9:
                pick = (score, (float(per), float(ph % per)))
        if pick[1] is not None and pick[0] < 0.09:
            a_k = np.array([k[2] for k in K])
            b_k = np.array([k[3] for k in K])
            M_fit = np.linalg.lstsq(np.c_[a_k, np.ones(len(a_k)) * 50.0] if len(K) >= 5 else a_k, b_k, rcond=None)[0]
            beat = (pick[1][0], pick[1][1], M_fit[:2].T, M_fit[2] * 50.0 if len(K) >= 5 else np.zeros(2))

    rows = [
        (t, x, v, a, s, sv, i)
        for t, x, v, a, s, sv, ok, res in R
        for i in range(N)
        if ok[i] and res[i] < 0.6 and (x[i] > 18.0).all() and (x[i] < L - 18.0).all()
    ]
    if len(rows) < 12:
        if beat is not None:
            q = _base_law()
            q.beat = beat
            q.err = _judge_batched(q) + 0.7
            if q.err < best.err:
                best = q
        return best

    F = {t: _full_table_one(x, v, s, sv, L) for t, x, v, a, s, sv, ok, res in R}
    tm = np.array([(t0_ticks + r[0]) * dt for r in rows], dtype=np.float64)
    Vt = np.stack([F[r[0]][0][:, r[6]] for r in rows], axis=1)  # (K, M, 2)
    Gt = np.stack([F[r[0]][1][:, r[6]] for r in rows], axis=1)  # (G, M)
    acc = np.stack([r[3][r[6]] for r in rows], axis=0)
    vel = np.stack([r[2][r[6]] for r in rows], axis=0)

    n_k, n_g = len(Vt), len(Gt)
    B_mat = (Vt[:, None] * Gt[None, :, :, None]).reshape(-1, len(rows), 2)
    lab: list[tuple[int, int, tuple[float, ...] | None]] = [(k, g, None) for k in range(n_k) for g in range(n_g)]
    share = Gt.mean(axis=1)
    good = np.array([0.08 < share[g] and (g == 0 or share[g] < 0.92) for _, g, _ in lab])
    B_mat = B_mat[good]
    lab = [l for l, o in zip(lab, good) if o]

    waves: list[tuple[int, int, tuple[float, ...]]] = []
    for per in (0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.2, 1.4, 1.6, 1.8, 2.0, 2.4, 2.8, 3.2, 4.0):
        for k in (0, 1, 2, 3, 12):
            if k >= n_k:
                continue
            for ph in (0.0, np.pi * 0.5):
                waves.append((k, 0, (2.0 * np.pi / per, ph)))
            for off in (0.0, 0.25, 0.5, 0.75):
                waves.append((k, 0, (per, off * per, 0.5)))
    WB = np.stack(
        [
            Vt[k] * (np.sin(w[0] * tm + w[1]) if len(w) == 2 else (((tm - w[1]) % w[0]) < w[0] * w[2]).astype(float))[:, None]
            for k, _, w in waves
        ],
        axis=0,
    )
    B_mat = np.concatenate([B_mat, WB], axis=0)
    lab.extend(waves)

    for first in (False, True):
        Y = vel if first else acc
        use = np.array([not (first and _VEC_NAMES[l[0]] in _FIRST_ORDER_SKIP) for l in lab])
        C = B_mat[use].reshape(int(use.sum()), -1)
        lb = [l for l, u in zip(lab, use) if u]
        y = Y.reshape(-1)
        wt = np.ones(len(y), dtype=np.float64)
        chosen: list[int] = []
        r_res = y.copy()
        nrm = np.sqrt((C * C).sum(axis=1)) + 1e-6
        stale = 0
        for step in range(most_terms):
            z = np.abs(C @ (r_res * wt)) / nrm
            if chosen:
                z[chosen] = -1.0
            tops = np.argsort(z)[-6:][::-1]
            trial = []
            for j in tops:
                S = chosen + [int(j)]
                A_m = C[S].T
                w_loc = wt.copy()
                c_fit = np.zeros(len(S), dtype=np.float64)
                for _ in range(4):
                    c_fit = np.linalg.solve(
                        A_m.T @ (A_m * w_loc[:, None]) + np.eye(len(S)) * 1e-2 * len(y) / 100.0,
                        A_m.T @ (y * w_loc),
                    )
                    e_loc = np.abs(y - A_m @ c_fit)
                    w_loc = 1.0 / np.maximum(1.0, e_loc / (2.5 * float(np.median(e_loc)) + 1e-6))
                q = _base_law()
                q.first = first
                q.terms = [(lb[a][0], lb[a][1], lb[a][2], float(b_v)) for a, b_v in zip(S, c_fit)]
                q.err = _judge_batched(q) + 0.35 * len(S) + (0.5 if first else 0.0)
                if beat is not None:
                    q2 = _base_law()
                    q2.first = first
                    q2.terms = list(q.terms)
                    q2.beat = beat
                    q2.err = _judge_batched(q2) + 0.35 * len(S) + 0.7
                    if q2.err < q.err:
                        q = q2
                trial.append((q.err, S, q, y - A_m @ c_fit, w_loc))
            _, S, q, r_res, wt = min(trial, key=lambda a_t: a_t[0])
            chosen = S
            if q.err < best.err - 0.15:
                best = q
                stale = 0
            else:
                stale = (step + 1) if step == 0 else (stale + 1)
                if stale >= 2:
                    break

    if beat is not None:
        q = _base_law()
        q.beat = beat
        q.err = _judge_batched(q) + 0.7
        if q.err < best.err:
            best = q

    say_parts = [
        f"{c:+.0f} {_VEC_NAMES[k]}"
        + (f" if {_GUARD_NAMES[g]}" if g else "")
        + ("" if w is None else f" in waves of {2 * np.pi / w[0]:.1f} s" if len(w) == 2 else f" on and off every {w[0]:.1f} s")
        for k, g, w, c in best.terms
    ]
    best.say = ("speed is: " if best.first else "") + ("; ".join(say_parts) or "straight on") + (
        f"; knocked every {best.beat[0]:.2f} s" if best.beat is not None else ""
    )
    return best


class AsyncLanguageSeat:
    """Non-blocking background-thread Language of Laws seat for ShadowParliament.

    Refreshes `find_symbolic_law` on the last ~7 s of tracks asynchronously without stalling the
    high-Hz control loop, and exposes `may_speak` ONLY when its forecasts over the last 2 seconds
    beat ShadowParliament by at least `margin_px` (default 2.0 px, blind-verified at 3.9 SE).
    """

    def __init__(self, W: float, H: float, dt: float = 1.0 / 60.0, *, margin_px: float = 2.0, min_interval_s: float = 0.8) -> None:
        self.W = float(W)
        self.H = float(H)
        self.dt = float(dt)
        self.margin_px = float(margin_px)
        self.min_interval_s = float(min_interval_s)
        self._lock = threading.Lock()
        self._running = False
        self._last_launch = 0.0
        self.law: SymbolicLaw | None = None
        self.lang_err_2s: float = 999.0
        self.shadow_err_2s: float = 999.0
        self.may_speak: bool = False
        self.last_find_ms: float = 0.0

    def trigger_async(
        self,
        X: np.ndarray,
        P: np.ndarray,
        t_total_ticks: int,
        edge_mode: tuple[str, str],
        restitution: np.ndarray,
        bounds: tuple[float, float, float, float],
        *,
        shadow_eval_fn: Any = None,
    ) -> None:
        now = time.monotonic()
        with self._lock:
            if self._running or (now - self._last_launch) < self.min_interval_s or len(X) < 120:
                return
            self._running = True
            self._last_launch = now
        X_cp = np.asarray(X[-420:], dtype=np.float64).copy()
        P_cp = np.asarray(P[-len(X_cp):], dtype=np.float64).copy()
        t0_ticks = max(0, int(t_total_ticks) - len(X_cp))
        rest_cp = np.asarray(restitution, dtype=np.float64).copy()

        def _worker() -> None:
            try:
                t_q = time.perf_counter()
                law = find_symbolic_law(
                    X_cp, P_cp, t0_ticks,
                    W=self.W, H=self.H, dt=self.dt,
                    edge_mode=edge_mode, restitution=rest_cp, bounds=bounds,
                )
                ms = (time.perf_counter() - t_q) * 1000.0
                # Evaluate last 2 seconds head-to-head against ShadowParliament (Opus's 2 px gate!)
                l_err, s_err = self._score_last_2s(law, X_cp, P_cp, t0_ticks, shadow_eval_fn)
                with self._lock:
                    self.law = law
                    self.lang_err_2s = l_err
                    self.shadow_err_2s = s_err
                    self.may_speak = bool(l_err + self.margin_px < s_err)
                    self.last_find_ms = round(ms, 1)
            except Exception:
                pass
            finally:
                with self._lock:
                    self._running = False

        threading.Thread(target=_worker, name="tp-lang-seat", daemon=True).start()

    def _score_last_2s(self, law: SymbolicLaw, X: np.ndarray, P: np.ndarray, t0_ticks: int, shadow_eval_fn: Any) -> tuple[float, float]:
        T, N, _ = X.shape
        if T < 135:
            return 999.0, 999.0
        L = np.array([self.W, self.H], dtype=np.float64)
        cs = list(range(T - 47, max(24, T - 130), -14))
        if not cs:
            return 999.0, 999.0
        x0_b = np.empty((len(cs), N, 2), dtype=np.float64)
        v0_b = np.empty((len(cs), N, 2), dtype=np.float64)
        sp_b = np.empty((15, len(cs), 2), dtype=np.float64)
        gt_b = np.empty((len(cs), N, 2), dtype=np.float64)
        t0_b = np.empty(len(cs), dtype=np.float64)
        for bi, c in enumerate(cs):
            x0_b[bi], v0_b[bi] = _start_state(X[max(0, c - 9) : c + 1], self.W, self.H, self.dt)
            sp_b[:, bi] = P[c + 3 : c + 46 : 3][:15]
            gt_b[bi] = X[c + 45]
            t0_b[bi] = (t0_ticks + c) * self.dt
        f_l = law.go_batch(x0_b, v0_b, sp_b, t0_b, 15, step_mult=3)[-1]  # (B, N, 2)
        dl = np.abs(f_l - gt_b)
        dl = np.minimum(dl, np.abs(L[None, None, :] - dl))
        l_err = float(np.minimum(np.hypot(dl[..., 0], dl[..., 1]), 150.0).mean())
        s_err = float(shadow_eval_fn(X, P, t0_ticks, cs)) if callable(shadow_eval_fn) else 999.0
        return l_err, s_err

    def predict_mirror(
        self,
        X: np.ndarray,
        ship_path_hb: np.ndarray,
        t_now: float,
        horizon_steps: int,
        step_mult: int = 3,
    ) -> tuple[np.ndarray, str, bool] | None:
        """Return `(F (H, B_or_1, N, 2), say_name, coupled)` if LanguageSeat is active & authorized to speak."""
        with self._lock:
            if not self.may_speak or self.law is None:
                return None
            law = self.law
        x0, v0 = _start_state(X[-10:], self.W, self.H, self.dt)
        if law.uses_actor:
            B = ship_path_hb.shape[1]
            x_b = np.broadcast_to(x0[None], (B, x0.shape[0], 2))
            v_b = np.broadcast_to(v0[None], (B, v0.shape[0], 2))
            f = law.go_batch(x_b, v_b, ship_path_hb, t_now, horizon_steps, step_mult=step_mult)
            return f, f"language:{law.say[:48]}", True
        sp1 = ship_path_hb[:, :1, :]
        f = law.go_batch(x0[None], v0[None], sp1, t_now, horizon_steps, step_mult=step_mult)
        return f, f"language:{law.say[:48]}", False
