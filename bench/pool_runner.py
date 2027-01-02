"""Clean CLI adapter to run TerpPilot against any `url task_file out_dir` evaluation harness."""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
from pathlib import Path

for _env_k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_env_k, "1")
try:
    import cv2 as _cv2
    _cv2.setNumThreads(1)
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import live_page
import live_reflex


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run TerpPilot on a single (url, task_file, out_dir) task.")
    ap.add_argument("url")
    ap.add_argument("task_file")
    ap.add_argument("out_dir")
    ap.add_argument("--model", default="claude-opus-5-6")
    ap.add_argument("--fast-model", default="claude-sonnet-5-6")
    ap.add_argument("--effort", default="low", choices=["low", "medium", "high"])
    ap.add_argument("--max-seconds", type=float, default=180.0)
    ap.add_argument("--max-turns", type=int, default=24)
    ap.add_argument("--rehearse", action="store_true")
    ap.add_argument("--rehearse-rounds", type=int, default=2)
    ap.add_argument("--rehearse-seeds", type=int, default=4)
    ap.add_argument("--rehearse-budget", type=float, default=48.0)
    ap.add_argument("--lessons-file", default="")
    ap.add_argument("--theories-file", default="")
    ap.add_argument("--verify-finish", action="store_true")
    ap.add_argument("--log-web-calibration", action="store_true")
    ap.add_argument("--survival-cerebellum", action="store_true")
    ap.add_argument("--no-word-sight", dest="word_sight", action="store_false")
    ap.add_argument("--painted-counts", action="store_true")
    ap.add_argument("--no-things", dest="things", action="store_false")
    ap.add_argument("--no-camera", dest="camera", action="store_false")
    ap.add_argument("--headed", action="store_true")
    args = ap.parse_args(argv)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    task_text = Path(args.task_file).read_text(encoding="utf-8").strip()
    if "start task" not in task_text.lower():
        task_text = "Click Start task, then complete:\n\n" + task_text

    proc, port, pdir = live_page.launch_isolated_chrome(
        out_dir / "chrome_profile",
        headed=args.headed,
        url=args.url,
        window_pos=(-1400, 60) if sys.platform == "win32" else None,
    )
    browser = live_page.LiveBrowser(port, allow_auto_yes=True, profile_dir=pdir)
    client = live_reflex.ModelClient(usage_file=out_dir / "usage.jsonl")
    agent = live_reflex.LiveAgent(
        browser,
        client,
        provider="claude",
        model=args.model,
        fast_model=args.fast_model,
        effort=args.effort,
        max_turns=args.max_turns,
        max_seconds=args.max_seconds,
        log_file=out_dir / "trace.jsonl",
        rehearse=args.rehearse,
        rehearse_rounds=args.rehearse_rounds,
        rehearse_seeds=args.rehearse_seeds,
        rehearse_budget_s=args.rehearse_budget,
        lessons_file=args.lessons_file or None,
        theories_file=args.theories_file or None,
        verify_finish=args.verify_finish,
        log_web_calibration=args.log_web_calibration,
        survival_cerebellum=args.survival_cerebellum,
        word_sight=args.word_sight,
        painted_counts=args.painted_counts,
        object_permanence=args.things,
        keep_filming=args.camera,
    )
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    try:
        res = agent.run(task_text)
        (out_dir / "agent_result.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
        print(json.dumps(res), flush=True)
        if isinstance(res, dict) and (res.get("ended_reason") == "infra_error" or bool(res.get("eye_blocked"))):
            print(
                f"INFRA_ERROR: ended={res.get('ended_reason')} eye_blocked={res.get('eye_blocked')} at={res.get('eye_blocked_at')} summary={res.get('summary')}",
                file=sys.stderr,
                flush=True,
            )
            return 2
        return 0
    finally:
        browser.close()
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
