"""The pictures of lessons, without a window: thirty explanations read as a model writes them, laid out, and looked over for anything
that touches, sticks out or is too small to read from the sofa.

    python lab/easel_test.py            all of it
    python lab/easel_test.py heart      what is wrong with one of them
"""
import math
import os
import random
import sys
import unittest

sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"), os.path.dirname(os.path.abspath(__file__))]
import easel                                                            # noqa: E402
import scene                                                            # noqa: E402
from drawings import ASKED                                              # noqa: E402

SCREENS = dict(hd=(1920, 1080, 1), hd200=(1920, 1080, 2), uhd=(3840, 2160, 1.5), tall=(1080, 1920, 1), small=(1366, 768, 1), beside=(1920, 1080, 1, True), beside150=(2560, 1440, 1.5, True))


def board(w, h, s, window=None):
    """The room for a picture, as Lesson in draw.py cuts it out of a screen. window: the narrow board beside what he is looking at."""
    from ink_test import Lesson
    from types import SimpleNamespace as N
    at = dict(id=0, x=0, y=0, w=w, h=h, scale=s)
    one = Lesson(N(batch=1, host=N(log=print), screen=lambda window: at), "x", window, at, title="x")
    return one.easel


def said(name):
    beats = ASKED[name][2]
    head = {k: v for k, v in beats[0].items() if k not in ("draw", "say")}
    return head, [s for b in beats for s in b["draw"]]


def wrong(pieces, e):
    """What a careful eye would not like: [(what, words, box)]."""
    out, texts, u = [], [(p, scene.box_of(p)) for g in pieces for p in g["parts"] if p["k"] == "text" and p["f"] != "chess"], e.u
    x0, y0, x1, y1 = e.box[0], e.box[1], e.box[0] + e.box[2], e.box[1] + e.box[3]
    # Letters are lower than the line they are given: a box without the room for accents above and tails below.
    core = lambda p, b: (b[0], p["y"] - .72 * p["s"], b[2], p["y"] + .12 * p["s"])
    for i, (p, b) in enumerate(texts):
        c = core(p, b)
        if b[0] < x0 - .5 * u or b[2] > x1 + .5 * u or c[1] < y0 - .6 * u or c[3] > y1 + .4 * u:
            out.append(("over the edge", p["v"], b))
        if p["s"] < .55 * u:
            out.append(("too small", p["v"], round(p["s"] / u, 2)))
        for q, d in texts[i + 1:]:
            if scene.overlap(c, core(q, d)) > 0:
                out.append(("words on words", p["v"] + " / " + q["v"], b))
    covers = [scene.box_of(p) for g in pieces for p in g["parts"] if p["k"] == "fill" and p["c"] == "ink"]
    for g in pieces:
        for p in g["parts"]:
            if p["k"] != "ink" or p.get("a"):
                continue
            pts = [(q[i], q[i + 1]) for q in p["p"] for i in range(0, len(q), 2)]
            for t, b in texts:
                if t.get("rim") and p["c"] != "lime":         # a word with a dark rim may stand on a coast
                    continue
                c = core(t, b)
                mine = any(t is r for r in g["parts"])
                inside = [v for v in pts if c[0] < v[0] < c[2] and c[1] < v[1] < c[3]]
                if inside and not any(c[0] >= k[0] and c[2] <= k[2] and c[1] >= k[1] - 2 and c[3] <= k[3] + 2 for k in covers):
                    out.append(("a line through words", t["v"], (g["key"], mine)))
    return out


def texts(pieces):
    return " ".join(p["v"] for g in pieces for p in g["parts"] if p["k"] == "text")


