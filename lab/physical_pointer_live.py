"""Guest-only pointer receipts, real Notepad selection/scroll, and crash release."""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
import argparse
import ast
import ctypes as c
from ctypes import wintypes as w
import json
import math
import os
from pathlib import Path
import queue
import random
import statistics
import subprocess
import sys
import threading
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import physical


def run():
    if os.environ.get("TERPPILOT_DISPOSABLE_INPUT") != "yes":
        raise SystemExit("Only on a disposable Windows guest")
    if sys.argv[1:2] == ["--child"]:
        with physical.Session(int(sys.argv[2])) as hand:
            hand.key(17)
            hand.key(16)
            print("armed", flush=True)
            time.sleep(20)
        return 0
    parser = argparse.ArgumentParser()
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--runs", type=int, default=30)
    args = parser.parse_args()
    import numpy as np
    args.output.parent.mkdir(parents=True, exist_ok=True)
    u = c.WinDLL("user32")
    enum = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    u.EnumWindows.argtypes = [enum, w.LPARAM]
    u.GetWindowThreadProcessId.argtypes = [w.HWND, c.POINTER(w.DWORD)]
    u.SetForegroundWindow.argtypes = u.IsWindowVisible.argtypes = [w.HWND]
    u.GetWindowRect.argtypes = [w.HWND, c.POINTER(w.RECT)]
    u.ClientToScreen.argtypes = [w.HWND, c.POINTER(w.POINT)]
    u.SendMessageW.argtypes, u.SendMessageW.restype = [w.HWND, w.UINT, w.WPARAM, w.LPARAM], c.c_ssize_t
    source = zipfile.ZipFile(args.before).read("src/strokes.py").decode("utf-8")
    def classes(source, names, **extra):
        tree = ast.parse(source)
        chosen = [node for node in tree.body if isinstance(node, ast.ClassDef) and node.name in names]
        scope = dict(c=c, w=w, u=u, np=np, math=math, time=time, Trouble=ValueError, EASE=lambda t: t*t*(3-2*t), physical=physical, **extra)
        exec(compile(ast.Module(chosen, type_ignores=[]), "strokes.py", "exec"), scope)
        return scope
    before = classes(source, ("Real", "Layer"))
    after = classes((ROOT / "src/strokes.py").read_text("utf-8"), ("Real",))
    p = subprocess.Popen(["notepad.exe"], shell=False, cwd=args.output.parent)
    rows = []
    try:
        found, end = [], time.monotonic() + 10
        def visit(h, data):
            pid = w.DWORD()
            u.GetWindowThreadProcessId(h, c.byref(pid))
            if pid.value == p.pid and u.IsWindowVisible(h): found.append(h)
            return True
        while not found and time.monotonic() < end:
            u.EnumWindows(enum(visit), 0)
            time.sleep(.05)
        if not found: raise RuntimeError("Notepad did not open")
        hwnd = found[0]
        u.SetForegroundWindow(hwnd)
        time.sleep(.2)
        backend = physical.Windows(hwnd)
        edit = backend.gui().focus
        fixture = c.create_unicode_buffer("abcdefghijklmnopqrstuvwxyz " * 4 + "\r\n" + "line of scroll text\r\n" * 400)
        u.SendMessageW(edit, 12, 0, c.addressof(fixture))
        def selection():
            a, b = w.DWORD(), w.DWORD()
            u.SendMessageW(edit, 0xB0, c.addressof(a), c.addressof(b))
            return a.value, b.value
        def point(x, y):
            at = w.POINT(x, y)
            u.ClientToScreen(edit, c.byref(at))
            return at.x, at.y
        start, finish = point(20, 10), point(160, 10)
        char = lambda x: u.SendMessageW(edit, 0xD7, 0, x | 10 << 16) & 0xFFFF
        expected = sorted((char(20), char(160)))
        for when in ("before", "after"):
            for action in ("click", "drag", "scroll"):
                # Baseline click is driver-owned, not in this repository. Do not
                # substitute a guessed implementation and call it 'before'.
                if when == "before" and action == "click":
                    rows.append(dict(app="Notepad", action=action, when=when, unverified="the baseline foreground driver is not installed"))
                    continue
                for n in range(args.runs):
                    u.SendMessageW(edit, 0xB1, 0, 0)
                    u.SendMessageW(edit, 0xB6, 0, -10000)
                    # Independent single-action trials must not become Windows
                    # double/triple clicks at the same point. Exclude this setup
                    # quiet period from the measured action latency.
                    time.sleep(u.GetDoubleClickTime() / 1000 + .02)
                    first = u.SendMessageW(edit, 0xCE, 0, 0)
                    began = time.perf_counter()
                    if action == "drag":
                        if when == "before": before["Real"]().stroke([start, finish], 120)
                        else: after["Real"](hwnd=hwnd).stroke([start, finish], 120)
                    elif action == "click":
                        with physical.Session(hwnd) as hand: hand.click(*finish)
                    elif when == "before":
                        u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
                        u.PostMessageW(edit, 0x20A, (0xFF88 << 16), (start[1] & 65535) << 16 | (start[0] & 65535))
                    else:
                        with physical.Session(hwnd) as hand: hand.scroll(*start, -120)
                    end = time.monotonic() + .5
                    while True:
                        got = selection() if action != "scroll" else u.SendMessageW(edit, 0xCE, 0, 0)
                        right = got == (expected[1], expected[1]) if action == "click" else sorted(got) == expected if action == "drag" else got > first
                        if right or time.monotonic() >= end: break
                        time.sleep(.005)
                    rows.append(dict(app="Notepad", action=action, when=when, run=n, right=right, observed=got, seconds=time.perf_counter()-began))
                args.output.write_text(json.dumps(rows, indent=2), encoding="utf-8")
        rng = random.Random(73)
        with physical.Session(hwnd) as hand:
            l,t,width,height = hand.layout[0]
            exact = 0
            for _ in range(1000):
                x,y = l+rng.randrange(width), t+rng.randrange(height)
                hand.move(x,y)
                exact += hand.where() == (x,y)
        rows.append(dict(action="pixels", runs=1000, exact=exact, layout=backend.layout()))
        # The parent process dies without running Session.__exit__. Its child
        # release helper must notice EOF and release the two real modifiers.
        child = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--child", str(hwnd)], shell=False,
                                 cwd=args.output.parent, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        answers = queue.Queue()
        threading.Thread(target=lambda: answers.put(child.stdout.readline()), daemon=True).start()
        try:
            if answers.get(timeout=5).strip() != b"armed": raise RuntimeError("crash child failed to arm")
            held = all(u.GetAsyncKeyState(k) & 0x8000 for k in (16,17))
            child.kill()
            child.wait(5)
            end = time.monotonic()+2
            while any(u.GetAsyncKeyState(k)&0x8000 for k in (16,17)) and time.monotonic()<end: time.sleep(.01)
            released = not any(u.GetAsyncKeyState(k)&0x8000 for k in (16,17))
            rows.append(dict(action="parent_crash", held_before=held, released_after=released))
        finally:
            if child.poll() is None: child.kill(); child.wait(5)
        args.output.write_text(json.dumps(rows, indent=2), encoding="utf-8")
        for when in ("before", "after"):
            for action in ("click","drag","scroll"):
                part = [r for r in rows if r.get("when")==when and r["action"]==action and "seconds" in r]
                if part:
                    times = sorted(r["seconds"] for r in part)
                    print(json.dumps(dict(action=action, when=when, runs=len(part), right=sum(r["right"] for r in part), median=statistics.median(times), p95=times[math.ceil(.95*len(times))-1])), flush=True)
        print(json.dumps(rows[-2:]),flush=True)
        return int(any(not r.get("right",True) for r in rows) or not released or exact != 1000)
    finally:
        p.terminate()
        p.wait(5)


if __name__ == "__main__":
    sys.exit(run())
