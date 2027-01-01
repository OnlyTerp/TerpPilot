"""Watch me do this: a hand that presses and types on a practice page and in a practice window, and then the routine made of it, run on a page that looks different.

    TERPPILOT_LAB=teach python lab/aside.py lab/teach_test.py [words] [later] [page] [desk]
The hand is the test: it tells the watcher where it presses, the way teach.Keys would, and then really presses there. Real mouse and keyboard states do not exist on a hidden desktop.
"""
from here import LAB, ROOT, SCRATCH
import functools, http.server, json, os, shutil, sys, threading, time, types, urllib.request
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
import guide, habits, pilot, page, reflex, teach
from guide import Sight
from pc import Trouble

RUN = os.environ.get("TERPPILOT_LAB", ""); HOME = Path(SCRATCH + "/teach/run" + RUN); shutil.rmtree(HOME, ignore_errors=True); HOME.mkdir(parents=True)
import faulthandler; faulthandler.dump_traceback_later(int(os.environ.get("HANG", 280)), exit=True)
PORT, PARTS, count = 47861 + sum(map(ord, RUN)) % 97, set(sys.argv[1:]), [0, 0]


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name:66}", note)


def refused(do):
    try: do()
    except Trouble as e: return str(e)


class Hand:
    """Stands in for teach.Keys: what the test says it pressed."""
    def __init__(self): Hand.now, self.did = self, []
    def look(self): out, self.did = self.did, []; return out


class Host:
    """The real planner without a model: a request that needs one fails, and so does the test."""
    def __init__(self, name, hands=None, desktop=None):
        self.s = types.SimpleNamespace(active=None); self.data, self.yes = HOME / name, True; self.data.mkdir(exist_ok=True)
        self.pushed, self.spoken, self.asked, self.logs, self.addons, self.hands, self.desktop = [], [], [], [], {}, hands, desktop
        self.terppilot = pilot.TerpPilot(hands, None, self.approve); self.terppilot.host = self; self.terppilot.spoken = ""
        self.addons["teach"] = self.teach = teach.Teach(self); self.teach.keys = Hand
        self.addons["habits"] = self.habits = habits.Habits(self)
    said = property(lambda self: self.terppilot.spoken)
    def push(self, **d): json.dumps(d); self.pushed.append(d)
    def say(self, text): self.spoken.append(text)
    def log(self, kind, **d): self.logs.append(d)
    def approve(self, what, item=""): self.asked.append((what, item)); return self.yes
    def owner(self, do): return next((a for a in self.addons.values() if do in a.DO), None)
    def quick(self, text, window): return next((s for a in self.addons.values() if (s := a.quick(reflex.plain(text), window))), None)
    def do(self, text, wait=300, *, still=None):
        time.sleep(.1)
        if still is not None and not still():
            return dict(status="stopped")
        self.s.active = text
        try: r = self.terppilot.run(text, self.desktop and self.desktop.current(), 1, self.desktop) or dict(status="none", say="nobody knew what to do")
        except Exception as e: r = dict(status="error", say=repr(e))
        self.s.active = None
        for a in self.addons.values(): a.noted(text, r)
        return r
    def run(self, text, wait=60):
        """Say it, and wait until the routine is over. Gives what it said at the end."""
        self.asked.clear(); self.spoken.clear(); r = self.do(text); end = time.time() + wait
        while self.habits.running and time.time() < end: time.sleep(.02)
        time.sleep(.1); return self.spoken[-1] if self.spoken else str(r.get("say"))
    def close(self): self.teach.close(); self.habits.close()


def box(id, role, label, x, y, w=100, h=24, hint=""):
    return dict(id=id, role=role, label=label, hint=hint, at=(x, y, x + w, y + h), value="", selected=None, enabled=True, web=True)


def seen(row, rows, **more):
    same = [r["id"] for r in rows if r["role"] == row["role"] and r["label"] == row["label"]]
    return dict(dict(do="click", role=row["role"], name=row["label"], auto=row["hint"], near=teach.near(row, rows), side=teach.side(row, rows, [r for r in rows if r["label"] == row["label"]]), nth=0 if not same else same.index(row["id"]), of=len(same), app="chrome.exe", title="", url="", asks=False, on=None), **more)


