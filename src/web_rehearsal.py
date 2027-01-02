"""Universal Real-Time Web-Workflow Self-Play Rehearsal Engine (`web_rehearsal.py`).

Enables 100x-500x real-time self-play rehearsal & self-mending for LIVE WEB APPS
(async feeds, near-miss decoys, SPA UID churn, blocking modals, reverted inputs, hidden tabs,
and custom dropdowns) BEFORE touching the live browser.

Zero benchmark/app hardcoding. Drop-in companion to `src/sim_rehearsal.py` and `src/second_life.py`.
"""

from __future__ import annotations

import ast
import collections
import json
import math
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Sequence

from second_life import AppCartographer, SecondLifeExecutor

_ALLOWED_WEB_IMPORTS = frozenset({"re", "math", "json", "collections", "itertools", "functools", "statistics"})
_FORBIDDEN_WEB_CALLS = frozenset({
    "eval", "exec", "compile", "open", "input", "__import__",
    "getattr", "setattr", "delattr", "globals", "locals", "vars", "dir",
    "breakpoint", "help", "memoryview",
})


def validate_web_solver_ast(code: str) -> ast.Module:
    """Air-gap AST validation for web rehearsal solvers (matches live_reflex sandbox contract)."""
    tree = ast.parse(code, mode="exec")
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for al in node.names:
                if al.name.split(".")[0] not in _ALLOWED_WEB_IMPORTS:
                    raise ValueError(f"forbidden_import:{al.name}")
        elif isinstance(node, ast.ImportFrom):
            mod = (node.module or "").split(".")[0]
            if node.level != 0 or mod not in _ALLOWED_WEB_IMPORTS:
                raise ValueError(f"forbidden_from_import:{node.module}")
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            raise ValueError(f"forbidden_dunder_attr:{node.attr}")
        elif isinstance(node, ast.Name) and node.id.startswith("__"):
            raise ValueError(f"forbidden_dunder_name:{node.id}")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in _FORBIDDEN_WEB_CALLS:
                raise ValueError(f"forbidden_call:{node.func.id}")
    return tree


class _WebSynthStop(Exception):
    def __init__(self, status: str, reason: str) -> None:
        super().__init__(reason)
        self.status = status
        self.reason = reason


class _WebOfflineJev:
    """Deterministic fast lexical/token-overlap offline shim for `api.jev` during 500x web rehearsal."""

    available = True

    @staticmethod
    def _overlap(a: str, b: str) -> float:
        ta = set(re.findall(r"[a-z0-9]+", (a or "").lower()))
        tb = set(re.findall(r"[a-z0-9]+", (b or "").lower()))
        if not ta or not tb:
            return 0.0
        return len(ta & tb) / max(1, len(tb))

    def classify_event(self, state: str, *, target_desc: str, decoy_desc: str = "") -> dict[str, Any]:
        pt = self._overlap(state, target_desc)
        pd = self._overlap(state, decoy_desc) if decoy_desc else 0.0
        is_t = pt >= 0.45 and pt > pd + 0.05
        is_d = pd >= 0.40 and not is_t
        return {
            "ok": True,
            "is_target": is_t,
            "is_decoy": is_d,
            "p_target": round(pt, 3),
            "p_decoy": round(pd, 3),
            "choice": "target" if is_t else ("decoy" if is_d else "other"),
        }

    def noul(self, state: str, question: Any, **_kw: Any) -> dict[str, Any]:
        q = str(question) if isinstance(question, str) else " ".join(str(v) for v in dict(question).values())
        p = self._overlap(state, q)
        return {"ok": True, "p": round(p, 3), "yes": p >= 0.45, "no": p < 0.25, "uncertain": 0.25 <= p < 0.45}


