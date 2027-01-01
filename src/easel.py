"""The picture of a lesson, laid out. The model says which form it has and what is in it; where things stand is worked out here.

    easel = Easel(box, size, scale)                 the free part of the board in pixels, and how high its words are
    easel.lay(dict(form="cycle"), shapes)           every shape that is known so far -> pieces: {"key", "n", "k", "name", "parts"}

n is the shape that a piece belongs to (-1: the frame, there from the start), so that draw.py can show each one as the voice gets to it.
The layout always knows all shapes read so far, also those not shown yet; a piece whose place changed keeps its key, and the page
lets it glide there. Nothing here can put words over words, over the edge of the board or on top of a line: they are measured first.

What the colours mean is the same in every picture. White is what is there, lime is what to follow: what moves, or the answer.
Red and blue are for a real difference, such as hot and cold. Handwriting is only for the one remark a teacher would add at the end.
"""
import json
import math
import re

import diagram
import scene
import things
from script import stock

FORMS = "scene parts row cycle hub tree compare layers timeline chart pie waves talk circuit net map plan chess pitch math".split()
FORM = {k: v for v, names in dict(
    scene="picture free drawing diagram", parts="anatomy inside labels cutaway", row="process steps flow flowchart chain pipeline", cycle="circle loop", hub="network star mindmap spokes", tree="hierarchy family org", compare="versus vs table comparison",
    layers="stack section strata", timeline="history dates schedule", chart="graph line bar bars plot curve curves area", pie="donut shares budget", waves="wave signal", talk="sequence messages dialogue conversation", circuit="wiring electric", net="neural perceptron",
    map="route geography", plan="room floorplan floor layout", chess="board chessboard", pitch="football soccer field", math="formula equation").items() for k in names.split()}
THINGS = set("thing step event who person actor place player layer side part slice item node furniture piece card icon image picture stage label component state row point box ellipse diamond cylinder cloud path text object entry city stop wave branch leaf".split())
ARROWS = set("arrow line link message connector edge connection move force ray".split())
AROUND = {"ring", "cross", "tick", "underline"}
PLACES = {"left": (0, 1), "right": (2, 1), "top": (1, 0), "bottom": (1, 2), "middle": (1, 1), "center": (1, 1), "centre": (1, 1), "up": (1, 0), "down": (1, 2), "above": (1, 0), "below": (1, 2)}
WAYS = dict(up=(0, -1), down=(0, 1), left=(-1, 0), right=(1, 0), above=(0, -1), below=(0, 1), top=(0, -1), bottom=(0, 1), out=(1, 0))
SPACE = dict(s=.72, small=.72, m=1, medium=1, l=1.3, large=1.3, big=1.3, xl=1.6, huge=1.6)


GUESS = [(form, re.compile(rf"(?i)\b(?:{words})\b")) for form, words in (
    ("chess", r"chess|checkmate|en passant|castling|(?:king|queen|knight|bishop|rook)'?s? (?:gambit|fork|pin|opening)"),
    ("pitch", r"offside|(?:football|soccer)\b.*\b(?:rule|tactics?|formation|pass|press\w*|counter)|free kick|corner kick"),
    ("plan", r"(?:plan|arrange|furnish|lay ?out|design)\b.*\b(?:room|kitchen|office|bedroom|bathroom|studio|flat|apartment)|floor ?plan"),
    ("map", r"(?:trip|route|road ?trip|journey|travel|itinerary|tour)\b.*\b(?:through|across|around|from|to|in)|on a map|where (?:is|are|was)\b.*\b(?:country|city|island|sea)"),
    ("timeline", r"time ?line|history of|when did|chronology|what led to"), ("talk", r"dns|handshakes?|https?|log ?in|api call|protocol|pay(?:ing)? (?:by|with) card|email (?:gets?|is) (?:sent|delivered)"),
    ("circuit", r"circuits?|ohm'?s law|in series|current flow\w*"), ("net", r"neural net\w*|deep learning"), ("waves", r"noise.?cancel\w*|interference|sound waves?|frequency"),
    ("pie", r"where (?:does|do|did) (?:my|the|our) (?:money|time|budget)|budget|breakdown of|share of"), ("compare", r"compare|versus|vs\.?|differences? between|better:|pros and cons|which is better"),
    ("cycle", r"cycle|why do we have seasons|circulat\w+"), ("tree", r"family tree|org(?:anisation|anization)? chart|(?:company|team) is set up|kinds of|types of|who reports"),
    ("layers", r"layers?|inside the earth|under(?:neath)? the ground|atmosphere"), ("chart", r"interest|mortgage|inflation|supply and demand|grow(?:s|th)?|curve|over time|pay(?:s)? (?:down|off)|half.?life"),
    ("parts", r"parts of|anatomy|what is inside|(?:the )?(?:heart|eye|lungs?|tooth|cell|rocket|volcano|neuron)"), ("math", r"theorem|formula|equation|pythagoras|derivative"),
    ("hub", r"home network|depends on|ecosystem"), ("row", r"how (?:is|are|do i|do you)\b.*\b(?:made|make|bake|built|build|cook)|steps?|recipe|phases|vaccines?|food chain|four.?stroke|engine"))]


def guess(topic):
    """The form this question most likely needs, or nothing."""
    return next((form for form, rule in GUESS if rule.search(topic)), None)


def example(topic):
    """What a prompt gets beside the rules: one whole answer in the form this question most likely needs, and the guess itself. A small model copies a form far better than it picks one."""
    form = guess(topic)
    one = stock("lessons")[form or "scene"]
    return dict(example=f"An example, to show the form and the tone, not what to say. Asked {json.dumps(one['asked'])}, a good answer is:\n" + "\n".join(json.dumps(v, ensure_ascii=False, separators=(",", ":")) for v in one["lines"]),
                hint=f', most likely with the form "{form}"' if form else "")


GARBLED = ArithmeticError, AttributeError, IndexError, KeyError, TypeError, ValueError, RecursionError