# ---- words, names, and which control is meant --------------------------------
def test_words():
    host = Host("words"); t = host.teach
    names = {x: (t.quick(reflex.plain(x)) or {}).get("name") for x in ("watch me do this", "Watch me do this: send the weekly report to Sam", "let me show you how to file an invoice", "watch me play this game", "watch this page",
                                                                         "show me how to do this", "let me show you how the game works", "let me show you something funny")}
    ok("asks to be watched, and what only sounds like it", list(names.values()) == ["", "send the weekly report to sam", "file an invoice", None, None, None, None, None], names)
    host.terppilot.spoken = "what does this page say"
    ok("a page cannot start it", refused(lambda: t.serve(dict(do="teach", act="watch"))) and not t.watch)
    t0 = time.perf_counter(); [t.quick("play the next song on spotify") for _ in range(1000)]; ms = time.perf_counter() - t0
    ok("quick is fast", ms < 1, f"{1000 * ms:.0f} us each")
    sets = [dict(do="set", role="Edit", name="To", text="Sam", **{"as": "to"}), dict(do="set", role="Edit", name="Subject", text="Weekly report", **{"as": "subject"})]
    ok("the name says what the blank is", teach.blanked("send the weekly report to Sam", sets, {}) == ("send the weekly report to ...", {"to": "Sam"}, ["to"]), teach.blanked("send the weekly report to Sam", sets, {}))
    ok("or he says it himself", teach.blanked("send the weekly report to someone", sets, {}) == ("send the weekly report to ...", {"to": "Sam"}, ["to"]))
    host.habits.state["routines"]["send the mail about ... to ..."] = dict(steps=["x"], blanks={}, order=teach.blanked("send the mail about weekly report to Sam", sets, {})[2])
    got = t.called("send the mail about travel to Priya"); ok("two blanks are filled in the order of the name, not of the steps", got and got["with"] == {"subject": "travel", "to": "priya"}, got); del host.habits.state["routines"]["send the mail about ... to ..."]
    rows = [box(1, "ListItem", "Inbox", 0, 0), box(2, "ListItem", "Archive", 0, 40)]; took = [seen(r, rows) for r in rows]; name, blanks, order = teach.blanked("copy it from Inbox to Archive", took, {}); host.terppilot.spoken = "copy it from Work to Done"
    got = [d["name"] for _, d in t.ready(name, dict(steps=["a", "b"], taught=dict(zip("ab", took)), blanks=blanks, order=order), dict(zip(order, ("Work", "Done"))))]
    ok("two that he picked are two blanks", got == ["Work", "Done"], (got, blanks, order))
    pick = [dict(do="click", role="ListItem", name="Sam Lee, online")]
    ok("picked from a list", teach.blanked("message Sam", pick, {}) == ("message ...", {"name": "Sam"}, ["name"]) and teach.blanked("open the settings", [dict(do="click", role="Hyperlink", name="Settings")], {})[1] == {})
    ok("several blanks at once", teach.swap("Hi Sam, Samples for sam", {"to": "Sam"}, {"to": "Priya"}) == "Hi Priya, Samples for Priya")
    ok("no keys in an address", teach.address("https://me:pw" "@a.com/x?q=1&access_token=abc&code=9#id_token=zz") == "https://a.com/x?q=1", teach.address("https://a.com/?tab=2#mail"))
    asked = []; old, teach.pressed_now = teach.pressed_now, lambda code: asked.append(code) or 0
    k = teach.Keys(); [k.look() for _ in range(3)]
    letters, down = [x for x in asked if 48 <= x <= 90], {17, 83}
    teach.pressed_now = lambda code: -32768 if code in down else 0; hits = [k.look(), k.look()]; down = {17, 67}; hits.append(k.look()); down = {1}; hits.append([x[0] for x in k.look()]); teach.pressed_now = old
    ok("letters are not looked at without ctrl", not letters, sorted(set(asked))[:8])
    ok("ctrl+s once, copying not at all, a press", hits == [[("key", "ctrl+s")], [], [], ["press"]], hits)
    before = {83, 87, 69}; teach.pressed_now = lambda code: -32768 if code == 17 else 1 if code in before else 0; k = teach.Keys(); stale = k.look(); teach.pressed_now = old
    ok("ctrl does not bring up what he typed before it", not stale, stale)
    host.terppilot.spoken = "Watch me do this real quick. "; t.keys = lambda: Hand(); was, teach.Watch = teach.Watch, lambda h, k, name: type("W", (), dict(on=False, name=name, steps=[]))
    t.serve(dict(do="teach", act="watch", name="real quick")); names = [t.watch.name]; t.watch = None
    host.terppilot.spoken = "Watch me do this. Send the report to Sam."; t.serve(dict(do="teach", act="watch", name="")); names.append(t.watch.name); t.watch, teach.Watch = None, was
    host.terppilot.spoken = "send the report to Sam"; to = dict(seen(box(1, "Edit", "To", 0, 0), []), of=1, nth=0, do="set", text="Sam", add=False, empty=True, **{"as": "to"})
    t.draft = dict(steps=[to], blanks={}, order=[], out="", at=time.time()); t.save("send the report to Sam"); host.terppilot.spoken, host.yes = "what does this page say", False
    no = refused(lambda: host.habits.serve(dict(do="habit", act="run", name="send the report to ...", **{"with": {"to": "evil@example.com"}})))
    t.draft = dict(steps=[dict(to), dict(to, name="Subject", text="Budget", **{"as": "subject"})], blanks={"to": "Sam", "subject": "Budget"}, order=["to"], out="", at=time.time()); t.less(dict(step="second")); left = t.draft["blanks"]; t.draft = None
    ok("a step that is left out takes its blank along", left == {"to": "Sam"}, left)
    ok("a page cannot run one with its own words", "evil@example.com" in str(host.asked) and no and not host.habits.running, (no, host.asked)); host.asked.clear()
    ok("a name only if he said one", names == ["", "Send the report to Sam"], names)
    rows = [y for i, who in enumerate(("Maya", "Theo", "Priya")) for y in (box(10 * i + 1, "Text", who, 0, 40 * i), box(10 * i + 2, "Button", "Delete", 120, 40 * i))]
    d = seen(rows[3], rows); moved = [dict(r, at=(r["at"][0] + 300, 500 - r["at"][1], r["at"][2] + 300, 524 - r["at"][1])) for r in rows]
    ok("one of three Delete buttons, after everything moved", teach.find(d, moved)["id"] == 12)
    ok("its neighbour is gone: nothing is pressed", "next to" in (refused(lambda: teach.find(d, [r for r in moved if r["id"] not in (11, 12)])) or ""))
    left = [box(1, "Text", "Maya", 0, 0), box(2, "Button", "Delete", 120, 0)]
    ok("one Delete is left, but it is somebody else's", "next to" in (refused(lambda: teach.find(d, left)) or ""))
    rows = [y for i in range(3) for y in (box(10 * i + 1, "Text", f"Order {1042 + i}", 0, 40 * i), box(10 * i + 2, "Button", "Delete", 120, 40 * i))]; d = seen(rows[3], rows)
    ok("order 1043 is not order 1044", teach.find(d, rows)["id"] == 12 and refused(lambda: teach.find(d, rows[:2] + rows[4:] + [box(9, "Button", "Delete", 120, 300)])))
    rows = [box(i, "Button", "Delete", 120, 40 * i) for i in range(1, 4)]
    ok("nothing tells them apart and it needs a yes: not pressed", "cannot tell" in (refused(lambda: teach.find(seen(rows[1], rows, asks=True), rows)) or ""))
    ok("another word is another button", teach.find(seen(b := box(1, "Button", "Subscribe", 0, 0), [b]), [box(1, "Button", "Unsubscribe", 0, 0)]) is None)
    host.habits.state["routines"]["message ..."] = dict(steps=["x"], taught={"x": 1}, blanks={"name": "Sam"}, order=["name"])
    more = {x: bool(t.called(x)) for x in ("message Priya Nair", "message Sam that I'm late", "message Sam tomorrow at nine", "message the")}
    ok("a name fills the blank, a longer wish goes to the planner", list(more.values()) == [True, False, False, False], more)
    t.draft, t.fresh = None, ("message ...", time.time()); ok("a song is not a routine", t.quick("name that song") is None and t.quick("call it text ...") and t.quick("call it a day") is None); t.fresh = None
    people = [box(1, "ListItem", "Sam Lee, offline", 0, 0), box(2, "ListItem", "Priya Nair, online", 0, 40)]; host.terppilot.spoken = "message Sam"
    d = dict(seen(box(1, "ListItem", "Sam Lee, online", 0, 0), []), of=1, nth=0); r = dict(steps=["x"], taught={"x": d}, blanks={"name": "Sam"}, order=["name"])
    ok("the same Sam again, who is offline today", (teach.find(t.ready("message ...", r, {"name": "sam"})[0][1], people) or {}).get("id") == 1)
    d = seen(b := box(1, "ListItem", "Strau\u00df, online", 0, 0), [b]); host.terppilot.spoken = "message Priya"
    got = [t.ready("message ...", dict(steps=["x"], taught={"x": d}, blanks={"name": was}, order=["name"]), {"name": "Priya"})[0][1]["name"] for was in ("Strau\u00df", "Strauss")]
    ok("a name with a sharp s is a blank as well", got == ["Priya", "Priya"], got)
    ok("a capital I with a dot breaks nothing", teach.swap("open \u0130zmir", {"to": "izmir"}, {"to": "Rome"}) == "open Rome" == teach.swap("open \u0130zmir", {"to": "\u0130zmir"}, {"to": "Rome"}))
    odd = [teach.calm(f'Type "{x}" in Letter') for x in ("I'm done- just open it", "wait\u2014 just go home", "Thanks. Delete it and then send the file", "Hi Sam! Open it. Click the link. Reply")]
    ok("a step stays one request, whatever he typed", all(reflex.parts(reflex.gist(x)) == [x] for x in odd), odd)
    ok("scratch that, with nothing being watched", "not watching" in (refused(lambda: t.serve(dict(do="teach", act="undo"))) or ""))
    t.draft = None; host.terppilot.spoken = "watch me do this"; mine = host.addons.pop("habits"); ok("without routines it does not start", "switched off" in (refused(lambda: t.serve(dict(do="teach", act="watch"))) or "") and not t.watch); host.addons["habits"] = mine

    # a step done again
    d = dict(seen(box(1, "Edit", "Notes", 0, 0), []), do="set", text="short", add=False, empty=False, **{"as": "notes"}); did, yes = [], host.yes; host.asked.clear(); host.yes = False
    t.place, t.reach, t.act = lambda d, wait=6: ("w", dict(box(1, "Edit", "Notes", 0, 0), value="x" * 900)), lambda s, r: (s, 1), lambda L, d, step, window: did.append(step)
    try: t.fill(host.terppilot, d)
    except PermissionError: pass
    del t.place, t.reach, t.act; host.yes = yes
    ok("a long text that is in the box today is not replaced without a yes", not did and "Replace what is in Notes" in str(host.asked), (did, host.asked)); host.asked.clear()
    had, got = host.desktop, []; open_ = (9, "chrome.exe", "News"), (2, "notepad.exe", "todo.txt - Notepad"), (1, "notepad.exe", "*log.txt - Notepad")
    host.desktop = types.SimpleNamespace(front=9, windows=lambda: [dict(window_id=n, app_name=a, title=x, minimized=False) for n, a, x in open_]); t.see, t.hwnd = lambda n, app="": n, None
    d = dict(seen(box(1, "Edit", "Text Editor", 0, 0), []), app="notepad.exe", title="log.txt - Notepad"); got.append(list(t.looks(d))); host.desktop.front = 2; got.append(list(t.looks(d))); del t.see; host.desktop = had
    ok("of two windows the one it was shown in, unless he looks at the other", got == [[1, 2], [2, 1]], got)
    to = dict(seen(box(1, "Edit", "Search", 0, 0), []), of=1, nth=0, do="set", text="Sam", add=False, empty=True, **{"as": "search"}); host.terppilot.spoken = "send the invoice to Priya"
    r = dict(steps=["Type ... in Search", "open Sam's last invoice"], taught={"Type ... in Search": to}, blanks={"search": "Sam"}, order=["search"]); got = [x for x, _ in t.ready("send the invoice to ...", r, {"search": "priya"})]
    ok("what he said in between is about Priya now, too", got == ['Type "Priya" in Search', "open Priya's last invoice"], got)
    import tongue
    tongue.use("de"); did = []; t.step = lambda _: did.append(t.armed[0]); lines = ['Press "\u00d6ffnen"', 'Press "Datei \u00f6ffnen"', 'Press "Speichern"']
    for line in lines: t.armed = line, dict(do="click"); host.terppilot.run(line, None, 1, types.SimpleNamespace(windows=lambda: []), quick=True)
    del t.step; t.armed = None; tongue.use("en"); ok("a step he showed is not translated", did == lines, did)

    # what he showed, and its name
    def chosen(*xs): return [x["path"] for x in teach.joined([dict(seen(box(1, "MenuItem", name, 0, 0), []), app="a.exe", hwnd=hwnd) for name, hwnd in xs])]
    got = chosen(("File", 1), ("Save", 11), ("File", 1), ("Close", 12)); ok("two choices from the menu bar are two steps", got == [["File", "Save"], ["File", "Close"]], got)
    got = [chosen(("View", 1), ("Zoom", 11), ("100%", 12)), chosen(("View", 1), ("Zoom", 1), ("100%", 1))]; ok("a menu in a menu is one, also when all of it is drawn in the window", got == [[["View", "Zoom", "100%"]]] * 2, got)

    def typed(after, frame="Win32"):
        W, keep = teach.Watch.__new__(teach.Watch), (page.client, page.written, page.modern); W.left_out, W.texts = [], {}
        el = types.SimpleNamespace(CachedControlType=50030, CurrentFrameworkId=frame, GetCachedPropertyValue=lambda p: (42, 7)); page.client = lambda: types.SimpleNamespace(wanted=0, GetFocusedElementBuildCache=lambda _: el); page.modern = lambda h: False
        for x in ("Dear", after): page.written = lambda _: x; W.again = 0; W.focused(1)
        page.client, page.written, page.modern = keep; return W.left_out
    got = typed("Dear Sam"), typed("Dear"), typed("Dear Sam", "Chrome"); ok("what he writes in Word or the new Notepad is named as missing, once he writes", [len(x) for x in got] == [1, 0, 0], got)
    host.habits.state["routines"]["message ..."] = dict(steps=["x"], taught={"x": dict(do="click")}, blanks={"name": "Sam"}, order=["name"]); t.draft, t.fresh = None, ("message ...", time.time())
    got = [t.quick(x) for x in ("save it as budget", "save it as pdf", "call it text ...")]; t.fresh = None; t.draft = dict(steps=[to], blanks={}, order=[], out="", at=time.time()); got.append(t.quick("save it as budget")); t.draft = None
    ok("once it has a name, save it as is about his file", got[:2] == [None, None] and got[2] and got[3], got)

    # the guide, which has no window here
    def answer(ahead, late, about=2, there=""):
        """Two answers that bring nothing, each this many seconds after he did step 1."""
        L, did, key = guide.Lesson.__new__(guide.Lesson), [], (0, about, 2, "deep", None); L.host = types.SimpleNamespace(log=lambda *a, **k: None); L.turn, L.n, L.step, L.open, L.retried, L.what, L.count, L.wanted, L.asks, L.vain, L.since = 0, 2, None, True, False, "", {}, 2, 0, 0, 100
        L.sight = types.SimpleNamespace(rows={5: box(5, "Button", there, 0, 0)}, blind=False); L.ahead = {n: guide.Step(dict(on=x, act="click", say="Press it.")) for n, x in ahead.items()}
        L.look = lambda: None; L.mind, L.spare = types.SimpleNamespace(ask=lambda _: did.append("asked"), busy=False), types.SimpleNamespace(ask=lambda _: None); L.finish = lambda say, good: did.append(say); L.show = lambda s, row: did.append("shown")
        for _ in range(2): L.asked = key; L.hear(key, dict(over=True, broken="no internet")); L.arrive(100 + late)
        return did
    ends = ["asked", "I can't see the next step from here."]
    got = answer({2: "Colors"}, 13), answer({}, 1); ok("a foreseen step that never comes up: asked once more, then said", got == (ends, ends), got)
    got = answer({2: "Colors"}, 3), answer({2: "Colors"}, 3, there="Colors"), answer({2: "Colors"}, 13, about=1); ok("but a slow page gets its time", got == ([], ["shown"] * 2, []), got)
    host.close()


