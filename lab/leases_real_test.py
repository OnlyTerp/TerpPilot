"""Four mates on a real desktop: one clipboard, one browser, new apps, and he types all the while.

    python lab/leases_real_test.py            all of it, about three minutes
    python lab/leases_real_test.py clipboard browser apps      some of it

Only on a guest with a signed-in desktop: windows open, and the clipboard is used. Needs Cua Driver and a browser made from Chrome as the usual one.
"""
import ctypes as c
import http.server
import json
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes as w


import front_real_test as real
from front_real_test import OUT, u

sys.argv[0] = "guest"           # native.launch opens no address for a test, because of whoever uses the PC. Here nobody does
bad, NAMES = [], ["blue", "coral", "green", "violet"]


def check(what, good, more=""):
    print(("ok   " if good else "FAIL ") + what + (f"  {more}" if more != "" and not good else ""), flush=True)
    good or bad.append(what)


def windows(names):
    programs, at = [], {}
    for i, x in enumerate(names):
        programs.append(subprocess.Popen([sys.executable, str(real.HERE), "window", x, str(20 + 230 * i), str(20 + 60 * i)]))
        end = time.time() + 20
        while not (OUT / f"{x}.up").exists() and time.time() < end:
            time.sleep(.05)
        time.sleep(.2)
        at[x] = tuple(map(int, (OUT / f"{x}.up").read_text().split()))
    return programs, at


def text(box):
    n = u.SendMessageW(w.HWND(box), 14, 0, 0)
    b = c.create_unicode_buffer(n + 1)
    u.SendMessageW(w.HWND(box), 13, n + 1, b)
    return b.value


def close(programs, at):
    for x in at.values():
        u.PostMessageW(w.HWND(x[0]), 16, 0, 0)
    [p.wait(10) for p in programs]


def crew(jobs, wait=120):
    """name -> function. Each on its own thread, as that mate. Gives name -> what came of it."""
    import leases
    out = {}

    def go(name, job):
        from page import client
        client()
        try:
            with leases.HERE.join(name):
                out[name] = job(name)
        except Exception as e:
            out[name] = e
    all_ = [threading.Thread(target=go, args=x, daemon=True) for x in jobs.items()]
    [x.start() for x in all_]
    end = time.time() + wait
    [x.join(max(0, end - time.time())) for x in all_]
    return out | {f"{n} hangs": True for n, x in zip(jobs, all_) if x.is_alive()}


# ---- the clipboard -------------------------------------------------------------------------
def clipboard():
    import borrow
    import leases
    programs, at = windows([*NAMES, "his"])          # the last one is in front, and that is his
    own = u.RegisterClipboardFormatW("TerpPilot lab")
    his = [(13, "what he copied\0".encode("utf-16-le")), (u.RegisterClipboardFormatW("HTML Format"), b"<b>what he copied</b>\0"), (own, bytes(range(256)))]
    x = borrow.Clip()
    x.fill(his)
    before = [(n, d) for n, d in borrow.Clip().read() if n in dict(his)]

    def pastes(name):
        for i in range(25):
            with leases.HERE.step(at[name][0]), borrow.Clip() as clip:
                clip.put(f"{name} {i} ")
                time.sleep(.004 * (i % 3))
                leases.need(at[name][1])
                u.SendMessageW(w.HWND(at[name][1]), 0x302, 0, 0)
    out = crew({n: pastes for n in NAMES})
    check("nobody failed at the clipboard", not any(out.values()), out)
    check("100 pastes of four mates: each has only its own words, in their order", all(text(at[n][1]) == "".join(f"{n} {i} " for i in range(25)) for n in NAMES), {n: text(at[n][1])[:90] for n in NAMES})
    after = [(n, d) for n, d in borrow.Clip().read() if n in dict(his)]
    check("his things are on it again, every kind to the byte", before == after == [(n, d) for n, d in after] and len(after) == 3, (len(before), len(after)))

    def with_him(name):
        for i in range(10):
            with leases.HERE.step(at[name][0]), borrow.Clip() as clip:
                clip.put(f"{name} ")
                if name == "blue" and i == 5:
                    theirs = borrow.Clip()          # he copies something, by hand, in the middle of a loan
                    theirs.fill([(13, "copied meanwhile\0".encode("utf-16-le"))])
                time.sleep(.003)
    out = crew({n: with_him for n in NAMES})
    check("what he copies in the middle stays", not any(out.values()) and borrow.Clip().text() == "copied meanwhile", (out, borrow.Clip().text()))
    close(programs, at)


# ---- one browser -----------------------------------------------------------------------------
class Site(http.server.BaseHTTPRequestHandler):
    got = []

    def do_GET(self):
        n = self.path.strip("/")
        body = f"<!doctype html><title>Page {n}</title><h1>Page {n}</h1><form action='/sent'><label>Your name <input name=who></label><input type=hidden name=page value='{n}'><button>Save it</button></form>".encode()
        if n.startswith("sent"):
            Site.got.append(n)
            body = b"<!doctype html><title>Saved</title><h1>Saved</h1>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


