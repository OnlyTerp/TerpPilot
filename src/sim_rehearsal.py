"""Cross-Model Synthetic Self-Play Rehearsal Engine (`sim_rehearsal.py`).

Not to be confused with `rehearsal.py`, the practice chat for new users.

100% general, zero benchmark/task hardcoding: given ONLY the user's plain-text task description
before a real-time episode begins, rehearses and debugs a synthesized `calibrate(frame)` +
`solve(api, cfg)` reflex program in pure Python at 100x-500x real time BEFORE touching the live
screen:

1. Cross-Model Practice World Generation: a second model (`world_ask_fn`, distinct from the solver
   model to avoid shared visual/physics blind spots) generates `n_worlds` independent randomized
   synthetic RGB environments implementing `reset(seed) -> frame` and `step(action) -> (frame, done, won, info)`.
   Everything left unspecified by the task text (resolution, color palette, dark/light theme,
   object shapes/outlines, speeds, action latency, decorative HUD) is varied widely per seed.
2. Sandboxed 100x Real-Time Rollout: runs `calibrate(frame0) -> cfg` + `solve(api, cfg)` inside a
   no-network `SyntheticAPI` shim exposing the exact `ReflexAPI` visual/world/PhysicsDream surface.
3. Monotone Self-Mend Loop: feeds the worst failing episodes (exceptions, calibration output, env
   status, and solver logs) back to `solver_ask_fn` to repair generalization & control bugs,
   retaining the highest-scoring AST-validated prelude across all diverse practice worlds.
"""

from __future__ import annotations

import ast
import collections
import functools
import heapq
import itertools
import json
import math
import re
import statistics
import time
import traceback
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np
from PIL import Image

import hyper_world as _hyper_world
import shadow_mpc as _shadow_mpc


WORLD_GEN_PROMPT = """A real-time visual agent is about to perform an interactive canvas task it has never seen.
All that is known is the user's task text:
{task_text}

Write ONE self-contained pure-Python module (using ONLY `np`, `math`, `random`, `collections`) defining a class `PracticeEnv` that simulates a realistic practice version of this task at 30 Hz (dt = 1/30 s).

STRICT REQUIREMENTS:
- Variant focus for this independent practice world: {variant_hint}
- Domain-randomize EVERYTHING not fixed by the task text across `seed` inside `reset(seed)` (so 1 practice world tests wide domain shift with zero extra LLM cost):
  * Frame resolution between 320x240 and 800x600 (H, W, 3) uint8 RGB
  * Background theme (alternate dark, navy, light gray, off-white per seed) and playfield/HUD margins
  * Object RGB colors, sizes, outlines, speeds (0.7x-1.6x), and decorative HUD text/bars
  * Input handling across seeds: test BOTH rising-edge single-tick taps (`key` with short hold) AND held-key polling (`key_down`/`key_up` or `hold_ms >= 50`) so solvers work under either listener style
  * Exact win (`won`) and terminal (`done`) rules matching the task text
- `PracticeEnv` MUST implement:
  * `def reset(self, seed: int) -> np.ndarray:` returns initial `(H, W, 3)` uint8 RGB array
  * `def step(self, action: dict) -> tuple[np.ndarray, bool, bool, str]:`
    `action` is one of:
      - `{{"type": "noop"}}` (advance 1 tick = 1/30s)
      - `{{"type": "key", "key": str, "hold_ms": int}}` (hold key for `max(1, round(hold_ms / 33))` ticks)
      - `{{"type": "key_down", "key": str}}` / `{{"type": "key_up", "key": str}}`
      - `{{"type": "click", "x": float, "y": float}}` (click in frame pixel coordinates, advance 1 tick)
    Returns `(frame_rgb_uint8, done, won, status_str)`.
- Must terminate (`done=True`) cleanly within `max_ticks` (at most 900 ticks = 30s simulated) if not won earlier.
- NEVER import `os`, `sys`, `subprocess`, `socket`, `urllib`, `pathlib`, or `open`, and NEVER use dunders other than `__init__`.

Return ONLY ONE JSON object: {{"env_code": "..."}}."""


