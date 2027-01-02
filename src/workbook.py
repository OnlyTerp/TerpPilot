"""Questions and derived columns for the table under the cursor. No generated code or model arithmetic.

Boxes use office.py's zero-based inclusive coordinates. A marked range is a boundary, not a hint.
Only addresses and constants we generate go into formulas; names and other cell contents stay data.
"""
import collections
import datetime as dt
import math
import re
from decimal import Decimal

import office
from pc import Trouble


THIS = r"(?:this|that(?: one)?|it|these|those|the|my)(?: (?:table|sheet|data|rows|invoices|sales|amounts?|balances?|monthly totals))?"
RULES = [(act, re.compile(pattern)) for act, pattern in {
    "month": rf"(?:(?:sum|total|add up|break down|group) {THIS}|break {THIS} down|add {THIS} up) (?:month )?by month|(?:show me |give me |make )?(?:the )?monthly totals(?: for {THIS})?",
    "owes": r"(?:who|which (?:client|customer|account)) (?:owes (?:(?:us|me) )?the most|has the (?:highest|biggest|largest) (?:outstanding )?balance)(?: here)?|who(?:'s|s| has) got the (?:highest|biggest|largest) (?:outstanding )?balance",
    "names": r"(?:clean(?: up)?|tidy(?: up)?|trim(?: the extra spaces (?:in|from))?) (?:my|this|the|that|these|those) (?:customer |client )?(?:names|names? column)",
    "late": r"(?:highlight|flag|mark) (?:(?:all|the|these|everything|anything|what's|that are) )*(?:past due|overdue|late)(?: (?:invoices|bills|payments|rows|items))?",
    "due": r"(?:show me )?what(?:'s|s| is) (?:overdue|past due)",
    "explain": r"(?:explain|walk me through) (?:this|the|that) formula|what does (?:this|that|the) formula (?:do|mean)",
    "repair": r"(?:fix|repair|mend) (?:this|the|that) formula",
    "chart": rf"(?:make|create|draw|give me) (?:a )?(?:chart|graph) (?:of|from|for) {THIS}|(?:chart|plot|graph) {THIS}",
    "combine": r"(?:put|combine|merge|stack|join) (?:the|these|those|my) (?:three|3) (?:open )?(?:files|sheets|spreadsheets|workbooks)(?: together)?",
    "summary": rf"(?:turn {THIS} into (?:a )?(?:one page |1 page )?summary|(?:make|write|give me) (?:a )?(?:one page |1 page )?summary of {THIS}|summarize {THIS}) in (?:word|writer)",
    "slides": rf"(?:(?:make|create|give me) )?(?:five|5) (?:power ?point )?slides (?:of|from|for) {THIS}|turn {THIS} into (?:a )?(?:five|5) slide (?:deck|presentation)",
}.items()]


def request(text):
    return next((act for act, pattern in RULES if pattern.fullmatch(text)), None)


HEADS = {
    "customer": {"customer", "client", "name", "account", "company", "customer name", "client name"},
    "amount": {"amount", "sales", "revenue", "total", "invoice amount", "invoice total", "price", "value", "gross"},
    "date": {"date", "invoice date", "sale date", "order date", "transaction date", "issued", "created"},
    "due": {"due date", "due", "payment due", "deadline", "date due"},
    "paid": {"paid", "amount paid", "paid amount", "payments", "payment"},
    "status": {"status", "payment status", "paid status"},
    "balance": {"balance", "outstanding", "balance due", "amount due", "outstanding balance", "unpaid", "owed", "remaining"},
}


def bounded(box):
    if not box or None in box or (box[2] - box[0] + 1) * (box[3] - box[1] + 1) > office.MAX_CELLS:
        raise Trouble(f"select one table with its headings, up to {office.MAX_CELLS:,} cells")
    return box


def selection(app):
    box = bounded(app.marked())
    if box[:2] == box[2:]:
        box = bounded(app.region(*box[:2]))
        # A blank row can split one table into two regions. Do not silently lose either half.
        top, left, bottom, right = box
        end = app.used()[2]
        for row in (top - 2, bottom + 2):
            if 0 <= row <= end and any(v != "" for v in app.values((row, left, row, right))[0]):
                raise Trouble("there are more rows across a gap. Select the whole table with its headings")
    return box


def clean(value):
    return " ".join(str(value).split())


def money(value):
    return f"{value:,.2f}".removesuffix(".00")


def same(actual, expected):
    if isinstance(expected, bool) or isinstance(actual, bool):
        return isinstance(actual, bool) and isinstance(expected, bool) and actual == expected
    if isinstance(expected, (int, float, Decimal)):
        return isinstance(actual, (float, int)) and math.isclose(actual, float(expected), rel_tol=1e-13, abs_tol=1e-8)
    return actual == expected


