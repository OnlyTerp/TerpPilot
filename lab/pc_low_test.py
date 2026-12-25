"""Weak PCs: two cores, a hard disk, a processor without AVX. With stand-ins: nothing is started, opened or listened to, and no model is loaded.

    python lab/pc_low_test.py
"""
from here import SCRATCH
import os, subprocess, sys, tempfile, threading, time, types
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


def threads():
    """The speech model on the processor takes no more threads than the PC has."""
    import ears, light
    asked, had, count = [], light.whisper, os.cpu_count
    light.whisper = lambda part="": types.SimpleNamespace(WhisperModel=lambda name, **k: asked.append(k) or types.SimpleNamespace(), download_model=lambda *a, **k: "here")
    try:
        for n, want in (2, 2), (4, 4), (16, 6), (None, 4):
            os.cpu_count = lambda: n
            ears.load("auto", "cpu"); check(f"{n} threads in the PC: the ears take {want}", asked[-1]["cpu_threads"] == want, asked[-1])
    finally: light.whisper, os.cpu_count = had, count


def behind():
    """He talks for three seconds while it speaks. A look at the first words that takes too long is not followed by another one."""
    import ears
    looks, done, read, voices = [], threading.Event(), ears.read, ears.voices
    ears.voices = lambda: None
    try:
        for slow, most, least in (1.3, 2, 1), (.01, 9, 4):
            looks.clear(); done.clear()
            ears.read = lambda model, sound, likely=None: time.sleep(slow) or looks.append(len(sound)) or "put the milk on the list"
            e = ears.Ears(lambda *a: done.set(), model=types.SimpleNamespace(), whole=True, watch=lambda: True, want=dict(use="auto", device="cpu")); e.up.wait(5)
            rng, begun = np.random.default_rng(1), time.perf_counter()
            for i in range(115):                # quiet, three seconds of talking, quiet
                loud = .2 if 10 <= i < 104 else .0005
                e.feed((rng.standard_normal(ears.FRAME) * loud * 32767).clip(-32768, 32767).astype(np.int16).tobytes()); time.sleep(max(0, begun + (i + 1) * .032 - time.perf_counter()))
            ended = time.perf_counter(); heard = done.wait(12); late = time.perf_counter() - ended; e.close()
            check(f"a look takes {slow} s: {least} to {most} looks at the first words, and then the sentence", heard and least <= len(looks) - 1 <= most, looks)
            if slow > 1: check("  and the whole sentence is there three seconds after he ended", late < 3, late)
    finally: ears.read, ears.voices = read, voices


def unfit():
    """A processor without AVX. Claude Code crashes there before it can look whether somebody is signed in, and "Sign in" would lead nowhere, again and again."""
    import accounts, doctor
    run, program, now = accounts.subprocess.run, accounts.program, []
    accounts.program = lambda who: "x"; accounts.subprocess.run = lambda *a, **k: now[0]
    says = lambda code, out="", err="": now.__setitem__(slice(None), [types.SimpleNamespace(returncode=code, stdout=out, stderr=err)])
    try:
        says(3, err="Bun v1.3.14 Windows x64 (baseline)\nFeatures: no_avx2 no_avx\nCPU lacks AVX support. Please consider upgrading to a newer CPU.\npanic(thread 12652): attempt to use null value")
        check("its own words for it: it cannot run here", accounts.state("claude") == "unfit", accounts.state("claude"))
        line, under, click = accounts.words("claude", accounts.state("claude")); check("  he is told why, and gets no Sign in to click", "cannot run" in line and "AVX" in under and not click, (line, under, click))
        used, accounts.used = accounts.used, lambda s=None: ["claude"]; check("  and the start waits for another choice", accounts.wanting() == [("claude", "unfit")], accounts.wanting()); accounts.used = used
        doctor.SHORT = True; doctor.rows.clear(); doctor.signed_in("claude"); last = doctor.rows[-1]
        check("  the health check says the same", last["name"] == "Claude Code" and not last["ok"] and "AVX" in last["seen"] and "choose something else" in last["fix"], last)
        for code in 0xC000001D, 0xC000001D - 2**32: says(code); check(f"  Windows ended it, {code}: the same", accounts.state("claude") == "unfit" == accounts.state("chatgpt"), accounts.state("claude"))
        says(1, '{"loggedIn": false}'); check("signed out stays signed out", accounts.state("claude") == "out")
        says(0, '{"loggedIn": true}', "warn: CPU lacks AVX support, strange crashes may occur."); check("a warning alone, and it runs: signed in", accounts.state("claude") == "in", accounts.state("claude"))
    finally: accounts.subprocess.run, accounts.program = run, program


