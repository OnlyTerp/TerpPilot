"""Quick hands: what react.py watches for besides a button. Nothing in here presses, asks or reads a window. That is all done there, by the rules that hold for every press.

    Ending("the build", rows)          "tell me when the build is done": gives the line that says how it ended
    Saying(test, rows)                 "tell me when it says Ready"
    Program(code)                      a small program that the planner wrote once, before the watching. It is not asked again

What a program sees: title, url, text, controls (id, label, role, value, enabled, selected), tick, ms and state, a dict of its own that stays from look to look.
What it answers, in result: nothing, or {"do": "press", "target": name or "id": number}, {"do": "fill", ..., "text": "..."}, {"do": "tell", "text": "..."}, {"do": "done", "why": "..."}.

- The program is never run by Python. It is read here, piece by piece, and what is not on the lists below does not exist for it: no import, no file, no attribute, no call into anything. Every piece costs a step, and the steps are counted.
- It only proposes. React.press and pilot.act judge the control itself, whatever the program says about it, and what needs his yes there needs it here.
- Boxes for passwords, codes and cards are never filled, and what is in them is not shown to the program.
"""
import ast
import operator
import re
import time

import pc
import privacy
import words
from habits import AGO

CODE, STEPS, SPAN, TEXT, MOST = 8000, 60_000, .25, 100_000, 10 ** 15       # letters of a program; pieces for one look, and seconds; letters or entries in one value; the largest number


class WatcherError(pc.Trouble):
    """The program asks for something that is not there for it, or takes too long."""


# ---- the language ------------------------------------------------------------
def scalar(x):
    if not isinstance(x, (str, int, float, bool, type(None))):
        raise WatcherError("only texts and numbers can be compared, joined or kept")
    return x


def sized(x):
    if isinstance(x, (str, list, tuple, dict)) and len(x) > TEXT or isinstance(x, (int, float)) and not abs(x) <= MOST:
        raise WatcherError("a value is too large")
    return x


def numbers(f):
    def work(a, b):
        if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):          # "x" * 10**9, and "%999999999d" % 1
            raise WatcherError("only numbers can be calculated with")
        return f(a, b)
    return work


def plus(a, b):
    if type(a) is type(b) and isinstance(a, (str, list)):
        if len(a) + len(b) > TEXT:
            raise WatcherError("a value is too large")
        return a + b
    return numbers(operator.add)(a, b)


def inside(a, b):
    if not isinstance(b, (str, list, tuple, dict)):
        raise WatcherError("'in' needs a text or a list")
    return scalar(a) in b


def equal(f):
    return lambda a, b: f(scalar(a), scalar(b))


OPS = {ast.Add: plus, ast.Sub: numbers(operator.sub), ast.Mult: numbers(operator.mul), ast.Div: numbers(operator.truediv), ast.FloorDiv: numbers(operator.floordiv), ast.Mod: numbers(operator.mod),
       ast.Eq: equal(operator.eq), ast.NotEq: equal(operator.ne), ast.Lt: equal(operator.lt), ast.LtE: equal(operator.le), ast.Gt: equal(operator.gt), ast.GtE: equal(operator.ge),
       ast.Is: operator.is_, ast.IsNot: operator.is_not, ast.In: inside, ast.NotIn: lambda a, b: not inside(a, b), ast.Not: operator.not_, ast.USub: lambda a: numbers(operator.sub)(0, a)}
plain = lambda some: [scalar(x) for x in some]
CALLS = dict(len=len, any=any, all=all, abs=abs, round=round, bool=bool, str=lambda x: str(scalar(x)), int=lambda x: int(scalar(x)), float=lambda x: float(scalar(x)), min=lambda x: min(plain(x)), max=lambda x: max(plain(x)),
             sum=lambda x: sum(plain(x)), sorted=lambda x: sorted(plain(x)), enumerate=lambda x: list(enumerate(x)), list=list)
METHODS = {str: set("lower upper casefold strip lstrip rstrip startswith endswith split isdigit isalpha find count removeprefix removesuffix".split()), dict: {"get", "items", "keys", "values"}}
GIVEN = ("title", "url", "text", "controls", "tick", "ms", "state")
NODES = (ast.Module, ast.Expr, ast.Assign, ast.AugAssign, ast.If, ast.For, ast.Break, ast.Continue, ast.Pass, ast.Constant, ast.Name, ast.List, ast.Tuple, ast.Dict, ast.ListComp, ast.GeneratorExp, ast.comprehension,
         ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.BinOp, ast.Compare, ast.IfExp, ast.Subscript, ast.Slice, ast.Call, ast.Attribute, ast.JoinedStr, ast.FormattedValue, ast.Load, ast.Store, *OPS)