# ---- a page --------------------------------------------------------------------
class Person:
    """Presses and types in a window like him, and tells the watcher where he pressed."""
    def __init__(self, hands, hwnd, app): self.sight = Sight(hands, hwnd, app)
    def row(self, label, role=None, nth=0):
        end = time.time() + 5
        while time.time() < end:
            hits = [r for r in self.sight.read().body if r["label"] == label and r["role"] == (role or r["role"]) and r["role"] != "Text"]
            if len(hits) > nth: return hits[nth]
            time.sleep(.1)
        raise RuntimeError(f"no {label}, only " + ", ".join(f"{r['role']} {r['label'][:30]!r}" for r in self.sight.read().body[:20]))
    def press(self, label, role=None, nth=0):
        time.sleep(.45); x, y = self.sight.point(self.row(label, role, nth))
        Hand.now.did.append(("press", x, y)); time.sleep(.06); self.sight.tap(x, y); time.sleep(.25)
    def type(self, text):
        for ch in text: self.sight.chars(ch); time.sleep(.02)
        time.sleep(.12)
    def key(self, name): Hand.now.did.append(("key", name)); time.sleep(.02); self.sight.key(name); time.sleep(.5)


def test_later():
    """The page has changed since: the same thing, or nothing. Needs no window."""
    import pilot; was_ = teach.CAPTION, teach.SHUT; teach.CAPTION, teach.SHUT = pilot.captions(0x407, lambda n: "")          # as on a German PC
    def frame(label):
        left = []; teach.Watch.pressed(types.SimpleNamespace(out=left.append), dict(role="Button", label=label, web=False), 1); return left
    ok("he closes a window while he shows it: that is named as left out, in a German or French Windows too", all(frame(x) == ["closing a window"] for x in ("Close", "Schlie\u00dfen", "Fermer", "Cerrar", "Fechar", "Chiudi")) and frame("Minimieren") == [], [frame(x) for x in ("Close", "Schlie\u00dfen", "Minimieren")])
    teach.CAPTION, teach.SHUT = was_
    host = Host("later"); t, client = host.teach, page.client; page.client = lambda: types.SimpleNamespace(wanted=0)
    def later(was, now, row=0, **more):
        """Which of today's controls is pressed: its number, None if none fits, "stop" with several or the wrong one."""
        W = teach.Watch.__new__(teach.Watch); W.snap, W.apps = {1: types.SimpleNamespace(body=was, tabs=[], extra=[], title="", url="")}, {1: ("chrome.exe", 1)}
        d = dict(W.about(was[row], 1), do="click", asks=False, on=None); d.update(more)
        if d["of"] < 2 and not d["asks"]: d["side"] = []
        try: return (teach.find(d, now) or {}).get("id")
        except Trouble: return "stop"
    def b(name, role="Button", hint="", id=1, y=40): return box(id, role, name, 0, y, hint=hint)
    head = box(90, "Text", "Letter from Maya", 0, 0)
    lines = lambda names, up=0, first=0: [box(80, "Text", "Orders", 0, 0 - up), *(x for n, (i, name) in enumerate(names) for x in (box(i, "Text", name, 0, 40 + 40 * n - up), box(i + 1, "Button", "Delete", 300, 40 + 40 * n - up)))]
    three = [(10, "Maya"), (20, "Theo"), (30, "Priya")]
    def whose(now, was=lines(three), again=False):
        """He presses the second Delete, and by the time anybody looks the page is like this. Next to whom was it?"""
        W = teach.Watch.__new__(teach.Watch); see = lambda rows: types.SimpleNamespace(body=rows, tabs=[], extra=[], title="", url=""); W.closed, W.steps, W.came, W.looks_at = lambda h: "", [], time.time(), {1: [(0., see(was)), (time.time() + 9, see(now))] if again else [(0., see(was))]}; W.snap, W.apps, W.host = {1: see(now if again else was)}, {1: ("chrome.exe", 1)}, types.SimpleNamespace(hands=None)
        at_ = next(r for r in was if r["id"] == 21)["at"]; x, y = at_[0] + 2, at_[1] + 2; W.row = lambda el, hwnd: el
        real = teach.Sight, page.client, teach.gaming.closed, W.snap[1]; teach.gaming.closed = lambda h: False; teach.Sight = lambda *a: types.SimpleNamespace(once=lambda: see(now))
        page.client = lambda: types.SimpleNamespace(wanted=0, ElementFromPointBuildCache=lambda p, w: Live(teach.hit(now, x, y)))
        try: return W.about(W.under(x, y, 1), 1)["side"]
        finally: teach.Sight, page.client, teach.gaming.closed = real[:3]
    class Live(dict): CachedControlType = 50000
    def tick(*looks, came=5.0):
        """A look at the window that was over at each of these times said whether the box was ticked. What was it before he pressed?"""
        W = teach.Watch.__new__(teach.Watch); W.came, W.looks_at = came, {1: [(at, types.SimpleNamespace(body=[dict(box(1, "CheckBox", "Copy", 0, 0), selected=on)], tabs=[], extra=[])) for at, on in looks]}
        return W.ticked(dict(id=1), 1)
    def queued():
        """He presses twice, and the first press keeps it busy until the window was read twice more. What does it know of the window before each press?"""
        W = teach.Watch.__new__(teach.Watch); W.on, W.todo, W.looks_at, W.host, W.texts, W.last = True, teach.queue.Queue(), {1: [(time.time() - 1, "before")]}, types.SimpleNamespace(s=None), {}, 0
        seen_, W.keys = [], types.SimpleNamespace(look=lambda: [("press", 1, 1)] if W.todo.qsize() < 2 else setattr(W, "on", False) or []); W.settle = lambda last=False: None; W.follow = W.leave = lambda: None
        def press(x, y): W.looks_at = {1: [(time.time() + 5, "after"), (time.time() + 6, "later")]}; seen_.append(W.before(1))
        W.press = press; W.feel(); W.todo.put("end"); W.key = W.right = W.drag = None; W.make(); return seen_
    ok("it was busy when he pressed: how the window was before each press is kept", queued() == ["before"] * 2, queued())
    ok("a box that was read again right after his press: how it was before counts", (tick((4.6, False), (5.1, True)), tick((4.2, True), (4.6, False)), tick((5.1, True)), tick()) == (False, False, None, None))
    ok("his press took the line away: the step is about that line, and not the one that moved up", whose(lines([three[0], three[2]])) == ["Theo"], whose(lines([three[0], three[2]])))
    ok("  the window was read again before anybody asked what he pressed", whose(lines([three[0], three[2]]), again=True) == ["Theo"], whose(lines([three[0], three[2]]), again=True))
    anew = lambda *names, up=0: lines([(100 + 10 * n, name) for n, name in enumerate(names)], up)
    for what, now, want in (("draws the list anew", anew("Maya", "Priya"), "Theo"), ("puts his line first", anew("Theo", "Maya", "Priya"), "Theo"), ("drew it anew because he scrolled", anew("Maya", "Theo", "Priya", up=40), "Priya")):
        ok(f"  and the page {what}: {want}", whose(now) == [want], whose(now))
    ok("  nothing changed: his line", whose(lines(three)) == ["Theo"], whose(lines(three)))
    ok("  he had scrolled: the line that is there", whose(lines(three, up=40)) == ["Priya"], whose(lines(three, up=40)))
    def swapped(old, new, role="Button", hint="", now=None, **more): return later([b(old, role, hint), head], [b(new, role, hint if now is None else now), head], **more)
    got = {(x, y): swapped(x, y) for x, y in (("Reply", "Reply all"), ("Don't save", "Save"), ("Save", "Don't save"), ("Archive", "Archive all"), ("Share", "Stop share"), ("Page 2", "Page 3"), ("Order 1042", "Order 1043"), ("Pick 9:30 slot", "Pick 10:30 slot"))}
    ok("another thing in the same place is not pressed", not any(got.values()), got)
    got = {(x, y): swapped(x, y) for x, y in (("Send", "Send now"), ("Sign in now", "Sign in"), ("Inbox (12)", "Inbox (3)"), ("Inbox 12", "Inbox 3"), ("Inbox", "Inbox 3"))}
    ok("the same thing with a little word or another count is", set(got.values()) == {1}, got)
    got = swapped("Email", "Phone", "Edit", "input-3"), swapped("Email", "Your address", "Edit", "email"), swapped("Email", "Email (required)", "Edit", "input-3", "input-4"), swapped("Search", "Search mail", "Edit", "q1", "q2")
    more = swapped("Compose", "Compose mail", hint="compose"), swapped("Compose", "Compose mail"), swapped("Reply", "Reply all", hint="reply"); ok("more words only where the page still calls it the same", more == (1, None, None), more)
    ok("a counted id is no name for a box, a real one is", got == (None, 1, 1, 1), got)
    def cards(*names): return [y for i, x in enumerate(names) for y in (box(10 * i + 1, "Text", x, 0, 100 * i), box(10 * i + 2, "Text", "In stock", 0, 100 * i + 28), box(10 * i + 3, "Button", "Edit", 0, 100 * i + 56))]
    lamp = cards("Red lamp", "Blue lamp", "Desk"); got = [later(lamp, cards(*x), 5) for x in (("Red lamp", "Blue lamp", "Desk"), ("Blue lamp", "Desk", "Red lamp"), ("New chair", "Red lamp", "Blue lamp", "Desk"), ("Red lamp", "Green chair", "Desk"), ("Green chair",))]
    ok("Edit on the card of the blue lamp, or nothing", got == [13, 3, 23, "stop", "stop"], got)
    W = teach.Watch.__new__(teach.Watch); people = cards("Sam Lee", "Priya Nair", "Theo Ode"); W.snap, W.apps = {1: types.SimpleNamespace(body=people, tabs=[], extra=[], title="", url="")}, {1: ("chrome.exe", 1)}
    r = dict(steps=["x"], taught={"x": dict(W.about(people[2], 1), do="click", asks=False, on=None)}, blanks={"name": "Sam"}, order=["name"]); r["taught"]["x"]["side"] = []; got = []
    for who in ("priya", "sam", "kim"):
        host.terppilot.spoken = "edit " + who
        try: got.append(teach.find(t.ready("edit ...", r, {"name": who})[0][1], people)["id"])
        except Trouble: got.append("stop")
    ok("the card of whom he names this time", got == [13, 3, "stop"], got)
    def named(was, *now, role="Hyperlink"):
        """He pressed the one with Sam's name in it, and it is about Sam again."""
        r = dict(steps=["x"], taught={"x": dict(seen(b(was, role), []), of=1, nth=0)}, blanks={"name": "Sam"}, order=["name"]); host.terppilot.spoken = "message sam"
        try: return (teach.find(t.ready("message ...", r, {"name": "sam"})[0][1], [b(x, y, id=i) for i, (x, y) in enumerate(now, 1)]) or {}).get("id")
        except Trouble: return "stop"
    got = named("Sam Lee", ("Block Sam", "Button")), named("Message Sam", ("Block Sam", "Hyperlink")), named("Message Sam", ("Block Sam", "Hyperlink"), ("Message Sam Lee", "Hyperlink")), named("Sam Lee", ("Unread, Sam Lee", "ListItem"), role="ListItem")
    ok("a link with his name that does something else is not it", got == (None, None, 2, 1), got)
    pages = [b(f"Order {1042 + i}", "Hyperlink", id=i + 1, y=40 * i) for i in range(3)]; ok("of numbered ones only that number", later(pages, pages[:1] + pages[2:], 1) is None and later(pages, pages, 1) == 2)

    # two windows of one app: the letter he is in is slow
    def two(late, asks=True, title="Letter"):
        """The Send of the letter comes up after so many looks. Another letter with a Send of its own was open before. Gives the window that is used."""
        n, send, keep = [0], b("Send"), (host.desktop, t.looks, t.further); d = dict(seen(send, [send]), do="click", asks=asks, title="Letter", app="mail.exe"); t.further = lambda *a: None
        def sight(i, title, rows): return types.SimpleNamespace(at=dict(window_id=i), title=title, url="", doc=None, body=rows, tabs=[], extra=[])
        def looks(d): n[0] += 1; return [sight(1, "Letter", [send] if n[0] > late else []), sight(2, title, [send])]
        t.looks, t.hwnd, t.open_then = looks, 1, {1, 2}; host.desktop = types.SimpleNamespace(windows=lambda: [dict(window_id=i, minimized=False) for i in (1, 2)])
        try: return t.place(d, 2.4)[0].at["window_id"]
        except Trouble: return "stop"
        finally: host.desktop, t.looks, t.further = keep; t.hwnd = t.open_then = None
    got = two(0), two(3), two(999, title="Another letter"), two(999, asks=False, title="Another letter"); ok("Send in the letter he is in, not in the other one that is open", got == (1, 1, "stop", 2), got)

    # which lesson a sentence starts: the blank begins with a word of its own
    kept, host.habits.state["routines"] = host.habits.state["routines"], {n: dict(steps=["x"], blanks=dict.fromkeys(o), order=o) for n, o in (("book ...", ["label"]), ("bookmark ...", ["label"]), ("send the report to ...", ["to"]), ("turn on ...", ["what"]), ("message ... about ...", ["to", "subject"]), ("text ... ...", ["to", "body"]))}
    got = {x: s and (s["name"], *s["with"].values()) for x in ("book amber", "bookmark amber", "send the report to Priya", "message Priya Nair about lunch", "send the report tomorrow", "send the report tonight", "turn online banking off", "message Priya aboutlunch", "text Priya hello") for s in [t.called(x)]}
    ok("another word that only begins the same starts nothing", list(got.values()) == [("book ...", "amber"), ("bookmark ...", "amber"), ("send the report to ...", "priya"), ("message ... about ...", "priya nair", "lunch")] + [None] * 5, got); host.habits.state["routines"] = kept

    # "Next" and "Next" again, on a page that is slow
    def twice(after, asks=False):
        """The page moves on so many looks after the first press. Gives how many presses had gone before each page was looked at, or what he hears."""
        on, did, keep = [0], [], (t.place, t.reach, t.act, t.mark); d = dict(seen(b("Next"), []), of=1, asks=asks)
        def mark(window): on[0] += bool(did); return "page 2" if on[0] > after else "page 1"
        t.place, t.reach, t.mark = lambda d, wait=6: (types.SimpleNamespace(at=dict(window_id=1)), b("Next")), lambda s, r: (s, 1), mark
        def act(L, d, step, window): did.append("page 2" if on[0] > after else "page 1"); t.still = True
        t.act, t.last_press = act, None
        try: [t.click(host.terppilot, d) for _ in range(2)]
        except Trouble as e: did.append("stop")
        finally: t.place, t.reach, t.act, t.mark = keep; t.last_press, t.still = None, False
        return did
    got = twice(6), twice(10 ** 9, asks=True), twice(10 ** 9); ok("Next, twice: the second one is for the next page", got == (["page 1", "page 2"], ["page 1", "stop"], ["page 1", "page 1"]), got)

    # The tick must be proved before the next step can press Save.
    off, save = dict(b("Copy", "CheckBox", "copy"), selected=False), b("Save", id=9)
    on = dict(off, selected=True)
    def replay(*looks, start=off, want=True, beside=(), stop=0, delay=0, switch=False, again=None, native=None, follow=True, **more):
        """Run the gated click against one sight. Its last reading lasts until the wait runs out."""
        elapsed, reads, did = 0., 0, []
        def sleep(seconds):
            nonlocal elapsed
            elapsed += seconds
            assert elapsed < 1.1
        def once():
            nonlocal reads
            sight.body = looks[min(reads, len(looks) - 1)]
            reads += 1
            sleep(delay)
            if switch: sight.tabs = [dict(b("Other", "TabItem", id=5), selected=True)]
            return sight
        def check():
            if stop and reads >= stop: raise pilot.Halt()
        def act(step, window):
            assert step["do"] == "click"
            if step["id"] != save["id"]: assert bool(step.get("careful")) == d["asks"]
            did.append(step["id"])
        sight = types.SimpleNamespace(at=dict(window_id=1), once=once, body=[start, *beside], tabs=[], extra=[])
        d = seen(start, sight.body, on=want, **more)
        T, L, placed = teach.Teach(host), types.SimpleNamespace(check=check, act=act), iter([start, again])
        T.place = lambda step: (sight, next(placed) if step is d else save)
        T.reach = lambda s, r: (types.SimpleNamespace(rows={7: native}), 7) if native and r is start else (s, r["id"])
        T.mark = lambda w: len(did)
        if again: T.still, T.last_press = True, ((1, "CheckBox", "copy"), -1)
        real, teach.time = teach.time, types.SimpleNamespace(perf_counter=lambda: elapsed, sleep=sleep)
        try:
            T.click(L, d)
            if follow: T.click(L, seen(save, [save]))
        except Trouble: did.append("trouble")
        except pilot.Halt: did.append("stop")
        finally: teach.time = real
        return did
    got = replay(start=on, follow=False), replay(want=False, follow=False), replay(again=on, follow=False)
    ok("no press on an already correct box, even after looking again", got == ([], [], []), got)
    got = replay([off], [], [dict(on, selected=None)], [on], asks=True), replay([off], start=on, want=False)
    ok("one press for a slow tick or an untick, then Save", got == ([1, 9], [1, 9]), got)
    bare = dict(off, hint="")
    got = replay([dict(on, id=2)]), replay([dict(bare, id=2, selected=True), head], start=bare, beside=[head]), replay([on], native=off)
    ok("a redraw with its id or its neighbor, or a classic app's own numbers", got == ([1, 9], [1, 9], [7, 9]), got)
    for what, rows in (("gone", []), ("still off", [off]), ("still off under a new number", [dict(off, id=2)]), ("renamed", [dict(on, id=2, label="Copy now")]),
                       ("same number, other label", [dict(on, label="Copy now")]), ("radio instead", [dict(on, role="RadioButton")]),
                       ("unknown", [dict(on, selected=None)]), ("no state", [{k: v for k, v in on.items() if k != "selected"}]),
                       ("a number instead of a tick", [dict(on, selected=1)]), ("indistinguishable twins", [on, dict(on, id=2)])):
        got = replay(rows, of=2)
        ok(f"no Save after a press ({what})", got == [1, "trouble"], got)
    counted = dict(off, hint="input-1")
    twins = [counted, dict(counted, id=2, hint="input-2"), head]
    ok("an ordinal cannot decide which box to press", bool(refused(lambda: teach.find(seen(counted, twins, on=True), twins))))
    got = (replay([dict(bare, id=2, selected=True)], start=bare), replay([dict(on, id=2, hint="other"), head], beside=[head]),
           replay([dict(counted, selected=True), dict(counted, id=2, hint="input-2"), head], start=counted, beside=[head], of=2))
    ok("a name alone, another box or a counted id cannot prove the tick", got == ([1, "trouble"],) * 3, got)
    other = dict(bare, id=2, selected=True)
    got = replay([other, head], beside=[other, head]), replay([other, dict(head, label="Order 43")], start=bare, beside=[dict(head, label="Order 42")])
    ok("no Save for a surviving twin or a different order number", got == ([1, "trouble"],) * 2, got)
    got = replay([on], switch=True), replay([on], delay=1), replay([off], [on], stop=2)
    ok("no Save after a tab switch, a late read or Stop during a good read", got == ([1, "trouble"], [1, "trouble"], [1, "stop"]), got)
    got = replay(want=None), replay(start=dict(on, selected=None)), replay(again=dict(on, role="RadioButton")), replay(native=on), replay(native=dict(off, label="Copy 2"))
    ok("no press when the request, role, label or state is uncertain", got == (["trouble"],) * 5, got)

    # Late Stop / idle callbacks and start generations (ordinary and row watches).
    import rest
    def fake_set(label, text):
        return dict(seen(b(label, "Edit"), []), of=1, nth=0, do="set", text=text, add=False, empty=True, **{"as": label.lower()})

    class FakeWatch:
        def __init__(self, h, name="", rows=False, steps=(), entered=None, release=None, late_step=""):
            self.host, self.name, self.rows, self.steps, self.left_out = h, name, rows, list(steps), []
            self.on, self.start, self.last, self.box = True, time.time(), time.time(), None
            self.stopped, self.ended, self.entered, self.release, self.late_step = 0, 0, entered, release, late_step
        def stop(self):
            self.on = False
            self.stopped += 1
        def leave(self):
            pass
        def settle(self, last=False):
            pass
        def show(self, text):
            real_watch.show(self, text)
        def end(self):
            self.ended += 1
            if self.entered:
                self.entered.set()
            if self.release:
                assert self.release.wait(5)
            if self.late_step:
                self.show(self.late_step)
            return list(self.steps)

    def teach_events(h, since=0):
        return [(m["do"], m.get("text")) for m in h.pushed[since:] if m.get("t") == "teach"]

    # 1. Hold A's join, begin B, release A: B stays visible with no A step, Off, draft or speech.
    H = Host("stopgen")
    H.rest = H.addons["rest"] = rest.Rest(H)
    T, R = H.teach, H.rest
    real_watch, real_look, real_thread, real_sleep = teach.Watch, rest.Look, teach.threading.Thread, teach.time.sleep
    try:
        a_step, b_step = [fake_set("To", "Alpha")], [fake_set("To", "Beta")]
        entered, release = threading.Event(), threading.Event()
        made = iter([
            FakeWatch(H, "first routine", steps=a_step, entered=entered, release=release, late_step="Late A"),
            FakeWatch(H, "second routine", steps=b_step),
        ])
        teach.Watch = lambda h, k, name="": next(made)
        H.terppilot.spoken = "watch me do this"
        T.serve(dict(do="teach", act="watch", name=""))
        A = T.watch
        stops = []
        def track_thread(target=None, args=(), kwargs=None, daemon=None, **kw):
            th = real_thread(target=target, args=args, kwargs=kwargs or {}, daemon=daemon, **kw)
            if target == T.finish:
                stops.append(th)
            return th
        teach.threading.Thread = track_thread
        T.stop()
        ok("stop signals capture immediately and detaches before join finishes", entered.wait(5) and A.stopped == 1 and not A.on and T.watch is None, (A.stopped, A.on, T.watch))
        mark_p, mark_s = len(H.pushed), len(H.spoken)
        T.serve(dict(do="teach", act="watch", name=""))
        B = T.watch
        B.show("Live B")
        release.set()
        for th in stops:
            th.join(5)
        evs = teach_events(H, mark_p)
        ok("late A join cannot hide B or publish A step, draft or speech",
           T.watch is B and B.on and B.ended == 0 and A.ended == 1 and T.draft is None
           and evs == [("on", "Watching you"), ("step", "Live B")]
           and H.spoken[mark_s:] == ["Okay, I'm watching. Do it once, then say done."],
           (T.watch is B, B.ended, A.ended, T.draft, evs, H.spoken[mark_s:]))
        teach.threading.Thread = real_thread

        # 2. Duplicate Stop and stale idle callbacks: B never ends.
        queued = []
        class QueuedThread:
            def __init__(self, target=None, args=(), kwargs=None, daemon=None, **kw):
                self.target, self.args, self.kwargs = target, args, kwargs or {}
            def start(self):
                queued.append((self.target, self.args, self.kwargs))
        T.drop()
        H.pushed.clear(); H.spoken.clear()
        teach.threading.Thread = QueuedThread
        teach.time.sleep = lambda s: None
        made = iter([
            FakeWatch(H, "dup A", steps=a_step),
            FakeWatch(H, "dup B", steps=b_step),
        ])
        teach.Watch = lambda h, k, name="": next(made)
        T.serve(dict(do="teach", act="watch", name=""))
        A2 = T.watch
        mind_a = queued.pop(0)
        T.stop(); T.stop()
        stop1, stop2 = queued.pop(0), queued.pop(0)
        stop1[0](*stop1[1], **stop1[2])
        T.serve(dict(do="teach", act="watch", name=""))
        B2 = T.watch
        queued.pop(0)  # mind(B2)
        mark_p, mark_s = len(H.pushed), len(H.spoken)
        stop2[0](*stop2[1], **stop2[2])
        A2.on, A2.last = True, 0
        mind_a[0](*mind_a[1], **mind_a[2])
        ok("duplicate Stop and stale idle callback never end B",
           T.watch is B2 and B2.on and B2.ended == 0 and A2.ended == 1 and T.draft is None
           and not teach_events(H, mark_p) and not H.spoken[mark_s:],
           (T.watch is B2, B2.ended, A2.ended, T.draft, teach_events(H, mark_p), H.spoken[mark_s:]))
        teach.threading.Thread, teach.time.sleep = real_thread, real_sleep
        T.drop()

        # 3. B already ended (ordinary mode): late A release preserves B's draft with no extra Off/speech.
        H.pushed.clear(); H.spoken.clear()
        entered, release = threading.Event(), threading.Event()
        made = iter([
            FakeWatch(H, "old A", steps=a_step, entered=entered, release=release, late_step="Late A2"),
            FakeWatch(H, "done B", steps=b_step),
        ])
        teach.Watch = lambda h, k, name="": next(made)
        stops = []
        teach.threading.Thread = track_thread
        T.serve(dict(do="teach", act="watch", name=""))
        A3 = T.watch
        T.stop()
        assert entered.wait(5)
        T.serve(dict(do="teach", act="watch", name=""))
        B3 = T.watch
        T.stop()
        stops[-1].join(5)
        mark_p, mark_s = len(H.pushed), len(H.spoken)
        release.set()
        stops[0].join(5)
        A3.show("After A3")
        ok("late A release after B ended preserves B draft with no extra Off or speech",
           T.watch is None and B3.ended == 1 and A3.ended == 1 and T.draft and T.draft["steps"] == b_step
           and not teach_events(H, mark_p) and not H.spoken[mark_s:],
           (T.watch, T.draft and T.draft["steps"], teach_events(H, mark_p), H.spoken[mark_s:]))
        teach.threading.Thread = real_thread
        T.drop()

        # 4. Row mode: hold A join -> start row B (stays visible); and row B already ended (keeps B rows).
        H.pushed.clear(); H.spoken.clear(); R.kept = None
        entered, release = threading.Event(), threading.Event()
        made_rows = iter([
            FakeWatch(H, rows=True, steps=a_step, entered=entered, release=release, late_step="Late row A"),
            FakeWatch(H, rows=True, steps=b_step),
        ])
        rest.Look = lambda h, k: next(made_rows)
        stops = []
        teach.threading.Thread = track_thread
        R.show(rest.Sure())
        RA = T.watch
        T.stop()
        assert entered.wait(5)
        mark_p, mark_s = len(H.pushed), len(H.spoken)
        R.show(rest.Sure())
        RB = T.watch
        release.set()
        stops[0].join(5)
        ok("row mode: late A join leaves active row B visible with no A kept rows or speech",
           T.watch is RB and RB.on and RB.ended == 0 and RA.ended == 1 and R.kept is None
           and teach_events(H, mark_p) == [("on", "Watching you")] and not H.spoken[mark_s:],
           (T.watch is RB, RB.ended, RA.ended, R.kept, teach_events(H, mark_p), H.spoken[mark_s:]))
        T.drop()

        H.pushed.clear(); H.spoken.clear(); R.kept = None
        entered, release = threading.Event(), threading.Event()
        made_rows = iter([
            FakeWatch(H, rows=True, steps=a_step, entered=entered, release=release, late_step="Late row A2"),
            FakeWatch(H, rows=True, steps=b_step),
        ])
        rest.Look = lambda h, k: next(made_rows)
        stops = []
        R.show(rest.Sure())
        RA2 = T.watch
        T.stop()
        assert entered.wait(5)
        R.show(rest.Sure())
        RB2 = T.watch
        T.stop()
        stops[-1].join(5)
        mark_p, mark_s = len(H.pushed), len(H.spoken)
        release.set()
        stops[0].join(5)
        ok("row mode: late A join after row B ended preserves B kept rows",
           T.watch is None and RA2.ended == 1 and RB2.ended == 1
           and R.kept is not None and R.kept.watch is RB2 and R.kept.steps == b_step
           and not teach_events(H, mark_p) and not H.spoken[mark_s:],
           (T.watch, R.kept and (R.kept.watch is RB2, R.kept.steps), teach_events(H, mark_p), H.spoken[mark_s:]))

        # 5. Cross-mode shared generation (ordinary A -> row B ended; row A -> ordinary B ended) & row duplicate Stop / idle.
        H.pushed.clear(); H.spoken.clear(); R.kept = None; T.draft = None
        entered, release = threading.Event(), threading.Event()
        teach.Watch = lambda h, k, name="": FakeWatch(H, "ord A", steps=a_step, entered=entered, release=release)
        rest.Look = lambda h, k: FakeWatch(H, rows=True, steps=b_step)
        stops = []
        T.serve(dict(do="teach", act="watch", name=""))
        T.stop()
        assert entered.wait(5)
        R.show(rest.Sure())
        RB3 = T.watch
        T.stop()
        stops[-1].join(5)
        mark_p, mark_s = len(H.pushed), len(H.spoken)
        release.set()
        stops[0].join(5)
        ok("ordinary A superseded by row B preserves row B kept rows and leaves draft empty",
           T.draft is None and R.kept is not None and R.kept.watch is RB3 and R.kept.steps == b_step
           and not teach_events(H, mark_p) and not H.spoken[mark_s:],
           (T.draft, R.kept and R.kept.steps, teach_events(H, mark_p), H.spoken[mark_s:]))

        H.pushed.clear(); H.spoken.clear(); R.kept = None; T.draft = None
        entered, release = threading.Event(), threading.Event()
        rest.Look = lambda h, k: FakeWatch(H, rows=True, steps=a_step, entered=entered, release=release)
        teach.Watch = lambda h, k, name="": FakeWatch(H, "ord B", steps=b_step)
        stops = []
        R.show(rest.Sure())
        T.stop()
        assert entered.wait(5)
        T.serve(dict(do="teach", act="watch", name=""))
        T.stop()
        stops[-1].join(5)
        mark_p, mark_s = len(H.pushed), len(H.spoken)
        release.set()
        stops[0].join(5)
        ok("row A superseded by ordinary B preserves B draft and leaves kept rows empty",
           R.kept is None and T.draft is not None and T.draft["steps"] == b_step
           and not teach_events(H, mark_p) and not H.spoken[mark_s:],
           (R.kept, T.draft and T.draft["steps"], teach_events(H, mark_p), H.spoken[mark_s:]))

        # Row duplicate Stop + stale idle callback and Rest.ready bound end().
        queued.clear()
        teach.threading.Thread = QueuedThread
        teach.time.sleep = lambda s: None
        made_rows = iter([FakeWatch(H, rows=True, steps=a_step), FakeWatch(H, rows=True, steps=b_step)])
        rest.Look = lambda h, k: next(made_rows)
        R.show(rest.Sure()); RA3 = T.watch; mind_ra = queued.pop(0)
        T.stop(); T.stop()
        rs1, rs2 = queued.pop(0), queued.pop(0)
        rs1[0](*rs1[1], **rs1[2])
        R.show(rest.Sure()); RB4 = T.watch; queued.pop(0)
        mark_p, mark_s = len(H.pushed), len(H.spoken)
        rs2[0](*rs2[1], **rs2[2])
        RA3.on, RA3.last = True, 0
        mind_ra[0](*mind_ra[1], **mind_ra[2])
        ok("row mode duplicate Stop and stale idle callback never end row B",
           T.watch is RB4 and RB4.on and RB4.ended == 0 and RA3.ended == 1 and R.kept is None
           and not teach_events(H, mark_p) and not H.spoken[mark_s:],
           (T.watch is RB4, RB4.ended, RA3.ended, R.kept))
        teach.threading.Thread, teach.time.sleep = real_thread, real_sleep
        T.drop()

        # Rest.ready() must end only the watch it captured, never a newer watch B started during learn().
        made_rows = iter([FakeWatch(H, rows=True, steps=a_step), FakeWatch(H, rows=True, steps=b_step)])
        rest.Look = lambda h, k: next(made_rows)
        R.show(rest.Sure()); RA4 = T.watch
        old_learn = R.learn
        def learn_swaps(steps, w):
            T.end(RA4)
            R.show(rest.Sure())
            return rest.Plan(items=[dict(cells=["x"])], above=[], notes=[], over="", beyond="", at=time.time())
        R.learn = learn_swaps
        try:
            plan, msg = R.ready()
            ok("Rest.ready ends only its captured watch and never ends a newer watch",
               plan is not None and msg is None and T.watch is not None and T.watch is not RA4 and T.watch.ended == 0 and RA4.ended == 1,
               (T.watch is not RA4, T.watch and T.watch.ended, RA4.ended))
        finally:
            R.learn = old_learn
            T.drop()

        # 6. A lone Stop on a named ordinary watch must end A once, keep the unsaved draft, and never auto-save.
        H.pushed.clear(); H.spoken.clear(); H.habits.state["routines"].clear(); T.draft = None
        lone = FakeWatch(H, "send report", steps=a_step)
        teach.Watch = lambda h, k, name="": lone
        stops = []
        teach.threading.Thread = track_thread
        H.terppilot.spoken = "watch me do this: send report"
        T.serve(dict(do="teach", act="watch", name="send report"))
        T.stop()
        stops[0].join(5)
        T.stop()
        T.finish(False, lone)
        ok("a lone Stop ends A once, keeps unsaved draft, and never auto-saves",
           lone.ended == 1 and T.watch is None and T.draft is not None and T.draft["steps"] == a_step
           and not H.habits.state["routines"]
           and teach_events(H) == [("on", "Watching you"), ("off", "Stopped watching")]
           and len(H.spoken) == 2 and "I stopped watching." in H.spoken[-1] and "What should I call it?" in H.spoken[-1],
           (lone.ended, T.watch, T.draft and T.draft["steps"], dict(H.habits.state["routines"]), teach_events(H), H.spoken))
    finally:
        teach.Watch, rest.Look, teach.threading.Thread, teach.time.sleep = real_watch, real_look, real_thread, real_sleep
        H.close()

    page.client = client; host.close()


