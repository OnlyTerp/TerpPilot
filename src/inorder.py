"""He says in which order rows are to stand: cheapest first, by date, A to Z. A model writes eighteen right rows and puts two of them in the wrong place, and says that it is done.
Before such a table goes into a box, its rows are put in that order here: the same rows, letter for letter, in another order. Only if his words name one order and every row has one value for it. Else it stays as it was written."""
import datetime
import re
import unicodedata

UP, DOWN = r"(?:cheapest|least expensive|lowest|smallest)", r"(?:most expensive|dearest|priciest|highest|biggest|largest)"
FIRST = r"(?: (?:price|prices|cost|amount|one|ones))?,? (?:first(?=\s*(?:[,.;!?)]|$|(?:and|then|with|in|into|on)\b))|(?:on|at the) top\b)"
HEAD = r"(?<!\bthe )|(?<=\bwith the )"
RULES = [                       # his words, what is compared, does the largest come first
    (rf"(?:{HEAD})\b{UP}{FIRST}|\bcheapest to (?:the )?(?:most expensive|dearest)\b|\blowest to highest\b", "number", False),
    (rf"(?:{HEAD})\b{DOWN}{FIRST}|\bmost expensive to (?:the )?cheapest\b|\bhighest to lowest\b", "number", True),
    (rf"(?:{HEAD})\b(?:earliest|oldest|soonest){FIRST}|\bchronological(?:ly)?\b", "date", False), (rf"(?:{HEAD})\b(?:newest|latest|most recent){FIRST}", "date", True),
    (r"\balphabetical(?:ly)?\b|\ba(?: to |-)z\b", "text", False), (r"\bz(?: to |-)a\b", "text", True)]
BY = re.compile(r"\b(?:sort|sorted|order|ordered|arranged?|listed)(?: (?!by\b)[\w']+){0,3} by (?:the |its |their )?(\w+)(?: (?:and|then)(?: by)? (?:the )?(\w+))?")
NEGATED = re.compile(r"\b(?:not|don't|never) (?:(?:from|in|with) )?(?:the )?$")
UNSURE = re.compile(r"\b(?:reverse|descending|(?:not|don't|never) (?:sort|sorted|order|ordered|arrange|put|place|list)|(?:leave|keep) (?:the |its |their )?(?:order|rows))\b")
MONEY = {"price", "prices", "cost", "costs", "amount", "amounts"}
AMOUNT = re.compile(r"([$€£¥]|[A-Z]{3}(?= ?\d))? ?(-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{1,2})?|-?\d+(?:\.\d{3})*,\d{2}) ?([€£]|[A-Z]{3})?")
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
DAYS = [re.compile(x) for x in (r"(?P<y>\d{4})-(?P<m>\d\d)-(?P<d>\d\d)(?:[ T](?P<t>\d\d:\d\d))?", r"(?P<n>[A-Z][a-z]{2,8})\.? (?P<d>\d{1,2})(?:,? (?P<y>\d{4}))?(?:,? (?P<t>\d\d:\d\d))?",
                                r"(?P<d>\d{1,2})\.? (?P<n>[A-Z][a-z]{2,8})\.?(?: (?P<y>\d{4}))?(?:,? (?P<t>\d\d:\d\d))?")]


def wanted(said):
    """(what is compared, does the largest come first, the column he named), or None if he named no order or more than one."""
    said = " ".join((said or "").casefold().replace("’", "'").split())
    named = list(BY.finditer(said))
    matches = named.copy()
    found = set()
    for rule, kind, down in RULES:
        for match in re.finditer(rule, said):
            matches.append(match)
            found.add((kind, down))
    if any(NEGATED.search(said, 0, match.start()) for match in matches):
        return None
    if len(found) > 1 or len(named) > 1 or not found and not named or UNSURE.search(said):
        return None
    kind, down = found.pop() if found else ("", False)
    return kind, down, (named[0][1], named[0][2] or "") if named else ("", "")


def numbers(cells):
    """Every one an amount, all in the same money and written in the same way. Else None."""
    parts = [AMOUNT.fullmatch(x) for x in cells]
    if not all(parts) or len({(m[1] or "") + (m[3] or "") for m in parts}) > 1:
        return None
    comma = [bool(re.search(r",\d{2}$", m[2])) for m in parts]
    if any(comma) and not all(comma):
        return None
    return [float(m[2].replace(".", "").replace(",", ".") if comma[0] else m[2].replace(",", "")) for m in parts]