def hearing():
    """The health check says how long he waits for each sentence, and what helps."""
    import doctor
    home, here = Path(tempfile.mkdtemp(dir=SCRATCH)), doctor.HERE
    doctor.SHORT, doctor.HERE = True, home
    try:
        for wait, use in (.01, "auto"), (2.2, "auto"), (2.2, "tiny"):
            (home / "ears.py").write_text(f"import time, types\nimport numpy as np\nRATE = 16000\ndef load(*a): return types.SimpleNamespace(model=types.SimpleNamespace(device='cpu', encode=1))\ndef read(*a): time.sleep({wait})\n")
            doctor.rows.clear(); doctor.ears(dict(ears=dict(use=use, device="cpu"), voice=dict(use="local"))); r = doctor.rows
            check(f"{wait} s for a sentence with {use!r}: it is said", r and r[0]["ok"] and "writes a sentence down in" in r[0]["seen"], r)
            if wait < 1: check("  and nothing more", len(r) == 1, r)
            else: check("  a note, no fault, and a smaller model if there is one", len(r) == 2 and not r[1]["ok"] and not r[1]["needed"] and ('"tiny"' in r[1]["fix"]) == (use == "auto"), r)
    finally: doctor.HERE = here


class Clock:
    """Time that only passes while somebody sleeps."""
    def __init__(self): self.at = 1000.0
    def sleep(self, s): self.at += max(s, .001)
    def __getattr__(self, name): return (lambda: self.at) if name in ("time", "perf_counter", "monotonic") else getattr(time, name)


def disk():
    """An app and a browser that come from a hard disk. What stands still is given up as soon as before."""
    import desktop
    from pilot import Stop
    clock, had, launch, tabs, listed = Clock(), desktop.time, desktop.native.launch, desktop.page.tabs, desktop.psutil.process_iter
    d = desktop.Desktop.__new__(desktop.Desktop); d.apps, d.front, d.numbers, d.only, d.mine, d.seen, state = {"libreoffice writer": dict(name="LibreOffice Writer", launch_path="x")}, None, {}, None, lambda pid: pid == 1, {}, {}
    class Shown:
        url, body, title, app = "https://example.com/", (1, 2), "", "chrome.exe"
        def read(self): return self
        def settle(self, *a): return self
        def click(self, *a): pass
        def visit(self, *a): pass         # so it is a page that can be read, and not only a window
    class Process:
        def __init__(self, pid, born, reads): self.pid, self.born, self.reads = pid, born, reads
        def create_time(self): return self.born
        def memory_info(self): return types.SimpleNamespace(num_page_faults=int(self.reads * clock.at))
        def cpu_times(self): return types.SimpleNamespace(user=0, system=0)
    def started(*a): state["at"] = clock.at
    up = lambda: "at" in state and clock.at >= state["at"] + state["needs"]
    d.titled, d.front_of, d.at, d.opener = lambda n: None, lambda x: Shown(), lambda x: Shown(), started
    def tried(what, needs, reads=400, stopped=None, own=False):
        state.clear(); state["needs"] = needs; begun = clock.at
        desktop.psutil.process_iter = lambda *a: [Process(1, begun, 900), Process(5, 0, 900)] + ([Process(1 if own else 77, state["at"], reads if not up() else 1)] if "at" in state else [])
        d.quit = lambda: stopped is not None and clock.at - begun > stopped
        try: got = what()
        except Stop as e: got = str(e)
        return got, clock.at - begun
    desktop.time, desktop.native.launch, desktop.page.tabs = clock, started, lambda h: [dict(id=1, label="Example", selected=True)] if up() else []
    try:
        app, web = lambda: d.open("libreoffice writer"), lambda: d.go("https://example.com/")
        d.windows = lambda: [dict(window_id=7, app_name="soffice.bin", title="Untitled 1 - LibreOffice Writer", pid=77, minimized=False)] if up() else []
        for needs in 3, 25, 40: got, took = tried(app, needs); check(f"an app whose window comes after {needs} s is opened, and not a moment later than that", isinstance(got, Shown) and took < needs + 1.5, (got, took))
        got, took = tried(app, 999, reads=1); check("one that is up and shows no window: said after 13 s, as before", "did not appear" in str(got) and took < 14, (got, took))
        got, took = tried(app, 999); check("one that never gets there: not waited for without end", "did not appear" in str(got) and 40 < took < 48, (got, took))
        got, took = tried(app, 999, own=True); check("TerpPilot's own programs do not count as the app", took < 14, (got, took))
        got, took = tried(app, 999, stopped=15); check("he says stop meanwhile: it ends", took < 17, (got, took))
        d.windows = lambda: [dict(window_id=7, app_name="chrome.exe", title="Example", pid=77, minimized=False)] if up() else []
        for needs in 2, 11.9, 30: got, took = tried(web, needs); check(f"a browser that needs {needs} s to start shows the page", isinstance(got, Shown) and took < needs + 1.5, (got, took))
        Shown.url, Shown.loading, was = "", lambda self: clock.at - state["at"] < 16, Shown.read; Shown.read = lambda self: setattr(self, "url", "https://example.com/" if clock.at - state["at"] > 15 else "") or self
        got, took = tried(web, 1); check("a page that the browser is still loading after 15 s is waited for", isinstance(got, Shown) and took < 17, (got, took))
        Shown.loading, Shown.read = lambda self: False, was
        got, took = tried(web, 1); check("one that does not come at all: said after 12 s, as before", "too long to load" in str(got) and took < 14, (got, took))
    finally: desktop.time, desktop.native.launch, desktop.page.tabs, desktop.psutil.process_iter = had, launch, tabs, listed
    if desktop.psutil.Process().memory_info().num_page_faults: got = work(desktop); check("Windows really tells which program that just started is at work, and which one sleeps", got == (True, False), got)
    else: print("left out: this Windows counts no page faults")          # wine