def compiled(code):
    """The program, read and found harmless, or a WatcherError that says what is wrong. Before the watching begins, so that nothing starts that would break off."""
    if not isinstance(code, str) or not code.strip() or len(code) > CODE:
        raise WatcherError("the program is empty or too long")
    try:
        tree = ast.parse(code)
        every = list(ast.walk(tree))
    except (SyntaxError, ValueError, RecursionError, MemoryError) as e:
        raise WatcherError(f"the program cannot be read: {e}") from None
    own = {x.id for x in every if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}
    called = {id(x.func) for x in every if isinstance(x, ast.Call)}
    for x in every:
        if not isinstance(x, NODES):
            raise WatcherError(f"{type(x).__name__} is not possible in a watcher")
        if isinstance(x, ast.Name):
            if x.id.startswith("_") or isinstance(x.ctx, ast.Load) and x.id not in (CALLS if id(x) in called else own | {*GIVEN}):
                raise WatcherError(f"there is no {x.id!r} in a watcher")
            if isinstance(x.ctx, ast.Store) and (x.id in CALLS or x.id in GIVEN):
                raise WatcherError(f"{x.id!r} is taken")
        elif isinstance(x, ast.Attribute) and (id(x) not in called or not any(x.attr in some for some in METHODS.values())):
            raise WatcherError(f"there is no .{x.attr} in a watcher")
        elif isinstance(x, ast.Call) and (x.keywords or not isinstance(x.func, (ast.Name, ast.Attribute)) or any(isinstance(a, ast.Starred) for a in x.args)):
            raise WatcherError("a call takes plain values only")
        elif isinstance(x, ast.comprehension) and x.is_async:
            raise WatcherError("nothing waits in a watcher")
        elif isinstance(x, ast.FormattedValue) and x.format_spec:          # f"{1:999999999}"
            raise WatcherError("no formats in a watcher")
        elif isinstance(x, ast.Constant):
            sized(scalar(x.value))
        elif isinstance(x, ast.Assign) and len(x.targets) > 1 or isinstance(x, ast.For) and x.orelse:
            raise WatcherError("one thing at a time")
    if "result" not in own:
        raise WatcherError("the program never sets result")
    return tree


class Leave(Exception):
    """break and continue"""


