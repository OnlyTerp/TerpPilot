"""Where the marks on a page end up: what the guide shows for a step, at the edge of the screen too. No window, no model.

    python lab/marks_test.py
"""
import math, sys, threading, time, types
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import draw, scene
bad = []


def check(name, ok, more=""):
    print(("ok    " if ok else "FAIL  ") + name + (f"   {more}" if not ok else "")); ok or bad.append(name)


def step(box, *also, k=1.0, on="#it", **more):
    """The ring, arrow and number of one step, by kind, on a screen of 1920 x 1080 at this scale."""
    shapes = [*also, dict(k="ring", on=on), dict(k="point", on=on, text="Click it", **more), dict(k="badge", on=on, n=2)]
    return {g["k"]: g for g in scene.Scene({"screen": (0, 0, 1920 * k, 1080 * k)}, k).place(shapes, find=lambda _: [tuple(v * k for v in box)])}


def ends(group): return [tuple(line[-2:]) for p in group["parts"] if p["k"] == "ink" for line in p["p"]] + [tuple(line[:2]) for p in group["parts"] if p["k"] == "ink" for line in p["p"]]


for k in (1.0, 1.5):
    for name, box in (("in the middle", (900, 500, 1000, 540)), ("top right", (1810, 4, 1912, 44)), ("bottom left", (6, 1036, 90, 1074))):
        m = step(box, k=k); x0, y0, x1, y1 = m["ring"]["box"]
        check(f"{name}, {k:.0%}: the ring is all on the screen", x0 >= 0 and y0 >= 0 and x1 <= 1920 * k and y1 <= 1080 * k, m["ring"]["box"])
        check(f"{name}, {k:.0%}: and around it", x0 <= box[0] * k and y0 <= box[1] * k and x1 >= box[2] * k and y1 >= box[3] * k, m["ring"]["box"])
m = step((900, 500, 1000, 540)); x0, y0, x1, y1 = m["ring"]["box"]
check("the arrow ends at the ring, not inside it", not any(x0 + 2 < x < x1 - 2 and y0 + 2 < y < y1 - 2 for x, y in ends(m["point"])), (m["ring"]["box"], ends(m["point"])))
alone = scene.Scene({"screen": (0, 0, 1920, 1080)}).place([dict(k="point", on="#it")], find=lambda _: [(900, 500, 1000, 540)])[0]
check("without a ring it goes right up to it", min(min(abs(x - 900), abs(x - 1000)) for x, y in ends(alone)) < 12, ends(alone))
check("lit up and ringed: one frame, not two", step((900, 500, 1000, 540), dict(k="spot", on="#it"))["spot"]["parts"][0].get("bare") is True)
lit = scene.Scene({"screen": (0, 0, 1920, 1080)}).place([dict(k="spot", on="#it")], find=lambda _: [(900, 500, 1000, 540)])[0]
check("lit up alone: it has its frame", not lit["parts"][0].get("bare"))
for way, sign in (("down", 1), ("up", -1)):
    p = scene.Scene({"screen": (0, 0, 1920, 1080)}).place([dict(k="point", on=[500, 500], way=way, text="scroll " + way)])[0]
    line = max((l for q in p["parts"] if q["k"] == "ink" for l in q["p"]), key=lambda l: math.dist(l[:2], l[-2:])); dx, dy = line[-2] - line[0], line[-1] - line[1]
    check(f"scroll {way}: the arrow goes {way}", dy * sign > 60 and abs(dx) < 12, (dx, dy))
away = scene.Scene({"screen": (0, 0, 1920, 1080)}).place([dict(k="ring", on="#it")], find=lambda _: [(900, 1500, 1000, 1540)])[0]["box"]
check("what is still out of sight keeps a whole ring", away[1] < 1500 and away[3] > 1540, away)
# the way the app does it: one mark after the other, and each again when the page has moved
draw.frame = lambda hwnd: (0, 0, 1920, 1080)
host = types.SimpleNamespace(screens=lambda: [dict(id=0, x=0, y=0, w=1920, h=1080, scale=1.0)], shell=lambda *a, **k: None, push=lambda **k: None, log=lambda *a, **k: None)
pen = draw.Draw(host); pen.screen, pen.follow = lambda window: host.screens()[0], lambda: None
window = types.SimpleNamespace(at=dict(window_id=1), body=None, rows={7: dict(id=7, label="Save", role="Button", frame=dict(x=900, y=500, w=100, h=40))})
step_ = [dict(k=k, on=7, **{"in": "window"}) for k in ("spot", "ring", "point")]
pen.show(step_, window); made = lambda: {m["k"]: m for m in pen.made}
for when in ("in the app", "in the app, after the page moved"):
    m = made(); x0, y0, x1, y1 = scene.box_of_all(m["ring"]["parts"]); tips = ends(m["point"])
    check(f"{when}: the arrow ends at the ring", not any(x0 + 2 < x < x1 - 2 and y0 + 2 < y < y1 - 2 for x, y in tips), ((x0, y0, x1, y1), tips))
    check(f"{when}: one frame, not two", m["spot"]["parts"][0].get("bare") is True, m["spot"]["parts"])
    for one in list(pen.made): pen.redo(one, [(700, 300, 800, 340)])