def where(v):
    """"top left" as a column and a row, 0 to 2 each, or nothing."""
    got = [PLACES[w] for w in things.plain(v).split() if w in PLACES] if isinstance(v, str) else []
    if not got:
        p = scene.pair(v)
        return (min(2, max(0, int(p[0] // 34))), min(2, max(0, int(p[1] // 34)))) if p else None
    x, y = [c for c, _ in got if c != 1], [r for _, r in got if r != 1]
    return x[0] if x else 1, y[0] if y else 1


def grown(r, g):
    return r[0] - g, r[1] - g, r[2] + g, r[3] + g


def holds(r, p):
    return r[0] < p[0] < r[2] and r[1] < p[1] < r[3]


def ticks(lo, hi, most=4):
    """Round numbers between these two."""
    span = (hi - lo) or 1
    raw = span / most
    base = 10 ** math.floor(math.log10(raw))
    step = next(base * k for k in (1, 2, 2.5, 5, 10) if base * k >= raw * .999)
    first = math.ceil(lo / step - 1e-9)
    return [round(step * i, 10) for i in range(first, int(math.floor(hi / step + 1e-9)) + 1)]


def flowing(p):
    """A line through these points that never rises above them: no hump that the numbers do not have."""
    if len(p) < 3 or any(b[0] <= a[0] for a, b in zip(p, p[1:])):
        return list(p)
    d = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(p, p[1:])]
    m = [d[0]] + [0 if a * b <= 0 else 2 * a * b / (a + b) for a, b in zip(d, d[1:])] + [d[-1]]
    out = []
    for i, ((x0, y0), (x1, y1)) in enumerate(zip(p, p[1:])):
        h = x1 - x0
        for j in range(16):
            t = j / 16
            out.append((x0 + h * t, (1 + 2 * t) * (1 - t) ** 2 * y0 + t * (1 - t) ** 2 * h * m[i] + t * t * (3 - 2 * t) * y1 + t * t * (t - 1) * h * m[i + 1]))
    return out + [p[-1]]


class Easel:
    def __init__(self, box, size, scale=1.0):
        self.box, self.u, self.whole = box, size, True
        self.pen = scene.Scene(dict(screen=box), scale, board=True)
        self.pen.e = size / 25

    @staticmethod
    def framed(head):
        """Does this picture have a ground of its own, that can be drawn before anything stands on it?"""
        form = things.plain(head.get("form") or "").replace(" ", "")
        return FORM.get(form, form) in ("pitch", "chess", "plan", "timeline", "chart")

    @staticmethod
    def drawable(head, s):
        """Is enough known of this thing to begin with it?"""
        form = things.plain(head.get("form") or "").replace(" ", "")
        return bool(things.find(str(s.get("look") or "")) or s.get("fn") or s.get("text") and FORM.get(form, form) in ("layers", "net") or s.get("at") and FORM.get(form, form) == "map")

    # ---- reading ------------------------------------------------------------
    def read(self, head, shapes):
        """What the model wrote, whatever it called it: things, arrows, and the one remark."""
        self.head = {str(k).casefold(): v for k, v in (head or {}).items()}
        form = things.plain(self.head.get("form") or "").replace(" ", "")
        self.form = form if form in FORMS else FORM.get(form)
        self.things, self.arrows, self.around, self.note, self.math, self.lines = [], [], [], None, [], []
        for n, raw in enumerate(shapes):
            if isinstance(raw, dict):
                self.take(n, raw)
        named = {}
        for i, s in enumerate(self.things):
            s["key"] = f"t{s['n']}" + (f".{s['i']}" if s.get("i") else "")
            named.setdefault(str(s.get("id") or s.get("text") or s["key"]), s)
        self.names = named
        form = "plan" if any({"door", "window"} & {s["k"], things.plain(s.get("look") or "")} for s in self.things) else self.head.get("guess")
        if self.lines and form == "chart":              # curves are what this question needs, whatever it was called
            self.form = "chart"
        if self.form is None:
            has = lambda *names: any(k in s for s in self.things for k in names)
            self.form = ("chess" if "fen" in self.head else "timeline" if has("date") else "compare" if has("values") else "tree" if has("under") else "parts" if has("part") else "chart" if self.lines else "pie" if has("value") else "math" if self.math and not self.things else form if form in FORMS else "scene")
        for s in self.things:                           # nothing is left without a name, except what anybody knows from its shape
            if not s.get("text") and not s.get("sub") and s.get("look") and self.form not in ("pitch", "chess") and not (self.form == "parts" and "part" not in s) and not (self.form == "plan" and things.piece(s["look"]) in (None, "rug", "lamp", "plant")):
                s["text"] = things.plain(s["look"]).capitalize()
        if self.form == "map" and self.things and sum(bool(scene.pair(s.get("at"))) or "lat" in s for s in self.things) < len(self.things) / 2:       # nobody said where they lie
            self.form = "row"
        if self.form in ("scene", "row", "cycle", "hub", "tree", "talk"):       # an arrow to something nobody has drawn: it is a thing too
            for a in list(self.arrows):
                for end in ("from", "to"):
                    name = things.plain(a.get(end) if isinstance(a.get(end), str) else "")
                    if name and name not in WAYS and name not in PLACES and not self.named(a[end]):
                        s = dict(id=str(a[end]), text=str(a[end]).replace("_", " ").replace("-", " ").strip(), k="thing", n=a["n"], i=f"{a['i']}{end}")
                        s["key"], s["text"] = f"t{s['n']}.{s['i']}", s["text"][:1].upper() + s["text"][1:]
                        self.things.append(s)
                        self.names[s["id"]] = s
        if self.form == "scene" and any("part" in s for s in self.things) and sum("part" not in s for s in self.things) == 1:
            self.form = "parts"

    def take(self, n, raw, i=0):
        given = {str(k).strip().casefold(): v for k, v in raw.items() if v is not None}
        kind = things.plain(given.get("k") or given.get("kind") or given.get("type") or "").replace(" ", "")
        if "note" in given and not kind:                # {"note": "..."}
            given, kind = dict(text=given["note"].get("text") if isinstance(given["note"], dict) else given["note"]), "note"
        if (kind in FORMS or kind in FORM) and kind not in ARROWS and not given.keys() & {"id", "text", "look", "data", "points", "fn", "curve", "tex", "items", "things", "nodes", "steps", "events"}:       # {"k": "room", "size": [5, 4]}
            self.form = self.form or (kind if kind in FORMS else FORM[kind])
            self.head = {**{k: v for k, v in given.items() if k != "k"}, **self.head}
            return
        if isinstance(given.get("tone"), str):          # "red hot"
            given["tone"] = next((v for v in things.plain(given["tone"]).split() if v in scene.TONE_WORDS), None)
        inner = next((given[k] for k in ("items", "things", "nodes", "steps", "events") if isinstance(given.get(k), list)), None)
        if inner is not None:                           # a whole form in one shape
            if self.form is None and (kind in FORMS or kind in FORM):
                self.form = kind if kind in FORMS else FORM[kind]
            self.head = {**{k: v for k, v in given.items() if k not in ("k", "items", "things", "nodes", "edges")}, **self.head}
            for j, v in enumerate(inner, 1):
                if isinstance(v, (list, tuple)) and v:
                    v = dict(id=v[0], text=v[1] if len(v) > 1 else v[0], tone=v[2] if len(v) > 2 else None)
                self.take(n, dict(v, k="thing") if isinstance(v, dict) else dict(k="thing", text=str(v)), j)
            for v in given.get("edges") or given.get("arrows") or []:
                if isinstance(v, (list, tuple)) and len(v) > 1:
                    v = {"from": v[0], "to": v[1], "text": v[2] if len(v) > 2 else None}
                if isinstance(v, dict):
                    self.take(n, dict(v, k="arrow"), i + 1)
            return
        if kind == "free":                              # a line drawn by hand has no meaning here
            return
        s = scene.clean(dict({k: v for k, v in given.items() if k not in ("type", "kind")}, k="box")) or {}
        for key in ("text", "sub"):
            if key in s:
                s[key] = " ".join(str(s[key]).split())
        s.update(n=n, i=i, k=kind)
        same = lambda q: {**q, "n": n, "i": i} == s and (kind in ARROWS or q.get("text"))        # word for word what was said before
        if any(same(q) for q in self.things + self.arrows + self.lines):
            return
        if "at" not in s and "x" in s and "y" in s and kind not in ("mark", "dot"):     # places somebody gave all the same
            s["at"] = [(s["x"] + s.get("w", 0) / 2) / 10, (s["y"] + s.get("h", 0) / 2) / 6]
        if "fen" in s:
            self.head.setdefault("fen", s["fen"])
            if not s.get("text"):
                return
        if kind == "note" or kind == "text" and not s.keys() & {"by", "of", "part", "id"}:
            if s.get("text") and (self.note is None or kind == "note"):      # the last one is the one to remember
                self.note = s
        elif kind in ("math", "formula") or "tex" in s:
            self.math.append(s)
        elif s.keys() & {"points", "fn", "data", "curve"} and kind != "wave" and self.form != "waves":
            if self.form is None:
                self.form = "chart"
            self.lines.append(s)
        elif kind in ("mark", "dot") and self.form in (None, "chart") and s.keys() & {"at", "x"}:
            self.lines.append(s)
        elif kind in ARROWS or "from" in s and "to" in s:
            self.arrows.append(s)
        elif kind in AROUND or kind == "mark":
            self.around.append(s)
        elif kind not in ("erase", "clear", "free", "board", "title") and s.get("id") not in ("title", "heading", "header"):
            if kind not in THINGS and not s.get("look") and things.find(kind, False):       # {"k": "sun"}
                s["look"] = kind
            if kind == "cloud" or kind == "cylinder":
                s.setdefault("look", "cloud" if kind == "cloud" else "database")
            if kind in ("part", "label") and s.get("text") and "by" not in s:
                s.setdefault("part", s["text"])
            if s.get("id") and (old := next((q for q in self.things if s["id"] == q.get("id")), None)):       # drawn already, unless it stands somewhere else and is called something else
                if not s.get("text") or s["text"] == old.get("text") or where(s.get("at")) in (None, where(old.get("at"))):
                    return
                s["id"] = f"{s['id']}.{n}"
            if s.get("by") is not None and "part" not in s:
                s["part"] = s["by"][1:] if isinstance(s["by"], list) and len(s["by"]) == 3 else s["by"]
            self.things.append(s)

    # ---- measured words --------------------------------------------------------
    def wide(self, text, size, weight=600, font="ui"):
        return diagram.wide(text, size, "hand") if font == "hand" else scene.wide(text, size, weight)

    def wrap(self, text, size, room, weight=600, font="ui"):
        """As few lines as it takes, and then all about as long as each other."""
        def fill(limit):
            rows, now = [], ""
            for v in str(text).split():
                if now and self.wide(now + " " + v, size, weight, font) > limit:
                    rows.append(now)
                    now = v
                else:
                    now = (now + " " + v).strip()
            return rows + [now] if now else rows
        rows = fill(room)
        if len(rows) > 1:
            low, high = room / 3, room
            for _ in range(7):
                mid = (low + high) / 2
                low, high = (low, mid) if len(fill(mid)) <= len(rows) and max(self.wide(r, size, weight, font) for r in fill(mid)) <= mid else (mid, high)
            rows = fill(high)
        return rows

    def fit(self, text, size, room, most=2, weight=600, font="ui"):
        """(size, lines). Smaller only when it must be, and never cut off."""
        for k in (1, .93, .86, .8):
            rows = self.wrap(text, size * k, room, weight, font)
            if len(rows) <= most and max((self.wide(r, size * k, weight, font) for r in rows), default=0) <= room:
                return size * k, rows
        k = .8
        while k > .4:
            rows = self.wrap(text, size * k, room, weight, font)
            if len(rows) <= 2 * most and max(self.wide(r, size * k, weight, font) for r in rows) <= room:
                break
            k -= .06
        return size * k, rows

    def write(self, x, y, rows, size, tone="white", at="middle", t=0, weight=600, font="ui", **more):
        """Lines around the middle y. Remembers where they stand, so that nothing is written over them."""
        high = size * 1.22
        parts = [dict(k="text", v=r, x=round(x, 1), y=round(y + (n - (len(rows) - 1) / 2) * high + size * .355, 1), s=round(size, 1), c=tone, at=at, b=weight, f=font, w=round(self.wide(r, size, weight, font), 1), t=round(t + 40 * n), ms=min(260, 110 + 6 * len(r)), **self.halo, **more)
                 for n, r in enumerate(rows) if r]
        self.texts += [scene.box_of(p) for p in parts]
        return parts

    def caption(self, s, room, size=None, most=2):
        """The words of a thing: its name and a smaller line, measured."""
        size, text, sub = size or self.u, s.get("text") or "", s.get("sub") or ""
        a, rows = self.fit(text, size, room, most) if text else (size, [])
        b, more = self.fit(sub, size * .8, room, 2, 500) if sub else (size * .8, [])
        w = max([self.wide(r, a) for r in rows] + [self.wide(r, b, 500) for r in more] + [0])
        return dict(a=a, rows=rows, b=b, more=more, w=w, h=len(rows) * a * 1.22 + len(more) * b * 1.22 + (.12 * size if rows and more else 0))

    def say(self, cap, x, top, tone="white", at="middle", t=120):
        """A measured caption, from here down."""
        parts, high = [], len(cap["rows"]) * cap["a"] * 1.22
        if cap["rows"]:
            parts += self.write(x, top + high / 2, cap["rows"], cap["a"], tone, at, t)
        if cap["more"]:
            parts += self.write(x, top + cap["h"] - len(cap["more"]) * cap["b"] * .61, cap["more"], cap["b"], "grey", at, t + 60, 500)
        return parts

    # ---- ink --------------------------------------------------------------------
    def ink(self, lines, tone="white", w=2.7, ms=300, t=0, still=False, **more):
        return self.pen.ink(lines, tone, w, ms, t, still, **more)

    def area(self, lines, tone="white", a=.12, ms=240, t=0, **more):
        return dict(k="fill", p=[[round(v, 1) for p in line for v in p] for line in lines], c=tone, a=a, ms=ms, t=round(t), **more)

    def look(self, s):
        """What it looks like, if anything does."""
        if "_look" not in s:
            own, d = None, s.get("d")
            if d:                                       # the model drew it, on a sheet of its own
                lines = [([one] if isinstance(one, str) else list(one)) for one in (d if isinstance(d, list) else [d])]
                lines = [(one[0], next((scene.TONE_WORDS[str(v).casefold()] for v in one[1:] if str(v).casefold() in scene.TONE_WORDS), None), .24 if any(str(v).startswith("fill") for v in one[1:]) else 0) for one in lines if one]
                every = [p for one in lines for line in scene.svg(one[0]) for p in line]
                if every:
                    x0, y0, x1, y1 = scene.bounds(every)
                    own = things.Look(x1 - x0 or 1, y1 - y0 or 1, lines)
                    own._read = [([[(x - x0, y - y0) for x, y in line] for line in out], *rest) for out, *rest in own.outlines]
                    own.origin = x0, y0
            said = s.get("text") or s.get("id") or ""
            s["_look"] = own or things.own(s.get("look") or "") or things.own(s.get("text") or "") or things.find(str(s.get("look") or "")) or things.find(said)       # a drawing of ours before an icon, whichever of its names it has
        return s["_look"]

    def picture(self, look, cx, cy, w, h, tone=None, t=0):
        """The drawing as large as fits into w by h, around that middle: its parts, and the rectangle it fills."""
        k = min(w / look.w, h / look.h)
        x, y = cx - look.w * k / 2, cy - look.h * k / 2
        put = lambda line: [(x + a * k, y + b * k) for a, b in line]
        tone = tone or look.tone
        parts, each = [], min(90, 420 / max(1, len(look.outlines)))
        last, high = None, 2.7 if min(w, h) > 3 * self.u else 2.2
        for i, (lines, own, full, dash) in enumerate(look.outlines):
            ink, lines = own or tone or "white", [put(line) for line in lines]
            if full:
                parts.append(self.area(lines, ink, full if own or not tone or full > .5 else 2 * full, t=t + each * i + 90))
            if full < 1:
                if last and last["c"] == ink and not full and not dash:       # an icon's strokes are one movement of the pen
                    last["p"] += self.ink(lines, ink, high)["p"]
                else:
                    last = self.ink(lines, ink, high, 320, t + each * i, dash=dash)
                    parts.append(last)
        return parts, (x, y, x + look.w * k, y + look.h * k), lambda p: (x + p[0] * k, y + p[1] * k)

    def head_of(self, line, tone="lime", t=0, size=None):
        b, size = line[-1], size or .62 * self.u
        back = next((p for p in reversed(line) if math.dist(p, b) > .7 * size), line[0])
        turn = math.atan2(b[1] - back[1], b[0] - back[0])
        wing = lambda k: (b[0] - size * math.cos(turn + k), b[1] - size * math.sin(turn + k))
        return self.ink([[wing(.5), b, wing(-.48)]], tone, 3, 110, t, True)

    # ---- things on the board -------------------------------------------------------
    def piece(self, s, parts, k="thing", key=None):
        if parts:
            self.pieces.append(dict(key=key or s["key"], n=s["n"], k=k, name=str(s.get("id") or s.get("key") or key), parts=parts))

    def stand(self, s, rects, c):
        s["at_"] = dict(c=c, rects=rects)
        self.pen.at[str(s.get("id") or s["key"])] = scene.around_all(rects)

    def block(self, s, cx, cy, size, room, cap=None, high=None, line=None, side=None):
        """A drawing with its words under it, or beside it; a card when nothing looks like it. (cx, cy) is the middle of the drawing.
        line: where the words begin, the same for a whole row."""
        look, cap = self.look(s), cap or self.caption(s, room)
        tone, u = s.get("tone"), self.u
        if look:
            parts, art, _ = self.picture(look, cx, cy, size, high or size, tone)
            x, top, at = cx, line or art[3] + .35 * u, "middle"
            if side:
                x, top, at = (art[0] - .6 * u, cy - cap["h"] / 2, "end") if side == "left" else (art[2] + .6 * u, cy - cap["h"] / 2, "start")
            words = self.say(cap, x, top, "white", at, 180)
            left = x - cap["w"] * dict(start=0, middle=.5, end=1)[at]
            rects = [art] + ([(left, top, left + cap["w"], top + cap["h"])] if words else [])
        else:
            w, h = max(cap["w"] + 1.5 * u, 4 * u), cap["h"] + 1.1 * u
            art = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
            box = scene.round_box(art[0], art[1], w, h, .45 * u)
            parts, words, rects = [self.area([box], tone or "white", .1 if tone else .07, t=60), self.ink([box], tone or "white", 2.4, 300)], self.say(cap, cx, cy - cap["h"] / 2, t=140), [art]
        self.solid += rects
        self.stand(s, rects, ((art[0] + art[2]) / 2, (art[1] + art[3]) / 2))
        self.piece(s, parts + words)

    def named(self, v):
        s = self.names.get(str(v)) or self.called(v)
        if s is None and str(v).isdigit() and 0 < int(v) <= len(self.things) and self.form in ("row", "cycle", "timeline"):       # the second one
            s = self.things[int(v) - 1]
        return s

    def called(self, name):
        """The thing with that name, whichever of its names it is."""
        name = things.plain(name)
        return next((s for k, s in self.names.items() if name and name in (things.plain(k), things.plain(s.get("text") or ""), things.plain(s.get("look") or ""))), None)

    def end(self, v, other=None):
        """What an arrow is tied to."""
        if isinstance(v, (list, tuple)):
            v = v[0] if v else ""
        s = self.named(v)
        if s and s.get("at_"):
            return s["at_"]
        body = getattr(self, "body", None)
        if body and (p := body[0].part(v)):
            q = body[1](p)
            return dict(c=q, rects=[grown((*q, *q), .1 * self.u)])
        way = WAYS.get(things.plain(v))
        if way and other:                               # "up": a force, not a thing
            (x, y), far = other["c"], 4.6 * self.u
            x0, y0, x1, y1 = scene.around_all(other["rects"])
            q = (x1 + far if way[0] > 0 else x0 - far if way[0] < 0 else x, y1 + far if way[1] > 0 else y0 - far if way[1] < 0 else y)
            return dict(c=q, rects=[grown((*q, *q), 1)])
        return None

    def route(self, a, b, bends=(0, .1, -.1, .2, -.2, .34, -.34, .5, -.5, .7, -.7, 1, -1)):
        """The calmest curve from one thing to the other that keeps off everything else."""
        (ax, ay), (bx, by), u, best = a["c"], b["c"], self.u, None
        long = math.dist((ax, ay), (bx, by)) or 1
        mine = [grown(r, .32 * u) for r in a["rects"]], [grown(r, .38 * u) for r in b["rects"]]
        others = [grown(r, .25 * u) for r in self.solid + self.texts if r not in a["rects"] and r not in b["rects"] and not any(holds(grown(q, 2), ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)) for q in a["rects"] + b["rects"])]
        for bend in bends:
            m = (ax + bx) / 2 + bend * (by - ay), (ay + by) / 2 - bend * (bx - ax)
            line = scene.bezier((ax, ay), m, (bx, by), n=max(24, int(long / 8)))
            i = next((i for i in range(len(line)) if not any(holds(r, line[i]) for r in mine[0])), len(line))
            j = next((j for j in range(i, len(line)) if any(holds(r, line[j]) for r in mine[1])), len(line))
            got = line[i:j]
            free = sum(math.dist(p, q) for p, q in zip(got, got[1:]))
            bad = 14 * abs(bend) + (40 if free < 1.1 * u else 0) + 6 * sum(any(holds(r, p) for r in others) for p in got) + 3 * sum(any(abs(p[0] - q[0]) < .45 * u and abs(p[1] - q[1]) < .45 * u for q in self.trail) for p in got[2:-2])
            bad += 9 * sum(not (self.X <= p[0] <= self.X + self.W and self.Y - .4 * u <= p[1] <= self.Y + self.H) for p in got)
            if len(got) > 2 and (best is None or bad < best[0] - .01):
                best = (bad, got)
        return best[1] if best else None

    def arrow(self, s, line, tone=None, head=True, key=None, t=0):
        """The line itself. Its words come later, when all lines are there."""
        tone = tone or s.get("tone") or "lime"
        long = sum(math.dist(p, q) for p, q in zip(line, line[1:]))
        ms = 200 + min(200, long / self.u * 8)
        parts = [self.ink([line], tone, 3 if head else 2.4, ms, t, dash=bool(s.get("dash")))]
        if head:
            parts.append(self.head_of(line, tone, t + ms - 30, min(.62 * self.u, .45 * long)))
        self.trail += scene.even(line, .3 * self.u)
        self.joined.append((s, line, parts, key or f"a{s['n']}.{s['i']}"))

    def words_on(self, s, line, parts):
        """Words beside the line, where nothing else is; and if there is no such place, in a gap in the line."""
        if not s.get("text"):
            return
        u, long, best = self.u, sum(math.dist(p, q) for p, q in zip(line, line[1:])), None
        for size, room in ((.84 * u, max(5 * u, .8 * long)), (.84 * u, 5.4 * u), (.76 * u, 4.4 * u), (.7 * u, 3.6 * u)):
            size, rows = self.fit(s["text"], size, room, 3)
            wd, hd = max(self.wide(r, size) for r in rows) / 2, len(rows) * size * .61
            for f in (.5, .42, .58, .33, .67, .24, .76):
                i = max(1, min(len(line) - 2, int(f * (len(line) - 1))))
                (px, py), (qx, qy) = line[i - 1], line[i + 1]
                turn = math.atan2(qy - py, qx - px)
                far = abs(wd * math.sin(turn)) + abs(hd * math.cos(turn)) + .34 * u
                for side in (1, -1):
                    if math.cos(turn) < 0:
                        side = -side
                    x, y = line[i][0] + side * far * math.sin(turn), line[i][1] - side * far * math.cos(turn)
                    bad = self.taken((x - wd, y - hd, x + wd, y + hd)) + .3 * abs(f - .5) + .04 * (side < 0) + .5 * (1 - size / u)
                    if best is None or bad < best[0]:
                        best = (bad, x, y, rows, size)
            if best[0] < 1:
                break
        bad, x, y, rows, size = best
        if bad >= 1:                                    # nowhere beside it
            size, rows = self.fit(s["text"], .8 * u, max(4 * u, .5 * long), 2)
            wd, hd = max(self.wide(r, size) for r in rows) / 2 + .3 * u, len(rows) * size * .61 + .15 * u
            x, y = min((line[int(f * (len(line) - 1))] for f in (.5, .4, .6, .3, .7)), key=lambda p: self.taken((p[0] - wd, p[1] - hd, p[0] + wd, p[1] + hd), lines=False))
            parts.append(self.area([[(x - wd, y - hd), (x + wd, y - hd), (x + wd, y + hd), (x - wd, y + hd)]], "ink", 1, 120, 200))
        parts += self.write(x, y, rows, size, "white", t=220)

    def taken(self, r, lines=True):
        """How much is in the way of words here. Under 1 is nothing."""
        u, g = self.u, .16 * self.u
        out = max(0, self.X - r[0]) + max(0, self.Y - .4 * u - r[1]) + max(0, r[2] - self.X - self.W) + max(0, r[3] - self.Y - self.H)
        wide_ = grown(r, g)
        return (100 * (out > 1) + out + sum(20 + scene.overlap(wide_, o) / u ** 2 for o in self.texts if scene.overlap(wide_, o)) + sum(10 + scene.overlap(wide_, o) / u ** 2 for o in self.solid if scene.overlap(wide_, o))
                + (4 * sum(holds(wide_, p) for p in self.trail) if lines else 0))

    def links(self, arrows=None, head=True):
        for s in self.arrows if arrows is None else arrows:
            a = self.end(s.get("from"), None)
            b = self.end(s.get("to"), a)
            a = a or self.end(s.get("from"), b)
            if a and b and a is not b and (line := self.route(a, b)):
                self.arrow(s, line, head=head and s["k"] != "line")

    def finish(self):
        for s, line, parts, key in self.joined:
            self.words_on(s, line, parts)
            self.piece(s, parts, "arrow", key)

    # ---- everything -------------------------------------------------------------------
    def lay(self, head, shapes, whole=True):
        """whole: nothing more comes. Until then a first thing at the left stands at the left, not in the middle of an empty board."""
        self.whole = whole
        try:
            return self.arrange(head, shapes)
        except GARBLED:                                 # something a model garbled; the rest still counts
            pass
        good, plain_ = [], dict(form=str((head or {}).get("form")))
        for use in (head, plain_, {}):
            try:
                self.arrange(use, [])
                break
            except GARBLED:
                continue
        for s in shapes:                                # each keeps its number, so what cannot be read leaves a gap
            try:
                self.arrange(use, good + [s])
                good.append(s)
            except GARBLED:
                good.append(None)
        return self.arrange(use, good)

    def arrange(self, head, shapes):
        self.read(head, shapes)
        self.pieces, self.solid, self.texts, self.trail, self.joined, self.body = [], [], [], [], [], None
        self.pen.at, self.halo = {}, {}                 # halo: a dark rim round words that stand on a map or a pitch
        self.X, self.Y, self.W, self.H = self.box
        u = self.u
        below = 1.95 * u if self.form not in ("chess", "math") else 0             # kept free for the remark from the start: it comes last, and nothing has to move for it
        if self.note and self.form != "chess":
            size, rows = self.fit(self.note["text"], 1.02 * u, .94 * self.W, 1, 400, "hand")
            high = len(rows) * size * 1.22
            y = self.Y + self.H - high / 2
            self.piece(self.note, self.write(self.X + self.W / 2, y, rows, size, "lime", weight=400, font="hand"), "note", "note")
            self.texts = []
            below = max(below, high + .7 * u)
        self.H -= below
        if self.math and self.form != "math":
            high = min(3.4 * u, .3 * self.H)
            self.formula(self.math[:1], self.Y + self.H - high, high)
            self.H -= high + .5 * u
        getattr(self, "do_" + self.form)()
        self.finish()
        for s in self.around:
            on = s.get("on", s.get("text"))
            spot = self.end(on)
            if spot:
                self.pen.at["it"] = scene.around_all(spot["rects"][:1] if s["k"] in ("cross", "tick") else spot["rects"])
                made = self.pen.place([dict(k=s["k"] if s["k"] in AROUND else "ring", on="it", tone=s.get("tone"))])
                self.piece(s, made[0]["parts"] if made else [], "ring", f"o{s['n']}")
        self.settle()
        if not all(math.isfinite(v) for g in self.pieces for p in g["parts"] for v in (*(p[k] for k in ("x", "y", "w", "h", "s") if k in p), *(v for q in p.get("p") or () for v in q))):
            raise ValueError("a size that is none")
        return self.pieces

    def settle(self):
        """The picture stands right under the title and the remark right under the picture. What stays empty is at the bottom, where the board can give it back."""
        u, boxes = self.u, [scene.box_of(p) for g in self.pieces if g["key"] != "note" for p in g["parts"]]
        if not boxes or self.form == "scene" and not self.whole:       # there more may still come above it
            return
        up = max(0, min(b[1] for b in boxes) - self.box[1] - .3 * u)
        up, low = (up if up > .5 * u else 0), max(b[3] for b in boxes)
        for g in self.pieces:
            by = up
            if g["key"] == "note":
                b = scene.box_of_all(g["parts"])
                by = max(0, b[1] - (low - up + .75 * u))
            if by:
                g["parts"] = [scene.moved(p, 1, 0, -by) for p in g["parts"]]

    def formula(self, items, top, high):
        each = high / max(1, len(items))
        for i, s in enumerate(items):
            pen = scene.Scene(dict(screen=(self.X, top + each * i, self.W, each * .86)), self.pen.scale, board=True)
            pen.e = self.pen.e
            parts = pen.do_math(dict(s, x=0, y=0, w=1000, h=1000, size=90 if self.form == "math" else 56))
            for p in parts:
                p.pop("rect", None)
            self.piece(s, parts, "math", f"m{s['n']}")

    def do_math(self):
        self.formula(self.math, self.Y, self.H)

    # ---- a picture: things in their places ------------------------------------------------
    def do_scene(self):
        items, u = self.things, self.u
        if not items:
            return
        spots = {}
        if not any(s.get("at") for s in items):         # nothing said about places: what leads to what stands to the right of it
            rank = {id(s): 0 for s in items}
            ties = [(self.named(a.get("from")), self.named(a.get("to"))) for a in self.arrows]
            for _ in items:
                for a, b in ties:
                    if a and b and a is not b and rank[id(b)] <= rank[id(a)] < len(items) - 1 and items.index(a) < items.index(b):
                        rank[id(b)] = rank[id(a)] + 1
            if not any(rank.values()):
                return self.do_row(False)
            for s in items:
                c = rank[id(s)]
                spots[id(s)] = (c, sum(1 for q in items[:items.index(s)] if rank[id(q)] == c))
        else:
            used, near = set(), lambda c, r: sorted(((x, y) for x in range(3) for y in range(3)), key=lambda p: (abs(p[0] - c) + abs(p[1] - r), abs(p[1] - r), p))
            for s in items:
                want = where(s.get("at")) or (1, 1)
                got = next((p for p in near(*want) if p not in used), want)
                used.add(got)
                spots[id(s)] = got
        cols, rows = (sorted({p[i] for p in spots.values()}) for i in (0, 1))
        if not self.whole and len(items) < 3 and any(s.get("at") for s in items):
            cols = [0, 1, 2]
        cw, ch = self.W / len(cols), self.H / len(rows)
        column = {c: [s for s in items if spots[id(s)][0] == c] for c in cols}
        placed, spec = any(s.get("at") for s in items), {}
        ends = [tuple(id(self.named(a.get(k))) for k in ("from", "to")) for a in self.arrows]
        stacked = {v for p, q in ends if p in spots and q in spots and spots[p][0] == spots[q][0] for v in (p, q)}
        for s in items:
            c, r = spots[id(s)]
            alone, edge = len(column[c]) == 1, len(cols) > 1 and c in (cols[0], cols[-1])
            y = self.Y + (rows.index(r) + .5) * ch if placed else self.Y + self.H * (r + .5) / len(column[c])
            free = 2 * min(y - self.Y, self.Y + self.H - y) if alone else ch if placed else self.H / len(column[c])
            if placed and not alone and c not in (cols[0], cols[-1]):       # a column with a free row in it: its things share the whole height, still in their order
                mine = sorted(rows.index(spots[id(q)][1]) for q in column[c])
                k = mine.index(rows.index(r))
                top, low = (mine[k - 1] + mine[k] + 1) / 2 if k else 0, (mine[k] + mine[k + 1] + 1) / 2 if k + 1 < len(mine) else len(rows)
                y, free = self.Y + (top + low) / 2 * ch, (low - top) * ch
            free -= (.2 if alone else 2.4 if id(s) in stacked else .9) * u
            spec[id(s)] = [edge, free, y]
        cramped = any(edge and self.look(s) and free - self.caption(s, cw - 1.2 * u)["h"] < 3.95 * u for s in items for edge, free, _ in [spec[id(s)]])
        for s in items:
            (edge, free, y), c = spec[id(s)], spots[id(s)][0]
            grow, cap, side = SPACE.get(str(s.get("size")).casefold(), 1), self.caption(s, cw - 1.2 * u), None
            if cramped and edge and self.look(s):       # words beside a thing leave it more room, on the side where no arrow comes; and then beside all of them
                near = self.caption(s, max(4.6 * u, cw - min(free, .4 * cw) - 1.6 * u), most=3)
                if near["w"] + min(free, .4 * cw) + u < cw:
                    side, cap = "left" if c == cols[0] else "right", near
            size = min(free if side else free - cap["h"] - .35 * u, (.44 if side else .54) * cw if len(cols) > 1 else .5 * self.W, 8.4 * u * grow)
            spec[id(s)] = [side, cap, max(2.4 * u, size), self.X + (cols.index(c) + .5) * cw, y, None]
        for r in {round(v[4]) for v in spec.values()}:         # what stands in one row stands on one line, words too
            some = [s for s in items if round(spec[id(s)][4]) == r and not spec[id(s)][0] and self.look(s)]
            most = max([spec[id(s)][1]["h"] for s in some] + [0])
            for s in some:
                v = spec[id(s)]
                v[4] -= (most + .35 * u) / 2
                v[5] = v[4] + max(look_.h * min(spec[id(q)][2] / look_.w, spec[id(q)][2] / look_.h) for q in some for look_ in [self.look(q)]) / 2 + .35 * u
        for s in items:
            side, cap, size, x, y, line = spec[id(s)]
            if side:                                    # drawing and words together stand in the middle of their column
                x += (1 if side == "left" else -1) * (cap["w"] + .6 * u) / 2
            self.block(s, x, y, size, cw - 1.2 * u, cap, line=line, side=side)
        self.links()

    # ---- one after the other ------------------------------------------------------------------
    def between(self, items, loop=False):
        """The words that arrows between neighbours carry, and the arrows that are left over."""
        order, said, rest = {id(s): i for i, s in enumerate(items)}, {}, []
        for a in self.arrows:
            p, q = (self.named(a.get(k)) for k in ("from", "to"))
            i, j = order.get(id(p)), order.get(id(q))
            if i is not None and j is not None and (j == i + 1 or loop and i == len(items) - 1 and j == 0):
                said[j] = a
            elif i is None or j is None or i != j:
                rest.append(a)
        return said, rest

    def do_row(self, joined=True):
        items, u = self.things[:10], self.u
        if not items:
            return
        said, rest = self.between(items)
        n = max(len(items), min(8, int(scene.num(self.head.get("of"), 0) or 0)), 3 if len(items) == 1 else 0)
        if self.W < .95 * self.H:                       # a narrow board: one under the other, words beside
            each = self.H / n
            size = min(each * .62, .3 * self.W)
            for i, s in enumerate(items):
                cap = self.caption(s, self.W - size - 1.4 * u)
                y, x = self.Y + each * (i + .5), self.X + size / 2
                look = self.look(s) or things.Look(100, 100, [(things.ring(50, 50, 30), None, .12)])
                parts, art, _ = self.picture(look, x, y, size, size, s.get("tone"))
                words = self.say(cap, x + size / 2 + .8 * u, y - cap["h"] / 2, at="start")
                self.solid.append(art)
                self.stand(s, [art], (x, y))
                self.piece(s, parts + words)
        else:
            per = n if n <= 5 else math.ceil(n / 2)
            high, cw = self.H / math.ceil(n / per), self.W / per
            caps = [self.caption(s, cw - (1.1 if self.look(s) else 3.6) * u, (1.12 if per < 5 else 1) * u) for s in items]       # a card needs room for its edges, and the arrow beside it
            talk = max([self.wide(w, .84 * u) for a in said.values() for w in str(a.get("text") or "").split()] + [0])
            for r in range(math.ceil(len(items) / per)):
                some = items[r * per:(r + 1) * per]
                most = max(c["h"] for c in caps[r * per:(r + 1) * per])
                size = max(2.6 * u, min(cw * .6, cw - talk - 1.3 * u, high - most - (1.6 if n > per else .6) * u, 8.6 * u))
                tall = min(max(size, min(1.6 * size, size * max((k.h / k.w for s in some if (k := self.look(s))), default=1))), high - most - (1.6 if n > per else .6) * u)
                for c, s in enumerate(some):
                    c = per - 1 - c if r % 2 else c     # the second row runs back, so that each arrow stays short
                    y = self.Y + r * high + high / 2 - (most + .4 * u) / 2
                    self.block(s, self.X + (c + .5) * cw, y, size, cw - 1.1 * u, caps[items.index(s)], tall, y + tall / 2 + .4 * u)
        if joined:
            for i, s in enumerate(items[1:], 1):
                a, b = items[i - 1]["at_"], s["at_"]
                line = self.route(a, b, (0, .1, -.1))
                if line:
                    self.arrow(dict(said.get(i, {}), n=max(s["n"], said.get(i, s)["n"] if said.get(i, s)["n"] < s["n"] else s["n"]), i=0, k="arrow"), line, key=f"j{i}")
        else:
            rest = self.arrows
        self.links(rest)

    def around_ring(self, items, middle):
        """Places on an oval, the first one at the top, then as a clock goes."""
        u, n = self.u, max(len(items), min(8, int(scene.num(self.head.get("of"), 0) or 0)), 3)
        room = min(self.W * .27, 9.5 * u)
        caps = [self.caption(s, room) for s in items]
        most = max([c["h"] for c in caps] + [0])
        size = min((.27 if n < 5 else .22) * self.H, .16 * self.W, 7 * u)
        size = max(2.4 * u, min(size, self.H / (2 if n < 5 else 3) - most - (3.4 if middle else .9) * u))
        while n > 5 and size > 2.4 * u:                 # neighbours on the oval keep apart
            step, a = (self.H - size - most) / 2, 2 * math.pi / n
            if min(max(abs(step * (math.cos(a * i) - math.cos(a * (i + 1)))) - size - most - .5 * u, abs(.36 * self.W * (math.sin(a * i) - math.sin(a * (i + 1)))) - max(size, .6 * room)) for i in range(n)) > 0:
                break
            size -= .2 * u
        ry = (self.H - size - most - .35 * u) / 2
        rx = min((self.W - max([c["w"] for c in caps] + [size])) / 2, 2.05 * ry)
        cx, cy = self.X + self.W / 2, self.Y + size / 2 + ry
        turn = lambda i: math.radians(-90 + 360 * i / n)
        for i, s in enumerate(items):
            self.block(s, cx + rx * math.cos(turn(i)), cy + ry * math.sin(turn(i)), size, room, caps[i])
        if middle:                                      # as large as fits between what is above and below it; its words beside it, because there is room
            low = self.Y + size + .35 * u + caps[0]["h"] if caps else self.Y
            under = min([q["at_"]["rects"][0][1] for i, q in enumerate(items) if i and abs(q["at_"]["c"][0] - cx) < .62 * rx] + [self.Y + self.H])
            big, cap = min(under - low - 1.5 * u, 6 * u), self.caption(middle, .62 * rx - u)
            big = max(2.4 * u, big)
            if self.look(middle):
                self.block(middle, cx - (cap["w"] + .6 * u) / 2 * bool(cap["w"]), (low + under) / 2, big, room, cap, side="right")
            else:
                self.block(middle, cx, (low + under) / 2, big, room, cap)
        return cx, cy, rx, ry, turn, n

    def centre(self, first=False):
        """The thing in the middle, and the others."""
        mid = next((s for s in self.things if where(s.get("at")) == (1, 1) and s.get("at")), None)
        if mid is None and self.head.get("middle"):
            name = self.head["middle"]
            mid = self.names.get(str(name)) or dict(n=-1, i=0, key="middle", **(name if isinstance(name, dict) else dict(text=str(name))))
        if mid is None and first and self.things:
            mid = self.things[0]
        return mid, [s for s in self.things if s is not mid][:8]

    def do_cycle(self):
        mid, items = self.centre()
        if not items:
            return
        said, rest = self.between(items, True)
        cx, cy, rx, ry, turn, n = self.around_ring(items, mid)
        for i, s in enumerate(items):
            j = (i + 1) % n
            if j >= len(items):
                continue
            a, b, to = turn(i), turn(i + 1), items[j]
            line = [(cx + rx * math.cos(a + (b - a) * k / 60), cy + ry * math.sin(a + (b - a) * k / 60)) for k in range(61)]
            inside = lambda p, q: any(holds(grown(r, .4 * self.u), p) for r in q["at_"]["rects"])
            line = [p for p in line if not any(inside(p, q) for q in items)]
            if len(line) > 4 and len(items) > 1:
                late = to if j else s
                self.arrow(dict(said.get(j, {}), n=late["n"], i=0, k="arrow"), line, key=f"j{j}")
        self.links(rest)

    def do_hub(self):
        """One thing large in the middle, the others in a column on each side of it."""
        mid, items = self.centre(True)
        if not mid:
            return
        u, n = self.u, max(len(items), min(8, int(scene.num(self.head.get("of"), 0) or 0)), 2)
        rows, cw = math.ceil(n / 2), self.W * .32
        cap = self.caption(mid, .3 * self.W)
        self.block(mid, self.X + self.W / 2, self.Y + self.H / 2 - (cap["h"] + .35 * u) / 2, min(9 * u, .26 * self.W, self.H - cap["h"] - u), .3 * self.W, cap)
        for i, s in enumerate(items):
            left, deep = i % 2 == 0, rows if i % 2 == 0 else max(1, n - rows)
            size = min(self.H / rows - 1.1 * u, .4 * cw, 6 * u)
            cap = self.caption(s, cw - size - 1.4 * u, most=3)
            x = self.X + cap["w"] + .6 * u + size / 2 if left else self.X + self.W - cap["w"] - .6 * u - size / 2
            x = max(x, self.X + .5 * cw) if left else min(x, self.X + self.W - .5 * cw)
            self.block(s, x if self.look(s) else self.X + (.5 * cw if left else self.W - .5 * cw), self.Y + self.H * (i // 2 + .5) / deep, size, cw - u, cap if self.look(s) else None, side="left" if left else "right")
        spokes, rest = {}, []
        for a in self.arrows:
            p, q = (self.named(a.get(k)) for k in ("from", "to"))
            out = q if p is mid else p if q is mid else None
            if out is not None and id(out) not in spokes:
                spokes[id(out)] = (a, q is mid)
            else:
                rest.append(a)
        for s in items:
            a, back = spokes.get(id(s), (None, False))
            line = self.route(mid["at_"], s["at_"], (0, .08, -.08, .16, -.16))
            if line:
                self.arrow(dict(a or {}, n=max(s["n"], mid["n"]), i=0, k="arrow"), line[::-1] if back else line, None if a else "grey", bool(a) and a["k"] != "line", key=f"j{s['key']}")
        self.links(rest)

    def do_tree(self):
        items, u = self.things, self.u
        if not items:
            return
        up = {}
        for s in items:
            p = self.named(s.get("under")) if s.get("under") is not None else None
            up[id(s)] = p if p is not s else None
        rest = []
        for a in self.arrows:
            p, q = (self.named(a.get(k)) for k in ("from", "to"))
            if p and q and up[id(q)] is None and p is not q and items.index(p) < items.index(q):
                up[id(q)] = p
            elif not (p and q and up[id(q)] is p):
                rest.append(a)

        def deep(s, seen=()):
            p = up[id(s)]
            return 0 if p is None or id(s) in seen else 1 + deep(p, (*seen, id(s)))
        level = {id(s): deep(s) for s in items}
        kids = {id(s): [q for q in items if up[id(q)] is s and level[id(q)] == level[id(s)] + 1] for s in items}
        leaves = lambda s: sum(map(leaves, kids[id(s)])) or 1
        roots = [s for s in items if up[id(s)] is None]
        slot, high = self.W / sum(map(leaves, roots)), self.H / (max(level.values()) + 1)
        caps = {id(s): self.caption(s, slot * leaves(s) - .7 * u if slot * leaves(s) < 9 * u else 8.4 * u) for s in items}

        def put(s, x):
            wide_ = slot * leaves(s)
            r, cap = level[id(s)], caps[id(s)]
            size = max(1.9 * u, min(5.4 * u, slot * .8, high - max(c["h"] for c in caps.values()) - 1.7 * u))
            self.block(s, x + wide_ / 2, self.Y + r * high + size / 2, size, wide_ - .5 * u, cap)
            for q in kids[id(s)]:
                put(q, x)
                x += slot * leaves(q)
        x = self.X
        for s in roots:
            put(s, x)
            x += slot * leaves(s)
        for s in items:
            p = up[id(s)]
            if p is None:
                continue
            a, b = scene.around_all(p["at_"]["rects"]), scene.around_all(s["at_"]["rects"][:1])
            y0, y1, x0, x1 = a[3] + .2 * u, b[1] - .2 * u, p["at_"]["c"][0], s["at_"]["c"][0]
            mid = (y0 + y1) / 2
            line = scene.bezier((x0, y0), (x0, mid), (x1, mid), (x1, y1), 24)
            self.arrow(dict(n=s["n"], i=0, k="line"), line, "grey", False, key=f"j{s['key']}")
        self.links(rest)

    # ---- side by side --------------------------------------------------------------------------
    def do_compare(self):
        u = self.u
        side = None
        for s in self.things:                           # a part belongs to the side that came before it
            if "part" not in s and not s.get("values") and s["k"] != "row":
                side = s
            elif "part" in s and side:
                s.setdefault("of", side.get("id") or side.get("text"))
        lines = [s for s in self.things if s.get("values") or s.get("of") is not None or s["k"] == "row"]
        sides = [s for s in self.things if s not in lines][:3]
        if not sides:
            return
        lone = {}                                       # points that belong to one side only, paired up by their order
        for s in [s for s in lines if not s.get("values")]:
            side = next((i for i, q in enumerate(sides) if str(s.get("of")) in (str(q.get("id")), str(q.get("text")))), 0)
            lone.setdefault(side, []).append(s)
        table = [(s, None, None) for s in lines if s.get("values")] + [(s, side, i) for side, some in lone.items() for i, s in enumerate(some)]
        rows = max([len([1 for t in table if t[1] is None])] + [len([1 for t in table if t[1] is None]) + len(v) for v in lone.values()])
        plain_ = sum(t[1] is None for t in table)
        named = any(t[0].get("text") and t[1] is None for t in table)       # then a column in the middle says what is compared
        slot = self.W / (len(sides) + named)
        xs = [self.X + slot * (i + .5 + (named and i >= len(sides) / 2)) for i in range(len(sides))]
        caps = [self.caption(s, slot - u, 1.1 * u) for s in sides]
        head = min(.44 * self.H if rows else .8 * self.H, 7.4 * u + max(c["h"] for c in caps))
        size = max(2.6 * u, head - max(c["h"] for c in caps) - .5 * u)
        for s, x, cap in zip(sides, xs, caps):
            self.block(s, x, self.Y + size / 2, size, slot - u, cap)
        top = self.Y + head + .5 * u
        each = min((self.Y + self.H - top) / max(1, rows), 3.3 * u)
        for s, side, i in table:
            row = [t[0] for t in table if t[1] is None].index(s) if side is None else plain_ + i
            y, parts = top + each * (row + .5), []
            if side is None:
                parts.append(self.ink([[(self.X, y - each / 2), (self.X + self.W, y - each / 2)]], "grey", 1, 200, 0, True, a=.45, thin=True))
                if s.get("text"):
                    mid = self.X + slot * ((len(sides) + 1) // 2 + .5)
                    a, some = self.fit(s["text"], .84 * u, slot - .6 * u, 2, 500)
                    parts += self.write(mid, y, some, a, "grey", weight=500)
                best = s.get("best")
                best = next((i for i, q in enumerate(sides) if str(best) in (str(q.get("id")), str(q.get("text")), str(i + 1))), None)
                for j, (v, x) in enumerate(zip(s["values"] if isinstance(s["values"], list) else [s["values"]], xs)):
                    a, some = self.fit(str(v), 1.06 * u, slot - .8 * u, 2, 650)
                    parts += self.write(x, y, some, a, "lime" if j == best else "white", t=100 + 80 * j, weight=650)
            else:
                a, some = self.fit(s.get("text") or "", .95 * u, slot - .8 * u, 2, 550)
                parts += self.write(xs[side], y, some, a, s.get("tone") or "white", weight=550)
            self.piece(s, parts, "row")
        self.links()

    # ---- what lies on what -----------------------------------------------------------------------
    def do_layers(self):
        items, u = self.things, self.u
        n = max(len(items), min(8, int(scene.num(self.head.get("of"), 0) or 0)), 3)
        if self.head.get("round", re.search(r"(?i)\bcore\b|\bcent(?:er|re)\b", str(items[-1].get("text"))) if len(items) > 2 else None):         # what has a core is round
            return self.shells(items, n)
        weights = [max(.6, min(2.2, scene.num(s.get("h"), 1) or 1)) for s in items] + [1] * (n - len(items))
        high, y = min(self.H, 5 * u * n) / sum(weights), self.Y
        x0, x1 = self.X + .02 * self.W, self.X + .98 * self.W
        for i, s in enumerate(items):
            h, tone = high * weights[i], s.get("tone")
            box = [(x0, y), (x1, y), (x1, y + h), (x0, y + h), (x0, y)]
            parts = [self.area([box], tone or "white", (.2 if tone else .05 + .045 * (i % 2)), t=60), self.ink([[(x0, y), (x1, y), (x1, y + h), (x0, y + h), (x0, y)]], tone or "white", 2.2, 380)]
            look, x = self.look(s) if s.get("look") else None, x0 + u
            if look:
                size = min(h - .7 * u, 4 * u)
                more, art, _ = self.picture(look, x0 + .7 * u + size / 2, y + h / 2, size, size, tone, 160)
                parts, x = parts + more, x0 + 1.5 * u + size
            else:
                x = x0 + u
            sub = s.get("sub")
            name = self.caption(dict(text=s.get("text")), (x1 - x) * (.46 if sub else .9), 1.1 * u)
            parts += self.say(name, x, y + h / 2 - name["h"] / 2, at="start")
            if sub:
                a, rows = self.fit(sub, .86 * u, (x1 - x) * .46, 2, 500)
                parts += self.write(x1 - u, y + h / 2, rows, a, "grey", "end", 220, 500)
            self.stand(s, [(x0, y, x1, y + h)], ((x0 + x1) / 2, y + h / 2))
            self.piece(s, parts, "layer")
            y += h

    def shells(self, items, n):
        """Something round, cut open: the first layer is the outside."""
        r = min(self.H / 2, .3 * self.W)
        cx, cy, spots = self.X + self.W / 2, self.Y + self.H / 2, []
        thick = [max(.08, min(3, scene.num(s.get("h"), 1) or 1)) for s in items] + [1] * (n - len(items))
        for i, s in enumerate(items):
            tone, a, inner = s.get("tone"), r * sum(thick[i:]) / sum(thick), r * sum(thick[i + 1:]) / sum(thick)
            line = scene.arc(cx, cy, a, a, -115, 366, 120)
            parts = [self.area([scene.arc(cx, cy, a, a, 0, 360, 120)], tone or "white", .16 if tone else .07), self.ink([line], tone or "white", 2.6, 380)]
            turn = math.radians(60 if i == n - 1 else -55 + 50 * i / max(1, n - 2))        # each name lower than the one before, so that no lines cross
            mid = (a + inner) / 2 if i < n - 1 else a / 2
            spots.append(dict(s, p=(cx + mid * math.cos(turn), cy + mid * math.sin(turn)), body=parts, side="right"))
        self.callouts(spots, (cx - r, cy - r, cx + r, cy + r))

    def callouts(self, spots, body, even=True):
        """Names in a column on each side of a drawing, each with a thin line to its spot. The lines never cross: both sides are in the order of their spots."""
        u, x0, x1 = self.u, body[0], body[2]
        mid, gap = (x0 + x1) / 2, .55 * u
        side = {id(s): s.get("side") if s.get("side") in ("left", "right") else "left" if s["p"][0] < mid else "right" for s in spots if s.get("p")}
        free = [s for s in spots if not s.get("p")]
        for s in free:
            side[id(s)] = "left" if sum(v == "left" for v in side.values()) <= sum(v == "right" for v in side.values()) else "right"
        sure = {id(s) for s in spots if s.get("side")}
        while True:                                     # about as many on each side
            left, right = ([s for s in spots if side[id(s)] == v] for v in ("left", "right"))
            more, to = (left, "right") if len(left) > len(right) + 1 else (right, "left") if len(right) > len(left) + 1 else (None, None)
            move = [s for s in more or [] if s.get("p") and id(s) not in sure]
            if not move or not even:
                break
            side[id(min(move, key=lambda s: abs(s["p"][0] - mid)))] = to
            sure |= {id(s) for s in move if side[id(s)] == to}
        for name in ("left", "right"):
            some = sorted((s for s in spots if side[id(s)] == name), key=lambda s: s["p"][1] if s.get("p") else 1e9)
            if not some:
                continue
            room = (x0 - self.X if name == "left" else self.X + self.W - x1) - 2.2 * u
            size = 1.0
            while True:
                caps = [self.caption(s, room, size * u) for s in some]
                if sum(c["h"] for c in caps) + gap * (len(caps) - 1) <= self.H or size < .6:
                    break
                size -= .08
            ys, at = [], self.Y
            for s, c in zip(some, caps):                # each at the height of its spot, or as close as the one above lets it
                ys.append(max(at, (s["p"][1] if s.get("p") else at) - c["h"] / 2))
                at = ys[-1] + c["h"] + gap
            low = self.Y + self.H
            for i in reversed(range(len(ys))):
                ys[i] = min(ys[i], low - caps[i]["h"])
                low = ys[i] - gap
            x = x0 - 1.9 * u if name == "left" else x1 + 1.9 * u
            for s, c, y in zip(some, caps, ys):
                parts = list(s.get("body") or [])
                if s.get("p"):
                    a, d = (x + (.35 if name == "left" else -.35) * u, y + c["h"] / 2), .6 * u if name == "left" else -.6 * u
                    line = [a, (a[0] + d, a[1]), s["p"]]
                    parts += [self.ink([line], "grey", 1.8, 220, 60 + (240 if s.get("body") else 0), True, thin=True), self.area([scene.arc(*s["p"], .13 * u, .13 * u)], "lime" if s.get("key_") else "white", 1, 120, 40 + (240 if s.get("body") else 0))]
                    self.trail += scene.even(line, .3 * u)
                parts += self.say(c, x, y, "lime" if s.get("key_") else "white", "end" if name == "left" else "start", 200)
                self.piece(s, parts, "label")

    def do_parts(self):
        u, main = self.u, next((s for s in self.things if "part" not in s), None)
        names = [s for s in self.things if s is not main]
        if not main:
            return
        look = self.look(main)
        if not look:
            for s in names:
                s.setdefault("under", main.get("id") or main.get("text"))
            return self.do_hub()
        size = self.H * (.98 if names else .9)
        parts, art, put = self.picture(look, self.X + self.W / 2, self.Y + self.H / 2, .5 * self.W, size, main.get("tone"))
        self.body = look, put
        main["at_"] = dict(c=((art[0] + art[2]) / 2, (art[1] + art[3]) / 2), rects=[art])
        self.piece(main, parts)
        ox, oy = getattr(look, "origin", (0, 0))
        for s in names:
            v = s.get("part") or s.get("text")
            p = look.part(v) or look.part(s.get("text") or "")
            s["p"] = put((p[0] - ox, p[1] - oy) if isinstance(v, (list, tuple)) else p) if p else None
            s["side"] = s.get("side") or (where(s.get("at")) and {0: "left", 2: "right"}.get(where(s["at"])[0]))
        self.callouts(names, art)
        self.halo = dict(rim="ink")                     # words on arrows inside the drawing stand on its lines
        far = lambda a: (p := self.end(a.get("from"))) and (q := self.end(a.get("to"))) and math.dist(p["c"], q["c"]) > 4 * u
        self.links([a for a in self.arrows if main not in (self.named(a.get("from")), self.named(a.get("to"))) and far(a)])

    # ---- in time ---------------------------------------------------------------------------------------
    def do_timeline(self):
        items, u = self.things[:9], self.u
        n = max(len(items), min(9, int(scene.num(self.head.get("of"), 0) or 0)), 3)
        slot, y = self.W / n, self.Y + self.H / 2
        axis = [self.ink([[(self.X, y), (self.X + self.W, y)]], "grey", 3, 420), self.head_of([(self.X, y), (self.X + self.W, y)], "grey", 380)]
        self.pieces.append(dict(key="axis", n=-1, k="line", name="axis", parts=axis))
        two = n > 3                                     # above and below in turn, so that the words have room
        room = min(slot * (1.8 if two else 1) - .9 * u, 11 * u)
        for i, s in enumerate(items):
            x, up, tone = self.X + slot * (i + .5), not two or i % 2 == 0, s.get("tone")
            half = min(room, 2 * min(x - self.X, self.X + self.W - x))
            cap, look = self.caption(s, half), self.look(s)
            date = str(s.get("date") or s.get("when_") or "")
            a, rows = self.fit(date, 1.12 * u, half, 1, 700) if date else (u, [])
            stem = 1.1 * u
            free = self.H / 2 - stem - cap["h"] - (a * 1.22 + .2 * u if rows else 0) - .5 * u
            size = max(0, min(free, 5.4 * u, half)) if look else 0
            size = size if size > 1.7 * u else 0
            way = -1 if up else 1
            parts = [self.area([scene.arc(x, y, .3 * u, .3 * u)], tone or "lime", 1, 140), self.ink([[(x, y + way * .35 * u), (x, y + way * stem)]], "grey", 2, 140, 60)]
            order = [("date", a * 1.22 + .15 * u if rows else 0), ("cap", cap["h"] + .25 * u), ("art", size)]
            at = y + way * (stem + .15 * u)
            if up:                                      # from the axis upwards: words closest, so that the year is always next to its picture
                order = [("cap", cap["h"] + .1 * u), ("date", a * 1.22 + .15 * u if rows else 0), ("art", size)]
            for what, h in order:
                top = at - h if up else at
                if what == "date" and rows:
                    parts += self.write(x, top + a * .61, rows, a, tone or "lime", t=120, weight=700)
                elif what == "cap":
                    parts += self.say(cap, x, top)
                elif what == "art" and size:
                    parts += self.picture(look, x, top + size / 2 + (.1 * u if not up else 0), size, size, None, 200)[0]
                at += way * h
            self.stand(s, [(x - half / 2, min(y, at), x + half / 2, max(y, at))], (x, (y + at) / 2))
            self.piece(s, parts, "event")

    # ---- numbers ----------------------------------------------------------------------------------------
    def number(self, v):
        unit = str(self.head.get("unit") or "")
        sign = "-" if v < 0 else ""
        v, suffix = abs(v), ""
        if v >= 1e6:
            # Round to three significant digits first so that 999.9 million becomes 1B.
            millions = v / 1e6
            millions = round(millions, 2 - math.floor(math.log10(millions)))
            if millions >= 1e6:
                v, suffix = millions / 1e6, "T"
            elif millions >= 1e3:
                v, suffix = millions / 1e3, "B"
            else:
                v, suffix = millions, "M"
        text = (f"{v:,.0f}" if v >= 100 else f"{v:.3g}") + suffix
        if unit in ("$", "€", "£"):
            return sign + unit + text
        return sign + text + ("" if unit in ("", "%", "°") else " ") + unit

    def do_chart(self):
        u, numbers = self.u, self.head.get("numbers") is not False
        curves, marks, bars = [], [], None
        span = self.head.get("range") if isinstance(self.head.get("range"), list) and len(self.head["range"]) == 2 else [0, 10]
        for s in self.lines + [t for t in self.things if "value" in t]:
            s["key"] = f"c{s['n']}.{s['i']}"
            if s.get("value") is not None and scene.num(s["value"]) is not None:
                if bars is None:
                    bars = (dict(s, key="bars"), [])
                bars[1].append((str(s.get("text") or ""), [scene.num(s["value"])], s["n"], s))
            elif isinstance(s.get("data"), (list, dict)) and s["k"] not in ("line", "curve", "area"):
                rows = list(s["data"].items()) if isinstance(s["data"], dict) else [d if isinstance(d, (list, tuple)) else (d.get("text", d.get("label", "")), d.get("value")) if isinstance(d, dict) else ("", d) for d in s["data"]]
                rows = [(str(d[0]), [scene.num(str(v).replace(",", "").lstrip("$€£"), 0) for v in (d[1] if isinstance(d[1], (list, tuple)) else d[1:])], s["n"], s) for d in rows if len(d) > 1]
                bars = bars or (s, rows[:12])
            elif isinstance(s.get("points") or s.get("data"), list):
                pts = [p for p in map(scene.pair, s.get("points") or s["data"]) if p]
                if len(pts) > 1:
                    curves.append((s, sorted(pts) if not s.get("loop") else pts))
            elif s.get("fn") or s.get("curve"):
                run = diagram.formula(str(s.get("fn") or s["curve"]))
                pts = [(x, run(x)) for x in (scene.num(span[0], 0) + (scene.num(span[1], 10) - scene.num(span[0], 0)) * i / 120 for i in range(121))] if run else []
                pts = [p for p in pts if p[1] is not None]
                if len(pts) > 1:
                    curves.append((s, pts))
            else:
                marks.append(s)
        for s in marks:                                 # a point on a curve may leave out its height
            p = scene.pair(s.get("at"))
            x = scene.num(s.get("x")) if p is None else None
            if p is None and x is not None:
                line = next((c for q, c in curves if str(s.get("on")) in (str(q.get("id")), str(q.get("text")))), curves[0][1] if curves else None)
                y = scene.num(s.get("y"))
                if y is None and line:
                    near = sorted(line, key=lambda q: abs(q[0] - x))[:2]
                    (x0, y0), (x1, y1) = sorted(near) if len(near) > 1 else near * 2
                    y = y0 + (y1 - y0) * ((x - x0) / (x1 - x0) if x1 != x0 else 0)
                p = (x, y) if y is not None else None
            s["p_"] = p
        marks = [s for s in marks if s["p_"]]
        if curves and bars:                             # two pictures on one pair of axes: the one that came first stays
            curves, bars = (curves, None) if curves[0][0]["n"] < bars[0]["n"] else ([], bars)
        if len(curves) == 1:                            # a point a little beside the only curve is meant to be on it
            line = curves[0][1]
            for s in marks:
                x, y = s["p_"]
                over = next(((a, b) for a, b in zip(line, line[1:]) if a[0] <= x <= b[0] and a[0] < b[0]), None)
                if over and abs((on := over[0][1] + (over[1][1] - over[0][1]) * (x - over[0][0]) / (over[1][0] - over[0][0])) - y) < .18 * (max(p[1] for p in line) - min(p[1] for p in line)):
                    s["p_"] = x, on
        xs = [p[0] for _, c in curves for p in c] + [s["p_"][0] for s in marks]
        ys = [p[1] for _, c in curves for p in c] + [s["p_"][1] for s in marks] + [sum(v[1]) if len(v[1]) > 1 else v[1][0] for v in (bars[1] if bars else [])]
        if any(s.get("area") or s["k"] == "area" for s, _ in curves) or bars or ys and 0 < min(ys) < .4 * max(ys):
            ys = ys + [0]
        lo, hi = (min(ys), max(ys)) if ys else (0, 1)
        lo, hi = (lo, hi) if hi > lo else (lo - 1, hi + 1)
        steps = ticks(lo, hi) if ys and numbers else []
        hi = max(hi, steps[-1]) if steps else hi
        hi += .05 * (hi - lo)
        names = bars[0].get("names") if bars and isinstance(bars[0].get("names"), list) else []
        ends = [self.fit(s["text"], .95 * u, 7.6 * u, 2) if s.get("text") else (u, []) for s, _ in curves] + [self.fit(str(v), .95 * u, 7.6 * u, 2) for v in names]
        right = max([self.wide(r, a) for a, rows in ends for r in rows] + [0])
        left = max([self.wide(self.number(v), .74 * u, 500) for v in steps] + [0])
        title, below = self.head.get("y"), self.head.get("x")
        x0, x1 = self.X + (left + .6 * u if left else .3 * u), self.X + self.W - (right + .8 * u if right else .4 * u)
        y0, y1 = self.Y + (1.5 * u if title else .3 * u), self.Y + self.H - ((1.25 * u if numbers or bars else .3 * u) + (1.25 * u if below else 0)) - (1.1 * u if bars and any(len(self.wrap(b[0], .84 * u, (x1 - x0) / len(bars[1]) - .3 * u)) > 1 for b in bars[1]) else 0)
        a, b = (min(xs), max(xs)) if xs else (0, 1)
        b = b if b > a else a + 1
        px, py = lambda v: x0 + (v - a) / (b - a) * (x1 - x0), lambda v: y1 - (v - lo) / (hi - lo) * (y1 - y0)
        frame, base = [], py(max(lo, min(0, hi)) if lo < 0 else lo)
        for v in steps:
            if abs(py(v) - base) > 2:
                frame.append(self.ink([[(x0, py(v)), (x1, py(v))]], "grey", 1, 200, 0, True, a=.35, thin=True))
            frame += self.write(x0 - .4 * u, py(v), [self.number(v)], .74 * u, "grey", "end", weight=500)
        frame.append(self.ink([[(x0, base), (x1, base)]] + [[(x0, y0 - .2 * u), (x0, y1)]] * bool(curves) if not bars else [[(x0, base), (x1 - .5 * (x1 - x0) / len(bars[1]) + min(.31 * (x1 - x0) / len(bars[1]), 2.5 * u) + .3 * u, base)]], "white", 2.3, 300))
        if title:
            size, rows = self.fit(str(title), .84 * u, .7 * self.W, 1, 500)
            frame += self.write(self.X, self.Y + .5 * u, rows, size, "grey", "start", weight=500)
        if below:
            size, rows = self.fit(str(below), .84 * u, .7 * self.W, 1, 500)
            frame += self.write(x1, self.Y + self.H - .5 * u, rows, size, "grey", "end", weight=500)
        if curves and numbers:
            unit, self.head["unit"] = self.head.get("unit"), ""
            for v in ticks(a, b, 6):
                text = f"{v:.0f}" if v == int(v) else self.number(v)       # a year has no comma
                if self.X + self.W - (px(v) + self.wide(text, .74 * u) / 2) >= 0:
                    frame += self.write(px(v), y1 + .75 * u, [text], .74 * u, "grey", weight=500)
            self.head["unit"] = unit
        self.pieces.append(dict(key="axis", n=-1, k="line", name="axis", parts=frame))
        self.trail += scene.even([(x0, base), (x1, base)], .3 * u) + scene.even([(x0, y0), (x0, y1)], .3 * u)
        if bars:
            self.bars(bars, names, x0, x1, base, py, right)
        spots = []
        for i, ((s, pts), (size, rows)) in enumerate(zip(curves, ends)):
            tone = s.get("tone") or ("lime" if i == 0 else ("white", "blue", "amber", "violet")[(i - 1) % 4])
            line = [(px(x), py(y)) for x, y in (flowing(pts) if len(pts) < 24 else pts)]
            parts = [self.ink([line], tone, 3.4, 650, 60, True, dash=bool(s.get("dash")))]
            if s.get("area") or s["k"] == "area":
                parts.insert(0, self.area([[(line[0][0], base), *line, (line[-1][0], base)]], tone, .16, 420, 300))
            self.trail += scene.even(line, .3 * u)
            spots.append([s, parts, tone, size, rows, line[-1][1], line[-1][0]])
        for q in [q for q in spots if q[4] and q[6] < x1 - u]:         # one that ends early has its name wherever there is room beside its end
            q[1] += self.beside(dict(text=q[0]["text"]), q[6], q[5], q[2], lead=False)
            q[4] = []
        order, at = sorted((q for q in spots if q[4]), key=lambda q: q[5]), -1e9
        for q in order:                                 # the names stand at the ends of their lines, one under the other
            high = len(q[4]) * q[3] * 1.22
            q[5] = max(q[5], at + high / 2)
            at = q[5] + high / 2 + .2 * u
        over = at - (y1 + .3 * u)                       # not down among the numbers
        for q in order:
            q[1] += self.write(x1 + .5 * u, q[5] - max(0, over), q[4], q[3], q[2], "start", 420)
        for s, parts, *_ in spots:
            self.piece(s, parts, "curve")
        for s in marks:
            x, y, tone = px(s["p_"][0]), py(s["p_"][1]), s.get("tone") or "white"
            parts = [self.area([scene.arc(x, y, .28 * u, .28 * u)], tone, 1, 140)]
            if s.get("text"):
                parts += self.beside(s, x, y, tone)
            self.piece(s, parts, "mark")

    def beside(self, s, x, y, tone="white", away=.6, lead=True, size=None):
        """Words next to a spot, in the first direction that is free; further off with a thin line to it."""
        u, best = self.u, None
        for k, room in ((.9, 8.4 * u), (.8, 6 * u), (.72, 4.6 * u)):
            cap = self.caption(s, room, (size or u) * k, 3)
            w, h = cap["w"], cap["h"]
            for far in (away, 1.4, 2.4, 3.6, 5):
                for i, (dx, dy) in enumerate(((1, 0), (0, -1), (-1, 0), (0, 1), (.8, -.8), (-.8, -.8), (.8, .8), (-.8, .8))):
                    cx, cy = x + dx * (far * u + w / 2), y + dy * (far * u + h / 2)
                    bad = self.taken((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)) + .02 * i + .12 * far + .4 * (1 - k)
                    if lead and far > 1.5 and (best is None or bad < best[0]):       # its line must not run through other words either
                        bad += 8 * any(holds(r, (x + (cx - x) * t / 12, y + (cy - y) * t / 12)) for r in self.texts for t in range(13))
                    if best is None or bad < best[0]:
                        best = bad, cx, cy, cap, far, dx, dy
            if best[0] < 1.2:
                break
        _, cx, cy, cap, far, dx, dy = best
        parts = []
        if far > 1.5 and lead:
            r = cx - cap["w"] / 2, cy - cap["h"] / 2, cx + cap["w"] / 2, cy + cap["h"] / 2
            p = max(r[0] - .2 * u, min(r[2] + .2 * u, x)), max(r[1] - .1 * u, min(r[3] + .1 * u, y))
            q = (x + (p[0] - x) * .4 * u / (math.dist(p, (x, y)) or 1), y + (p[1] - y) * .4 * u / (math.dist(p, (x, y)) or 1))
            parts.append(self.ink([[p, q]], "grey", 1.8, 160, 80, True, thin=True))
        return parts + self.say(cap, cx, cy - cap["h"] / 2, tone, t=160)

    def bars(self, bars, names, x0, x1, base, py, right):
        u, (s, rows) = self.u, bars
        slot, key = (x1 - x0) / max(1, len(rows)), str(s.get("key_") or s.get("best") or "")
        width, most = min(.62 * slot, 5 * u), max(r[1][0] for r in rows)
        tones, groups = ["lime", "white", "blue", "amber"], {}
        for i, (name, v, n, own) in enumerate(rows):
            x, parts, pos = x0 + slot * (i + .5), [], 0
            for j, q in enumerate(v):
                y0, y1 = (py(pos), py(pos + q)) if len(v) > 1 else (base, py(q))
                pos += q
                tone = own.get("tone") if len(v) == 1 and own is not s else None
                tone = tone or (tones[j % 4] if len(v) > 1 else "lime" if (name == key if key else q == most) else "white")
                box = [(x - width / 2, y0), (x - width / 2, y1), (x + width / 2, y1), (x + width / 2, y0), (x - width / 2, y0)]
                parts += [self.area([box], "ink", 1, 300, 40 * i, grow=round(y0, 1)), self.area([box], tone, .8 if tone == "lime" else .22, 300, 40 * i, grow=round(y0, 1)), self.ink([box], tone, 2.2, 260, 40 * i, True)]
                if len(v) > 1 and i == len(rows) - 1 and j < len(names):
                    a, some = self.fit(str(names[j]), .95 * u, right, 2)
                    parts += self.write(x + width / 2 + .6 * u, (y0 + y1) / 2, some, a, tone, "start", 300)
            if len(v) == 1 and slot > 2 * u:
                parts += self.write(x, py(v[0]) + (-.62 if v[0] >= 0 else .62) * u, [self.number(v[0])], min(.95 * u, .95 * u * slot / max(slot, self.wide(self.number(v[0]), u) + .3 * u)), t=200 + 40 * i)
            size, some = self.fit(name, .84 * u, slot - .3 * u, 2, 500)
            parts += self.write(x, py(0) + .35 * u + len(some) * size * .61 if min(v) >= 0 else base + .35 * u + len(some) * size * .61, some, size, "grey", t=60 + 40 * i, weight=500)
            groups.setdefault((n, own.get("i", 0) if own is not s else 0), []).extend(parts)
        for (n, i), parts in groups.items():
            self.piece(dict(s, n=n), parts, "bars", f"b{n}.{i}")

    def do_pie(self):
        items = [s for s in self.things if (scene.num(s.get("value")) or 0) > 0]
        for s in self.lines:
            for i, d in enumerate(s.get("data") if isinstance(s.get("data"), list) else [], 1):
                if isinstance(d, (list, tuple)) and len(d) > 1 and scene.num(d[1]):
                    items.append(dict(text=str(d[0]), value=scene.num(d[1]), n=s["n"], i=i, key=f"p{s['n']}.{i}"))
        total = sum(scene.num(s["value"]) for s in items) or 1
        r = min(self.H / 2, .24 * self.W)
        cx, cy, turn, spots = self.X + self.W / 2, self.Y + self.H / 2, -90, []
        big = next((s for s in items if s.get("best") or s.get("tone")), max(items, key=lambda s: scene.num(s["value"]), default=None))
        for i, s in enumerate(items):
            part = 360 * scene.num(s["value"]) / total
            tone = s.get("tone") or ("lime" if s is big else "white")
            wedge = scene.arc(cx, cy, r, r, turn, part) + scene.arc(cx, cy, .52 * r, .52 * r, turn + part, -part)
            wedge.append(wedge[0])
            a = math.radians(turn + part / 2)
            share = f"{100 * scene.num(s['value']) / total:.0f}%"
            spots.append(dict(s, sub=" ".join(filter(None, [share, str(s.get("sub") or "")])), key_=s is big, p=(cx + .86 * r * math.cos(a), cy + .86 * r * math.sin(a)), body=[self.area([wedge], tone, .75 if s is big else .1 + .1 * (i % 3), t=60), self.ink([wedge], tone, 2.4, 300)]))
            turn += part
        self.callouts(spots, (cx - r, cy - r, cx + r, cy + r), len(spots) > 7)

    def do_waves(self):
        items, u = self.things + [dict(s, key=f"w{s['n']}") for s in self.lines], self.u
        for s in items:
            if not diagram.formula(str(s.get("fn") or s.get("curve") or "")):       # then the words say what it looks like
                said = f"{s.get('text')} {s.get('sub')}".casefold()
                s["fn"] = "0.06*sin(x)" if re.search(r"silen|quiet|result|nothing|flat", said) else "-sin(x)" if re.search(r"opposite|anti|invert|upside|mirror|flipped", said) else "sin(x)"
        n = max(len(items), 3)
        each, left = self.H / n, .27 * self.W
        for i, s in enumerate(items):
            y, parts = self.Y + each * (i + .5), []
            run = diagram.formula(str(s.get("fn") or s.get("curve") or "0*x"))
            x0, x1, top = self.X + left + 1.6 * u, self.X + self.W, max(1, max(abs(diagram.formula(str(q.get("fn") or q.get("curve") or "0*x"))(k / 8) or 0) for q in items if diagram.formula(str(q.get("fn") or q.get("curve") or "0*x")) for k in range(101)))
            tone = s.get("tone") or "white"
            line = [(x0 + (x1 - x0) * k / 200, y - .4 * each / top * ((run(12.566 * k / 200) if run else 0) or 0)) for k in range(201)]
            cap = self.caption(s, left)
            parts = [self.ink([[(x0, y), (x1, y)]], "grey", 1, 200, 0, True, a=.4, thin=True), self.ink([line], tone, 3.4, 600, 60, True)] + self.say(cap, self.X + left, y - cap["h"] / 2, tone, "end")
            if s.get("op"):
                parts += self.write(self.X + left - .5 * u, y - each / 2, [str(s["op"])[:1].replace("-", "−")], 1.7 * u, "white", weight=600)
            self.piece(s, parts, "wave")

    # ---- who says what to whom -------------------------------------------------------------------------------
    def do_talk(self):
        u, who = self.u, self.things[:6]
        if not who:
            return
        n = max(len(who), min(6, int(scene.num(self.head.get("of"), 0) or 0)), 2)
        slot = self.W / n
        caps = [self.caption(s, slot - .8 * u) for s in who]
        most = max(c["h"] for c in caps)
        said = [a for a in self.arrows if self.named(a.get("from")) in who and self.named(a.get("to")) in who and a.get("from") != a.get("to")]
        size = max(2.2 * u, min(5 * u, .26 * self.H, slot * .5))
        top = self.Y + size + .3 * u + most + .4 * u
        each = min((self.Y + self.H - top) / max(1, len(said)), 3.6 * u)
        low = top + each * max(1, len(said)) if said else self.Y + self.H
        for i, s in enumerate(who):
            x = self.X + slot * (i + .5)
            self.block(s, x, self.Y + size / 2, size, slot - .8 * u, caps[i])
            self.pieces[-1]["parts"].append(self.ink([[(x, top), (x, low)]], "grey", 1.8, 300, 200, True, dash=True))
            s["x_"] = x
        for i, a in enumerate(said):
            p, q = self.named(a["from"])["x_"], self.named(a["to"])["x_"]
            y, way = top + each * (i + .72), 1 if q > p else -1
            line = [(p + way * .25 * u, y), (q - way * .25 * u, y)]
            tone = a.get("tone") or "lime"
            parts = [self.ink([line], tone, 3, 280, dash=bool(a.get("dash")))] + [self.head_of(scene.even(line, 6), tone, 250)]
            if a.get("text"):
                size_, rows = self.fit(a["text"], .88 * u, abs(q - p) - 1.4 * u, 1 if each < 2.6 * u else 2)
                wd, hd = max(self.wide(r, size_) for r in rows) / 2 + .25 * u, len(rows) * size_ * .61
                x, yy = (p + q) / 2, y - .25 * u - hd
                if abs(q - p) > 1.5 * slot:             # over somebody else's line
                    parts.append(self.area([[(x - wd, yy - hd), (x + wd, yy - hd), (x + wd, yy + hd), (x - wd, yy + hd)]], "ink", 1, 100, 60))
                parts += self.write(x, yy, rows, size_, t=120)
            self.piece(a, parts, "arrow", f"a{a['n']}.{a['i']}")

    # ---- a circuit -------------------------------------------------------------------------------------------------
    def do_circuit(self):
        u, items = self.u, self.things[:8]
        n = max(len(items), 2 if len(items) < 2 else 0)
        sides = {1: "left", 2: "left right", 3: "left top right", 4: "left top right bottom", 5: "left top top right bottom", 6: "left top top right bottom bottom", 7: "left top top top right bottom bottom", 8: "left top top top right bottom bottom bottom"}[n].split()
        k, gaps, heads = .075 * u, {}, []
        off, most = 24 * k + .5 * u, lambda v, key: max([self.caption(s, 7 * u)[key] for s, q in zip(items, sides) if q == v] + [0])
        x0, x1 = self.X + off + max(most("left", "w"), most("right", "w")), self.X + self.W - off - max(most("left", "w"), most("right", "w"))
        y0, y1 = self.Y + off + most("top", "h"), self.Y + self.H - (off + most("bottom", "h") if "bottom" in sides else .8 * u)
        w = min(x1 - x0, 1.9 * (y1 - y0))
        x0, x1 = (x0 + x1 - w) / 2, (x0 + x1 + w) / 2
        for i, s in enumerate(items):
            side = sides[i]
            j, m = [q for q in range(n) if sides[q] == side].index(i), sides.count(side)
            f = (j + 1) / (m + 1)
            turn = dict(left=-90, top=0, right=90, bottom=180)[side]
            cx, cy = dict(left=(x0, y1 - (y1 - y0) * f), top=(x0 + (x1 - x0) * f, y0), right=(x1, y0 + (y1 - y0) * f), bottom=(x1 - (x1 - x0) * f, y1))[side]
            c, z = round(math.cos(math.radians(turn))), round(math.sin(math.radians(turn)))
            put = lambda p: (cx + ((p[0] - 50) * c - p[1] * z) * k, cy + ((p[0] - 50) * z + p[1] * c) * k)
            sym, tone = things.symbol(s.get("look") or s.get("text") or ""), s.get("tone") or "white"
            a, b, lines = sym or (24, 76, [(things.slab(24, -16, 52, 32, 4), .1)])
            parts = []
            for d, full in lines:
                got = [[put(p) for p in line] for line in scene.svg(d)]
                parts += ([self.area(got, tone, full, t=80)] if full else []) + [self.ink(got, tone, 2.8, 300, 0, True)]
            gaps.setdefault(side, []).append(((cx, cy), (b - a) / 2 * k))
            cap = self.caption(s, 7 * u)
            if side in ("top", "bottom"):
                parts += self.say(cap, cx, cy - off - cap["h"] if side == "top" else cy + off)
            else:
                parts += self.say(cap, cx - off if side == "left" else cx + off, cy - cap["h"] / 2, at="end" if side == "left" else "start")
            self.stand(s, [(cx - 26 * k, cy - 26 * k, cx + 26 * k, cy + 26 * k)], (cx, cy))
            self.solid.append(s["at_"]["rects"][0])
            self.piece(s, parts, "part")
        wires = []
        for side, a, b in (("left", (x0, y1), (x0, y0)), ("top", (x0, y0), (x1, y0)), ("right", (x1, y0), (x1, y1)), ("bottom", (x1, y1), (x0, y1))):
            long, at, run = math.dist(a, b), 0, lambda d: (a[0] + (b[0] - a[0]) * d / long, a[1] + (b[1] - a[1]) * d / long)
            for c_, half in sorted(gaps.get(side, []), key=lambda g: math.dist(a, g[0])):
                d = math.dist(a, c_)
                wires.append([run(at), run(d - half)])
                at = d + half
            wires.append([run(at), run(long)])
            heads.append((run(long / 2 if side not in gaps else (at + long) / 2 + .1 * u), (b[0] - a[0], b[1] - a[1])))
        chain = []                                      # one stroke around, not eight
        for w_ in wires:
            if chain and math.dist(chain[-1][-1], w_[0]) < 1:
                chain[-1].append(w_[1])
            else:
                chain.append(list(w_))
        self.pieces.insert(0, dict(key="wire", n=-1, k="line", name="wire", parts=[self.ink(chain, "white", 2.6, 600)]))
        flow = next((a for a in self.arrows), None)
        if flow:
            size, parts = .62 * u, []
            for (x, y), (dx, dy) in heads:
                d = math.hypot(dx, dy)
                parts.append(self.head_of([(x - dx / d * u, y - dy / d * u), (x + dx / d * .3 * u, y + dy / d * .3 * u)], "lime", 0, .72 * u))
            if flow.get("text"):
                size, rows = self.fit(flow["text"], u, x1 - x0 - 5 * u, 3)
                parts += self.write((x0 + x1) / 2, (y0 + y1) / 2, rows, size, "lime")
            self.piece(flow, parts, "arrow", f"a{flow['n']}")

    # ---- a neural network ---------------------------------------------------------------------------------------------
    def do_net(self):
        u, items = self.u, self.things[:7]
        if not items:
            return
        n = max(len(items), min(7, int(scene.num(self.head.get("of"), 0) or 0)), 3)
        slot = self.W / n
        caps = [self.caption(s, slot - .7 * u) for s in items]
        most = max(c["h"] for c in caps)
        order = {id(s): i for i, s in enumerate(items)}
        back = next((a for a in self.arrows if order.get(id(self.named(a.get("to"))), 9) < order.get(id(self.named(a.get("from"))), -1)), None)
        over = 3.3 * u if back else 0
        self.Y, high = self.Y + over, self.H - most - .6 * u - over
        count = [max(1, min(6, int(scene.num(s.get("count"), 0) or scene.num(s.get("size"), 0) or 3))) for s in items]
        gap = high / max(3, max(count))
        r, columns = min(.34 * gap, 1.25 * u), []
        for i, s in enumerate(items):
            x, tone = self.X + slot * (i + .5), s.get("tone") or "white"
            dots = [(x, self.Y + high / 2 + (j - (count[i] - 1) / 2) * gap) for j in range(count[i])]
            columns.append(dots)
            parts = []
            if i:
                ends = [[(a[0] + r * 1.15, a[1]), (b[0] - r * 1.15, b[1])] for a in columns[i - 1] for b in dots]
                parts.append(self.ink(ends, "grey", 1.5, 420, 0, True, a=.75, thin=True))
            circles = [scene.arc(*d, r, r, -115, 368) for d in dots]
            parts += [self.area(circles, tone, .8 if tone == "lime" else .14, t=160), self.ink(circles, tone, 2.6, 320, 100)]
            parts += self.say(caps[i], x, self.Y + high + .6 * u, t=260)
            self.stand(s, [(x - r, dots[0][1] - r, x + r, dots[-1][1] + r)], (x, self.Y + high / 2))
            self.piece(s, parts, "layer")
        self.solid += [s["at_"]["rects"][0] for s in items]
        if back:
            p, q = columns[order[id(self.named(back["from"]))]][0], columns[order[id(self.named(back["to"]))]][0]
            y, c = self.Y - 1.1 * u, 1.2 * u
            line = [(p[0], p[1] - r - .4 * u), (p[0], y + c)] + scene.bezier((p[0], y + c), (p[0], y), (p[0] - c, y))[1:] + [(q[0] + c, y)] + scene.bezier((q[0] + c, y), (q[0], y), (q[0], y + c))[1:] + [(q[0], q[1] - r - .4 * u)]
            tone = back.get("tone") or "lime"
            parts = [self.ink([line], tone, 3, 500), self.head_of(scene.even(line, 6), tone, 470)]
            if back.get("text"):
                size, rows = self.fit(back["text"], .9 * u, abs(p[0] - q[0]) - 4 * u, 1)
                parts += self.write((p[0] + q[0]) / 2, y - .8 * u, rows, size, t=300)
            self.piece(back, parts, "arrow", f"a{back['n']}")

    # ---- places on the earth ---------------------------------------------------------------------------------------------
    def do_map(self):
        u, items = self.u, [s for s in self.things if scene.pair(s.get("at"))]
        spots = [(s, *scene.pair(s["at"])) for s in items]
        for s in self.things:
            if s not in items and scene.num(s.get("lat")) is not None and scene.num(s.get("lon")) is not None:
                spots.append((s, scene.num(s["lat"]), scene.num(s["lon"])))
        view = self.head.get("view")
        if isinstance(view, list) and len(view) == 4 and all(scene.num(v) is not None for v in view):
            la0, lo0, la1, lo1 = map(scene.num, view)
        elif spots:
            la0, la1, lo0, lo1 = min(s[1] for s in spots), max(s[1] for s in spots), min(s[2] for s in spots), max(s[2] for s in spots)
        else:
            la0, la1, lo0, lo1 = -40, 65, -120, 140
        squash = math.cos(math.radians(max(-75, min(75, (la0 + la1) / 2))))
        high, wide_ = max(la1 - la0, 2.4) * 1.5, max(lo1 - lo0, 2.4) * squash * 1.45
        k = min(self.H / high, self.W / wide_)
        w, h = self.W, self.H
        cla, clo = (la0 + la1) / 2, (lo0 + lo1) / 2
        x0, y0 = self.X, self.Y
        px, py = lambda lon: x0 + w / 2 + (lon - clo) * squash * k, lambda lat: y0 + h / 2 - (lat - cla) * k
        frame, land = (x0, y0, x0 + w, y0 + h), things.land()
        fills, coast, lines = [], [], []
        for ring in land["land"]:
            pts = [(px(x), py(y)) for x, y in ring]
            b = scene.bounds(pts)
            if b[2] < frame[0] or b[0] > frame[2] or b[3] < frame[1] or b[1] > frame[3]:
                continue
            fills.append(clip(pts, frame))
            coast += open_(pts + pts[:1], frame)
        for line in land["borders"]:
            lines += open_([(px(x), py(y)) for x, y in line], frame)
        fills = [f for f in fills if len(f) > 2]
        parts = ([self.area(fills, "white", .1, 300, 120)] if fills else []) + ([self.ink([c for c in coast if len(c) > 1], "white", 1.9, 600, 0, True)] if coast else []) + ([self.ink([c for c in lines if len(c) > 1], "grey", 1.2, 400, 200, True, a=.6, thin=True)] if lines else [])
        parts.append(self.ink([scene.round_box(x0, y0, w, h, .3 * u)], "grey", 1.6, 300, 0, True, a=.5, thin=True))
        self.pieces.append(dict(key="land", n=-1, k="line", name="land", parts=parts))
        self.X, self.Y, self.W, self.H, self.halo = x0 + .4 * u, y0 + .4 * u, w - .8 * u, h - .8 * u, dict(rim="ink")
        for s, lat, lon in spots:
            p = px(lon), py(lat)
            self.stand(s, [grown((*p, *p), .3 * u)], p)
            self.solid.append(s["at_"]["rects"][0])
        self.links()
        for s, lat, lon in spots:
            x, y = s["at_"]["c"]
            tone = s.get("tone") or "lime"
            self.piece(s, [self.area([scene.arc(x, y, .34 * u, .34 * u)], tone, 1, 140), self.ink([scene.arc(x, y, .34 * u, .34 * u)], "ink", 1.4, 120, 60, True)] + self.beside(dict(s, sub=s.get("sub")), x, y), "place")

    # ---- a room from above -----------------------------------------------------------------------------------------------------
    def do_plan(self):
        u, size = self.u, self.head.get("room") or self.head.get("size")
        size = scene.pair(size) or (5, 4)
        rw, rh = max(1.5, min(30, size[0])), max(1.5, min(30, size[1]))
        k = min((self.W - 5.4 * u) / rw, (self.H - 2.6 * u) / rh)
        x0, y0 = self.X + (self.W - rw * k) / 2 + .8 * u, self.Y + 1.6 * u + (self.H - 2.6 * u - rh * k) / 2
        x1, y1, wall = x0 + rw * k, y0 + rh * k, .22 * u
        holes, items, taken = [], [], []
        for s in self.things:
            kind = things.plain(s["k"] if s["k"] in ("door", "window") else s.get("look") or s.get("text") or "")
            if kind in ("room", "wall", "walls", "floor", "ceiling", "living room", "bedroom", "kitchen", "office"):
                continue
            if "door" in kind.split() or "window" in kind.split() or "windows" in kind.split():
                holes.append((s, "door" if "door" in kind.split() else "window"))
            else:
                items.append(s)
        cuts = {v: [] for v in ("top", "right", "bottom", "left")}
        for s, kind in holes:
            words = things.plain(f"{s.get('wall') or ''} {s.get('at') if isinstance(s.get('at'), str) else ''}").split()
            side = next((v for v in words if v in cuts), "top")
            along, long = rw if side in ("top", "bottom") else rh, min(scene.num(s.get("w"), .9 if kind == "door" else 1.6), 3)
            rest = [v for v in words if v != side]
            f = scene.num(s.get("along"), None)
            f = f / 100 if f is not None else .5 if not rest else (.22 if rest[0] in ("left", "top") else .78 if rest[0] in ("right", "bottom") else .5)
            a = max(.15, min(along - long - .15, f * along - long / 2))
            cuts[side].append((a, a + long))
            at = dict(top=lambda d, o: (x0 + d * k, y0 - o), bottom=lambda d, o: (x0 + d * k, y1 + o), left=lambda d, o: (x0 - o, y0 + d * k), right=lambda d, o: (x1 + o, y0 + d * k))[side]
            if kind == "door":
                hinge, swing = at(a, 0), long * k
                turn = dict(top=(0, 90), bottom=(-90, 90), left=(0, 90), right=(90, 90))[side]
                sweep = scene.arc(*hinge, swing, swing, *turn)
                parts = [self.ink([sweep], "grey", 1.8, 240, 60, True, thin=True), self.ink([[hinge, sweep[-1 if side in ("top", "right") else 0]]], "white", 2.6, 200, 0, True)]
                r = dict(top=(a, 0, a + long, long), bottom=(a, rh - long, a + long, rh), left=(0, a, long, a + long), right=(rw - long, a, rw, a + long))[side]
                taken.append(r)
            else:
                parts = [self.ink([[at(a, o), at(a + long, o)] for o in (-wall, 0, wall)], "blue", 2, 240, 0, True)]
            c = at(a + long / 2, 0)
            self.stand(s, [grown((*c, *c), .3 * u)], c)
            self.piece(s, parts, "opening")
        walls = []
        for side, a, b in (("top", (x0, y0), (x1, y0)), ("right", (x1, y0), (x1, y1)), ("bottom", (x0, y1), (x1, y1)), ("left", (x0, y0), (x0, y1))):
            along, at = rw if side in ("top", "bottom") else rh, 0
            run = lambda d: (a[0] + (b[0] - a[0]) * d / along, a[1] + (b[1] - a[1]) * d / along)
            for c, d in sorted(cuts[side]):
                walls.append([run(at), run(max(at, c))])
                at = d
            walls.append([run(at), run(along)])
        frame = [self.area([[(x0, y0), (x1, y0), (x1, y1), (x0, y1)]], "white", .04), self.ink([v for v in walls if math.dist(*v) > 1], "white", 5.5, 500, 0, True)]
        metres = lambda v: f"{v:g} m"
        frame += self.write((x0 + x1) / 2, y0 - .95 * u, [metres(rw)], .8 * u, "grey", weight=500) + self.write(x0 - .7 * u, (y0 + y1) / 2, [metres(rh)], .8 * u, "grey", "end", weight=500)
        self.pieces.insert(0, dict(key="room", n=-1, k="line", name="room", parts=frame))
        placed = []
        for s in sorted(items, key=lambda s: things.piece(s.get("look") or s.get("text") or "") != "rug"):
            kind = things.piece(s.get("look") or s.get("text") or "")
            w, h = things.FURNITURE.get(kind, (1.0, .6))
            w, h = scene.num(s.get("w"), w), scene.num(s.get("h"), h)
            if w > 12 or h > 12:                        # given in centimetres
                w, h = w / 100, h / 100
            spot, words = scene.pair(s.get("at")), things.plain(s.get("at")).split() if isinstance(s.get("at"), str) else []
            side = next((v for v in words if v in cuts), None)
            face = s.get("wall") if s.get("wall") in cuts else side
            if face in ("left", "right") and "w" not in s and "h" not in s or face in ("left", "right") and w > h and kind not in (None, "bed"):
                w, h = min(w, h), max(w, h)
            if kind == "bed" and "h" not in s and face in ("left", "right"):
                w, h = max(w, h), min(w, h)
            w, h = min(w, rw - .1), min(h, rh - .1)
            col, row = where(s.get("at")) or (1, 1) if not spot else (1, 1)
            m = .08
            x, y = ((m, (rw - w) / 2, rw - w - m)[col], (m, (rh - h) / 2, rh - h - m)[row]) if not spot else (min(rw - w - m, max(m, spot[0] - w / 2)), min(rh - h - m, max(m, spot[1] - h / 2)))
            if kind != "rug":                           # nothing stands in anything else: the nearest free place, along the same wall first
                clear = lambda a, b: not any(scene.overlap((a, b, a + w, b + h), o, .06) for o in taken)
                if not clear(x, y):
                    tries = [(m + (rw - w - 2 * m) * i / 30, m + (rh - h - 2 * m) * j / 30) for i in range(31) for j in range(31)]
                    far = lambda p: (abs(p[0] - x) * (4 if face in ("left", "right") else 1) + abs(p[1] - y) * (4 if face in ("top", "bottom") else 1))
                    x, y = min((p for p in tries if clear(*p)), key=far, default=(x, y))
                taken.append((x, y, x + w, y + h))
            tone = s.get("tone") or ("grey" if kind == "rug" else "white")
            face = face or ("bottom" if y + h / 2 > rh * .6 and kind in ("sofa", "armchair") else "top")
            parts = []
            for lines, full in things.above(kind, w, h, face):
                got = [[(x0 + (x + a) * k, y0 + (y + b) * k) for a, b in line] for line in lines]
                parts += ([self.area(got, tone, full, t=60)] if full else []) + [self.ink(got, tone, 2.1, 280, 0, True)]
            r = (x0 + x * k, y0 + y * k, x0 + (x + w) * k, y0 + (y + h) * k)
            seat = scene.bounds(got[0]) if kind in ("sofa", "armchair") else r        # its name goes on the seat, not across the seam
            self.solid += [r] if kind != "rug" else []
            self.stand(s, [r], ((r[0] + r[2]) / 2, (r[1] + r[3]) / 2))
            placed.append((s, parts, r, kind, seat))
        self.X, self.Y, self.W, self.H = x0 + .2 * u, y0 + .2 * u, x1 - x0 - .4 * u, y1 - y0 - .4 * u
        self.links()
        for s, parts, r, kind, seat in placed:
            if s.get("text"):
                a, rows = self.fit(s["text"], .86 * u, seat[2] - seat[0] - .4 * u, 2)
                if len(rows) * a * 1.22 < .8 * (seat[3] - seat[1]) and max(self.wide(v, a) for v in rows) < .88 * (seat[2] - seat[0]) and a > .66 * u and kind not in ("tv", "plant", "lamp", "shelf", "bed", "stove", "rug"):
                    parts += self.write((seat[0] + seat[2]) / 2, (seat[1] + seat[3]) / 2, rows, a, rim="ink")
                else:
                    parts += self.next_to(s["text"], r)
            self.piece(s, parts, "furniture")

    def next_to(self, text, r):
        """Words along the edge of something, outside it."""
        u, best = self.u, None
        for size, room in ((.82 * u, 6 * u), (.76 * u, 4 * u), (.7 * u, 3 * u)):
            a, rows = self.fit(text, size, room, 2)
            w, h = max(self.wide(v, a) for v in rows), len(rows) * a * 1.22
            mx, my, g = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2, .3 * u
            for i, (x, y) in enumerate(((mx, r[3] + g + h / 2), (mx, r[1] - g - h / 2), (r[2] + g + w / 2, my), (r[0] - g - w / 2, my), (r[0] + w / 2, r[3] + g + h / 2), (r[2] - w / 2, r[3] + g + h / 2), (r[0] + w / 2, r[1] - g - h / 2), (r[2] - w / 2, r[1] - g - h / 2), (mx, my))):
                bad = self.taken((x - w / 2, y - h / 2, x + w / 2, y + h / 2)) + .03 * i + (1 - size / u)
                if best is None or bad < best[0]:
                    best = bad, x, y, rows, a
            if best[0] < 1:
                break
        return self.write(*best[1:3], best[3], best[4], t=140)

    # ---- games --------------------------------------------------------------------------------------------------------------------
    def do_chess(self):
        u, fen = self.u, str(self.head.get("fen") or "").split(" ")[0] or "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR"
        notes = [s for s in self.things + ([self.note] if self.note else []) + self.arrows + self.around if s.get("text")]
        under = bool(notes) and self.W < 1.35 * self.H          # a narrow board: the words go below the squares
        e = min((.66 if under else 1) * self.H - .9 * u, self.W - 1.8 * u) / 8
        x0 = self.X + (.9 * u if notes else (self.W - 8 * e) / 2)
        y0 = self.Y
        at = lambda sq: (x0 + (ord(sq[0]) - 96.5) * e, y0 + (8.5 - int(sq[1])) * e)
        square = lambda v: v if (v := things.plain(v).replace(" ", "")[-2:]) and len(v) == 2 and v[0] in "abcdefgh" and v[1] in "12345678" else None
        dark = [[(x0 + c * e, y0 + r * e), (x0 + (c + 1) * e, y0 + r * e), (x0 + (c + 1) * e, y0 + (r + 1) * e), (x0 + c * e, y0 + (r + 1) * e)] for r in range(8) for c in range(8)]
        frame = [self.area([q for i, q in enumerate(dark) if (i // 8 + i % 8) % 2 == 0], "white", .3, 260, 60), self.area([q for i, q in enumerate(dark) if (i // 8 + i % 8) % 2], "white", .1, 260, 60), self.ink([[(x0, y0), (x0 + 8 * e, y0), (x0 + 8 * e, y0 + 8 * e), (x0, y0 + 8 * e), (x0, y0)]], "white", 2.4, 400, 0, True)]
        for i in range(8):
            frame += self.write(x0 + (i + .5) * e, y0 + 8 * e + .55 * u, ["abcdefgh"[i]], .66 * u, "grey", weight=500) + self.write(x0 - .5 * u, y0 + (i + .5) * e, [str(8 - i)], .66 * u, "grey", weight=500)
        glyph = dict(k="♚", q="♛", r="♜", b="♝", n="♞", p="♟")
        for r, row in enumerate(fen.split("/")[:8]):
            c = 0
            for ch in row:
                if ch.isdigit():
                    c += int(ch)
                elif ch.casefold() in glyph and c < 8:
                    own = ch.isupper()
                    frame.append(dict(k="text", v=glyph[ch.casefold()] + "\ufe0e", x=round(x0 + (c + .5) * e, 1), y=round(y0 + (r + .5) * e + .3 * e, 1), s=round(.84 * e, 1), c="white" if own else "ink", rim="ink" if own else "white", at="middle", b=400, f="chess", w=round(.8 * e, 1), t=160 + 12 * r, ms=160))
                    c += 1
        self.pieces.append(dict(key="board", n=-1, k="squares", name="squares", parts=frame))
        for a in self.arrows:
            p, q = square(a.get("from")), square(a.get("to"))
            if p and q and p != q:
                (ax, ay), (bx, by) = at(p), at(q)
                d = math.dist((ax, ay), (bx, by))
                line = scene.even([(ax + (bx - ax) * .3 * e / d, ay + (by - ay) * .3 * e / d), (bx - (bx - ax) * .16 * e / d, by - (by - ay) * .16 * e / d)], 8)
                tone = a.get("tone") or "lime"
                self.piece(a, [self.ink([line], tone, 5, 260, 0, True), self.head_of(line, tone, 230, .4 * e)], "arrow", f"a{a['n']}")
        for s in self.around:
            sq = square(s.get("on") or s.get("at") or "")
            if sq:
                (x, y), tone = at(sq), s.get("tone") or "red"
                box = scene.round_box(x - .47 * e, y - .47 * e, .94 * e, .94 * e, .12 * e)
                self.piece(s, [self.area([box], tone, .22), self.ink([box], tone, 3.6, 260, 0, True)], "ring", f"o{s['n']}")
        self.around = []
        room, x = (self.W - .9 * u, x0) if under else (self.X + self.W - (x0 + 8 * e + 1.6 * u), x0 + 8 * e + 1.6 * u)
        caps = [self.caption(s, room, 1.05 * u, 4) for s in sorted(notes, key=lambda s: s["n"])]
        space = self.H - 8 * e - 1.4 * u if under else 8 * e
        gap = max(.25 * u, min(u, (space - sum(c["h"] for c in caps)) / max(1, len(caps))))
        while sum(c["h"] for c in caps) + gap * (len(caps) - 1) > space and caps[0]["a"] > .55 * u:       # a model that wrote a whole page
            caps = [self.caption(s, room, .93 * caps[0]["a"], 4) for s in sorted(notes, key=lambda s: s["n"])]
        high = sum(c["h"] for c in caps) + gap * (len(caps) - 1)
        y = y0 + 8 * e + 1.4 * u if under else y0 + max(0, (8 * e - high) / 2)
        for s, c in zip(sorted(notes, key=lambda s: s["n"]), caps):
            tone = s.get("tone") or ("lime" if s in self.arrows else "white")
            self.piece(s, self.say(c, x, y, tone, "start"), "text", f"n{s['n']}")
            y += c["h"] + gap

    def do_pitch(self):
        """Half a football pitch from above, the goal at the top. Places: the first number runs from 0 at the halfway line to 100 at the goal line, the second from 0 to 100 across."""
        u, k = self.u, min((self.H - .4 * self.u) / 60, .8 * self.W / 68)
        x0, y0 = self.X + (self.W - 68 * k) / 2, self.Y + .4 * u + 2.4 * k
        put = lambda up, across: (x0 + across * k, y0 + (52.5 - up) * k)          # metres from the halfway line, and from the left
        spot = lambda p: put(52.5 * p[0] / 100, 68 * p[1] / 100)
        box = lambda d, half: [put(52.5, 34 - half), put(52.5 - d, 34 - half), put(52.5 - d, 34 + half), put(52.5, 34 + half)]
        low = y0 + 57 * k
        frame = [self.area([[(x0, y0), (x0 + 68 * k, y0), (x0 + 68 * k, low), (x0, low)]], "white", .06),
                 self.ink([[(x0, low), (x0, y0), (x0 + 68 * k, y0), (x0 + 68 * k, low)], [put(0, 0), put(0, 68)], scene.arc(*put(0, 34), 9.15 * k, 9.15 * k, 180, 180), box(16.5, 20.15), box(5.5, 9.16), scene.arc(*put(41.5, 34), 9.15 * k, 9.15 * k, 37, 106)], "grey", 2, 600, 0, True),
                 self.ink([[put(52.5, 30.34), put(54.6, 30.34), put(54.6, 37.66), put(52.5, 37.66)]], "white", 3, 300, 200, True)]
        self.pieces.append(dict(key="pitch", n=-1, k="line", name="pitch", parts=frame))
        self.halo, items, lines = dict(rim="ink"), [], [a for a in self.arrows if a.get("from") is None]
        self.arrows = [a for a in self.arrows if a.get("from") is not None]
        for s in self.things:
            p, kind = scene.pair(s.get("at")), "ball" if "ball" in (s["k"], things.plain(s.get("look") or ""), things.plain(s.get("text") or "")) else "player"
            if p is None and scene.num(s.get("x")) is not None:
                lines.append(s)
                continue
            if kind == "ball" and any(k == "ball" for *_, k in items):      # there is only one
                continue
            c, r = spot((max(-6, min(100, p[0])), max(3, min(97, p[1])))) if p else spot((50, 50)), (.5 if kind == "ball" else .86) * u
            for step in range(1, 40):                   # nobody stands on somebody else: a step to the side, level with where he was
                if all(math.dist(c, q) > 1.05 * (r + o) for _, q, o, _ in items):
                    break
                c = (c[0] + (step if step % 2 else -step) * .4 * u, c[1])
            self.stand(s, [grown((*c, *c), r)], c)
            self.solid.append(s["at_"]["rects"][0])
            items.append((s, c, r, kind))
        for s in lines:
            at = scene.pair(s.get("at"))
            v = scene.num(s.get("x"), at[0] if at else None)
            if v is None:
                continue
            y, tone = spot((v, 0))[1], s.get("tone") or "lime"
            line = [(x0 - .6 * u, y), (x0 + 68 * k + .6 * u, y)]
            self.trail += scene.even(line, .3 * u)
            parts = [self.ink([line], tone, 3.4, 420, 0, True, dash=True)]
            space = self.X + self.W - x0 - 68 * k - 1.2 * u
            if s.get("text") and space < 4 * u:         # no room beside the pitch: on it, just over the line
                size, rows = self.fit(s["text"], .85 * u, 24 * k, 1)
                parts += self.write(x0 + .4 * u, y - .75 * u, rows, size, tone, "start", 300)
            elif s.get("text"):                         # beside the pitch, at the end of the line
                size, rows = self.fit(s["text"], .95 * u, space, 2)
                parts += self.write(x0 + 68 * k + 1.1 * u, y, rows, size, tone, "start", 300)
            self.piece(s, parts, "line", f"l{s['n']}")
        self.links()
        self.X, self.W = x0 + .3 * u, 68 * k - .6 * u
        for s, c, r, kind in items:
            tone = s.get("tone") or ("white" if kind == "ball" or (things.plain(s.get("team") or "a").split() or ["a"])[-1] in ("a", "1", "attack", "attackers", "us", "home") else "red")
            if kind == "ball":
                parts = [self.area([scene.arc(*c, r, r)], "white", .95)] + self.picture(things.find("football"), *c, 2.5 * r, 2.5 * r, "ink")[0]
            else:
                parts = [self.area([scene.arc(*c, r, r)], tone, .95, 160), self.ink([scene.arc(*c, r, r)], "ink", 1.4, 120, 60, True)]
            if s.get("text"):
                parts += self.beside(s, *c, tone, away=r / self.u + .3, lead=False)
            self.piece(s, parts, "player")
        self.X, self.W = self.box[0], self.box[2]


def clip(pts, f):
    """The part of an area that is inside a frame (Sutherland and Hodgman)."""
    for axis, edge, keep in ((0, f[0], 1), (0, f[2], -1), (1, f[1], 1), (1, f[3], -1)):
        out = []
        for p, q in zip(pts, pts[1:] + pts[:1]):
            a, b = keep * (p[axis] - edge) >= 0, keep * (q[axis] - edge) >= 0
            if a:
                out.append(p)
            if a != b:
                t = (edge - p[axis]) / (q[axis] - p[axis])
                out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        pts = out
        if not pts:
            break
    return pts


def open_(pts, f):
    """The stretches of a line that are inside a frame, right up to its edge."""
    out = []
    for p, q in zip(pts, pts[1:]):
        t0, t1, dx, dy = 0, 1, q[0] - p[0], q[1] - p[1]
        for d, room in ((-dx, p[0] - f[0]), (dx, f[2] - p[0]), (-dy, p[1] - f[1]), (dy, f[3] - p[1])):
            if d < 0:
                t0 = max(t0, room / d)
            elif d > 0:
                t1 = min(t1, room / d)
            elif room < 0:
                t1 = -1
        if t0 >= t1:
            continue
        a, b = (p[0] + dx * t0, p[1] + dy * t0), (p[0] + dx * t1, p[1] + dy * t1)
        if out and math.dist(out[-1][-1], a) < .01:
            out[-1].append(b)
        else:
            out.append([a, b])
    return out