class Look:
    """One run of the program over what the window shows now."""

    def __init__(self, names, halted, steps=STEPS):
        self.names, self.halted, self.left, self.until = names, halted, steps, time.perf_counter() + SPAN

    def step(self):
        self.left -= 1
        if self.left < 0 or not self.left % 32 and time.perf_counter() > self.until:
            raise WatcherError("the program takes too long for one look")
        if not self.left % 32 and self.halted():
            raise WatcherError("stopped")

    def do(self, body):
        for x in body:
            self.step()
            kind = type(x)
            if kind is ast.If:
                self.do(x.body if self.of(x.test) else x.orelse)
            elif kind is ast.Assign:
                self.put(x.targets[0], self.of(x.value))
            elif kind is ast.AugAssign:
                self.put(x.target, sized(OPS[type(x.op)](self.of(x.target), self.of(x.value))))
            elif kind is ast.For:
                for item in self.each(x.iter):
                    self.put(x.target, item)
                    try:
                        self.do(x.body)
                    except Leave as e:
                        if e.args[0] is ast.Break:
                            break
            elif kind in (ast.Break, ast.Continue):
                raise Leave(kind)
            elif kind is ast.Expr:
                self.of(x.value)

    def each(self, node):
        some = self.of(node)
        if not isinstance(some, (list, tuple, dict, str)):
            raise WatcherError("that is no list")
        for item in list(some):
            self.step()
            yield item

    def put(self, to, value):
        if isinstance(to, ast.Name):
            self.names[to.id] = value
        elif isinstance(to, ast.Tuple) and isinstance(value, (list, tuple)) and len(value) == len(to.elts):
            for a, b in zip(to.elts, value):
                self.put(a, b)
        elif isinstance(to, ast.Subscript) and isinstance(to.value, ast.Name) and to.value.id == "state":           # the only thing that can be changed, so nothing can come to hold itself
            state = self.names["state"]
            state[scalar(self.of(to.slice))] = scalar(value)
            if len(state) > 100:
                raise WatcherError("state is full")
        else:
            raise WatcherError("only names and state[...] can be set")

    def made(self, x, n=0):
        """What a list in one line gives."""
        if n == len(x.generators):
            return [self.of(x.elt)]
        out, part = [], x.generators[n]
        for item in self.each(part.iter):
            self.put(part.target, item)
            if all(self.of(test) for test in part.ifs):
                out += self.made(x, n + 1)
        return sized(out)

    def of(self, x):
        self.step()
        kind = type(x)
        if kind is ast.Constant:
            return x.value
        if kind is ast.Name:
            if x.id not in self.names:
                raise WatcherError(f"{x.id!r} has no value yet")
            return self.names[x.id]
        if kind is ast.Subscript:
            it = self.of(x.value)
            if isinstance(x.slice, ast.Slice):
                return it[slice(*(None if part is None else self.of(part) for part in (x.slice.lower, x.slice.upper, x.slice.step)))]
            return it[scalar(self.of(x.slice))]
        if kind is ast.Compare:
            a = self.of(x.left)
            for op, right in zip(x.ops, x.comparators):
                b = self.of(right)
                if not OPS[type(op)](a, b):
                    return False
                a = b
            return True
        if kind is ast.BoolOp:
            for part in x.values:
                value = self.of(part)
                if bool(value) is isinstance(x.op, ast.Or):
                    break
            return value
        if kind is ast.Call:
            given = [self.of(a) for a in x.args]
            if isinstance(x.func, ast.Name):
                return sized(CALLS[x.func.id](*given))
            it = self.of(x.func.value)
            if x.func.attr not in METHODS.get(type(it), ()):
                raise WatcherError(f"there is no .{x.func.attr} here")
            got = getattr(it, x.func.attr)(*plain(given))
            return sized(got if isinstance(got, (str, int, bool, list, dict, type(None))) else list(got))
        if kind is ast.IfExp:
            return self.of(x.body if self.of(x.test) else x.orelse)
        if kind is ast.UnaryOp:
            return OPS[type(x.op)](self.of(x.operand))
        if kind is ast.BinOp:
            return sized(OPS[type(x.op)](self.of(x.left), self.of(x.right)))
        if kind is ast.List:
            return [self.of(e) for e in x.elts]
        if kind is ast.Tuple:
            return tuple(self.of(e) for e in x.elts)
        if kind is ast.Dict:
            if None in x.keys:
                raise WatcherError("a dict takes plain values only")
            return {scalar(self.of(k)): self.of(v) for k, v in zip(x.keys, x.values)}
        if kind in (ast.ListComp, ast.GeneratorExp):
            return self.made(x)
        if kind is ast.JoinedStr:
            return sized("".join(str(scalar(self.of(v.value if isinstance(v, ast.FormattedValue) else v))) for v in x.values))
        raise WatcherError(f"{kind.__name__} is not possible here")


def answer(tree, names, halted=lambda: False, steps=STEPS):
    """What the program wants now: nothing, or a dict of texts and numbers."""
    names = dict(names, result=None)
    try:
        Look(names, halted, steps).do(tree.body)
        got = names["result"]
        if got is None or got is False:
            return None
        if not isinstance(got, dict) or got.get("do") not in ("press", "fill", "tell", "done"):
            raise WatcherError("result has to be nothing or a dict with press, fill, tell or done")
        return {k: scalar(v) for k, v in got.items()}
    except WatcherError:
        raise
    except Leave:
        raise WatcherError("break and continue belong into a loop") from None
    except (TypeError, ValueError, KeyError, IndexError, ArithmeticError, RecursionError) as e:
        raise WatcherError(f"the program broke: {type(e).__name__}: {e}"[:200]) from None


# ---- what a program is shown, and what it may mean -------------------------------
def closed(row):
    """Is this a box for a password, a code or a card? What is in it is nobody's business here."""
    return bool(row.get("is_password")) or row.get("role") in ("Edit", "ComboBox", "Spinner") and any(privacy.BOX.search(str(row.get(k) or "")) for k in ("label", "hint"))


