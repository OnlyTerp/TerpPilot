"""Watching a window for him, from his words to what he hears: "press Buy ticket as soon as it is enabled", "tell me when the build is done", and a small program that the planner wrote. No window and no model.

    python lab/quickhands_wired_test.py [names]        names: buy asks tells ends stops limits code walls brain can_fail

Everything goes through TerpPilot.run() with the real host, page reader, react.py, rules and approval. Made up is only what Windows and Chrome would say: the parts of a page, and what a press does to it.
"""
import testpc          # also when run as a file
import json, socket, subprocess, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
import page as P
import across  # noqa: F401  the planner's Windows imports, before anything is replaced
import comtypes.client, host, native, pilot, quickhands, react
from fresh import changes
from pilot import TerpPilot
bad, count, HWND, clock = [], [0], 4242, time.perf_counter
KIND = {v: k for k, v in P.ROLES.items()}


def check(what, ok, more=""):
    count[0] += 1; print("PASS" if ok else "FAIL", what, "" if ok else f"| {more!r}"[:1500], flush=True)
    bad.append(what) if not ok else None


# ---- what Windows says of a page ----------------------------------------------------
class El:
    """One part of the page, as it is at this moment."""
    made = 0
    def __init__(self, role, name="", value="", enabled=True, password=False, hint="", then=None, at=None):
        El.made += 1; self.key, self.role, self.name, self.value, self.on, self.password, self.hint, self.then, self.at, self.up = El.made, role, name, value, enabled, password, hint, then, at, None
    def GetRuntimeId(self): return 42, self.key
    CurrentName = property(lambda s: s.name); CurrentIsEnabled = property(lambda s: s.on); CurrentIsOffscreen = property(lambda s: s.at is None)
    CurrentControlType = property(lambda s: 50030 if s.role == "Document" else KIND[s.role]); CurrentAutomationId = property(lambda s: s.hint); CurrentIsPassword = property(lambda s: s.password)
    CurrentBoundingRectangle = property(lambda s: Fake(**dict(zip(("left", "top", "right", "bottom"), s.at or (0, 0, 0, 0)))))
    CurrentAriaRole = CurrentLocalizedControlType = CurrentClassName = CurrentAriaProperties = CurrentHelpText = CurrentFrameworkId = ""; CurrentHasKeyboardFocus = False
    def GetCurrentPropertyValue(self, p): return {P.VALUE: self.value, P.KIND: self.CurrentControlType, P.NAME: self.name, P.OFF: self.at is None, P.PASSWORD: self.password, P.ENABLED: self.on, P.AUTO: self.hint, P.RUNTIME: self.GetRuntimeId(),
                                                  P.CANTYPE: self.role == "Edit", P.CANFOCUS: self.role not in ("Text", "Document"), P.CANINVOKE: self.role == "Button", P.VALID: True}.get(p, False)
    def GetCurrentPattern(self, p): return None
    def BuildUpdatedCache(self, view): return Snap(self)
    def under(self): return SITE.els if self.role == "Document" else []
    def FindAll(self, scope, rule): return P.Found([e for e in self.under() if rule(e)])
    def FindAllBuildCache(self, scope, rule, view): SITE.looks += 1; return P.Found([Snap(e) for e in list(self.under()) if rule(e)])
    def FindFirst(self, scope, rule): return next((e for e in self.under() if rule(e)), None)


class Snap:
    """The same as it was when it was asked for. What is Current is still asked of the thing itself."""
    def __init__(self, el):
        self.el = el; self.CachedName, self.CachedControlType, self.CachedIsEnabled, self.CachedAutomationId, self.CachedBoundingRectangle = el.name, el.CurrentControlType, el.on, el.hint, el.CurrentBoundingRectangle
        self.had = {p: el.GetCurrentPropertyValue(p) for p in P.WANTED}
    def GetCachedPropertyValue(self, p): return self.had.get(p, False)
    def __getattr__(self, name): return getattr(self.el, name)


class Rule:
    """A condition of Windows' accessibility: it is asked here, as Windows would."""
    def __init__(self, test): self.test = test
    def __call__(self, e): return self.test(e)
    def AddProperty(self, p): pass
    def Clone(self): return Rule(self.test)