MEND_PROMPT = """You wrote a real-time `prelude_code` (`calibrate(frame)` + `solve(api, cfg)`) for a task you will only see live when it starts.
TASK TEXT:
{task_text}

YOUR CURRENT `prelude_code`:
```python
{prelude_code}
```

REHEARSAL RESULTS across {n_worlds} synthetic practice world(s) ({wins}/{total} won; remember the real live screen will differ in colors, sizes, speeds, and row/HUD geometry from practice, so NEVER hardcode practice colors/dimensions — infer layout/laws empirically from live frames & actions, prefer built-in `api.world.step` / `api.cv.diff_blobs` / `api.shadow(W, H, dt=1/30)` over hand-rolled Python flood-fills, and NEVER spin blind: if zero goal progress for >5-6s live or actor tracking fails, immediately call `api.debug_frame(...)` + `api.escalate(...)` while clock remains!):
{failure_report}

Return ONE JSON object with the improved, AST-safe `prelude_code` (no dunders/getattr/setattr/globals/locals/vars; `calibrate(frame)` MUST return a valid `dict` — NEVER stub `return None` — and `solve(api, cfg)` must handle any missing optional cfg keys cleanly):
{{"prelude_code": "..."}}"""


VARIANT_HINTS = (
    "Clean dark-theme geometry with crisp high-contrast sprites, moderate speeds, and offset playfield margins.",
    "Alternative layout and palette (light or muted background, different canvas dimensions, outlined/shaded shapes, slightly faster motion and brief input lag).",
    "Challenging edge-case variation (smaller/larger canvas, decorative non-interactive HUD strip, varied object radii and boundary offsets).",
)


class _SynthStop(Exception):
    def __init__(self, status: str, reason: str) -> None:
        super().__init__(reason)
        self.status = status
        self.reason = reason