def seen(rows, title="", url=""):
    """What the program gets of a window."""
    some = [dict(id=r["id"], label=r["label"], role=r["role"], value="" if closed(r) else str(r["value"] or ""), enabled=r["enabled"], selected=bool(r["selected"])) for r in rows]
    return dict(title=title, url=url, text="\n".join(r["label"] for r in rows)[:TEXT], controls=some)


class Program:
    """A program of the planner over the looks of one wait."""

    def __init__(self, code, tells=False, halted=lambda: False):
        """tells: he only wants to hear of it, so it may not mean a control."""
        self.tree, self.tells, self.halted, self.state, self.tick, self.begun = compiled(code), tells, halted, {}, 0, time.perf_counter()

    def __call__(self, rows, title="", url=""):
        """What it wants now, as {what tells it from the next one: the row}."""
        self.tick += 1
        step = answer(self.tree, dict(seen(rows, title, url), tick=self.tick, ms=1000 * (time.perf_counter() - self.begun), state=self.state), self.halted)
        if not step:
            return {}
        if step["do"] in ("tell", "done"):
            return {("tell",): dict(tell=words.shown(str(step.get("text") or step.get("why") or "It is so far."))[:300])}
        if self.tells:
            raise WatcherError("he only asked to be told, so nothing is pressed or filled in")
        row = self.target(step, rows)
        if not row or not row["enabled"]:
            return {}
        if step["do"] == "fill":
            text = str(step.get("text") or "")
            if closed(row):
                raise WatcherError("a password, a code or a card number is his to type")
            if privacy.secret(text):
                raise WatcherError("that text looks like a secret, so I did not write it")
            if any(ord(x) < 32 for x in text):
                raise WatcherError("a line break or a tab in a box can send it")
            row = dict(row, fill=text)
        return {(step["do"], row["id"], row["label"]): row}

    @staticmethod
    def target(step, rows):
        """Which control is meant, or nothing. If two have that name, the program has to say the number."""
        boxes = ("Edit", "ComboBox")
        if "id" in step:
            fits = [r for r in rows if r["id"] == step["id"]]
        else:
            want = words.shown(step.get("target")).casefold()
            if not want:
                raise WatcherError("the program does not say which control it means")
            fits = [r for r in rows if words.shown(r["label"]).casefold() == want and r["role"] != "Text" and (r["role"] in boxes) == (step["do"] == "fill")]
        if len(fits) > 1:
            raise WatcherError(f"{len(fits)} controls are called {want[:60]}")
        if fits and (fits[0]["role"] in boxes) != (step["do"] == "fill"):
            raise WatcherError("a box is not pressed, and nothing else is written in")
        return fits[0] if fits else None


# ---- what only has to be told ----------------------------------------------------
JOBS = dict(build=r"buil[dt]|compil", compile=r"compil|buil[dt]", compilation=r"compil|buil[dt]", export="export", render="render", rendering="render", upload="upload", deploy="deploy", deployment="deploy", install="install", installation="install",
            conversion="conver[ts]", transfer="transfer", sync="sync", scan="scan", migration="migrat", training="train", generation="generat", encoding="encod", encode="encod", processing="process", pipeline="pipeline", workflow="workflow", job="job")
SHOWS = {"Text", "Group", "Image", "Hyperlink", "ListItem", "DataItem", "TreeItem"}          # what says how something went. "Cancel build" and "Retry failed jobs" are buttons
OVER = r"(?:succeeded|success(?:ful(?:ly)?)?|completed?|finished|done|failed|failure|passed|cancell?ed|aborted|crashed|errored|terminated|timed out|did(?: not|n['\u2019]t) (?:succeed|complete|finish))"
BARE = re.compile(rf"(?i)\W*(?:all )?(?:{OVER}|ready)(?: successfully| with (?:\w+ )?(?:errors?|warnings?)| (?:in|after) [\d.: \w]{{1,20}})?\W*")
OPEN = re.compile(r"(?i)\b(?:(?:is|are|was|were|has|have)(?: not|n['\u2019]t)|not (?:yet|done|finished|completed?)|never|until|till|(?:when|once|if|after|before)(?! \d)|will|would|to be|being|almost|nearly|about to|last|previous(?:ly)?|waiting|pending|queued|in progress|running|remaining)\b|^\W*0 |\?|(?:\.\.\.|\u2026)\W*$")
GOES = re.compile(r"(?i)\b(?:in progress|running|queued|pending|processing|loading|please wait|remaining)\b|(?:\.\.\.|\u2026)\W*$")
PART = re.compile(r"(?i)\b(?:step|stage|phase|part)\b")
SHARE = re.compile(r"(?<![\d.])(\d{1,3})(?:\.\d+)? ?%|\b(\d+)(?: of (?=\d+\b)| ?/ ?(?=\d+ [a-z]))(\d+)")


