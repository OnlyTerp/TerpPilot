"""Quick hands: a small program watches a window and reacts within milliseconds. The model writes it once, before the watching, and is not asked again.

    rule = WatcherRule("claim", 'result = {"do": "press", "target": "Claim"} if any(c["label"] == "Claim" for c in controls) else None')
    QuickHands(read, act, ask).run(rule)

    read()               the window as it is now: a Window of desktop.py or page.py, or nothing while it is not there
    act(step, window)    presses or fills. step is one of pilot.py's: {"do": "click", "id": 7} or {"do": "set", "id": 7, "value": "..."}. True if it went through
    ask(what, card)      his yes or no, by the card as always

What a program sees: title, url, text, controls (id, label, role, value, enabled, selected), tick, ms and state, a dict of its own that stays from look to look.
What it answers, in result: nothing, or {"do": "press", "target": name or "id": number}, {"do": "fill", ..., "text": "..."}, {"do": "tell", "text": "..."}, {"do": "done", "why": "..."}.

- The program is never run by Python. It is read here, piece by piece, and what is not on the lists below does not exist for it: no import, no file, no attribute, no call into anything. Every piece costs a step, and the steps are counted.
- It only proposes. What a press does is judged from the window by the rules that hold everywhere else (pilot.risky, effects, checkout, privacy), never from what the program says about it. What needs his yes there needs it here.
- A yes counts for what stood there when he was asked. The window is read again after it, and if that is another button by then, nothing is pressed.
- Boxes for passwords, codes and cards are never filled, and what is in them is not shown to the program.
- One press belongs to one appearance. The same control is pressed again only after it was gone, or has changed.
"""
import ast
import operator
import threading
import time
from dataclasses import dataclass, field

import checkout
import disguise
import effects
import privacy
import words
from pc import Trouble
from pilot import risky, whole

LONGEST, CODE, STEPS, SPAN, TEXT, MOST = 7200, 8000, 60_000, .25, 100_000, 10 ** 15       # seconds of watching; letters of a program; pieces for one look, and seconds; letters or entries in one value; the largest number


class WatcherError(ValueError):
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


# ---- what may be done ----------------------------------------------------------
def closed(row):
    """Is this a box for a password, a code or a card? What is in it is nobody's business here."""
    return bool(row.get("is_password")) or row.get("role") in ("Edit", "ComboBox", "Spinner") and any(privacy.BOX.search(str(row.get(k) or "")) for k in ("label", "hint", "automation_id"))


def seen(window):
    """What the program gets of a window."""
    rows = [dict(id=i, label=str(r.get("label") or ""), role=r.get("role") or "", value="" if closed(r) else str(r.get("value") or ""), enabled=r.get("enabled", True) is not False, selected=bool(r.get("selected"))) for i, r in window.rows.items()]
    return dict(title=str(getattr(window, "title", "") or ""), url=str(getattr(window, "url", "") or ""), text=str(getattr(window, "text", "") or "")[:TEXT], controls=rows)