def desk():
    import desktop
    import hands
    h = hands.Hands(f"crew-{threading.get_ident()}")
    d = desktop.Desktop(h)
    d.watching = False
    return h, d


def browser():
    import desktop
    import leases
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    at = f"http://127.0.0.1:{server.server_port}/"
    print("     the usual browser:", desktop.Desktop.browser(), flush=True)
    subprocess.Popen([desktop.Desktop.browser(), "--new-window", "--no-first-run", at + "his"])       # his own window of it
    time.sleep(6)
    his = u.GetForegroundWindow()
    steals, over = [], threading.Event()

    def looks():
        while not over.is_set():
            f = u.GetForegroundWindow()
            if f != his:
                steals.append((round(time.time() - begun, 2), f))
            time.sleep(.005)
    begun = time.time()
    threading.Thread(target=looks, daemon=True).start()

    def fills(name):
        h, d = desk()
        try:
            begun = time.time()
            page = d.go(at + name)
            print(f"      {name}: its window after {time.time() - begun:.1f} s", flush=True)
            hwnd = page.at["window_id"]
            row = next(r for r in page.read().body if r["role"] == "Edit")
            with leases.HERE.step(hwnd):
                page.set(row, f"typed by {name}")
            row = next(r for r in page.read().body if r["role"] == "Button")
            with leases.HERE.step(hwnd):
                page.click(row)
            end = time.time() + 8
            while "Saved" not in page.read().title and time.time() < end:
                time.sleep(.1)
            time.sleep(1)
            return hwnd, page.title
        finally:
            h.close()
    out = crew({n: fills for n in NAMES})
    over.set()
    good = {n: r for n, r in out.items() if isinstance(r, tuple)}
    print("     ", out, round(time.time() - begun, 1), "s")
    check("four mates on one site each have a window of their own, and none has his", len(good) == 4 and len({r[0] for r in good.values()}) == 4 and his not in [r[0] for r in good.values()], out)
    want = sorted(f"sent?who=typed+by+{n}&page={n}" for n in NAMES)
    check("each form went out once, with its own words", sorted(Site.got) == want, Site.got)
    gaps, last = [], -9
    for t, f in steals:                         # one row for each time that it was away
        gaps.append([f, t, t]) if t - last > .05 or gaps[-1][0] != f else gaps[-1].__setitem__(2, t)
        last = t
    print("      his window was away for (s):", [round(b - a, 2) for _, a, b in gaps])
    check("a new window that comes up in front of him goes behind again within half a second", all(b - a < .5 for _, a, b in gaps), gaps)
    server.shutdown()
    for r in good.values():
        u.PostMessageW(w.HWND(r[0]), 16, 0, 0)
    u.PostMessageW(w.HWND(his), 16, 0, 0)


# ---- new apps while he types -------------------------------------------------------------------
def apps():
    import front
    import hands
    front.also = 0
    programs, at = windows(["his"])
    h = hands.Hands("crew-lab")
    h.call("bring_to_front", pid=at["his"][2], window_id=at["his"][0])
    time.sleep(.5)
    job = subprocess.Popen([sys.executable, str(real.HERE), "type", "260", "12", "3"])
    time.sleep(1)

    def opens(name):
        mine, d = desk()
        try:
            out = []
            for app in ("notepad", "notepad") if name != "violet" else ("wordpad", "paint"):
                try:
                    out.append(d.open(app).at["window_id"])
                except Exception as e:
                    out.append(str(e))
            return out
        finally:
            mine.close()
    out = crew({n: opens for n in NAMES})
    print("     ", out)
    job.wait(120)
    time.sleep(.3)
    close(programs, at)
    sent = [a for a, _ in json.loads((OUT / "typed.json").read_text())]
    seen = [a for m, a, _ in json.loads((OUT / "his.json").read_text()) if m == 0x100]
    got = [x for n in NAMES for x in {x for x in out.get(n) or [] if isinstance(x, int)}]          # asked for the same app again, a mate gets the one that it has
    check("mates that start the same app each get a window of their own", len(got) == len(set(got)) and len(got) >= 4, out)
    check("he typed all the while, and every key arrived in his window", seen == sent, f"{len(seen)} of {len(sent)}")
    for x in got:
        u.PostMessageW(w.HWND(x), 16, 0, 0)
    h.close()


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for x in OUT.iterdir():
        x.unlink()
    for f in (clipboard, browser, apps):
        if not sys.argv[1:] or f.__name__ in sys.argv[1:]:
            print(f.__name__, flush=True)
            for x in OUT.glob("*.up"):
                x.unlink()
            f()
    print(f"{len(bad)} failed" if bad else "all good")
    os._exit(bool(bad))