class SyntheticAPI:
    """Headless 100x real-time shim matching the visual/world/PhysicsDream surface of `ReflexAPI`."""

    def __init__(
        self,
        env: Any,
        init_frame: np.ndarray,
        vision_kit: Any,
        *,
        max_steps: int = 900,
        max_wall_s: float = 2.5,
    ) -> None:
        self._env = env
        self._frame = np.ascontiguousarray(init_frame[:, :, :3], dtype=np.uint8)
        api_ref = self

        class _SimVisionKit:
            def __getattr__(self, name: str) -> Any:
                return getattr(vision_kit, name)

            def tracker(self, *a: Any, **kw: Any) -> Any:
                tr = vision_kit.tracker(*a, **kw)
                orig_upd = tr.update

                def _sim_upd(blobs: Any, now_s: float | None = None) -> Any:
                    return orig_upd(blobs, now_s=api_ref._sim_t if now_s is None else now_s)

                tr.update = _sim_upd
                return tr

        self.cv = _SimVisionKit()
        self.world = _hyper_world.HyperWorld(step_px=2)
        _orig_world_step = self.world.step

        def _sim_world_step(img: Any, ts: float | None = None, *a: Any, **kw: Any) -> Any:
            return _orig_world_step(img, ts=self._sim_t if ts is None else ts, *a, **kw)

        self.world.step = _sim_world_step  # type: ignore[method-assign]

        class _OfflineJev:
            available = False
            def locate(self, *_a: Any, **_kw: Any) -> dict[str, Any]:
                return {"_ok": False, "_error": "offline_rehearsal"}
            def noul(self, *_a: Any, **_kw: Any) -> dict[str, Any]:
                return {"ok": False, "error": "offline_rehearsal"}
            def choice(self, *_a: Any, **_kw: Any) -> dict[str, Any]:
                return {"ok": False, "error": "offline_rehearsal", "choice": None}
            def classify_event(self, *_a: Any, **_kw: Any) -> dict[str, Any]:
                return {"ok": False, "is_target": False, "is_decoy": False, "choice": None, "p_target": 0.0}
            def score(self, *_a: Any, **_kw: Any) -> dict[str, Any]:
                return {"ok": False, "score": None}
            def ask(self, *_a: Any, **_kw: Any) -> dict[str, Any]:
                return {"ok": False, "answers": {}}

        self.jev: Any = _OfflineJev()
        self.logs: list[str] = []
        self.actions_taken = 0
        self.steps = 0
        self.done_flag = False
        self.won_flag = False
        self.last_status = ""
        self._max_steps = max(30, int(max_steps))
        self._wall_deadline = time.monotonic() + float(max_wall_s)
        self._sim_t = 0.0
        self._dt = 1.0 / 30.0
        self._polled_this_tick = False
        self.prev_dom: dict[str, Any] = {}

    @property
    def elapsed_s(self) -> float:
        return round(self._sim_t, 3)

    @property
    def remaining_s(self) -> float:
        return round(max(0.0, (self._max_steps - self.steps) * self._dt), 3)

    def _check(self) -> None:
        if self.done_flag:
            raise _SynthStop("page_ended", self.last_status or "env_done")
        if self.steps >= self._max_steps:
            raise _SynthStop("timeout", "max_sim_steps")
        if time.monotonic() >= self._wall_deadline:
            raise _SynthStop("timeout", "wall_budget")

    def _advance(self, action: dict[str, Any], n_ticks: int = 1) -> None:
        for i in range(max(1, int(n_ticks))):
            self._check()
            act = action if i == 0 else {"type": "noop"}
            out = self._env.step(act)
            fr, done, won, status = out[0], bool(out[1]), bool(out[2]), str(out[3] if len(out) > 3 else "")
            self._frame = np.ascontiguousarray(np.asarray(fr, dtype=np.uint8)[:, :, :3])
            self.steps += 1
            self._sim_t += self._dt
            self._polled_this_tick = False
            self.done_flag = done
            self.won_flag = self.won_flag or won
            self.last_status = status
            if self.done_flag:
                raise _SynthStop("page_ended", status or ("won" if self.won_flag else "over"))

    def log(self, msg: Any) -> None:
        line = f"[{self.elapsed_s:5.2f}s] {str(msg)[:200]}"
        self.logs.append(line)
        if len(self.logs) > 40:
            self.logs = self.logs[-40:]

    def sleep(self, ms: float) -> None:
        ticks = max(1, int(round(max(0.0, float(ms)) / (self._dt * 1000.0))))
        self._advance({"type": "noop"}, n_ticks=ticks)

    def dom(self) -> dict[str, Any]:
        self._check()
        h, w = self._frame.shape[:2]
        return {
            "url": "synthetic://rehearsal",
            "title": "Rehearsal",
            "vw": w,
            "vh": h,
            "text": self.last_status,
            "alerts": [],
            "elements": [],
            "canvas": {"tag": "canvas", "x": 0, "y": 0, "w": w, "h": h, "cw": w, "ch": h, "area_ratio": 1.0},
            "elapsed_s": self.elapsed_s,
            "page_ended": self.done_flag,
        }

    def frame(
        self,
        *,
        clip: Any = None,
        roi: Any = None,
        canvas_direct: bool = True,
        lossless: bool | None = None,
        allow_canvas_loss: bool = False,
    ) -> tuple[np.ndarray, dict[str, Any]]:
        self._check()
        # Advance 1 simulated 30Hz tick when frame() is polled back-to-back without sleep/action
        if self._polled_this_tick:
            self._advance({"type": "noop"}, n_ticks=1)
        self._polled_this_tick = True
        arr = self._frame
        h, w = arr.shape[:2]
        rx, ry = 0, 0
        if roi is not None:
            try:
                x, y, rw, rh = [int(round(float(v))) for v in roi]
                x = max(0, min(w - 1, x))
                y = max(0, min(h - 1, y))
                arr = arr[y : min(h, y + max(1, rh)), x : min(w, x + max(1, rw))]
                rx, ry = x, y
            except Exception:
                pass
        return arr.copy(), {
            "source": "canvas_roi" if roi is not None else "canvas",
            "canvas_lost": False,
            "origin_x": float(rx),
            "origin_y": float(ry),
            "css_w": float(arr.shape[1]),
            "css_h": float(arr.shape[0]),
            "scale_x": 1.0,
            "scale_y": 1.0,
            "roi_x": rx,
            "roi_y": ry,
            "elapsed_s": self.elapsed_s,
            "capture_ms": 0.1,
        }

    def find(self, dom: Any = None, **_kw: Any) -> list[dict[str, Any]]:
        return []

    def first(self, dom: Any = None, **_kw: Any) -> dict[str, Any] | None:
        return None

    def click_text(self, pattern: str, **_kw: Any) -> dict[str, Any]:
        return {"ok": False, "reason": "not_found"}

    def click_el(self, el_or_uid: Any) -> dict[str, Any]:
        return {"ok": False, "reason": "not_found"}

    def close_modals(self, **_kw: Any) -> dict[str, Any]:
        return {"ok": True, "closed": False, "remaining_modal_els": 0}

    def dom_diff(self, _prev: Any, _cur: Any, **_kw: Any) -> dict[str, Any]:
        return {"new_lines": [], "new_alerts": [], "new_elements": [], "enabled_elements": []}

    def install_observer(self) -> dict[str, Any]:
        return {"ok": True}

    def drain_events(self) -> list[dict[str, Any]]:
        return []

    def wait_mutation(self, timeout_s: float = 1.0, **_kw: Any) -> None:
        self.sleep(min(float(timeout_s) * 1000.0, 200.0))
        return None

    def wait_event(self, prev_dom: Any, timeout_s: float = 1.0, **_kw: Any) -> tuple[dict[str, Any], dict[str, Any]]:
        self.sleep(min(float(timeout_s) * 1000.0, 200.0))
        return self.dom(), {"new_lines": [], "new_alerts": [], "new_elements": [], "enabled_elements": []}

    def wait_until(self, predicate: Any, timeout_s: float = 1.0, poll_ms: int = 60) -> Any:
        steps = max(1, int(round(min(float(timeout_s), 5.0) * 1000.0 / max(15, int(poll_ms)))))
        for _ in range(steps):
            val = predicate(self.dom())
            if val:
                return val
            self.sleep(poll_ms)
        return None

    def canvas_box(self) -> dict[str, Any]:
        h, w = self._frame.shape[:2]
        return {"tag": "canvas", "x": 0, "y": 0, "w": w, "h": h, "cw": w, "ch": h, "area_ratio": 1.0}

    def focus_canvas(self) -> dict[str, Any]:
        return {"ok": True}

    def mouse_move(self, x: float, y: float) -> dict[str, Any]:
        return {"ok": True}

    def drag(self, x1: float, y1: float, x2: float, y2: float, steps: int = 8) -> dict[str, Any]:
        self.actions_taken += 1
        self._advance({"type": "click", "x": float(x2), "y": float(y2)})
        return {"ok": True}

    def drag_canvas(self, x1: float, y1: float, x2: float, y2: float, meta: dict[str, Any] | None = None, *, steps: int = 8) -> dict[str, Any]:
        return self.drag(x1, y1, x2, y2, steps=steps)

    def scroll(self, x: float, y: float, dx: float = 0, dy: float = 300) -> dict[str, Any]:
        self.actions_taken += 1
        self._advance({"type": "noop"})
        return {"ok": True}

    def type_text(self, text: str) -> dict[str, Any]:
        self.actions_taken += 1
        self._advance({"type": "noop"})
        return {"ok": True}

    def signal(self, reason: str, data: Any = None) -> None:
        raise _SynthStop("escalate", str(reason))

    def click(self, x: float, y: float, *, button: str = "left", count: int = 1) -> dict[str, Any]:
        self.actions_taken += 1
        self._advance({"type": "click", "x": float(x), "y": float(y)})
        return {"ok": True}

    def click_canvas(self, cx: float, cy: float, meta: dict[str, Any] | None = None, **kwargs: Any) -> dict[str, Any]:
        return self.click(cx, cy)

    def hover_canvas(self, cx: float, cy: float, meta: dict[str, Any] | None = None) -> dict[str, Any]:
        return {"ok": True}

    def key(self, name: str, hold_ms: int = 45) -> dict[str, Any]:
        self.actions_taken += 1
        self.world.dream.press_key(name)
        try:
            self._advance({"type": "key", "key": str(name), "hold_ms": int(hold_ms)})
        finally:
            self.world.dream.release_key(name)
        return {"ok": True}

    def key_down(self, name: str) -> dict[str, Any]:
        self.actions_taken += 1
        self.world.dream.press_key(name)
        self._advance({"type": "key_down", "key": str(name)})
        return {"ok": True}

    def key_up(self, name: str) -> dict[str, Any]:
        self.world.dream.release_key(name)
        self._advance({"type": "key_up", "key": str(name)})
        return {"ok": True}

    def key_hold(self, name: str, hold_ms: int) -> dict[str, Any]:
        return self.key(name, hold_ms=hold_ms)

    def keys_burst(self, keys: list[str], hold_ms: int = 35, gap_ms: int = 18) -> dict[str, Any]:
        for k in list(keys)[:40]:
            self.key(k, hold_ms=hold_ms)
        return {"ok": True}

    def dream(self, key_seq: Any = None, **kwargs: Any) -> np.ndarray:
        return self.world.dream.rollout(key_seq=key_seq, **kwargs)

    def dream_surprise(self, *, err_thresh_px: float = 34.0) -> dict[str, Any]:
        ents = [tr.to_dict() for tr in self.world._tracks.values()]
        return self.world.dream.check_surprise(ents, err_thresh_px=err_thresh_px)

    def shadow(
        self,
        width: float = 800.0,
        height: float = 600.0,
        *,
        dt: float = 1.0 / 30.0,
        risk_aversion: float = 0.35,
        theories_file: Any = None,
    ) -> _shadow_mpc.ShadowMPC:
        return _shadow_mpc.ShadowMPC(
            width,
            height,
            dt=dt,
            risk_aversion=risk_aversion,
            theories_file=theories_file,
        )

    def debug_frame(self, img: np.ndarray, **kwargs: Any) -> dict[str, Any]:
        return {"ok": True}

    def escalate(self, reason: str = "") -> None:
        raise _SynthStop("escalate", str(reason))

    def done(self, summary: str = "") -> None:
        raise _SynthStop("done", str(summary))


