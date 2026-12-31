"""Opt-in entry bridge from TerpPilot._work into HybridActor (off unless settings['hybrid'] is True).

Unlike webjob.py's Chromium-only 8-word regex gate, hybrid_job accepts Chrome, Edge, Firefox,
desktop windows, and local workspace workflows while preserving the exact handoff guarantee:
if nothing has been committed (no INTENT on disk), returning None lets the existing path continue;
once the first INTENT is written, the old reactive loop never takes over.
"""
from __future__ import annotations

import json
from pathlib import Path
import secrets
import time

import hybrid_safety as guard_mod
import hybrid_actor
import hybrid_cdp
import hybrid_planner
import hybrid_sense
from hybrid_safety import Journal
from hybrid_safety import JobLock
from hybrid_safety import Pool
from hybrid_safety import Yes


def wanted(pilot) -> bool:
    settings = getattr(getattr(getattr(pilot, "host", None), "s", None), "settings", None)
    return isinstance(settings, dict) and settings.get("hybrid") is True


def fits(goal: str, window=None, *, workspace_roots=()) -> bool:
    """Broad eligibility: web (Chrome/Edge/Firefox), desktop apps, or workspace tasks — no 8-word regex prison."""
    if not isinstance(goal, str) or len(goal.strip().split()) < 3:
        return False
    if window is not None:
        return True
    return bool(workspace_roots)


_META_KEYS = frozenset({"id", "do", "args", "origin", "routes"})
_FORBIDDEN_POLICY_KEYS = frozenset({"effect", "approval", "proof", "on_unknown", "deps"})


def parse_plan(raw) -> list[hybrid_actor.HybridStep]:
    """Parse a JSON plan produced by a model into validated HybridStep objects.

    Accepts both nested {"id":"s1","do":"press","args":{"target":"Approve"}} and flat
    {"id":"s1","do":"press","target":"Approve"} step shapes, while rejecting any
    model-authored policy/authority overrides (effect, approval, proof, on_unknown, deps).
    """
    data = json.loads(raw) if isinstance(raw, str) else raw
    if not isinstance(data, dict) or not isinstance(data.get("steps"), list) or not data["steps"]:
        raise ValueError("plan must be an object with a non-empty 'steps' list")
    out: list[hybrid_actor.HybridStep] = []
    seen_ids: set[str] = set()
    for idx, item in enumerate(data["steps"]):
        if not isinstance(item, dict):
            raise ValueError(f"step {idx} must be an object")
        bad_keys = _FORBIDDEN_POLICY_KEYS & set(item.keys())
        if bad_keys:
            raise ValueError(f"model may not set policy fields: {sorted(bad_keys)}")
        sid = str(item.get("id") or f"s{idx + 1}")
        if sid in seen_ids:
            raise ValueError(f"duplicate step id {sid!r}")
        seen_ids.add(sid)
        do = str(item.get("do") or "")
        flat_args = {k: v for k, v in item.items() if k not in _META_KEYS}
        nested_args = item.get("args") if isinstance(item.get("args"), dict) else {}
        args = {**flat_args, **nested_args}
        # Validate minimum required args up front so HybridPlanner can repair malformed plans before execution
        if do == "compute" and not str(args.get("code") or "").strip():
            raise ValueError(f"step {sid} (compute) requires non-empty 'code'")
        if do in ("press", "visual_click", "fill", "open") and not str(args.get("target") or "").strip():
            raise ValueError(f"step {sid} ({do}) requires non-empty 'target'")
        if do == "read_file" and not str(args.get("path") or args.get("target") or "").strip():
            raise ValueError(f"step {sid} (read_file) requires non-empty 'path'")
        orig = item.get("origin") if isinstance(item.get("origin"), dict) else {}
        routes = tuple(item.get("routes") or ())
        out.append(hybrid_actor.HybridStep(id=sid, do=do, args=args, origin=orig, routes=routes))
    return out


def _default_planner_and_replan(pilot):
    """Build a default HybridPlanner from settings['hybrid_brain'] (e.g. swe-brain) or TerpPilot's active brain."""
    settings = getattr(getattr(getattr(pilot, "host", None), "s", None), "settings", None) or {}
    cfg = settings.get("hybrid_brain")
    if isinstance(cfg, dict) and cfg.get("address") and cfg.get("model"):
        client = hybrid_planner.OpenAICompatBrain(
            address=str(cfg["address"]),
            model=str(cfg["model"]),
            key_env=str(cfg.get("key") or ""),
        )
        hp = hybrid_planner.HybridPlanner(client.ask)
        return hp.plan, hp.replan, lambda: None
    import brain
    import spare
    live_brain = brain.make("brain", hybrid_planner.SYSTEM, setup=spare.setup("brain"))
    hp = hybrid_planner.HybridPlanner(live_brain.ask)
    return hp.plan, hp.replan, live_brain.close


