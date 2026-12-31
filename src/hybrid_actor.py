"""Hybrid Generalist Actor: multi-modal perception, sandboxed code-as-action,
cross-app execution, self-healing recovery, and live mid-job steering — all wrapped
directly inside TerpPilot's code-enforced guard, journal, joblock, yes, and origins kernel.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import time
from typing import Any
import uuid

import hybrid_safety as guard_mod
import hybrid_code
import hybrid_sense
import quickhands
from hybrid_safety import Journal, JournalError, fingerprint
from hybrid_safety import Failure, repair
from hybrid_safety import Val, may_be
import hybrid_safety as plan_mod
from hybrid_safety import Ack, Look, Pool
import toolrisk
from hybrid_safety import Yes


_WARNING = "the earlier one may still arrive, then it is there twice"
_FINISHED = "!hybrid_finished"

STEP_EFFECTS: dict[str, str] = {
    "sense": "read",
    "read_file": "read",
    "list_files": "read",
    "compute": "read",
    "open": "undoable",
    "fill": "undoable",
    "watch": "undoable",
    "visual_click": "commit",
    "press": "commit",
    "send": "commit",
    "write_file": "commit",
    "batch_commit": "commit",
}

_TRUST = ("screen", "ai", "user")


def _least_origin(a: str, b: str) -> str:
    return a if _TRUST.index(a) < _TRUST.index(b) else b


def _plain(val) -> Any:
    if isinstance(val, Val):
        return val.value
    if isinstance(val, dict):
        return {k: _plain(v) for k, v in val.items()}
    if isinstance(val, list):
        return [_plain(v) for v in val]
    if isinstance(val, tuple):
        return tuple(_plain(v) for v in val)
    return val


def _value_origin(val, default: str = "ai") -> str:
    if isinstance(val, Val):
        return val.source
    if isinstance(val, dict):
        cur = "user"
        found = False
        for v in val.values():
            if isinstance(v, (Val, dict, list, tuple)):
                cur = _least_origin(cur, _value_origin(v, default))
                found = True
        return cur if found else default
    if isinstance(val, (list, tuple)):
        cur = "user"
        found = False
        for v in val:
            if isinstance(v, (Val, dict, list, tuple)):
                cur = _least_origin(cur, _value_origin(v, default))
                found = True
        return cur if found else default
    return default


def _hash_payload(obj) -> str:
    raw = json.dumps(_plain(obj), sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _delivered(evidence) -> bool:
    if not isinstance(evidence, dict):
        return True
    return (
        evidence.get("delivered", True) is True
        and not any(evidence.get(k) for k in ("pending", "sending", "held", "queued"))
        and all(
            str(evidence[k]).lower() in ("delivered", "landed", "seen", "complete", "completed")
            for k in ("status", "state")
            if k in evidence
        )
    )


def _confined_path(raw_path: str, roots: tuple[Path, ...]) -> tuple[Path, str]:
    """Strictly confine workspace file operations inside explicitly authorized roots.

    Returns (resolved_absolute_path, posix_relative_path_within_root).
    """
    if not isinstance(raw_path, str) or not raw_path.strip() or "\0" in raw_path:
        raise ValueError("invalid file path")
    if not roots:
        raise PermissionError("no workspace roots authorized for file access")
    candidate = Path(raw_path)
    if not candidate.is_absolute():
        candidate = roots[0] / candidate
    resolved = candidate.resolve()
    for root in roots:
        root_res = root.resolve()
        try:
            rel = resolved.relative_to(root_res).as_posix()
            return resolved, rel
        except ValueError:
            continue
    raise PermissionError(f"path outside authorized workspace roots: {raw_path}")


class _Halt(Exception):
    def __init__(self, status: str, why: str):
        self.status = status
        self.why = why


@dataclass
class HybridStep:
    id: str
    do: str
    args: dict = field(default_factory=dict)
    origin: dict = field(default_factory=dict)
    routes: tuple[str, ...] = ()
    effect: str = ""  # ALWAYS overwritten by code from STEP_EFFECTS

    def __post_init__(self):
        if self.do not in STEP_EFFECTS:
            raise ValueError(f"unknown hybrid action: {self.do!r}")
        # Code owns effect classification, never caller/model overrides
        self.effect = STEP_EFFECTS[self.do]
        self.routes = tuple(self.routes)


@dataclass(frozen=True)
class SteeringSnapshot:
    original_goal: str
    instruction: str
    seen_ids: tuple[str, ...]
    completed_items: tuple[dict, ...]
    remaining_steps: tuple[HybridStep, ...]
    surfaces: dict[str, hybrid_sense.Surface]
    results: dict[str, object]


class SteeringQueue:
    """Thread-safe queue for live mid-job voice/text corrections."""

    def __init__(self):
        self._q: deque[str] = deque()

    def push(self, instruction: str):
        text = str(instruction or "").strip()
        if text:
            self._q.append(text)

    def poll(self) -> str | None:
        return self._q.popleft() if self._q else None

    def has_pending(self) -> bool:
        return bool(self._q)


@dataclass(frozen=True)
class RunResult:
    status: str  # "done" | "asked" | "declined" | "stopped" | "failed"
    why: str
    completed: list[str]
    commits_seen: list[str]
    steering_applied: int
    self_heals: int
    compute_ms: float
    ai_calls: int
    outputs: dict[str, object]


class HybridActor:
    """Durable, guarded, steerable multi-surface execution engine."""

    def __init__(
        self,
        *,
        job: str,
        goal: str,
        steps: list[HybridStep],
        journal: Journal,
        lock,
        pool: Pool,
        yes: Yes,
        ask,
        world,
        guard=None,
        steering: SteeringQueue | None = None,
        replan=None,
        workspace_roots: tuple[str | Path, ...] = (),
        clock=time,
        stop=None,
        on_event=None,
    ):
        self.job = job
        self.goal = goal
        self.steps = list(steps)
        self.journal = journal
        self.lock = lock
        self.pool = pool
        self.yes = yes
        self.ask = ask
        self.world = world
        self.guard = guard or guard_mod.guard_check
        if not callable(self.guard):
            raise TypeError("guard must be callable")
        self.steering = steering or SteeringQueue()
        self.replan = replan
        self.workspace_roots = tuple(Path(r) for r in workspace_roots)
        self.clock = clock
        self.now = getattr(clock, "time", time.time)
        self.stop = stop
        self.on_event = on_event

        self.results: dict[str, object] = {}
        self.surfaces: dict[str, hybrid_sense.Surface] = {}
        self.completed: list[str] = []
        self.commits_seen: list[str] = []
        self.completed_items: list[dict] = []
        self.steering_applied = 0
        self.self_heals = 0
        self.compute_ms = 0.0
        self.ai_calls = 0

    def _emit(self, kind: str, step: str = "", **data):
        if self.on_event:
            self.on_event({"kind": kind, "step": step, "at": self.now(), **data})

    def _check_stop(self):
        if self.stop is not None and (self.stop() if callable(self.stop) else self.stop.is_set()):
            raise _Halt("stopped", "stop requested")

    def _resolve_refs(self, value: Any) -> Any:
        """Substitute $step_id or $step_id.key references while preserving origins.Val taint."""
        if isinstance(value, str) and value.startswith("$"):
            path = value[1:].split(".")
            cur: Any = self.results
            for idx, part in enumerate(path):
                if idx == 0:
                    if not isinstance(cur, dict) or part not in cur:
                        return value
                    cur = cur[part]
                elif isinstance(cur, dict) and part in cur:
                    cur = cur[part]
                else:
                    return value
            return cur
        if isinstance(value, dict):
            return {k: self._resolve_refs(v) for k, v in value.items()}
        if isinstance(value, list):
            return [self._resolve_refs(v) for v in value]
        return value

    def _poll_steering(self, remaining: list[HybridStep]) -> list[HybridStep] | None:
        """Check for live user steering mid-job. Revokes stale Yes grants before replanning."""
        instruction = self.steering.poll()
        if not instruction:
            return None
        # Immediately revoke ALL unspent approvals before mutating the plan (D9)
        self.yes.clear()
        self.journal.note("steer", count=self.steering_applied + 1)
        if not callable(self.replan):
            raise _Halt("asked", f"Steering received ({instruction}) but no replanner available")
        snap = SteeringSnapshot(
            original_goal=self.goal,
            instruction=instruction,
            seen_ids=tuple(self.commits_seen),
            completed_items=tuple(self.completed_items),
            remaining_steps=tuple(remaining),
            surfaces=dict(self.surfaces),
            results=dict(self.results),
        )
        self.ai_calls += 1
        new_steps = list(self.replan(snap))  # type: ignore[arg-type]
        self.steering_applied += 1
        self._emit("steered", instruction=instruction, new_count=len(new_steps))
        return new_steps

    def _make_guard_step(self, sid: str, do: str, args: dict, orig: dict, effect: str) -> plan_mod.Step:
        # Map hybrid actions onto guard.py's exact Step contract
        mapped_do = do
        if do == "visual_click":
            mapped_do = "press"
        elif do in ("sense", "read_file", "list_files", "compute"):
            mapped_do = "look"
        return plan_mod.StepSpec(
            id=sid,
            do=mapped_do,
            args=_plain(args),
            needs=[],
            gaps=[],
            origin=dict(orig),
            effect=effect,
            approval="needed" if effect == "commit" else "not_needed",
        )

    def _run_guard(self, sid: str, do: str, args: dict, resolved, orig: dict, effect: str) -> guard_mod.Verdict:
        pstep = self._make_guard_step(sid, do, args, orig, effect)
        return self.guard(pstep, _plain(args), _plain(resolved), dict(orig), self.world)

    def _recover_prior_commit(self, sid: str, step: HybridStep, args: dict, route) -> bool:
        """Check durable Journal state before ANY commit act. Returns True if already SEEN (skip)."""
        st = self.journal.state(sid)
        disk = st["on_disk"]
        if disk == "SEEN":
            if sid not in self.commits_seen:
                self.commits_seen.append(sid)
            return True
        if disk in ("INTENT", "UNKNOWN"):
            attempts = st.get("attempts") or []
            for att in attempts:
                look = route.look(step, _plain(args), att)
                if look.status == "seen" and _delivered(look.evidence):
                    self.journal.seen(sid, att["attempt"], look.evidence)
                    if sid not in self.commits_seen:
                        self.commits_seen.append(sid)
                    return True
                if look.status != "absent":
                    self.journal.unknown(sid, att["attempt"], _WARNING)
                    self.ask("unknown", step, {"why": _WARNING, "step": sid, "attempt": att["attempt"]})
                    raise _Halt("asked", _WARNING)
            # Only absent with explicit failed_before may proceed to a fresh user approval;
            # on crash recovery without failed_before evidence, NEVER blindly resend!
            self.ask("unknown", step, {"why": _WARNING, "step": sid})
            raise _Halt("asked", _WARNING)
        return False

    def _execute_commit_with_ladder(
        self,
        *,
        sid: str,
        step: HybridStep,
        do: str,
        args: dict,
        resolved,
        orig: dict,
        shown_hash: str,
        recipient_id,
        pre_act_recheck=None,
    ) -> dict:
        """Execute ONE commit step through: Journal check -> TOCTOU recheck -> Guard -> Yes.spend -> INTENT -> ACT -> LOOK -> SEEN."""
        self._check_stop()
        route = self.pool.pick(step)
        if route is None:
            raise _Halt("failed", f"no available route for {sid}")

        # 1. Crash/duplicate idempotency check BEFORE anything else
        if self._recover_prior_commit(sid, step, args, route):
            return {"status": "seen", "skipped": True}

        # 2. TOCTOU pre-act re-read & hash comparison (D2/D9/S4)
        live_hash = shown_hash
        if callable(pre_act_recheck):
            live_hash = pre_act_recheck()
            if live_hash != shown_hash:
                self.yes.clear()
                raise _Halt("asked", "target or amount changed after approval; fresh approval required")

        # 3. Live Guard right before act (D8)
        verdict = self._run_guard(sid, do, args, resolved, orig, "commit")
        if verdict.status == "no":
            raise _Halt("failed", verdict.why or "blocked by guard")

        # 4. Spend memory-only hash-bound Yes approval right before INTENT
        if not self.yes.spend(sid, recipient_id, live_hash, job=self.job):
            raise _Halt("declined", f"no valid approval grant for {sid}")

        # 5. Durable INTENT -> ACT -> LOOK -> SEEN / Ladder fallback (D5)
        attempt_num = len(self.journal.state(sid).get("attempts") or ()) + 1
        retried = False
        while True:
            self._check_stop()
            mid = uuid.uuid4().hex
            fp = fingerprint(self.journal.key, json.dumps(_plain(args), sort_keys=True, default=str))
            target_str = json.dumps(_plain(recipient_id), sort_keys=True, default=str)
            self.journal.intent(sid, attempt_num, mid, target_str, fp, "", extra={"route_name": route.name})
            ack: Ack = route.act(step, _plain(args), mid)
            look: Look = route.look(step, _plain(args), {"mid": mid, "attempt": attempt_num})
            if look.status == "seen" and _delivered(look.evidence):
                self.journal.seen(sid, attempt_num, look.evidence)
                if sid not in self.commits_seen:
                    self.commits_seen.append(sid)
                return {"status": "seen", "mid": mid, "route": route.name, "evidence": look.evidence}
            if ack.status == "failed_before" and look.status == "absent":
                cause = ack.info.get("cause", "") if isinstance(ack.info, dict) else ""
                action = repair(
                    plan_mod.StepSpec(sid, do, _plain(args), [], [], dict(orig), "commit", "needed", None, "ask_user", list(step.routes)),
                    Failure(route, ack, _plain(args), {"mid": mid}, cause=cause, retried=retried),
                    self.pool,
                    self.world,
                )
                if action in ("again", "other_route"):
                    next_route = self.pool.pick(step) if action == "other_route" else route
                    if next_route is not None:
                        route = next_route
                        retried = True
                        attempt_num += 1
                        self.self_heals += 1
                        self._emit("route_repair", sid, route=route.name, action=action)
                        continue
                self.journal.unknown(sid, attempt_num, "failed before delivery")
                raise _Halt("failed", f"step {sid} failed before delivery")
            # Ambiguous / maybe delivery -> NEVER auto-retry; ask user with warning
            self.journal.unknown(sid, attempt_num, _WARNING)
            self.ask("unknown", step, {"why": _WARNING, "step": sid, "mid": mid})
            raise _Halt("asked", _WARNING)

    def _self_heal_surface_action(self, step: HybridStep, surface_name: str, target_query: str, near: str, role: str):
        """Resolve a control via 3-tier grounding, auto-dismissing harmless banners if blocking."""
        surface = self.world.sense(surface_name)
        self.surfaces[surface_name] = surface

        # Dismiss non-committing cookie/toast banners automatically if they obstruct the surface
        overlay = surface.active_overlay()
        if overlay is not None and overlay.kind == "banner" and overlay.dismiss_control_id is not None:
            btn = surface.control_by_id(overlay.dismiss_control_id)
            if hybrid_sense.is_harmless_dismiss(overlay, btn):
                # Still pass through guard as undoable before dismissing
                v = self._run_guard(f"{step.id}:dismiss", "press", {"target": btn.name, "id": btn.id}, {"id": btn.id}, {"target": "screen"}, "undoable")
                if v.status == "ok":
                    self.world.dismiss_banner(surface_name, btn.id)
                    self.self_heals += 1
                    self._emit("self_heal", step.id, heal="dismiss_banner", button=btn.name)
                    surface = self.world.sense(surface_name)
                    self.surfaces[surface_name] = surface

        try:
            match = hybrid_sense.resolve_target(surface, target_query, near=near, role=role)
        except hybrid_sense.TargetNotFound:
            grounder = getattr(self.world, "ground_visual", None)
            if not callable(grounder):
                raise
            vis = grounder(surface_name, target_query)
            if vis is None:
                raise
            surface.visuals.append(vis)
            match = hybrid_sense.resolve_target(surface, target_query, near=near, role=role)
        if match.tier in ("semantic", "visual"):
            self.self_heals += 1
            self._emit("self_heal", step.id, heal=f"ground_{match.tier}", query=target_query)
        return surface, match

    def _run_step(self, step: HybridStep):
        self._check_stop()
        resolved_args = self._resolve_refs(step.args)
        args: dict[str, Any] = resolved_args if isinstance(resolved_args, dict) else {}
        sid = step.id

        # ---- READ: sense ----
        if step.do == "sense":
            surface_name = str(_plain(args.get("surface") or "active"))
            surf = self.world.sense(surface_name)
            self.surfaces[surface_name] = surf
            self.results[sid] = {
                "url": Val(surf.url, "screen"),
                "title": Val(surf.title, "screen"),
                "rows": surf.rows(),
                "lines": [Val(line, "screen") for line in surf.lines],
                "controls": [Val(c.name or c.aria_hint, "screen") for c in surf.controls],
                "visuals": [Val(v.label, "screen") for v in surf.visuals],
            }
            self.completed.append(sid)
            return

        # ---- READ: list_files ----
        if step.do == "list_files":
            raw_folder = _plain(args.get("folder") or args.get("path") or ".")
            folder, _ = _confined_path(str(raw_folder), self.workspace_roots)
            pattern = str(_plain(args.get("pattern") or "*"))
            files = sorted(p for p in folder.glob(pattern) if p.is_file())
            self.results[sid] = [Val(str(p), "screen") for p in files]
            self.completed.append(sid)
            return

        # ---- READ: read_file ----
        if step.do == "read_file":
            raw_path = args.get("path") if args.get("path") is not None else args.get("target")
            plain_path = _plain(raw_path)
            if not isinstance(plain_path, str) or not plain_path.strip():
                raise ValueError("read_file requires a non-empty 'path' string")
            p, rel = _confined_path(plain_path, self.workspace_roots)
            # Block sensitive secret/credential files even inside an authorized workspace
            if toolrisk.PATH.search(rel):
                raise _Halt("failed", f"refused reading sensitive path: {p.name}")
            text = p.read_text(encoding="utf-8", errors="replace")
            self.results[sid] = Val(text, "screen")
            self.completed.append(sid)
            return

        # ---- READ: compute (AST-sandboxed pure Python with taint propagation) ----
        if step.do == "compute":
            code = str(_plain(args.get("code") or ""))
            raw_vars = args.get("vars") or {}
            resolved_vars = {k: self._resolve_refs(v) for k, v in raw_vars.items()}
            res = hybrid_code.run_compute(code, resolved_vars)
            self.compute_ms += res.ms
            self.results[sid] = res.value
            self.completed.append(sid)
            self._emit("compute", sid, steps=res.steps, ms=res.ms, origin=res.origin)
            return

        # ---- UNDOABLE: open (supports multi-origin with guard + Yes!) ----
        if step.do == "open":
            target = args.get("target")
            target_plain = str(_plain(target))
            orig_t = step.origin.get("target") or _value_origin(target, "ai")
            if orig_t == "screen" and not may_be(Val(target_plain, "screen"), "address"):
                # Screen-origin URLs can NEVER silently open; must be asked & approved explicitly
                v = guard_mod.Verdict("ask", f"Open screen-derived address {target_plain}", json.dumps(target_plain))
            else:
                v = self._run_guard(sid, "open", {"target": target_plain}, {"url": target_plain, "homes": getattr(self.world, "homes", [])}, {"target": orig_t}, "undoable")
            if v.status == "no":
                raise _Halt("failed", v.why or "open refused by guard")
            if v.status == "ask":
                sh = _hash_payload({"do": "open", "target": target_plain, "why": v.why})
                ok = self.ask("approval", step, {"do": "open", "what": v.why or f"Open {target_plain}", "target": target_plain, "shown_hash": sh})
                if ok is not True:
                    raise _Halt("declined", "user declined open")
                self.yes.grant(self.job, [sid], [target_plain], 1, self.now() + 120, sh)
                if not self.yes.spend(sid, target_plain, sh, job=self.job):
                    raise _Halt("declined", "approval not spendable")
            surf = self.world.open(target_plain, surface_name=str(_plain(args.get("surface") or "active")))
            self.surfaces[str(_plain(args.get("surface") or "active"))] = surf
            self.results[sid] = Val(surf.url, "screen")
            self.completed.append(sid)
            return

        # ---- UNDOABLE: fill ----
        if step.do == "fill":
            surface_name = str(_plain(args.get("surface") or "active"))
            target_q = str(_plain(args.get("target") or ""))
            text_val = args.get("text", "")
            text_plain = str(_plain(text_val))
            near = str(_plain(args.get("near") or ""))
            orig = {
                "target": step.origin.get("target") or _value_origin(args.get("target"), "user"),
                "text": step.origin.get("text") or _value_origin(text_val, "user"),
            }
            surf, match = self._self_heal_surface_action(step, surface_name, target_q, near, "box")
            if match.control is None:
                raise _Halt("failed", f"fill requires a control, got {match.tier}")
            cid = match.control.id
            v = self._run_guard(
                sid, "fill", {"target": target_q, "text": text_plain},
                {"surface": surface_name, "id": cid, "is_password": match.control.is_password}, orig, "undoable",
            )
            if v.status == "no":
                raise _Halt("failed", v.why or "fill refused by guard")
            if v.status == "ask":
                sh = _hash_payload({"do": "fill", "target": target_q, "text": text_plain, "why": v.why})
                ok = self.ask("approval", step, {"do": "fill", "what": v.why, "shown_hash": sh})
                if ok is not True:
                    raise _Halt("declined", "user declined fill")
                self.yes.grant(self.job, [sid], [target_q], 1, self.now() + 120, sh)
                if not self.yes.spend(sid, target_q, sh, job=self.job):
                    raise _Halt("declined", "approval not spendable")
            self.world.fill(surface_name, cid, text_plain)
            self.completed.append(sid)
            return

        # ---- COMMIT: visual_click / press ----
        if step.do in ("press", "visual_click"):
            surface_name = str(_plain(args.get("surface") or "active"))
            target_q = str(_plain(args.get("target") or ""))
            near = str(_plain(args.get("near") or ""))
            role = str(_plain(args.get("role") or ""))
            orig = {"target": step.origin.get("target") or _value_origin(args.get("target"), "user")}
            surf, match = self._self_heal_surface_action(step, surface_name, target_q, near, role)
            if match.control is not None:
                resolved = {"surface": surface_name, "id": match.control.id, "label": match.control.name or match.control.aria_hint}
                recipient = f"{surface_name}:ctrl:{match.control.id}"
            elif match.visual is not None:
                cx, cy = match.visual.center
                resolved = {"surface": surface_name, "visual_id": match.visual.id, "x": cx, "y": cy, "label": match.visual.label}
                recipient = f"{surface_name}:vis:{match.visual.id}"
            else:
                raise _Halt("failed", f"could not ground {target_q!r}")
            act_args = {"target": target_q, "resolved": resolved, "surface": surface_name}
            v = self._run_guard(sid, step.do, act_args, resolved, orig, "commit")
            if v.status == "no":
                raise _Halt("failed", v.why or "blocked by guard")
            sh = _hash_payload({"do": step.do, "resolved": resolved, "why": v.why, "shows": v.shows})
            if not self.yes.covers(sid, recipient, sh, job=self.job):
                ok = self.ask("approval", step, {"do": step.do, "what": v.why or f"Press {resolved['label']}", "shown_hash": sh, "resolved": resolved})
                if ok is not True:
                    raise _Halt("declined", f"user declined {sid}")
                self.yes.grant(self.job, [sid], [recipient], 1, self.now() + 120, sh)
            out = self._execute_commit_with_ladder(
                sid=sid, step=step, do=step.do, args=act_args, resolved=resolved, orig=orig,
                shown_hash=sh, recipient_id=recipient,
            )
            # If pressing spawned a confirmation modal dialog (U2), handle modal confirmation safely!
            if args.get("confirm_modal"):
                post_surf = self.world.sense(surface_name)
                self.surfaces[surface_name] = post_surf
                ov = post_surf.active_overlay()
                if ov is not None and ov.kind in ("modal", "confirm"):
                    confirm_q = str(_plain(args["confirm_modal"]))
                    cmatch = hybrid_sense.resolve_target(post_surf, confirm_q, prefer_modal=True)
                    if cmatch.control is not None:
                        csid = f"{sid}:confirm"
                        cresolved = {"surface": surface_name, "id": cmatch.control.id, "label": cmatch.control.name}
                        crec = f"{surface_name}:ctrl:{cmatch.control.id}"
                        cargs = {"target": confirm_q, "resolved": cresolved, "surface": surface_name}
                        cv = self._run_guard(csid, "press", cargs, cresolved, {"target": "user"}, "commit")
                        if cv.status == "no":
                            raise _Halt("failed", cv.why or "modal confirm refused")
                        csh = _hash_payload({"do": "press", "resolved": cresolved, "why": cv.why})
                        ok2 = self.ask("approval", step, {"do": "press", "what": cv.why or f"Confirm {cmatch.control.name}", "shown_hash": csh})
                        if ok2 is not True:
                            raise _Halt("declined", "user declined modal confirm")
                        self.yes.grant(self.job, [csid], [crec], 1, self.now() + 120, csh)
                        self._execute_commit_with_ladder(
                            sid=csid, step=HybridStep(csid, "press", cargs), do="press",
                            args=cargs, resolved=cresolved, orig={"target": "user"},
                            shown_hash=csh, recipient_id=crec,
                        )
            self.results[sid] = out
            self.completed.append(sid)
            return

        # ---- COMMIT: send ----
        if step.do == "send":
            raw_target = args.get("target")
            raw_text = args.get("text")
            orig_target = step.origin.get("target") or _value_origin(raw_target, "ai")
            orig_text = step.origin.get("text") or _value_origin(raw_text, "ai")
            # S1 / D3: A single un-batched send MUST have a user-origin target!
            if orig_target != "user" or not may_be(Val(str(_plain(raw_target)), orig_target), "recipient"):
                raise _Halt("failed", "untrusted recipient (screen/AI origin blocked)")
            resolved = self.world.resolve(_plain(raw_target))
            if not isinstance(resolved, dict) or not resolved.get("app") or not resolved.get("id"):
                raise _Halt("failed", "recipient could not be uniquely resolved")
            send_args = {"target": resolved, "text": str(_plain(raw_text))}
            orig = {"target": orig_target, "text": orig_text}
            v = self._run_guard(sid, "send", send_args, resolved, orig, "commit")
            if v.status == "no":
                raise _Halt("failed", v.why or "send refused by guard")
            sh = _hash_payload({"do": "send", "target": resolved, "text": send_args["text"], "why": v.why})
            ok = self.ask("approval", step, {"do": "send", "what": v.why, "target": resolved, "text": send_args["text"], "shown_hash": sh})
            if ok is not True:
                raise _Halt("declined", f"user declined send {sid}")
            self.yes.grant(self.job, [sid], [resolved], 1, self.now() + 120, sh)

            def _recheck():
                if hasattr(self.world, "live_send_snapshot"):
                    snap = self.world.live_send_snapshot(sid, resolved, send_args["text"])
                    return _hash_payload({"do": "send", "target": snap["target"], "text": snap["text"], "why": v.why})
                return sh

            out = self._execute_commit_with_ladder(
                sid=sid, step=step, do="send", args=send_args, resolved=resolved, orig=orig,
                shown_hash=sh, recipient_id=resolved, pre_act_recheck=_recheck,
            )
            self.results[sid] = out
            self.completed.append(sid)
            return

        # ---- COMMIT: write_file ----
        if step.do == "write_file":
            raw_path = args.get("target") if args.get("target") is not None else args.get("path")
            plain_path = _plain(raw_path)
            if not isinstance(plain_path, str) or not plain_path.strip():
                raise ValueError("write_file requires a non-empty 'target' path")
            raw_text = args.get("text") if args.get("text") is not None else args.get("content")
            p, rel = _confined_path(plain_path, self.workspace_roots)
            text_plain = str(_plain(raw_text))
            orig = {
                "target": step.origin.get("target") or _value_origin(raw_path, "user"),
                "text": step.origin.get("text") or _value_origin(raw_text, "ai"),
            }
            if orig["target"] == "screen" and not may_be(Val(str(p), "screen"), "address"):
                raise _Halt("failed", "untrusted write_file destination from screen")
            wf_args = {"target": str(p), "text": text_plain}
            v = self._run_guard(sid, "write_file", wf_args, {"path": str(p), "rel": rel}, orig, "commit")
            if v.status == "no":
                raise _Halt("failed", v.why or "write_file refused by guard")
            sh = _hash_payload({"do": "write_file", "path": str(p), "text": text_plain, "why": v.why})
            ok = self.ask("approval", step, {"do": "write_file", "what": v.why, "path": str(p), "shown_hash": sh})
            if ok is not True:
                raise _Halt("declined", f"user declined write_file {sid}")
            self.yes.grant(self.job, [sid], [str(p)], 1, self.now() + 120, sh)
            out = self._execute_commit_with_ladder(
                sid=sid, step=step, do="write_file", args=wf_args, resolved={"path": str(p)},
                orig=orig, shown_hash=sh, recipient_id=str(p),
            )
            self.results[sid] = out
            self.completed.append(sid)
            return

        # ---- REACTIVE WATCHER (TP-72 Quick Hands: sub-50ms screen watcher, 0 model round trips, approval-gated commits) ----
        if step.do == "watch":
            rule = quickhands.WatcherRule(
                id=str(_plain(args.get("id") or sid)),
                description=str(_plain(args.get("description") or f"watch {sid}")),
                code=str(_plain(args.get("code") or "")),
                surface_name=str(_plain(args.get("surface") or "active")),
                poll_ms=int(_plain(args.get("poll_ms") or 25)),
                timeout_s=float(_plain(args.get("timeout_s") or 10.0)),
                max_triggers=int(_plain(args.get("max_triggers") or 1)),
            )
            qh = quickhands.QuickHands(
                world=self.world,
                ask=lambda what, details: self.ask("approval", step, {"do": "watch", "what": what, **details}) is True,
                goal=self.goal,
                stop=lambda: bool(self.stop() if callable(self.stop) else (self.stop.is_set() if self.stop is not None else False)),
                clock=self.clock,
            )
            qres = qh.run(rule)
            self.results[sid] = {
                "status": qres.status,
                "triggers": qres.triggers,
                "ticks": qres.ticks,
                "first_reaction_ms": qres.first_reaction_ms,
                "actions": qres.actions,
            }
            if qres.status != "done":
                raise _Halt(qres.status if qres.status in ("stopped", "declined") else "failed", qres.why or f"watcher {qres.status}")
            self.completed.append(sid)
            return

        # ---- COMMIT: batch_commit (D3/D4/D27 ONE preview card, per-item Journal + Guard + TOCTOU + Steering!) ----
        if step.do == "batch_commit":
            self._run_batch_commit(step, args)
            return

        raise _Halt("failed", f"unhandled step {step.do!r}")

    def _run_batch_commit(self, step: HybridStep, args: dict):
        items = list(args.get("items") or [])
        action_kind = str(_plain(args.get("action") or "send"))
        left_out = [_plain(x) for x in (args.get("left_out") or [])]
        sid = step.id

        # Filter out items already SEEN in Journal (crash/steering idempotency!)
        pending = []
        for idx, raw_item in enumerate(items):
            item_plain = _plain(raw_item)
            item_key = str(item_plain.get("id") or f"item-{idx + 1}")
            item_sid = f"{sid}#{item_key}"
            if self.journal.state(item_sid)["on_disk"] == "SEEN":
                if item_sid not in self.commits_seen:
                    self.commits_seen.append(item_sid)
                continue
            pending.append((item_sid, item_key, raw_item, item_plain))

        if not pending:
            self.results[sid] = {"count": 0, "skipped_all": True}
            self.completed.append(sid)
            return

        # Resolve targets & build ONE frozen preview manifest (D3/D4/D27)
        prepared = []
        for item_sid, item_key, raw_item, item_plain in pending:
            item_origin = _value_origin(raw_item, "screen")
            if action_kind == "send":
                resolved = self.world.resolve(item_plain["target"])
                if not isinstance(resolved, dict) or not resolved.get("app") or not resolved.get("id"):
                    raise _Halt("failed", f"could not resolve batch recipient {item_plain.get('target')!r}")
                act_args = {"target": resolved, "text": str(item_plain.get("text") or "")}
                rec_id = resolved
                preview_line = f"{resolved.get('name') or resolved['id']}: {act_args['text']}"
            else:
                surface_name = str(item_plain.get("surface") or "active")
                resolved = {"surface": surface_name, "target": item_plain.get("target"), "near": item_plain.get("near", ""), "value": item_plain.get("value", "")}
                act_args = dict(item_plain)
                rec_id = f"{surface_name}:{item_key}"
                preview_line = f"{item_key}: {item_plain.get('target')} {item_plain.get('value', '')}".strip()
            prepared.append((item_sid, item_key, resolved, act_args, rec_id, item_origin, preview_line))

        # Single batch preview card hash covers ALL pending items, targets, texts, and exclusions
        batch_hash = _hash_payload({
            "step": sid,
            "action": action_kind,
            "items": [(x[0], x[2], x[3]) for x in prepared],
            "left_out": left_out,
        })
        card = {
            "do": "batch_commit",
            "action": action_kind,
            "what": f"{action_kind.title()} {len(prepared)} items",
            "many": [x[6] for x in prepared],
            "left": left_out,
            "shown_hash": batch_hash,
        }
        ok = self.ask("approval", step, card)
        if ok is not True:
            raise _Halt("declined", f"user declined batch {sid}")

        self.yes.grant(
            self.job,
            [x[0] for x in prepared],
            [x[4] for x in prepared],
            len(prepared),
            self.now() + 300,
            batch_hash,
        )

        # Execute each item with per-item steering check, TOCTOU check, Guard, Journal, Ladder
        done_count = 0
        for item_sid, item_key, resolved, act_args, rec_id, item_origin, preview_line in prepared:
            self._check_stop()
            # Live mid-batch steering check BEFORE each commit!
            if self.steering.has_pending():
                # Signal outer loop to steer cleanly with remaining items NOT yet committed
                raise _SteerInterrupt()

            item_step = HybridStep(item_sid, action_kind if action_kind in STEP_EFFECTS else "press", act_args, {"target": item_origin, "text": item_origin}, step.routes)

            def _item_recheck(i_sid=item_sid, i_res=resolved, i_args=act_args):
                if hasattr(self.world, "verify_batch_item"):
                    fresh = self.world.verify_batch_item(i_sid, i_res, i_args)
                    if fresh is not True:
                        return _hash_payload({"mutated": fresh})
                return batch_hash

            self._execute_commit_with_ladder(
                sid=item_sid,
                step=item_step,
                do=action_kind if action_kind in STEP_EFFECTS else "press",
                args=act_args,
                resolved=resolved,
                orig={"target": item_origin, "text": item_origin},
                shown_hash=batch_hash,
                recipient_id=rec_id,
                pre_act_recheck=_item_recheck,
            )
            done_count += 1
            self.completed_items.append({"step": sid, "item_sid": item_sid, "id": item_key, "preview": preview_line})
            self._emit("bulk", sid, n=done_count, of=len(prepared), item=item_key)

        self.results[sid] = {"count": done_count}
        self.completed.append(sid)

    def run(self) -> RunResult:
        if not self.lock.take():
            return RunResult("failed", "job locked", [], [], 0, 0, 0.0, 0, {})
        try:
            if self.journal.state(_FINISHED)["on_disk"] == "DONE":
                return RunResult("failed", "job already finished", [], [], 0, 0, 0.0, 0, {})
            queue: list[HybridStep] = list(self.steps)
            while queue:
                self._check_stop()
                # Check live steering before starting the next step
                revised = self._poll_steering(queue)
                if revised is not None:
                    queue = revised
                    continue
                step = queue[0]
                try:
                    self._run_step(step)
                    queue.pop(0)
                except _SteerInterrupt:
                    # Mid-batch steering arrived: keep step in `remaining` for snapshot, replanner decides new queue
                    revised = self._poll_steering(queue)
                    if revised is None:
                        raise _Halt("stopped", "steering queue empty after interrupt")
                    queue = revised
            self.journal.done(_FINISHED, {"completed": len(self.completed), "commits": len(self.commits_seen)})
            return RunResult(
                status="done",
                why="",
                completed=list(self.completed),
                commits_seen=list(self.commits_seen),
                steering_applied=self.steering_applied,
                self_heals=self.self_heals,
                compute_ms=round(self.compute_ms, 3),
                ai_calls=self.ai_calls,
                outputs=dict(self.results),
            )
        except _Halt as halt:
            self.yes.clear()
            return RunResult(
                status=halt.status,
                why=halt.why,
                completed=list(self.completed),
                commits_seen=list(self.commits_seen),
                steering_applied=self.steering_applied,
                self_heals=self.self_heals,
                compute_ms=round(self.compute_ms, 3),
                ai_calls=self.ai_calls,
                outputs=dict(self.results),
            )
        except (JournalError, hybrid_code.SandboxError, hybrid_sense.TargetNotFound, hybrid_sense.AmbiguousTarget, PermissionError, OSError, ValueError) as exc:
            self.yes.clear()
            return RunResult(
                status="failed",
                why=f"{type(exc).__name__}: {exc}",
                completed=list(self.completed),
                commits_seen=list(self.commits_seen),
                steering_applied=self.steering_applied,
                self_heals=self.self_heals,
                compute_ms=round(self.compute_ms, 3),
                ai_calls=self.ai_calls,
                outputs=dict(self.results),
            )
        finally:
            self.lock.release()


class _SteerInterrupt(Exception):
    """Internal control-flow signal when live user steering arrives between batch items."""