class _WebEnvBrowserBridge:
    """Adapts a `WebPracticeEnv` (`reset(seed)`, `step(action)`) to the `LiveBrowser` interface."""

    def __init__(self, env: Any, init_dom: dict[str, Any], *, max_steps: int = 300, max_wall_s: float = 2.0) -> None:
        self._env = env
        self._dom = dict(init_dom)
        self.done_flag = False
        self.won_flag = False
        self.last_status = ""
        self.steps = 0
        self.actions_taken = 0
        self._sim_ms = 0.0
        self._max_steps = max(20, int(max_steps))
        self._deadline = time.monotonic() + float(max_wall_s)
        self._mutations: list[dict[str, Any]] = []
        self._obs_on = False

    def _check(self) -> None:
        if self.done_flag:
            raise _WebSynthStop("page_ended", self.last_status or "env_done")
        if self.steps >= self._max_steps:
            raise _WebSynthStop("timeout", "max_sim_steps")
        if time.monotonic() >= self._deadline:
            raise _WebSynthStop("timeout", "wall_budget")

    def _step(self, action: dict[str, Any], *, count_action: bool = True) -> dict[str, Any]:
        self._check()
        prev_lines = set((self._dom.get("text") or "").splitlines())
        out = self._env.step(action)
        dom_n, done, won = out[0], bool(out[1]), bool(out[2])
        status = str(out[3] if len(out) > 3 else "")
        res_meta = dict(out[4]) if len(out) > 4 and isinstance(out[4], dict) else {"ok": True}
        self._dom = dict(dom_n)
        self.steps += 1
        self._sim_ms += float(action.get("ms", 100.0 if action.get("type") == "tick" else 30.0))
        if count_action:
            self.actions_taken += 1
        if self._obs_on:
            cur_lines = [ln for ln in (self._dom.get("text") or "").splitlines() if ln not in prev_lines]
            for ln in cur_lines:
                self._mutations.append({"kind": "text", "text": ln, "t": self._sim_ms})
        self.done_flag = done
        self.won_flag = self.won_flag or won
        self.last_status = status
        if self.done_flag:
            raise _WebSynthStop("page_ended", status or ("won" if self.won_flag else "over"))
        return res_meta

    def sim_sleep_ms(self, ms: float) -> None:
        ticks = max(1, int(round(max(0.0, float(ms)) / 100.0)))
        for _ in range(ticks):
            self._step({"type": "tick", "ms": 100.0}, count_action=False)

    def install_observer(self) -> dict[str, Any]:
        self._obs_on = True
        return {"ok": True}

    def drain_events(self) -> list[dict[str, Any]]:
        out = list(self._mutations)
        self._mutations.clear()
        return out

    def sense_dom(self) -> dict[str, Any]:
        self._check()
        d = dict(self._dom)
        d.setdefault("elapsed_s", round(self._sim_ms / 1000.0, 3))
        d.setdefault("page_ended", self.done_flag)
        return d

    def hit_test_uid(self, uid: str) -> dict[str, Any]:
        if hasattr(self._env, "hit_test_uid"):
            return dict(self._env.hit_test_uid(uid))
        el = next((e for e in (self._dom.get("elements") or []) if e.get("uid") == uid), None)
        if el is None:
            return {"found": False}
        has_modal = any(e.get("in_modal") for e in (self._dom.get("elements") or []))
        occluded = has_modal and (not el.get("in_modal"))
        return {"found": True, "disabled": bool(el.get("disabled")), "in_viewport": True, "occluded": occluded, "occluder_in_modal": occluded}

    def click_el(self, uid: str) -> dict[str, Any]:
        return self._step({"type": "click_el", "uid": str(uid)})

    def click(self, x: float, y: float, **_kw: Any) -> dict[str, Any]:
        return self._step({"type": "click", "x": float(x), "y": float(y)})

    def fill_el(self, uid: str, value: str, *, submit: bool = False) -> dict[str, Any]:
        return self._step({"type": "fill_el", "uid": str(uid), "value": str(value), "submit": bool(submit)})

    def fill_verify(self, uid: str, value: str, *, blur: bool = True, submit: bool = False) -> dict[str, Any]:
        return self._step({"type": "fill_verify", "uid": str(uid), "value": str(value), "blur": blur, "submit": submit})

    def type_into_focused(self, value: str, *, clear: bool = True, commit_key: str = "Tab") -> dict[str, Any]:
        return self._step({"type": "type_into_focused", "value": str(value), "clear": clear, "commit_key": commit_key})

    def edit_inline_cell(self, uid: str, value: str, *, commit_key: str = "Enter") -> dict[str, Any]:
        return self._step({"type": "edit_inline_cell", "uid": str(uid), "value": str(value), "commit_key": commit_key})

    def select_el(self, uid: str, option: str) -> dict[str, Any]:
        return self._step({"type": "select_el", "uid": str(uid), "value": str(option)})

    def choose_option(self, uid: str, option_pattern: str, *, scroll_steps: int = 16) -> dict[str, Any]:
        return self._step({"type": "choose_option", "uid": str(uid), "value": str(option_pattern)})

    def key(self, name: str, hold_ms: int = 35) -> dict[str, Any]:
        return self._step({"type": "key", "key": str(name), "hold_ms": int(hold_ms)})