class EaselTests(unittest.TestCase):
    def test_chart_numbers(self):
        e = board(*SCREENS["hd"])
        for value, unit, expected in ((1234.5, "$", "$1,234"), (999999.6, "$", "$1,000,000"),
                                      (2.5e9, "", "2.5B"), (1e12, "kWh", "1T kWh"), (-250, "$", "-$250"),
                                      (1234, "", "1,234"), (-3, "°", "-3°")):
            with self.subTest(value=value, unit=unit):
                e.head = dict(unit=unit)
                self.assertEqual(e.number(value), expected)

    def test_chart_rounds_before_choosing_suffix(self):
        e = board(*SCREENS["hd"])
        e.head = {}
        self.assertEqual(e.number(1.25e6), "1.25M")
        self.assertEqual(e.number(999999999), "1B")
        self.assertEqual(e.number(999999999999), "1T")

    def test_chart_small_numbers(self):
        e = board(*SCREENS["hd"])
        e.head = dict(unit="%")
        self.assertEqual(e.number(.5), "0.5%")
        e.head = {}
        self.assertEqual(e.number(.0001), "0.0001")

    def test_chart_rounds_hundreds_but_keeps_tenths(self):
        e = board(*SCREENS["hd"])
        e.head = dict(unit="$")
        self.assertEqual(e.number(456.25), "$456")
        self.assertEqual(e.number(99.5), "$99.5")

    def test_budget_chart_has_no_exponents(self):
        e = board(*SCREENS["hd"])
        data = dict(Rent=1234.5, Food=456.25, Fun=99.5)
        labels = texts(e.lay(dict(form="chart", unit="$"), [dict(k="bars", data=data)]))
        self.assertNotIn("e+", labels)
        for label in ("$1,234", "$456", "$99.5"):
            self.assertIn(label, labels.split())

    def test_chart_puts_minus_before_currency(self):
        e = board(*SCREENS["hd"])
        data = dict(Loss=-250, Gain=300)
        labels = texts(e.lay(dict(form="chart", unit="$"), [dict(k="bars", data=data)]))
        self.assertNotIn("e+", labels)
        self.assertIn("-$250", labels.split())

    def test_nothing_touches(self):
        bad = []
        for size, screen in SCREENS.items():
            e = board(*screen)
            for name in ASKED:
                bad += [(size, name, *v) for v in wrong(e.arrange(*said(name)), e)]      # arrange: here nothing may be mended
        self.assertEqual(bad, [], f"{len(bad)} faults")

    def test_the_eye_sees_faults(self):
        e = board(*SCREENS["hd"])
        x, y = e.box[0] + 9 * e.u, e.box[1] + 9 * e.u
        e.lay({}, [])
        word = lambda text, dx, dy, size=1: dict(key=text, n=0, parts=e.write(x + dx * e.u, y + dy * e.u, [text], size * e.u))
        self.assertEqual(wrong([word("one", 0, 0), word("two", 0, 3)], e), [])
        self.assertEqual([v[0] for v in wrong([word("one", 0, 0), word("two", .5, .2)], e)], ["words on words"])
        self.assertEqual([v[0] for v in wrong([word("one", -10, 0)], e)], ["over the edge"])
        self.assertEqual([v[0] for v in wrong([word("one", 0, 0, .4)], e)], ["too small"])
        line = dict(key="l", n=1, parts=[e.ink([[(x - 90, y), (x + 90, y)]])])
        self.assertEqual([v[0] for v in wrong([word("one", 0, 0), line], e)], ["a line through words"])

    def test_every_word_is_written(self):
        """Nothing a model says is dropped or cut off, however long it is."""
        e = board(*SCREENS["hd"])
        for name in ASKED:
            head, shapes = said(name)
            got = texts(e.lay(head, shapes)).split()
            for s in shapes:
                for word in f"{s.get('text') or ''} {s.get('sub') or ''}".split():
                    self.assertIn(word, got, name)
        long = "a surprisingly long description of what this thing does all day"
        for form in ("scene", "row", "cycle", "hub", "tree", "talk", "timeline", "layers"):
            pieces = e.lay(dict(form=form), [dict(k="thing", id=str(i), look=look, text=long, sub=long, under=None if not i else "0", date=str(1950 + i)) for i, look in enumerate(("sun", None, "house", "cloud"))])
            self.assertEqual(texts(pieces).split().count("surprisingly"), 8, form)
            self.assertEqual([v for v in wrong(pieces, e) if v[0] in ("words on words", "over the edge")], [], form)

    def test_arrows_end_at_their_things(self):
        e = board(*SCREENS["hd"])
        for name in ("sky", "heatpump", "photosynthesis"):
            head, shapes = said(name)
            e.lay(head, shapes)
            for s, line, *_ in e.joined:
                for end, p in (("from", line[0]), ("to", line[-1])):
                    rects = e.named(s[end])["at_"]["rects"]
                    away = min(math.hypot(max(r[0] - p[0], 0, p[0] - r[2]), max(r[1] - p[1], 0, p[1] - r[3])) for r in rects)
                    self.assertGreater(away, 0, (name, s))
                    self.assertLess(away, 1.2 * e.u, (name, s))

    def test_a_small_models_slips(self):
        e = board(*SCREENS["hd"])
        lay = lambda *shapes, **head: e.lay(head, list(shapes))
        # the same thing twice, an arrow to something nobody drew, a kind that is a thing, and a form by another name
        got = lay(dict(k="thing", id="pc", look="laptop", text="Laptop"), dict(k="thing", id="pc", look="laptop", text="Again"), {"k": "thick_arrow", "from": "pc", "to": "sky"}, dict(k="sun", text="Sun"), form="flowchart")
        self.assertEqual(sorted(texts(got).split()), ["Laptop", "Sky", "Sun"])
        self.assertEqual(e.form, "row")
        # parts that are only named in their words
        got = lay(dict(k="thing", id="c", look="cell"), dict(k="part", id="n", text="Nucleus"), {"k": "arrow", "from": "n", "to": "c"}, form="parts")
        self.assertEqual([g["k"] for g in got], ["thing", "label"])
        self.assertTrue(any(p["k"] == "ink" and p["c"] == "grey" for p in got[1]["parts"]), "no line to the nucleus")
        # shapes with places of their own, as other prompts ask for them
        got = lay(dict(k="box", id="a", x=80, y=140, w=300, h=150, text="Ocean"), dict(k="ellipse", id="b", x=620, y=140, w=290, h=150, text="Cloud"), {"k": "arrow", "from": "a", "to": "b"}, dict(k="free", points=[[120, 420], [140, 370]]))
        self.assertEqual(texts(got), "Ocean Cloud")
        self.assertEqual(len(got), 3)
        # a form given as one shape
        got = lay(dict(k="timeline", items=[dict(date="1957", text="Sputnik"), dict(date="1969", text="Moon")]))
        self.assertEqual(e.form, "timeline")
        self.assertIn("Sputnik", texts(got))

    def test_slips_that_a_4b_model_really_made(self):
        e = board(*SCREENS["hd"])
        lay = lambda *shapes, **head: e.lay(head, list(shapes))
        # no form at all, and the room as a shape
        got = lay(dict(k="room", size=[5, 4]), dict(k="thing", look="window", wall="top"), dict(k="door", wall="bottom"), dict(k="thing", look="sofa", at="left"), dict(k="thing", look="rug", at="middle"), dict(note=dict(text="Leave clear space")))
        self.assertEqual(e.form, "plan")
        self.assertEqual(texts(got).replace("5 m 4 m", "").split(), ["Leave", "clear", "space", "Sofa"])
        self.assertEqual([g["k"] for g in got if g["n"] in (1, 2)], ["opening", "opening"])
        # a map without places on it, steps called by their number, and a remark that is said last
        got = lay(dict(k="text", text="Food"), dict(k="place", id="a", text="Rome"), dict(k="place", id="b", text="Milan"), {"k": "arrow", "from": "1", "to": "2", "text": "north"}, dict(k="note", text="Book early"), form="map")
        self.assertEqual((e.form, sorted(texts(got).split())), ("row", ["Book", "Milan", "Rome", "early", "north"]))
        # a part of one side is a point on that side, not a third side
        got = lay(dict(k="thing", id="e", look="car", text="Electric"), dict(k="part", part="battery", text="Battery"), dict(k="thing", id="p", look="car", text="Petrol"), dict(k="row", text="Noise", values=["hum", "roar"], best=1), form="compare")
        x = {p["v"]: p["x"] for g in got for p in g["parts"] if p["k"] == "text"}
        self.assertEqual((x["Electric"], x["Electric"], x["Petrol"]), (x["hum"], x["Battery"], x["roar"]))
        # a ring goes round the name too, not through it
        self.assertEqual(wrong(lay(dict(k="thing", id="e", look="car", text="Electric"), dict(k="thing", id="p", look="car", text="Petrol"), dict(k="mark", on="e", text="quiet"), form="compare"), e), [])
        # no form, and marks on squares: a board and not a chart
        lay(dict(k="text", id="n", look="knight"), {"k": "arrow", "from": "n", "to": "b4"}, dict(k="mark", on="b4", text="target"), guess="chess")
        self.assertEqual(e.form, "chess")
        # curves in what was called a scene
        lay(dict(k="thing", id="m", look="money", text="Start"), dict(k="curve", text="Growth", points=[[1, 2], [5, 10]]), form="scene", guess="chart")
        self.assertEqual(e.form, "chart")
        # waves that are only described
        lay(dict(k="wave", text="Noise"), dict(k="wave", text="Mic", sub="opposite shape"), dict(k="wave", text="Sum", sub="silence"), form="waves")
        self.assertEqual([s["fn"] for s in e.things], ["sin(x)", "-sin(x)", "0.06*sin(x)"])
        # two teams by names of its own, on the same spot
        got = lay(dict(k="player", id="a", team="team_a", at=[60, 40], text="Striker"), dict(k="player", id="b", team="team_b", at=[60, 40], text="Defender"), form="pitch")
        self.assertEqual(sum(g["k"] == "player" for g in lay(dict(k="ball", look="sphere"), dict(k="ball", look="sphere", at=[40, 40]), form="pitch")), 1)
        disc = [next(p for p in g["parts"] if p["k"] == "fill") for g in got if g["k"] == "player"]
        self.assertEqual([p["c"] for p in disc], ["white", "red"])
        self.assertEqual(scene.overlap(*map(scene.box_of, disc)), 0)
        # curves and bars on one pair of axes, and a colour with a word too many
        got = lay(dict(k="curve", text="Balance", points=[[1, 9800], [100, 1000]]), dict(k="bars", data=[[1, 800], [20, 500]]), dict(k="mark", at=[50, 6000], text="Half", tone="red hot"), form="curve")
        self.assertEqual([g["k"] for g in got], ["line", "curve", "mark"])
        self.assertEqual(wrong(got, e), [])
        self.assertEqual(got[2]["parts"][0]["c"], "red")

    def test_garbage_never_raises(self):
        rnd, e = random.Random(7), board(*SCREENS["hd"])
        junk = [None, "", 0, -1, 1e9, "abc", [], [1], [1, 2], [[1, 2], [3]], {}, {"a": 1}, True, "top left", float("inf"), "nan"]
        keys = ("id", "text", "sub", "look", "at", "from", "to", "values", "data", "points", "fn", "tone", "x", "value", "under", "date", "part", "d", "on", "count", "size", "w", "h", "best", "names", "wall")
        for i in range(250):
            name = rnd.choice(list(ASKED))
            head, shapes = said(name)
            head, shapes = dict(head), [dict(s) for s in shapes]
            for _ in range(rnd.randint(1, 4)):
                s = rnd.choice(shapes + [head])
                key = rnd.choice(keys + ("k", "form", "room", "fen", "range", "of"))
                s[key] = rnd.choice(junk)
            if rnd.random() < .3:
                head["form"] = rnd.choice(easel.FORMS)
            try:
                e.lay(head, shapes)
            except Exception as error:
                self.fail(f"{error!r} for {head} {shapes}")

    def test_examples_can_be_drawn(self):
        """What the prompt shows as a good answer is one, for every form."""
        from script import stock
        e = board(*SCREENS["hd"])
        self.assertEqual(set(stock("lessons")), set(easel.FORMS))
        for form, one in stock("lessons").items():
            pieces = e.lay({k: v for k, v in one["lines"][0].items() if k not in ("draw", "say")}, [s for b in one["lines"] for s in b["draw"]])
            self.assertEqual(e.form, form)
            self.assertEqual(wrong(pieces, e), [], form)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ASKED:
        for size, screen in SCREENS.items():
            e = board(*screen)
            for v in wrong(e.lay(*said(sys.argv[1])), e):
                print(size, *v)
    else:
        unittest.main()
