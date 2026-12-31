"""Somebody lost in a big program: what brings up the guide, what it may point at in a window that paints itself, how it notices what he did, and doing it slowly.

    python lab/pointing_test.py            no window, no model: the brain's lines are written here, the picture of the window is made here

The guide on real windows is in guide_test.py.
"""
from here import LAB, ROOT
import base64, sys, threading, time
from types import SimpleNamespace as Bag
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
import cv2, numpy as np
import guide, native, reflex, sight

bad = []


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else f"| {str(more)[:600]}"); bad.append(what) if not ok else None


# ---- what he says ---------------------------------------------------------------
def routes():
    window, door = Bag(at=dict(window_id=1), rows={}, hasty=True), guide.Guide(Bag())
    says = lambda text: door.quick(reflex.plain(reflex.smooth(reflex.gist(text))), window)
    native.under_mouse = lambda hwnd: (5, 5)
    for text, want in (
            ("Show me how to add a chart here, don't do it for me.", dict(goal="add a chart here")), ("Show me how to turn on word wrap, do not do it.", dict(goal="turn on word wrap")),
            ("How do I sort these by size?", dict(goal="sort these by size")), ("Walk me through how to turn on the ruler step by step.", dict(goal="turn on the ruler step by step")), ("Do it for me, slowly, sort this by price.", dict(goal="sort this by price", slow=True)),
            ("Slowly add a new folder here for me, please.", dict(goal="add a new folder here", slow=True)), ("Turn on the ruler, step by step so I can follow.", dict(goal="turn on the ruler", slow=True)),
            ("What does this button do?", dict(what=True)), ("What's that little icon for?", dict(what=True)), ("I'm lost, what now?", dict(lost=True)), ("I am totally stuck, help me.", dict(lost=True))):
        check(text, says(text) == dict(do="guide", **want), says(text))
    for text in ("How do I set up a virtual environment for this project?", "What is this?", "What does this mean for the economy?", "How do I cook this?", "How do I fix this?", "Scroll down slowly.", "Turn the volume down slowly.", "I'm lost in thought about dinner.", "What do I do about this tax letter?", "How do I sort these in Excel?"):
        check(f"not for the guide: {text}", says(text) is None, says(text))
    window.rows = {1: dict(id=1, role="Button", label="Sort")}; window.hasty = False
    check("where it is, also when he says what for", says("Where's the sort button, I want to see the price from highest to lowest?") == dict(do="guide", where="sort"), says("Where's the sort button, I want to see the price from highest to lowest?"))
    window.read = lambda: window; window.rows = {1: dict(id=1, role="Button", label="Chart")}
    check("a part of a window that is not in view is asked of the guide too", says("Where's the Format Cells thing, I want to see the number formats?") == dict(do="guide", where="format cells thing"), says("Where's the Format Cells thing, I want to see the number formats?"))
    check("other things are not", says("Where is my order?") is None and says("Where's the charger thing in the garage?") is None, says("Where's the charger thing in the garage?"))
    window.rows, window.hasty = {}, True
    native.under_mouse = lambda hwnd: None
    check("the mouse is on no control of this window", says("What does this button do?") is None)


# ---- a window that paints itself --------------------------------------------------
class Lesson(guide.Lesson):
    def run(self): pass                     # its thread. Here the test says when it looks


def scene():
    """A dark window with a round tool at 40,40 and a square one at 40,120. The rest is empty."""
    image = np.full((400, 600, 3), 40, np.uint8)
    cv2.circle(image, (40, 40), 10, (230, 230, 230), 2); cv2.rectangle(image, (30, 110), (50, 130), (230, 230, 230), 2); cv2.putText(image, "Object", (300, 30), 0, .5, (230,) * 3, 1)
    row = lambda i, role, label, box: dict(id=i, role=role, label=label, value="", at=box, box=box, seen=True, enabled=True, is_password=False, focused=False, selected=None, look=0, read=1, guess="")
    eye = sight.Sight(); eye.image = eye.read = image; eye.rows = {r["id"]: r for r in (row(1, "Icon", "", (28, 28, 52, 52)), row(2, "Icon", "", (28, 108, 52, 132)), row(3, "Text", "Object", (298, 16, 356, 34)))}
    eye.corner, eye.k, eye.size, eye.place = (0, 0), 1.0, 1.0, ((0, 0), 1.0, 1.0)
    eye.drawn(eye.rows)
    return eye