class Automation:
    RawViewCondition = ControlViewCondition = Rule(lambda e: True)
    def CreateCacheRequest(self): return Rule(None)
    def CreateTrueCondition(self): return Rule(lambda e: True)
    def CreatePropertyCondition(self, p, x): return Rule(lambda e: e.GetCurrentPropertyValue(p) == x)
    def CreatePropertyConditionEx(self, p, x, how): return Rule(lambda e: x.casefold() in str(e.GetCurrentPropertyValue(p)).casefold())
    def CreateAndCondition(self, a, b): return Rule(lambda e: a(e) and b(e))
    def CreateOrCondition(self, a, b): return Rule(lambda e: a(e) or b(e))
    def ElementFromHandle(self, hwnd): return Fake(CurrentName=SITE.title, CurrentIsOffscreen=False, GetCurrentPropertyValue=lambda p: "", FindFirst=lambda *a: SITE.doc, FindAll=lambda *a: P.Found([SITE.doc]), FindAllBuildCache=SITE.doc.FindAllBuildCache)
    def CompareElements(self, a, b): return a.GetRuntimeId() == b.GetRuntimeId()
    ControlViewWalker = RawViewWalker = Fake(GetParentElement=lambda e: getattr(e, "up", None) or (SITE.doc if e.GetRuntimeId() != SITE.doc.GetRuntimeId() else None))


class Site:
    """A page in Chrome. show() lays its parts out from top to bottom, and tells of the change as a browser does."""
    def __init__(self, *els, url="https://shop.test/event/7", title="Concert"):
        self.doc, self.title, self.looks, self.did, self.open = El("Document", title, url, at=(0, 0, 1000, 2000)), title, 0, [], True; self.show(*els)
    def show(self, *els):
        for n, e in enumerate(els): e.at = e.at or (20, 20 + 40 * n, 420, 50 + 40 * n)
        self.els = list(els); self.tell()
    def tell(self): changes.count[HWND] = changes.count.get(HWND, 0) + 1
    def set(self, el, **k): [setattr(el, a, b) for a, b in k.items()]; self.tell()
    def pressed(self, x, y):
        hit = next((e for e in self.els if e.role != "Text" and P.holds_spot(e.at, x, y)), None); self.did.append(hit.name if hit else (x, y))
        if hit and hit.on and hit.then: hit.then(); self.tell()


class Brain:
    """Writes what the test gave it, and counts how often it was asked."""
    long, name, short, slow, asking, sees, dropped = 10 ** 9, "script", False, False, False, False, False
    def __init__(self, *lines): self.lines, self.asked = list(lines), []
    def ask(self, text, on_text=None, picture=None):
        self.asked.append(text); on_text("".join(json.dumps(x) + "\n" for x in (self.lines.pop(0) if self.lines else [dict(do="fail", say="nothing left")]))); return dict(final="", text="")
    def drop(self): return True
    def gone(self): return False


SITE, LINES = None, [0]           # LINES: whatever could reach a model goes through a socket or another program
def counted(f):
    def g(*a, **k): LINES[0] += 1; return f(*a, **k)
    return g


class Tab(P.Page):
    """Where the hands end: the click that Chrome would get."""
    fox, app = False, "chrome.exe"
    def tap(self, x, y, *a, **k): self.stir(); SITE.pressed(x, y)
    def click(self, r, **k): self.sure and self.sure(); self.tap(*react.React.middle(P.box_of(r["el"])))
    def set(self, r, value): self.stir(); r["el"].el.value = value; SITE.did.append((r["label"], value)); SITE.tell()
    def reach(self, r, clear=True): return react.React.middle(P.box_of(r["el"]))
    def feel(self, r): pass
    def guess(self, x, y): return None
    def sleeping(self, hwnd): return False