class Table:
    def __init__(self, box, data, names=False):
        self.box, self.head, self.data = box, data[0], data[1:]
        self.heads = [office.simple(v) for v in self.head]
        self.first = box[0] + 1
        if names and len(self.head) == 1 and self.heads[0] not in HEADS["customer"]:
            self.heads, self.data, self.first = ["name"], data, box[0]
        if not self.data or not any(any(v != "" for v in row) for row in self.data):
            raise Trouble("select the rows to work on, including their headings")
        if not all(self.heads) or len(set(self.heads)) != len(self.heads):
            raise Trouble("select one table with a different heading in each column")

    def col(self, kind, optional=False):
        found = [i for i, name in enumerate(self.heads) if name in HEADS[kind]]
        if len(found) > 1:
            raise Trouble(f"there are several {kind} columns. Select just the one table and columns to use")
        if not found and not optional:
            raise Trouble(f"include a {kind} column with its heading in the selection")
        return found[0] if found else None

    def addr(self, y, x):
        return f"{office.letters(self.box[1] + x)}{y + 1}"

    def span(self, x):
        return f"{self.addr(self.first, x)}:{self.addr(self.box[2], x)}"

    def rows(self):
        for y, row in enumerate(self.data, self.first):
            if not any(v != "" for v in row):
                continue
            if any(office.simple(v) in {"total", "grand total", "subtotal"} for v in row if isinstance(v, str)):
                raise Trouble(f"row {y + 1} looks like a total. Select only the original rows with their headings")
            yield y, row

    def number(self, y, row, x):
        v = row[x]
        if type(v) not in (int, float) or not math.isfinite(v):
            raise Trouble(f"make {self.addr(y, x)} a number first, so it is not left out")
        return Decimal(str(v))

    def one_currency(self):
        """Dollars and euros do not add up."""
        for x, name in enumerate(self.heads):
            if name in ("currency", "currency code", "ccy") and len({clean(row[x]).upper() for _, row in self.rows() if row[x] != ""}) > 1:
                raise Trouble("there is more than one currency in it. Select the rows of one")

    def date(self, y, row, x):
        text = str(row[x]).strip()
        if office.ISO_DAY.fullmatch(text):
            try:
                return dt.date.fromisoformat(text[:10])
            except ValueError:
                pass
        raise Trouble(f"use a real date or YYYY-MM-DD in {self.addr(y, x)}. I won't guess the month")

    def months(self):
        when = self.col("date", True)
        if when is None:
            when = self.col("due")
        amount = self.col("amount", True)
        if amount is None:
            amount = self.col("balance")
        self.one_currency()
        totals = collections.defaultdict(Decimal)
        for y, row in self.rows():
            totals[self.date(y, row, when).isoformat()[:7]] += self.number(y, row, amount)
        return totals, when, amount

    def monthly(self):
        totals, when, amount = self.months()
        dates, numbers = self.span(when), self.span(amount)
        if len(totals) * len(self.data) > 5000000:
            raise Trouble("select fewer months for live totals")
        # Do not pass a month label through date auto-detection. A text date and a serial can coexist.
        keys = f'IF(ISNUMBER({dates}),TEXT({dates},"YYYY-MM"),LEFT(TRIM({dates}),7))'
        rows, expected = [["Month", "Total"]], [["Month", "Total"]]
        for month, total in sorted(totals.items()):
            rows.append(["'" + month, f'=SUMPRODUCT(({keys}="{month}")*{numbers})'])
            expected.append([month, total])
        return rows, expected

    def names(self):
        x = self.col("customer")
        rows, expected = [["Clean name"]], [["Clean name"]]
        for y, row in enumerate(self.data, self.first):
            if not isinstance(row[x], str):
                raise Trouble(f"{self.addr(y, x)} is not a name")
            cell = self.addr(y, x)
            rows.append([f'=IF({cell}="","",TRIM(SUBSTITUTE({cell},CHAR(160)," ")))'])
            expected.append([clean(row[x])])
        return rows, expected

    def balances(self):
        balance = self.col("balance", True)
        amount = self.col("amount", True) if balance is None else None
        paid, status = (self.col(kind, True) for kind in ("paid", "status"))
        if balance is None and (amount is None or paid is None and status is None):
            raise Trouble("include the balance, or both the amount and what was paid")
        self.one_currency()
        for y, row in self.rows():
            if balance is not None:
                left = self.number(y, row, balance)
            else:
                left = self.number(y, row, amount)
                if paid is not None and type(row[paid]) in (int, float):
                    left -= self.number(y, row, paid)
                else:
                    x = status if status is not None else paid
                    state = office.simple(row[x])
                    if state in ("paid", "yes", "true", "settled", "closed"):
                        left = Decimal(0)
                    elif state not in ("no", "false", "unpaid", "open", "pending", "overdue", "past due", "outstanding"):
                        raise Trouble(f"I cannot tell what was paid at {self.addr(y, x)}")
            yield y, row, left

    def debtor(self):
        x, totals, names = self.col("customer"), collections.defaultdict(Decimal), {}
        for y, row, left in self.balances():
            name = clean(row[x])
            if not name:
                raise Trouble(f"there is no customer at {self.addr(y, x)}")
            key = name.casefold()
            totals[key] += left
            names.setdefault(key, name)
        most = max(totals.values())
        if most <= 0:
            return "No customer has a positive balance."
        top = [names[k] for k, v in totals.items() if v == most]
        return f"{office.cut(', '.join(top), 220)} {'each owe' if len(top) > 1 else 'owes'} the most: {money(most)}."

    def overdue(self):
        due, today = self.col("due"), dt.date.today()
        return [(y, left) for y, row, left in self.balances() if left > 0 and self.date(y, row, due) < today]

    def indicators(self, act):
        """Live in-cell bars and flags where the browser exposes cells but not native chart objects."""
        if act == "chart":
            if len(self.head) != 2:
                raise Trouble("select one label column and one numeric column to chart")
            numbers = {y: self.number(y, row, 1) for y, row in self.rows()}
            peak = max(numbers.values())
            if peak <= 0 or min(numbers.values()) < 0:
                raise Trouble("select non-negative numbers with at least one positive value")
            rows, expected = [["Chart"]], [["Chart"]]
            for y, _ in enumerate(self.data, self.first):
                cell = self.addr(y, 1)
                rows.append([f'=IF({cell}="","",REPT("|",ROUND(30*{cell}/MAX({self.span(1)}),0)))'])
                expected.append(["|" * int(numbers.get(y, 0) * 30 / peak + Decimal(".5"))])
            return rows, expected
        late = dict(self.overdue())
        due, balance = self.col("due"), self.col("balance", True)
        if balance is None:
            amount, paid = self.col("amount"), self.col("paid")
            for y, row in self.rows():
                self.number(y, row, paid)
        rows, expected = [["Due status"]], [["Due status"]]
        for y, _ in enumerate(self.data, self.first):
            cell = self.addr(y, due)
            left = self.addr(y, balance) if balance is not None else f"{self.addr(y, amount)}-{self.addr(y, paid)}"
            rows.append([f'=IF(AND({left}>0,IFERROR(IF(ISNUMBER({cell}),{cell},DATEVALUE({cell})),TODAY())<TODAY()),"OVERDUE","")'])
            expected.append(["OVERDUE" if y in late else ""])
        return rows, expected