def work(desktop):
    """The real question to Windows, with a Python that keeps itself busy, and then one that sleeps."""
    d, out = desktop.Desktop.__new__(desktop.Desktop), []; d.mine = None
    for does in "while time.time() < end: bytearray(9_000_000)", "time.sleep(20)":
        since = time.time() - .5; p = subprocess.Popen([sys.executable, "-c", f"import time\nend = time.time() + 20\n{does}"], creationflags=0x08000000); time.sleep(3)
        try: d.only = {p.pid, *(x.pid for x in desktop.psutil.Process(p.pid).children())}; out.append(d.starting(since))
        finally: [x.kill() for x in desktop.psutil.Process(p.pid).children()]; p.kill()
    return tuple(out)


def window():
    """The bar's program needs half a minute from a cold disk. The real main() of app.py, with a clock of its own and nothing real behind it."""
    import app
    clock = Clock(); names = "time find_window another shell edge native access hotkey stage".split(); had = {n: getattr(app, n) for n in names}; exits = app.os._exit
    class Up(Exception): pass
    def tried(needs, ends=None):
        """What became of it, and after how many seconds."""
        begun = clock.at
        def pill(): raise Up
        class Server:
            settings, port, key, url, window, shelled, session, closed = dict(record=False, hold=""), 1, "k", "u", None, False, None, threading.Event()
            socket = property(lambda s: object() if clock.at - begun > needs else None)
            run = ahead = push = lambda s, *a, **k: None
        app.access = types.SimpleNamespace(Watch=lambda *a: pill()); program = types.SimpleNamespace(pid=0, poll=lambda: 0 if ends is not None and clock.at - begun > ends else None)
        app.shell = lambda *a, **k: program
        app.subprocess.run, run = lambda *a, **k: None, app.subprocess.run
        try: app.main(Server(), Path(tempfile.mkdtemp(dir=SCRATCH)))
        except Up: return "up", clock.at - begun
        except RuntimeError as e: return str(e), clock.at - begun
        finally: app.subprocess.run = run
    app.time, app.native = clock, types.SimpleNamespace(ahead=lambda: None, u=None, k=app.native.k); app.find_window = lambda *a: None
    try:
        for needs in 1, 35: got = tried(needs); check(f"a window that needs {needs} s opens, and nobody waits longer", got[0] == "up" and got[1] < needs + 1, got)
        got = tried(999); check("one that never comes is given up", "did not open" in got[0] and got[1] < 62, got)
        got = tried(999, ends=2); check("one that ended is not waited for", "did not open" in got[0] and got[1] < 6, got)
    finally:
        for n, x in had.items(): setattr(app, n, x)
        app.os._exit = exits


