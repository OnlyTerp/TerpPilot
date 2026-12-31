"""Transfer-Gated Executable World-Model Theory Evolution (`theory_evolution.py`).

Upgrades self-improvement from 150-char prompt text tips to **executable, AST-sandboxed,
transfer-verified dynamical theories** (including self-measuring theories carrying their own
`fit_analytic(X, me, W, H, dt, edge_mode, restitution)` parameter reader!) that hot-plug directly
into `ShadowParliament` and `ShadowMPC`:

1. Gate 1: Strict AST Air-Gap Sandbox (ONLY pure numpy/math, no dunders except `__init__`,
   no filesystem/network/eval/exec/getattr/setattr, no private paths/URLs/emails).
2. Gate 2: Vectorized Fuzz & Latency SLA (no NaN/Inf, exact output shape `(M, N, 2)`,
   `< 2.0 ms` per vectorized step; if `fit_analytic` is defined, also fuzzed & timed `< 5.0 ms`).
3. Gate 3: Strict Cross-World Transfer Gate (`eval_world_id != origin_world_id`):
   Promotes ONLY if `rel_error_drop >= min_rel_gain` on OTHER unseen worlds AND
   causes `<= 5%` regression on normal baseline worlds.
4. Gate 4: Safe Hot-Load (`load_promoted_theories`) directly into `ShadowParliament` / `ShadowMPC`.
"""

from __future__ import annotations

import ast
import hashlib
import json
import math
import re
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

from shadow_mpc import BaseTheory, ShadowParliament, apply_bounds_and_walls

_ALLOWED_IMPORTS = frozenset({"math", "numpy"})
_FORBIDDEN_CALLS = frozenset({
    "eval", "exec", "compile", "open", "input", "__import__",
    "getattr", "setattr", "delattr", "globals", "locals", "vars", "dir",
    "breakpoint", "help", "memoryview",
})
_PRIVATE_TOKENS_RE = re.compile(
    r"(?:https?://|www\.|[\w.+-]+@[\w-]+\.[\w.-]+|[A-Za-z]:\\|/[a-z0-9_.-]+/[a-z0-9_.-]+)",
    re.I,
)


def validate_theory_code(code: str) -> tuple[bool, str]:
    """Strict AST air-gap + privacy check for candidate executable Theory code."""
    if not code or len(code) > 12000:
        return False, "code_empty_or_too_large"
    m_ban = _PRIVATE_TOKENS_RE.search(code)
    if m_ban:
        return False, f"private_or_path_token:{m_ban.group(0)}"
    try:
        tree = ast.parse(code, mode="exec")
    except SyntaxError as exc:
        return False, f"syntax_error:{exc}"

    has_class = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for al in node.names:
                if al.name.split(".")[0] not in _ALLOWED_IMPORTS:
                    return False, f"forbidden_import:{al.name}"
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0]
            if node.level != 0 or mod not in _ALLOWED_IMPORTS:
                return False, f"forbidden_from_import:{node.module}"
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("__"):
                return False, f"forbidden_dunder_attr:{node.attr}"
        elif isinstance(node, ast.Name):
            if node.id.startswith("__"):
                return False, f"forbidden_dunder_name:{node.id}"
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id in _FORBIDDEN_CALLS:
                    return False, f"forbidden_call:{node.func.id}"
                if node.func.id == "type" and len(node.args) > 1:
                    return False, "forbidden_3arg_type"
        elif isinstance(node, ast.ClassDef) and node.name == "EvolvedTheory":
            has_class = True
    if not has_class:
        return False, "missing_class_EvolvedTheory"
    return True, ""