check("and it did move", scene.box_of_all(made()["ring"]["parts"])[0] < 700)
# a colour that there is none of
def recoloured(tone):
    try: pen.serve(dict(do="draw", tone=tone), window)
    except draw.pc.Trouble as e: return str(e)
colours = lambda: [(m["raw"].get("tone"), [q.get("c") for q in m["parts"]]) for m in pen.made]
was = colours(); got = recoloured("brown"); check("a colour it does not have: said, and the drawing keeps the one it has", got == "I do not have that colour" and colours() == was, (got, colours()))
got = recoloured("green"); check("one that it has is used", got is None and all(t == "lime" for t, _ in colours()), (got, colours()))


# ---- ticking a box is a press, never a drawing over it
N = types.SimpleNamespace
box = lambda i, role, label, at=(10, 10, 30, 30), **more: dict(id=i, role=role, label=label, at=at, web=True, el=N(CurrentBoundingRectangle=N(left=at[0], top=at[1], right=at[2], bottom=at[3])), **more)
def desk(goal=""): d = object.__new__(draw.Draw); d.made, d.drawn_at, d.lesson, d.art, d.sheet, d.script, d.shown, d.host = [], 0, None, None, None, None, [], N(goal=goal); d.show = lambda shapes, *a, **k: (d.shown.append(shapes) or [1], []); d.screen = d.place = lambda *a: dict(id=0); return d
gift, milk = box(5, "CheckBox", "Gift wrap", selected=False), box(6, "Text", "Buy milk")
form = N(url="https://shop.example/", at=dict(window_id=1), body=[gift, milk, box(7, "Button", "Dark mode", selected=False), box(8, "Button", "Print")], doc=None); form.rows = {r["id"]: r for r in form.body if r["role"] != "Text"}
got = [desk().quick(t, form) for t in ("tick gift wrap", "tick buy milk", "please tick gift wrap", "can you tick dark mode")]; check("to tick something is no drawing at once", got == [None] * 4, got)
check("a circle still is", desk().quick("circle buy milk", form) == dict(do="draw", shapes=[dict(k="ring", on="Buy milk")]))
def ticked(goal, on, k="tick", **more):
    d = desk(goal)
    try: d.serve(dict(do="draw", shapes=[dict(k=k, on=on)], **more), form)
    except draw.pc.Trouble as e: return len(d.shown), str(e)
    return len(d.shown), ""
got = [ticked("tick gift wrap", on) for on in (5, "5", "Gift wrap")] + [ticked("turn dark mode on", 7)]; check("a tick over a box is refused, and the box is to be clicked", all(not n and "Click it" in why for n, why in got), got)
got = [ticked("draw a tick on gift wrap", 5), ticked("zeichne einen Haken auf gift wrap", 5, drawn=True), ticked("tick buy milk", "Buy milk"), ticked("put a check mark on print", 8), ticked("circle gift wrap", 5, "ring")]; check("a tick is drawn when he asks for a drawing, or where nothing can be ticked", got == [(1, "")] * 5, got)

# ---- "circle 12"
d, button, text, year = desk(), box(12, "Button", "Delete account", (500, 500, 600, 530)), box(40, "Text", "12", (100, 100, 120, 120)), box(41, "Text", "2012", (100, 60, 140, 80))
page, bare = N(at=dict(window_id=1), rows={12: button}, body=[button, year, text], doc=None), N(at=dict(window_id=1), rows={12: button}, body=[button], doc=None)
check("circle 12: the 12 on the page, not control 12", d.locate(page, d.quick("circle 12", page)["shapes"][0]["on"]).first == [(100, 100, 120, 120)])
check("control 12 by its number, also when that comes as words", d.locate(page, 12).first == d.locate(bare, "12").first == [(500, 500, 600, 530)])