def crash():
    """The graphics driver ends the program behind the windows. The real main() and the real server; the windows are stand-ins that connect as main.js and its page do, and a number that Windows would give stands for the crash."""
    import app, aiohttp, asyncio
    names = "shell find_window hotkey film".split(); had, run, leave, box = {n: getattr(app, n) for n in names}, app.subprocess.run, app.os._exit, (app.Server.prepare, app.access.Watch)
    class Over(Exception): pass
    def windows(*ends, later=.6):
        """Each windows' program in turn ends like that, some time after it is there; None: it says that it goes. Behind it the last one is quit."""
        started, notes, calls = [], [], []; server = app.Server(port=0, logs=(home := Path(tempfile.mkdtemp(dir=SCRATCH))) / "calls", test=False)
        import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); server.port = s.getsockname()[1]; s.close()
        class Program:
            def __init__(self, extra): self.pid, self.code, self.how = 5000 + len(started), None, ends[len(started)] if len(started) < len(ends) else None; self.extra = extra; started.append(self); threading.Thread(target=lambda: asyncio.run(self.live()), daemon=True).start()
            def poll(self): return self.code
            async def live(self):
                at = f"ws://127.0.0.1:{server.port}/live?k={server.key}"; head = {"Origin": f"http://127.0.0.1:{server.port}"}
                async with aiohttp.ClientSession() as c:
                    shell = await c.ws_connect(at + "&role=shell", headers=head)
                    if self.how == "early": self.code = 0x80000003; return
                    page = await c.ws_connect(at, headers=head); end = time.time() + later
                    while time.time() < end:
                        if server.session and self is started[0]: server.session.state = "live"
                        try: m = await page.receive_json(timeout=.1); m.get("t") == "note" and notes.append(m["text"])
                        except (asyncio.TimeoutError, TypeError): pass
                    if self.how in (None, "quit crash"): await shell.send_json(dict(t="shell gone", why="tray")); await asyncio.sleep(.1)
                self.code = 1 if self.how is None else 0x80000003 if self.how == "quit crash" else self.how          # its connections go first, the number comes a moment later
        class Session:
            def __init__(self, pid): self.shell_pid, self.state, self.host, self.wake, self.drafting = pid, "idle", types.SimpleNamespace(addons={}), None, False; self.line = types.SimpleNamespace(shown=None); self.own = {pid}; self.dictation = types.SimpleNamespace(drop=lambda: None, on=False)
            def end(self, why="", call=None): self.state == "live" and calls.append(why); self.state = "idle"
            def rings(self): return None
            def back_again(self): pass
            def log(self, *a, **k): pass
            def close(self): calls.append("closed")
            def follow_window(self, pid): self.shell_pid = pid; calls.append(pid)
        app.Server.prepare = lambda self, pid=None: setattr(self, "session", Session(pid)); app.shell = lambda *a, **k: Program(a[3:]); app.find_window = lambda *a: None; app.film = lambda was: None
        app.access.Watch = lambda *a: types.SimpleNamespace(start=lambda: None); app.hotkey = lambda *a, **k: ""
        app.subprocess.run = lambda *a, **k: None
        def left(code): raise Over(code)
        app.os._exit = left; said = "quiet"; server.pressed = lambda: None
        stop = threading.Timer(25, server.closed.set); stop.start()
        try: app.main(server, home)
        except Over: pass
        except RuntimeError as e: said = (type(e).__name__, str(e))
        finally: late = not stop.is_alive(); stop.cancel()
        text = (home / "trouble.txt").read_text("utf-8") if (home / "trouble.txt").exists() else ""
        return types.SimpleNamespace(plain=["--disable-gpu" in p.extra for p in started], said=said, notes=notes, calls=calls, log=text, late=late)
    try:
        r = windows(0x80000003); check("a graphics driver ends the windows: they are back once, without the graphics card, and Quit still ends it", r.plain == [False, True] and r.said == "quiet" and not r.late, vars(r))
        check("  the call that was open is over, so no microphone stays open", r.calls.count("the window closed") == 1, r.calls)
        check("  the new ones are known as its own", 5001 in r.calls, r.calls)
        check("  he is told, and what happened is written down", len(r.notes) == 1 and "graphics card" in r.notes[0] and "0x80000003" in r.log, (r.notes, r.log))
        r = windows(0x80000003, 0xC0000005); check("they crash again: no third time, and a plain word", r.plain == [False, True] and r.said[0] == "Gone" and "crashed twice" in r.said[1] and r.calls[-1] == "closed" and not r.late, vars(r))
        r = windows("early"); check("a crash before the bar is there: the same", r.plain == [False, True] and r.said == "quiet" and not r.late, vars(r))
        r = windows("early", "early"); check("  and twice: it does not go on trying", r.plain == [False, True] and r.said[0] == "Gone" and not r.late, vars(r))
        for name, how in ("Quit", None), ("Quit, and a crash on the way out", "quit crash"), ("ended in the Task Manager", 1), ("ended by another tool", 0xFFFFFFFF), ("the PC shuts down", 0xC000013A):
            r = windows(how); check(f"{name}: it stays closed", r.plain == [False] and r.said == "quiet" and not r.late, vars(r))
    finally:
        for n, x in had.items(): setattr(app, n, x)
        app.subprocess.run, app.os._exit, (app.Server.prepare, app.access.Watch) = run, leave, box


if __name__ == "__main__":
    for part in threads, behind, unfit, hearing, disk, window, crash: part()
    print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(bool(bad) or not good)
