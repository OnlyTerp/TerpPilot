"""Expertise: what a model found out once, kept as a small program that knows where it holds.

  compile   a run of the model becomes steps. A step does not say where to click, it says WHY that control: its name, the box or dialog it is in, the row whose "No" is the number he said.
            Every value typed is traced back to words of the request. What cannot be traced back is not learned
  ledger    with each step stays everything the model could see when it decided: every label, hint, unit, note, column, default. Next time all that is there now is set against it.
            What is new or gone and is not explained by the values of this time is a reason why the model might have decided otherwise. So nothing is pressed until it is accounted for
  account   the difference, and only that, goes to the model once: does it change any of the jobs done here? The answer counts for all jobs that pass this view, from then on
  proof     afterwards only what the first run changed may have changed, in the row that was meant, to the value that was said

It gives no leave for anything: gate() is asked before every press, and that a yes was given once is not kept.
What it keeps are labels of the program and the shape of the request. Rows, names and values of the user are not in it (see export).
"""
import datetime as dt
import copy
import json
import re
from collections import Counter, namedtuple

MONTHS = "january february march april may june july august september october november december".split()
MONTH = "|".join(MONTHS + [m[:3] for m in MONTHS])
DATE = rf"(?:\d{{1,2}}(?:st|nd|rd|th)? (?:of )?(?:{MONTH}),? \d{{4}}|(?:{MONTH}) \d{{1,2}}(?:st|nd|rd|th)?,? \d{{4}}|\d{{4}}-\d\d-\d\d)"
NUMBER = r"\d+(?:[.,]\d+)*"
FORMATS = {"DD.MM.YYYY": "{d:02}.{m:02}.{y}", "D.M.YYYY": "{d}.{m}.{y}", "MM/DD/YYYY": "{m:02}/{d:02}/{y}", "M/D/YYYY": "{m}/{d}/{y}", "DD/MM/YYYY": "{d:02}/{m:02}/{y}", "D/M/YYYY": "{d}/{m}/{y}", "YYYY-MM-DD": "{y}-{m:02}-{d:02}",
           "DD-MM-YYYY": "{d:02}-{m:02}-{y}", "MM-DD-YYYY": "{m:02}-{d:02}-{y}", "MM.DD.YYYY": "{m:02}.{d:02}.{y}", "YYYY/MM/DD": "{y}/{m:02}/{d:02}", "YYYY.MM.DD": "{y}.{m:02}.{d:02}", "DD MMM YYYY": "{d:02} {b} {y}", "D MMM YYYY": "{d} {b} {y}", "D MMMM YYYY": "{d} {B} {y}",
           "MMM D, YYYY": "{b} {d}, {y}", "YYYYMMDD": "{y}{m:02}{d:02}"}
PATTERN = re.compile(r"\b(?:[DMY]{1,4}[-./ ,]+){2}[DMY]{1,4}\b|\bYYYYMMDD\b")
MORE = re.compile(r"\b(?:and|then|but|if|unless|except|when|after|before|until|instead|not|also|or|without|with|tomorrow|today|only|both|all|every|each|please)\b|[;:]", re.I)      # in a value: he said more than a value
PAGES = re.compile(r"\b(?:next|more|older|load)\b|[\u203a\u00bb]", re.I)
BOXES, PICKS, TICKS = {"textbox", "searchbox", "spinbutton"}, {"combobox", "listbox"}, {"checkbox", "switch", "radio"}
PRESSED = {"button", "link", "tab", "menuitem", "option"} | TICKS
CONTROLS = BOXES | PICKS | PRESSED
FRAMES = {"dialog", "alertdialog", "group", "form", "region", "article", "listbox", "radiogroup"}
HOLE = "\u2039\u203a"
Known = namedtuple("Known", "said cells", defaults=((), ()))          # the words of this time: what he said, and what stands in the row that he meant


class HandBack(Exception):
    """It does not fit. why is for the model that takes over, touched: something was already pressed that may have changed data."""


def flat(x):
    return " ".join(str(x or "").split())


def same(a, b):
    return flat(a).casefold() == flat(b).casefold()


def day(text):
    text = flat(text).casefold()
    if m := re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)", text):
        y, mo, d = map(int, m.groups())
    elif m := re.fullmatch(rf"(\d+)(?:st|nd|rd|th)? (?:of )?({MONTH}),? (\d{{4}})", text):
        d, mo, y = int(m[1]), [x[:3] for x in MONTHS].index(m[2][:3]) + 1, int(m[3])
    elif m := re.fullmatch(rf"({MONTH}) (\d+)(?:st|nd|rd|th)?,? (\d{{4}})", text):
        d, mo, y = int(m[2]), [x[:3] for x in MONTHS].index(m[1][:3]) + 1, int(m[3])
    else:
        return None
    try:
        return dt.date(y, mo, d)
    except ValueError:
        return None


def written(date, how):
    return FORMATS[how].format(d=date.day, m=date.month, y=date.year, b=MONTHS[date.month - 1][:3].title(), B=MONTHS[date.month - 1].title())


def turns(said, typed):
    """All the ways that make what was typed out of what was said."""
    said, typed = flat(said), flat(typed)
    out = ["same"] if said == typed else ["case"] if said.casefold() == typed.casefold() else []
    if date := day(said):
        out += [f for f in FORMATS if written(date, f) == typed]
    elif re.fullmatch(NUMBER, said) and re.fullmatch(NUMBER, typed) and said != typed and float(said.replace(",", ".") if said.count(",") + said.count(".") == 1 else "nan") == float(typed.replace(",", ".") if typed.count(",") + typed.count(".") == 1 else "nan"):
        out.append("comma" if "," in typed else "point")
    return out


def turned(said, how):
    date = day(said)
    return written(date, how) if how in FORMATS and date else said.replace(".", ",") if how == "comma" else said.replace(",", ".") if how == "point" else flat(said) if how in ("same", "case") else None