def lesson(**more):
    """A guide over that window, and what came of it."""
    eye, out = scene(), Bag(said=[], drawn=[], asked=[], done=[], logs=[])
    host = Bag(say=lambda x, exact=False: out.said.append(x), push=lambda **d: None, log=lambda kind, **d: out.logs.append(d), desktop=Bag(eyes=None, front=None), hands=None,
               draw=Bag(show=lambda shapes, window: out.drawn.append(next((s["on"] for s in shapes if s["k"] == "ring"), None))), do=lambda request, **k: out.done.append(request) or dict(status="done"))
    g = Lesson(host, "make it round", None, **more)
    v = Bag(at=dict(window_id=1), blind=True, painted=eye.rows, rows=eye.rows, sight=eye, sees=True, body=[], extra=[], title="Paints", url="", doc=None, text="Object", steady=lambda: v, paint=lambda: v, holds=lambda x: False)
    g.sight, g.here, g.first, g.looked = v, None, {}, time.perf_counter(); g.here = g.mark()
    g.ask = lambda what, picture=False, urgent=False: out.asked.append(what)
    g.thousandths = lambda box: list(box)
    g.asked = (0, 1, 1, "deep", "painted", None); g.sees = lambda: False
    return g, out


def says(g, raw):
    g.asked = (g.turn, g.n, 1, "deep", "painted", g.step); g.hear(g.asked, raw)


def places():
    g, out = lesson(); says(g, dict(at=[41, 118], act="click", say="Click the square."))
    check("a place on an icon becomes that icon", g.step and g.step.row["id"] == 2 and out.drawn[-1] == [28, 108, 52, 132], (g.step and g.step.row, out.drawn))
    g, out = lesson(); says(g, dict(at=[450, 300], act="click", say="Click the bevel tool."))
    check("nothing is pointed at where there is nothing, and it is asked again", g.step is None and not any(out.drawn) and not out.said and len(out.asked) == 1, (out.drawn, out.said, out.asked))
    says(g, dict(at=[450, 300], act="click", say="Click the bevel tool."))
    check("after the second time he is told so", not g.open and "can't see" in out.said[-1], out.said)
    g, out = lesson(); says(g, dict(at=[41 / 600, 118 / 400], act="click", say="Click the square."))
    check("parts of one are a place too, and not the corner", g.step and g.step.row["id"] == 2, (g.step and g.step.row, out.drawn))
    g, out = lesson(); pictures = []; g.ask = lambda what, picture=False, urgent=False: pictures.append(picture); g.asked = (0, 1, 1, "deep", "controls", None); g.sight.blind = False
    g.hear(g.asked, dict(at=[.3, .1, .02, .02], act="click", say="Click the name in line 2.")); check("a place without a picture: the picture is taken first", g.open and pictures == [True] and not out.said, (g.open, pictures, out.said))
    g.asked = (0, 1, 1, "deep", "image", None); g.hear(g.asked, dict(at=[.3, .1, .02, .02], act="click", say="Click the name in line 2.")); check("and parts of one count there as well", g.step and g.step.at == [300, 100, 20, 20], g.step and g.step.at)
    g, out = lesson(); says(g, dict(on=77, act="click", say="Click the bevel tool."))
    check("a number that is not there is not pointed at", g.step is None and not any(out.drawn) and not out.said, (out.drawn, out.said))
    g, out = lesson(); says(g, dict(on=1, act="click", say="Click the round one.", unsure=True))
    check("where it is not certain it says so", out.said and out.said[-1].startswith("I'm not sure"), out.said)


