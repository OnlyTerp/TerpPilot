"""Official TerpPilot HyperCortex v3 Tide Streaming Agent (`tide_agent.py`).

Launched by Tide (`uv run tide run --bench realtime-bench --interaction-mode streaming --agent ./terppilot`):
    python tide_agent.py {address} {token} --agent-dir {agent_dir} --run-dir {run_dir} --model {model}

Architecture:
- Layer 0 (<1.2 ms): Compiled AVX2 Rust World Compiler + 4096-bit VSA Vector Memory + A*/Bounce/Drop solvers
- Layer 1 (~65 ms):  TypeSafe Jev 1.16 System-One Neural Perception (`locate`, `classify_event`, `noul`, `choice`)
- Layer 2 (async):   Dual-Brain Claude Opus 5.6 + Sonnet 5.6 Strategist with t=0.000s Pre-Flight,
                     streaming token-to-action execution, and 60 Hz non-blocking `deploy_cortex` hot-swap
- Transport:         Dedicated 10+ Hz Tide Streaming Eye Thread (`POST /look`), non-blocking Actuator
                     (`POST /act` + `POST /cancel`), and `WS /notices` end/message listener.
"""

from __future__ import annotations

import argparse
import json
import signal
import sys
import threading
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SRC_DIR = _REPO_ROOT / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from live_reflex import LiveAgent
from tide_transport import TideBrowser, TideUsageLogger


def main() -> int:
    ap = argparse.ArgumentParser(description="TerpPilot HyperCortex v3 Tide Streaming Agent")
    ap.add_argument("address", help="Tide episode HTTP address (e.g. http://127.0.0.1:7015)")
    ap.add_argument("token", help="Tide episode bearer token")
    ap.add_argument("--agent-dir", default="", help="Tide {agent_dir} for usage.jsonl and logs")
    ap.add_argument("--run-dir", default="", help="Tide {run_dir}")
    ap.add_argument("--model", default="claude-opus-5-6")
    ap.add_argument("--fast-model", default="claude-sonnet-5-6")
    ap.add_argument("--effort", default="low")
    ap.add_argument("--max-turns", type=int, default=35)
    args = ap.parse_args()

    agent_dir = Path(args.agent_dir) if args.agent_dir else Path.cwd() / "agent_out"
    agent_dir.mkdir(parents=True, exist_ok=True)
    usage_path = agent_dir / "usage.jsonl"
    trace_path = agent_dir / "trace.jsonl"

    stop_event = threading.Event()

    def _on_sig(*_args: object) -> None:
        stop_event.set()

    signal.signal(signal.SIGTERM, _on_sig)
    signal.signal(signal.SIGINT, _on_sig)

    browser_holder: list[TideBrowser] = []
    usage_logger = TideUsageLogger(
        usage_file=usage_path,
        episode_t0_fn=lambda: browser_holder[0].episode_t0 if browser_holder else None,
    )
    browser = TideBrowser(
        args.address,
        args.token,
        stop_event=stop_event,
        usage_logger=usage_logger,
    )
    browser_holder.append(browser)

    try:
        # 1. Read GET /sheet BEFORE the first look (clock stays at 0.000s!)
        sheet = browser.fetch_sheet()
        task_info = sheet.get("task") or {}
        goal = str(task_info.get("goal") or "").strip()
        limits = sheet.get("limits") or {}
        time_limit_s = float(limits.get("time_s") or 300.0)
        keys_allowed = (sheet.get("actions") or {}).get("keys")
        task_prompt = goal
        if keys_allowed:
            task_prompt += f"\nAllowed keyboard keys: {', '.join(str(k) for k in keys_allowed)}"

        # 2. Run HyperCortex v3 LiveAgent over TideBrowser
        agent = LiveAgent(
            browser=browser,  # type: ignore[arg-type]
            client=usage_logger,  # type: ignore[arg-type]
            provider="claude",
            model=args.model,
            fast_model=args.fast_model,
            effort=args.effort,
            max_turns=args.max_turns,
            max_seconds=max(30.0, time_limit_s + 20.0),
            log_file=trace_path,
        )
        # Share the exact same stop_event so WS /notices `ended` stops the agent instantly
        agent.stop_event = stop_event

        res = agent.run(task_prompt)

        # 3. CRITICAL TIDE RULE: Never exit before Tide sends {"kind": "ended"}!
        # Exiting early invalidates the run as `agent_exited` even if the task already passed.
        if browser.ended_by == "agent" and not browser.ended:
            browser.send_done(ok=(res.get("ended_reason") != "error"))

        wait_cap = time.monotonic() + max(5.0, min(time_limit_s + 15.0, 240.0))
        while not browser.ended and not stop_event.is_set() and time.monotonic() < wait_cap:
            time.sleep(0.2)

        print(
            json.dumps(
                {
                    "ok": True,
                    "ended_reason": res.get("ended_reason"),
                    "tide_end_cause": browser.end_cause,
                    "actions": len(browser.actions),
                    "calls": usage_logger.calls,
                    "input_tokens": usage_logger.total_input_tokens,
                    "output_tokens": usage_logger.total_output_tokens,
                    "cost_usd": round(usage_logger.total_cost_usd, 5),
                }
            ),
            flush=True,
        )
        return 0
    finally:
        browser.close()


if __name__ == "__main__":
    raise SystemExit(main())
