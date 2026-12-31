"""Automated Transfer-Gated Lesson Evolution Runner (`bench/evolve_lessons.py`).

Operates strictly on an OPEN evaluation pool (`--pool-root U:/scratch/terppilot/pool --half open`):
  1. Runs the clean TerpPilot engine across open tasks via `pool/run.py`.
  2. For each failed task, distills a privacy-scrubbed, domain-general candidate lesson via
     `lesson_evolution.propose_lesson_from_failure`.
  3. Evaluates each candidate strictly on OTHER open tasks (`eval_task_id != origin_task_id`)
     against the no-lesson baseline.
  4. Promotes ONLY lessons achieving positive transfer (`delta_transfer >= min_delta`) into
     `--lessons-file`, pruning everything else. Never touches `sealed/`.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import lesson_evolution as le
import live_reflex


def _summarize_trace(trace_path: Path, max_events: int = 18) -> str:
    if not trace_path.is_file():
        return "No trace recorded."
    rows: list[str] = []
    for ln in trace_path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not ln.strip():
            continue
        try:
            ev = json.loads(ln)
        except Exception:
            continue
        k = ev.get("kind")
        if k in ("strategist_turn", "reflex_end", "strategist_timeout", "episode_end", "error"):
            brief = {
                kk: (str(ev.get(kk))[:140] if isinstance(ev.get(kk), str) else ev.get(kk))
                for kk in ("t", "kind", "turn", "tool", "status", "reason", "actions_taken", "ended_reason", "error")
                if ev.get(kk) is not None
            }
            rows.append(json.dumps(brief, ensure_ascii=True))
    return "\n".join(rows[-max_events:]) or "Empty trace."


def _run_pool_subset(
    pool_root: Path,
    task_ids: list[str],
    *,
    lessons_file: Path | None,
    rehearse: bool,
    out_dir: Path,
) -> dict[str, dict[str, Any]]:
    runner = ROOT / "bench" / "pool_runner.py"
    extra = []
    if rehearse:
        extra.append("--rehearse")
    if lessons_file is not None:
        extra.extend(["--lessons-file", str(lessons_file)])
    agent_cmd = f'"{sys.executable}" "{runner}" {" ".join(extra)} {{url}} {{task_file}} {{out_dir}}'
    cmd = [
        sys.executable,
        str(pool_root / "run.py"),
        "--half", "open",
        "--agent", agent_cmd,
        "--out", str(out_dir),
    ]
    if task_ids:
        cmd.extend(["--tasks", ",".join(task_ids)])
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    results_json = out_dir / "results.json"
    if results_json.is_file():
        data = json.loads(results_json.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return {str(r["id"]): r for r in data if isinstance(r, dict) and "id" in r}
        if isinstance(data, dict):
            return {str(k): v for k, v in data.items() if isinstance(v, dict)}
    raise RuntimeError(f"pool run failed (rc={proc.returncode}): {(proc.stderr or proc.stdout)[-400:]}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Transfer-gated general lesson evolution on open pool tasks.")
    ap.add_argument("--pool-root", required=True, help="Root of independent eval pool (must contain run.py and open/).")
    ap.add_argument("--lessons-file", required=True, help="JSONL path for transfer-verified LessonStore.")
    ap.add_argument("--work-dir", required=True, help="Scratch directory for A/B baseline and transfer runs.")
    ap.add_argument("--rehearse", action="store_true")
    ap.add_argument("--min-delta", type=float, default=0.05)
    ap.add_argument("--max-candidates", type=int, default=4)
    args = ap.parse_args(argv)

    pool_root = Path(args.pool_root)
    open_dir = pool_root / "open"
    if not open_dir.is_dir():
        print(f"Open pool directory not found: {open_dir}", file=sys.stderr)
        return 2
    task_ids = sorted(p.name for p in open_dir.iterdir() if p.is_dir())
    if len(task_ids) < 2:
        print("Need at least 2 open tasks to enforce transfer-only evaluation.", file=sys.stderr)
        return 2

    work_dir = Path(args.work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    store = le.LessonStore(args.lessons_file)

    # 1. Baseline run on open pool with current promoted lessons
    base_dir = work_dir / "baseline"
    base_res = _run_pool_subset(pool_root, task_ids, lessons_file=Path(args.lessons_file), rehearse=args.rehearse, out_dir=base_dir)
    failed_ids = [tid for tid, r in base_res.items() if not r.get("passed")]
    print(f"Baseline open pool: {len(task_ids) - len(failed_ids)}/{len(task_ids)} passed; failures={failed_ids}", flush=True)
    if not failed_ids:
        return 0

    client = live_reflex.ModelClient(usage_file=work_dir / "distill_usage.jsonl")
    sess = live_reflex.ClaudeStreamSession(
        model="claude-opus-5-6",
        system_prompt="You distill concise, domain-general computer-use engineering principles.",
        effort="low",
        shared_stats=client,
    )
    try:
        for fid in failed_ids[: max(1, int(args.max_candidates))]:
            tr_path = base_dir / fid / "trace.jsonl"
            summary = _summarize_trace(tr_path)
            text, dom = le.propose_lesson_from_failure(
                summary,
                ask_fn=lambda p: sess.ask(p, timeout=45.0),
                extract_json_fn=live_reflex._extract_json_object,
            )
            if not text:
                continue
            cand = store.add_candidate(text, domain=dom, origin_task_id=fid)
            if cand is None or cand.status != "candidate":
                continue

            # 2. Strict transfer evaluation on OTHER open tasks ONLY (origin task excluded!)
            other_ids = [t for t in task_ids if t != fid]
            with tempfile.TemporaryDirectory() as td:
                trial_store_path = Path(td) / "trial_lessons.jsonl"
                trial_store = le.LessonStore(trial_store_path)
                for p_l in store.promoted(max_lessons=5):
                    trial_store._lessons[p_l.id] = p_l
                promoted_copy = le.Lesson.from_dict({**cand.to_dict(), "status": "promoted"})
                trial_store._lessons[promoted_copy.id] = promoted_copy
                trial_store.save()
                tr_res = _run_pool_subset(
                    pool_root,
                    other_ids,
                    lessons_file=trial_store_path,
                    rehearse=args.rehearse,
                    out_dir=work_dir / f"transfer_{cand.id}",
                )
            base_other_wins = sum(1 for t in other_ids if (base_res.get(t) or {}).get("passed"))
            trans_other_wins = sum(1 for t in other_ids if (tr_res.get(t) or {}).get("passed"))
            updated = store.record_transfer_eval(
                cand.id,
                eval_task_ids=other_ids,
                baseline_wins=base_other_wins,
                transfer_wins=trans_other_wins,
                trials=len(other_ids),
                min_delta=args.min_delta,
            )
            print(
                f"Lesson {updated.id} [{updated.status}] delta={updated.delta_transfer:+.3f} "
                f"({base_other_wins}->{trans_other_wins}/{len(other_ids)} other tasks): {updated.text}",
                flush=True,
            )
    finally:
        sess.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
