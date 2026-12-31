"""All of it, and not the part that fits into a question.

"How many errors are in the log?" was answered from the first 16,000 letters of it. So whatever is shorter for the brain than it really is says so, with its size and
with the step that gives the rest; counting, adding up and finding all is done here over the whole thing; and an answer that rests on a part all the same says that to him.

    note, cut    the line that says it, and a text with that line where it had to be cut
    Table, Lines the whole of a file or a sheet, and what is counted in it
    seen, owes, last    what of a job was only seen in part, what the brain hears of it before its end, and his last sentence
"""
import collections
import csv
import io
import json
import re
import threading
from decimal import Decimal, InvalidOperation

from pc import Trouble

MADE, LOCK = collections.OrderedDict(), threading.Lock()        # the notes that were written here: a file that has such a line in it cannot make one
ROOM = 5200                                     # letters of one answer
# What a part cannot answer. Only asked where something was cut
ALL = re.compile(r"(?i)\b(?:how (?:many|much|often)|count\w*|number of|amounts?|total\w*|sums?|summed|add(?:s|ed|ing)?\b.{0,40}\b(?:up|together)|average|mean|median|all|every\w*|each|any|whole|entire|complete\w*|list|most|least|"
                 r"(?:high|low|larg|bigg|small|long|short|lat|earli|new|old|cheap)est|missing|duplicates?|unique|distinct|deadlines?|due|summ?ar\w+|overview|compare|extract|collect|translate|proofread)\b")
COUNTS = re.compile(r"(?i)\b(?:how (?:many|much|often)|count(?:s|ed|ing)?|number of|totals?|sums?|add\b.{0,40}\b(?:up|together)|average|find (?:all|every|each)|(?:list|show|name|give|tell) (?:me )?(?:all|every|each)|all (?:the )?(?:lines|rows|entries|places|errors))\b")
# Is it about a file at all? A count on a page has steps of its own
FILES = re.compile(r"(?i)\b(?:files?|logs?|csv|tsv|xlsx?|ods|json\w*|txt|docx?|odt|pdf|spreadsheets?|workbooks?|sheets?|documents?|tables?|lists?|exports?|reports?|downloads|desktop|folder)\b|\w\.[a-z]{2,5}\b")
TOTAL = re.compile(r"(?i)\W*(?:(?:grand|sub|over ?all)?[ -]?totals?|sums?|summe|gesamt\w*|zwischensumme|total g\w+|totale|somme)\b[\W\d]*")
OWN = re.compile(r"(?i)\bonly (?:saw|read|looked at|had) |\bonly (?:the )?(?:first|last|beginning|part)\b|\bnot all of (?:it|them)\b")


def note(name, shown, whole, unit="letters", way="", kept="all"):
    """The line under a part. way: the step that gives the rest. kept: whether an answer that rests on it says so, to all questions, or only where something is counted, or never."""
    name = " ".join(str(name).split())[:100].replace("(", "[").replace(")", "]")
    text = f"(NOT ALL OF IT: {name}, {shown:,} of {whole:,} {unit} are here, so nothing can be counted, added up or called missing from this." + f" {way}" * bool(way) + ")"
    with LOCK:
        MADE[text] = name, shown, whole, unit, kept
        MADE.move_to_end(text)
        while len(MADE) > 300:
            MADE.popitem(last=False)
    return text


def short(text, most):
    """For a line among others: what is left out is said with its size, and no more."""
    text = str(text)
    return text if len(text) <= most else f"{text[:most]} ... (only {most:,} of {len(text):,} letters)"


def cut(text, most, name, way="", end=False, kept="counts"):
    """The text, or as much of it as fits with a line that says so. end: its end counts and not its beginning, as with what a command printed."""
    text = str(text)
    if len(text) <= most:
        return text
    if end:
        part = text[-most:]
        part = part[part.find("\n") + 1:] if 0 <= part.find("\n") < most // 5 else part
        return f"{note(name, len(part), len(text), way=('This is the end of it. ' + way).strip(), kept=kept)}\n{part}"
    part = text[:most]
    part = part[:part.rfind("\n")] if part.rfind("\n") > most - most // 5 else part
    return f"{part}\n{note(name, len(part), len(text), way=way, kept=kept)}"