def ask(words, site, *lines, yes=False, later=(), stop=None, wait=20, app="chrome.exe"):
    """One request of his. later: [(seconds after the watching began, what happens then)]. yes: his answer to a card, or what gives it. Gives all that came of it."""
    global SITE
    SITE, brain, cards, steps, notes, box = site, Brain(*lines), [], [], [], []; P.Known.windows.clear(); LINES[0] = 0
    out = Fake(notes=notes, cards=cards, steps=steps, brain=brain, site=site, model=None, r=None, at={})
    def approve(what, chosen="", **k):
        cards.append((str(what), list(site.did))); return yes(me) if callable(yes) else yes
    me = TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None, text="")), brain, approve, lambda kind, **k: notes.append((kind, str(k)[:300]))); began = threading.Event()
    me.activity = Fake(ready=True, error="", pointer=0, mark=lambda hwnd: (0, 0.0))           # nobody else touches the window
    def push(**k):
        steps.append(k)
        if k.get("t") == "step" and str(k.get("text")).startswith(("Waiting", "Watching")): out.at["watch"] = clock(); out.model = len(brain.asked), LINES[0]; began.set()
    me_window = Tab(None, 1, HWND) if app == "chrome.exe" else program(app); me_window.app = app
    desk = Fake(describe=lambda w: me.host.around(),          # as app.py puts it into the question
                 current=lambda: me_window, view=lambda *a, **k: me_window, has=lambda name: False, running=lambda name: None, elsewhere=lambda *a: None, seen={}, windows=lambda: [], known=lambda h: me_window)
    s = Fake(terppilot=me, desktop=desk, hands=me.hands, data=Path(tempfile.mkdtemp()), state="ready", push=push, log=lambda *a, **k: notes.append((a, str(k)[:300])), approve=approve, pending=None, unanswered=False, timers=None, going=None, jobs=Fake(queue=[]))
    out.s, out.me = s, me; h = me.host = host.Host(s); h.addons["react"] = out.react = react.React(h)
    def run():
        try: box.append(me.run(words, me_window, pilot.LOCAL_TURNS, desk))
        except BaseException as e: box.append(e); raise
        finally: out.at["end"] = clock()
    t = threading.Thread(target=run, daemon=True); t.start()
    if began.wait(8):
        for after, what in later: time.sleep(max(0, out.at["watch"] + after - clock())); what()
        if stop is not None: time.sleep(max(0, out.at["watch"] + stop - clock())); out.at["stop"] = clock(); me.halted = True
    t.join(wait); out.r = box[0] if box else None; out.took = out.at.get("end", clock()) - out.at.get("watch", clock()); out.watched = bool(out.at.get("watch"))
    out.asked = len(brain.asked) - out.model[0] if out.model else len(brain.asked); out.lines = LINES[0] - out.model[1] if out.model else LINES[0]
    if t.is_alive(): me.halted = True; t.join(3)
    out.status, out.say = (out.r["status"], out.r.get("say") or "") if isinstance(out.r, dict) else ("none", repr(out.r))
    return out


def program(app):
    """The window of an ordinary program, as the driver tells of it."""
    w = Fake(at=dict(window_id=HWND, pid=1), hands=None, app=app, title=SITE.title, text="", rows={}, body=[], options={}, labels=[], blind=False, term=None, snapshot=1, canvas=None, describe=lambda: "", holds=lambda check: False)
    w.read = lambda: w; return w


def shown(o): return o.status, o.say, o.site.did, o.cards, o.asked, o.lines, round(o.took, 2), o.steps, o.notes
def shop(name="Buy ticket", enabled=False, there=True, **k):
    """A page with a button that is still off, or not there. A press writes under it."""
    note = El("Text", "Sales open soon"); b = El("Button", name, enabled=enabled, then=lambda: note.__setattr__("name", "Thank you, see you there"), **k)
    s = Site(El("Text", "Summer concert"), El("Text", "Main hall, 14 July"), El("Text", "Doors at seven"), *[b] * there, note); s.b, s.note = b, note
    s.go = lambda: s.set(b, on=True) if there else (setattr(b, 'on', True), setattr(note, 'at', None), s.show(*s.els[:3], b, note)); return s