def _compile_practice_env(env_code: str, validate_ast_fn: Callable[..., ast.Module], safe_builtins_fn: Callable[..., dict[str, Any]]) -> Any:
    """Validate and instantiate a `PracticeEnv` class inside a restricted sandbox namespace."""
    import builtins as _builtins
    import random as _random

    tree = validate_ast_fn(env_code, require_run=False)
    sb = dict(safe_builtins_fn(lambda *a, **kw: None))
    sb["__build_class__"] = _builtins.__build_class__
    sb["object"] = object
    ns: dict[str, Any] = {
        "__builtins__": sb,
        "__name__": "__rehearsal_env__",
        "np": np,
        "math": math,
        "random": _random,
        "re": re,
        "collections": collections,
        "heapq": heapq,
        "itertools": itertools,
        "functools": functools,
        "statistics": statistics,
        "json": json,
    }
    exec(compile(tree, "<terppilot-practice-env>", "exec"), ns, ns)
    cls: Any = ns.get("PracticeEnv")
    if cls is None or not callable(cls):
        raise ValueError("Practice world did not define PracticeEnv class")
    # Quick smoke test on 2 seeds with noop/random ticks
    env: Any = cls()
    fr0 = np.asarray(env.reset(0), dtype=np.uint8)
    if fr0.ndim != 3 or fr0.shape[2] < 3 or fr0.shape[0] < 32 or fr0.shape[1] < 32:
        raise ValueError(f"Invalid reset() frame shape: {fr0.shape}")
    out = env.step({"type": "noop"})
    if not isinstance(out, tuple) or len(out) < 3:
        raise ValueError("step() must return (frame, done, won, status)")
    if bool(out[1]):
        raise ValueError("PracticeEnv terminated immediately on tick 0 noop")
    return cls