class DOMSyntheticAPI:
    """500x real-time `ReflexAPI` shim for rehearsing live web workflows + SecondLife + AppCartographer."""

    def __init__(self, env: Any, init_dom: dict[str, Any], *, max_steps: int = 300, max_wall_s: float = 2.0) -> None:
        self._b = _WebEnvBrowserBridge(env, init_dom, max_steps=max_steps, max_wall_s=max_wall_s)
        self._sl = SecondLifeExecutor(self._b, settle_ms=0, enable_wait_ms=500)
        self.jev = _WebOfflineJev()
        self.logs: list[str] = []
        self.prev_dom: dict[str, Any] = dict(init_dom)
        self._polled_tick = False

    @property
    def elapsed_s(self) -> float:
        return round(self._b._sim_ms / 1000.0, 3)

    @property
    def actions_taken(self) -> int:
        return self._b.actions_taken

    @property
    def won_flag(self) -> bool:
        return self._b.won_flag

    @property
    def last_status(self) -> str:
        return self._b.last_status

    def log(self, msg: Any) -> None:
        self.logs.append(f"[{self.elapsed_s:5.2f}s] {str(msg)[:180]}")
        if len(self.logs) > 40:
            self.logs = self.logs[-40:]

    def sleep(self, ms: float) -> None:
        self._polled_tick = False
        self._b.sim_sleep_ms(ms)

    def dom(self) -> dict[str, Any]:
        if self._polled_tick:
            self._b.sim_sleep_ms(100.0)
        self._polled_tick = True
        return self._b.sense_dom()

    def find(
        self,
        dom: dict[str, Any] | None = None,
        *,
        text: str | None = None,
        role: str | None = None,
        tag: str | None = None,
        near: str | None = None,
        enabled_only: bool = True,
        in_modal: bool | None = None,
    ) -> list[dict[str, Any]]:
        snap = dom if dom is not None else self.dom()
        t_re = re.compile(text, re.I) if text else None
        n_re = re.compile(near, re.I) if near else None
        out = []
        for el in snap.get("elements") or []:
            if enabled_only and el.get("disabled"):
                continue
            if role and (el.get("role") or "").lower() != role.lower():
                continue
            if tag and (el.get("tag") or "").lower() != tag.lower():
                continue
            if in_modal is not None and bool(el.get("in_modal")) != bool(in_modal):
                continue
            if t_re:
                nm = str(el.get("name") or "")
                tx = str(el.get("text") or "")
                vl = str(el.get("value") or "")
                if not (t_re.search(nm) or t_re.search(tx) or t_re.search(vl) or t_re.search(f"{nm} {tx} {vl}")):
                    continue
            if n_re and not n_re.search(f"{el.get('ctx', '')} {el.get('name', '')} {el.get('text', '')}"):
                continue
            out.append(el)
        return out

    def first(self, dom: dict[str, Any] | None = None, **kw: Any) -> dict[str, Any] | None:
        hits = self.find(dom, **kw)
        return hits[0] if hits else None

    def dom_diff(self, prev_dom: dict[str, Any], cur_dom: dict[str, Any]) -> dict[str, Any]:
        prev_l = set((prev_dom.get("text") or "").splitlines())
        cur_l = [ln for ln in (cur_dom.get("text") or "").splitlines() if ln not in prev_l]
        prev_a = set(prev_dom.get("alerts") or [])
        cur_a = [a for a in (cur_dom.get("alerts") or []) if a not in prev_a]
        return {"new_lines": cur_l, "new_alerts": cur_a, "new_elements": [], "enabled_elements": []}

    def map_app(self, *, max_views: int = 8) -> dict[str, Any]:
        self._polled_tick = False
        return AppCartographer.map_app(self._b, max_views=max_views, settle_ms=0)

    def click_el(self, el_or_uid: dict[str, Any] | str) -> dict[str, Any]:
        self._polled_tick = False
        uid = el_or_uid["uid"] if isinstance(el_or_uid, dict) else str(el_or_uid)
        return self._b.click_el(uid)

    def click_verified(self, el_or_uid: dict[str, Any] | str) -> dict[str, Any]:
        self._polled_tick = False
        return self._sl.click_verified(el_or_uid)

    def fill_verified(self, el_or_uid: dict[str, Any] | str, value: str, *, submit: bool = False) -> dict[str, Any]:
        self._polled_tick = False
        return self._sl.fill_verified(el_or_uid, str(value), submit=submit)

    def choose_verified(self, el_or_uid: dict[str, Any] | str, option_pattern: str) -> dict[str, Any]:
        self._polled_tick = False
        return self._sl.choose_verified(el_or_uid, str(option_pattern))

    def click_text(self, pattern: str, **kw: Any) -> dict[str, Any]:
        el = self.first(text=pattern, **kw)
        if el is None:
            return {"ok": False, "reason": f"not_found:{pattern}"}
        return self.click_verified(el)

    def close_modals(self) -> dict[str, Any]:
        self._polled_tick = False
        return self._sl._dismiss_safe_obstruction(self._b.sense_dom(), target_in_modal=False)

    def key(self, name: str, hold_ms: int = 35) -> dict[str, Any]:
        self._polled_tick = False
        return self._b.key(name, hold_ms=hold_ms)

    def done(self, summary: str = "done") -> None:
        raise _WebSynthStop("done", summary)

    def escalate(self, reason: str) -> None:
        raise _WebSynthStop("escalate", reason)