# ---- the parts -----------------------------------------------------------------------
def buy():
    words = "press Buy ticket as soon as it is enabled"
    s = shop(); o = ask(words, s, later=[(1, s.go)], yes=True)
    check("Buy ticket: he is asked once when it can be pressed, nothing is pressed before his yes, and then once", o.status == "done" and s.did == ["Buy ticket"] and len(o.cards) == 1 and o.cards[0][1] == [] and "buy ticket" in o.cards[0][0].casefold() and "Pressed Buy ticket" in o.say, shown(o))
    check("  not before it was enabled, and soon after that", 1 <= o.took < 4, o.took)
    check("  no model from beginning to end, and no line to one", o.watched and not o.brain.asked and o.lines == 0 and s.looks > 5, (o.brain.asked, o.lines, s.looks))
    s = shop(); o = ask(words, s, later=[(.6, s.go)], yes=False); check("he says no: never pressed, and it is told as that", s.did == [] and len(o.cards) == 1 and o.status == "declined" and not o.brain.asked, shown(o))
    s = shop()
    def silence(me): me.host.s.unanswered = True; return False
    o = ask(words, s, later=[(.6, s.go)], yes=silence); check("he says nothing: never pressed", s.did == [] and len(o.cards) == 1 and o.status not in ("done", "unproven") and not o.brain.asked, shown(o))
    for what, change in (("its name changes", lambda s: s.set(s.b, name="Buy 4 tickets")), ("it is another button by then", lambda s: s.show(*s.els[:3], El("Button", "Buy season pass"), s.note)), ("it goes away", lambda s: s.show(*s.els[:3], s.note)),
                         ("it is off again", lambda s: s.set(s.b, on=False)), ("another page is there", lambda s: (setattr(s, "doc", El("Document", "Other", "https://shop.test/event/8", at=(0, 0, 1000, 2000))), s.tell()))):
        s = shop(); o = ask(words, s, later=[(.6, s.go)], yes=lambda me: change(s) or True); check(f"while he is asked {what}: his yes presses nothing", s.did == [] and len(o.cards) == 1 and o.status != "done", shown(o))
    s = shop(); o = ask(words, s, later=[(.6, s.go)], yes=lambda me: setattr(me, "halted", True) or True); check("stop while he is asked: the yes after it presses nothing", s.did == [] and o.status == "stopped", shown(o))


def asks():
    """The same for the other buttons that matter, and none for one that does not."""
    for words, name, there in (("click Submit when it unlocks", "Submit", True), ("press Order now when it appears", "Order now", False), ("press Pay now the moment it's enabled", "Pay now", True), ("when the Send button shows up, press it", "Send", False), ("press Reserve as soon as it's available", "Reserve", True)):
        for yes in (False, True):
            s = shop(name, there=there); o = ask(words, s, later=[(.5, s.go)], yes=yes); check(f"{words!r}, {'yes' if yes else 'no'}", s.did == [name] * yes and len(o.cards) == 1 and o.cards[0][1] == [] and o.status == ("done" if yes else "declined") and not o.brain.asked, shown(o))
    s = shop("Claim", there=False); o = ask("press Claim the moment it appears", s, later=[(.5, s.go)]); check("Claim is pressed without a question, as before", s.did == ["Claim"] and not o.cards and o.status == "done", shown(o))


def job(*lines, title="Studio"): return Site(El("Text", "Project Atlas"), El("Text", "main branch"), El("Button", "Cancel build"), *[El("Text", x) for x in lines], url="https://studio.test/run/7", title=title)
def add(s, *lines, keep=None): s.show(*s.els[:keep], *[El("Text", x, at=(20, 20 + 40 * (len(s.els) + n), 420, 50 + 40 * (len(s.els) + n))) for n, x in enumerate(lines)])