class _SimTime:
    """Virtual 30 Hz simulated clock for 500x-speed rehearsal so `time.time()`/`monotonic()`/`sleep()` match simulated physics."""

    def __init__(self, api: SyntheticAPI) -> None:
        self._api = api
        self._epoch = 1_700_000_000.0

    def time(self) -> float:
        return self._epoch + self._api._sim_t

    def monotonic(self) -> float:
        return self._api._sim_t

    def perf_counter(self) -> float:
        return self._api._sim_t

    def sleep(self, secs: float) -> None:
        self._api.sleep(max(0.0, float(secs)) * 1000.0)


def evaluate_prelude_on_env(
    prelude_code: str,
    env_cls: Any,
    seeds: list[int],
    *,
    validate_ast_fn: Callable[..., ast.Module],
    safe_builtins_fn: Callable[..., dict[str, Any]],
    vision_kit: Any,
    max_steps: int = 600,
    max_wall_per_seed_s: float = 2.0,
) -> list[dict[str, Any]]:
    """Run `calibrate(frame0) -> solve(api, cfg)` across `seeds` on one `PracticeEnv` at 100x+ speed."""
    ptree = validate_ast_fn(prelude_code, require_run=False)
    compiled = compile(ptree, "<terppilot-rehearsal-prelude>", "exec")
    results: list[dict[str, Any]] = []
    for seed in seeds:
        rec: dict[str, Any] = {"seed": seed, "won": False, "done": False, "status": "", "steps": 0, "actions": 0, "error": "", "logs": []}
        try:
            env = env_cls()
            fr0 = np.asarray(env.reset(int(seed)), dtype=np.uint8)[:, :, :3]
            api = SyntheticAPI(env, fr0, vision_kit, max_steps=max_steps, max_wall_s=max_wall_per_seed_s)
            ns: dict[str, Any] = {
                "__builtins__": safe_builtins_fn(api.log),
                "np": np,
                "math": math,
                "re": re,
                "time": _SimTime(api),
                "collections": collections,
                "heapq": heapq,
                "itertools": itertools,
                "functools": functools,
                "statistics": statistics,
                "json": json,
                "Image": Image,
                "VisionKit": vision_kit,
            }
            exec(compiled, ns, ns)
            cal_fn = ns.get("calibrate")
            solve_fn = ns.get("solve")
            if not callable(solve_fn):
                raise ValueError("prelude_code missing callable solve(api, cfg)")
            cfg = cal_fn(fr0.copy()) if callable(cal_fn) else {}
            rec["cfg_ok"] = isinstance(cfg, dict)
            if not isinstance(cfg, dict):
                rec["error"] = f"calibrate returned {type(cfg).__name__}"
                results.append(rec)
                continue
            try:
                solve_fn(api, cfg)
            except _SynthStop as st:
                rec["stop_status"] = st.status
                rec["stop_reason"] = st.reason[:140]
            rec["won"] = bool(api.won_flag)
            rec["done"] = bool(api.done_flag)
            rec["status"] = api.last_status[:160]
            rec["steps"] = api.steps
            rec["actions"] = api.actions_taken
            rec["logs"] = api.logs[-6:]
            if not rec["won"]:
                try:
                    rec["shape"] = [int(fr0.shape[0]), int(fr0.shape[1])]
                    diff_m = np.abs(api._frame.astype(np.int16) - fr0.astype(np.int16)).max(axis=2) > 18
                    chg = int(diff_m.sum())
                    rec["changed_px"] = chg
                    if chg > 0:
                        ys, xs = np.nonzero(diff_m)
                        rec["diff_center"] = [round(float(xs.mean()), 1), round(float(ys.mean()), 1)]
                except Exception:
                    pass
        except Exception as exc:
            tb = traceback.format_exc().splitlines()[-3:]
            rec["error"] = f"{type(exc).__name__}: {exc} | {' / '.join(tb)}"[:240]
        results.append(rec)
    return results