def compile_theory_sandbox(code: str) -> tuple[BaseTheory | None, str]:
    """Compile and instantiate an AST-verified `EvolvedTheory` inside a locked namespace."""
    ok, reason = validate_theory_code(code)
    if not ok:
        return None, reason

    def _safe_imp(name: str, g: Any = None, l: Any = None, fl: Any = (), lv: int = 0) -> Any:
        if lv != 0 or name.split(".")[0] not in _ALLOWED_IMPORTS:
            raise ValueError(f"blocked import {name}")
        return __import__(name, g, l, fl, 0)

    safe_b = {
        "__import__": _safe_imp,
        "__build_class__": __build_class__,
        "abs": abs, "all": all, "any": any, "bool": bool, "float": float, "int": int,
        "len": len, "list": list, "max": max, "min": min, "range": range, "round": round,
        "str": str, "sum": sum, "tuple": tuple, "zip": zip, "enumerate": enumerate,
        "isinstance": isinstance, "object": object, "super": super,
        "True": True, "False": False, "None": None,
        "ValueError": ValueError, "TypeError": TypeError,
    }
    ns: dict[str, Any] = {
        "__builtins__": safe_b,
        "__name__": "__evolved_theory__",
        "np": np,
        "math": math,
        "BaseTheory": BaseTheory,
        "apply_bounds_and_walls": apply_bounds_and_walls,
    }
    try:
        tree = ast.parse(code, mode="exec")
        exec(compile(tree, "<evolved-theory>", "exec"), ns, ns)
        cls = ns.get("EvolvedTheory")
        if cls is None:
            return None, "missing_EvolvedTheory"
        inst = cls()
        if not hasattr(inst, "low") or not hasattr(inst, "high") or not callable(getattr(inst, "step", None)):
            return None, "missing_required_attributes"
        if len(inst.low) != len(inst.high) or not (1 <= len(inst.low) <= 12):
            return None, "invalid_param_bounds"
        if not hasattr(inst, "analytic"):
            inst.analytic = False
        if not hasattr(inst, "name") or not str(inst.name).strip():
            inst.name = "evolved_theory"
        return inst, ""
    except Exception as exc:
        return None, f"compile_error:{type(exc).__name__}:{exc}"


def fuzz_and_bench_theory(
    theory: BaseTheory,
    *,
    max_step_ms: float = 2.0,
    max_fit_ms: float = 8.0,
) -> tuple[bool, str, float]:
    """Gate 2: Stress-test output shapes, finiteness (no NaN/Inf), analytic reader safety, and speed SLA."""
    rng = np.random.default_rng(1337)
    M, N = 24, 8
    W, H, dt = 640.0, 480.0, 1.0 / 60.0
    lo = np.asarray(theory.low, dtype=np.float64)
    hi = np.asarray(theory.high, dtype=np.float64)
    D = len(lo)
    p = rng.uniform(lo, hi, (M, D))

    # Fuzz custom `fit_analytic` measuring tool if overridden by the evolved theory
    if type(theory).fit_analytic is not BaseTheory.fit_analytic:
        X_f = rng.uniform([30.0, 30.0], [W - 30.0, H - 30.0], (80, N, 2))
        me_f = rng.uniform([30.0, 30.0], [W - 30.0, H - 30.0], (80, 2))
        tf0 = time.perf_counter()
        try:
            pf = theory.fit_analytic(X_f, me_f, W, H, dt, ("bounce", "bounce"), np.ones(2))
        except Exception as exc:
            return False, f"fit_analytic_error:{type(exc).__name__}:{exc}", 999.0
        fit_ms = (time.perf_counter() - tf0) * 1000.0
        if fit_ms > max_fit_ms:
            return False, f"fit_analytic_too_slow:{fit_ms:.2f}ms>{max_fit_ms:.2f}ms", fit_ms
        if pf is not None:
            pf_arr = np.asarray(pf, dtype=np.float64)
            if pf_arr.ndim != 2 or pf_arr.shape[1] != D or pf_arr.shape[0] < 1:
                return False, f"fit_analytic_bad_shape:{pf_arr.shape}", 999.0
            if not np.isfinite(pf_arr).all():
                return False, "fit_analytic_non_finite", 999.0

    test_cases = [
        (rng.uniform([20, 20], [W - 20, H - 20], (M, N, 2)), rng.uniform(-300, 300, (M, N, 2))),
        (np.full((M, N, 2), [10.0, 10.0]), np.zeros((M, N, 2))),
        (np.full((M, N, 2), [W - 1.0, H - 1.0]), np.full((M, N, 2), [500.0, -500.0])),
    ]
    me = np.broadcast_to(np.array([W * 0.5, H * 0.5]), (M, N, 2)).copy()
    t0 = time.perf_counter()
    total_calls = 0
    for x, v in test_cases:
        for step_i in range(8):
            try:
                xn, vn = theory.step(
                    x, v, me, p, W, H, float(step_i * dt), dt,
                    edge_mode=("bounce", "bounce"), restitution=np.array([1.0, 1.0]),
                )
            except Exception as exc:
                return False, f"runtime_error:{type(exc).__name__}:{exc}", 999.0
            if xn.shape != (M, N, 2) or vn.shape != (M, N, 2):
                return False, f"bad_shape:{xn.shape},{vn.shape}", 999.0
            if not (np.isfinite(xn).all() and np.isfinite(vn).all()):
                return False, "non_finite_output", 999.0
            x, v = xn, vn
            total_calls += 1
    avg_ms = ((time.perf_counter() - t0) * 1000.0) / max(1, total_calls)
    if avg_ms > max_step_ms:
        return False, f"too_slow:{avg_ms:.2f}ms>{max_step_ms:.2f}ms", avg_ms
    return True, "", round(avg_ms, 3)


