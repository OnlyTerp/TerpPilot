"""Model-agnostic planner and mid-job replanner for HybridActor.

Uses TerpPilot's existing brain.make('brain', ...) protocol (Claude, ChatGPT, SWE 2.1, or local)
to generate compact JSON plans over HybridActor's primitives (sense, read_file, list_files,
compute, open, fill, press, visual_click, send, write_file, batch_commit) and to replan
remaining steps cleanly when the user steers mid-job.

The model outputs data only: code enforces effect classification, AST sandboxing, origin taint,
guard checks, approval cards, and durable journal idempotency.
"""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import re
from typing import Any
import urllib.request

import hybrid_actor
import hybrid_job
import toolrisk


SYSTEM = """You plan actions for TerpPilot's Hybrid Generalist Actor.
Reply with ONE valid JSON object only: {"steps": [...]}. No markdown, no prose.

Available step actions ("do"):
- "sense": {"surface": "active"|name} — read structured rows (tables OR div-cards), controls, modals, and visual regions.
- "list_files": {"folder": ".", "pattern": "*.csv"} — list files inside authorized workspace roots.
- "read_file": {"path": "file.csv"} — read a workspace file.
- "compute": {"vars": {"rows": "$s1.rows"}, "code": "result = ..."} — pure sandboxed Python (NO imports/IO/dunders). Assign output to `result`. Helpers available: parse_number, parse_csv, to_csv, parse_json, to_json, re_findall, re_search, dedupe, group_by, Counter, mean, median, stdev, pstdev, sqrt, floor, ceil.
- "open": {"target": url, "surface": name} — open a URL/tab.
- "fill": {"surface": name, "target": label, "text": value, "near": optional} — fill a text field.
- "press": {"surface": name, "target": label, "near": optional, "confirm_modal": optional} — click a control.
- "visual_click": {"surface": name, "target": label} — click a visual/canvas region when no DOM control exists.
- "send": {"target": recipient, "text": message} — send one message.
- "write_file": {"target": path, "text": content} — write a file inside workspace roots.
- "watch": {"surface": name, "code": "result = ...", "poll_ms": 25, "timeout_s": 10.0, "max_triggers": 1} — TP-72 Quick Hands sandboxed reactive screen watcher (reacts in <50ms with 0 model calls; commits still ask approval).
- "batch_commit": {"action": "send"|"press", "items": "$step_ref", "left_out": optional} — execute a computed batch under ONE user approval card.

Rules:
1. For any multi-item filter, join, aggregation, or math, ALWAYS use "compute" instead of guessing or clicking row-by-row.
2. Reference earlier step outputs with "$step_id" or "$step_id.key".
3. Never set effect/approval/routes; code enforces all safety guards and approvals.
4. When replanning after mid-job steering, NEVER repeat already-completed items; emit ONLY remaining or newly requested steps.
5. Put step parameters inside "args" (example: {"steps": [{"id": "s1", "do": "sense", "args": {"surface": "active"}}, {"id": "s2", "do": "compute", "args": {"vars": {"rows": "$s1.rows"}, "code": "result = [...]"}}, {"id": "s3", "do": "batch_commit", "args": {"action": "press", "items": "$s2"}}]}).
6. Exact field names: read_file uses {"path": "..."}, write_file uses {"target": "...", "text": "..."}, compute uses {"vars": {...}, "code": "result = ..."}, batch_commit uses {"action": "send"|"press", "items": "$s2"}.
"""

_FENCE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.S)


def extract_json(raw: str) -> dict[str, Any]:
    """Extract the first JSON object from a model reply (handles fenced or bare JSON)."""
    text = str(raw or "").strip()
    if m := _FENCE.search(text):
        text = m.group(1)
    start = text.find("{")
    if start < 0:
        raise ValueError("no JSON object found in planner response")
    obj, _ = json.JSONDecoder().raw_decode(text[start:])
    if not isinstance(obj, dict):
        raise ValueError("planner response must be a JSON object")
    return obj


def workspace_schema_preview(workspace_root: str | Path | None, filenames: list[str] | None = None, *, max_files: int = 12) -> dict[str, Any]:
    """Safely peek headers/schemas of non-sensitive files inside workspace_root so the planner never guesses column names.

    Strictly confines paths inside workspace_root and refuses any toolrisk.PATH sensitive/secret file.
    """
    if not workspace_root:
        return {}
    root = Path(workspace_root)
    if not root.is_dir():
        return {}
    candidates = list(filenames) if filenames else [p.name for p in sorted(root.iterdir()) if p.is_file()]
    previews: dict[str, Any] = {}
    for name in candidates[:max_files]:
        try:
            p, rel = hybrid_actor._confined_path(str(name), (root,))
        except (PermissionError, ValueError):
            continue
        if not p.is_file() or toolrisk.PATH.search(rel):
            continue
        suffix = p.suffix.lower()
        try:
            raw = p.read_text(encoding="utf-8", errors="replace")[:1024]
        except OSError:
            continue
        lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        if suffix in (".csv", ".tsv"):
            previews[rel] = {"type": "table", "header": lines[0][:200] if lines else "", "sample": lines[1][:200] if len(lines) > 1 else ""}
        elif suffix == ".json":
            try:
                obj = json.loads(raw)
                previews[rel] = {"type": "json", "keys": list(obj.keys())[:20] if isinstance(obj, dict) else type(obj).__name__}
            except ValueError:
                previews[rel] = {"type": "json", "sample": lines[0][:200] if lines else ""}
        else:
            previews[rel] = {"type": "text", "head": lines[:2]}
    return previews


