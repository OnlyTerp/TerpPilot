"""The board in its real window, with made-up agents: does it leave the keyboard alone, how fast is it there, what does it cost with twenty, and pictures of it. No models, no agents, no call.
    TERPPILOT_LAB=board python lab/aside.py lab/board_look_test.py"""
from here import LAB, ROOT, SCRATCH
import json, os, shutil, subprocess, sys, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]
import psutil
import app, app_test, bar_test, native, stage
OUT = Path(SCRATCH) / "board-look"; check = bar_test.check
NAMES = ("Fix the login that forgets people|Upgrade the payment library|Password reset mail|Invoice export as PDF|Dark mode for the checkout|Move the prices to cents|Search that finds typos|Faster product page|Address check for Austria|"
         "Translate the help pages|Stock numbers in the list|Refund button for support|Smaller pictures on phones|Newsletter sign-up|Map on the store page|Tests for the coupon rules|Clean up the old banners|Wish list|Sort by delivery time|Cookie notice in Dutch").split("|")
STATES = ["waits"] * 3 + ["failed"] + ["working"] * 9 + ["next"] * 2 + ["done"] * 5


def rows(few=False, n=0):
    now, out = time.time(), []
    for i, (name, state) in enumerate(zip(NAMES, STATES)):
        out.append(dict(key=f"k{i}", n=i, name=name, app=("Codex", "Claude", "OMP")[i % 3], place="shop-web", state=state, ask={0: "Should people stay signed in for 14 days or 30?", 1: "Version 9 drops the old webhook. Keep a copy of it?"}.get(i, ""),
                        note="It ended with an error" if state == "failed" else "", began=0 if state == "next" else now - 1300 - 60 * i, since=now - 240 + 60 * min(i, 3), sign=0 if state == "next" else now - (900 if i == 7 else (i + n) % 3), files=None if state == "next" else 2 + i,
                        shared=False, tests=dict(by="seen" if i % 2 else "agent", failed=0, ran=41, old=False) if i in (0, 3, 15, 16) else None, can=["answer"] * (i < 2) + ["look", "open"]))
    return [out[0], out[4], out[15]] if few else out


def main():
    shutil.rmtree(OUT, ignore_errors=True); (OUT / "data").mkdir(parents=True)
    server = app.Server(port=app_test.port(47657), logs=OUT / "data/calls"); server.run()
    p = stage.shell(server.port, server.key, OUT / "data/shell.json", "--show-in-captures=1", "--test")
    js = lambda code, where="board": bar_test.ask(server, window=where, js=code)
    until = lambda what, wait=15: next((True for _ in range(int(wait * 100)) if what() or time.sleep(.01)), False)
    there = lambda: (h := (server.windows or {}).get("board")) and native.u.IsWindowVisible(native.w.HWND(h))
    tell = lambda **m: server.push(t="board", do="rows", now=time.time(), **m)
    shot = lambda name: (time.sleep(.5), bar_test.ask(server, window="board", picture=str(OUT / f"{name}.png")))
    try:
        until(lambda: server.windows and server.socket); time.sleep(1)
        front, t = native.u.GetForegroundWindow(), time.perf_counter()
        server.push(t="shell", do="open-board"); until(lambda: "board" in server.others.values()); tell(rows=rows()); check("it opens", until(there)); first = 1000 * (time.perf_counter() - t)
        h = native.w.HWND(server.windows["board"]); style = native.u.GetWindowLongW(h, -20)
        check("nobody else has the keyboard than before", native.u.GetForegroundWindow() == front, (front, native.u.GetForegroundWindow()))
        check("Windows does not make it the active window by a click either, and it is over the others", bool(style & 0x08000000 and style & 8), hex(style & 0xffffffff))
        until(lambda: js("rows.length") == 20); time.sleep(.6)
        box = native.w.RECT(); native.u.GetWindowRect(h, native.c.byref(box)); zoom = js("devicePixelRatio")
        check("the window is as big as what is in it", abs((box.bottom - box.top) / zoom - js("$('board').getBoundingClientRect().height")) < 4 and round((box.right - box.left) / zoom) == 400, (box.top, box.bottom, js("$('board').getBoundingClientRect().height")))
        for light in (False, True):
            for few in (True, False):
                tell(rows=rows(few), light=light, size=100); shot(f"{3 if few else 20}-{'light' if light else 'dark'}-100")
        tell(rows=rows(), light=False, size=200); shot("20-dark-200"); tell(rows=rows(), light=False, size=100)
        server.push(t="shell", do="close-board"); check("it goes", until(lambda: not there(), 3)); time.sleep(.3)
        t = time.perf_counter(); server.push(t="shell", do="open-board"); again = until(there, 3); again = 1000 * (time.perf_counter() - t); tell(rows=rows())
        print(f"      from nothing in {first:.0f} ms, a second time in {again:.0f} ms"); check("the second time under a tenth of a second", again < 100, again)
        # what all of its processes take, with the board shut and with twenty on it. The bar is there both times
        family = lambda: [psutil.Process(p.pid), *psutil.Process(p.pid).children(recursive=True)]
        spent = lambda: sum(sum(x.cpu_times()[:2]) for x in family())

        def share(seconds, each=lambda n: None):
            c, t = spent(), time.time()
            for n in range(seconds // 5): each(n); time.sleep(5)
            return 100 * (spent() - c) / (time.time() - t)
        server.push(t="shell", do="close-board"); time.sleep(3); shut = share(20); server.push(t="shell", do="open-board"); time.sleep(3)
        still, busy = share(20), share(30, lambda n: tell(rows=rows(n=n), light=False, size=100))
        print(f"      percent of one core, all windows of TerpPilot: board shut {shut:.2f}, open {still:.2f}, open and a list every five seconds {busy:.2f}")
        check("open with twenty it adds less than one percent of a core", busy - shut < 1, (shut, busy))
        trouble = [m for _, m in list(server.seen.queue) if m.get("t") in ("shell trouble", "shell crash")]; check("no trouble in the windows", not trouble, trouble)
    finally:
        server.closed.set(); subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True)
    print("board: all good" if not bar_test.failed else f"board: {len(bar_test.failed)} wrong"); os._exit(bool(bar_test.failed))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8"); main()