# ---- he moves the window, or clears the screen, while it explains
screen = dict(id=0, x=0, y=0, w=1920, h=1080, scale=1.0, main=True); d.map, pens, where, away, was = [screen], {}, [(100, 100, 1100, 900)], [0], draw.u; draw.frame = lambda hwnd: where[0]
draw.u = N(IsIconic=lambda hwnd: away[0], **{n: getattr(was, n) for n in ("IsWindowVisible", "WindowFromPoint", "GetAncestor")})
ring = lambda: d.mark({"k": "ring", "in": "window", "on": [500, 400, 80, 40]}, bare, screen, pens, [], [], dict(window=(1000, 800)))[0][0]["box"]
a = ring(); where[0] = (800, 100, 1800, 900); b = ring(); check("he moved the window in the middle: the next mark goes with it", 690 < b[0] - a[0] < 710 and abs(b[1] - a[1]) < 10, (a, b))
where[0], away[0] = (-32000, -32000, -31840, -31972), 1; e = ring(); draw.u = was; check("minimised for a moment: the mark keeps its size and place", abs(e[0] - b[0]) < 10 and abs(e[2] - b[2]) < 10, (b, e))
def lesson(clear):
    """Two marks. He clears the screen, or only asks for something else, while one of them is being looked for."""
    d, l, n, follows = object.__new__(draw.Draw), object.__new__(draw.Lesson), [0], []; draw.frame = lambda hwnd: (100, 100, 1100, 900)
    d.map, d.lock, d.made, d.bends, d.seq, d.n, d.batch, d.acks, d.up, d.making, d.sheet, d.art, d.went, d.drawn_at, d.follower, d.closed = [screen], threading.RLock(), [], [], 0, 0, 1, {}, False, 0, None, None, None, 0, None, True
    d.host = N(push=lambda **k: None, shell=lambda *a, **k: None, screens=lambda: [dict(screen)], brain=lambda name: N(drop=lambda: None))
    l.draw, l.host, l.window, l.near, l.at, l.pens, l.seen, l.looking, l.up, l.batch, l.over, l.free, l.ended, l.began, l.first, l.board, l.ink = d, d.host, bare, screen, screen, {}, (1000, 800), None, False, 1, threading.Event(), False, False, 0, 1, (0, 0, 1, 1), N(at={})
    def slow(window, on):
        n[0] += 1
        if clear or n[0] == 2: time.sleep(.3)
        return draw.Glue(1, [(300, 300, 400, 330)])
    d.lesson, d.locate, d.stick, d.follow = l, slow, lambda *a: None, lambda: follows.append(1)
    t = threading.Thread(target=l.sketch, args=([dict(k="ring", on="Total"), dict(k="ring", on="Tax")],)); t.start(); time.sleep(.1); d.clear() if clear else l.stop(); t.join()
    return [m["raw"]["on"] for m in d.made], len(follows)
got = lesson(True); check("cleared while a mark is being looked for: nothing comes back", got[0] == [], got)
got = lesson(False); check("only stopped: what is there stays, and is still followed", got == (["Total"], 1), got)
# ---- a whole lesson, from what the model writes to its end
def told(*pieces, error=None):
    """How a lesson ends whose model writes this and then breaks off, or not: is it over, and what was said and drawn."""
    def ask(text, on, picture=None):
        for p in pieces: on(p)
        if error: raise error
    said, d = [], object.__new__(draw.Draw)
    d.map, d.lock, d.made, d.bends, d.seq, d.n, d.batch, d.acks, d.up, d.making, d.sheet, d.art, d.went, d.drawn_at, d.follower, d.closed = [screen], threading.RLock(), [], [], 0, 0, 1, {}, False, 0, None, None, None, 0, None, False
    d.host = N(push=lambda **k: d.clicked(dict(t="draw done", seq=k["seq"], n=1)) if k.get("op") == "add" else None, shell=lambda *a, **k: None, screens=lambda: [dict(screen)], brain=lambda name: N(ask=ask, drop=int, close=int, warm=int),
               log=lambda *a, **k: None, know=lambda *a: None, say=lambda text, **k: said.append(text))
    d.lesson = draw.Lesson(d, "candles", None, screen, title="Candles"); d.lesson.start(); over = d.lesson.over.wait(6); d.lesson.over.set()
    return over, said, [m["name"] for m in d.made if m["name"] not in ("board", "title")]
box_ = '"draw":[{"k":"box","id":"%s","x":100,"y":100}'
got = told('{"say":"Wax melts.",' + box_ % "a" + ']}\n{"say":"Then it burns.",' + box_ % "b", error=RuntimeError("connection lost")); check("a model that breaks off in the middle of a line: the lesson still ends", got == (True, ["Wax melts.", "Then it burns."], ["a", "b"]), got)
got = told('{"say":"It\\\'s wax, \\$5 a \\"piece\\" \\u00e0 la carte.",' + box_ % "a" + ']}\n{"say":"It burns.",' + box_ % "b" + "]}\n"); check("a backslash too many in what is said does not end the lesson", got == (True, ['It\'s wax, $5 a "piece" à la carte.', "It burns."], ["a", "b"]), got)
print(f"{len(bad)} wrong"); sys.exit(bool(bad))