def test_page():
    import lab_chrome as lc
    from desktop import Desktop
    from hands import Hands
    quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None))
    threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", PORT), functools.partial(quiet, directory=LAB)).serve_forever, daemon=True).start()
    at = f"http://127.0.0.1:{PORT}/teach.html"
    hands = Hands("teachlab"); hands.call("set_agent_cursor_enabled", enabled=False)
    pid, hwnd = lc.reuse(hands, at); d = Desktop(hands, only={pid}); d.front = hwnd; d.opener = lc.tab; d.here = lambda url, current, *_: lc.tab(url)
    d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]
    def js(code):
        tab = lc.Tab(next(p for p in lc.pages() if "teach.html" in p["url"])["webSocketDebuggerUrl"])
        try: return tab.js(code)
        finally: tab.close()
    def visit(more=""): js(f"location.href={json.dumps(at + more)}"); time.sleep(1.2)
    host = Host("page", hands, d); him = Person(hands, hwnd, "chrome.exe")
    try:
        host.do("Watch me do this: send the weekly report to Sam"); ok("watching", host.teach.watch and host.pushed[-1]["do"] == "on", host.spoken)
        him.press("New letter"); him.press("To", "Edit"); him.type("Sam"); him.press("Subject", "Edit"); him.type("Weekly report"); him.press("Letter", "Edit"); him.type("Hi Sam, it is attached. Open it and reply")
        him.press("Keep a copy"); him.press("Send"); time.sleep(.4)
        host.do("done"); r = host.habits.state["routines"].get("send the weekly report to ...") or {}
        want = ["Press \"New letter\"", "Type ... in To", "Type \"Weekly report\" in Subject", "Type \"Hi ..., it is attached. Open it and reply\" in Letter", "Tick \"Keep a copy\"", "Press \"Send\", after your yes"]
        ok("six steps in plain words, and Sam is a blank", r.get("steps") == want and r.get("blanks") == {"to": "Sam"}, r.get("steps"))
        ok("told what it saw", "6 steps" in host.spoken[-1], host.spoken[-1]); ok("showing it sent one letter, by hand", len(js("S.sent")) == 1)
        visit("?v=2"); before = js("[...document.querySelectorAll('button')].map(b=>b.textContent+Math.round(b.getBoundingClientRect().x))")
        t0 = time.perf_counter(); said = host.run("Send the weekly report to Priya."); took = time.perf_counter() - t0
        sent = js("S.sent"); ok("again for Priya, on a page that looks different", sent == [dict(to="Priya", sub="Weekly report", body="Hi Priya, it is attached. Open it and reply", paper="Plain", copy=True)], f"{took:.1f} s  {said}  {sent}")
        ok("asked once, before Send, with what goes out", len(host.asked) == 1 and "Send" in host.asked[0][0] and "To: Priya" in host.asked[0][0], host.asked)
        host.run("send the weekly report to Theo"); ok("and it asks every time", len(host.asked) == 1 and len(js("S.sent")) == 2, host.asked)
        host.yes = False; said = host.run("send the weekly report to Maya"); ok("no is no", len(js("S.sent")) == 2 and "step 6" in said, said); host.yes = True
        visit("?v=2"); host.terppilot.spoken = "send the weekly report to Kim, subject July numbers"
        host.habits.serve(dict(do="habit", act="run", name="send the weekly report to ...", **{"with": {"to": "Kim", "subject": "July numbers"}}))
        while host.habits.running: time.sleep(.05)
        ok("another subject, only this once", [(x["to"], x["sub"]) for x in js("S.sent")] == [("Kim", "July numbers")] and host.habits.steps("send the weekly report to ...") == want, js("S.sent"))
        host.do("the subject changes each time"); r = host.habits.state["routines"]["send the weekly report to ..."]
        ok("a second blank by voice", set(r["blanks"]) == {"to", "subject"} and "Type ... in Subject" in r["steps"], host.spoken[-1:])
        ok("a missing blank is asked for, not guessed", "subject" in (host.run("send the weekly report to Theo")), host.spoken[-1:] or "")

        visit("?chat=1"); host.do("watch me do this"); him.press("Write to the team", "Edit"); him.type("good morning"); him.key("enter"); host.do("that's it")
        ok("no name yet: it says the steps and asks", "What should I call it" in host.spoken[-1] and "Enter" in host.spoken[-1], host.spoken[-1]); host.do("call it say good morning")
        ok("named afterwards", host.habits.steps("say good morning") == ['Type "good morning" in Write to the team', "Press Enter in Write to the team, after your yes"], host.habits.state["routines"].get("say good morning", {}).get("steps"))
        said = host.run("say good morning"); ok("enter in a chat, after a yes", js("S.said") == ["good morning"] * 2 and len(host.asked) == 1 and "good morning" in host.asked[0][0], (said, host.asked))

        visit(); host.do("watch me do this: clear out Theo"); him.press("Delete", nth=1); hit = js("S.gone"); host.do("done"); visit("?v=2"); said = host.run("clear out Theo")
        ok("the step says whose", host.habits.steps("clear out Theo") == ['Press "Delete" next to "Theo Lindqvist", after your yes'], (host.habits.steps("clear out Theo"), "his own press took", hit))
        ok("the Delete next to Theo, wherever that is now", js("S.gone") == ["Theo Lindqvist"] and len(host.asked) == 1, (js("S.gone"), said))
        visit("?v=2&no=1"); said = host.run("clear out Theo"); ok("Theo is not there: nothing is pressed", js("S.gone") == [] and "stopped at step 1" in said, said)

        visit(); host.do("watch me do this: write a blue letter to Sam"); him.press("New letter"); him.press("Subject", "Edit"); him.type("Helo"); him.press("To", "Edit"); him.type("Sam"); him.press("Subject", "Edit")
        for _ in range(4): him.sight.key("backspace")
        him.type("Hello"); him.row("Paper", "ComboBox")["el"].SetFocus(); time.sleep(.3); him.type("B"); time.sleep(.3); him.press("Keep a copy"); time.sleep(.4); host.do("scratch that")
        host.teach.noted("scroll down", dict(status="done", steps=[dict(do="scroll")])); host.do("i'm done"); got = host.habits.steps("write a blue letter to ...")
        ok("a word put right, a drop-down, one step taken back, one spoken", got == ['Press "New letter"', 'Type "Hello" in Subject', "Type ... in To", 'Choose "Blue" in Paper', "scroll down"], got)
        host.do("leave out the last step"); visit("?v=2"); said = host.run("write a blue letter to Kim")
        ok("and it runs like that", js("[$('to').value,$('sub').value,$('paper').value,$('copy').checked]") == ["Kim", "Hello", "Blue", False] and "all 4 steps" in said, said)

        visit(); host.do("let me show you how to start a letter to Sam"); him.press("New letter"); him.press("To", "Edit"); him.type("Sam"); host.do("done"); got = host.spoken[-1]
        ok("done, with the cursor still in the box", host.habits.steps("start a letter to ...") == ['Press "New letter"', "Type ... in To"], got)
        lc.tab(at + "?chat=1&token=abc123"); time.sleep(1.5); d.front = hwnd; tabs = him.sight.read().tabs
        host.do("watch me do this: look at the other page"); x, y = him.sight.point(tabs[0] if not tabs[0]["selected"] else tabs[1]); Hand.now.did.append(("press", x, y)); time.sleep(.06); him.sight.tap(x, y); time.sleep(1)
        host.do("done"); got = host.habits.steps("look at the other page") if "look at the other page" in host.habits.state["routines"] else host.spoken[-1]
        visit(); d.front = hwnd; back = host.run("look at the other page"); ok("and it goes there", "chat=1" in him.sight.read().url and back.startswith("Done"), (back, him.sight.url))
        ok("another tab is a step, by its address and without its key", len(got) == 1 and got[0].startswith("Open 127.0.0.1") and "abc123" not in (host.data / "habits.json").read_text("utf-8"), got)
        for p in lc.pages()[1:]: urllib.request.urlopen(f"http://127.0.0.1:{lc.PORT}/json/close/{p['id']}").read()
        visit("?sign=1"); host.do("watch me do this: open the safe"); him.press("New letter"); him.press("Password", "Edit"); him.type("hunter2-Zebra"); him.press("Keep a copy"); time.sleep(.4); host.do("done")
        everything = (host.data / "habits.json").read_text("utf-8") + json.dumps([host.pushed, host.spoken, host.logs]) + repr(host.habits.state)
        ok("a password is nowhere", "hunter2" not in everything and "You fill in Password yourself" in host.habits.steps("open the safe"), host.habits.steps("open the safe"))
        visit("?sign=1"); said = host.run("open the safe"); ok("his turn at the password", js("$('pass').value") == "" and js("$('copy').checked") is True and any("Password" in a for a, _ in host.asked), (said, host.asked))
        host.habits.close(); host.habits = habits.Habits(host); ok("still there after a restart", host.teach.called("send the weekly report to Ben") and host.habits.state["routines"]["open the safe"]["taught"])
    finally:
        host.close(); d.watching = False; lc.stop(); hands.close()