def quoted(text, most, name, way=""):
    """The same in quotation marks, with the line behind them."""
    text = str(text)
    return json.dumps(text[:most], ensure_ascii=False) + (f" {note(name, most, len(text), way=way, kept=False)}" if len(text) > most else "")


SMALL = set("how many much often count number total the and are is was were there in of on this that these those have has had with for from file page document log list all every each times time line lines what does do did which who when where please tell me his her our your they them it its lots stand stands say says".split())


def tally(text, ask):
    """What the program itself can count of his question, over all of a text: in how many lines each of his words stands. For a model that sees only a part, or counts badly."""
    lines, out, had = text.casefold().split("\n"), [], set()
    for word in [m[0] or m[1] for m in re.findall(r"[\"\u201c]([^\"\u201d]{2,60})[\"\u201d]|([\w'-]{3,})", ask.casefold())]:
        if word in SMALL or (word := re.sub(r"(?<=\w{3})(?:ies|s)$", "", word)) in had or word in SMALL:
            continue
        had.add(word)
        if n := sum(word in x for x in lines):
            own = re.compile(rf"(?<!\w){re.escape(word)}")
            begins = sum(bool(own.search(x)) for x in lines)
            out.append(f"{word!r} is in {n:,} lines" + f" and begins a word in {begins:,} of them" * (begins != n) + (f", {times:,} times in all" if (times := sum(x.count(word) for x in lines)) != n else ""))
    return "; ".join(out[:8])


# ---- what a job saw only in part ------------------------------------------------------
def book(me):
    if getattr(me, "partly", None) is None:
        me.partly = {}
    return me.partly


def seen(me, text, window=None):
    """Keeps which things of this text are only a part. window: it is a window, where most jobs need no more than what shows."""
    text = str(text or "")
    if "(NOT ALL OF IT: " not in text:
        return
    with LOCK:
        rows = [row for line, row in MADE.items() if line in text]
    for name, shown, whole, unit, kept in rows:
        if kept:
            book(me)[name] = shown, whole, unit, window or kept == "counts" and kept


def window(me, w, view):
    """The same for a window that the brain is just told. What it showed in part before is forgotten: it may show all of it by now."""
    rows = book(me)
    at = (getattr(w, "at", None) or {}).get("window_id")
    for name in [name for name, row in rows.items() if row[3] == ("window", at)]:
        del rows[name]
    seen(me, view, ("window", at))


def whole(me, name):
    """All of this one was read by now, or counted by code."""
    me is None or book(me).pop(" ".join(str(name).split())[:100].replace("(", "[").replace(")", "]"), None)


def left(me, goal, answer=False):
    """[name] of what was seen only in part and what his words need all of."""
    import tongue
    goal = str(goal or "")
    ask = goal if tongue.code == "en" else f"{goal}\n{tongue.en(goal)}"
    return [name for name, (_, _, _, window) in book(me).items() if COUNTS.search(ask) or not window and (answer or ALL.search(ask) or tongue.code != "en")]


def owes(me, goal, answer=False):
    """What the brain hears once when it wants to end on a part. answer: it wants to tell him something, and not that something is done."""
    new = [x for x in left(me, goal, answer) if x not in getattr(me, "part_told", ())]
    if not new:
        return ""
    me.part_told = {*getattr(me, "part_told", ()), *new}
    rows = "; ".join(f"{x}: {book(me)[x][0]:,} of {book(me)[x][1]:,} {book(me)[x][2]}" for x in new[:4])
    return (f"you saw only a part ({rows}), and what he wants needs all of it. Read on with the step in that line, or let the program count, add up or find in the whole of it "
            f"with {json.dumps(dict(do='file', act='count', path='...', find='...'))} or, for a table in a window, with {json.dumps(dict(do='cells', tally=dict(where={}, sum='...')))}. If neither goes, end the same way again: he then hears that it was only a part")