def asked_about():
    """What does this do, with the mouse on something the outlines were not found of."""
    g, out = lesson(about=(320, 60)); g.sees = lambda: True
    cv2.circle(g.sight.sight.read, (320, 60), 5, (200, 200, 200), 1)
    g.explain()
    check("what has no number is asked about by a cross in the picture", g.open and "red cross" in g.what and g.shows["at"] == [308, 48, 332, 72], (g.open, g.what))
    picture = cv2.imdecode(np.frombuffer(base64.b64decode(g.crossed(g.sight.sight.drawn(g.sight.painted))), np.uint8), 1)
    check("and the cross stands around it, not on it", picture[60, 302].tolist() == [0, 0, 255] and picture[60, 316:324].max() < 230, picture[60, 296:330].tolist())
    says(g, dict(tell="That is the snap switch."))
    check("the answer is said, with a ring there", out.said == ["That is the snap switch."] and out.drawn[-1] == [308, 48, 332, 72], (out.said, out.drawn))
    g, out = lesson(about=(500, 300)); g.sees = lambda: True; g.explain()
    check("over nothing at all it says so", not g.open and "can't tell" in out.said[-1], out.said)
    check("the brain is shown the form as it has to write it", '{"tell":"..."}' in guide.ABOUT and "{{" not in guide.ABOUT)


def pictures():
    """Every picture goes out again with each question after it."""
    import brain
    b = brain.OpenBrain.__new__(brain.OpenBrain); b.talk, b.sees, b.room, b.cut, sent = [dict(role="system", content="x")], True, 10**9, 0, []
    b.read = lambda t: sent.append(sum(not isinstance(m["content"], str) for m in b.talk)); b.keeps, b.guess, b.warmed, b.called, b.name = True, False, None, "m", "m"; b.cancelled = lambda: False
    was, brain.busy.Tries = brain.busy.Tries, lambda *a: None
    try:
        for n in range(6):
            b.read = lambda t: (sent.append(sum(not isinstance(m["content"], str) for m in b.talk)), setattr(b, "keeps", True)) and None
            b.ask(f"question {n}", None, "AAAA")
    finally: brain.busy.Tries = was
    check("no more than two pictures go out with a question", max(sent) == 2 and sent[-1] == 2, sent)
    check("the words of the earlier ones stay", all(f"question {n}" in str(b.talk) for n in range(6)))


def names():
    """The line and the number are about the same control, or it is not pointed at."""
    def menu(id, role, label, at): return dict(id=id, role=role, label=label, value="", at=at, box=at, seen=True, enabled=True, is_password=False, focused=False, selected=None, look=0, read=1, guess="")
    def start():
        g, out = lesson(); g.sight.rows.clear(); g.sight.rows.update({5: menu(5, "MenuItem", "File", (30, 0, 70, 30)), 8: menu(8, "MenuItem", "View", (170, 0, 220, 30)), 9: menu(9, "Button", "Border Style", (400, 0, 440, 30)), 10: menu(10, "Button", "Terminal (Ctrl+`)", (450, 0, 500, 30))})
        return g, out
    g, out = start(); says(g, dict(on=8, act="click", say="Open File, top left, to find Auto Save."))
    check("the number of View with the word File: File is pointed at", g.step and g.step.row["id"] == 5, g.step and g.step.row)
    g, out = start(); says(g, dict(on=9, act="click", say="Click Chart on the toolbar, it's after Image."))
    check("a name that is not here is asked about, not pointed at", g.step is None and not any(out.drawn) and "Border Style" in out.asked[-1], (out.drawn, out.asked))
    h, seen = start(); says(h, dict(on=9, act="type", text="8:8", say="Type 8:8 in the Name Box, top left, to select row 8."))
    check("nothing is typed into a button that is not the box it names", h.step is None and not any(seen.drawn) and seen.asked, (seen.drawn, seen.asked))
    h, seen = start(); says(h, dict(on=9, act="do", say="Hover over the Errors panel's title; a small menu appears."))
    check("nor is a place to hover over that is not there", h.step is None and not any(seen.drawn) and seen.asked, (seen.drawn, seen.asked))
    says(g, dict(on=9, act="click", say="Click Chart on the toolbar."))
    check("if it stays with it, he hears that it is not sure", g.step and out.said[-1].startswith("I'm not sure"), out.said)
    for on, say in ((8, "Open the View menu, at the top."), (10, "Click the Terminal tab in the bottom panel."), (9, "Click the small arrow beside the lines.")):
        g, out = start(); g.argued = 1; says(g, dict(on=on, act="click", say=say)); check(f"nothing in the way of: {say}", g.step and g.step.row["id"] == on, g.step and g.step.row)