FUNCTIONS = {"SUM": "adds the numbers in", "AVERAGE": "takes the mean of", "COUNT": "counts numeric cells in", "MIN": "finds the lowest number in", "MAX": "finds the highest number in"}
SIMPLE = re.compile(r"=\s*([A-Z]+)\s*\(\s*(\$?[A-Z]{1,3}\$?[1-9]\d*(?::\$?[A-Z]{1,3}\$?[1-9]\d*)?)\s*(\)?)", re.I)


def formula(at, text, result, repair=False):
    if not isinstance(text, str) or not text.startswith("="):
        raise Trouble(f"select one cell containing a formula, not {at}")
    match = SIMPLE.fullmatch(text)
    if not repair:
        if match and match[1].upper() in FUNCTIONS:
            explanation = f"{FUNCTIONS[match[1].upper()]} {match[2]}"
        elif m := re.fullmatch(r"=([A-Z]+\d+)\s*([-+*/])\s*([A-Z]+\d+|\d+)", text, re.I):
            op = {"-": "minus", "+": "plus", "*": "times", "/": "divided by"}[m[2]]
            explanation = f"is {m[1]} {op} {m[3]}"
        else:
            explanation = f"uses {office.cut(text, 240)}"
        return f"{at} {explanation}. The result is {office.said(result)}."
    if not match:
        raise Trouble("I can mend a misspelled sum or a missing closing bracket on a range. I won't guess a replacement")
    name, ref, closed = match.groups()
    name = name.upper()
    if name in {"SUUM", "SUMM", "SMU", "SOM", "SUME"}:
        name = "SUM"
    elif name not in FUNCTIONS or closed:
        raise Trouble("I can't identify a safe repair for that formula")
    source, dest = bounded(office.boxed(ref)), office.boxed(at)
    if source[0] <= dest[0] <= source[2] and source[1] <= dest[1] <= source[3]:
        raise Trouble("that formula would refer to itself")
    return f"={name}({ref})"