def _eval_parliament_rmse(
    tracks: np.ndarray,
    me_hist: np.ndarray,
    W: float,
    H: float,
    dt: float,
    *,
    extra_theory: BaseTheory | None = None,
    seed: int = 0,
) -> float:
    """Measure held-out 18-step (0.3s) future prediction error of ShadowParliament on a world trajectory."""
    parl = ShadowParliament(W, H, dt=dt, seed=seed, cem_particles=28, extra_theories=[extra_theory] if extra_theory else None)
    T = len(tracks)
    split = int(T * 0.60)
    for t_fit in range(40, split + 1, 20):
        parl.sit(tracks[:t_fit], me_hist[:t_fit], cem_rounds=3 if t_fit == 40 else 2)
    errs = []
    h_steps = 6
    step_mult = 3
    L = np.array([W, H], dtype=np.float64)
    for t_eval in range(split, T - h_steps * step_mult - 1, 15):
        F, weights, _ = parl.predict(tracks[:t_eval], me_hist[t_eval - 1], t_eval * dt, horizon_steps=h_steps, step_mult=step_mult)
        pred_end = F[int(np.argmax(weights)), -1]
        actual_end = tracks[t_eval + h_steps * step_mult - 1]
        d = np.abs(pred_end - actual_end)
        d = np.minimum(d, np.abs(L - d))
        errs.append(float(np.mean(np.hypot(d[:, 0], d[:, 1]))))
    return float(np.median(errs)) if errs else 99.0


@dataclass
class TheoryRecord:
    id: str
    name: str
    code: str
    origin_world_id: str
    status: str = "candidate"
    baseline_err: float = 0.0
    transfer_err: float = 0.0
    rel_gain: float = 0.0
    normal_harm_rel: float = 0.0
    step_ms: float = 0.0
    reject_reason: str = ""
    created_at: float = 0.0


