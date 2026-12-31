"""Quick Hands (TP-72): sandboxed reactive watcher programs that watch the screen and react
in milliseconds without waiting on a model round trip.

Directly answers Personal Agent OS's #1 Realtime-Bench 1.5 pattern ("small programs that watch
the screen and react in a fraction of a second") — on Windows, macOS, and Linux — while
preserving TerpPilot's hard deterministic safety invariants:
  1. Watcher code runs inside `hybrid_code.run_sandbox` (AST-allowlisted, zero imports/IO/dunders,
     fuel-bounded, wall-clock bounded).
  2. Every action emitted by a watcher is checked by code (`hybrid_safety.guard_check` + `effects`).
  3. Consequential actions (send, buy/pay, delete, refund, security prompts, file writes) can
     NEVER bypass TerpPilot's human approval gate.
  4. Built-in repeat-fire guard (never double-clicks an unchanged surface) and instant stop/preemption.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import time
from typing import Any, Callable

import hybrid_code
import hybrid_safety
import hybrid_sense


@dataclass(frozen=True)
class WatcherRule:
    """A single sandboxed screen-watcher program compiled once per task."""

    id: str
    description: str
    code: str  # Pure Python snippet using `surface`, `tick`, `elapsed_ms`, `state` -> sets `result`
    surface_name: str = "active"
    poll_ms: int = 25
    timeout_s: float = 10.0
    max_triggers: int = 1
    max_steps: int = 25_000
    cooldown_s: float = 3.0  # Repeat-click protection on unchanged surface


@dataclass
class QuickHandsResult:
    status: str  # "done" | "timeout" | "stopped" | "declined" | "failed"
    rule_id: str
    triggers: int = 0
    ticks: int = 0
    model_calls: int = 0  # Always 0 inside the reactive loop
    first_reaction_ms: float | None = None
    total_ms: float = 0.0
    why: str = ""
    actions: list[dict[str, Any]] = field(default_factory=list)


def _surface_snapshot(surface: hybrid_sense.Surface) -> tuple[dict[str, Any], str]:
    """Build a plain taint-tracked dict for the sandbox plus a deterministic screen fingerprint."""
    rows = [{k: v.value for k, v in r.items()} for r in surface.rows()]
    controls = [
        {
            "id": c.id,
            "role": c.role,
            "name": c.name or c.aria_hint,
            "value": "" if c.is_password else c.value,
            "enabled": c.enabled,
            "near": c.near,
            "modal": c.in_modal,
            "shadow": bool(c.shadow_host),
            "bbox": list(c.bbox) if c.bbox else None,
        }
        for c in surface.controls
    ]
    overlays = [{"kind": o.kind, "title": o.title, "text": o.text, "dismiss_id": o.dismiss_control_id} for o in surface.overlays]
    visuals = [{"id": v.id, "label": v.label, "color": v.color, "bbox": list(v.bbox)} for v in surface.visuals]
    data = {
        "kind": surface.kind,
        "app": surface.app,
        "title": surface.title,
        "url": surface.url,
        "rows": rows,
        "controls": controls,
        "overlays": overlays,
        "visuals": visuals,
    }
    h = hashlib.blake2b(digest_size=12)
    h.update(f"{surface.title}|{surface.url}|{len(rows)}|{len(controls)}".encode("utf-8", "ignore"))
    for c in controls[:120]:
        h.update(f"|{c['id']}:{c['name']}:{c['value']}:{c['enabled']}".encode("utf-8", "ignore"))
    for r in rows[:80]:
        h.update(f"|{sorted(r.items())}".encode("utf-8", "ignore"))
    for o in overlays[:10]:
        h.update(f"|O:{o['kind']}:{o['title']}".encode("utf-8", "ignore"))
    return data, h.hexdigest()


class QuickHands:
    """Sub-50ms sandboxed reactive watcher runner wrapped inside TerpPilot's safety kernel."""

    def __init__(
        self,
        *,
        world,
        ask: Callable[[str, dict[str, Any]], bool] | None = None,
        goal: str = "",
        stop: Callable[[], bool] | None = None,
        clock=time,
    ):
        self.world = world
        self.ask = ask or (lambda *_args: False)
        self.goal = goal
        self.stop = stop or (lambda: False)
        self.clock = clock

    def run(self, rule: WatcherRule) -> QuickHandsResult:
        # Validate sandbox AST up front before entering the watch loop
        hybrid_code.validate_ast(rule.code)
        started = float(self.clock.perf_counter())
        deadline = started + float(rule.timeout_s)
        res = QuickHandsResult(status="timeout", rule_id=rule.id)
        state: dict[str, Any] = {}
        last_fire: dict[tuple[str, str], tuple[float, str]] = {}
        poll_s = max(0.001, float(rule.poll_ms) / 1000.0)

        while True:
            if self.stop():
                res.status = "stopped"
                res.why = "stopped by user"
                break
            now = float(self.clock.perf_counter())
            if now >= deadline:
                res.status = "timeout"
                res.why = f"watcher '{rule.id}' timed out after {rule.timeout_s:.1f}s without reaching {rule.max_triggers} triggers"
                break

            res.ticks += 1
            t_tick = float(self.clock.perf_counter())
            surface = self.world.sense(rule.surface_name)
            surf_data, fp = _surface_snapshot(surface)
            elapsed_ms = round((t_tick - started) * 1000.0, 2)

            try:
                out = hybrid_code.run_compute(
                    rule.code,
                    {"surface": surf_data, "tick": res.ticks, "elapsed_ms": elapsed_ms, "state": state},
                    max_steps=rule.max_steps,
                    max_seconds=0.25,
                )
            except hybrid_code.SandboxError as exc:
                res.status = "failed"
                res.why = f"watcher sandbox error: {exc}"
                break

            action = hybrid_safety.unwrap(out.value)
            if action is None or action is False:
                if float(self.clock.perf_counter()) + poll_s < deadline:
                    self.clock.sleep(poll_s)
                else:
                    self.clock.sleep(max(0.0, deadline - float(self.clock.perf_counter())))
                continue

            if not isinstance(action, dict):
                res.status = "failed"
                res.why = f"watcher must return None or an action dict, got {type(action).__name__}"
                break

            # Allow watcher to update its local scratchpad dictionary explicitly
            if isinstance(action.get("state"), dict):
                state = dict(action["state"])

            do = str(action.get("do") or "")
            if do == "done":
                res.status = "done"
                res.why = str(action.get("why") or "condition met")
                break
            if do == "notify":
                react_ms = round((float(self.clock.perf_counter()) - t_tick) * 1000.0, 2)
                if res.first_reaction_ms is None:
                    res.first_reaction_ms = react_ms
                res.triggers += 1
                res.actions.append({"do": "notify", "text": str(action.get("text") or ""), "reaction_ms": react_ms})
                if res.triggers >= rule.max_triggers:
                    res.status = "done"
                    break
                continue

            if do not in ("press", "visual_click", "fill"):
                res.status = "failed"
                res.why = f"unsupported watcher action {do!r}"
                break

            target = str(action.get("target") or "")
            near = str(action.get("near") or "")
            if not target:
                res.status = "failed"
                res.why = f"watcher action {do!r} missing 'target'"
                break

            # Repeat-fire guard on unchanged surface (TP-81 inside watchers)
            fire_key = (do, f"{target}|{near}")
            prev = last_fire.get(fire_key)
            if prev is not None and prev[1] == fp and (float(self.clock.perf_counter()) - prev[0]) < rule.cooldown_s:
                self.clock.sleep(poll_s)
                continue

            # Resolve target via multi-modal grounding
            try:
                match = hybrid_sense.resolve_target(surface, target, near=near)
            except (hybrid_sense.TargetNotFound, hybrid_sense.AmbiguousTarget) as exc:
                res.status = "failed"
                res.why = f"watcher target resolution failed: {exc}"
                break

            is_pwd = bool(match.control and match.control.is_password)
            label = (match.control.name or match.control.aria_hint) if match.control else (match.visual.label if match.visual else target)
            verdict = hybrid_safety.guard_action(
                do,
                {"target": target, "text": action.get("text", "")},
                target_label=label,
                surface_title=surface.title,
                is_password=is_pwd,
            )
            if not verdict.allow:
                res.status = "failed"
                res.why = verdict.why
                break
            if verdict.need_approval:
                what = f'Watcher "{rule.id}": {do} "{label}"'
                approved = bool(self.ask(what, {"rule": rule.id, "do": do, "target": label, "surface": surface.title, "reason": verdict.why}))
                if not approved:
                    res.status = "declined"
                    res.why = f"user declined consequential watcher action ({label})"
                    break

            # Dispatch directly through world without any model round trip
            if self.stop():
                res.status = "stopped"
                res.why = "stopped before dispatch"
                break
            if match.control is not None:
                target_id: Any = match.control.id
                if match.control.bbox:
                    bx, by, bw, bh = match.control.bbox
                    cx, cy = bx + bw // 2, by + bh // 2
                else:
                    cx, cy = None, None
                resolved: dict[str, Any] = {"tier": match.tier, "id": target_id, "label": label}
                if cx is not None and cy is not None:
                    resolved["x"], resolved["y"] = cx, cy
            elif match.visual is not None:
                target_id = match.visual.id
                cx, cy = match.visual.center
                resolved = {"tier": match.tier, "visual_id": target_id, "label": label, "x": cx, "y": cy}
            else:
                res.status = "failed"
                res.why = f"watcher could not ground target {target!r}"
                break
            if do in ("press", "visual_click"):
                ok = self._dispatch_press(rule.surface_name, resolved, do=do)
            else:
                ok = self._dispatch_fill(rule.surface_name, resolved, str(action.get("text") or ""))
            react_ms = round((float(self.clock.perf_counter()) - t_tick) * 1000.0, 2)
            if res.first_reaction_ms is None:
                res.first_reaction_ms = react_ms
            if not ok:
                res.status = "failed"
                res.why = f"watcher dispatch failed for {do}({label!r})"
                break

            last_fire[fire_key] = (float(self.clock.perf_counter()), fp)
            res.triggers += 1
            res.actions.append({"do": do, "target": label, "tier": match.tier, "x": resolved.get("x"), "y": resolved.get("y"), "reaction_ms": react_ms})
            if res.triggers >= rule.max_triggers:
                res.status = "done"
                break

        res.total_ms = round((float(self.clock.perf_counter()) - started) * 1000.0, 2)
        return res

    def _dispatch_press(self, surface_name: str, resolved: dict[str, Any], *, do: str) -> bool:
        route = self.world.make_route() if hasattr(self.world, "make_route") else None
        if route is None:
            return False
        step_obj = type("_WStep", (), {"id": "qh", "do": do})()
        ack = route.act(step_obj, {"surface": surface_name, "resolved": resolved}, f"qh-{time.time_ns()}")
        return getattr(ack, "status", "") == "ok"

    def _dispatch_fill(self, surface_name: str, resolved: dict[str, Any], text: str) -> bool:
        if hasattr(self.world, "fill") and isinstance(resolved.get("id"), int):
            self.world.fill(surface_name, int(resolved["id"]), text)
            return True
        route = self.world.make_route() if hasattr(self.world, "make_route") else None
        if route is None:
            return False
        step_obj = type("_WStep", (), {"id": "qh", "do": "fill"})()
        ack = route.act(step_obj, {"surface": surface_name, "resolved": resolved, "text": text}, f"qh-{time.time_ns()}")
        return getattr(ack, "status", "") == "ok"