def endings():
    """It says that it is done only once that was seen."""
    g, out = lesson(); says(g, dict(on=3, act="click", say="Open Object.")); g.reply(g.asked, dict(then=dict(end="It is round now."))); out.asked.clear()
    g.did(g.step); g.since -= 9; g.looked = time.perf_counter(); g.arrive(time.perf_counter())
    check("a foreseen end that nothing has shown is asked about first", g.open and out.asked and "last step you planned" in out.asked[-1] and not any("round now" in x for x in out.said), (g.open, out.asked, out.said))
    g, out = lesson(); says(g, dict(on=3, act="click", say="Open Object.")); g.doubt = g.turn = 1; key = (1, 1, 2, "deep", "painted", g.step)
    g.did(g.step); out.asked.clear()
    g.reply(key, dict(did=True, on=1, act="click", say="Click the round one.")); g.reply(key, dict(then=dict(end="It is round now.")))
    check("an answer that he did it, a moment late, is about the next step, and its end about the one after", g.open and g.n == 2 and g.step and g.step.row["id"] == 1 and 3 in g.ahead and 2 not in g.ahead, (g.n, g.ahead))
    g, out = lesson(); says(g, dict(on=1, act="click", say="Click the round one.")); g.doubt = g.turn = 1; key = (1, 1, 2, "deep", "painted", g.step); g.did(g.step)
    g.reply(key, dict(on=2, act="type", text="Sprite2D", say="Type it in the square one.")); g.reply(key, dict(then=dict(on=3, act="click", say="Click Object.")))
    check("also when it does not say so: the step after it is not shown in its place", g.n == 2 and g.step and g.step.row["id"] == 2 and g.ahead[3].on == 3, (g.n, g.step and g.step.row, g.ahead))
    g, out = lesson(); says(g, dict(on=1, act="click", say="Click the round one.")); g.doubt = g.turn = 1; key = (1, 1, 2, "deep", "painted", g.step); g.did(g.step)
    g.reply(key, dict(on=1, act="click", say="Click the round one.")); g.reply(key, dict(then=dict(on=3, act="click", say="Click Object.")))
    check("one that repeats the step he has done meanwhile counts from there", g.n == 2 and g.step and g.step.row["id"] == 3, (g.n, g.step and g.step.row))
    long = "Click the plus at the top left of the Scene panel to open the list of nodes"
    check("a line that is cut does not end in the air", guide.line_of(long) == "Click the plus at the top left of the Scene panel.", guide.line_of(long))
    g, out = lesson(); says(g, dict(act="key", keys="Delete", warn="deletes", say="Press Delete while the Node under Main is selected in the list."))
    check("a warning about a key keeps its line", "Press Delete while" in out.said[-1], out.said)
    for goal, say, want in (("how do I get rid of the duplicates", "Go to Data, More Filters, Standard Filter, or press the button there.", True), ("where is the thing to add up numbers", "The add-up tool is the Select Function button beside the formula bar.", True),
                            ("so I have this table open and it is long, um, is there a way, how do I jump to row 90", "Click the Name Box, type A90 and press Enter.", True), ("okay the bar down there is gone, wheres the thing that brings it back", "Press Ctrl+J or click the button at the bottom.", True),
                            ("what are those letters on top called", "Those are the column letters. They name each cell.", False), ("how do I cook rice", "Two cups of water to one of rice, twelve minutes.", False), ("what does this menu do", "It opens the tab list.", False),
                            ("how do I change the size of the game window", "In Godot, open Project, then Project Settings, go to Display and then Window.", True), ("how do I open up a conversation", "Ask them about their day, then listen.", False)):
        check(f"told in words where to press: {goal}", guide.in_words(goal, say) == want)