def last(me, done):
    """His last sentence, when the answer rests on a part all the same."""
    if not done or done.get("status") not in ("done", "answer", "unproven", "unverified") or not (names := left(me, getattr(me, "goal", ""), done.get("status") == "answer")):
        return done
    say = str(done.get("say") or "")
    if not OWN.search(say):
        rows = [f"{book(me)[x][0]:,} of {book(me)[x][1]:,} {book(me)[x][2]} of {x}" for x in names]
        done["say"] = f"{say} I saw only {' and '.join(rows[:2])}{f', and only a part of {len(rows) - 2} more' if len(rows) > 2 else ''}.".strip()
    return done


# ---- numbers and days as people write them ---------------------------------------------
NUMBER = re.compile(r"[-+\u2212(]?\s*(?:[^\W\d_]{0,3}[$\u20ac\u00a3\u00a5\u20b9]|[A-Z]{3}(?=\s?[-\d]))?\s*[-+\u2212]?(?:\d{1,3}(?:[ \u00a0\u202f'\u2019,.]\d{3})+|\d+)(?:[.,]\d+)?|[-+]?[.,]\d+")
MONEY = re.compile(r"[$\u20ac\u00a3\u00a5\u20b9]|\b(?:USD|EUR|GBP|CHF|JPY|INR|CAD|AUD|SEK|NOK|DKK|PLN)\b")
SIGNS = {"$": "USD", "\u20ac": "EUR", "\u00a3": "GBP", "\u00a5": "JPY", "\u20b9": "INR"}
AROUND = re.compile(r"[\s$\u20ac\u00a3\u00a5\u20b9%()+\u2212-]*(?:USD|EUR|GBP|CHF|JPY|INR|CAD|AUD|SEK|NOK|DKK|PLN|[^\W\d_]{0,3}[$])?[\s$\u20ac\u00a3\u00a5\u20b9%()+\u2212-]*")


def commas(texts):
    """Does a comma stand in front of the cents here? Said by the whole column, because 1,234 alone can be both."""
    texts = [t for t in texts if isinstance(t, str)]
    yes = sum(bool(re.search(r"\d,\d{1,2}(?!\d)", t) or re.search(r"\d\.\d{3},\d", t)) for t in texts)
    no = sum(bool(re.search(r"\d\.\d{1,2}(?!\d)", t) or re.search(r"\d,\d{3}\.\d", t) or re.search(r"\d,\d{3},\d{3}", t)) for t in texts)
    return yes > no