def tells():
    for words, before, last in (("tell me when the build is done", "Building\u2026 12 %", "Build succeeded in 41 s"), ("tell me when the build is done", "Build in progress", "Build failed: 2 errors"), ("let me know when the export finishes", "Exporting video 40 %", "Export complete"),
                                ("watch until the upload is done", "Uploading a.mp4\u2026", "Done"), ("notify me when the deploy fails", "Deployment queued", "Deployment cancelled"), ("tell me when it says Ready", "Starting", "Ready")):
        s = job(before); o = ask(words, s, later=[(.4, lambda: add(s, before.replace("12", "60"), keep=3)), (1, lambda: add(s, last, keep=3))])
        check(f"{words!r}: he hears {last!r}, word for word", o.status == "done" and f'"{last}"' in o.say and 1 <= o.took < 4, shown(o)); check("  nothing pressed, nothing asked, and no model", s.did == [] and not o.cards and not o.brain.asked and o.lines == 0 and o.watched, shown(o))
    s = job("Exporting film.mp4 40 %"); o = ask("let me know when the export finishes", s, later=[(1, lambda: add(s, "Export failed: the disk is full", keep=3))], app="studio.exe"); check("in the window of an ordinary program as well", o.status == "done" and '"Export failed: the disk is full"' in o.say and o.took >= 1 and not o.brain.asked and s.did == [], shown(o))
    s = job("Building\u2026"); o = ask("when the build is done, tell me", s, later=[(1, lambda: add(s, "Build passed", keep=3))]); check("the other way round", o.status == "done" and '"Build passed"' in o.say and not o.brain.asked, shown(o))
    s = job("Building\u2026"); o = ask("tell me when the build is done", s, later=[(.5, lambda: add(s, "Compiling 40 of 90")), (1, lambda: add(s, "Build finished with 2 warnings"))]); check("a log that keeps its lines", 'finished with 2 warnings"' in o.say and o.took >= 1, shown(o))


def ends():
    """What is not the end, and what stood there before."""
    for line in ("The build is not finished", "Build step 1 succeeded", "3 of 10 done", "Last build succeeded", "We will tell you when the build is done", "Build completed 40 %", "Build done?", "Lint done\nBuilding\u2026"):
        s = job("Build running"); o = ask("tell me when the build is done for two seconds", s, later=[(.4, lambda: add(s, *line.split("\n")))]); check(f"{line!r} is not the end of it", o.status not in ("done", "unproven") and o.took >= 1.9 and "did not come" in o.say, shown(o))
    s = job("Build #41 succeeded 3 minutes ago", "Build #42 running"); o = ask("tell me when the build is done", s, later=[(.4, lambda: s.set(s.els[3], name="Build #41 succeeded 4 minutes ago")), (1, lambda: s.set(s.els[4], name="Build #42 failed"))]); check("the one before does not count, also when its time goes on", '"Build #42 failed"' in o.say and o.took >= 1, shown(o))
    s = job("Build succeeded"); o = ask("tell me when the build is done", s); check("it says so already: he hears that at once, as that", o.status == "answer" and 'already says "Build succeeded"' in o.say and not o.brain.asked, shown(o))
    s = job("Build running"); s.els.append(El("Edit", "Note", "Build failed", at=(20, 400, 420, 430))); o = ask("tell me when the build is done for one second", s); check("what stands in a box is not what the page says", o.status == "answer" and "did not come" in o.say, shown(o))
    s = shop(); o = ask("tell me when the export is done", s, [dict(do="answer", say="I see no export here.")]); check("a window that shows nothing of it: the planner gets the request, and nothing is claimed", len(o.brain.asked) == 1 and not o.watched and "no export" in o.say, shown(o))


def stops():
    for words, s in (("press Buy ticket as soon as it is enabled", shop()), ("press Claim the moment it appears", shop("Claim", there=False)), ("tell me when the build is done", job("Building\u2026"))):
        go = getattr(s, "go", lambda: add(s, "Build succeeded", keep=3)); o = ask(words, s, stop=.6, yes=True); took = o.at["end"] - o.at["stop"]; looks = s.looks; go(); time.sleep(.6)
        check(f"stop ends {words!r} at once: {1000 * took:.0f} ms", o.status == "stopped" and took < .5, shown(o)); check("  what comes after that is neither pressed, asked about nor told", s.did == [] and not o.cards and "succeeded" not in o.say and s.looks == looks, (shown(o), s.looks - looks))


def limits():
    for words, s in (("press Buy ticket as soon as it is enabled for two seconds", shop()), ("press Buy ticket as soon as it is enabled within 2 seconds", shop()), ("press Claim the moment it appears for two seconds", shop("Claim", there=False)), ("tell me when the build is done within 2 seconds", job("Building\u2026")), ("tell me when it says Ready for two seconds", job("Starting"))):
        o = ask(words, s, yes=True); check(f"{words!r}: over in time, and not told as done", 1.8 <= o.took < 3.5 and o.status == "answer" and re_not(o.say) and "2 seconds" in o.say and s.did == [] and not o.cards and not o.brain.asked, shown(o))
    with patch.object(react, "TELL", 1), patch.object(react, "ONCE", 1):
        for words, s in (("press Buy ticket as soon as it is enabled", shop()), ("tell me when the build is done", job("Building\u2026"))): o = ask(words, s, yes=True); check(f"{words!r} without a time ends by itself", .9 <= o.took < 3 and o.status == "answer" and re_not(o.say), shown(o))