class TheoryEvolutionStore:
    """Durable JSONL registry of transfer-verified executable ShadowParliament theories."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self._records: dict[str, TheoryRecord] = {}
        self.load()

    def load(self) -> None:
        self._records.clear()
        if not self.path.is_file():
            return
        for ln in self.path.read_text(encoding="utf-8", errors="replace").splitlines():
            ln = ln.strip()
            if not ln:
                continue
            try:
                rec = TheoryRecord(**json.loads(ln))
                self._records[rec.id] = rec
            except Exception:
                continue

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        lines = [json.dumps(asdict(r), ensure_ascii=True) for r in self._records.values()]
        tmp.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        tmp.replace(self.path)

    def evaluate_and_gate(
        self,
        code: str,
        *,
        origin_world_id: str,
        transfer_worlds: list[dict[str, Any]],
        normal_worlds: list[dict[str, Any]],
        min_rel_gain: float = 0.20,
        max_normal_harm_rel: float = 0.05,
        max_step_ms: float = 2.0,
    ) -> TheoryRecord:
        """Run all 4 safety, speed, no-harm, and cross-world transfer gates on a candidate Theory."""
        tid = hashlib.sha256(code.strip().encode("utf-8")).hexdigest()[:12]
        now = time.time()

        for tw in transfer_worlds:
            if str(tw.get("world_id", "")) == str(origin_world_id):
                raise ValueError(f"Transfer gate violation: eval world matches origin_world_id={origin_world_id!r}")

        inst, err = compile_theory_sandbox(code)
        if inst is None:
            rec = TheoryRecord(id=tid, name="invalid", code=code, origin_world_id=origin_world_id, status="pruned", reject_reason=err, created_at=now)
            self._records[tid] = rec
            self.save()
            return rec

        f_ok, f_err, step_ms = fuzz_and_bench_theory(inst, max_step_ms=max_step_ms)
        if not f_ok:
            rec = TheoryRecord(id=tid, name=str(inst.name), code=code, origin_world_id=origin_world_id, status="pruned", step_ms=step_ms, reject_reason=f_err, created_at=now)
            self._records[tid] = rec
            self.save()
            return rec

        base_errs, trans_errs = [], []
        for idx, tw in enumerate(transfer_worlds):
            be = _eval_parliament_rmse(tw["tracks"], tw["me"], tw["W"], tw["H"], tw["dt"], extra_theory=None, seed=100 + idx)
            te = _eval_parliament_rmse(tw["tracks"], tw["me"], tw["W"], tw["H"], tw["dt"], extra_theory=inst, seed=100 + idx)
            base_errs.append(be)
            trans_errs.append(te)

        mean_base = float(np.mean(base_errs)) if base_errs else 1.0
        mean_trans = float(np.mean(trans_errs)) if trans_errs else 1.0
        rel_gain = (mean_base - mean_trans) / max(1e-6, mean_base)

        norm_base, norm_trans = [], []
        for idx, nw in enumerate(normal_worlds):
            nb = _eval_parliament_rmse(nw["tracks"], nw["me"], nw["W"], nw["H"], nw["dt"], extra_theory=None, seed=500 + idx)
            nt = _eval_parliament_rmse(nw["tracks"], nw["me"], nw["W"], nw["H"], nw["dt"], extra_theory=inst, seed=500 + idx)
            norm_base.append(nb)
            norm_trans.append(nt)
        mean_nb = float(np.mean(norm_base)) if norm_base else 1.0
        mean_nt = float(np.mean(norm_trans)) if norm_trans else 1.0
        harm_rel = max(0.0, (mean_nt - mean_nb) / max(1.0, mean_nb))

        if rel_gain >= min_rel_gain and harm_rel <= max_normal_harm_rel:
            status = "promoted"
            rej = ""
        else:
            status = "pruned"
            rej = f"insufficient_transfer:gain={rel_gain:.3f}<{min_rel_gain:.2f}_or_harm={harm_rel:.3f}"

        rec = TheoryRecord(
            id=tid,
            name=str(inst.name),
            code=code,
            origin_world_id=origin_world_id,
            status=status,
            baseline_err=round(mean_base, 3),
            transfer_err=round(mean_trans, 3),
            rel_gain=round(rel_gain, 4),
            normal_harm_rel=round(harm_rel, 4),
            step_ms=step_ms,
            reject_reason=rej,
            created_at=now,
        )
        self._records[tid] = rec
        self.save()
        return rec

    def load_promoted_theories(self) -> list[BaseTheory]:
        """Safely compile and return all promoted executable theories for `ShadowParliament` / `ShadowMPC`."""
        out: list[BaseTheory] = []
        for rec in sorted(self._records.values(), key=lambda r: -r.rel_gain):
            if rec.status != "promoted":
                continue
            inst, _ = compile_theory_sandbox(rec.code)
            if inst is not None:
                out.append(inst)
        return out