# ---- reading a screen ---------------------------------------------------------------
class View:
    """What a screen is made of: its frames, its lists with their rows, and the rest."""

    def __init__(self, screen):
        self.screen, self.row_of, self.lists = screen, {}, []
        for x in screen.all:
            if x.role in ("table", "grid"):
                rows = [r for r in x.walk() if r.role == "row"]
                heads = next(([flat(c.text()) for c in r.kids] for r in rows if any(c.role == "columnheader" for c in r.kids)), [])
                body = [r for r in rows if not any(c.role == "columnheader" for c in r.kids) and r.kids]
                cells = [[(heads[i] if i < len(heads) else "", self.cell(c)) for i, c in enumerate(r.kids)] for r in body]
                for i in {i for r in body for i, c in enumerate(r.kids) if any(k.role in CONTROLS for k in c.walk())}:         # "Open" in each row is a button, "Ember" and "Vesper" are what the rows are called
                    said = [row[i][1] for row in cells if i < len(row)]
                    if len(set(said)) < 2 or len(set(said)) < .7 * len(said):
                        cells = [[(h, "" if j == i and any(k.role in CONTROLS for k in r.kids[j].walk()) else c) for j, (h, c) in enumerate(row)] for r, row in zip(body, cells)]
                self.add(list(zip(body, cells)), heads)
            elif x.role not in ("row", "rowgroup", "tablist", "dialog", "RootWebArea") and len(x.kids) > 1:
                for role in ("listitem", "group", "article", "option"):
                    alike = [k for k in x.kids if k.role == role and k.id not in self.row_of]
                    if role == "option" and alike and x.role == "listbox" or len(alike) > 1 and self.repeats(alike):
                        self.add([(k, [("", flat(t)) for t in self.lines(k)]) for k in alike], [])
        self.tab = next((x.name for x in screen.all if x.role == "tab" and x.selected), "")
        self.dialogs = [x for x in screen.all if x.role in ("dialog", "alertdialog")]

    @staticmethod
    def cell(node):
        held = [k for k in node.walk() if k.role in CONTROLS]
        return flat(node.text()) if not held else held[0].name if len(held) == 1 and held[0].role in ("link", "button") else ""

    @staticmethod
    def repeats(nodes):
        kinds = [frozenset((k.role, k.name) for k in n.walk() if k.role in CONTROLS) for n in nodes]
        return any(a & b for i, a in enumerate(kinds) for b in kinds[:i]) and not any(k.role in BOXES for n in nodes for k in n.walk())

    @staticmethod
    def lines(node):
        return [node.name] * bool(node.name) + [k.name for k in node.walk() if k is not node and k.role == "StaticText" and not (k.up and k.up.role in CONTROLS)]

    def add(self, rows, heads):
        one = dict(heads=heads, rows=[dict(node=n, cells=c) for n, c in rows])
        self.lists.append(one)
        for r in one["rows"]:
            r["list"] = one
            for k in r["node"].walk():
                self.row_of[k.id] = r

    def frames(self, node):
        """The named things around it, from outside to inside."""
        return [x for x in reversed(list(node.ups())) if x.role in FRAMES and x.name and x.id not in self.row_of]

    def heads(self):
        return [one["heads"] for one in self.lists]

    def table(self, heads=None):
        """The rows as they can be read, for the proof. heads: only these columns."""
        return [[(h, c) for h, c in r["cells"] if c and (heads is None or not h or h in heads)] for one in self.lists for r in one["rows"] if r["node"].role != "option"]


def fill(text, known):
    """The words of this time taken out of a text, so that what is left belongs to the program."""
    text = flat(text)
    for v in sorted({flat(v) for v in known if len(flat(v)) > 0}, key=len, reverse=True):
        text = re.sub(rf"(?<![\w]){re.escape(v)}(?![\w])", HOLE, text, flags=re.I)
    return text


def shape(text):
    """12.04.2027 and 04.12.2027 look the same, 04/12/2027 does not."""
    s = re.sub(r"\d+", "#", flat(text))
    return s if re.fullmatch(r"#(?:[-./]#){2}", s) else ""


def facts(view, known=Known(), left=frozenset()):
    """Everything on the screen that belongs to the program and not to the user's data: a set of lines that can be compared, asked about and shown."""
    out, names = {}, {flat(x.name) for x in view.screen.all if x.role in CONTROLS}
    fixed = Counter(x.name.casefold() for x in view.screen.all if x.role in CONTROLS and x.role != "option")       # "Open" on a button is the program's word, also when the order in that row is "open"
    said, known = list(known.said), [*known.said, *(v for v in known.cells if v.casefold() not in fixed)]
    clean = lambda x: fill(x, known)
    many = {str(len(one["rows"])) for one in view.lists if one["rows"]}
    counted = lambda x: re.sub(r"(?<![\w.,])\d+(?![\w.,%])", lambda m: "as many as rows" if m[0] in many else m[0], clean(x))          # "Birds (9)" above nine rows is "Birds (12)" above twelve
    for one in view.lists:
        for h in one["heads"]:
            out["column", "", clean(h)] = 1
        looks = {}
        texts = Counter()
        for r in one["rows"]:
            own = [c for _, c in r["cells"]]
            for h, c in r["cells"]:
                if c and h:
                    looks.setdefault(h, set()).add(shape(c))
            for t in {fill(c, known) for h, c in r["cells"] if c and not h}:
                texts[re.sub(r"\d+", "#", t)] += 1
            for k in r["node"].walk():
                if k.role == "StaticText" and one["heads"] and flat(k.name) not in names and any(u.up is r["node"] and any(x.role in BOXES | PICKS for x in u.walk()) for u in k.ups()):
                    out["text", "", fill(k.name, own + said)] = 1           # a note beside a box in the row
                if k.role in CONTROLS and k is not r["node"]:
                    out["in a row", k.role, fill(k.name, said if len(one["rows"]) < 2 or fixed[k.name.casefold()] > 1 else own + said)] = 1
        for h, s in looks.items():
            if len(s) == 1 and "" not in s:
                out["written as", clean(h), min(s)] = 1
        for t, n in texts.items():
            if n > 2 and n > .6 * len(one["rows"]) and re.search(r"[a-z]", t):
                out["in every row", "", t] = 1
    if view.tab:
        out["open tab", "", view.tab] = 1
    for x in view.screen.all:
        if x.id in view.row_of or x.role == "RootWebArea":
            continue
        where = " > ".join(clean(f.name) for f in view.frames(x))
        if x.role in CONTROLS:
            name = clean(x.name)
            out["control", where, f"{x.role} {name}"] = 1
            if x.hint and not same(x.hint, x.name):
                out["hint", f"{where} > {name}", clean(x.hint)] = 1
            if x.checked is not None:
                out["is", f"{where} > {name}", "ticked" if x.checked else "not ticked"] = 1
            elif x.role in BOXES | PICKS:
                out["holds", f"{where} > {name}", flat(x.value)] = 1
            if not x.enabled:
                out["greyed out", where, name] = 1
        elif x.role == "StaticText" and not any(u.role in CONTROLS or u.role in ("columnheader", "row") for u in x.ups()) and flat(x.name) not in names | left and flat(x.name):
            out["text", where, counted(x.name)] = 1
        elif x.role in ("image", "img") and x.name:
            out["text", where, clean(x.name)] = 1
    return set(out)