@dataclass
class RehearsalResult:
    best_code: str
    best_wins: int
    total_episodes: int
    worlds_built: int
    rounds_run: int
    history: list[dict[str, Any]] = field(default_factory=list)
    world_errors: list[str] = field(default_factory=list)
    elapsed_s: float = 0.0


def build_practice_worlds(
    task_text: str,
    *,
    world_ask_fn: Callable[[str], str] | None = None,
    world_ask_factory: Callable[[int], Callable[[str], str]] | None = None,
    extract_json_fn: Callable[[str], dict[str, Any] | None],
    validate_ast_fn: Callable[..., ast.Module],
    safe_builtins_fn: Callable[..., dict[str, Any]],
    n_worlds: int = 1,
    max_attempts: int = 2,
    deadline: float | None = None,
) -> tuple[list[Any], list[str]]:
    """Build `n_worlds` independent synthetic `PracticeEnv` classes (can run in parallel with Pre-Flight)."""
    from concurrent.futures import ThreadPoolExecutor

    nw = max(1, int(n_worlds))
    env_classes: list[Any] = []
    world_errors: list[str] = []

    def _build_one(wi: int) -> tuple[Any | None, list[str]]:
        errs: list[str] = []
        hint = VARIANT_HINTS[wi % len(VARIANT_HINTS)]
        prompt = WORLD_GEN_PROMPT.format(task_text=task_text, variant_hint=hint)
        ask_fn = world_ask_factory(wi) if world_ask_factory is not None else world_ask_fn
        if ask_fn is None:
            return None, [f"w{wi}:no_world_ask_fn"]
        for att in range(max(1, int(max_attempts))):
            if att > 0 and deadline is not None and (deadline - time.monotonic()) < 10.0:
                break
            try:
                raw = ask_fn(prompt)
                obj = extract_json_fn(raw)
                ecode = str((obj or {}).get("env_code") or "").strip()
                if not ecode:
                    errs.append(f"w{wi}:empty_env_code")
                    continue
                cls = _compile_practice_env(ecode, validate_ast_fn, safe_builtins_fn)
                return cls, errs
            except Exception as exc_w:
                errs.append(f"w{wi}:{type(exc_w).__name__}:{str(exc_w)[:140]}")
        return None, errs

    if world_ask_factory is not None and nw > 1:
        with ThreadPoolExecutor(max_workers=min(nw, 4)) as pool:
            for cls, errs in pool.map(_build_one, range(nw)):
                world_errors.extend(errs)
                if cls is not None:
                    env_classes.append(cls)
    else:
        for wi in range(nw):
            cls, errs = _build_one(wi)
            world_errors.extend(errs)
            if cls is not None:
                env_classes.append(cls)
    return env_classes, world_errors