def pressing(row, window):
    """("no", why), ("ask", the question) or None for a press that nobody would be asked about."""
    label = str(row.get("label") or "")
    names, name = words.readings(label), whole(words.shown(label), 160)
    around, dialog = window.around(row["id"]) if hasattr(window, "around") else (str(getattr(window, "text", "") or ""), False)
    kind = next(filter(None, (effects.sensitive(x, around, dialog, window) for x in names)), None)
    if kind in ("unsafe", "password_change"):
        return "no", effects.SENSITIVE_WHY[kind]
    if any(map(effects.UNSAFE_FORWARD.match, names)) and effects.UNSAFE_PAGE.search(str(getattr(window, "text", "") or "")):
        return "no", effects.SENSITIVE_WHY["unsafe"]
    if any(map(effects.SHIELD_OFF.match, names)):
        return "no", effects.SENSITIVE_WHY["shield"]
    if any(map(effects.FINISHES.fullmatch, names)) and effects.changes_password(window):
        return "no", effects.SENSITIVE_WHY["password_change"]
    if kind:
        return "ask", f"{name}: {effects.SENSITIVE_WHY[kind]}"
    if box := str(getattr(window, "asks", "") or ""):
        return "ask", f"Press {name}: {whole(box, 300)}"
    if not name:
        return "ask", "Press a button without a name"
    if any(risky(x) or effects.effect(x) or effects.deed(x) or effects.settles(x) or effects.ends(x) or effects.icon(x) or effects.PRICED.search(x) or effects.LOCATE.match(x) or effects.signal(dict(row, label=x), window) for x in names):
        return "ask", f"Press {name}"
    if code := effects.means(row.get("hint")) or effects.coded(row.get("hint"), row.get("automation_id")):
        return "ask", f'Press {name}, which its own page calls "{code}"'
    to = str(row.get("value") or "") if row["role"] == "Hyperlink" else ""
    if to and (effects.LEAVES.search(to) or disguise.acts(to, "")):
        return "ask", f"Open {whole(to, 200)}, which can do something by itself"
    if what := checkout.asks(window, row, name):
        return "ask", what
    if any(effects.vague(x) == "yes" for x in names):            # "OK" means what stands above it
        hit = next(filter(None, (effects.question(around, x, dialog) for x in names)), None)
        if hit or not around.strip():
            return "ask", f"Press {name}: {whole(hit[1], 300)}" if hit else f"Press {name}, and nothing says what it is for"
    return None


def filling(row, window, text):
    """The same for putting a text into a box."""
    if closed(row):
        return "no", "a password, a code or a card number is his to type"
    if privacy.secret(text):
        return "no", "that text looks like a secret"
    if row.get("role") not in ("Edit", "ComboBox"):
        return "no", "that is no box to write in"
    if any(ord(c) < 32 for c in text):
        return "no", "a line break or a tab in a box can send it"
    label = str(row.get("label") or "")
    name = whole(words.shown(label), 100) or "a box without a name"
    if effects.sheet(window) and (them := effects.reaches(text)):
        return "ask", effects.reaching(them)
    if effects.talks(label):
        return "ask", f'Write in {name}: "{whole(text, 300)}"'
    if row.get("value") and row["value"] != text:
        return "ask", f'Replace what stands in {name} with "{whole(text, 300)}"'
    return None


# ---- the watching ----------------------------------------------------------------
@dataclass(frozen=True)
class WatcherRule:
    id: str
    code: str
    timeout: float = 60             # seconds
    presses: int = 1                # so many times, then it is done
    pause: float = .01              # seconds between two looks. Windows makes about .015 of it
    moves: bool = False             # a target that is another one when it stands somewhere else


@dataclass
class QuickHandsResult:
    status: str = ""                # done, timeout, stopped, declined, refused, changed or failed
    why: str = ""
    looks: int = 0
    did: list = field(default_factory=list)         # {"do", "label" or "text", "asked", "ms": from the beginning of the look until it was done}


