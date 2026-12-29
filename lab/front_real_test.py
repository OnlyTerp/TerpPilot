"""He types into his own window while four mates need the front: does every key arrive there, in its order, none twice, none stuck?

    python lab/front_real_test.py                    2,000 keys at 12 a second from a script, about ten minutes
    python lab/front_real_test.py keys=300 outside   the keys come from outside, from a real or a virtual keyboard: it only says what arrived

Only on a guest with a signed-in desktop: windows open, and it takes the front. Needs Cua Driver.
The script marks its keys, as a keyboard on the screen does: keys that a program makes without any mark are taken for those of the driver.
"""
import contextlib
import ctypes as c
import json
import os
import random
import subprocess
import sys
import threading
import time
from ctypes import wintypes as w
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1] / "src"))
OUT = Path(os.environ.get("CREW_OUT") or os.environ.get("TEMP", ".")) / "front-real"
TYPIST = 0x5459                 # on the keys of the script
u, k = c.WinDLL("user32"), c.WinDLL("kernel32")


# ---- a window with a text box ------------------------------------------------------------
def window(name, x, y):
    """Notes each key message with its time, and writes all of it down when it is closed."""
    proc = c.WINFUNCTYPE(c.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)

    class Class(c.Structure):
        _fields_ = [("style", w.UINT), ("proc", proc), ("a", c.c_int), ("b", c.c_int), ("inst", w.HINSTANCE), ("icon", w.HANDLE), ("cursor", w.HANDLE), ("back", w.HANDLE), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]
    u.DefWindowProcW.argtypes, u.DefWindowProcW.restype = [w.HWND, w.UINT, w.WPARAM, w.LPARAM], c.c_ssize_t
    u.CreateWindowExW.argtypes, u.CreateWindowExW.restype = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [c.c_int] * 4 + [w.HWND, w.HMENU, w.HINSTANCE, c.c_void_p], w.HWND
    box = [None]

    def does(h, m, a, b):
        if m == 2:
            u.PostQuitMessage(0)
            return 0
        if m == 7 and box[0]:                       # it has the keyboard: the text box takes it
            u.SetFocus(box[0])
            return 0
        return u.DefWindowProcW(h, m, a, b)
    keep = proc(does)
    u.SetFocus.argtypes = [w.HWND]
    kind = Class(proc=keep, name="TerpPilotLab", back=6)
    u.RegisterClassW(c.byref(kind))
    top = u.CreateWindowExW(0, "TerpPilotLab", name, 0x10CF0000, x, y, 420, 260, None, None, None, None)
    box[0] = u.CreateWindowExW(0, "EDIT", "", 0x50200044, 0, 0, 400, 220, top, None, None, None)
    u.SendMessageW(w.HWND(box[0]), 0xC5, 0, 0)       # no limit
    u.SetFocus(box[0])
    freq, now = c.c_longlong(), c.c_longlong()
    k.QueryPerformanceFrequency(c.byref(freq))
    (OUT / f"{name}.up").write_text(f"{top} {box[0]} {os.getpid()}")
    seen, m = [], w.MSG()
    while u.GetMessageW(c.byref(m), None, 0, 0) > 0:
        if m.message in (0x100, 0x101, 0x102, 0x104, 0x105):
            k.QueryPerformanceCounter(c.byref(now))
            seen.append((m.message, m.wParam, now.value / freq.value))
        u.TranslateMessage(c.byref(m))
        u.DispatchMessageW(c.byref(m))
    (OUT / f"{name}.json").write_text(json.dumps(seen))


# ---- somebody who types -------------------------------------------------------------------
def typist(keys, rate, seed):
    import front
    r, sent = random.Random(seed), []

    def key(code, up):
        e = front.Input(1, front.Payload(key=front.Key(code, u.MapVirtualKeyW(code, 0), 2 * up, 0, TYPIST)))
        u.SendInput(1, c.byref(e), c.sizeof(e))
    u.SendInput.argtypes = [w.UINT, c.c_void_p, c.c_int]
    freq, now = c.c_longlong(), c.c_longlong()
    k.QueryPerformanceFrequency(c.byref(freq))
    while len(sent) < keys:
        for _ in range(r.randint(2, 14)):           # a few words, and then a look at what stands there
            code = r.choice(b"ABCDEFGHIJKLM ")
            k.QueryPerformanceCounter(c.byref(now))
            sent.append((code, now.value / freq.value))
            key(code, False)
            time.sleep(r.uniform(.3, .6) / rate)
            key(code, True)
            time.sleep(r.uniform(.4, .7) / rate)
        time.sleep(r.uniform(.6, 1.3))
    (OUT / "typed.json").write_text(json.dumps(sent))


