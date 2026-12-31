"""Generalized Real-Time Physics-Law Discovery & Counterfactual Mental Rollout Engine (`physics_dream.py`).

Pure numpy, zero LLM latency, zero task hardcoding. Inspired by the IRLS multi-step law learner:
watches tracked entity trajectories `(x, y, t)` + optional keyboard action logs, discovers the
governing dynamical laws of each moving entity/kind in ~20-70 ms:
  - Velocity decay / drag per tick `(drag_x, drag_y)`
  - Constant field acceleration / pull `(pull_x, pull_y)` [px/s^2]
  - Per-axis control authority `(key_x, key_y)` (step velocity or glide acceleration)
  - Viewport boundary laws per axis (`"bounce"`, `"wrap"`, `"stop"`, or `None`), exact contact
    edges `at`, and bounce restitution `(e_x, e_y)`

Three real-time capabilities exposed to HyperCortex:
  1. `digest_lines()` -> one-line discovered physics laws for the LLM visual digest.
  2. `rollout()` / `evaluate_plans()` -> vectorized multi-future mental simulation in ~1-5 ms
     so synthesized control scripts can test candidate key sequences in their head before acting.
  3. `check_surprise()` -> continuous prediction-vs-reality error monitor so blind high-Hz loops
     immediately detect broken assumptions / regime shifts and wake System 2 instead of waiting
     for a wall-clock timeout.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import Any

import numpy as np


_X_NEG_KEYS = {"arrowleft", "left", "a", "keya"}
_X_POS_KEYS = {"arrowright", "right", "d", "keyd"}
_Y_NEG_KEYS = {"arrowup", "up", "w", "keyw"}
_Y_POS_KEYS = {"arrowdown", "down", "s", "keys"}


def keys_to_axis(active_keys: Any) -> tuple[float, float]:
    """Map a set/iterable of active key names (or an explicit `(kx, ky)` tuple) to `(-1..1, -1..1)`."""
    if active_keys is None:
        return (0.0, 0.0)
    if isinstance(active_keys, (tuple, list, np.ndarray)) and len(active_keys) == 2:
        try:
            return (float(active_keys[0]), float(active_keys[1]))
        except (TypeError, ValueError):
            pass
    if isinstance(active_keys, str):
        names = [active_keys.lower()]
    else:
        names = [str(k).lower() for k in active_keys]
    kx = 0.0
    ky = 0.0
    for nm in names:
        if nm in _X_NEG_KEYS:
            kx -= 1.0
        elif nm in _X_POS_KEYS:
            kx += 1.0
        elif nm in _Y_NEG_KEYS:
            ky -= 1.0
        elif nm in _Y_POS_KEYS:
            ky += 1.0
    return (max(-1.0, min(1.0, kx)), max(-1.0, min(1.0, ky)))


def fit_irls(X: np.ndarray, Y: np.ndarray, *, iters: int = 12) -> np.ndarray:
    """Iteratively reweighted least squares robust to wall bounces / collisions / wrap jumps."""
    w = np.ones(len(X), dtype=np.float64)
    b = np.zeros(X.shape[1], dtype=np.float64)
    for _ in range(max(1, int(iters))):
        b = np.linalg.lstsq(X * w[:, None], Y * w, rcond=None)[0]
        e = np.abs(Y - X @ b)
        med = float(np.median(e)) + 1e-6
        w = (e < 4.0 * med).astype(np.float64) + 1e-3
    return b


@dataclass
class EntityLaws:
    """Discovered 2D kinematics + boundary laws for one entity or kind."""

    width: float = 800.0
    height: float = 600.0
    dt: float = 1.0 / 60.0
    drag: np.ndarray = field(default_factory=lambda: np.ones(2, dtype=np.float64))
    pull_per_tick: np.ndarray = field(default_factory=lambda: np.zeros(2, dtype=np.float64))
    key_per_tick: np.ndarray = field(default_factory=lambda: np.zeros(2, dtype=np.float64))
    low: list[str | None] = field(default_factory=lambda: [None, None])
    high: list[str | None] = field(default_factory=lambda: [None, None])
    restitution: np.ndarray = field(default_factory=lambda: np.ones(2, dtype=np.float64))
    at: np.ndarray = field(default_factory=lambda: np.array([[10.0, 10.0], [790.0, 590.0]], dtype=np.float64))
    samples: int = 0
    fit_err_px_s: float = 0.0
    line_err_px_s: float = 0.0
    jitter_px: float = 0.0
    confident: bool = False

    def pull_px_s2(self) -> tuple[float, float]:
        inv = 1.0 / max(1e-4, self.dt)
        return (round(float(self.pull_per_tick[0] * inv), 1), round(float(self.pull_per_tick[1] * inv), 1))

    def describe(self, label: str = "entity") -> str:
        gx, gy = self.pull_px_s2()
        parts: list[str] = []
        if abs(gx) >= 15.0 or abs(gy) >= 15.0:
            parts.append(f"pull=({gx:+.0f},{gy:+.0f})px/s2")
        if self.drag[0] < 0.995 or self.drag[1] < 0.995:
            parts.append(f"drag=({self.drag[0]:.3f},{self.drag[1]:.3f})")
        if abs(self.key_per_tick[0]) > 2.0 or abs(self.key_per_tick[1]) > 2.0:
            mode = "step" if max(self.drag) < 0.35 else "glide"
            parts.append(f"ctrl={mode}({self.key_per_tick[0]:.1f},{self.key_per_tick[1]:.1f})")
        edges: list[str] = []
        for a, ax in ((0, "X"), (1, "Y")):
            if self.low[a] == "wrap":
                edges.append(f"{ax}:wrap")
            elif self.low[a] == "bounce":
                edges.append(f"{ax}:bounce(e={self.restitution[a]:.2f})")
            elif self.low[a] == "stop":
                edges.append(f"{ax}:stop")
        if edges:
            parts.append("edges=" + ",".join(edges))
        if not parts:
            parts.append("constant-velocity")
        return f"{label}: " + "; ".join(parts)

    def to_dict(self) -> dict[str, Any]:
        return {
            "width": round(self.width, 1),
            "height": round(self.height, 1),
            "dt": round(self.dt, 5),
            "drag": [round(float(self.drag[0]), 4), round(float(self.drag[1]), 4)],
            "pull_px_s2": list(self.pull_px_s2()),
            "key_per_tick": [round(float(self.key_per_tick[0]), 2), round(float(self.key_per_tick[1]), 2)],
            "edges": [self.low[0], self.low[1]],
            "restitution": [round(float(self.restitution[0]), 3), round(float(self.restitution[1]), 3)],
            "bounds": [[round(float(self.at[0, 0]), 1), round(float(self.at[0, 1]), 1)], [round(float(self.at[1, 0]), 1), round(float(self.at[1, 1]), 1)]],
            "samples": self.samples,
        }


def learn_laws(
    tracks: list[np.ndarray],
    *,
    width: float,
    height: float,
    dt: float = 1.0 / 60.0,
    keys: np.ndarray | None = None,
    step_stride: int | None = None,
    default_edge: str | None = None,
) -> EntityLaws:
    """Discover per-axis drag, constant pull, key response, and boundary laws from `(T, 2)` tracks."""
    W = max(32.0, float(width))
    H = max(32.0, float(height))
    dt_f = max(1e-3, float(dt))
    L = np.array([W, H], dtype=np.float64)

    laws = EntityLaws(
        width=W,
        height=H,
        dt=dt_f,
        at=np.array([[min(10.0, W * 0.05), min(10.0, H * 0.05)], [W - min(10.0, W * 0.05), H - min(10.0, H * 0.05)]], dtype=np.float64),
    )
    if not tracks:
        return laws

    max_len = max((len(t) for t in tracks), default=0)
    if max_len < 6:
        return laws
    # Estimate per-tick observation jitter from second differences (dx_{t+1} - 2 dx_t + dx_{t-1}) / sqrt(6)
    jit_vals: list[float] = []
    for raw_tr in tracks:
        arr = np.asarray(raw_tr, dtype=np.float64)
        if arr.ndim == 2 and len(arr) >= 6:
            d1 = np.diff(arr, axis=0)
            far_j = np.abs(d1).max(axis=1) > max(25.0, min(W, H) * 0.085)
            d2 = np.diff(d1, axis=0)
            ok_j = ~(far_j[:-1] | far_j[1:])
            if ok_j.any():
                # MAD of second difference / sqrt(6) estimates Gaussian 1D position noise sigma
                jit_vals.append(float(np.median(np.abs(d2[ok_j])) * 1.4826 / math.sqrt(6.0)))
    jitter_px = float(np.median(jit_vals)) if jit_vals else 0.0
    laws.jitter_px = round(jitter_px, 3)

    if step_stride is not None:
        STEP = int(step_stride)
    elif jitter_px > 1.0 and max_len >= 40:
        # Above ~1 px tracker jitter, widen stride to 12 so camera noise shrinks against displacement
        STEP = 12
    else:
        STEP = 6 if max_len >= 24 else max(2, max_len // 5)
    jump_thresh = max(25.0, min(W, H) * 0.085)
    edge_margin = max(22.0, min(W, H) * 0.075)
    wrap_margin = max(45.0, min(W, H) * 0.14)

    wrap = [0, 0]
    hits: list[list[list[tuple[float, float]]]] = [[[], []], [[], []]]
    total_samples = 0
    errs: list[float] = []
    line_errs: list[float] = []
    sig_scales: list[float] = []

    for a in range(2):
        X_rows: list[list[float]] = []
        Y_vals: list[float] = []
        for raw_tr in tracks:
            x = np.asarray(raw_tr, dtype=np.float64)
            if x.ndim != 2 or x.shape[1] != 2 or len(x) < 3:
                continue
            d = np.diff(x[:, a])
            far = np.abs(np.diff(x, axis=0)).max(axis=1) > jump_thresh
            for t in np.nonzero(far)[0]:
                other = abs(x[t + 1, 1 - a] - x[t, 1 - a]) < max(12.0, min(W, H) * 0.04)
                if abs(d[t]) > L[a] - wrap_margin and other:
                    wrap[a] += 1
            for t in range(0, len(x) - 3 * STEP):
                if far[t : t + 2 * STEP].any():
                    continue
                if keys is not None:
                    if t + 2 * STEP > len(keys):
                        continue
                    # Require constant key during the transition window [t+STEP : t+2*STEP] while
                    # allowing key changes across the boundary so v0 and k_act are linearly independent!
                    k_win = keys[t + STEP : t + 2 * STEP, a]
                    if (k_win != k_win[0]).any():
                        continue
                    k_act = float(k_win[0])
                else:
                    k_act = 0.0
                q = x[t : t + 2 * STEP + 1, a]
                if q.min() < edge_margin or q.max() > L[a] - edge_margin:
                    continue
                v0 = (q[STEP] - q[0]) / (STEP * dt_f)
                v1 = (q[2 * STEP] - q[STEP]) / (STEP * dt_f)
                row = [v0, 1.0]
                if keys is not None:
                    row.append(k_act)
                X_rows.append(row)
                Y_vals.append(v1)

        if len(X_rows) >= 6:
            X = np.asarray(X_rows, dtype=np.float64)
            Y = np.asarray(Y_vals, dtype=np.float64)
            b = fit_irls(X, Y)
            total_samples += len(X_rows)
            fit_e = float(np.median(np.abs(Y - X @ b)))
            line_e = float(np.median(np.abs(Y - X[:, 0])))
            sig_scales.append(float(np.median(np.abs(Y - np.median(Y)))) + float(np.median(np.abs(Y))) * 0.5)
            errs.append(fit_e)
            line_errs.append(line_e)
            d_step = float(np.clip(b[0], 0.0, 1.02))
            if keys is None and abs(d_step - 1.0) < 0.02:
                d_step = 1.0
                b = np.array([1.0, float(np.median(Y - X[:, 0]))], dtype=np.float64)
            d1 = (d_step ** (1.0 / STEP)) if d_step > 1e-3 else 0.0
            s_geom = (1.0 - d_step) / (1.0 - d1) if d1 < 1.0 - 1e-6 else float(STEP)
            laws.drag[a] = d1
            pull_tick = float(b[1]) / max(1e-6, s_geom)
            if abs(pull_tick) / dt_f <= 12.0:
                pull_tick = 0.0
            laws.pull_per_tick[a] = pull_tick
            if keys is not None and len(b) > 2:
                laws.key_per_tick[a] = float(b[2]) / max(1e-6, s_geom)

        # Edge bounce / wrap detection
        for raw_tr in tracks:
            x = np.asarray(raw_tr, dtype=np.float64)
            if x.ndim != 2 or len(x) < 12:
                continue
            v = np.diff(x[:, a]) / dt_f
            far = np.abs(np.diff(x, axis=0)).max(axis=1) > jump_thresh
            for t in range(4, len(v) - 5):
                if far[t - 4 : t + 5].any():
                    continue
                b0 = float(v[t - 4 : t].mean())
                b1 = float(v[t + 1 : t + 5].mean())
                q = x[t - 1 : t + 3, a]
                if b0 < -15.0 and b1 > 15.0 and q.min() < edge_margin * 1.15:
                    hits[a][0].append((float(q.min()), abs(b1 / b0)))
                if b0 > 15.0 and b1 < -15.0 and q.max() > L[a] - edge_margin * 1.15:
                    hits[a][1].append((float(q.max()), abs(b1 / b0)))

        n_hits = len(hits[a][0]) + len(hits[a][1])
        if wrap[a] or n_hits:
            kind = "wrap" if wrap[a] >= max(1, n_hits / 4.0) else "bounce"
            laws.low[a] = laws.high[a] = kind
            if n_hits and kind == "bounce":
                ratios = [h[1] for h in hits[a][0] + hits[a][1]]
                laws.restitution[a] = float(np.clip(np.median(ratios), 0.5, 1.0))
                margins = [h[0] for h in hits[a][0]] + [L[a] - h[0] for h in hits[a][1]]
                m = float(np.clip(np.median(margins), 2.0, L[a] * 0.25))
                laws.at[0, a] = m
                laws.at[1, a] = L[a] - m
        elif default_edge is not None:
            laws.low[a] = laws.high[a] = default_edge

    laws.samples = total_samples
    laws.fit_err_px_s = round(float(np.mean(errs)), 2) if errs else 0.0
    laws.line_err_px_s = round(float(np.mean(line_errs)), 2) if line_errs else 0.0
    # Explicit "I do not know" gate: law is confident only when tracking jitter is bounded, the law
    # actually explains velocity structure (residual well below signal scale), AND beats/matches straight-line.
    has_edges = any(m in ("bounce", "wrap") for m in laws.low)
    beats_line = (laws.fit_err_px_s <= laws.line_err_px_s * 1.05 + 8.0) if line_errs else False
    scale = float(np.mean(sig_scales)) if sig_scales else 0.0
    explains_var = (laws.fit_err_px_s <= max(28.0, 0.55 * scale)) if sig_scales else False
    low_noise = (laws.jitter_px <= 2.5) and (laws.fit_err_px_s <= max(75.0, min(W, H) * 0.22))
    laws.confident = bool(low_noise and ((total_samples >= 12 and beats_line and explains_var) or has_edges))
    if not laws.confident and total_samples >= 12:
        # Honest fallback to straight-line kinematics when learned curve/drag is unreliable
        laws.drag[:] = 1.0
        laws.pull_per_tick[:] = 0.0
    return laws


def ahead(
    laws: EntityLaws,
    pos: np.ndarray,
    vel: np.ndarray,
    n_steps: int,
    *,
    key_seq: np.ndarray | None = None,
    dt: float | None = None,
) -> np.ndarray:
    """Vectorized multi-future rollout: `(..., 2)` positions & velocities -> `(n_steps, ..., 2)`."""
    n = max(1, int(n_steps))
    dt_f = float(laws.dt if dt is None else dt)
    x = np.asarray(pos, dtype=np.float64).copy()
    v = np.asarray(vel, dtype=np.float64).copy()
    out = np.empty((n,) + x.shape, dtype=np.float64)
    L = np.array([laws.width, laws.height], dtype=np.float64)
    # Rescale per-tick drag & pull cleanly if rollout dt differs from calibration dt
    ratio = dt_f / max(1e-4, laws.dt)
    drag = np.power(np.clip(laws.drag, 0.0, 1.02), ratio) if abs(ratio - 1.0) > 1e-3 else laws.drag
    pull = laws.pull_per_tick * ratio
    key_gain = laws.key_per_tick * (1.0 if max(laws.drag) < 0.35 else ratio)

    for i in range(n):
        if key_seq is not None:
            v = v * drag + pull + key_seq[i] * key_gain
        else:
            v = v * drag + pull
        x = x + v * dt_f
        for a in range(2):
            mode = laws.low[a]
            if mode == "wrap":
                x[..., a] = np.mod(x[..., a], L[a])
            elif mode in ("bounce", "stop"):
                lo = float(laws.at[0, a])
                hi = float(laws.at[1, a])
                u = x[..., a] < lo
                o = x[..., a] > hi
                if mode == "stop":
                    x[..., a] = np.clip(x[..., a], lo, hi)
                    v[..., a] = np.where(u | o, 0.0, v[..., a])
                else:
                    x[..., a] = np.where(u, 2.0 * lo - x[..., a], np.where(o, 2.0 * hi - x[..., a], x[..., a]))
                    v[..., a] = np.where(
                        u,
                        np.abs(v[..., a]) * laws.restitution[a],
                        np.where(o, -np.abs(v[..., a]) * laws.restitution[a], v[..., a]),
                    )
        out[i] = x
    return out


def law_speed(track: np.ndarray, laws: EntityLaws | None = None, *, dt: float | None = None, n: int = 8) -> np.ndarray:
    """Law-debiased instantaneous velocity from the tail of a `(T, 2)` trajectory."""
    x = np.asarray(track, dtype=np.float64)
    if x.ndim != 2 or len(x) < 3:
        return np.zeros(2, dtype=np.float64)
    dt_f = float(dt if dt is not None else (laws.dt if laws is not None else 1.0 / 60.0))
    jump_thresh = max(25.0, min(laws.width, laws.height) * 0.085) if laws is not None else 40.0
    use_n = min(int(n), len(x) - 1)
    for m in range(1, use_n + 1):
        if np.abs(x[-m] - x[-m - 1]).max() > jump_thresh:
            use_n = m - 1
            break
    if use_n < 2:
        return np.zeros(2, dtype=np.float64)
    t = np.arange(-use_n, 1, dtype=np.float64) * dt_f
    A = np.stack([t, np.ones(use_n + 1, dtype=np.float64)], axis=1)
    y = x[-use_n - 1 :].copy()
    if laws is not None:
        acc = laws.pull_per_tick / max(1e-4, laws.dt)
        y = y - 0.5 * acc * (t[:, None] ** 2)
    return np.linalg.lstsq(A, y, rcond=None)[0][0]


class DreamEngine:
    """Stateful real-time physics-law learner, counterfactual simulator, and surprise detector.

    Attaches directly to `HyperWorld`: ingests tracked entities & active key inputs on every
    `world.step()`, discovers per-entity/per-color laws in ~20-70 ms, enables sub-5 ms mental
    rollouts (`rollout()` / `evaluate_plans()`), and monitors prediction-vs-reality surprise
    (`check_surprise()`).
    """

    def __init__(self, *, max_history: int = 360) -> None:
        self.max_history = max(40, int(max_history))
        self.width: float = 800.0
        self.height: float = 600.0
        self._timestamps: list[float] = []
        self._key_history: list[tuple[float, float]] = []
        self._active_keys: set[str] = set()
        self._tracks_by_id: dict[int, list[tuple[int, float, float]]] = {}
        self._meta_by_id: dict[int, dict[str, Any]] = {}
        self._frame_idx: int = 0
        self.laws_by_id: dict[int, EntityLaws] = {}
        self.laws_by_color: dict[str, EntityLaws] = {}
        self._pending_predictions: list[dict[str, Any]] = []
        self._last_learn_frame: int = -999
        self.last_surprise: dict[str, Any] = {"surprised": False, "max_err_px": 0.0, "mean_err_px": 0.0}

    def set_active_keys(self, keys: Any) -> None:
        if isinstance(keys, str):
            self._active_keys = {keys.lower()} if keys else set()
        else:
            self._active_keys = {str(k).lower() for k in (keys or ())}

    def press_key(self, key: str) -> None:
        if key:
            self._active_keys.add(str(key).lower())

    def release_key(self, key: str) -> None:
        if key:
            self._active_keys.discard(str(key).lower())

    def clear_keys(self) -> None:
        self._active_keys.clear()

    def effective_dt(self) -> float:
        if len(self._timestamps) < 3:
            return 1.0 / 30.0
        diffs = np.diff(np.asarray(self._timestamps[-40:], dtype=np.float64))
        diffs = diffs[(diffs > 0.004) & (diffs < 0.5)]
        if diffs.size == 0:
            return 1.0 / 30.0
        return float(np.median(diffs))

    def observe(
        self,
        entities: list[dict[str, Any]],
        *,
        width: float,
        height: float,
        ts: float | None = None,
        active_keys: Any = None,
    ) -> None:
        """Record one frame of tracked entities + active keys (<0.1 ms)."""
        t_now = time.monotonic() if ts is None else float(ts)
        self.width = max(32.0, float(width))
        self.height = max(32.0, float(height))
        if active_keys is not None:
            kvec = keys_to_axis(active_keys)
        else:
            kvec = keys_to_axis(self._active_keys)

        fidx = self._frame_idx
        self._frame_idx += 1
        self._timestamps.append(t_now)
        self._key_history.append(kvec)
        if len(self._timestamps) > self.max_history:
            self._timestamps = self._timestamps[-self.max_history :]
            self._key_history = self._key_history[-self.max_history :]

        for e in entities:
            if e.get("kind") != "dynamic":
                continue
            eid = int(e["id"])
            hist = self._tracks_by_id.setdefault(eid, [])
            hist.append((fidx, float(e["x"]), float(e["y"])))
            if len(hist) > self.max_history:
                del hist[: len(hist) - self.max_history]
            self._meta_by_id[eid] = {
                "color": str(e.get("color") or "obj"),
                "area": int(e.get("area") or 0),
                "w": int(e.get("w") or 0),
                "h": int(e.get("h") or 0),
            }

        # Drop stale tracks that haven't been seen for > max_history frames
        cutoff = fidx - self.max_history
        stale = [eid for eid, h in self._tracks_by_id.items() if not h or h[-1][0] < cutoff]
        for eid in stale:
            self._tracks_by_id.pop(eid, None)
            self._meta_by_id.pop(eid, None)
            self.laws_by_id.pop(eid, None)

        # Zero-watch-phase live learning: start fitting at tick 12 and refit every ~15 frames (~0.5s)
        if fidx >= 12 and (fidx - self._last_learn_frame) >= 15:
            self.learn(min_points=10)

    def _contiguous_array(self, eid: int) -> tuple[np.ndarray, np.ndarray] | None:
        hist = self._tracks_by_id.get(eid)
        if not hist or len(hist) < 8:
            return None
        # Take longest recent nearly-contiguous suffix (gap <= 2 frames)
        start = len(hist) - 1
        while start > 0 and (hist[start][0] - hist[start - 1][0]) <= 2:
            start -= 1
        seg = hist[start:]
        if len(seg) < 8:
            return None
        pts = np.array([[p[1], p[2]] for p in seg], dtype=np.float64)
        base_fidx = self._frame_idx - len(self._key_history)
        k_rows: list[tuple[float, float]] = []
        for fidx, _, _ in seg:
            ki = fidx - base_fidx
            if 0 <= ki < len(self._key_history):
                k_rows.append(self._key_history[ki])
            else:
                k_rows.append((0.0, 0.0))
        return pts, np.asarray(k_rows, dtype=np.float64)

    def learn(self, *, min_points: int = 14, controlled_id: int | None = None) -> dict[int, EntityLaws]:
        """Fit physics laws across all tracked entities (and grouped by color) in ~5-50 ms."""
        dt = self.effective_dt()
        self._last_learn_frame = self._frame_idx
        by_color: dict[str, list[np.ndarray]] = {}
        has_keys = any(abs(kx) > 0.1 or abs(ky) > 0.1 for kx, ky in self._key_history[-120:])

        for eid in list(self._tracks_by_id.keys()):
            packed = self._contiguous_array(eid)
            if packed is None:
                continue
            pts, k_arr = packed
            if len(pts) < min_points:
                continue
            color = (self._meta_by_id.get(eid) or {}).get("color", "obj")
            by_color.setdefault(color, []).append(pts)
            use_keys = k_arr if (controlled_id == eid or (controlled_id is None and has_keys and np.any(k_arr != 0))) else None
            law = learn_laws([pts], width=self.width, height=self.height, dt=dt, keys=use_keys)
            # If keys were supplied but didn't meaningfully drive this entity, refit as autonomous
            if use_keys is not None and float(np.max(np.abs(law.key_per_tick))) < 1.5:
                law = learn_laws([pts], width=self.width, height=self.height, dt=dt, keys=None)
            self.laws_by_id[eid] = law

        for color, tr_list in by_color.items():
            if sum(len(t) for t in tr_list) >= min_points:
                self.laws_by_color[color] = learn_laws(tr_list, width=self.width, height=self.height, dt=dt, keys=None)

        return dict(self.laws_by_id)

    def get_laws(self, eid: int | None = None, *, color: str | None = None) -> EntityLaws:
        if eid is not None and eid in self.laws_by_id:
            return self.laws_by_id[eid]
        if color is not None and color in self.laws_by_color:
            return self.laws_by_color[color]
        if eid is not None:
            c = (self._meta_by_id.get(eid) or {}).get("color")
            if c and c in self.laws_by_color:
                return self.laws_by_color[c]
        return EntityLaws(width=self.width, height=self.height, dt=self.effective_dt())

    def rollout(
        self,
        *,
        entity_id: int | None = None,
        pos: tuple[float, float] | np.ndarray | None = None,
        vel: tuple[float, float] | np.ndarray | None = None,
        key_seq: Any = None,
        steps: int = 30,
        dt: float | None = None,
        laws: EntityLaws | None = None,
    ) -> np.ndarray:
        """Predict future positions `(steps, 2)` or `(steps, B, 2)` under learned physics laws."""
        use_laws = laws if laws is not None else self.get_laws(entity_id)
        if pos is None:
            if entity_id is not None and self._tracks_by_id.get(entity_id):
                _, x0, y0 = self._tracks_by_id[entity_id][-1]
                p_arr = np.array([x0, y0], dtype=np.float64)
            else:
                p_arr = np.array([self.width * 0.5, self.height * 0.5], dtype=np.float64)
        else:
            p_arr = np.asarray(pos, dtype=np.float64)
        if vel is None:
            if entity_id is not None and self._tracks_by_id.get(entity_id):
                packed = self._contiguous_array(entity_id)
                v_arr = law_speed(packed[0], use_laws, dt=dt) if packed is not None else np.zeros(2, dtype=np.float64)
            else:
                v_arr = np.zeros(2, dtype=np.float64)
        else:
            v_arr = np.asarray(vel, dtype=np.float64)

        k_arr: np.ndarray | None = None
        if key_seq is not None:
            if isinstance(key_seq, np.ndarray):
                k_arr = key_seq.astype(np.float64)
            else:
                seq_list = list(key_seq)
                if seq_list and isinstance(seq_list[0], (list, tuple)) and len(seq_list[0]) > 0 and isinstance(seq_list[0][0], (list, tuple, str)):
                    # Batched plans: list of plans -> (steps, B, 2)
                    B = len(seq_list)
                    k_arr = np.zeros((int(steps), B, 2), dtype=np.float64)
                    for bi, plan in enumerate(seq_list):
                        for ti in range(int(steps)):
                            k_arr[ti, bi] = keys_to_axis(plan[min(ti, len(plan) - 1)])
                    if p_arr.ndim == 1:
                        p_arr = np.repeat(p_arr[None, :], B, axis=0)
                    if v_arr.ndim == 1:
                        v_arr = np.repeat(v_arr[None, :], B, axis=0)
                else:
                    k_arr = np.zeros((int(steps), 2), dtype=np.float64)
                    for ti in range(int(steps)):
                        k_arr[ti] = keys_to_axis(seq_list[min(ti, len(seq_list) - 1)]) if seq_list else (0.0, 0.0)
        return ahead(use_laws, p_arr, v_arr, int(steps), key_seq=k_arr, dt=dt)

    def register_prediction(self, entities: list[dict[str, Any]], *, horizon_steps: int = 12) -> None:
        """Store a short-horizon forecast to score against observed reality `horizon_steps` later."""
        if not self.laws_by_id or not entities:
            return
        dt = self.effective_dt()
        h_steps = max(4, int(horizon_steps))
        target_frame = self._frame_idx + h_steps
        preds: dict[int, np.ndarray] = {}
        for e in entities:
            eid = int(e["id"])
            if eid not in self.laws_by_id:
                continue
            law = self.laws_by_id[eid]
            if law.samples < 10:
                continue
            # Skip controlled entities when we don't know future user/reflex key inputs
            if float(np.max(np.abs(law.key_per_tick))) >= 2.0:
                continue
            fut = self.rollout(entity_id=eid, pos=(float(e["x"]), float(e["y"])), steps=h_steps, dt=dt, laws=law)
            preds[eid] = fut[-1]
        if preds:
            self._pending_predictions.append({"target_frame": target_frame, "preds": preds})
            if len(self._pending_predictions) > 24:
                self._pending_predictions = self._pending_predictions[-24:]

    def check_surprise(
        self,
        entities: list[dict[str, Any]],
        *,
        err_thresh_px: float = 34.0,
    ) -> dict[str, Any]:
        """Compare matured mental forecasts against current tracked positions.

        Returns `{surprised, max_err_px, mean_err_px, entity_id, expected, actual, note}` so a
        reflex loop immediately detects broken physics assumptions or unmodeled events.
        """
        cur_by_id = {int(e["id"]): (float(e["x"]), float(e["y"])) for e in entities if e.get("kind") == "dynamic"}
        matured = [p for p in self._pending_predictions if p["target_frame"] <= self._frame_idx]
        self._pending_predictions = [p for p in self._pending_predictions if p["target_frame"] > self._frame_idx]
        # Register a fresh prediction every ~6 frames so monitoring is continuous
        if self._frame_idx % 6 == 0:
            self.register_prediction(entities, horizon_steps=12)

        errs: list[tuple[float, int, tuple[float, float], tuple[float, float]]] = []
        L = np.array([self.width, self.height], dtype=np.float64)
        for item in matured:
            for eid, pred_xy in item["preds"].items():
                if eid not in cur_by_id:
                    continue
                act = np.asarray(cur_by_id[eid], dtype=np.float64)
                diff = np.abs(pred_xy - act)
                law = self.laws_by_id.get(eid)
                if law is not None:
                    for a in range(2):
                        if law.low[a] == "wrap":
                            diff[a] = min(diff[a], L[a] - diff[a])
                err_px = float(math.hypot(float(diff[0]), float(diff[1])))
                errs.append((err_px, eid, (round(float(pred_xy[0]), 1), round(float(pred_xy[1]), 1)), (round(float(act[0]), 1), round(float(act[1]), 1))))

        if not errs:
            return {"surprised": False, "max_err_px": 0.0, "mean_err_px": 0.0, "entity_id": None, "note": ""}

        errs.sort(key=lambda r: r[0], reverse=True)
        max_err, worst_id, exp_xy, act_xy = errs[0]
        mean_err = float(np.mean([r[0] for r in errs]))
        surprised = bool(max_err >= float(err_thresh_px))
        note = (
            f"M{worst_id} diverged {max_err:.1f}px from learned law (expected {exp_xy}, observed {act_xy})"
            if surprised
            else ""
        )
        res = {
            "surprised": surprised,
            "max_err_px": round(max_err, 1),
            "mean_err_px": round(mean_err, 1),
            "entity_id": worst_id,
            "expected": list(exp_xy),
            "actual": list(act_xy),
            "note": note,
        }
        self.last_surprise = res
        return res

    def digest_lines(self, max_items: int = 6) -> list[str]:
        """Concise one-line-per-entity discovered physics laws for LLM visual digests."""
        out: list[str] = []
        for eid, law in sorted(self.laws_by_id.items()):
            if law.samples < 10:
                continue
            color = (self._meta_by_id.get(eid) or {}).get("color", "obj")
            out.append(law.describe(f"M{eid}({color})"))
            if len(out) >= max_items:
                break
        if not out:
            for color, law in sorted(self.laws_by_color.items()):
                if law.samples < 10:
                    continue
                out.append(law.describe(color))
                if len(out) >= max_items:
                    break
        return out