def dates(cells):
    for shape in DAYS:
        if all(found := [shape.fullmatch(x) for x in cells]):
            out = []
            for m in found:
                m = m.groupdict()
                month = int(m["m"]) if m.get("m") else MONTHS.index(m["n"][:3].casefold()) + 1 if m["n"][:3].casefold() in MONTHS else 0
                try:
                    datetime.date(int(m["y"] or 2000), month, int(m["d"]))
                except ValueError:
                    return None
                out.append((int(m["y"] or 0), month, int(m["d"]), m["t"] or ""))
            some = {x[0] > 0 for x in out}, {bool(x[3]) for x in out}
            around = not out[0][0] and any(x[1] > 10 for x in out) and any(x[1] < 3 for x in out)      # December and January without a year
            return None if any(len(x) > 1 for x in some) or around else out
    return None


def texts(cells):
    return [unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode().casefold() for x in cells] if all(re.match(r"[^\W\d_]", x) and unicodedata.normalize("NFKD", x)[0].isascii() for x in cells) else None


READ = dict(number=numbers, date=dates, text=texts)


def keys(rows, rule):
    """(how many lines at the top are no rows, what each row is compared by), or None if that is not certain."""
    kind, _, (named, second) = rule
    head, table = rows[0], list(zip(*rows))
    name = lambda x: re.sub(r"\W+", " ", x.casefold()).strip()
    same = lambda a, b: a == b or a.rstrip("s") == b.rstrip("s")
    titles = [name(x) for x in head]
    if second and any(same(second, x) for x in titles):
        return None
    if any([re.sub(r"[.)]$", "", x) for x in column[skip:]] == [str(n + 1) for n in range(len(column) - skip)] for column in table for skip in (0, 1)):
        return None                             # they are numbered, and the numbers would be wrong
    if named and (at := [n for n, x in enumerate(titles) if same(named, x)]):
        if len(at) > 1:
            return None
        cells = table[at[0]][1:]
        got = READ[kind](cells) if kind else numbers(cells) or dates(cells) or texts(cells)
        return got and (1, got)
    if named:
        if named in MONEY and kind in ("", "number"):
            kind = "number"
        elif named in ("date", "dates") and kind in ("", "date"):
            kind = "date"
        else:
            return None
    if kind == "text":                          # which column, if there are several?
        return None
    for skip in (0, 1):                         # with a first line that says what is in the columns, or without
        found = [(column, got) for column in table if len(column) > skip + 1 and (got := READ[kind](column[skip:]))]
        if kind == "number" and len(found) > 1:
            found = [x for x in found if re.search(r"[$€£¥]|[A-Z]{3}", x[0][-1])]
        if found:
            return (skip, found[0][1]) if len(found) == 1 else None
    return None


def cut(line):
    """The cells of a row, or of a line of a list with one amount or date at its end. None: it is neither."""
    if "\t" in line or line.count("|") > 1:
        return [x.strip() for x in (line.split("\t") if "\t" in line else line.strip().strip("|").split("|"))]
    if m := re.fullmatch(r"\s*[-*•] (.+?)(?:: | - | – | — |, )(\S.*)", line):
        return ["•", m[1], m[2].strip()]
    return None


def put_right(text, said):
    """The text with its rows in the order that he asked for, or as it is."""
    if not isinstance(text, str) or text.count("\n") < 1 or not (rule := wanted(said)):
        return text
    lines = re.split(r"(\r\n|\n|\r)", text)     # every other one is the end of a line
    at = 0
    while at < len(lines):
        first, end = cut(lines[at]), at + 2
        while first and end < len(lines) and (row := cut(lines[end])) and len(row) == len(first):
            end += 2
        block = lines[at:end:2] if first else []
        rows = [cut(x) for x in block]
        line = len(rows) > 2 and all(re.fullmatch(r":?-{2,}:?", x) for x in rows[1])          # the line under the head of a table
        if line:
            rows.pop(1)
        if len(rows) > 1 and not any(x.startswith("=") for row in rows for x in row) and (got := keys(rows, rule)):
            skip, by = got
            total = rule[0] != "date" and len(by) > 2 and isinstance(by[0], float) and any(abs(2 * x - sum(by)) < .006 for x in (by[0], by[-1]))      # one of them is the sum of the others
            if not total and len(by) == len(rows) - skip and not (line and not skip):
                top = skip + line
                body = block[top:]
                lines[at + 2 * top:end:2] = [body[n] for n in sorted(range(len(body)), key=by.__getitem__, reverse=rule[1])]
        at = max(end, at + 2)
    return "".join(lines)