def seen_first():
    """An end that only a list of controls told is looked at in the picture before he hears it."""
    g, out = lesson(); g.sees = lambda: True; g.sight.blind = False; pictures = []; g.ask = lambda what, picture=False, urgent=False: pictures.append((what, picture))
    g.n, g.past = 2, [guide.Step(dict(on=3, act="click", say="Click OK."))]
    controls, fast, image = ((0, 2, 1, kind, mode, None) for kind, mode in (("deep", "controls"), ("fast", "text"), ("deep", "image")))
    g.asked = image; g.reply(controls, dict(end="The duplicates are gone."))
    check("the picture is asked first", g.open and not out.said and pictures[-1][1] and "duplicates are gone" in pictures[-1][0], (out.said, pictures))
    g.reply(fast, dict(end="The duplicates are gone.")); check("the one without a picture cannot end it meanwhile", g.open and not out.said, out.said)
    ends = []; g.finish = lambda say, good: ends.append((say, good))
    g.reply(image, dict(end="That should be it. See whether they are gone.", unsure=True)); check("not certain is not good", ends == [("That should be it. See whether they are gone.", False)], ends)


def second_look():
    """An icon without words is looked at once more before he sees a pointer on it."""
    def start():
        g, out = lesson(); g.sees = lambda: True; asked = []; g.spare = Bag(ask=lambda make: asked.append(make)); g.busy = threading.RLock()
        return g, out, asked
    g, out, asked = start(); says(g, dict(on=1, act="click", say="Click the square."))
    check("not shown before the second look", g.step is None and not any(out.drawn) and len(asked) == 1, (out.drawn, len(asked)))
    g.reply(g.asked, dict(hint="It is the round one.", why="So.")); g.reply(g.asked, dict(over=True, who="deep")); out.asked.clear()
    check("the end of the answer is not the end of the guide meanwhile", g.open and g.proving and g.proving[0].hint == "It is the round one." and not out.said, (g.open, out.said))
    key, text, picture = asked[0](Bag(target=Bag(sees=True), briefed=1))
    check("it sees a cut-out with the frame, and the line", "Click the square." in text and '{"inside"' in text and cv2.imdecode(np.frombuffer(base64.b64decode(picture), np.uint8), 1).shape[1] < 1200, text)
    out.asked.clear(); g.hear(key, dict(inside="a ring", **{"is": "no"}))
    check("no: nothing is pointed at, and the brain hears what is there", g.step is None and not any(out.drawn) and "a ring" in out.asked[-1], (out.drawn, out.asked))
    says(g, dict(on=2, act="click", say="Click the square.")); g.hear(("proof", g.proving[0]), {"inside": "a square", "is": "yes"})
    check("the right one is then shown, and it is sure", g.step and g.step.row["id"] == 2 and out.said[-1] == "Click the square.", out.said)
    g, out, asked = start(); says(g, dict(on=1, act="click", say="Click the square.")); g.hear(("proof", g.proving[0]), {"inside": "a ring", "is": "no"})
    says(g, dict(on=1, act="click", say="Click the square.")); g.hear(("proof", g.proving[0]), {"inside": "a ring", "is": "no"})
    check("if it insists, he hears that it is not sure", g.step and out.said[-1].startswith("I'm not sure"), out.said)
    g, out, asked = start(); says(g, dict(on=1, act="click", say="Click the ring.")); g.watch(); check("while it is looked at, nothing", g.step is None)
    g.proving = (*g.proving[:3], g.proving[3] - 60); g.watch(); check("no answer: shown, and not sure", g.step and out.said[-1].startswith("I'm not sure"), out.said)
    g, out, asked = start(); says(g, dict(on=3, act="click", say="Open Object.")); check("what has its words is shown at once", g.step and not asked)
    row = lambda i, role, label, at: dict(id=i, role=role, label=label, value="", at=at, box=at, seen=True, enabled=True)
    g, out, asked = start(); g.sight.rows.update({7: row(7, "Text", "Scale X", (300, 100, 350, 112)), 8: row(8, "Text", "1.000", (380, 100, 410, 112))}); says(g, dict(on=7, act="type", text="2", say="Type 2 in Scale X."))
    check("what is typed goes into the box beside the name", g.step and g.step.row["id"] == 8, g.step and g.step.row)
    g, out, asked = start(); g.past = [guide.Step(dict(on=1, act="click", say="Click the ring."))]; g.past[0].row = g.sight.rows[1]; g.n, g.ahead = 2, {2: guide.Step(dict(on=1, act="click", say="Click Create in the box that opens."))}; g.ahead[2].name = guide.wording(g.sight.rows[1]); g.since = time.perf_counter(); g.arrive(time.perf_counter())
    check("a number made up for what is not there yet is not used", g.step is None and not g.proving and 2 not in g.ahead, (g.step, g.proving, g.ahead))