def rehearse_prelude(
    task_text: str,
    initial_prelude: str,
    *,
    solver_ask_fn: Callable[[str], str],
    world_ask_fn: Callable[[str], str] | None = None,
    world_ask_factory: Callable[[int], Callable[[str], str]] | None = None,
    extract_json_fn: Callable[[str], dict[str, Any] | None],
    validate_ast_fn: Callable[..., ast.Module],
    safe_builtins_fn: Callable[..., dict[str, Any]],
    vision_kit: Any,
    n_worlds: int = 1,
    seeds_per_world: int = 4,
    max_rounds: int = 2,
    max_steps: int = 600,
    pre_built_envs: list[Any] | None = None,
    pre_built_errors: list[str] | None = None,
    max_wall_s: float | None = None,
) -> RehearsalResult:
    """Cross-model synthetic self-play rehearsal from `task_text` alone before Start.

    Supports `pre_built_envs` (generated concurrently with Pre-Flight for 2x speedup) and a hard
    `max_wall_s` wall-clock deadline so live execution always starts on time.
    """
    t0 = time.monotonic()
    wall_deadline = (t0 + float(max_wall_s)) if max_wall_s is not None else None
    if pre_built_envs is not None:
        env_classes = list(pre_built_envs)
        world_errors = list(pre_built_errors or [])
    else:
        env_classes, world_errors = build_practice_worlds(
            task_text,
            world_ask_fn=world_ask_fn,
            world_ask_factory=world_ask_factory,
            extract_json_fn=extract_json_fn,
            validate_ast_fn=validate_ast_fn,
            safe_builtins_fn=safe_builtins_fn,
            n_worlds=n_worlds,
            deadline=wall_deadline,
        )

    if not env_classes:
        return RehearsalResult(
            best_code=initial_prelude,
            best_wins=0,
            total_episodes=0,
            worlds_built=0,
            rounds_run=0,
            world_errors=world_errors,
            elapsed_s=round(time.monotonic() - t0, 2),
        )

    cur_code = initial_prelude
    best_code = initial_prelude
    best_wins = -1
    total_ep = len(env_classes) * max(1, int(seeds_per_world))
    history: list[dict[str, Any]] = []

    for rnd in range(max(1, int(max_rounds)) + 1):
        all_res: list[dict[str, Any]] = []
        wins = 0
        for wi, cls in enumerate(env_classes):
            seeds = [100 * rnd + 17 * wi + s for s in range(max(1, int(seeds_per_world)))]
            wres = evaluate_prelude_on_env(
                cur_code,
                cls,
                seeds,
                validate_ast_fn=validate_ast_fn,
                safe_builtins_fn=safe_builtins_fn,
                vision_kit=vision_kit,
                max_steps=max_steps,
            )
            for r in wres:
                r["world"] = wi
                if r["won"]:
                    wins += 1
            all_res.extend(wres)

        uniq_errs = []
        for r in all_res:
            if r["error"] and r["error"] not in uniq_errs:
                uniq_errs.append(r["error"])
        history.append({
            "round": rnd,
            "wins": wins,
            "total": total_ep,
            "errors": sum(1 for r in all_res if r["error"]),
            "sample_errors": uniq_errs[:2],
        })
        if wins > best_wins:
            best_wins = wins
            best_code = cur_code
        # Stop early once solver wins >=85% across all diverse practice worlds or wall-clock budget exhausted
        if wins >= math.ceil(total_ep * 0.85) or rnd >= int(max_rounds):
            break
        if wall_deadline is not None and (wall_deadline - time.monotonic()) < 10.0:
            break

        fails = [r for r in all_res if not r["won"]]
        fails.sort(key=lambda r: (0 if r["error"] else 1, r["actions"]))
        report_lines = [json.dumps(r)[:650] for r in fails[:5]]
        if wins == 0 and all(r.get("error") == "calibrate_returned_none" for r in all_res):
            report_lines.insert(
                0,
                "CRITICAL: `calibrate(frame)` returned None on every seed so `solve(api, cfg)` NEVER RAN! "
                "NEVER stub `return None` — make `calibrate(frame)` dynamically infer colors/geometry from `frame` "
                "or return `{'self_ground': True}` so `solve(api, cfg)` discovers entities and controls live in the first 0.4s!",
            )
        elif len(history) >= 2 and max(h["wins"] for h in history[-2:]) <= max(1, total_ep // 6):
            report_lines.insert(
                0,
                "PARADIGM RESET REQUIRED: Two consecutive rounds stayed stagnant at near-zero wins. "
                "DO NOT make minor parameter tweaks to the same failing heuristic — rethink the perception and control "
                "strategy from scratch using empirical motion-diff (`api.world.step` / `api.cv.diff_blobs`), `api.world.probe_action`, "
                "`api.shadow(...)` (online physics + risk-averse MPC), and adaptive online feedback from score/HUD/outcome changes!",
            )
        mend_prompt = MEND_PROMPT.format(
            task_text=task_text,
            prelude_code=cur_code[:28000],
            n_worlds=len(env_classes),
            wins=wins,
            total=total_ep,
            failure_report="\n".join(report_lines),
        )
        try:
            raw_mend = solver_ask_fn(mend_prompt)
            obj_m = extract_json_fn(raw_mend)
            cand = str((obj_m or {}).get("prelude_code") or "").strip()
            if cand:
                validate_ast_fn(cand, require_run=False)
                cur_code = cand
            else:
                break
        except Exception:
            break

    return RehearsalResult(
        best_code=best_code,
        best_wins=max(0, best_wins),
        total_episodes=total_ep,
        worlds_built=len(env_classes),
        rounds_run=len(history),
        history=history,
        world_errors=world_errors,
        elapsed_s=round(time.monotonic() - t0, 2),
    )
