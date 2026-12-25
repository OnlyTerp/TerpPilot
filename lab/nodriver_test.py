"""Cua Driver can be missing: left out at the installation, taken away by security software, broken. TerpPilot still starts then, talks, and says what to do. Here the driver is a stand-in that is not there, dies or comes back. No window, no real driver.

    python lab/nodriver_test.py
"""
import json, os, subprocess, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")


def stand(how, book):
    """The other end of the pipe. bad: ends before it has said a word. weak: ends at the first thing it is asked. A press of "end" ends it as well."""
    if how == "bad": sys.exit(1)
    for line in sys.stdin:
        m = json.loads(line)
        if "id" not in m: continue
        r = dict(jsonrpc="2.0", id=m["id"], result=dict(serverInfo=dict(version="0"), content=[dict(type="text", text="ok")]))
        if m["method"] == "tools/call":
            with open(book, "a", encoding="utf-8") as f: f.write(m["params"]["name"] + "\n")
            if how == "weak" or m["params"]["arguments"].get("key") == "end": sys.exit()
        print(json.dumps(r), flush=True)


if sys.argv[1:2] == ["stand"]: stand(*sys.argv[2:4]); sys.exit()
import desktop, dictate, hands, native, system
good = []


def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen}")


real, home = subprocess.Popen, Path(tempfile.mkdtemp()); exe, book, how, tries = home / "cua-driver.exe", home / "done.txt", ["good"], []


def Popen(args, **k):
    """Windows' own answer when the file is not there, otherwise the stand-in."""
    tries.append(how[0])
    if not Path(args[0]).is_file(): raise FileNotFoundError(2, "The system cannot find the file specified")
    if how[0] == "blocked": raise PermissionError(13, "Access is denied")
    return real([sys.executable, __file__, "stand", how[0], str(book)], **k)


hands.subprocess = Fake(PIPE=subprocess.PIPE, DEVNULL=subprocess.DEVNULL, Popen=Popen)
did = lambda: book.read_text("utf-8").split() if book.exists() else []
at, made = dict(pid=1, window_id=0), []


def start(kind, there=True):
    how[0] = kind; exe.write_text("") if there else exe.unlink(missing_ok=True); book.unlink(missing_ok=True); tries.clear()
    made.append(h := hands.Hands("nodriver", exe)); return h


def failed(r): return r["ok"] is False and r.get("missing") and "install.cmd -Keep" in r["text"] and "Error" not in r["text"] and {"data", "ms", "image"} <= set(r)


# ---- not there at all
h, said = start("good", there=False), []; check("no driver: the hands are there all the same, and know it", h.missing and h.version == "?")
r = [h.call(tool, **a) for tool, a in (("click", dict(at, element_token="s1:2")), ("type_text", dict(at, text="hello")), ("press_key", dict(at, key="return")), ("hotkey", dict(at, keys=["ctrl", "s"])), ("bring_to_front", at), ("list_windows", {}), ("get_window_state", at))]
check("whatever is pressed, typed or read has failed, in words that say what to do", all(map(failed, r)) and not did(), r)
h.tells(said.append); h.call("click", **at, x=1, y=2); h.call("list_windows"); check("he is told once, also when that was known before the bar was there", said == [h.missing], said)
check("nobody is told to switch off what protects this PC", not any(x in h.missing.casefold() for x in ("security", "antivirus", "defender", "exclusion")))
h.call("set_agent_cursor_enabled", enabled=False); exe.write_text(""); r = h.call("click", **at, x=1, y=2); check("it is put back: the next press works, and its cursor is hidden first", r["ok"] and "missing" not in r and not h.missing and did() == ["set_agent_cursor_enabled", "click"], (r, did()))

# ---- there, and it does not start
for kind in ("blocked", "bad"):
    h = start(kind); before = time.perf_counter(); r = [h.call("click", **at, x=1, y=2) for _ in range(5)]
    check(f"{kind}: every press has failed, and it is not started again for each", h.missing and all(map(failed, r)) and len(tries) == 1 and time.perf_counter() - before < 2 and not did(), (tries, r))
    how[0] = "good"; check(f"{kind}: not before its time", failed(h.call("list_windows")) and len(tries) == 1)
    gaps = []
    if kind == "bad":
        how[0] = kind; waits, h.tell = time.monotonic, said.clear() or said.append; now = [waits()]; hands.time = Fake(monotonic=lambda: now[0], perf_counter=time.perf_counter, sleep=time.sleep)
        for second in range(100):
            now[0] += 1; n = len(tries); h.call("list_windows"); len(tries) > n and gaps.append(second + 1)
        hands.time = time; how[0] = "good"; h.started = time.monotonic(); check("bad: it is tried after one second, then ever more seldom, and he is told once", gaps == [1, 3, 7, 15, 31, 61, 91] and said == [h.missing], (gaps, said))
    tries[:] = tries[:1]; h.started -= hands.AGAIN; r = h.call("click", **at, x=1, y=2); check(f"{kind}: later it is tried again, and works", r["ok"] and len(tries) == 2 and did() == ["click"], (tries, r))
h = start("weak"); r = h.call("list_windows"); check("one that ends at every question is a failure too, not an error of the program", failed(r), r)