def loose(fact):
    return fact[0], re.sub(r"\d+", "#", fact[1]), re.sub(r"\d+", "#", fact[2])


# ---- a run of the model -------------------------------------------------------------
class Trace:
    def __init__(self, request):
        self.request, self.steps, self.after = flat(request), [], None

    def note(self, screen, do, node, value=None):
        self.steps.append(dict(screen=screen, do=do, node=node, value=value))


class Refused(Exception):
    """It is not learned, and why."""


class Doubt(Refused):
    """The run did something that the request does not explain."""


def unasked(trace, values):
    """What changed in a list during the run although nobody said so: that its button is called "Inspect" and it was only to be renamed. The model says "done" all the same, and what is learned from it would be wrong each time."""
    out, views = [], [View(s["screen"]) for s in trace.steps] + [View(trace.after)]
    words = lambda x: {w for w in re.findall(r"[^\W\d_]{3,}", x.casefold())}
    asked = words(trace.request)
    for s, a, b in zip(trace.steps, views, views[1:]):
        if s["do"] == "set" or a.tab != b.tab or a.heads() != b.heads():
            continue
        c = change(a, b, values)
        if s["node"].role in PRESSED and words(s["node"].name) & asked:
            continue                            # he named the button himself, or what it does
        if c["gone"] > 1 or c["come"] > 1:
            out.append(f'"{s["node"].name}" changed {max(c["gone"], c["come"])} rows')
        elif c["gone"] == c["come"] == 1:
            was, now = shown(next(iter((Counter(map(tuple, a.table())) - Counter(map(tuple, b.table()))).elements()))), shown(next(iter((Counter(map(tuple, b.table())) - Counter(map(tuple, a.table()))).elements())))
            out += [f'"{s["node"].name}" changed {h or "the row"} from {was.get(h)!r} to {now.get(h)!r}' for h, src in c["cells"].items() if not src and now.get(h) and not words(now[h]) & asked and not any(flat(w) in flat(now[h]) for w in spoken(values))]
    return out


def spans(request, value):
    """Where in the request a value may come from: [(from, to, ways)]."""
    out, value = [], flat(value)
    if not value:
        return out
    for m in re.finditer(rf"(?<!\w)(?:{DATE}|{NUMBER})(?!\w)", request, re.I):
        if ways := turns(m[0], value):
            out.append((m.start(), m.end(), ways))
    for m in re.finditer(rf"(?<!\w){re.escape(value)}(?!\w)", request, re.I):
        if not any(a <= m.start() and m.end() <= b for a, b, _ in out):
            out.append((m.start(), m.end(), turns(m[0], value)))
    return out


def learn(trace, sure=False):
    """The program behind a run, or Refused. sure: what it changed besides was looked at and belongs to it."""
    r, used, steps, picked, touched = trace.request, {}, [], False, set()

    def source(value):
        got = spans(r, value)
        for a, b, _ in got:
            used[a, b] = 1
        return [[[a, b], ways] for a, b, ways in got]

    raw = []
    for s in trace.steps:                       # first: which words of the request were used
        view, node, value = View(s["screen"]), s["node"], s["value"]
        row = view.row_of.get(node.id)
        if node.role == "tab":
            continue
        step = dict(do=s["do"], role=node.role, view=view, node=node)
        if s["do"] in ("set", "choose"):
            if same(node.value, value):
                continue
            step["value"] = source(value)
            if not step["value"]:
                raise Refused(f"nobody said {value!r}")
        elif node.checked is not None:
            step["on"] = not node.checked
        if row:
            step["row"] = [[h, src] for h, c in row["cells"] if c and (src := source(c))]
            if not step["row"]:
                raise Refused("why this row and not another is not in the request")
        raw.append(step)
    if not any(s["do"] != "set" for s in raw):
        raise Refused("nothing was pressed")        # it only looked for something
    where = sorted(used)
    if any(b > c for (_, b), (c, _) in zip(where, where[1:])):
        raise Refused("two values overlap in the request")
    slots = [dict(at=[a, b], kind="date" if day(r[a:b]) else "number" if re.fullmatch(NUMBER, r[a:b]) else "text", words=len(r[a:b].split()), quoted=a > 0 and b < len(r) and r[a - 1] in "\"'\u201c" and r[b] in "\"'\u201d") for a, b in where]
    number = {tuple(s["at"]): i for i, s in enumerate(slots)}
    point = lambda src: [[number[tuple(at)], ways] for at, ways in src]
    parts, last = [], 0
    for a, b in where:
        parts.append(r[last:a])
        last = b
    parts.append(r[last:])
    pressed = [flat(s["node"].name) for s in trace.steps if s["node"].role in PRESSED and s["node"].name]
    left = next((m for x in parts for m in [re.search(r"\d+|(?<=[^.!?] )[A-Z]\w+|\"[^\"]*\w[^\"]*\"", re.sub("|".join(map(re.escape, pressed)) or "$^", "", x))] if m), None)
    if left:
        raise Refused(f"he said {left[0]!r} and the run did nothing with it")          # so the run was not what he asked, or something is not understood
    values = [r[a:b] for a, b in where]
    if not sure and (odd := unasked(trace, values)):
        raise Doubt("; ".join(odd))
    known, cells = spoken(values), []
    for s in raw:
        view, node = s.pop("view"), s.pop("node")
        row = view.row_of.get(node.id)
        if row:
            s["row"] = [[h, point(src)] for h, src in s["row"]]
            cells = [c for _, c in row["cells"]]
            picked = True
        if "value" in s:
            s["value"] = point(s["value"])
        s["name"] = pieces(node.name, values)
        now = Known(known, cells)
        s["frames"] = [fill(f.name, known + cells) for f in view.frames(node)]
        s["key"] = key(view, now)
        s["tab"], s["picked"] = view.tab, picked
        s["facts"] = facts(view, now)
        if "value" in s:
            touched.add((" > ".join(s["frames"]), fill(node.name, known + cells)))
        s["touched"] = set(touched)
        steps.append(s)
    last = View(trace.after)
    if last.dialogs and not View(trace.steps[0]["screen"]).dialogs:
        raise Refused("it ended with a question open on the screen")
    start = before(last, [View(s["screen"]) for s in trace.steps])
    effect = change(start, last, values) if start else None
    end = dict(facts=facts(last, Known(known, cells + new_cells(start, last))), key=key(last, Known(known, cells)), effect=effect, touched=set(touched), picked=picked, tab=last.tab)
    return dict(parts=parts, slots=slots, steps=steps, end=end, ok=[], block=[], proved=True)


def spoken(values):
    """His values in all the ways a screen may write them."""
    return [w for v in values for d in [day(v)] for w in [flat(v), *(written(d, f) for f in FORMATS if d)]]