def format_surface_summary(surface) -> dict[str, Any]:
    """Compact JSON summary of a Surface so the planner stays well under 2,500 prompt tokens."""
    rows = surface.rows()
    return {
        "kind": surface.kind,
        "app": surface.app,
        "title": surface.title,
        "url": surface.url,
        "row_count": len(rows),
        "sample_rows": [{k: v.value for k, v in r.items()} for r in rows[:5]],
        "controls": [
            {"id": c.id, "role": c.role, "name": c.name or c.aria_hint, "near": c.near[:60], "shadow": bool(c.shadow_host), "modal": c.in_modal}
            for c in surface.controls[:40]
        ],
        "visuals": [{"id": v.id, "label": v.label, "color": v.color} for v in surface.visuals[:20]],
        "overlays": [{"kind": o.kind, "title": o.title} for o in surface.overlays[:5]],
    }


class OpenAICompatBrain:
    """Minimal stdlib OpenAI-compatible chat client for swe-brain / local / API models.

    Reads the API key strictly from an environment variable NAME (never stores or prints secrets).
    """

    def __init__(self, *, address: str, model: str, system: str = SYSTEM, key_env: str = "", timeout: float = 60.0, max_tokens: int = 8192):
        self.address = address.rstrip("/")
        self.model = model
        self.system = system
        self.key_env = key_env
        self.timeout = timeout
        self.max_tokens = max_tokens

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.key_env:
            token = os.environ.get(self.key_env, "").strip()
            if not token:
                import parts
                token = parts.key(self.key_env) or ""
            if token:
                headers["Authorization"] = f"Bearer {token}"
        return headers

    def ask(self, prompt: str, *, picture_png: bytes | None = None) -> dict[str, Any]:
        user_content: Any = prompt
        if picture_png:
            b64 = base64.b64encode(picture_png).decode("ascii")
            user_content = [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
            ]
        payload = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "messages": [
                {"role": "system", "content": self.system},
                {"role": "user", "content": user_content},
            ],
        }
        req = urllib.request.Request(
            f"{self.address}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers=self._headers(),
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        msg = ((data.get("choices") or [{}])[0]).get("message") or {}
        text = msg.get("content") or ""
        return {"text": text, "final": text, "usage": data.get("usage") or {}}


def ground_visual_with_model(ask_vision_fn, png_bytes: bytes, target_desc: str, width: int, height: int) -> tuple[int, int] | None:
    """Ask a vision-capable model (e.g. swe-brain) for exact (x, y) pixel coordinates of a visual target."""
    prompt = (
        f"Image size is {width}x{height} pixels. Find the center (x, y) of: {target_desc!r}. "
        'Reply with ONE JSON object only: {"x": int, "y": int, "found": true|false}.'
    )
    reply = ask_vision_fn(prompt, picture_png=png_bytes)
    text = reply.get("final") or reply.get("text") or "" if isinstance(reply, dict) else str(reply or "")
    obj = extract_json(text)
    if obj.get("found") is False:
        return None
    x, y = int(obj["x"]), int(obj["y"])
    if 0 <= x < width and 0 <= y < height:
        return (x, y)
    return None


class HybridPlanner:
    """Builds initial plans and mid-job steered replans from any TerpPilot brain callable."""

    def __init__(self, ask_fn, *, max_repairs: int = 1):
        self.ask_fn = ask_fn
        self.max_repairs = max_repairs
        self.calls = 0

    def _ask_plan(self, prompt: str) -> list[hybrid_actor.HybridStep]:
        last_err = ""
        cur_prompt = prompt
        for attempt in range(self.max_repairs + 1):
            self.calls += 1
            raw = self.ask_fn(cur_prompt)
            text = raw.get("final") or raw.get("text") or "" if isinstance(raw, dict) else str(raw or "")
            try:
                data = extract_json(text)
                return hybrid_job.parse_plan(data)
            except Exception as exc:
                last_err = str(exc)
                if attempt >= self.max_repairs:
                    raise ValueError(f"planner failed after {attempt + 1} tries: {last_err}") from exc
                cur_prompt = f"Your previous JSON was invalid ({last_err}). Reply ONLY with valid JSON matching {{\"steps\": [...]}}.\nOriginal request:\n{prompt}"
        raise ValueError(last_err)

    def plan(self, goal: str, world, *, workspace_files: list[str] | None = None) -> list[hybrid_actor.HybridStep]:
        surf_summary = {}
        if hasattr(world, "sense"):
            try:
                surf_summary = format_surface_summary(world.sense("active"))
            except Exception:
                surf_summary = {}
        ws_root = getattr(world, "workspace", None)
        ws_schemas = workspace_schema_preview(ws_root, workspace_files)
        payload = {
            "goal": goal,
            "active_surface": surf_summary,
            "workspace_files": list(workspace_files or list(ws_schemas.keys()))[:30],
            "workspace_schemas": ws_schemas,
        }
        return self._ask_plan("Create a plan for:\n" + json.dumps(payload, ensure_ascii=False))

    def replan(self, snap: hybrid_actor.SteeringSnapshot) -> list[hybrid_actor.HybridStep]:
        payload = {
            "original_goal": snap.original_goal,
            "new_user_steering": snap.instruction,
            "already_committed_ids": list(snap.seen_ids),
            "completed_items": list(snap.completed_items),
            "remaining_step_ids": [s.id for s in snap.remaining_steps],
            "surfaces": {k: format_surface_summary(v) for k, v in snap.surfaces.items()},
        }
        return self._ask_plan("User steered mid-job. Emit ONLY remaining/new steps:\n" + json.dumps(payload, ensure_ascii=False))
