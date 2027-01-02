"""His stop does not wait for a call that nobody can end, and nothing that was left behind does anything later. Stand-ins for the driver, a page and a part. No window, no model.

    python lab/stopnow_test.py
"""
import json, os, subprocess, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")


def stand(book):
    """A driver that takes 2 s to read a window and 20 ms for each letter. What it did it writes down when it is done."""
    note = lambda *x: open(book, "a", encoding="utf-8").write(json.dumps(x) + "\n")
    for line in sys.stdin:
        q = json.loads(line)
        if "id" not in q: continue
        r = dict(serverInfo=dict(version="1"))
        if q["method"] == "tools/call":
            tool, a = q["params"]["name"], q["params"]["arguments"]
            if tool == "get_window_state": time.sleep(2)
            for x in a.get("text", ""): time.sleep(.02); note("letter", x)
            if tool == "press_key": note("down"); time.sleep(.3); note("up")
            note(tool); r = dict(content=[], structuredContent=dict(windows=[], elements=[], snapshot_id="s1"))
        print(json.dumps(dict(jsonrpc="2.0", id=q["id"], result=r)), flush=True)
if sys.argv[1:2] == ["stand"]: stand(sys.argv[2]); sys.exit()

import door, hands, pilot
now, bad, SOON = time.perf_counter, [], .15 * (3 if os.environ.get("GITHUB_ACTIONS") else 1)


def check(name, ok, seen=""):
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:400], flush=True); ok or bad.append(name)


def until(test, wait=5):
    end = now() + wait
    while not (r := test()) and now() < end: time.sleep(.005)
    return r


class Window:
    """One that takes `slow` seconds to read."""
    blind, painted, eyes, term, app, title, text, labels, options, snapshot = False, {}, None, None, "x.exe", "Orders", "", [], {}, 1
    def __init__(self, hands, read): self.hands, self.at, self.rows, self.what = hands, dict(pid=1, window_id=0), {}, read
    def read(self): self.what(); return self
    def lately(self): return False
    def see(self): return self
    def bare(self): return False
    def describe(self): return "Window: Orders"
    def holds(self, x): return False


class Brain:
    long, slow, short, sees = 10 ** 9, False, False, False
    def __init__(self, *steps): self.steps, self.dropped = steps, False
    def drop(self): self.dropped = True; return True
    def ask(self, text, on_text=None, picture=None): self.dropped = False; [on_text(json.dumps(s) + "\n") for s in self.steps]; return dict(final="", text="")


def job(hands_=None, *steps): p = pilot.TerpPilot(hands_ or Fake(lack=""), Brain(*steps), lambda *a, **k: True); p.host = Fake(addons={}, owner=lambda do: None, quick=lambda *a: None, prompt=lambda: "", s=None); return p


def begins(p, window, goal="Which order is the newest?"):
    """The request on a thread of its own: gives what stops it and says how long it took after that, and what came of it."""
    got = []; t = threading.Thread(target=lambda: got.append(p.run(goal, window)), daemon=True); t.start()
    def stop():
        at = now(); p.halted = True; t.join(20); return now() - at, got and got[0]
    return stop


# ---- a window that takes long
real, book = subprocess.Popen, Path(tempfile.mkdtemp()) / "done.txt"
hands.subprocess = Fake(PIPE=subprocess.PIPE, DEVNULL=subprocess.DEVNULL, Popen=lambda args, **k: real([sys.executable, __file__, "stand", str(book)], **k))
def did(): return [json.loads(x) for x in book.read_text("utf-8").splitlines()] if book.exists() else []
def driver(): book.write_text("", "utf-8"); return hands.Hands("stopnow")
def look(h): return h.call("get_window_state", pid=1, window_id=0)

h = driver(); p = job(h, dict(do="answer", say="None.")); stop = begins(p, Window(h, lambda: look(h))); time.sleep(.5); took, r = stop()
check("a window that takes 2 s to read: his stop ends the request at once", took < SOON and r and r["status"] == "stopped", (took, r))
at = now(); r = h.call("list_windows"); check("  his next request does not wait for that reading", r["ok"] and now() - at < 1.5, (now() - at, r)); h.close()