# ---- a mate --------------------------------------------------------------------------------
class Me:
    """As much of TerpPilot as deaf.front needs."""
    focus_ms, report = 0, ""

    def __init__(self, hands):
        self.hands, self.told = hands, []

    def check(self):
        import leases
        if leases.me().ended:
            raise RuntimeError("stopped")

    def emit(self, kind, **more):
        self.told.append((kind, more))

    @staticmethod
    def knob(do, *what):
        import pilot
        return pilot.TerpPilot.knob(do, *what)


def mate(n, name, hwnd, pid, box, over, book):
    import types

    import deaf
    import hands
    import leases
    from page import client
    client()
    r = random.Random(n)
    with leases.HERE.join(name, named=()) as m:
        h = hands.Hands(f"crew-{n}")
        me, win = Me(h), types.SimpleNamespace(at=dict(window_id=hwnd, pid=pid), app="lab.exe", title=name)
        try:
            while not over.is_set():
                text, begun = "".join(r.choice("0123456789") for _ in range(r.choice((1, 6, 40)))), time.perf_counter()
                try:
                    step = leases.HERE.step(hwnd)
                    step.__enter__()
                except leases.Taken as e:           # then a mate looks again and goes on, as TerpPilot.act does
                    book.append((name, text, False, str(e), 0))
                    continue
                with contextlib.closing(types.SimpleNamespace(close=lambda: step.__exit__(None, None, None))):
                    got = deaf.front(me, win, "press_key", dict(win.at, key=text)) if len(text) == 1 else deaf.front(me, win, "type_text", dict(win.at, text=text))
                book.append((name, text, bool(got["ok"]), got["text"][:160], round(time.perf_counter() - begun, 2)))
        finally:
            h.close()