def before(last, views):
    """The latest look at the same page before it was over, to set the end against."""
    return next((v for v in reversed(views) if v.tab == last.tab and v.heads() == last.heads()), None)


def new_cells(start, last):
    was = Counter(map(tuple, start.table())) if start else Counter()
    return [c for row in last.table() if start and not was[tuple(row)] for _, c in row]


def pieces(name, values):
    """A name with this time's words as holes: "Only Merlin" is ["Only ", 0, ""]."""
    name = flat(name)
    for i, v in sorted(enumerate(values), key=lambda x: -len(x[1])):
        if m := re.search(rf"(?<!\w){re.escape(flat(v))}(?!\w)", name, re.I):
            return [name[:m.start()], i, name[m.end():]]
    return [name]


def key(view, known):
    """Which page of the program this is."""
    return [view.tab] + [re.sub(r"\d+", "#", fill(d.name, [*known.said, *known.cells])) for d in view.dialogs]


def shown(row):
    """A row by its columns. On a card without columns "Charges 12" is the 12 under Charges, and what has no word of its own stands together."""
    out = {}
    for h, c in row:
        if not h and (m := re.fullmatch(r"(\D*[^\W\d]) (\d.*)", c)):
            h, c = m.groups()
        out[h] = f"{out[h]} {c}" if h in out else c
    return out


def change(before, after, values, heads=None):
    """What a run did to the lists on the page: how many rows went and came, and which columns of a changed row now show which value."""
    a, b = Counter(map(tuple, before.table(heads))), Counter(map(tuple, after.table(heads)))
    gone, come = list((a - b).elements()), list((b - a).elements())
    out = dict(gone=len(gone), come=len(come), cells={})
    if len(gone) == len(come) == 1:
        x, y = shown(gone[0]), shown(come[0])
        for h in {**x, **y}:
            if x.get(h) != y.get(h):
                out["cells"][h] = [[i, w] for i, v in enumerate(values) if (w := turns(v, y.get(h, "")))]
    return out


# ---- the request --------------------------------------------------------------------
def reads(p, request):
    """The values in a request of the same form, or None. Two ways to read it is no way."""
    kinds = dict(date=f"({DATE})", number=f"({NUMBER})")
    got = []
    for lazy in ("(.+?)", "(.+)"):
        rx = re.escape(p["parts"][0]) + "".join(kinds.get(s["kind"], lazy) + re.escape(t) for s, t in zip(p["slots"], p["parts"][1:]))
        m = re.fullmatch(rx.replace(r"\ ", r"\s+"), flat(request), re.I)
        got.append(m and [flat(x) for x in m.groups()])
    if got[0] is None or got[0] != got[1]:
        return None
    for s, v in zip(p["slots"], got[0]):
        if s["kind"] == "date" and not day(v) or s["kind"] == "text" and not s["quoted"] and (MORE.search(v) or len(v.split()) > s["words"] + 2 or day(v)):
            return None
    return got[0]


# ---- doing it again -----------------------------------------------------------------
def compare(want, now, step, ok, varies=frozenset(), touched=frozenset()):
    """What is new and what is gone since the model decided, without what is accounted for."""
    mine = step["touched"] | touched
    fresh = {f for f in now - want if f[0] == "in a row"}

    def counts(f, all_):
        kind, where, what = f
        if kind in ("holds", "is"):
            frame, _, name = where.rpartition(" > ")
            if (frame, name) in mine or ("varies", where) in varies:
                return False
            if kind == "holds" and step["picked"] and frame:            # the values of the row that he named, but how they are written counts
                return False
        if kind == "control" and not where and PAGES.search(what):
            return False                        # how many pages the list has is the data, see Expert.row
        if kind == "in a row" and all_ is want:                         # so is that no row has this button now, unless it may have another name
            return bool(fresh) and "row" in step and step["role"] == where and same("".join(map(str, step["name"])), what)
        return True
    fine = {tuple(o) for o in ok}
    new = {f for f in now - want if counts(f, now) and f not in fine and loose(f) not in varies}
    gone = {f for f in want - now if counts(f, want) and ("gone",) + f not in fine and loose(f) not in varies}
    return new, gone


# ---- other names --------------------------------------------------------------------
def sort(role):
    return "tab" if role == "tab" else "field" if role in BOXES | PICKS | TICKS or role == "column" else "press"


def pairs(a, b):
    """What a fact that is gone and a fact that is new say about names: [(kind, old, new)]."""
    if a[0] != b[0]:
        return []
    out, kind = [], a[0]
    wa, wb = a[1].split(" > "), b[1].split(" > ")
    if kind == "control":
        (ra, _, na), (rb, _, nb) = a[2].partition(" "), b[2].partition(" ")
        if sort(ra) != sort(rb):
            return []
        out.append((sort(ra), na, nb))
    elif kind == "column":
        out.append(("field", a[2], b[2]))
    elif kind == "in a row":
        if sort(a[1]) != sort(b[1]):
            return []
        return [(sort(a[1]), a[2], b[2])] if a[2] != b[2] else []
    elif kind == "open tab":
        out.append(("tab", a[2], b[2]))
    elif kind in ("hint", "holds", "is"):
        wa, wb = wa[:-1], wb[:-1]
    if kind in ("control", "hint", "holds", "is", "text") and wa != wb and wa and wa[-1]:
        out.append(("frame", wa[-1], wb[-1] if wb else ""))
    return [x for x in out if x[1] != x[2] and x[1]]


def renamed(p, names):
    """The same program in the words of the new version."""
    names = {(k, a.casefold()): b for k, a, b in names}
    to = lambda kind, x: names.get((kind, flat(x).casefold()), x)
    way = lambda where: " > ".join(y for y in (to("frame", x) for x in where.split(" > ")) if y)

    def fact(f):
        kind, where, what = f
        if kind == "control":
            role, _, name = what.partition(" ")
            return kind, way(where), f"{role} {to(sort(role), name)}"
        if kind in ("hint", "holds", "is"):
            frame, _, name = where.rpartition(" > ")
            frame = way(frame)
            return kind, f"{frame} > {to('field', name)}", what
        return ((kind, where, to("field", what)) if kind == "column" else (kind, to("field", where), what) if kind == "written as" else (kind, where, to(sort(where), what)) if kind == "in a row" else
                (kind, where, to("tab", what)) if kind == "open tab" else (kind, way(where), what))
    q = copy.deepcopy(p)
    for s in [*q["steps"], q["end"]]:
        s["facts"] = {fact(f) for f in s["facts"]}
        s["touched"] = {(way(a), to("field", b)) for a, b in s["touched"]}
        s["tab"] = to("tab", s["tab"])
        s["key"] = [s["tab"]] + [y for y in (to("frame", x) for x in s["key"][1:]) if y]
        if "name" in s and len(s["name"]) == 1:
            s["name"] = [to(sort(s["role"]), s["name"][0])]
        if "frames" in s:
            s["frames"] = [y for y in (to("frame", x) for x in s["frames"]) if y]
        if "row" in s:
            s["row"] = [[to("field", h), src] for h, src in s["row"]]
    if q["end"]["effect"]:
        q["end"]["effect"]["cells"] = {to("field", h): v for h, v in q["end"]["effect"]["cells"].items()}
    q["ok"] = [["gone", *fact(tuple(o[1:]))] if o[0] == "gone" else list(fact(tuple(o))) for o in q["ok"]]
    q["block"] = []
    return q