h = driver(); p = job(h); w = Window(h, lambda: h.call("type_text", pid=1, window_id=0, text="a long letter " * 20)); stop = begins(p, w); until(lambda: len(did()) > 5); took, r = stop(); n = len(did()); time.sleep(.6)
check("the driver is typing: it ends in the middle, and no letter comes after that", took < SOON and 5 < n < 100 and len(did()) == n, (took, n, len(did()))); h.close()

h = driver(); p = job(h); stop = begins(p, Window(h, lambda: h.call("press_key", pid=1, window_id=0, key="a"))); until(did); took, r = stop(); until(lambda: ["press_key"] in did(), 2)
check("a key that is down goes up again", took < SOON and did()[:3] == [["down"], ["up"], ["press_key"]], (took, did())); h.close()

h = driver(); busy = threading.Thread(target=look, args=(h,), daemon=True); busy.start(); time.sleep(.3); p = job(h); stop = begins(p, Window(h, lambda: h.call("type_text", pid=1, window_id=0, text="abc"))); time.sleep(.3); took, r = stop(); busy.join(5); time.sleep(.5)
check("it was still in line behind somebody else's reading: it never begins, and that reading goes on", took < SOON and did() == [["get_window_state"]], (took, did())); h.close()

# ---- what is left behind
woke, later, L = threading.Event(), [], job(None, dict(do="answer", say="None."))
import letgo
def slow(): woke.wait(5); later.append((door.left(), L.halted)); L.report = "I pressed it."; return "old"
stop = begins(L, Window(None, lambda: letgo.ask(slow))); time.sleep(.2); took, r = stop()
check("any other call that hangs", took < SOON and r["status"] == "stopped", (took, r))
r, early = L.run("Which one now?", Window(None, lambda: None)), list(later); woke.set(); until(lambda: later)
check("  the next request runs beside it", r["status"] != "stopped" and r["calls"] and not early, (r, early)); time.sleep(.1)
check("  when it wakes up it is still stopped, and the next request hears nothing of it", later == [(True, True)] and L.halted is False and L.report == "", (later, L.halted, L.report))

seen = []
with letgo.during(lambda: True):
    time.sleep(.01)
    try: letgo.sleep(5)
    except letgo.Halt: seen.append("sleep")
    try: letgo.ask(seen.append, "acted")
    except letgo.Halt: seen.append("not begun")
    with letgo.through(): letgo.sleep(.06); seen.append(letgo.ask(lambda: "put back"))
check("after a stop nothing begins any more, only what is being put back ends", seen == ["sleep", "not begun", "put back"], seen)
lock, seen = threading.Lock(), []; lock.acquire(); at = now()
with letgo.during(lambda: now() - at > .1):
    try:
        with letgo.held(lock): pass
    except letgo.Halt: seen.append(now() - at)
lock.release(); check("nor does it wait for somebody else's reading of the same window", seen and seen[0] < .1 + SOON and lock.acquire(blocking=False), seen)
try: letgo.ask(lambda: {}["n"])
except KeyError: check("outside a request it is an ordinary call, with its own errors", True)
def fails():
    with letgo.during(lambda: False): letgo.ask(lambda: {}["n"])
try: fails(); check("a mistake in it is told here", False)
except KeyError: check("a mistake in it is told here", True)

# ---- the button and the keys
import page
sent, u = [], page.u
class Hand:
    """Windows, as far as a press goes."""
    def __getattr__(self, name): return lambda *a: 0
    def SendMessageTimeoutW(self, *a): sent.append(a[1]); hang and a[1] in hang and time.sleep(2); return 1
    def SendNotifyMessageW(self, *a): sent.append(a[1]); return 1
    def PostMessageW(self, *a): sent.append(a[1]); return 1
    def IsWindow(self, *a): return 1
    def AttachThreadInput(self, *a): return attach[0]
hang, attach = set(), [0]
def pressing(do):
    """He says stop 60 ms after this has begun."""
    sent.clear(); at = now(); out = None
    with letgo.during(lambda: now() - at > .06):
        try: do()
        except Exception as e: out = e
    return now() - at - .06, out
