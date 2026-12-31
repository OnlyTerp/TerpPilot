"""TerpPilot Cortex v3 Unified Runner: Drive ANY Chrome tab, ANY background Windows desktop HWND,
or a parallel multi-target CortexSwarm with zero focus/mouse steal and native Rust vision kernels.

Examples:
  # 1. Inspect open Windows HWNDs (zero focus steal)
  python src/terp_cortex_cli.py windows

  # 2. Benchmark native Rust vision + Win32 background capture on a live window
  python src/terp_cortex_cli.py bench-hwnd --window "Chrome"

  # 3. Run TerpPilot Cortex v3 on an isolated Chrome tab
  python src/terp_cortex_cli.py browser --port 9333 --task "..."
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_SRC = Path(__file__).resolve().parent
if str(ROOT_SRC) not in sys.path:
    sys.path.insert(0, str(ROOT_SRC))

import cortex
import desktop_cortex
import live_reflex


def cmd_windows(args: argparse.Namespace) -> int:
    wins = desktop_cortex.list_windows(visible_only=not args.all)
    if args.filter:
        flt = args.filter.lower()
        wins = [w for w in wins if flt in w["title"].lower()]
    print(json.dumps({"native_dll": cortex.has_native_kernel(), "count": len(wins), "windows": wins[:50]}, indent=2))
    return 0


def cmd_bench_hwnd(args: argparse.Namespace) -> int:
    hwnd = args.hwnd
    title = ""
    if not hwnd:
        wins = desktop_cortex.list_windows(visible_only=True)
        flt = (args.window or "").lower()
        hits = [w for w in wins if flt in w["title"].lower()] if flt else wins
        if not hits:
            print(json.dumps({"ok": False, "reason": f"no_window_matching:{args.window}"}))
            return 1
        hwnd = hits[0]["hwnd"]
        title = hits[0]["title"]
    tgt = desktop_cortex.DesktopTarget(hwnd)
    full_times = []
    roi_times = []
    w, h = 0, 0
    for _ in range(args.iters):
        _, meta = tgt.frame()
        w, h = meta["w"], meta["h"]
        full_times.append(meta["capture_ms"])
        rw, rh = min(240, w), min(120, h)
        _, rmeta = tgt.frame(roi=(0, 0, rw, rh))
        roi_times.append(rmeta["capture_ms"])
    full_times.sort()
    roi_times.sort()
    mid = len(full_times) // 2
    print(
        json.dumps(
            {
                "ok": True,
                "native_dll": cortex.has_native_kernel(),
                "hwnd": hwnd,
                "title": title,
                "size": [w, h],
                "iters": args.iters,
                "full_median_ms": full_times[mid],
                "full_fps": round(1000.0 / max(0.1, full_times[mid]), 1),
                "roi_median_ms": roi_times[mid],
                "roi_fps": round(1000.0 / max(0.1, roi_times[mid]), 1),
            },
            indent=2,
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="TerpPilot Cortex v3 Unified Browser + Background Desktop Engine")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_win = sub.add_parser("windows", help="List open Windows HWNDs (zero focus steal)")
    p_win.add_argument("--filter", default="")
    p_win.add_argument("--all", action="store_true")
    p_win.set_defaults(fn=cmd_windows)

    p_bh = sub.add_parser("bench-hwnd", help="Benchmark zero-focus-steal Win32 background HWND capture")
    p_bh.add_argument("--hwnd", type=int, default=0)
    p_bh.add_argument("--window", default="")
    p_bh.add_argument("--iters", type=int, default=10)
    p_bh.set_defaults(fn=cmd_bench_hwnd)

    p_br = sub.add_parser("browser", help="Run Cortex v3 on an isolated Chrome CDP port (forwards args to live_reflex)")
    p_br.add_argument("rest", nargs=argparse.REMAINDER)

    args = ap.parse_args(argv)
    if args.cmd == "browser":
        return live_reflex.main(args.rest)
    return int(args.fn(args))


if __name__ == "__main__":
    raise SystemExit(main())