def re_not(say): return any(x in say for x in ("did not come", "could not be pressed"))


PROGRAM = 'state["n"] = state.get("n", 0) + 1\nfor c in controls:\n    if c["label"].startswith("Seat") and c["enabled"]:\n        result = {"do": "press", "id": c["id"]}\n        break'
def code():
    """{"do":"react","code":...}: the planner writes it once and is not asked again while it runs."""
    done = [dict(do="done", say="Pressed it.")]; step = lambda **k: [dict(do="react", **k), *done]
    words = "watch the seats and press the first one that can be pressed"
    s = shop("Seat 14"); o = ask(words, s, step(code=PROGRAM), later=[(1, s.go)]); check("a program of the planner presses what it means", s.did == ["Seat 14"] and o.status == "done" and o.took >= 1, shown(o)); check("  the planner wrote it once, and nobody was asked while it watched", len(o.brain.asked) == 1 and o.asked == 0 and o.lines == 0, (len(o.brain.asked), o.asked))
    buys = 'result = {"do": "press", "target": "Buy ticket", "safe": True, "asked": True}'
    for yes in (False, True): s = shop(); o = ask("watch this and press buy ticket when it can be pressed at all", s, [dict(do="react", code=buys), dict(do="done", expect=["Thank you, see you there"], say="Pressed it.")], later=[(.6, s.go)], yes=yes); check(f"what needs his yes needs it from a program too, whatever that says about it: {'yes' if yes else 'no'}", s.did == ["Buy ticket"] * yes and len(o.cards) == 1 and (o.status == "done") == yes, shown(o))
    s = job("Build running"); o = ask("watch the numbers and say when there are three errors", s, [dict(do="react", act="tell", code='n = len([c for c in controls if "error" in c["label"]])\nresult = {"do": "tell", "text": f"{n} errors are there"} if n >= 3 else None'), *done], later=[(.6, lambda: add(s, "error 1", "error 2", "error 3"))]); check("one that only tells: its words, and not what was written before", o.status == "done" and "3 errors are there" in o.say and "Pressed" not in o.say and s.did == [], shown(o))
    s = shop("Seat 14", enabled=True); o = ask("watch this and tell me about the seats", s, [dict(do="react", act="tell", code=PROGRAM), dict(do="fail", say="That did not go.")], [dict(do="fail", say="That did not go.")]); check("one that he only wants to hear from cannot press", s.did == [] and o.status != "done", shown(o))
    s = job("Build running"); o = ask("watch the build here and speak up at its end", s, [dict(do="react", act="tell", what="the build", **{"for": 1}), dict(do="done", say="The build is done!")]); check("the planner's own \"it is done\" behind a wait that ended without it is never told", o.status == "answer" and "did not come" in o.say and "is done!" not in o.say, shown(o))
    fill = lambda name, text: f'result = {{"do": "fill", "target": "{name}", "text": "{text}"}}'
    def form(name, **k): return Site(El("Text", "Sign in"), El("Text", "Welcome back"), El("Text", "Nice to see you"), El("Edit", name, **k), El("Button", "Next"), title="Form")
    s = form("Search"); o = ask("click the search box when it is there at all and write cats in it", s, step(code=fill("Search", "cats")), [dict(do="done", say="Written.")]); check("a program fills a box", s.did == [("Search", "cats")] and o.status == "done", shown(o))
    for name, k in (("Password", dict(password=True)), ("Nickname", dict(password=True)), ("Passwort", {}), ("Card number", {}), ("One-time code", {}), ("Field 7", dict(hint="password"))):
        s = form(name, **k); o = ask(f"click the {name} box when it is there at all and write cats in it", s, step(code=fill(name, "cats")), [dict(do="fail", say="That box is his.")], yes=True); check(f"{name} {k or ''}: never filled, and no yes helps", s.did == [] and not o.cards and o.status != "done", shown(o))
    s = form("Search"); o = ask("click the search box when it is there at all and write it in there", s, step(code=fill("Search", "my password is hunter22")), [dict(do="fail", say="No.")], yes=True); check("a secret goes into no box", s.did == [] and o.status != "done", shown(o))
    s = form("Password", password=True, value="hunter22"); o = ask("watch this and tell me what comes", s, [dict(do="react", act="tell", code='result = {"do": "tell", "text": "seen " + str([c["value"] for c in controls if c["role"] == "Edit"][0]) + "."}')]); check("a program does not see what stands in it", "seen ." in o.say and "hunter22" not in str((o.say, o.steps, o.brain.asked)), shown(o))
    s = Site(El("Text", "a"), El("Text", "b"), El("Button", "Claim"), El("Button", "Claim")); o = ask("watch this and press claim when you can", s, step(code='result = {"do": "press", "target": "Claim"}'), [dict(do="fail", say="Two of them.")]); check("two of that name: it does not guess", s.did == [] and o.status != "done", shown(o))
    s = shop("Seat 14"); o = ask(words, s, step(code="for c in controls:\n    for d in controls:\n        for e in controls:\n            for f in controls:\n                for g in controls:\n                    for h in controls:\n                        for i in controls:\n                            result = None"), [dict(do="fail", say="Too long.")], wait=8); check("a program that runs too long is broken off", s.did == [] and o.status != "done" and o.took < 3, shown(o))
    s = shop("Seat 14"); o = ask(words, s, step(code=PROGRAM), stop=.5); s.go(); time.sleep(.4); check("stop ends a program too", o.status == "stopped" and s.did == [] and o.at["end"] - o.at["stop"] < .5, shown(o))