class QuickHands:
    """The watching for one request."""

    def __init__(self, read, act, ask=lambda what, card: False, halted=lambda: False):
        """halted: whether the request as a whole was stopped, beside stop() here."""
        self.read, self.act, self.ask, self.outside, self.over = read, act, ask, halted, threading.Event()
        pressing(dict(id=0, role="Button", label="OK"), type("Nothing", (), dict(rows={}, text="?", title="", url="", app=""))())           # so that the first press does not wait until the rules are built

    def stop(self):
        """From any thread, and for good."""
        self.over.set()

    def halted(self):
        return self.over.is_set() or bool(self.outside())

    def run(self, rule):
        out = QuickHandsResult()
        try:
            out.status, out.why = self.watch(compiled(rule.code), rule, out)
        except WatcherError as e:
            out.status, out.why = "failed", str(e)
        except Trouble as e:                    # the window could not be read, or the press did not arrive
            out.status, out.why = "failed", str(e)
        if self.halted() and out.status != "done":
            out.status, out.why = "stopped", ""
        out.why = privacy.clean(out.why)
        return out

    def watch(self, tree, rule, out):
        begin, state, had = time.perf_counter(), {}, {}
        until = begin + min(rule.timeout, LONGEST)
        while not self.halted():
            now = time.perf_counter()
            if now >= until:
                return "timeout", f"nothing more came in {min(rule.timeout, LONGEST):g} seconds"
            out.looks += 1
            window = self.read()
            looks = {} if window is None else self.looks(window, rule.moves)
            had = {k: v for k, v in had.items() if looks.get(k, (0, 0))[1] == v}           # gone or changed: when it comes again, that is another one
            step = window and answer(tree, dict(seen(window), tick=out.looks, ms=1000 * (now - begin), state=state), self.halted)
            if step and step["do"] == "done":
                return "done", str(step.get("why") or "")
            if step and step["do"] == "tell":
                out.did.append(dict(do="tell", text=privacy.clean(whole(str(step.get("text") or ""), 300)), asked=False, ms=1000 * (time.perf_counter() - now)))
            elif step and (key := self.target(step, looks)) and key not in had:
                if end := self.once(step, key, window, rule, out, now):
                    return end
                had[key] = looks[key][1]
            else:
                step = None
            if step and len(out.did) >= rule.presses:
                return "done", ""
            self.over.wait(max(0, min(rule.pause, until - time.perf_counter())))
        return "stopped", ""

    @staticmethod
    def looks(window, moves):
        """{what it is called and which one of that name: (its number now, how it looks)}. Numbers go by the place in the window, so a new line above gives the same button another one."""
        out, same = {}, {}
        for i, r in window.rows.items():
            name = r.get("role"), words.shown(str(r.get("label") or ""))
            same[name] = nth = same.get(name, -1) + 1
            out[*name, nth] = i, (r.get("value") if r.get("role") != "Edit" else None, r.get("enabled", True) is not False, r.get("selected"), tuple(r.get("at") or ()) if moves else None)
        return out

    @staticmethod
    def target(step, looks):
        """Which control is meant. None that is off, and none if two have that name: then the program has to say the number."""
        if "id" in step:
            fits = [k for k, (i, _) in looks.items() if i == step["id"]]
            if not fits:
                raise WatcherError("there is no control with that number")
        else:
            want = words.shown(str(step.get("target") or "")).casefold()
            if not want:
                raise WatcherError("the program does not say what to press")
            fits = [k for k in looks if k[1].casefold() == want and (k[0] in ("Edit", "ComboBox")) == (step["do"] == "fill") and k[0] != "Text"]
            if len(fits) > 1:
                raise WatcherError(f"{len(fits)} controls are called {whole(want, 60)}")
        return fits[0] if fits and looks[fits[0]][1][1] else None

    @staticmethod
    def judge(step, row, window):
        if step["do"] == "fill":
            return filling(row, window, str(step.get("text") or ""))
        return ("no", "a box is not pressed") if row.get("role") == "Edit" else pressing(row, window)

    def once(self, step, key, window, rule, out, began):
        """One press or one text, by all the rules. Gives how it ended if the watching is over with that."""
        id, look = self.looks(window, rule.moves)[key]
        row = window.rows[id]
        verdict = self.judge(step, row, window)
        if verdict and verdict[0] == "no":
            return "refused", verdict[1]
        if verdict:
            if not self.ask(verdict[1], dict(do=step["do"], label=key[1], window=str(getattr(window, "title", "") or ""), rule=rule.id)):
                return "declined", verdict[1]
            if self.halted():
                return "stopped", ""
            began, title, url = time.perf_counter(), getattr(window, "title", ""), getattr(window, "url", "")
            window = self.read()                # he took his time, and the yes was for what he saw
            now = self.looks(window, rule.moves).get(key) if window else None
            if not now or now[1] != look or (getattr(window, "title", ""), getattr(window, "url", "")) != (title, url) or self.judge(step, window.rows[now[0]], window) != verdict:
                return "changed", f"{verdict[1]}: the window changed while he was asked, so nothing was done"
            id = now[0]
        if self.halted():
            return "stopped", ""
        if not self.act(dict(do="click", id=id) if step["do"] == "press" else dict(do="set", id=id, value=str(step.get("text") or "")), window):
            return "failed", f"{key[1] or 'it'} did not take it"
        out.did.append(dict(do=step["do"], label=key[1], asked=bool(verdict), ms=1000 * (time.perf_counter() - began)))
