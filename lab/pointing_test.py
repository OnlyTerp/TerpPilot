"""Somebody lost in a big program: what brings up the guide, what it may point at in a window that paints itself, how it notices what he did, and doing it slowly.

    python lab/pointing_test.py            no window, no model: the brain's lines are written here, the picture of the window is made here

The guide on real windows is in guide_test.py.
"""
from here import LAB, ROOT
import sys, threading, time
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
            ("How do I sort these by size?", dict(goal="sort these by size")), ("Do it for me, slowly, sort this by price.", dict(goal="sort this by price", slow=True)),
            ("Slowly add a new folder here for me, please.", dict(goal="add a new folder here", slow=True)), ("Turn on the ruler, step by step so I can follow.", dict(goal="turn on the ruler", slow=True)),
            ("What does this button do?", dict(what=True)), ("What's that little icon for?", dict(what=True)), ("I'm lost, what now?", dict(lost=True)), ("I am totally stuck, help me.", dict(lost=True))):
        check(text, says(text) == dict(do="guide", **want), says(text))
    for text in ("What is this?", "What does this mean for the economy?", "How do I cook this?", "How do I fix this?", "Scroll down slowly.", "Turn the volume down slowly.", "I'm lost in thought about dinner.", "What do I do about this tax letter?", "How do I sort these in Excel?"):
        check(f"not for the guide: {text}", says(text) is None, says(text))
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
    g.asked = (0, 1, 1, "deep", "painted", None)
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
    g, out = lesson(); says(g, dict(on=77, act="click", say="Click the bevel tool."))
    check("a number that is not there is not pointed at", g.step is None and not any(out.drawn) and not out.said, (out.drawn, out.said))
    g, out = lesson(); says(g, dict(on=1, act="click", say="Click the round one.", unsure=True))
    check("where it is not certain it says so", out.said and out.said[-1].startswith("I'm not sure"), out.said)


def hands():
    """His click, told by where the mouse is."""
    def click(g, at, wait=1.0):
        native.under_mouse, native.since = lambda hwnd: at, lambda key, who, ask=None: 1 if key == 1 else 0
        g.watch_painted(g.step, time.perf_counter())
        native.since = lambda key, who, ask=None: 0
        g.step and g.watch_painted(g.step, time.perf_counter() + wait)
    was = native.since, native.under_mouse
    try:
        g, out = lesson(); says(g, dict(on=1, act="click", say="Click the round one.")); out.asked.clear()
        native.since = lambda key, who, ask=None: 0
        g.watch_painted(g.step, time.perf_counter() + .8)
        check("it waits while he does nothing", g.n == 1 and g.step and not out.asked, (g.n, out.asked))
        click(g, (40, 40))
        check("a click on it is the step done", g.n == 2 and [p.say for p in g.past] == ["Click the round one."], (g.n, out.asked))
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


if __name__ == "__main__":
    for part in (routes, places, hands, slowly):
        part()
    print(f"{len(bad)} failed" if bad else "all good"); sys.exit(bool(bad))