def output(app, table, rows, expected):
    top, left = table.box[0], app.used()[3] + 2
    box = bounded((top, left, top + len(rows) - 1, left + len(rows[0]) - 1))
    if box[3] >= 16384 or box[2] >= 1048576 or any(v not in (None, "") for row in app.formulas(box) for v in row):
        raise Trouble("there isn't an empty block to the right of the data")
    def go():
        app.write(box, rows)
        app.calculate(box)
        read = app.values(box)
        for y, row in enumerate(expected):
            for x, want in enumerate(row):
                if not same(read[y][x], want):
                    raise Trouble(f"{office.letters(left + x)}{top + y + 1} didn't match when I checked it. I took the change back")
        app.show(box)
        return f"{rows[0][0]}: {len(rows) - 1:,} rows in {office.called(box)}."
    return None, go


def combine(app, table):
    opened = sorted(app.open_tables(), key=lambda item: item[0])
    here = app.identity()
    if len(opened) != 3 or sum(key == here for _, key, _ in opened) != 1:
        raise Trouble("leave just the three spreadsheets to combine open, each showing the table to use")
    files = [(name, key, other.title(), other.marked()) for name, key, other in opened]
    prompt = ", ".join(f"{name} ({sheet})" for name, _, sheet, _ in files)
    question = office.Ask("Combine the values from these three tables alongside this one", prompt, (here, files, table.box, table.head))

    def go():
        rows = [table.head] + [row for _, row in table.rows()]
        for _, key, other in opened:
            if key == here:
                continue
            box = selection(other)
            source = Table(box, other.values(box))
            if set(source.heads) != set(table.heads):
                raise Trouble("the three tables need the same headings. Nothing was combined")
            order = [source.heads.index(k) for k in table.heads]
            rows.extend([row[i] for i in order] for _, row in source.rows())
        if len(rows) * len(table.head) > office.MAX_CELLS:
            raise Trouble("the combined rows are too large for one change")
        # A cell containing a formula contributes only its value, never a new link or instruction.
        values = [[office.only_text(v) if isinstance(v, str) else office.cooked(v)[0] for v in row] for row in rows]
        _, put = output(app, table, values, rows)
        put()
        return f"Combined {len(rows) - 1:,} rows as values alongside the table."
    return question, go


def work(owner, app, act):
    if act in ("explain", "repair"):
        box = bounded(app.marked())
        if box[:2] != box[2:]:
            raise Trouble("select just one formula cell")
        at = office.called(box)
        got = formula(at, app.formulas(box)[0][0], app.values(box)[0][0], act == "repair")
        if act == "explain":
            return got
        if isinstance(app, office.Excel) and getattr(app.book, "AutoSaveOn", False) is True:
            raise Trouble("Excel is saving this workbook automatically. Use a local copy for this change")
        question, put = owner.cells_put(app, got, {"at": at})
        def fix():
            put()
            app.calculate(box)
            v = app.values(box)[0][0]
            if not isinstance(v, (float, int)):
                raise Trouble("the repair did not give a number, so I took it back")
            return f"{at} now uses {got} and gives {office.said(v)}."
        return question, fix
    box = selection(app)
    table = Table(box, app.values(box), act == "names")
    if act in ("month", "names", "combine", "chart", "late") and isinstance(app, office.Excel) and getattr(app.book, "AutoSaveOn", False) is True:
        raise Trouble("Excel is saving this workbook automatically. Use a local copy for this change")
    if act in ("month", "names"):
        return output(app, table, *(table.monthly() if act == "month" else table.names()))
    if act == "owes":
        return table.debtor()
    if act == "combine":
        return combine(app, table)
    if act == "chart":
        if box[3] == box[1] or box[3] > 16381 or not all(isinstance(v, (int, float)) for _, row in table.rows() for v in row[1:]):
            raise Trouble("select labels and the numbers to plot, with headings")
        def draw():
            app.chart(box)
            return f"Made a chart linked to {office.called(box)}."
        return None, draw
    if act in ("late", "due"):
        due = table.overdue()
        answer = f"{len(due)} row{'s' * (len(due) != 1)} overdue, {money(sum(v for _, v in due))} outstanding."
        if not due or act == "due":
            return answer
        runs = []
        for y, _ in due:
            if runs and y == runs[-1][2] + 1:
                runs[-1][2] = y
            else:
                runs.append([y, box[1], y, box[3]])
        def highlight():
            for run in runs:
                app.look(tuple(run), {"fill": "yellow"})
            return answer
        return None, highlight
    raise Trouble("choose a table operation")