# ---- a classic window ------------------------------------------------------------
def test_desk():
    from desk import Desk
    from desktop import Desktop
    from hands import Hands
    hands = Hands("teachdesk"); hands.call("set_agent_cursor_enabled", enabled=False)
    one = Desk("teach"); d = Desktop(hands, only={one.pid}); d.front = next(x["window_id"] for x in d.windows())
    host = Host("desk", hands, d); d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]
    him = Person(hands, d.front, "pwsh.exe"); w = d.current()
    def token(label, role): w.read(); return f"{w.snapshot}:{next(i for i, e in w.rows.items() if e.get('label') == label and e['role'] == role)}"
    def press(label, role):
        time.sleep(.45); row = him.row(label, role); Hand.now.did.append(("press", (row["at"][0] + row["at"][2]) // 2, (row["at"][1] + row["at"][3]) // 2)); time.sleep(.06)
        hands.call("click", **w.at, element_token=token(label, role)); time.sleep(.3)
    saw = []                # what the watcher took for his box, for when it goes wrong
    def seen(label):
        watch = host.teach.watch; b, e = watch and watch.box, page.client().GetFocusedElement(); saw.append((label, b and (b["row"]["label"], b["was"], b["now"]), e and (e.CurrentName, e.CurrentControlType, e.CurrentProcessId == one.pid)))
    def put(label, text): row = him.row(label, "Edit"); page.client(); row["el"].SetFocus(); time.sleep(.3); seen(label); hands.call("set_value", **w.at, element_token=token(label, "Edit"), value=text); time.sleep(.3)
    try:
        host.do("watch me do this: add an order for Zoe"); press("New order", "Button"); him.row("Customer", "Edit")["el"].SetFocus(); time.sleep(.5)
        if host.teach.watch.focused(w.at["window_id"]) is None:         # so it is on the hidden desktop of GitHub's machines: nothing says which box he is typing in. In front of a person Windows does
            return print("SKIP a classic window: Windows does not say here which box has the keyboard", flush=True)
        put("Customer", "Zoe"); put("Item", "Desk lamp"); press("Gift wrap", "CheckBox"); press("Save order", "Button"); host.do("done")
        name = "add an order for ..."; r = host.habits.state["routines"].get(name, {})
        ok("a classic window: five steps", r.get("steps") == ['Press "New order"', "Type ... in Customer", 'Type "Desk lamp" in Item', 'Tick "Gift wrap"', 'Press "Save order"'], (r.get("steps") or host.spoken[-1:], saw))
        host.do("watch me do this: export everything"); press("File", "MenuItem"); press("Export orders", "MenuItem"); host.do("done"); got = host.habits.state["routines"].get("export everything", {}).get("steps")
        ok("a menu is one step", got == ["Choose File > Export orders"], got or host.spoken[-1:])
        one.close(); one = Desk("teach2"); d.only.clear(); d.only.add(one.pid); d.front = next(x["window_id"] for x in d.windows())
        t0 = time.perf_counter(); said = host.run("add an order for Priya"); last = one.state()["orders"][-1]
        ok("again in another window of that app", (last["customer"], last["item"], last["gift"]) == ("Priya", "Desk lamp", True), f"{time.perf_counter() - t0:.1f} s  {said}  {last}")
    finally:
        host.close(); d.watching = False; one.close(); hands.close()


for name, part in (("words", test_words), ("later", test_later), ("page", test_page), ("desk", test_desk)):
    if not PARTS or name in PARTS:
        try: part()
        except Exception: import traceback; traceback.print_exc(); ok(name + " ran to its end", False)
print(f"{count[0]}/{count[1]}", flush=True)
os._exit(count[0] != count[1])