# ---- it goes while TerpPilot runs
h, said = start("good"), []; h.tells(said.append); check("all is well: nothing is said", h.call("click", **at, x=1, y=2)["ok"] and not said)
exe.unlink(); r = h.call("press_key", **at, key="end"); check("it ends in the middle of a press and is gone: a failure, and nobody knows whether it ran", failed(r) and "nobody knows" in r["text"] and said == [h.missing], (r, said))
r = h.call("click", **at, x=1, y=2); check("the press after that was not sent, and that is all it says", failed(r) and "nobody knows" not in r["text"] and did() == ["click", "press_key"] and len(said) == 1, (r, did()))
exe.write_text(""); check("and it comes back by itself", h.call("click", **at, x=1, y=2)["ok"] and did()[-1] == "click")

# ---- the private window comes first
h = start("good", there=False); asked, was = [], hands.gaming.closed
def closed(hwnd, look=False): asked.append((hwnd, look, len(tries))); return "that window is private"
hands.gaming.closed = closed
try:
    exe.write_text(""); n = len(tries); r = h.call("get_window_state", pid=1, window_id=5, include_accessibility_tree=False)
    check("a private window: that is the answer, before anybody looks for a driver", r == dict(ok=False, text="that window is private", data={}, ms=0, image=None, private=True) and asked == [(5, True, n)] and len(tries) == n, (r, asked, tries))
finally: hands.gaming.closed = was

# ---- which windows there are
h = start("good", there=False); rows = {11: ("chrome.exe", "Orders", (0, 0, 900, 700, False, 0)), 12: ("notepad.exe", "Notes", (-32000, -32000, -31840, -31972, True, 0)), 13: ("excel.exe", "Elsewhere", (0, 0, 900, 700, False, 2)), 14: ("tool.exe", "Palette", (0, 0, 300, 300, False, 0)), 15: ("explorer.exe", "Program Manager", (0, 0, 1920, 1080, False, 0)), 16: ("word.exe", "Letter", (5, 5, 800, 600, False, 0)), 17: ("me.exe", "TerpPilot", (0, 0, 400, 90, False, 0))}
first = native.u, native.titles; native.titles, native.shape, system.program = lambda: [(n, n + 100, x[1]) for n, x in rows.items()], lambda n: rows[n][2], lambda pid: rows[pid - 100][0]
native.u, desktop.page.modern = Fake(GetWindowLongW=lambda n, _: 0x80 if getattr(n, "value", n) == 14 else 0), lambda n: False
d = desktop.Desktop(h, mine=lambda pid: pid == 117); d.watching = False; seen = d.windows()
check("without a driver Windows' own list does: in order, not what is hidden, and never TerpPilot itself", [x["window_id"] for x in seen] == [11, 16, 12] and [x["app_name"] for x in seen] == ["chrome.exe", "word.exe", "notepad.exe"], seen)
check("so a request begins with the window in front, as always", d.current().at == dict(pid=111, window_id=11))
try: d.current().read(); why = ""
except desktop.Stop as e: why = str(e)
check("a window that only the driver reads says why it cannot be read", "install.cmd -Keep" in why, why)
d.hands = Fake(call=lambda *a, **k: dict(ok=False, text="busy", data={}))
d.listed = [], [], 0.0
try: d.windows(); why = ""
except desktop.Stop as e: why = str(e)
check("a driver that is there and says no is still believed", why == "cannot list the windows: busy", why)
box = dictate.Box.__new__(dictate.Box); box.page = box.hwnd = None; box.window, box.hands = Fake(at=at), h; exe.unlink(missing_ok=True)
try: box.erase(2); why = ""
except dictate.NoBox as e: why = str(e)
check('"scratch that" without a driver does not count as done', why, why)
for h in made: h.close()
check("all of them can be closed", True)


def whole():
    """The program itself, as it starts for him: a brain that is a stand-in, no voice and no driver."""
    import soak_test as soak; from soak_test import app, parts
    soak.how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", ["none"]
    app.pc.player.ask = lambda *a: {}          # what plays is no matter here, and is asked in PowerShell
    app.Hands = lambda session: hands.Hands(session, exe); exe.unlink(missing_ok=True); out = []
    server = app.Server(port=soak.free(), logs=home / "calls"); server.push = lambda **m: out.append(m); server.prepare(); s = server.session
    try:
        kinds, notes = [m["t"] for m in out], [m["text"] for m in out if m["t"] == "note" and "Cua Driver" in m["text"]]
        check("TerpPilot starts without a driver, and the bar says so once, after it is ready", s and "ready" in kinds and len(notes) == 1 and kinds.index("ready") < next(i for i, m in enumerate(out) if m.get("text") == notes[0]), out)
        s.desktop.windows(); s.hands.call("click", **at, x=1, y=1); s.hands.call("click", **at, x=1, y=1)
        check("no request says it a second time in the bar", sum("Cua Driver" in str(m.get("text")) for m in out) == 1, out)
        s.timers.add(600, "tea"); check("a timer needs no driver", len(s.timers.list) == 1)
        soak.how(claude="say"); r = s.terppilot.run("What is the capital of France?", s.desktop.current(), 4, s.desktop); check("nor does a question", r and r["status"] in ("answer", "done") and not r.get("why"), r)
    finally: s.close(); soak.clear_up()


native.u, native.titles = first; whole()
print("all good" if all(good) else f"{good.count(False)} WRONG"); sys.exit(not all(good))
