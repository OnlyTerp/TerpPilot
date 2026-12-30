"""Guest-only physical input acceptance. Requires explicit --guest; never part of quick tests.

Notepad readback is real. The test refuses to run without a disposable-machine
marker. Results distinguish hook receipt from the application's actual content.
"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
import argparse
import ctypes as c
from ctypes import wintypes as w
import json
import math
import os
from pathlib import Path
import random
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import physical


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--guest", action="store_true", required=True)
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if os.environ.get("TERPPILOT_DISPOSABLE_INPUT") != "yes":
        raise SystemExit("Only on a disposable Windows guest")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    u = c.WinDLL("user32")
    enum = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    u.EnumWindows.argtypes = [enum, w.LPARAM]
    u.GetWindowThreadProcessId.argtypes = [w.HWND, c.POINTER(w.DWORD)]
    u.SetForegroundWindow.argtypes = u.IsWindowVisible.argtypes = [w.HWND]
    p = subprocess.Popen(["notepad.exe"], shell=False, cwd=args.output.parent)
    rows = []
    try:
        end = time.monotonic() + 10
        hwnd = None
        while not hwnd and time.monotonic() < end:
            found = []
            def visit(h, data):
                pid = w.DWORD()
                u.GetWindowThreadProcessId(h, c.byref(pid))
                if pid.value == p.pid and u.IsWindowVisible(h): found.append(h)
                return True
            u.EnumWindows(enum(visit), 0)
            hwnd = next(iter(found), None)
            time.sleep(.05)
        if not hwnd: raise RuntimeError("Notepad did not expose a window")
        u.SetForegroundWindow(hwnd)
        time.sleep(.2)
        backend = physical.Windows(hwnd)
        if backend.foreground() != hwnd: raise RuntimeError("Notepad did not become foreground")
        # One session per run includes hook startup and crash-helper startup.
        for length in (20, 300, 5000):
            text = ("a\U0001f642\u03a9\tline\n" * (length // 9 + 2))[:length]
            for run in range(args.runs):
                try:
                    with physical.Session(hwnd) as hand:
                        hand.chord([17, 65])
                        hand.chord([8])
                    started = time.perf_counter()
                    with physical.Session(hwnd) as hand:
                        result = hand.text(text)
                        observed = hand.backend.text_state().text
                    rows.append(dict(app="Notepad", action="text", length=length, run=run, after=True,
                                     right=observed == text, wrong=sum(a != b for a, b in zip(observed or "", text)),
                                     lost=max(0, len(text) - len(observed or "")), seconds=time.perf_counter() - started,
                                     delivered=result.delivered, verified=result.verified))
                except Exception as exc:
                    rows.append(dict(app="Notepad", action="text", length=length, run=run, after=True, right=False, error=str(exc)))
                    print(json.dumps(rows[-1]), flush=True)
                    break
                print(json.dumps(rows[-1]), flush=True)
                args.output.write_text(json.dumps(rows, indent=2), encoding="utf-8")
        # Real key state after random cancellations, not just a Python ledger.
        rng, stuck = random.Random(51), []
        for run in range(200):
            with physical.Session(hwnd) as hand:
                for key in (17, 16)[:rng.randrange(3)]: hand.key(key)
                if rng.randrange(2):
                    # Click a blank text location, never a title-bar control.
                    rect = w.RECT()
                    u.GetWindowRect.argtypes = [w.HWND, c.POINTER(w.RECT)]
                    u.GetWindowRect(hwnd, c.byref(rect))
                    hand.move(rect.left + 90, rect.top + 100, True)
                    hand.button("left", True)
                physical.stop_all()
            if any(u.GetAsyncKeyState(key) & 0x8000 for key in (1, 2, 4, 16, 17)):
                stuck.append(run)
        rows.append(dict(app="Notepad", action="random_stops", runs=200, stuck=stuck))
        for length in (20, 300, 5000):
            samples = [r for r in rows if r.get("length") == length and "seconds" in r]
            times = sorted(r["seconds"] for r in samples)
            if times:
                print(json.dumps(dict(app="Notepad", length=length, runs=len(samples), right=sum(r["right"] for r in samples),
                                      wrong=sum(r["wrong"] for r in samples), lost=sum(r["lost"] for r in samples),
                                      median=statistics.median(times), p95=times[math.ceil(.95 * len(times)) - 1])), flush=True)
        args.output.write_text(json.dumps(rows, indent=2), encoding="utf-8")
        print(json.dumps(rows[-1]), flush=True)
        return int(any(not r.get("right", True) for r in rows) or bool(stuck))
    finally:
        p.terminate()
        p.wait(5)


if __name__ == "__main__":
    sys.exit(main())