def main(args):
    keys = int(next((x[5:] for x in args if x.startswith("keys=")), 2000))
    outside, pause = "outside" in args, next((float(x[6:]) for x in args if x.startswith("pause=")), None)
    OUT.mkdir(parents=True, exist_ok=True)
    for x in OUT.iterdir():
        x.unlink()
    import front
    import leases
    front.PAUSE = front.PAUSE if pause is None else pause
    names = ["his", "blue", "coral", "green", "violet"]
    programs = [subprocess.Popen([sys.executable, str(HERE), "window", x, str(20 + 230 * i), str(20 + 90 * i)]) for i, x in enumerate(names)]
    at = {}
    for x in names:
        end = time.time() + 20
        while not (OUT / f"{x}.up").exists() and time.time() < end:
            time.sleep(.05)
        time.sleep(.2)
        at[x] = tuple(map(int, (OUT / f"{x}.up").read_text().split()))
    import hands
    h = hands.Hands("crew-lab")
    h.call("bring_to_front", pid=at["his"][2], window_id=at["his"][0])
    time.sleep(1)
    print("his window is in front:", u.GetForegroundWindow() == at["his"][0], flush=True)
    over, book = threading.Event(), []
    mates = [threading.Thread(target=mate, args=(n, x, at[x][0], at[x][2], at[x][1], over, book), daemon=True) for n, x in enumerate(names[1:], 1)]
    [x.start() for x in mates]
    begun = time.time()
    if outside:
        (OUT / "ready").write_text("1")
        end = time.time() + 1500
        while not (OUT / "typed.json").exists() and time.time() < end:
            time.sleep(.2)
    else:
        subprocess.run([sys.executable, str(HERE), "type", str(keys), "12", "5"])
    over.set()
    [x.join(90) for x in mates]
    time.sleep(.5)
    stuck = [x for x in range(1, 255) if u.GetAsyncKeyState(x) & 0x8000]
    texts = {}
    for x in names:
        n = u.SendMessageW(w.HWND(at[x][1]), 14, 0, 0)
        b = c.create_unicode_buffer(n + 1)
        u.SendMessageW(w.HWND(at[x][1]), 13, n + 1, b)
        texts[x] = b.value
        u.PostMessageW(w.HWND(at[x][0]), 16, 0, 0)
    [p.wait(10) for p in programs]
    h.close()
    sent = [tuple(x) for x in json.loads((OUT / "typed.json").read_text())]
    seen = json.loads((OUT / "his.json").read_text())
    tricks = sum(a == 0xFC for m, a, t in seen)         # a key that no keyboard has. The driver presses it to be let to the front, and no program does anything with it
    downs, ups = [(a, t) for m, a, t in seen if m == 0x100 and a != 0xFC], [a for m, a, t in seen if m == 0x101 and a != 0xFC]
    good = [a for a, _ in downs] == [a for a, _ in sent]
    chars = bytes(a for m, a, t in seen if m == 0x102).upper()
    if good and not outside and chars != bytes(a for a, _ in sent):
        print("the keys are right, but not the letters:", chars[:80])
        good = False
    pairs = sorted(a for a, _ in downs) == sorted(ups)
    if not pairs:
        import collections
        more, less = collections.Counter(ups) - collections.Counter(a for a, _ in downs), collections.Counter(a for a, _ in downs) - collections.Counter(ups)
        print("ups too many:", dict(more), "missing:", dict(less))
    late = sorted(1000 * (t - s) for (_, t), (_, s) in zip(downs, sent)) if good and not outside else []
    moments = list(leases.HERE.moments)
    broke = [m for m in moments if m[1]]
    mine = {x: sum(ch in "abcdefghijklm " for ch in texts[x].casefold()) for x in names[1:]}
    ok = [x for x in book if x[2]]
    print(f"{len(sent)} keys in {time.time() - begun:.0f} s; arrived in his window {len(downs)}, the same in the same order: {good}; each with its up: {pairs}; down at the end: {stuck}")
    print("empty keys of the driver in his window:", tricks)
    print("in the mates' windows of his letters:", mine, "| of theirs in his:", sum(ch.isdigit() for ch in texts["his"]))
    print(f"moments in front: {leases.HERE.turns} (last {len(moments)} looked at), he pressed something in {len(broke)} of them, keys lost {sum(m[2] for m in moments)}")
    at_ = lambda rows, p: round(sorted(rows)[min(len(rows) - 1, int(p * len(rows)))], 1) if rows else None
    print("a moment took ms: half", at_([m[0] for m in moments], .5), "95 of 100", at_([m[0] for m in moments], .95), "longest", at_([m[0] for m in moments], 1))
    if late:
        print("a key was late by ms: half", at_(late, .5), "95 of 100", at_(late, .95), "99", at_(late, .99), "latest", at_(late, 1))
    print(f"the mates did {len(ok)} of {len(book)} things;", "why not:", sorted({x[3] for x in book if not x[2]})[:6])
    whole = {x: "".join(t for n, t, done, *_ in book if n == x and done) for x in names[1:]}
    print("their text where all went well:", {x: texts[x] == whole[x] for x in whole if all(b[2] for b in book if b[0] == x)})
    if not good:
        n = next((i for i, (a, b) in enumerate(zip(downs, sent)) if a[0] != b[0]), min(len(downs), len(sent)))
        print("first difference at", n, "typed", bytes(x[0] for x in sent[n - 5:n + 10]), "arrived", bytes(x[0] for x in downs[n - 5:n + 10]))
    fine = good and pairs and not stuck and not any(mine.values()) and len(broke) > 0 and ok
    print("ALL GOOD" if fine else "FAILED")
    sys.exit(not fine)


if __name__ == "__main__":
    if sys.argv[1:2] == ["window"]:
        window(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
    elif sys.argv[1:2] == ["type"]:
        typist(int(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4]))
    else:
        main(sys.argv[1:])