def circles():
    """The same button again and again is no way."""
    g, out = lesson()
    for n in range(4):
        says(g, dict(on=3, act="click", say="Open Object.")); g.step and g.did(g.step)
        if n == 1: check("the brain is told that this was the same one twice", "second time" in g.what and "another way" in g.what, g.what)
    check("after the fourth time it stops and says so", not g.open and "going in circles" in out.said[-1], out.said)


def same_number():
    """LibreOffice gives none of its controls a number of its own."""
    import page
    P, known = page, page.Known()
    class El:
        def __init__(self, name): self.name = name
        CachedControlType, CachedIsEnabled, CachedAutomationId, CurrentFrameworkId = 50000, True, "", ""
        CachedName = property(lambda self: self.name); CachedBoundingRectangle = Bag(left=0, top=0, right=9, bottom=9)
        def GetCachedPropertyValue(self, p): return () if p == P.RUNTIME else None
    class Found(list):
        Length = property(len); GetElement = list.__getitem__
    first = [r["id"] for r in P.rows_of(Found(map(El, ("Chart", "Border Style", "More", "More"))), known, False)]
    again = [r["id"] for r in P.rows_of(Found(map(El, ("New one", "Chart", "Border Style", "More", "More"))), known, False)]
    check("each control has a number of its own, and keeps it", len(set(first)) == 4 and again[1:] == first, (first, again))


def menus():
    """VS Code: of an open menu only the first entry is told as in view."""
    import page
    class El:
        def __init__(self, name, kind, at, up=None, off=False): self.name, self.CurrentControlType, self.at, self.up, self.off = name, kind, at, up, off
        CachedControlType = property(lambda s: s.CurrentControlType); CachedIsEnabled, CachedAutomationId = True, ""; CachedName = property(lambda s: s.name)
        CachedBoundingRectangle = property(lambda s: Bag(left=s.at[0], top=s.at[1], right=s.at[2], bottom=s.at[3])); GetRuntimeId = lambda s: (id(s),)
        def GetCachedPropertyValue(s, p): return (id(s),) if p == page.RUNTIME else None
        def FindAllBuildCache(s, *a): return Found([e for e in every if e.up is s and e.off])
    class Found(list):
        Length = property(len); GetElement = list.__getitem__
    bar = El("", 50010, (0, 0, 400, 35)); view = El("View", 50011, (170, 0, 220, 35), bar); menu = El("View", 50009, (180, 34, 467, 450), view)
    every = [view, El("Command Palette", 50011, (180, 34, 467, 58), menu), El("Word Wrap", 50002, (180, 425, 467, 449), menu, True), El("Below the window", 50011, (180, 900, 467, 924), menu, True), El("Not in the column", 50011, (500, 60, 700, 84), menu, True)]
    was, page.client, page.u = (page.client, page.u), lambda: Bag(ControlViewWalker=Bag(GetParentElement=lambda e: e.up), CreatePropertyCondition=lambda *a: 0, CreateOrCondition=lambda *a: 0, CreateAndCondition=lambda *a: 0, wanted=0), Bag(GetWindowRect=lambda h, r: setattr(r._obj, "bottom", 750))
    try:
        known = page.Known(); rows = page.hanging(page.rows_of(Found(every[:2]), known, True), known, 1)
    finally: page.client, page.u = was
    check("the entries below the first one are there, and nothing that cannot be seen", [r["label"] for r in rows] == ["View", "Command Palette", "Word Wrap"], [r["label"] for r in rows])