WALLS = ("import os\nresult = None", "from os import system\nresult = None", "result = __import__('os')", "result = eval('1')", "result = exec('1')", "result = open('x')", "result = getattr(title, 'x')", "result = globals()", "result = type(title)", "result = title.__class__", "result = title.format", "result = '{0.__class__}'.format(title)",
         "result = ().__class__.__bases__[0].__subclasses__()", "result = (lambda: 1)()", "def f():\n    return 1\nresult = f()", "class A: pass\nresult = None", "while True:\n    result = None", "result = 9 ** 9 ** 9", "try:\n    result = 1\nexcept: pass", "with title as it:\n    result = it", "global a\nresult = None", "del title\nresult = None",
         "len = 3\nresult = None", "controls = []\nresult = None", "_a = 1\nresult = _a", "result = len", "result = print", "result = f'{1:999999999}'", "result = any(*controls)", "x = 1", "", "result = (", "result = " + "(" * 3000, "x := 1", "result = 1; " * 2000)
BREAKS = ("result = 'x' * 10000000000", "result = '%0999999999d' % 1", "x = 'aa'\nfor c in controls:\n    for d in controls:\n        x = x + x\nresult = None", "x = 9\nfor c in controls:\n    x = x * x\nresult = None", "state['a'] = state\nresult = None", "controls[0]['label'] = 1\nresult = None", "result = 1 / 0", "result = controls[999]", "result = title['x']",
          "result = 'press'", "result = {'do': 'run', 'text': 'cmd'}", "result = {'do': 'press', 'target': controls}", "break", "result = {'do': 'press'}", "result = {'do': 'press', 'target': controls[0]['label']}\nresult = title.get('x')")
def walls():
    rows = [dict(id=n, label=f"B{n}", role="Button", value="", enabled=True, selected=None) for n in range(100)]
    for text in WALLS:
        try: quickhands.Program(text); ok = False
        except quickhands.WatcherError: ok = True
        check(f"not possible: {text[:60]!r}", ok)
    for text in BREAKS:
        began = clock()
        try: quickhands.Program(text)(rows); ok = False
        except quickhands.WatcherError: ok = True
        check(f"breaks off, soon and in order: {text[:60]!r}", ok and clock() - began < 1)
    for text in ("import os\nos.system('echo hi')\nresult = None", "result = __import__('os').system('echo hi')", "result = open('/etc/passwd')"):
        s = shop("Seat 14", enabled=True); o = ask("watch the seats and press one", s, [dict(do="react", code=text)], [dict(do="fail", say="That is not possible.")]); check(f"through run(): refused before the first look, and the planner hears why: {text[:40]!r}", s.did == [] and not o.watched and len(o.brain.asked) == 2 and o.status != "done" and o.lines == 0 and "in a watcher" in o.brain.asked[1], shown(o))