one = page.Page.__new__(page.Page); one.at, one.doc, one.stir, one.quit = dict(window_id=0), Fake(), lambda: None, lambda: False
fox, page.fox, was_box, page.box_of = page.fox, lambda h: False, page.box_of, lambda el: (0, 0, 9, 9)
page.Page.fox, was_fox = False, page.Page.fox
page.u = Hand()
try:
    took, out = pressing(lambda: one.tap(5, 5, still=lambda: letgo.ask(time.sleep, 2) or True))
    check("the button is down and the page does not answer: it goes up again, and somewhere else", took < SOON and sent == [0x200, 0x201, 0x202] and isinstance(out, (page.Slid, letgo.Halt)), (took, sent, out))
    attach[0], hang = 1, {0x100}
    took, out = pressing(lambda: one.stroke(65, 97))
    check("a key is down and the page does not answer: it goes up again", took < SOON and sent.count(0x101) == 1 and sent[-1] == 0x101 and isinstance(out, letgo.Halt), (took, sent, out))
    hang = {0x102}; took, out = pressing(lambda: one.chars("abc " * 50, True))
    check("a letter that the page does not take holds nothing up", took < SOON and sent.count(0x102) == 1 and isinstance(out, letgo.Halt), (took, sent, out))
finally: page.u, page.fox, page.box_of, page.Page.fox = u, fox, was_box, was_fox

# ---- an add-on that does not end
class Part:
    DO = {"work"}
    def __init__(self): self.n, self.on, self.most = 0, 0, 0
    def serve(self, step, window): self.n += 1; self.on += 1; self.most = max(self.most, self.on); time.sleep(.6 if self.n == 1 else .05); self.on -= 1; return "Worked."
part, halt = Part(), [False]; host = Fake(addons=dict(part=part), log=lambda *a, **k: None)
threading.Timer(.1, lambda: halt.__setitem__(0, True)).start(); at = now()
try: door.step(host, part, dict(do="work"), None, lambda: halt[0]); r = "went on"
except door.Lost: r = "left"
took = now() - at - .1; halt[0] = False; r2 = door.step(host, part, dict(do="work"), None, lambda: halt[0])
check("a part that does not end after his stop is left alone, and its next step waits until it is through", r == "left" and took < SOON and r2 == "Worked." and part.most == 1, (r, took, r2, part.most))

# ---- what it was about to change
import office, pc
halt[0], told = False, []
class Writer(Part):
    def serve(self, step, window):
        time.sleep(.5)                          # it works something out, and then it writes
        try: pc.keep(path, "new")
        except pc.Trouble as e: told.append(str(e))
path = book.with_name("list.txt"); path.write_text("old", "utf-8"); host = Fake(addons=dict(writer=Writer()), log=lambda *a, **k: None); threading.Timer(.1, lambda: halt.__setitem__(0, True)).start()
try: door.step(host, host.addons["writer"], dict(do="work"), None, lambda: halt[0]); r = "went on"
except door.Lost: r = "left"
until(lambda: told, 2); check("it was still working out what to write when he said stop: the file stays as it was", r == "left" and told and path.read_text("utf-8") == "old", (r, told, path.read_text("utf-8")))

# ---- what another program lent
class Row:
    """Giving it back takes as long as that program does."""
    def __del__(self, sleep=time.sleep): sleep(.4); back.append(1)
def lends(): row = Row(); reading.set(); letgo.sleep(5)
for name, steps in (("the first look", ()), ("a step", (dict(do="look"),))):
    back, reading, looks = [], threading.Event(), []
    def read(): looks.append(1); len(looks) > len(steps) and lends()
    p = job(None, *steps); stop = begins(p, Window(None, read)); ok = reading.wait(5); took, r = stop(); early = len(back)
    check(f"what another program lent for {name} is given back after the stop, and nobody waits for that", ok and took < SOON and not early and r and r["status"] == "stopped" and until(lambda: back, 3) is not False and back == [1], (ok, took, early, back, r))

# ---- what it had done by then
import host as hosts
told, halt[0] = [], False
class Renames(Part):
    def serve(self, step, window): time.sleep(.5); L.report = "I renamed 3 of 10."          # it ends by itself, later than anybody waits