def hands():
    """His click, told by where the mouse is."""
    def click(g, at, wait=1.0, slow=False):
        native.under_mouse, native.since = lambda hwnd: at, lambda key, who, ask=None: 1 if key == 1 else 0
        g.watch_painted(g.step, time.perf_counter())
        native.since = lambda key, who, ask=None: 0
        if slow:                                # the menu that it opened lies over it, and a look is due before the click has been thought about
            keep = g.sight.rows.pop(1); g.looked -= 5; g.watch_painted(g.step, time.perf_counter() + .1); g.sight.rows[1] = keep
        g.step and g.watch_painted(g.step, time.perf_counter() + wait)
    was = native.since, native.under_mouse
    try:
        g, out = lesson(); says(g, dict(on=1, act="click", say="Click the round one.")); out.asked.clear()
        native.since = lambda key, who, ask=None: 0
        g.watch_painted(g.step, time.perf_counter() + .8)
        check("it waits while he does nothing", g.n == 1 and g.step and not out.asked, (g.n, out.asked))
        click(g, (40, 40))
        check("a click on it is the step done", g.n == 2 and [p.say for p in g.past] == ["Click the round one."], (g.n, out.asked))
        g, out = lesson(); says(g, dict(on=1, act="click", say="Click the round one.")); out.asked.clear(); click(g, (40, 40), slow=True)
        check("also when what it opened lies over it", g.n == 2 and not out.asked, (g.n, out.asked))
        g, out = lesson(); says(g, dict(on=1, act="click", say="Click the round one.")); out.asked.clear(); g.mind = Bag(busy=True, waiting=None); g.sight.rows.pop(1)
        for n in range(5): g.watch_painted(g.step, time.perf_counter() + 2 + n)
        check("a question on its way is not thrown away by the next look", g.turn == 0 and not out.asked, (g.turn, out.asked))
        g.mind = None
        g, out = lesson(); says(g, dict(on=1, act="click", say="Click the round one.")); out.asked.clear(); click(g, (40, 120))
        check("a click on another one is a wrong turn: the brain is told, and owes him a line", g.n == 1 and g.tells and out.asked and "something else" in out.asked[-1], (g.n, g.tells, out.asked))
        says(g, dict(on=1, act="click", say="Click the round one.", tell="That was the square one."))
        check("and he hears it", "That was the square one." in " ".join(out.said), out.said)
    finally:
        native.since, native.under_mouse = was


def slowly():
    """It does the step itself, once, after he has heard it."""
    g, out = lesson(slow=True); says(g, dict(on=3, act="click", say="Open Object."))
    g.watch(); check("not before he has heard where", not out.done, out.done)
    g.step.shown -= 5; g.watch(); [t.join(2) for t in threading.enumerate() if t is not threading.current_thread() and "hand" in t.name]
    check("then it does it", out.done == ['Click Object'] or len(out.done) == 1, out.done)
    g.watch(); g.watch(); check("once", len(out.done) == 1, out.done)
    steps = []
    window = Bag(at=dict(window_id=1), sees=False, rows=g.sight.rows, look=lambda: window)
    g.host.terppilot = Bag(act=lambda step, window: steps.append(step)); g.step.warn = "deletes"; g.lending = g.step
    check("through the lead's own hands, and what can lose something is asked", g.press(window) and steps and steps[0]["do"] == "click" and steps[0].get("careful"), steps)