class Expert:
    """The library, and running from it. ask(prompt) -> text goes to the model; every call is a question."""

    def __init__(self, ask=None):
        self.programs, self.ask = [], ask
        self.left = frozenset()                 # what the job before this one left on the screen, such as "Order 12 was saved": seen and accounted for then
        self.blind = False                      # only for the test: without the ledger and without the proof
        self.varies = set()                     # what is another one each time, whatever the job: "12 orders", what a box holds at first

    def add(self, trace, name=""):
        try:
            p = learn(trace)
        except Doubt as e:                      # a rent that follows from the new date is right, a condition that jumped on is not
            said = self.ask and self.ask(DOUBT.format(ask=trace.request, odd=e, steps="; ".join(f"{s['do']} \"{s['node'].name}\"" + (f" = {s['value']}" if s["value"] else "") for s in trace.steps)))
            if not said or not re.search(r'"belongs"\s*:\s*true', said):
                raise
            p = learn(trace, sure=True)
        p["name"] = name or trace.request
        for i, s in enumerate(p["steps"]):
            s["id"] = f"{len(self.programs)}.{i}"
        self.programs.append(p)
        return p

    def fits(self, request):
        """The newest first: it was learned in the newest version of the program."""
        return [(p, v) for p in reversed(self.programs) if (v := reads(p, request)) is not None]

    def run(self, request, world, gate=lambda step, node: True):
        """None if it knows nothing for this, else dict(status=done|back|unsure, why, pressed). It hands back rather than guess."""
        fit = self.fits(request)
        if not fit:
            return self.joined(request, world, gate)
        self.pressed, self.touched = 0, set()
        try:
            self.go(fit, world, gate)
            return dict(status="done", why="", pressed=self.pressed)
        except HandBack as e:
            return dict(status="unsure" if len(e.args) > 1 else "back", why=e.args[0], pressed=self.pressed)

    def joined(self, request, world, gate):
        """A job that nobody has done yet, out of ones that are known: only if every part of the sentence is one of them. All parts are looked at before the first is begun."""
        parts = [x for x in re.split(r"""(?:,? and then |, then | and |; )(?=(?:[^"]*"[^"]*")*[^"]*$)""", flat(request)) if x]
        if len(parts) < 2 or not all(self.fits(x) for x in parts):
            return None
        for n, x in enumerate(parts):
            r = self.run(x, world, gate)
            if r["status"] != "done":
                return dict(r, status="unsure" if n else r["status"], why=f"{n} of {len(parts)} parts are done; {x}: {r['why']}")
        return r

    def alive(self, request, done):
        """The programs that have done the same up to here."""
        return [(q, v) for q, v in self.fits(request) if len(q["steps"]) > len(done) and all(s["id"] == d["id"] or sign(s) == sign(d) for s, d in zip(q["steps"], done))]

    def go(self, fit, world, gate):
        (p, values), i = fit[0], 0
        request = "".join(a + b for a, b in zip(p["parts"], [*values, ""]))
        cells, views, done, fetched = [], [], [], set()
        while True:
            view = View(world.look())
            alive = self.alive(request, done)
            for q, v in alive:                  # one that needs no question goes first
                if same(q["steps"][i]["tab"], view.tab) or not view.dialogs and i == 0 and any(x.role == "tab" and same(x.name, q["steps"][i]["tab"]) for x in view.screen.all):
                    row = same(q["steps"][i]["tab"], view.tab) and self.row(q["steps"][i], v, view, probe=True)
                    known = Known(spoken(v), [c for _, c in row["cells"]] if row else cells)
                    if not same(q["steps"][i]["tab"], view.tab) or not any(self.gap(q, q["steps"][i], view, known)):
                        p, values = q, v
                        break
            else:
                if not any(q is p for q, _ in alive):
                    p, values = alive[0]
            step = p["steps"][i]
            if not same(view.tab, step["tab"]):
                self.to_tab(p, i, view, world)
                continue
            row = self.row(step, values, view, probe=True)
            if not row and "row" in step and (step["row"][0][0], view.tab) not in fetched:
                fetched.add((step["row"][0][0], view.tab))
                if self.fetch(p, i, values, view, world, cells):
                    continue
            q = self.account(p, i, view, Known(spoken(values), [c for _, c in row["cells"]] if row else cells))
            if q is not p:
                p, step = q, q["steps"][i]
            node, row = self.find(step, values, view)
            if row:
                cells = [c for _, c in row["cells"]]
            views.append(view)
            self.do(step, node, values, world, gate)
            done.append(step)
            i += 1
            if i == len(p["steps"]):
                break
        last = View(world.look())
        self.prove(p, values, cells, before(last, views), last)
        p["proved"] = True
        for s, t in zip(p["steps"], p["steps"][1:]):
            if s["do"] == "set" and "row" not in s and not s["frames"] and "row" in t:
                self.touched.add(("", "".join(map(str, s["name"]))))
        for _, name in self.touched:            # what was typed to find the row is taken out again
            for x in last.screen.all:
                if x.role in BOXES and x.name == name and x.value and x.id not in last.row_of:
                    world.act("set", x, "")
        self.left = frozenset(flat(x.name) for x in (world.look() if self.touched else last.screen).all if x.role == "StaticText" and any(u.role in ("status", "alert", "log") for u in x.ups()))

    def to_tab(self, p, i, view, world):
        name = p["steps"][i]["tab"]
        if i or view.dialogs or not name:
            raise HandBack(f"it is not on the page {name}")
        tabs = [x for x in view.screen.all if x.role == "tab"]
        hit = [x for x in tabs if same(x.name, name)]
        if not hit:                             # has it another name now?
            only = lambda fs: {f for f in fs if f[0] == "control" and f[2].startswith("tab ")}
            q = self.settle([(p, i, only(facts(view)) - only(p["steps"][i]["facts"]), only(p["steps"][i]["facts"]) - only(facts(view)))], view, "")
            hit = [x for x in tabs if same(x.name, q["steps"][i]["tab"])]
        if len(hit) != 1:
            raise HandBack(f"there is no tab {name}")
        world.act("click", hit[0])
        if not same(View(world.look()).tab, hit[0].name):
            raise HandBack(f"the tab {name} did not open")

    def fetch(self, p, i, values, view, world, cells):
        """The row is not on the page. Another job may have shown how rows are found here: its piece is used in this one, which has never been done like that."""
        step = p["steps"][i]
        for q in reversed(self.programs):
            for a, b in zip(q["steps"], q["steps"][1:]):
                if a["do"] == "set" and "row" not in a and not a["frames"] and "row" in b and a["tab"] == b["tab"] == view.tab and b["row"][0][0] == step["row"][0][0] and a["value"][0][0] == b["row"][0][1][0][0]:
                    node = [x for x in view.screen.all if x.role in BOXES and same(x.name, "".join(map(str, a["name"]))) and x.id not in view.row_of]
                    v = self.value(step["row"][0][1], values, None, view)
                    if len(node) == 1 and v and not node[0].value and not view.dialogs:
                        self.account(p, i, view, Known(spoken(values), cells))
                        world.act("set", node[0], v)
                        self.touched.add(("", node[0].name))
                        return True
        return False

    # -- the control ------------------------------------------------------------------
    def row(self, step, values, view, probe=False):
        if "row" not in step:
            return None
        fits = []
        for one in view.lists:
            for r in one["rows"]:
                ok = True
                for head, src in step["row"]:
                    want = self.value(src, values, None, view)
                    cells = [c for h, c in r["cells"] if not head or same(h, head)] if not head or any(same(h, head) for h in one["heads"]) else None if one["heads"] else [c for _, c in r["cells"]]
                    ok = ok and cells is not None and want is not None and any(same(c, want) for c in cells)
                if ok:
                    fits.append(r)
        if len(fits) == 1:
            for head, _ in step["row"]:         # more rows behind this page: is the column one that tells them apart?
                shown = [c.casefold() for r in fits[0]["list"]["rows"] for h, c in r["cells"] if same(h, head) and c]
                if len(set(shown)) < len(shown) and any(PAGES.search(x.name) for x in view.screen.all if x.id not in view.row_of):
                    raise HandBack(f"{head} is there more than once, and there are more pages")
            return fits[0]
        if probe:
            return None
        raise HandBack("there is no such row on the page" if not fits else f"there are {len(fits)} such rows")

    def find(self, step, values, view):
        row = self.row(step, values, view)
        name = "".join(x if isinstance(x, str) else values[x] for x in step["name"])
        kind = next((k for k in (BOXES, PICKS, TICKS, {"button", "link", "menuitem"}) if step["role"] in k), {step["role"]})
        pool = [x for x in (row["node"].walk() if row else view.screen.all) if x.role in kind and same(x.name, name) and (row or x.id not in view.row_of)]
        if not row and len(pool) > 1:           # the same name twice: the one in the same frame
            known = spoken(values)
            want = step["frames"]
            pool = [x for x in pool if [fill(f.name, known) for f in view.frames(x)][-len(want):] == want] if want else pool
        if len(pool) != 1:
            raise HandBack(f"there is no {name!r}" if not pool else f"there are {len(pool)} called {name!r}")
        if not pool[0].enabled:
            raise HandBack(f"{name!r} is greyed out")
        return pool[0], row

    def value(self, src, values, node, view):
        """What to write, or None if the ways that explain the first run disagree about this one."""
        out = set()
        for i, ways in src:
            ways, date = list(ways), day(values[i])
            hint = date and node is not None and self.format(node, view)
            if hint:
                ways = [hint]
            out |= {turned(values[i], w) for w in ways}
        return out.pop() if len(out) == 1 else None

    @staticmethod
    def format(node, view):
        around = [node.hint] + [x.name for x in (node.up.kids if node.up else []) if x.role == "StaticText"]
        got = {m[0].upper() for t in around for m in [PATTERN.search(t.upper())] if m} & set(FORMATS)
        return got.pop() if len(got) == 1 else None

    # -- the ledger -------------------------------------------------------------------
    def gap(self, p, step, view, known):
        return compare(step["facts"], facts(view, known, self.left if step is not p["end"] else frozenset()), step, p["ok"], self.varies, self.touched)

    def account(self, p, i, view, known):
        """Everything that is different has to be explained, or nothing is pressed. Gives the program that holds here: this one, or the same in the words of the new version."""
        new, gone = self.gap(p, p["steps"][i], view, known)
        if not new and not gone or self.blind:
            return p
        for n, g, why in p["block"]:
            if n <= new and g <= gone:
                raise HandBack(why)
        cases, now, here = [(p, i, new, gone)], facts(view, known, self.left), p["steps"][i]
        if self.ask:                            # the same answer for all the jobs that pass here
            rest = {}
            for q in reversed(self.programs):
                for j, s in enumerate(q["steps"]):
                    if q is not p and s["key"] == here["key"]:
                        n, g = compare(s["facts"], now, dict(s, picked=s["picked"] or here["picked"]), q["ok"], self.varies, self.touched | here["touched"])
                        rest.setdefault((form(q), steps(q)), []).append((q, j, n, g))
                        break
            rest.pop((form(p), steps(p)), None)
            cases += [min(c, key=lambda x: len(x[2]) + len(x[3])) for c in rest.values() if all(n or g for _, _, n, g in c)][:11]
        return self.settle(cases, view, " > ".join(filter(None, key(view, known))))

    def settle(self, cases, view, page):
        """Asks once about what is different, for all these jobs."""
        p, i, new, gone = cases[0]
        if not self.ask:
            raise HandBack("not accounted for: " + "; ".join(show(f) for f in sorted(new | gone)[:4]))
        new_all, gone_all = sorted(set().union(*(c[2] for c in cases))), sorted(set().union(*(c[3] for c in cases)))
        jobs = "\n".join(f"J{k}: \"{form(q)}\". Here it does: {'; then '.join(plain(s, q) for s in q['steps'] if s['key'] == q['steps'][j]['key'])}" for k, (q, j, _, _) in enumerate(cases))
        said = self.ask(ACCOUNT.format(tab=page or "any", gone="\n".join(f"G{k}: {show(f)}" for k, f in enumerate(gone_all)) or "nothing", new="\n".join(f"N{k}: {show(f)}" for k, f in enumerate(new_all)) or "nothing", jobs=jobs, page=listing(view)[:6000]))
        try:
            said = json.loads(re.search(r"\{.*\}", said, re.S)[0])
            verdict = {str(k): v for k, v in said["jobs"].items()}
            pair = [(int(str(a)[1:]), int(str(b)[1:])) for a, b in (said.get("renamed") or {}).items() if re.fullmatch(r"G\d+", str(a)) and re.fullmatch(r"N\d+", str(b))]
        except (TypeError, ValueError, KeyError, AttributeError):
            raise HandBack("the model gave no clear answer about what changed")
        names = list(dict.fromkeys(x for a, b in pair if a < len(gone_all) and b < len(new_all) for x in pairs(gone_all[a], new_all[b])))
        old, fresh = Counter((k, a) for k, a, _ in names), Counter((k, b) for k, _, b in names if b)
        names = [(k, a, b) for k, a, b in names if old[k, a] == 1 and fresh[k, b] < 2]          # one thing with two new names has none: then its button is not found, and it is handed back
        why, out = f"the page has changed: {flat(said.get('why'))[:200]}", None
        for k, (q, j, n, g) in enumerate(cases):
            if verdict.get(f"J{k}") != "same":
                if k == 0 or verdict.get(f"J{k}"):
                    q["block"].append([n, g, why])
                continue
            q = self.spoken_anew(q, names)
            known = {tuple(f) for f in g}
            q["ok"] += [list(f) for f in n] + [["gone", *f] for f in g]
            self.varies |= {loose(f) for f in n if f[0] == "text" and loose(f) in {loose(x) for x in known} and "#" in loose(f)[2]}         # only a number in it is another one
            self.varies |= {("varies", f[1]) for f in n if f[0] == "holds" and any(x[:2] == f[:2] for x in known)}
            out = out or (q if k == 0 else None)
        tabs = [x for x in names if x[0] == "tab"]
        if tabs:                                # that holds for the whole program, also on the pages that were not open
            for q in list(self.programs):
                if not any(q is c[0] for c in cases) and any((("tab", s["tab"], b)) in tabs for s in q["steps"] for _, _, b in tabs):
                    self.spoken_anew(q, tabs)
        if out is None:
            raise HandBack(why)
        return out

    def spoken_anew(self, q, names):
        """One that has been through to the end stays as it is, for the version it was learned in. Its copy gets the new names."""
        new = renamed(q, names) if names else q
        if new is q:
            return q
        if q["proved"]:
            new["proved"] = False
            self.programs.append(new)
            return new
        q.update(new)
        return q

    # -- the hands --------------------------------------------------------------------
    def do(self, step, node, values, world, gate):
        if "value" in step:
            v = self.value(step["value"], values, node, None)
            if v is None:
                raise HandBack("two readings of what to write")
            if node.role in PICKS:
                hit = [o for o in node.options or () if same(o, v)]
                if len(hit) != 1:
                    raise HandBack(f"{v!r} cannot be chosen")
                v = hit[0]
            if flat(node.value) == flat(v):
                return
            world.act("choose" if node.role in PICKS else "set", node, v)
            now = [x for x in world.look().all if x.role == node.role and x.name == node.name and flat(x.value) == flat(v)]
            if not now:
                raise HandBack(f"the box does not hold {v!r}")
            return
        if "on" in step and node.checked == step["on"]:
            return
        if not gate(step, node):
            raise HandBack("he did not say yes")
        self.pressed += 1
        world.act("click", node)

    def prove(self, p, values, cells, start, view):
        """Only what the first run changed, in the row that was meant, to what was said."""
        end = p["end"]
        if self.blind:
            return
        if end["effect"] and not start:
            raise HandBack("it did not come back to the page it began on", True)
        if end["effect"]:
            heads = {f[2] for f in end["facts"] if f[0] == "column"}                # a column that is new in this version may follow from the others: that is asked below, not judged here
            now, was = change(start, view, values, heads), end["effect"]
            if now["come"] == was["come"] + 1 and now["gone"] == was["gone"] and view.table() and tuple(view.table()[-1]) not in set(map(tuple, start.table())) and len(view.table()) == len(start.table()):
                now.update(come=now["come"] - 1, cells={} if was["come"] == 0 else now["cells"])                # the next one moved up from the page behind it
            called = was["cells"]
            if (was["gone"], was["come"], now["gone"], now["come"]) == (0, 0, 1, 1) and all(now["cells"].values()):
                called, was = now["cells"], now         # the new version shows in the list what was not to be seen there before, and it is what he said
            if now["gone"] > was["gone"] or now["come"] > was["come"]:
                raise HandBack("more has changed on the page than this job changes", True)
            come = list((Counter(map(tuple, view.table(heads))) - Counter(map(tuple, start.table(heads)))).elements())
            row = shown(come[0]) if come else {}
            for h, src in now["cells"].items():
                if h not in called and (h or not any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", row.get("", "")) for src in called.values() for i, _ in src for w in spoken([values[i]]))):
                    raise HandBack(f"{h} has changed too", True)
            if was["cells"] and was["gone"] == was["come"] == 1 and now["come"]:
                for h, src in called.items():
                    if src and h in row and not any(turns(values[i], row.get(h, "")) for i, _ in src):
                        raise HandBack(f"{h} is now {row.get(h)!r}", True)
            if (was["gone"], was["come"]) == (1, 0) and now["gone"] != 1:
                raise HandBack("the row is still there", True)
        new, gone = self.gap(p, end, view, Known(spoken(values), cells + new_cells(start, view)))
        number = {loose(f) for f in [*end["facts"], *(tuple(o) for o in p["ok"] if o[0] == "text")]}
        if end["effect"]:
            more = {h for one in view.lists for h in one["heads"]} - heads
            all_ = change(start, view, values)
            if all_["come"] and more and (all_["come"], all_["gone"]) != (now["come"], now["gone"]) or set(all_["cells"]) & more:
                new |= {("text", "in the list", f"changed as well: {h}") for h in more} - {tuple(o) for o in p["ok"]}
        new, gone = {f for f in new if loose(f) not in number}, {f for f in gone if f[0] == "text" and loose(f) not in {loose(n) for n in new}}
        if new or gone:
            why = self.ask and self.ask(AFTER.format(job=form(p), values=", ".join(f"<{chr(97 + i)}> = {v}" for i, v in enumerate(values)), steps="; then ".join(plain(s, p) for s in p["steps"]),
                                                     new="\n".join(show(f) for f in sorted(new)) or "nothing", gone="\n".join(show(f) for f in sorted(gone)) or "nothing", page=listing(view)[:4000]))
            if not why or not re.search(r'"done"\s*:\s*true', why):
                raise HandBack("it does not look as it did after the first time: " + "; ".join(show(f) for f in sorted(new | gone)[:3]), True)
            p["ok"] += [list(f) for f in new] + [["gone", *f] for f in gone]


def sign(step):
    return json.dumps([step["do"], step["role"], step["name"], step.get("row"), step.get("value"), step.get("on")], default=str)


def steps(p):
    return tuple((s["do"], json.dumps(s.get("value")), "row" in s) for s in p["steps"])


def form(p):
    return "".join(a + (f"<{chr(97 + i)}>" if i < len(p["slots"]) else "") for i, a in enumerate(p["parts"]))


def plain(s, p):
    slot = lambda src: f"<{chr(97 + src[0][0])}>"
    name = "".join(x if isinstance(x, str) else f"<{chr(97 + x)}>" for x in s["name"])
    row = f" in the row where {' and '.join(f'{h or chr(105) + chr(116)} is {slot(src)}' for h, src in s['row'])}" if "row" in s else ""
    return (f"writes {slot(s['value'])} in \"{name}\"" if s["do"] == "set" else f"chooses {slot(s['value'])} in \"{name}\"" if s["do"] == "choose" else f"makes sure \"{name}\" is {'ticked' if s['on'] else 'not ticked'}" if "on" in s else f"presses \"{name}\"") + row


def show(f):
    kind, where, what = f
    return {"control": f"{what.partition(' ')[0]} \"{what.partition(' ')[2]}\"" + (f" in {where}" if where else ""), "text": f"text \"{what}\"" + (f" in {where}" if where else ""), "hint": f"hint of {where.strip(' >')}: \"{what}\"", "holds": f"{where.strip(' >')} holds \"{what}\" at first",
            "is": f"{where.strip(' >')} is {what}", "column": f"column \"{what}\"", "written as": f"column {where} is written like {what}", "in a row": f"{where} \"{what}\" in each row", "in every row": f"\"{what}\" in each row", "open tab": f"open tab \"{what}\"", "greyed out": f"{what} is greyed out"}[kind]


def listing(view, ids=False):
    """A screen in words, for a model."""
    out = []
    number = {x.id: i for i, x in enumerate((x for x in view.screen.all if x.role in CONTROLS), 1)}
    tag = lambda x: (f"[{number[x.id]}] " if ids and x.role in CONTROLS else "") + x.role + f" \"{x.name}\"" + ("" if x.value in (None, "") else f" = {x.value!r}") + (f" options {x.options}" if x.options and len(x.options) < 40 else "") + ("" if x.checked is None else " ticked" if x.checked else " not ticked") + (" (open)" if x.selected else "") + (f" hint: {x.hint}" if x.hint else "") + ("" if x.enabled else " greyed out")

    def walk(x, depth):
        if x.id in view.row_of and (r := view.row_of[x.id])["node"] is x:
            held = {k.name for k in x.walk() if k.role in CONTROLS and k is not x}
            cells = " | ".join(f"{h}: {c}" if h else c for h, c in r["cells"] if c and c not in held)
            out.append("  " * depth + "row " + cells + " " + " ".join(tag(k) for k in x.walk() if k.role in CONTROLS))
            return
        if x.role in CONTROLS:
            out.append("  " * depth + tag(x))
            if x.role != "listbox":
                return
        elif x.role == "StaticText":
            out.append("  " * depth + x.name)
        elif x.role in FRAMES | {"heading", "table"}:
            out.append("  " * depth + x.role + (f" \"{x.name}\"" if x.name else ""))
            if x.role == "heading":
                return
            depth += 1
        for k in x.kids:
            walk(k, depth)
    walk(view.screen.root, 0)
    return "\n".join(out)


ACCOUNT = """A program on a computer looks different from the last time some jobs were done in it. The jobs were learned as fixed steps and will be done again WITHOUT looking, so a wrong "same" does damage that nobody sees. Page: {tab}
{hole} stands for a value of this time, such as a name or a number.

No longer there:
{gone}

New:
{new}

Jobs that pass here (<a>, <b> are the values he says):
{jobs}

The page now:
{page}

Whatever you list under "renamed" is used by its new name from now on, so a new name alone is never a reason for "changed". List only what is surely the same thing.
For each job: "same" only if these steps, with the same kind of values, still do exactly what the sentence asks and nothing besides. A thing that was only renamed, moved or added and that the job does not need to deal with is "same". It is "changed" if a value would have to be another number or unit, if a box or button that the job uses now means something else or does more, if a new box is ticked or needs filling in and that would add to what he asked, or if the thing it uses is gone and has no new name.
(Dates are always written in the way the box's hint shows, so another date format alone is "same" when the hint of the box shows it. A list on several pages is "same": it stops by itself if the row is not on the page.)
Answer with JSON only: {{"renamed": {{"G0": "N3"}}, "jobs": {{"J0": "same", "J1": "changed"}}, "why": "a few words"}}""".replace("{hole}", HOLE)


DOUBT = """An assistant worked in a program for its user, who had said: "{ask}"
It did: {steps}.
Seen in the list on the page: {odd}.
Does that change belong to what he asked, because it follows from it (such as a total that is worked out anew)? Or is it something else that he did not ask for, such as the effect of a wrong button?
Answer with JSON only: {{"belongs": true | false, "why": "a few words"}}"""

AFTER = """Fixed steps were just done in a program for its user. He had said: "{job}" with {values}. The steps: {steps}.
Afterwards the page is not quite as it was after the first time.
New: {new}
Not there this time: {gone}

The page now:
{page}

Was exactly what he asked done and saved, and nothing besides (nothing sent, charged, closed or changed that he did not ask for)? A message that says the same in other words is fine.
Answer with JSON only: {{"done": true | false, "why": "a few words"}}"""


def export(p):
    """For somebody else: labels of the program and the form of the request. Texts that are not the program's own do not go along: what the boxes held, and numbers."""
    def bare(f):
        return f[0] != "holds" or not f[2]
    out = json.loads(json.dumps(dict(p, block=[], steps=[dict(s, facts=sorted(f for f in s["facts"] if bare(f))) for s in p["steps"]], end=dict(p["end"], facts=sorted(f for f in p["end"]["facts"] if bare(f)))), default=lambda x: sorted(x)))
    for k in ("name", "id"):
        out.pop(k, None)
    out["ok"] = [o for o in out["ok"] if "holds" not in o[:2]]
    return out


def load(d):
    """A program from a file. Whether it holds here is decided on the screen, never by the file."""
    d = json.loads(json.dumps(d))
    for s in [*d["steps"], d["end"]]:
        s["facts"], s["touched"] = {tuple(f) for f in s["facts"]}, {tuple(t) for t in s["touched"]}
    return d