@dataclass
class WebRehearsalResult:
    best_code: str
    best_wins: int
    total_episodes: int
    worlds_built: int
    rounds_run: int
    elapsed_s: float
    sim_speedup_x: float
    history: list[dict[str, Any]] = field(default_factory=list)


def evaluate_web_solver(
    solver_code: str,
    env_factories: list[Callable[[], Any]],
    seeds: list[int],
    *,
    max_steps: int = 240,
) -> list[dict[str, Any]]:
    """Run AST-verified `def solve_web(api):` across all `(world, seed)` pairs at 500x real time."""
    tree = validate_web_solver_ast(solver_code)
    compiled = compile(tree, "<web-rehearsal-solver>", "exec")
    results: list[dict[str, Any]] = []
    for wi, factory in enumerate(env_factories):
        for seed in seeds:
            env = factory()
            init_dom = env.reset(seed)
            api = DOMSyntheticAPI(env, init_dom, max_steps=max_steps, max_wall_s=1.5)
            ns: dict[str, Any] = {
                "__builtins__": {
                    "abs": abs, "all": all, "any": any, "bool": bool, "dict": dict, "enumerate": enumerate,
                    "float": float, "int": int, "isinstance": isinstance, "len": len, "list": list,
                    "max": max, "min": min, "next": next, "range": range, "round": round, "set": set,
                    "sorted": sorted, "str": str, "sum": sum, "tuple": tuple, "zip": zip,
                    "True": True, "False": False, "None": None, "Exception": Exception,
                },
                "re": re, "math": math, "json": json, "collections": collections,
            }
            status = "returned"
            err = ""
            try:
                exec(compiled, ns, ns)
                fn = ns.get("solve_web") or ns.get("run")
                if not callable(fn):
                    raise ValueError("Solver must define solve_web(api) or run(api)")
                fn(api)
            except _WebSynthStop as st:
                status = st.status
                err = st.reason
            except Exception as exc:
                status = "error"
                err = f"{type(exc).__name__}: {exc}"
            results.append({
                "world": wi,
                "seed": seed,
                "won": bool(api.won_flag),
                "status": status,
                "env_status": api.last_status,
                "error": err,
                "sim_s": api.elapsed_s,
                "actions": api.actions_taken,
                "logs": api.logs[-6:],
            })
    return results


def rehearse_web_workflow(
    task_text: str,
    initial_code: str,
    env_factories: list[Callable[[], Any]],
    *,
    solver_mend_fn: Callable[[str], str],
    seeds: Sequence[int] = (0, 1, 2, 3),
    max_rounds: int = 2,
) -> WebRehearsalResult:
    """Monotone 500x self-play rehearsal loop for real-time web workflows."""
    t0 = time.perf_counter()
    best_code = initial_code
    cur_code = initial_code
    best_wins = -1
    history: list[dict[str, Any]] = []
    total_sim_s = 0.0
    total_eps = len(env_factories) * len(seeds)

    for rnd in range(max_rounds + 1):
        eps = evaluate_web_solver(cur_code, env_factories, list(seeds))
        wins = sum(1 for e in eps if e["won"])
        total_sim_s += sum(float(e["sim_s"]) for e in eps)
        history.append({"round": rnd, "wins": wins, "total": total_eps})
        if wins > best_wins:
            best_wins = wins
            best_code = cur_code
        if wins == total_eps or rnd >= max_rounds:
            break
        fails = [e for e in eps if not e["won"]][:4]
        report = "\n".join(
            f"- world={f['world']} seed={f['seed']} status={f['status']} env={f['env_status']} err={f['error']} logs={f['logs']}"
            for f in fails
        )
        mended = solver_mend_fn(
            f"TASK:\n{task_text}\n\nCURRENT CODE:\n{cur_code}\n\n"
            f"WEB REHEARSAL ({wins}/{total_eps} won):\n{report}\n"
            "Fix general SPA/DOM/event handling bugs so it passes all diverse randomized web worlds."
        )
        if mended and mended.strip():
            cur_code = mended.strip()
        else:
            break

    wall_s = max(1e-4, time.perf_counter() - t0)
    return WebRehearsalResult(
        best_code=best_code,
        best_wins=best_wins,
        total_episodes=total_eps,
        worlds_built=len(env_factories),
        rounds_run=len(history) - 1,
        elapsed_s=round(wall_s, 3),
        sim_speedup_x=round(total_sim_s / wall_s, 1),
        history=history,
    )