def partly(line):
    """"45 %", "3 of 10": it is not through yet."""
    return any(int(m[1]) < 100 if m[1] else int(m[2]) < int(m[3]) for m in SHARE.finditer(line))


def lines(rows, buttons=False):
    """What the window says, in its order, without what stands in boxes: (without how long ago that was, as it stands there)."""
    return [(" ".join(AGO.sub("", label).split()).casefold(), label) for r in rows if r["role"] in SHOWS or buttons and r["role"] == "Button" for label in [words.shown(r["label"])] if label]


class Told:
    """Gives a line once it says what he waits for, and not one that stood there from the start. already: that one, if it said so when he asked."""
    already = ""

    def begin(self, now):
        self.had, self.last = {x for x, _ in now}, None

    def news(self, now):
        """A page that is just being drawn can say anything for a moment, so a line counts when it is there at two looks."""
        self.had &= {x for x, _ in now}             # what went away can come again
        found = self.pick([(i, x, line) for i, (x, line) in enumerate(now) if x not in self.had], now)
        sure, self.last = found and found[0] == self.last, found and found[0]
        return {("tell",): dict(tell=f'It says "{found[1][:200]}" now.')} if sure else {}


class Saying(Told):
    def __init__(self, test, rows):
        self.test = test
        self.begin(now := lines(rows, True))
        self.already = next((line for _, line in now if test(line)), "")

    def __call__(self, rows, title="", url=""):
        return self.news(lines(rows, True))

    def pick(self, new, now):
        return next(((x, line) for _, x, line in new if self.test(line)), None)


class Ending(Told):
    def __init__(self, what, rows):
        name = (words.clean(what) or [""])[-1]
        root = JOBS.get(name) or JOBS.get(name.removesuffix("s")) or re.escape(name[:max(4, len(name) - 3)])
        self.about = re.compile(rf"(?i)\b(?:re)?(?:{root})")
        self.does = re.compile(rf"(?i)\b(?:re)?(?:{root})\w{{0,3}}ing\b")
        self.did = re.compile(rf"(?i)\W*(?:successfully )?(?:{root})(?:t?ed|d)?\b")
        self.wrong = re.compile(rf"(?i)\b(?:{root})\w* error\b")
        self.begin(now := lines(rows))
        self.known = bool(name) and any(self.about.search(line) or self.going(line) and not re.search(r"(?i)\boff\b", line) for _, line in now)          # else it is about something that this window does not show
        if not any(self.going(line) for _, line in now):
            self.already = next((line for _, line in now if self.about.search(line) and self.ended(line) and not AGO.search(line)), "")

    def __call__(self, rows, title="", url=""):
        return self.news(lines(rows))

    def going(self, line):
        return len(line.split()) <= 16 and bool(partly(line) or GOES.search(line) or self.does.search(line) and not re.search(rf"(?i)\b{OVER}\b", line))

    def ended(self, line):
        """Does it say how it ended? A short line about it, or nothing but "Done". Good or bad, he hears the line itself."""
        if len(line.split()) > 16 or OPEN.search(line) or partly(line):
            return False
        past = (m := self.did.match(line)) and m[0].rstrip().casefold().endswith(("ed", "built"))
        return bool(BARE.fullmatch(line) or not PART.search(line) and (past or self.about.search(line) and re.search(rf"(?i)\b{OVER}\b", line) or self.wrong.search(line)))

    def pick(self, new, now):
        """The last line that says so, if nothing below it is still going on: a log keeps its "Building..." above."""
        for i, x, line in reversed(new):
            if self.ended(line):
                return None if any(self.going(later) for _, later in now[i + 1:]) else (x, line)
