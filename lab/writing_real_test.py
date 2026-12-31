"""Real keys, real windows: somebody types at 20 letters a second into a box while other windows open and take the keyboard. Every letter has to arrive in the box, in its order, and none elsewhere.
And a key that he holds stays down until he lets go. Needs the usual desktop, because SendInput knows no other: only on a machine that is thrown away.

    python lab/writing_real_test.py [how many times] [bare]        bare: without the watch, and then it has to fail
"""
import atexit
import ctypes as c
import os
import random
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import testpc

testpc.only()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import hidden  # noqa: F401  the fence asks it from two threads at once, and must not meet it half loaded
import letup
import native
import writing

u, w, good = native.u, native.w, []
ROOM = Path(tempfile.mkdtemp())
BOX = '''import tkinter as t
r = t.Tk(); r.title("%(title)s"); r.geometry("460x200+%(x)d+120"); r.attributes("-topmost", %(top)d); e = t.Text(r); e.pack()
def tell(): open(r"%(file)s", "w", encoding="utf-8").write(e.get("1.0", "end-1c")); r.after(60, tell)
def up(): r.lift(); r.focus_force(); e.focus_force()
tell(); [r.after(n, up) for n in %(ups)s]; r.after(%(life)d, r.destroy); r.mainloop()'''


def check(name, ok, seen=""):
    good.append(bool(ok))
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:600]}", flush=True)


def window(title, x, ups, top=False, life=600000):
    file = ROOM / f"{title}.txt"
    p = subprocess.Popen([sys.executable, "-c", BOX % dict(title=title, x=x, top=top, file=file, ups=ups, life=life)], creationflags=0x08000000)
    atexit.register(p.kill)                 # a box that is left over would be taken for the next one
    return p, file


def until(f, wait=10):
    end = time.perf_counter() + wait
    while not (got := f()) and time.perf_counter() < end:
        time.sleep(.02)
    return got


def send(code, up=False):
    e = writing.press(code, u.MapVirtualKeyW(code, 0), up, mark=0)
    u.SendInput(1, c.byref(e), c.sizeof(writing.Event))


def types(text, rate=20):
    due = time.perf_counter()
    for x in text:
        send(ord(x.upper()) if x != " " else 32)
        time.sleep(.01)
        send(ord(x.upper()) if x != " " else 32, True)
        due += random.uniform(.6, 1.4) / rate
        time.sleep(max(0, due - time.perf_counter()))


u.SendInput.argtypes, u.SendInput.restype = [w.UINT, c.c_void_p, c.c_int], w.UINT
u.FindWindowW.restype = w.HWND
NAME = f"Writing box {os.getpid()}"
_, his = window(NAME, 40, [100], top=True)
bar = until(lambda: u.FindWindowW(None, NAME))
check("the box has the keyboard", until(lambda: u.GetForegroundWindow() == bar), (bar, u.GetForegroundWindow()))
bare = "bare" in sys.argv                       # as it was without the watch: this has to fail
if not bare:
    writing.bar.begin(lambda: (bar,), lambda: True, lambda **m: print("told", m, flush=True))
time.sleep(.5)
bare or check("and is watched", writing.bar.held == bar and writing.bar.hook, (bar, writing.bar.held))
wants, lost = "", []
for n in range(next((int(x) for x in sys.argv[1:] if x.isdigit()), 12)):
    text = "".join(random.choice("abcdefghijklmnopqrstuvwxyz ") for _ in range(30))
    p, theirs = window(f"Another {n}", 520, [1, 200, 420], life=4000)
    time.sleep(random.uniform(.1, .5))
    types(text)
    wants += text
    if until(lambda: his.read_text("utf-8") == wants, 2) is not True or (theirs.exists() and theirs.read_text("utf-8")):
        lost.append((n, text, his.read_text("utf-8")[-60:], theirs.exists() and theirs.read_text("utf-8")))
        wants = his.read_text("utf-8")
    p.wait(8)
check("every letter is in his box, and none in a window that opened", not lost, lost)

if not bare:
    writing.bar.words = lambda: False
    for key, name in ((0xA2, "Ctrl"), (0xA0, "Shift"), (0xA4, "Alt")):
        send(key)
        start, sent, released, why = time.perf_counter(), [], [], ""
        def watch():
            if not u.GetAsyncKeyState(key) & 0x8000:
                released.append(time.perf_counter() - start)
        try:
            with letup.up(watch):
                sent.append(True)
        except letup.Held as err:
            why = str(err)
        finally:
            watch()
            send(key, True)
        took = time.perf_counter() - start
        check(f"{name} stays down for ten seconds, nothing sent, and he hears why",
              not sent and not released and name in why and 9.9 < took < 11.5 and until(lambda: not u.GetAsyncKeyState(key) & 0x8000), (took, why, released[:1]))
u.PostMessageW(w.HWND(bar), 0x10, 0, 0)
print(f"{sum(good)}/{len(good)}")
sys.exit(not all(good))