host = Fake(addons=dict(renames=Renames()), log=lambda *a, **k: None, afterwards=lambda text, until: told.append((text, until - now())))
L.report = ""; threading.Timer(.1, lambda: halt.__setitem__(0, True)).start(); at = now()
try: door.step(host, host.addons["renames"], dict(do="work"), None, lambda: halt[0]); r = "went on"
except door.Lost: r = "left"
took, early = now() - at - .1, list(told); until(lambda: told, 2)
check("an add-on that ends after the stop still tells what it had done, and his next request has none of it", r == "left" and took < SOON and not early and told and told[0][0] == "I renamed 3 of 10." and 6 < told[0][1] < 8.2 and L.report == "", (r, took, early, told, L.report))

def later(live=True, active=None, pending=None, speaking=False, ends=None, left=2):
    """(what stands in the bar, what is said) of a report that comes after the stop. ends: when the request that has begun since is over."""
    shown, said = [], []
    s = Fake(state="live" if live else "idle", active=active, pending=pending, dictation=Fake(on=False), ears=Fake(talking=False), speaking=speaking, playing=False, terppilot=L, mode="", speech_cut=0, speak=lambda text, **k: said.append(text))
    h = hosts.Host.__new__(hosts.Host); h.s, h.addons, h.push, h.log = s, {}, lambda **m: shown.append((m["t"], m["text"])), lambda *a, **k: None
    if ends: threading.Timer(ends, lambda: (seen_before.append(list(shown)), setattr(s, "active", None))).start()
    h.afterwards("I renamed 3 of 10.", now() + left); return shown, said
line, seen_before = "Stopped. I renamed 3 of 10.", []
check("in a call in which nobody talks it is said", later()[1] == [line], later())
check("  while something is being said, and without a call, it only stands in the bar", later(speaking=True) == ([("note", line)], []) == later(live=False), (later(speaking=True), later(live=False)))
got = later(active="another request", ends=.3); check("beside his next request it waits until that is over", got[1] == [line] and seen_before == [[]], (got, seen_before))
check("  and when that takes too long it is no news any more", later(active="another request", left=.2) == ([], []))

did, kind, office.native.kind = [], office.native.kind, lambda h: "Slow"
office.DOORS["Slow"] = lambda line, h: Fake(app="Excel")
part, w = office.Office(Fake(terppilot=Fake(check=int))), Fake(at=dict(window_id=1))
try:
    first = threading.Thread(target=lambda: part.ask(w, lambda app: time.sleep(1.5)), daemon=True); first.start(); time.sleep(.1); at = now()
    with letgo.during(lambda: now() - at > .1):
        try: part.ask(w, lambda app: did.append("changed")); r = "went on"
        except office.Trouble as e: r = str(e)
    took = now() - at - .1; at = now(); r2 = part.ask(w, lambda app: "read"); again = now() - at; first.join(3); time.sleep(.2)
    check("Excel is busy and his change still waits in line: after his stop it is never made, and his next request is not held up", took < SOON and "stop" in r and did == [] and r2 == "read" and again < .5, (took, r, did, r2, again))
finally: office.native.kind = kind

from decimal import Decimal
addons_dir = str(Path(__file__).resolve().parents[1] / "addons")
if addons_dir not in sys.path:
    sys.path.insert(0, addons_dir)
from spending import addon as spending_addon, said as spending_said
bad_counted = {s: spending_said.counted(s) for s in ("two hundred and", "five and", "and five", "twenty and five", "two thousand and", "two hundred and and five", "twenty zero", "one hundred zero", "one hundred and zero", "one thousand zero")}
good_counted = {s: spending_said.counted(s) for s in ("two hundred and fifty", "one thousand and five", "a hundred and two", "forty-five", "three thousand two hundred")}
want_counted = {"two hundred and fifty": Decimal(250), "one thousand and five": Decimal(1005), "a hundred and two": Decimal(102), "forty-five": Decimal(45), "three thousand two hundred": Decimal(3200)}
quick_trunc = spending_addon.Addon(Fake(data=Path("."), keep=lambda *a: None)).quick("I spent five and on lunch", None)
check("spending counted rejects stray and/zero words while keeping valid spoken amounts", all(v is None for v in bad_counted.values()) and good_counted == want_counted and quick_trunc is None, (bad_counted, good_counted, quick_trunc))
print("All good." if not bad else f"{len(bad)} wrong: {bad}", flush=True); os._exit(bool(bad))