def over_it():
    """Godot opens each menu and each dialog as a window of its own. Menus never come to the front and belong to no window; a hint looks the same, but lets clicks through."""
    import popup
    base, over, tops = 11, 22, [22]
    def rect(h, p): p._obj.left, p._obj.top, p._obj.right, p._obj.bottom = 140, 140, 340, 290
    was, popup.family, before = (guide.u, popup.family), lambda hwnd: tops, native.send
    guide.u = Bag(GetWindowRect=rect, GetWindowLongW=lambda h, n: 0x08000000, IsWindow=lambda h: True, GetWindow=lambda h, n: 0, GetAsyncKeyState=lambda k: 0)
    native.send = lambda h, m, a=0, b=0: 1
    check("a menu that is a window of its own is seen", guide.lies_over(base, base) == over, (base, over, guide.lies_over(base, base)))
    native.send = lambda h, m, a=0, b=0: -1
    check("a hint under the mouse is not", guide.lies_over(base, base) == base)
    native.send = lambda h, m, a=0, b=0: 1
    g, out = lesson(); eye = g.sight; g.base = base; eye.at["window_id"] = base; g.host.desktop.front = base; g.host.terppilot = None
    entered = []
    def enter(hwnd, app="", base=None):
        entered.append(hwnd); g.base = base or hwnd
        g.sight = Bag(**{**vars(eye), "at": dict(window_id=hwnd), "app": app}); g.sight.steady = g.sight.paint = lambda: g.sight
    g.enter = enter; eye.app = "godot.exe"
    says(g, {"on": 1, "act": "click", "say": "Open the round menu."}); says(g, {"then": {"on": "Object", "act": "click", "say": "Pick Object."}})
    g.step.pressed, g.step.hit = time.perf_counter(), "hit"
    g.watch()
    check("it goes on in the menu that he has opened", entered == [over] and len(g.past) == 1, (entered, g.past))
    check("and what was foreseen in there is shown at once", g.step and g.step.say == "Pick Object.", (g.step, out.asked))
    tops.clear(); g.step.pressed, g.step.hit = time.perf_counter(), "hit"; g.watch()
    check("once he picked from it, it goes on in the window behind", entered[1:] == [base] and len(g.past) == 2, (entered, g.past))
    (guide.u, popup.family), native.send = was, before


def not_the_end():
    g, out = lesson()
    says(g, {"end": "You're on the Modifiers tab now. Click Add Modifier to continue."})
    check("a last line with something still to press is not the end", g.open and out.asked and "still something to press" in out.asked[-1], out.asked)
    says(g, {"end": "You're on the Modifiers tab now. Click Add Modifier to continue."}); check("it is asked once", not g.open)
    g, out = lesson(); says(g, {"end": "Done. Check that it opens."}); check("what he can check is no step", not g.open, out.asked)
    g, out = lesson(); g.asked = (g.turn, g.n, 1, "deep", "image", None); g.hear(g.asked, {"at": [580, .19, .64, .1], "act": "click", "say": "Click Text size."})
    check("a place in mixed measures is asked for again", g.step is None and out.asked and "is none" in out.asked[-1], (g.step, out.asked))
    g.asked = (g.turn, g.n, 2, "deep", "image", None); g.hear(g.asked, {"at": [580, .19, .64, .1], "act": "click", "say": "Click Text size."})
    check("and after that it is only said", g.step and not g.step.at and out.drawn[-1:] in ([], [None]), (g.step and g.step.at, out.drawn))


if __name__ == "__main__":
    for part in (over_it, not_the_end, routes, places, asked_about, pictures, names, endings, seen_first, second_look, circles, same_number, menus, hands, slowly):
        part()
    print(f"{len(bad)} failed" if bad else "all good"); sys.exit(bool(bad))