def amount(value, comma=False):
    """The number that a cell is, or nothing when it is something else, such as a day, a code or a word."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float, Decimal)):
        return Decimal(str(value))
    text = str(value).strip()
    m = NUMBER.search(text)
    if not m or not AROUND.fullmatch(text[:m.start()]) or not AROUND.fullmatch(text[m.end():]):
        return None
    digits = re.sub(r"[^\d.,]", "", m[0])
    if re.fullmatch(r"0\d+", digits):               # 00417 is a number that only names something
        return None
    digits = digits.replace(".", "").replace(",", ".") if comma else digits.replace(",", "")
    try:
        n = Decimal(digits)
    except InvalidOperation:
        return None
    return -n if re.match(r"\s*\(.*\)\s*$", text) or re.search(r"[-\u2212]", text[:m.end()]) or re.search(r"\d\s*-$", text) else n


def money(value):
    hits = {SIGNS.get(x, x) for x in MONEY.findall(value)} if isinstance(value, str) else set()
    return hits.pop() if len(hits) == 1 else ""


def plain(n):
    text = f"{n:,f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


DAY = re.compile(r"(\d{4})-(\d\d?)(?:-(\d\d?))?(?:[T ](\d\d?):(\d\d)(?::(\d\d))?)?")


def day(value):
    m = DAY.match(str(value).strip())
    return tuple(int(x or 0) for x in m.groups()) if m else None


flat = lambda x: " ".join(str(x if x is not None else "").split()).casefold()


# ---- what is counted ----------------------------------------------------------------
def some(x):
    return [y for y in (x if isinstance(x, (list, tuple)) else [x]) if y not in (None, "")]


def few(counter, most=40):
    rows = counter.most_common()
    return ", ".join(f"{k or '(empty)'}: {n:,}" for k, n in rows[:most]) + (f", and {len(rows) - most:,} more kinds" if len(rows) > most else "")


def sums(rows, what):
    """One number or several currencies, from [(where, value)]. What is no number is said and not taken for zero."""
    comma, by, odd, empty = commas(v for _, v in rows), collections.defaultdict(list), [], 0
    for at, v in rows:
        if v is None or not str(v).strip():
            empty += 1
        elif (n := amount(v, comma)) is None:
            odd.append((at, v))
        else:
            by[money(v)].append((n, at))
    if not by:
        return f"No number stands in {what}."
    if "" in by and len(by) == 2:                   # the sign stands in some of the cells only
        bare = by.pop("")
        by[next(iter(by))].extend(bare)
    out = [f"{what}{f' in {unit}' if unit else ''}: the sum is {plain(sum(n for n, _ in ns))} of {len(ns):,} numbers, average {plain(round(sum(n for n, _ in ns) / len(ns), 4))}, "
           f"smallest {plain(min(ns)[0])} ({min(ns)[1]}), largest {plain(max(ns)[0])} ({max(ns)[1]})" for unit, ns in by.items()]
    whole = [int(n) for ns in by.values() for n, _ in ns if n == n.to_integral_value()] if len(by) == 1 else []
    kinds = collections.Counter(whole)
    if 20 <= len(kinds) <= len(whole) <= 1.2 * len(kinds) and len(kinds) >= .8 * (max(kinds) - min(kinds) + 1):         # they number something one by one: which are missing nobody sees in a sum
        gone, twice = [n for n in range(min(kinds), max(kinds) + 1) if n not in kinds], [n for n, k in kinds.items() if k > 1]
        name = lambda ns: ", ".join(map(str, ns[:40])) + (f" and {len(ns) - 40:,} more" if len(ns) > 40 else "")
        out.append(f"Between {min(kinds)} and {max(kinds)} " + (f"{len(gone):,} whole numbers are missing: {name(gone)}" if gone else "no whole number is missing") + (f"; there more than once: {name(twice)}" if twice else ""))
    if len(by) > 1:
        out.append("These are different currencies: never add them together")
    if odd:
        out.append(f"{len(odd):,} are no number and not in the sum: " + ", ".join(f"{at} {str(v)[:30]!r}" for at, v in odd[:6]) + ("..." if len(odd) > 6 else ""))
    if empty:
        out.append(f"{empty:,} are empty")
    return ". ".join(out) + "."


def tops(rows, what, most=5):
    """The lines with the highest and the lowest number, from [(where, value, line)], or with the last and first day."""
    comma, got = commas(v for _, v, _ in rows), []
    for at, v, line in rows:
        n = day(v) or amount(v, comma)
        if n is not None:
            got.append((n, at, v, line))
    days = [x for x in got if isinstance(x[0], tuple)]
    got = days if len(days) > len(got) / 2 else [x for x in got if not isinstance(x[0], tuple)]
    if not got:
        return f"No number stands in {what}."
    got.sort(key=lambda x: x[0], reverse=True)
    units = {money(v) for _, _, v, _ in got} - {""}
    show = lambda some: "\n".join(f"{at}: {short(' '.join(str(line).split()), 300)}" for _, at, _, line in some)
    same = sum(x[0] == got[0][0] for x in got)
    return (f"{what}, compared in all {len(got):,} that have one" + (f" ({len(rows) - len(got):,} have none)" if len(rows) > len(got) else "") + (f". These are different currencies ({', '.join(sorted(units))}), so the order says nothing" if len(units) > 1 else "") +
            f". {'Latest' if days and got is days else 'Highest'} first{f', {same:,} of them share the first place' if same > 1 else ''}:\n{show(got[:most])}" + (f"\nAnd the {'earliest' if got is days else 'lowest'} of all:\n{show(got[:-3:-1])}" if len(got) > most else ""))


class Table:
    """The whole of a table: rows as [(which row, [cells])], the first one with the headings."""

    def __init__(self, name, rows, unit="row", more=""):
        self.name, self.unit, self.more = name, unit, more
        rows = [(n, list(cells)) for n, cells in rows if any(str(c if c is not None else "").strip() for c in cells)]
        wide = max((len(c) for _, c in rows), default=0)
        at = next((i for i, (_, c) in enumerate(rows[:6]) if sum(bool(flat(x)) for x in c) >= min(2, wide) and all(isinstance(x, str) or x is None for x in c) and not any(amount(x) is not None or day(x) for x in c)), None)
        self.heads = [" ".join(str(x or "").split()) for x in rows[at][1]] if at is not None else []
        self.heads += [""] * (wide - len(self.heads))
        self.rows = [(n, c + [""] * (wide - len(c))) for n, c in rows[at + 1 if at is not None else 0:]]
        self.totals = [n for n, c in self.rows if TOTAL.fullmatch(str(next((x for x in c if flat(x)), ""))) and sum(amount(x) is not None for x in c)]
        self.rows = [x for x in self.rows if x[0] not in self.totals]

    def column(self, name):
        want = flat(name)
        for test in (lambda h: h == want, lambda h: want and (want in h or len(h) > 2 and h in want)):
            hits = [i for i, h in enumerate(map(flat, self.heads)) if h and test(h)]
            if len(hits) == 1:
                return hits[0]
        if re.fullmatch(r"[A-Za-z]{1,2}", str(name).strip()) and (i := sum((ord(a) - 64) * 26 ** k for k, a in enumerate(reversed(str(name).strip().upper()))) - 1) < len(self.heads):
            return i
        raise Trouble(f"{self.name} has no one column {str(name)[:60]!r}. Its columns: {', '.join(h or '(no name)' for h in self.heads)[:900]}")

    def called(self, i):
        return self.heads[i] or f"column {i + 1}"

    def test(self, i, want):
        """Does a cell fit? As a function, and how it was understood."""
        name, comma = self.called(i), commas(c[i] for _, c in self.rows)
        if isinstance(want, (list, tuple)):
            tests = [self.test(i, x) for x in want]
            return (lambda v: any(t(v) for t, _ in tests)), f"{name} is one of " + ", ".join(str(x) for x in want)
        text = str(want).strip()
        m = re.match(r"(>=|<=|!=|<>|==?|>|<|!|~)\s*(.*)$", text, re.S) if isinstance(want, str) else None
        sign, value = (m[1].replace("<>", "!=").replace("==", "=") if m[1] != "!" else "!=", m[2].strip().strip("\"'")) if m else ("=", text)
        if sign in (">", "<", ">=", "<="):
            order = {">": lambda a, b: a > b, "<": lambda a, b: a < b, ">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b}[sign]
            if d := day(value):
                short = 3 if re.fullmatch(r"\d{4}-\d\d?-\d\d?", value) else 2 if re.fullmatch(r"\d{4}-\d\d?", value) else 6
                if not any(day(c[i]) for _, c in self.rows):
                    raise Trouble(f"the days in {name} are not written like 2026-03-31, so I cannot compare them. They look like {', '.join(dict.fromkeys(str(c[i]) for _, c in self.rows[:40] if flat(c[i])))[:120]}. Name the exact words, or let a script do it")
                return (lambda v: (x := day(v)) is not None and order(x[:short], d[:short])), f"{name} {sign} {value}"
            n = amount(value)
            if n is None:
                raise Trouble(f"{sign} needs a number or a day like 2026-03-31, not {value!r}")
            return (lambda v: (x := amount(v, comma)) is not None and order(x, n)), f"{name} {sign} {value}"
        w, n = flat(value), amount(value)
        same = lambda v: flat(v) == w or n is not None and amount(v, comma) == n
        has = lambda v: bool(w) and w in flat(v)
        if sign == "~" or sign == "=" and w and not any(same(c[i]) for _, c in self.rows) and any(has(c[i]) for _, c in self.rows):
            kinds = collections.Counter(" ".join(str(c[i]).split()) for _, c in self.rows if has(c[i]))
            return has, f"{name} has {value!r} in it" + (f" ({few(kinds, 8)})" if sign != "~" else "")
        if sign == "=":
            kinds = {" ".join(str(c[i]).split()) for _, c in self.rows if same(c[i])}
            near = collections.Counter(" ".join(str(c[i]).split()) for _, c in self.rows if has(c[i]) and not same(c[i]))
            return same, f"{name} is {value or 'empty'}" + (f" (written {', '.join(sorted(kinds))})" if len(kinds) > 1 else "") + (f"; not counted, but it stands in {few(near, 5)}" if near else "")
        return (lambda v: not same(v)), f"{name} is not {value or 'empty'}"

    def count(self, spec):
        tests, how, rows = [], [], self.rows
        for name, want in (spec.get("where") or {}).items():
            i = self.column(name)
            t, said = self.test(i, want)
            tests.append((i, t))
            how.append(said)
        find, without = [flat(x) for x in some(spec.get("find"))], [flat(x) for x in some(spec.get("not"))]
        how += [f"{x!r} in any cell" for x in find] + [f"without {x!r}" for x in without]
        rows = [(n, c) for n, c in rows if all(t(c[i]) for i, t in tests) and all(any(f in flat(x) for x in c) for f in find) and not any(f in flat(x) for x in c for f in without)]
        label = lambda n: f"{self.unit} {n}"
        out = [f"Counted over all of {self.name}{self.more}: {len(self.rows):,} rows under the headings" + (f" ({', '.join(map(label, self.totals[:5]))} {'is a total' if len(self.totals) == 1 else 'are totals'} and left out)" if self.totals else "") + f". Columns: {', '.join(h or '(no name)' for h in self.heads)[:600]}."]
        if how:
            out.append(f"{len(rows):,} of them fit: {'; '.join(how)}.")
        for name in some(spec.get("sum")):
            i = self.column(name)
            out.append(sums([(label(n), c[i]) for n, c in rows], self.called(i)))
        text = lambda c: " | ".join(" ".join(str(x if x is not None else "").split()) for x in c).rstrip(" |")
        for name in some(spec.get("top")):
            i = self.column(name)
            out.append(tops([(label(n), c[i], text(c)) for n, c in rows], self.called(i)))
        for name in some(spec.get("by")):
            m = re.fullmatch(r"(?i)(.+?)\s*:\s*(year|month|day|hour)", str(name))        # "Date:month"
            i, groups, cut_ = self.column(m[1] if m else name), collections.defaultdict(list), m and dict(year=4, month=7, day=10, hour=13)[m[2].lower()]
            if m and not any(day(c[i]) for _, c in rows):
                raise Trouble(f"the days in {self.called(i)} are not written like 2026-03-31, so they cannot be put together by {m[2].lower()}. They look like {', '.join(dict.fromkeys(str(c[i]) for _, c in rows[:40] if flat(c[i])))[:120]}")
            for n, c in rows:
                groups[" ".join(str(c[i] if c[i] is not None else "").split())[:cut_]].append((n, c))
            out.append(f"By {self.called(i)}{f' ({m[2].lower()})' if m else ''}, {len(groups):,} different: {few(collections.Counter({k: len(v) for k, v in groups.items()}))}.")
            for of in some(spec.get("sum")):
                j = self.column(of)
                out += [f"{self.called(i)} {k or '(empty)'}: {sums([(label(n), c[j]) for n, c in v], self.called(j))}" for k, v in sorted(groups.items(), key=lambda x: -len(x[1]))[:25]] + ([f"({len(groups) - 25:,} more groups are not listed)"] if len(groups) > 25 else [])
        if how or spec.get("list"):
            out.append(listed([(label(n), text(c)) for n, c in rows], ROOM - sum(map(len, out)), spec.get("from")))
        return "\n".join(filter(None, out))


def listed(rows, room, start=None):
    """The hits themselves, as many as fit, and from where to go on."""
    first = int(m[0]) if (m := re.search(r"\d+", str(start or ""))) else 0
    number = lambda at: int(m[0]) if (m := re.search(r"\d+", at)) else 0
    before, rows = len(rows), [x for x in rows if number(x[0]) >= first]
    skipped, out, size = before - len(rows), [], 0
    for at, text in rows:
        line = f"{at}: {text if len(text) <= 400 else text[:400] + f' ... ({len(text) - 400:,} more letters)'}"
        size += len(line) + 1
        if size > max(room, 900) and out:
            out.append(f"({len(rows) - len(out):,} more fit and are counted above but not listed. For them the same step with \"from\":{number(at)})")
            break
        out.append(line)
    return "\n".join(["They are:" if not skipped else f"They are, without the {skipped:,} before that:", *out]) if out else ""


class Lines:
    """The whole of a text, line by line."""

    def __init__(self, name, text, more=""):
        self.name, self.more, self.lines = name, more, text.splitlines()

    @staticmethod
    def value(line, what):
        """What stands right behind this text in the line, or its word with that number."""
        if isinstance(what, int) or re.fullmatch(r"\d{1,2}", str(what)):
            bits = line.split()
            return bits[int(what) - 1].strip("[](){}<>,;:\"'") if 0 < int(what) <= len(bits) else None
        i = line.casefold().find(str(what).casefold())
        if i < 0:
            return None
        rest = re.sub(r"^[\s=:\"'\[(]+", "", line[i + len(str(what)):])
        m = NUMBER.match(rest) or re.match(r"[^\s,;\"'\])]+", rest)
        word = re.match(r"[^\s,;\"'\])]+", rest)
        return (word[0].rstrip(".:") if word and not (m and len(m[0].strip()) > len(word[0]) and amount(m[0]) is not None) else m[0].strip()) if m or word else ""

    @staticmethod
    def number(line, what):
        """The number that belongs to this text in the line: right behind it, as in "took=342", or right in front of it, as in "342 ms"."""
        name = re.escape(str(what))
        if not str(what).isdigit() and (m := re.search(rf"(?<![\w.,])([-+\u2212]?\d[\d.,]*){name}(?!\w)", line, re.I)):
            return m[1]                             # "342ms 200": the unit of the first one
        got = Lines.value(line, what)
        if got and (amount(got) is not None or day(got)):
            return got
        if got and (m := re.match(r"[-+\u2212]?\d[\d.,]*(?=[^\W\d_]{1,4}$|%?$)", got)):         # "took=342ms"
            return m[0].rstrip(".,")
        m = not str(what).isdigit() and re.search(rf"(?<![\w.,])([-+\u2212]?\d[\d.,]*)\s{name}(?!\w)", line, re.I)
        return m[1] if m else None

    def count(self, spec):
        if spec.get("where"):
            raise Trouble(f"{self.name} is no table with columns. Use find, not, by and sum")
        find, without = [str(x) for x in some(spec.get("find"))], [str(x).casefold() for x in some(spec.get("not"))]
        full = [(n, x) for n, x in enumerate(self.lines, 1) if x.strip()]
        rows = [(n, x) for n, x in full if all(f.casefold() in x.casefold() for f in find) and not any(f in x.casefold() for f in without)]
        out = [f"Counted over all of {self.name}{self.more}: {len(self.lines):,} lines, {len(full):,} of them not empty."]
        # "INFO warned nobody" is no WARN: where the two differ, each number below comes for both, or nobody can tell them apart
        for how, flags in ((", written just like that", 0), ("", re.I)):
            words = [re.compile(rf"(?<!\w){re.escape(f)}(?!\w)", flags) for f in find if re.search(r"\w", f)]
            if strict := [(n, x) for n, x in rows if all(w.search(x) for w in words)]:
                break
        sets = [("", rows)] if not strict or len(strict) == len(rows) else [(f"In the {len(strict):,} lines with {' and '.join(map(repr, find))} as a word of its own{how}: ", strict), (f"In all {len(rows):,} lines, also inside of other words: ", rows)]
        if find or without:
            out.append(f"{len(rows):,} lines have {' and '.join(map(repr, find)) or 'something'} in them{' and not ' + ' or '.join(map(repr, without)) if without else ''}, large and small letters alike.")
            for f in find:
                times = sum(x.casefold().count(f.casefold()) for _, x in rows)
                word = re.compile(rf"(?<!\w){re.escape(f)}(?!\w)", re.I)
                own = sum(bool(word.search(x)) for _, x in rows)
                exact = sum(f in x for _, x in rows)
                extra = [f"{times:,} times in all"] * (times != len(rows)) + [f"as a word of its own in {own:,} lines"] * (own != len(rows) and bool(re.search(r"\w", f))) + [f"written exactly {f!r} in {exact:,} lines"] * (exact != len(rows))
                if extra:
                    out.append(f"{f!r}: {', '.join(extra)}. Take the number that he means.")
        for which, these in sets:
            for what in some(spec.get("sum")):
                got = [(f"line {n}", v) for n, x in these if (v := self.number(x, what) or self.value(x, what)) is not None]
                out.append(which + (sums(got, f"the number at {what!r}" if not str(what).isdigit() else f"word {what}") if got else f"No line has {what!r} in it."))
            for what in some(spec.get("top")):
                out.append(which + tops([(f"line {n}", self.number(x, what), x.strip()) for n, x in these], f"The number at {what!r}" if not str(what).isdigit() else f"Word {what}"))
            for what in some(spec.get("by")):
                kinds = collections.Counter(v for _, x in these if (v := self.value(x, what)) is not None)
                gone = len(these) - sum(kinds.values())
                out.append(f"{which}By {'word ' + str(what) if str(what).isdigit() else 'what stands behind ' + repr(what)}, {len(kinds):,} different: {few(kinds)}." + f" {gone:,} lines have none." * bool(gone))
        if find or without or spec.get("list"):
            out.append(listed([(f"line {n}", x.strip()) for n, x in rows], ROOM - sum(map(len, out)), spec.get("from")))
        return "\n".join(filter(None, out))


def records(text, ext):
    """The rows of a JSON file that is a list of records, else nothing."""
    try:
        data = [json.loads(x) for x in text.splitlines() if x.strip()] if ext in ("jsonl", "ndjson") else json.loads(text)
    except ValueError:
        return None
    if isinstance(data, dict):
        lists = [(k, v) for k, v in data.items() if isinstance(v, list) and v and all(isinstance(x, dict) for x in v)]
        data = lists[0][1] if len(lists) == 1 else None
    if not isinstance(data, list) or not data or not all(isinstance(x, dict) for x in data):
        return None
    heads = list(dict.fromkeys(k for x in data for k in x))
    say = lambda v: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list, bool)) else "" if v is None else v if isinstance(v, (int, float)) else str(v)
    return [(0, heads), *((n, [say(x.get(k)) for k in heads]) for n, x in enumerate(data, 1))]


def of_text(name, text, ext, more=""):
    """A text file as what it is: a table, a list of records or lines."""
    import tidy
    text = text.removeprefix("\ufeff")
    if ext in ("csv", "tsv"):
        csv.field_size_limit(max(csv.field_size_limit(), len(text) + 1))
        return Table(name, enumerate(csv.reader(io.StringIO(text, None), delimiter=tidy.mark(text, ext)), 1), more=more)
    if ext in ("json", "jsonl", "ndjson") and (rows := records(text, ext)):
        return Table(name, rows, "record", more)
    return Lines(name, text, more)