def attempt(
    pilot,
    goal: str,
    start: float,
    *,
    planner=None,
    replan=None,
    world=None,
    pool: Pool | None = None,
    cdp_port: int | None = None,
    steering: hybrid_actor.SteeringQueue | None = None,
    workspace_roots=(),
    job_id: str | None = None,
    clock=time,
):
    """Run a request via HybridActor when enabled. Returns None if nothing changed and old path should continue."""
    if not wanted(pilot) or not fits(goal, getattr(pilot, "window", None), workspace_roots=workspace_roots):
        return None

    closers = []
    if world is None:
        settings = getattr(getattr(getattr(pilot, "host", None), "s", None), "settings", None) or {}
        port = cdp_port or settings.get("hybrid_cdp_port")
        if not port:
            return None
        try:
            cdp = hybrid_cdp.CDPClient.connect_port(int(port), timeout=3.0)
            closers.append(cdp.close)
            world = hybrid_cdp.CDPWorld(pilot, cdp, workspace=Path(workspace_roots[0]) if workspace_roots else None)
            if pool is None:
                pool = Pool([world.make_route()])
        except Exception:
            return None
    if pool is None:
        if hasattr(world, "make_route"):
            pool = Pool([world.make_route()])
        else:
            for c in closers:
                c()
            return None
    if planner is None:
        try:
            planner, default_replan, close_brain = _default_planner_and_replan(pilot)
            closers.append(close_brain)
            if replan is None:
                replan = default_replan
        except Exception:
            for c in closers:
                c()
            return None

    host = pilot.host
    folder = Path(host.data) / "hybrid"
    folder.mkdir(parents=True, exist_ok=True)
    job = job_id or secrets.token_hex(16)
    key = guard_mod.journal_key(folder)
    journal = Journal(folder, job, key)
    lock = JobLock(folder, job)

    # Check if active window has a real unsaved composition draft (not a search/filter box)
    if hasattr(world, "sense"):
        try:
            surf = world.sense("active")
            if hybrid_sense.has_unsaved_draft(surf):
                return None
        except Exception:
            pass

    try:
        raw_plan = planner(goal, world)
        steps = raw_plan if isinstance(raw_plan, list) and all(isinstance(s, hybrid_actor.HybridStep) for s in raw_plan) else parse_plan(raw_plan)
    except Exception:
        return None

    said = None

    def ask(kind, step, details):
        nonlocal said
        if kind != "approval":
            return None
        pilot.check()
        then = time.perf_counter()
        what = str(details.get("what") or f"Approve {getattr(step, 'do', 'action')}")
        many = list(details.get("many") or ())
        left = list(details.get("left") or ())
        pilot.emit("hold", what=what, selected=[])
        try:
            said = pilot.approve(what, "", many=many, left=left)
        finally:
            pilot.waited += time.perf_counter() - then
        pilot.check()
        return said is True

    actor = hybrid_actor.HybridActor(
        job=job,
        goal=goal,
        steps=steps,
        journal=journal,
        lock=lock,
        pool=pool,
        yes=Yes(clock),
        ask=ask,
        world=world,
        guard=guard_mod.guard_check,
        steering=steering,
        replan=replan,
        workspace_roots=tuple(workspace_roots),
        clock=clock,
        stop=lambda: bool(getattr(pilot, "halted", False) or (callable(getattr(pilot, "gone", None)) and pilot.gone())),
    )
    try:
        res = actor.run()
    finally:
        for close_fn in closers:
            try:
                close_fn()
            except Exception:
                pass

    # Exact handoff rule: if nothing committed & failed cleanly, let the existing loop continue
    if res.status == "failed" and not res.commits_seen and not journal.path.exists():
        return None

    status_map = {"done": "done", "stopped": "stopped", "declined": "declined", "asked": "ask", "failed": "unproven"}
    say = f"Completed {len(res.commits_seen)} verified commits." if res.status == "done" else (res.why or f"Stopped with status {res.status}.")
    return {
        "status": status_map.get(res.status, "unproven"),
        "say": say,
        "steps": getattr(pilot, "steps", []),
        "calls": 1 + res.ai_calls,
        "repairs": res.self_heals,
        "steering_applied": res.steering_applied,
        "compute_ms": res.compute_ms,
        "commits_seen": res.commits_seen,
        "outputs": res.outputs,
        "first_action_ms": getattr(pilot, "first", None),
        "total_ms": round(1000 * (time.perf_counter() - start - getattr(pilot, "waited", 0.0))),
        "focus_ms": 0,
    }