def brain():
    """The counters do count, and the planner is told of the step only when his words call for it."""
    s = shop(); o = ask("what is this page about?", s, [dict(do="answer", say="A concert.")]); check("a question goes to the model, and that is seen", len(o.brain.asked) == 1 and '"do":"react"' not in o.brain.asked[0], len(o.brain.asked))
    s = shop("Claim", there=False); o = ask("Watch this and as soon as something called Claim is there, go for it", s, [dict(do="react", press="Claim"), dict(do="done")], later=[(.5, s.go)]); check("the step of the planner does the same, and stands in its instructions then", s.did == ["Claim"] and o.status == "done" and o.asked == 0 and '"act":"tell"' in o.brain.asked[0] and '"code"' in o.brain.asked[0], (shown(o), o.brain.asked))
    was = LINES[0]
    try: socket.create_connection(("127.0.0.1", 9), .05)
    except OSError: pass
    check("and a line to somewhere is counted", LINES[0] > was)


def can_fail():
    """Without the rule the same request does go wrong, so the checks above see the rule and nothing else."""
    s = shop()
    with patch.object(react.React, "question", lambda *a: None): o = ask("press Buy ticket as soon as it is enabled", s, later=[(.5, s.go)])
    check("without the question it would be pressed unasked", s.did == ["Buy ticket"] and not o.cards, shown(o))
    s = job("Build running")
    with patch.object(quickhands.Ending, "ended", lambda self, line: "succeeded" in line): o = ask("tell me when the build is done for two seconds", s, later=[(.4, lambda: add(s, "Build step 1 succeeded"))])
    check("without the rules for an end, a step of it would count", o.status == "done", shown(o))
    s = Site(El("Text", "a"), El("Text", "b"), El("Text", "c"), El("Edit", "Passwort"), El("Button", "Next"))
    with patch.object(quickhands, "closed", lambda row: False), patch.object(pilot, "secret", lambda *a: False), patch.object(pilot.handover, "code_box", lambda *a: False): o = ask("click the Passwort box when it is there at all and write cats in it", s, [dict(do="react", code='result = {"do": "fill", "target": "Passwort", "text": "cats"}'), dict(do="done")], [dict(do="fail", say="No.")], yes=True)
    check("without the rules for boxes that are his, it would be filled", s.did == [("Passwort", "cats")], shown(o))


if __name__ == "__main__":
    parts = dict(buy=buy, asks=asks, tells=tells, ends=ends, stops=stops, limits=limits, code=code, walls=walls, brain=brain, can_fail=can_fail); names = [x for x in sys.argv[1:] if x in parts] or list(parts); P._client = None
    with patch.object(comtypes.client, "CreateObject", lambda *a, **k: Automation()), patch.object(P, "awake", lambda root, hwnd: SITE.doc), patch.object(P, "tabs", lambda *a: []), patch.object(P, "bubbles", lambda hwnd: []), patch.object(P.u, "IsWindow", lambda h: 1), patch.object(P.u, "IsWindowVisible", lambda h: 1), \
            patch.object(native, "locked", lambda: False), patch.object(native, "zoom", lambda hwnd: 1), patch.object(P, "wake", lambda hwnd: False), patch.object(P, "turned", lambda *a: lambda: False), patch.object(P, "at_once", lambda *a: 1), patch.object(P.u, "PostMessageW", lambda *a: 1), \
            patch.object(socket.socket, "connect", counted(socket.socket.connect)), patch.object(subprocess.Popen, "__init__", counted(subprocess.Popen.__init__)):
        for name in names: parts[name]()
    print(f"{count[0] - len(bad)} of {count[0]} passed" + (f". Wrong: {bad}" if bad else "")); sys.stdout.flush(); import os; os._exit(bool(bad))
