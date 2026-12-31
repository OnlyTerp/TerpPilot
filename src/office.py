"""Spreadsheets, documents and presentations in Microsoft Office and LibreOffice.

Each keeps a door open for other programs on the same PC (COM). Through it a whole table is read or written in one call, in the window that is in
front, without the mouse, the keyboard or the clipboard. Nothing is installed or switched on for it.

  Calc, Excel     cells as rows of values                  the same few methods, so everything below them exists once
  Writer, Word    paragraphs, and words found by their text
  Office          the steps, what is asked first, and what the planner is told. It is told anything only while such a window is in front.

Group changes in the program's undo list. For Excel and slide objects without a native undo entry, keep the inverse here.
"""
import collections
import contextlib
import ctypes as c
import datetime as dt
import hashlib
import itertools
import json
import os
import queue
import re
import threading
import time
import types
import urllib.parse
import urllib.request
from ctypes import wintypes as w
from pathlib import Path
from urllib.request import url2pathname

import allofit
import effects
import door
import native
import page                                 # noqa: F401  it sets up COM the same way for every part
import points
import reflex
import saves
import undo
import whichpara
import when
import workbook
from pc import Declined, Trouble

import pythoncom                            # noqa: E402
import pywintypes                           # noqa: E402
import win32com.client.dynamic as late      # noqa: E402

LIBRE = pywintypes.IID("{82154420-0FBF-11d4-8313-005004526AB4}")        # a running LibreOffice answers to this, also the portable one
CELLS, DOC = {"put", "row", "change", "copy", "swap", "total", "sort", "look", "insert", "delete", "read", "tally", "sheet", "table", "draft", "save"}, {"add", "row", "cell", "change", "remove", "order", "look", "read", "draft", "save"}
COLOURS = dict(red=0xC00000, green=0x2E7D32, blue=0x1F5FBF, yellow=0xFFF2A8, orange=0xE67700, purple=0x7048A8, pink=0xF4B6D2, grey=0xD9D9D9, gray=0xD9D9D9, black=0, white=0xFFFFFF, lime=0xB6FF3B)
SUMS = dict(sum="SUM", total="SUM", average="AVERAGE", count="COUNT", max="MAX", min="MIN")
ERRORS = {-2146826288: "#NULL!", -2146826281: "#DIV/0!", -2146826273: "#VALUE!", -2146826265: "#REF!", -2146826259: "#NAME?", -2146826252: "#NUM!", -2146826246: "#N/A", -2146826243: "#SPILL!", -2146826238: "#CALC!"}
BLANK = re.compile(r"'?\s*|=\s*\"\s*\"\s*")       # a cell with this in it is as good as empty
ADDED = re.compile(r"(?i)^(?:grand\s+|sub\s*)?(?:totals?|sum|average|gesamt|summe)\b")
COLUMN_TOTAL = re.compile(r"(?i)=\s*(?:(?:SUM|AVERAGE|COUNT|MAX|MIN)\s*\(|SUBTOTAL\s*\(\s*\d+\s*[,;])\s*([^)]+)\)\s*")
TOTAL_PARTS = re.compile(r'''(?ix)"(?:[^"]|"")*" | (?P<total>\b(?:(?:SUM|AVERAGE|COUNT)(?:IFS?)?|(?:MAX|MIN)(?:IFS)?|SUBTOTAL)\s*\() | [()] |
    (?<![\w.!]) (?:(?P<sheet>'(?:[^']|'')+'|[\w.]+)!)?
    (?P<cells>\$?[A-Z]{1,3}\$?\d+(?:\s*:\s*\$?[A-Z]{1,3}\$?\d+)?) (?![\w.(])''')
MONEY_UNIT = rf"(?:{effects.COIN}|{effects.COIN_AFTER}|NZD|MXN|ZAR|HKD|SGD|dollars?|euros?|pounds?|francs?)"
NUMBER_TEXT = re.compile(rf"(?i)\W*+(?:{MONEY_UNIT}\W*+)?\d[\d.,'’\s]*+\W*+(?:{MONEY_UNIT}\W*+)?")  # also 1 250,50 and CHF 1’250.50
ISO_DAY = re.compile(r"\d{4}-\d\d-\d\d(?: \d\d:\d\d)?")
MONTH_NAME = "(?:" + "|".join(when.MONTHS + [m[:3] for m in when.MONTHS] + ["sept"]) + r")\.?"
TEXT_DATE = re.compile(r"(?i)(?:\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}[./-]\d{1,2}[./-]\d{1,2}"
                       rf"|(?:{MONTH_NAME} \d{{1,2}}|\d{{1,2}} {MONTH_NAME})" r"(?:,? \d{2,4})?)"
                       r"(?:[ T]\d{1,2}:\d\d(?::\d\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d)?)?")
# Only a concern when mixed with real numbers. All-text identifiers still sort as text.
SORT_NUMBER = re.compile(r"[+-]?(?:(?:\d+(?:[.,]\d*)?|[.,]\d+)[eE][+-]?\d+|\d+\s*/\s*\d+)")
UNPADDED_DATE = re.compile(r"(?:\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}[./-](?:\d[./-]\d{1,2}|\d{1,2}[./-]\d))(?: \d{1,2}:\d\d(?::\d\d)?)?")
MANY = 10                                   # replacing more filled cells than this is asked first, as a "Replace all" button is
NOTE = re.compile(r"\S(?:[.!?]\s+|[。！？]\s*|[^\S\n]*\n\s*)\S")
MAX_CELLS = 200000                          # bound the range before the program builds an array of it
PIECE = 6000                                # letters of a long text the planner gets at once
PLAIN = str.maketrans("\u2018\u2019\u201a\u201c\u201d\u201e\u2010\u2011\u2013\u2014\u00a0\u202f", "'''\"\"\"----  ")      # what Word makes of plain quotes, lines and spaces, and what a model makes of those again

Ask = collections.namedtuple("Ask", "what item state")      # a question for him. state is what it was about: a yes counts only while that is still so


def new_row(n, filled, above, table):
    """Values for a new row of a table go into row n. That they stand there says nothing about the place, so this says no where it is none. filled: is something there already? above: what is in the row over it. table: is there anything higher up?"""
    if filled:
        raise Trouble(f"row {n} is filled already, and he wants a new one. Put it into the first free row under the table, or insert an empty row first")
    if above is not None and not any(str(v) for v in above) and table():
        raise Trouble(f"row {n - 1} above it is empty, so that would be no row of the table. Put it right under the last row of the table")
    if above and (any(COLUMN_TOTAL.fullmatch(str(v)) for v in above) or ADDED.match(str(above[0]))):
        raise Trouble(f"row {n - 1} holds the totals. Insert an empty row {n - 1} first, and put the values there")


# ---- cells and their names ----------------------------------------------------
def letters(n):
    out = ""
    while n >= 0:
        out, n = chr(65 + n % 26) + out, n // 26 - 1
    return out


def number(col):
    n = 0
    for ch in col.upper():
        n = 26 * n + ord(ch) - 64
    return n - 1


def called(box):
    """(1, 2, 9, 2) is C2:C10."""
    a, b = (f"{letters(box[i + 1])}{box[i] + 1}" for i in (0, 2))
    return a if a == b else f"{a}:{b}"


def boxed(at):
    """C2:C10 is (1, 2, 9, 2). Rows ("3:5") and columns ("C") have None where they go on for ever. Nothing if it is no such name."""
    m = re.fullmatch(r"\$?([A-Za-z]{1,3})?\$?([1-9]\d{0,6})?(?::\$?([A-Za-z]{1,3})?\$?([1-9]\d{0,6})?)?", str(at).strip())
    if not m or not any(m.groups()):
        return None
    c0, r0, c1, r1 = m.groups()
    c1, r1 = (c1, r1) if ":" in str(at) else (c0, r0)
    if (c0 is None) != (c1 is None) or (r0 is None) != (r1 is None):
        return None
    cols = sorted(map(number, (c0, c1))) if c0 else (None, None)
    rows = sorted(int(r) - 1 for r in (r0, r1)) if r0 else (None, None)
    return rows[0], cols[0], rows[1], cols[1]


def column_total(formula, first, last, col):
    """A total of exactly these cells in its own column, including a table of one row."""
    m = COLUMN_TOTAL.fullmatch(str(formula))
    return m and boxed(m[1].replace(" ", "")) == (first, col, last, col)


def overlaps(formula, area, sheet, sorting=None):
    """An aggregate uses part of this range. For a sort, a sum across the row itself moves with it."""
    if not isinstance(formula, str) or not formula.startswith("="):
        return False
    first, left, last, right = area
    depth = 0
    for m in TOTAL_PARTS.finditer(formula):
        if m["total"] or depth and m[0] == "(":
            depth += 1
        elif depth and m[0] == ")":
            depth -= 1
        elif depth and m["cells"]:
            if m["sheet"] and m["sheet"].strip("'").replace("''", "'").casefold() != sheet.casefold():
                continue
            box = boxed("".join(m["cells"].split()))
            if not box or box[0] == box[2] == sorting:
                continue
            if box[0] <= last and first <= box[2] and box[1] <= right and left <= box[3]:
                return True
    return False


def fixed_shares(rows, area, col):
    """Every row's own amount divided by the same fixed sum, e.g. B2/SUM($B$2:$B$4)."""
    first, left, last, right = area
    m = re.match(r"(?i)=([A-Z]{1,3})\d+/", str(rows[0][col - left]))
    if not m:
        return False
    name = m[1].upper()
    source = number(name)
    if source == col or not left <= source <= right:
        return False
    total = f"SUM(${name}${first + 1}:${name}${last + 1})"
    for r, row in enumerate(rows, first + 1):
        if str(row[col - left]).upper() != f"={name}{r}/{total}":
            return False
        # A calculated amount can itself depend on the order of the rows.
        if not re.fullmatch(r"-?\d+(?:[.,]\d+)?(?:[Ee][+-]?\d+)?", str(row[source - left])):
            return False
    return True


def year_heading(top, col):
    """A year alone could be a price. Look for the month heading and two month names under it."""
    if len(top) < 3 or not re.fullmatch(r"(?:19|20)\d\d", top[0][col].strip()):
        return False
    months = {word: name for name in when.MONTHS for word in (name, name[:3])}
    for x, label in enumerate(top[0]):
        if str(label).strip().casefold() == "month":
            a, b = (months.get(str(row[x]).strip().rstrip(".").casefold()) for row in top[1:3])
            if a and b and a != b:
                return True
    return False


def lines(box):
    """Whole rows or columns, as 3:5 or C:C."""
    return f"{box[0] + 1}:{box[2] + 1}" if box[1] is None else f"{letters(box[1])}:{letters(box[3])}"


MORE = re.compile(r"(?i)[\d+\-@'.(=/\s]|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|true|false)")


MONEY = re.compile(r"[$€£¥₹₩₺₽₴\u00a4](?!-?[0-9A-F]*\])|\[\$[^\]-]|\b(?:EUR|USD|GBP|CHF|PLN|SEK|NOK|DKK|CZK|kr)\b")          # in the code of a number format. [$-409] is only a country


def only_text(v):
    """Typed into a cell, "007", "1/2" and "Mar 3" turn into something else. The mark in front of them keeps them as they are."""
    return "'" + v if MORE.match(v) else v


def cooked(v):
    """One value the way it is typed into a cell, and how it wants to be shown. None leaves the cell as it is."""
    if v is None or isinstance(v, bool):
        return (None if v is None else f"={str(v).upper()}()"), None
    if isinstance(v, (int, float)):
        return repr(v), None
    v = str(v)
    if v == "" or v[0] == "=" and len(v) > 1:
        return v, None
    if re.fullmatch(r"\d{4}-\d\d-\d\d", v):
        with contextlib.suppress(ValueError):
            dt.date.fromisoformat(v)
            return v, "date"
    m = re.fullmatch(r"(-?)([$€£]?) ?((?:0|[1-9]\d{0,14}|[1-9]\d{0,2}(?:,\d{3})+)(?:\.\d+)?)(%?)", v)
    if m and not (m[2] and m[4]):
        n = m[1] + m[3].replace(",", "")
        return (repr(round(float(n) / 100, 12)) if m[4] else n), "percent" if m[4] else m[2] or None
    return only_text(v), None


DAYS = [(re.compile(p), f) for p, f in ((r"\d{1,2} [A-Z][a-z]{3,} \d{4}", lambda d, m, old: f"{d.day} {m} {d.year}"), (r"\d{1,2} [A-Z][a-z]{2} \d{4}", lambda d, m, old: f"{d.day} {m if ' May ' in old else m[:3]} {d.year}"),
                                       (r"[A-Z][a-z]{3,} \d{1,2}, \d{4}", lambda d, m, old: f"{m} {d.day}, {d.year}"), (r"\d\d\.\d\d\.\d{4}", lambda d, m, old: f"{d:%d.%m.%Y}"))]


def written_like(v, old):
    """A date as the one above it was typed, where that is only text. Between "7 April 2027" and "12 April 2027" a real date would stand there as 04/28/27."""
    if not isinstance(v, str) or not isinstance(old, str) or not re.fullmatch(r"\d{4}-\d\d-\d\d", v):
        return v
    try:
        day = dt.date.fromisoformat(v)
    except ValueError:
        return v
    word = re.search(r"[A-Za-z]{3,}", old)
    if word and not any(m.startswith(word[0].casefold()) for m in when.MONTHS):
        return v
    return next((f(day, when.MONTHS[day.month - 1].title(), old) for p, f in DAYS if p.fullmatch(old.strip())), v)


TOKENS = re.compile(r'"(?:[^"]|"")*"|\{[^}]*\}|(?P<sheet>\'(?:[^\']|\'\')+\'|[^\W\d][\w.]*)!|\$?(?P<own>\'(?:[^\']|\'\')+\'|[^\W\d]\w*)\.(?=\$?[A-Z]{1,3}\$?\d)|[,;]')


def to_calc(f):
    """A formula the way Excel writes it, for Calc: other separators, other sheet names."""
    def one(m):
        t = m[0]
        return t if t[0] == '"' else t.replace(";", "|").replace(",", ";") if t[0] == "{" else f"${m['sheet']}." if m["sheet"] else ";" if t == "," else t
    return TOKENS.sub(one, f) if f[:1] == "=" else f


def from_calc(f):
    def one(m):
        t = m[0]
        return t if t[0] == '"' else t.replace(";", ",").replace("|", ";") if t[0] == "{" else f"{m['own']}!" if m["own"] else "," if t == ";" else t
    return TOKENS.sub(one, f) if f[:1] == "=" else f


def simple(text):
    return " ".join(re.findall(r"\w+", str(text).casefold()))


def cut(text, most=560):
    """What he is asked about. That something is missing is never left out."""
    return text if len(text) <= most else f"{text[:most]} ... and {len(text) - most} more letters"


def said(v):
    """A number the way it is spoken."""
    return f"{round(v, 2):,}".removesuffix(".0") if isinstance(v, float) else str(v)


def day(t, has_date=True, has_time=True):
    t = t.replace(microsecond=0, tzinfo=None) + dt.timedelta(seconds=t.microsecond >= 500000)
    return t.strftime("%H:%M") if not has_date else t.strftime("%Y-%m-%d %H:%M") if has_time and (t.hour or t.minute) else t.strftime("%Y-%m-%d")


def colour(name):
    if name in (None, "", "none"):
        return None
    if m := re.fullmatch(r"#?([0-9a-fA-F]{6})", str(name)):
        return int(m[1], 16)
    if str(name).casefold() not in COLOURS:
        raise Trouble(f"I do not know the colour {name!r}; use one like #1f5fbf")
    return COLOURS[str(name).casefold()]


def bgr(rgb, none):
    """Microsoft has blue first."""
    return none if rgb is None else (rgb & 255) << 16 | rgb & 0xFF00 | rgb >> 16


def looks(how, may, kinds):
    """The looks that were asked for, or what is wrong with them."""
    if not isinstance(how, dict) or not how or set(how) - may:
        raise Trouble(f"looks are {', '.join(sorted(may))}")
    if how.get("align", "left") not in ("left", "center", "right") or how.get("width", "fit") != "fit" or "as" in how and how["as"] not in kinds:
        raise Trouble(f"align is left, center or right, width is fit, and as is one of {', '.join(sorted(kinds))}")
    if "size" in how and not (isinstance(how["size"], (int, float)) and 4 <= how["size"] <= 200):
        raise Trouble("a size is a number from 4 to 200")
    for k in {"color", "fill"} & set(how):
        colour(how[k])
    return how


# ---- LibreOffice --------------------------------------------------------------
class Libre:
    """What Calc and Writer have in common."""
    app = "LibreOffice"

    def __init__(self, made, doc, ctl):
        self.made, self.doc, self.ctl = made, doc, ctl

    @staticmethod
    def raw(thing, name, *a):
        """Python cannot tell by itself that this one is a method."""
        o = thing._oleobj_
        r = o.Invoke(o.GetIDsOfNames(name), 0, pythoncom.DISPATCH_METHOD, True, *a)
        return late.Dispatch(r) if hasattr(r, "GetIDsOfNames") else r

    @staticmethod
    def matrix(rows):
        """The Windows bridge accepts two-dimensional UNO arrays column by column."""
        return list(zip(*rows))

    def struct(self, name, **fields):
        s = self.raw(self.made, "Bridge_GetStruct", "com.sun.star." + name)
        for k, v in fields.items():
            setattr(s, k, v)
        return s

    @contextlib.contextmanager
    def turn(self, title):
        """Everything in here is one entry in the undo list. If something goes wrong half way, it is taken back."""
        if self.doc.isReadonly():
            raise Trouble("this file is open for reading only")
        past, done = self.doc.getUndoManager(), False
        past.enterUndoContext(title)
        try:
            yield
            done = True
        finally:
            past.leaveUndoContext()
            if not done:
                self.back(title)

    def back(self, title, kept=None):
        past = self.doc.getUndoManager()
        if not past.isUndoPossible() or past.getCurrentUndoActionTitle() != title:
            return False
        past.undo()
        return past.isRedoPossible() and past.getCurrentRedoActionTitle() == title

    def kept(self):
        return None

    def on_disk(self):
        url = urllib.parse.urlsplit(self.doc.getURL() or "")
        return Path(url2pathname(url.path)) if url.scheme == "file" and not url.netloc else None

    def store(self):
        """Into its own file and in the format that has, without the question which one to use. Gives the file's name."""
        if not self.doc.hasLocation():
            raise Trouble("this one has no file yet. It needs a name first")
        if self.doc.isReadonly():
            raise Trouble("this file is open for reading only")
        import libre
        import zipfile
        if self.doc.isModified():               # the same guard and the same proof as for its own Save, see libre.py
            try:
                proof = libre.Save(self.doc)
                self.doc.store()
                if not proof.saved(self.doc):
                    raise ValueError(libre.UNSAVED)
            except (AttributeError, OSError, KeyError, ValueError, pythoncom.com_error, zipfile.BadZipFile) as e:
                raise Trouble(libre.UNSAVED) from e
        return urllib.parse.unquote(self.doc.getLocation().rpartition("/")[2])

    @staticmethod
    def paint(r, how, back):
        """The letters. Cells and text have the same names for this."""
        for k, name, yes, no in (("bold", "CharWeight", 150.0, 100.0), ("italic", "CharPosture", 2, 0), ("underline", "CharUnderline", 1, 0)):
            if k in how:
                setattr(r, name, yes if how[k] else no)
        if "size" in how:
            r.CharHeight = float(how["size"])
        for k, name in (("color", "CharColor"), ("fill", back)):
            if k in how:
                rgb = colour(how[k])
                setattr(r, name, -1 if rgb is None else rgb)


class Calc(Libre):
    def __init__(self, *a):
        super().__init__(*a)
        self.sheet = self.ctl.getActiveSheet()

    def title(self):
        return self.sheet.getName()

    def names(self):
        return list(self.doc.getSheets().getElementNames())

    def on(self, name):
        self.sheet = self.doc.getSheets().getByName(name)

    def bring(self, name, new):
        if new:
            self.doc.getSheets().insertNewByName(name, len(self.names()))
        self.on(name)
        if hidden := getattr(self.sheet, "IsVisible", None) is False:
            self.sheet.IsVisible = True
        self.ctl.setActiveSheet(self.sheet)
        return hidden

    def showing(self):
        return self.ctl.getActiveSheet().getName() == self.title()

    def cells(self, box):
        return self.sheet.getCellRangeByName(box if isinstance(box, str) else called(box))

    @staticmethod
    def place(r):
        a = r.getRangeAddress()
        return a.StartRow, a.StartColumn, a.EndRow, a.EndColumn

    def used(self):
        cur = self.sheet.createCursor()
        cur.gotoEndOfUsedArea(False)
        return (0, 0) + self.place(cur)[2:]

    def marked(self):
        try:
            return self.place(self.doc.getCurrentSelection()) if self.showing() else None
        except (pythoncom.com_error, AttributeError):       # several blocks, or a picture
            return None

    def region(self, r, col):
        cur = self.sheet.createCursorByRange(self.cells((r, col, r, col)))
        cur.collapseToCurrentRegion()
        return self.place(cur)

    def formulas(self, box):
        return [[from_calc(f) for f in row] for row in self.cells(box).getFormulaArray()]

    def displayed(self, row, col):
        return self.sheet.getCellByPosition(col, row).getString()

    def values(self, box):
        """What is in the cells. A date is a number in there; only how the cell is shown makes it one."""
        r, first = self.cells(box), self.doc.NullDate
        rows, zero, formats = [list(x) for x in r.getDataArray()], dt.datetime(first.Year, first.Month, first.Day), self.doc.getNumberFormats()
        for y, x in [(y, x) for y, row in enumerate(rows) for x, v in enumerate(row) if v is None][:60]:         # an error
            rows[y][x] = r.getCellByPosition(x, y).getString()
        groups = r.getUniqueCellFormatRanges()
        for i in range(min(groups.getCount(), 40)):
            g = groups.getByIndex(i)
            kind = formats.getByKey(g.getByIndex(0).NumberFormat).Type
            for part in [self.place(g.getByIndex(n)) for n in range(g.getCount())] if kind & 6 else []:
                for y in range(part[0] - box[0], part[2] - box[0] + 1):
                    for x in range(part[1] - box[1], part[3] - box[1] + 1):
                        if isinstance(rows[y][x], (int, float)):
                            with contextlib.suppress(OverflowError):            # 20260331 typed into a cell for dates is the year 57371: that one stays a number, and the rest of the table can be read
                                rows[y][x] = day(zero + dt.timedelta(days=rows[y][x]), kind & 2, kind & 4)
        return rows

    def write(self, box, rows):
        r = self.cells(box)
        notes, held = self.sheet.getAnnotations(), []
        if r.queryContentCells(8).getCount():       # new values take his notes on these cells away, so they are put back
            held = [(a, n.getString()) for a, n in ((n.getPosition(), n) for n in map(notes.getByIndex, range(notes.getCount()))) if box[0] <= a.Row <= box[2] and box[1] <= a.Column <= box[3]]
        r.setArrayFormula("=1")                     # without this Calc's own undo leaves the new values in cells that were empty
        r.setFormulaArray(self.matrix([to_calc(f) for f in row] for row in rows))
        for at, text in held:
            notes.insertNew(at, text)

    def calculate(self, box):
        self.doc.calculate()

    def open_tables(self):
        desk = self.made.createInstance("com.sun.star.frame.Desktop")
        items = desk.getComponents().createEnumeration()
        while items.hasMoreElements():
            doc = items.nextElement()
            if doc.supportsService("com.sun.star.sheet.SpreadsheetDocument"):
                ctl = doc.getCurrentController()
                if ctl and ctl.getFrame().getContainerWindow().isVisible():
                    yield doc.getTitle(), doc.RuntimeUID, Calc(self.made, doc, ctl)

    def identity(self):
        return self.doc.RuntimeUID

    def chart(self, box):
        charts = self.sheet.getCharts()
        name = next(f"TerpPilot {n}" for n in itertools.count(1) if not charts.hasByName(f"TerpPilot {n}"))
        where = self.cells(box)
        corner = self.cells((box[0], box[3] + 2) * 2).Position
        area = self.struct("awt.Rectangle", X=corner.X, Y=corner.Y, Width=14500, Height=8500)
        charts.addNewByName(name, area, (where.getRangeAddress(),), True, True)
        if not charts.hasByName(name) or len(charts.getByName(name).getRanges()) != 1:
            raise Trouble("Calc did not keep the chart")

    def wrong(self, box):
        """A formula that Calc cannot read, as the error it gives, or nothing."""
        bad = self.cells(box).queryFormulaCells(4)
        for a in bad.getRangeAddresses() if bad.getCount() else ():
            cell = self.sheet.getCellByPosition(a.StartColumn, a.StartRow)
            if cell.getError() in (*range(501, 517), 524, 525):
                return cell.getString()
        return None

    def shown_as(self, box, kind, only_plain=False):
        """kind: "date", "percent", "number", "currency", "text", "general", or a money sign."""
        formats, r = self.doc.getNumberFormats(), self.cells(box)
        if only_plain and r.NumberFormat % 10000:
            return
        at = dict(date=21, percent=8, number=4, currency=13, text=49, general=0).get(kind)          # these are shown the way his country does it
        if at is not None:
            r.NumberFormat = formats.getFormatIndex(at, self.struct("lang.Locale"))
            return
        code, english = f"[${kind}]#,##0.00", self.struct("lang.Locale", Language="en", Country="US")
        key = formats.queryKey(code, english, False)
        r.NumberFormat = key if key >= 0 else formats.addNew(code, english)

    def like(self, box, other):
        self.cells(box).NumberFormat = self.cells(other).NumberFormat

    def code(self, box):
        """How its numbers are written, as a format code. Empty when nobody has chosen anything."""
        key = self.cells(box).NumberFormat
        kind = self.doc.getNumberFormats().getByKey(key)
        return "" if key % 10000 == 0 else kind.FormatString + "\u00a4" * bool(kind.Type & 8)

    def look(self, at, how):
        r = self.cells(at)
        self.paint(r, how, "CellBackColor")
        if "align" in how:
            r.HoriJustify = dict(left=1, center=2, right=3)[how["align"]]
        if "wrap" in how:
            r.IsTextWrapped = bool(how["wrap"])
        if "as" in how:
            self.shown_as(at, how["as"])
        if "width" in how:
            r.getColumns().OptimalWidth = True

    def sort(self, box, col, down):
        """The rows of this box by one of its columns. There is no header in it."""
        by = self.raw(self.made, "Bridge_GetValueObject")
        self.raw(by, "Set", "[]com.sun.star.table.TableSortField", [self.struct("table.TableSortField", Field=col - box[1], IsAscending=not down, IsCaseSensitive=False)])
        self.cells(box).sort([self.struct("beans.PropertyValue", Name=n, Value=v) for n, v in (("SortFields", by), ("ContainsHeader", False))])

    def lines(self, act, box):
        rows = box[1] is None
        first, last = (box[0], box[2]) if rows else (box[1], box[3])
        them = self.sheet.getRows() if rows else self.sheet.getColumns()
        (them.insertByIndex if act == "insert" else them.removeByIndex)(first, last - first + 1)

    def show(self, box):
        if self.showing():
            self.ctl.select(self.cells(box))

    def shut(self):
        return self.sheet.isProtected()

    def free(self, box):
        return False                                # nobody has tried yet what Calc says about cells of both kinds

    def home(self, at):
        return at                                   # what is put under merged cells is kept there

    def filtered(self):
        return False

    def plain_range(self, box):
        r = self.cells(box)
        visible = r.queryVisibleCells()
        # Formulas, annotations and text with its own formatting cannot travel as plain values.
        return (visible.getCount() == 1 and self.place(visible.getByIndex(0)) == box and
                not r.getIsMerged() and not r.queryContentCells(8 | 16 | 256).getCount())


class Impress(Libre):
    """An open presentation, never a text-document target."""


class Writer(Libre):
    STYLES = {"title": "Title", "subtitle": "Subtitle", "heading 1": "Heading 1", "heading 2": "Heading 2", "heading 3": "Heading 3"}
    LISTS = dict(bullet="List 1", number="Numbering 123")
    words = staticmethod(lambda r: r.getString())

    def paragraphs(self):
        every = self.doc.getText().createEnumeration()
        while every.hasMoreElements():
            p = every.nextElement()
            if p.supportsService("com.sun.star.text.Paragraph"):
                yield p

    def text(self):
        text = self.doc.getText().getString()
        if "\n" in text and "\r\n" not in text:       # a bridge with LF for both a paragraph and a soft line break
            return [p.getString() for p in self.paragraphs()]
        return text.split("\r\n")

    def kinds(self, most=400):
        """The style of each paragraph, in the order of text()."""
        return [str(p.ParaStyleName) for p in itertools.islice(self.paragraphs(), most)]

    def before(self):
        """Which paragraph the cursor is in, None while it is in a table or a note, and whether there is anything in front of it."""
        body = self.doc.getText()
        try:
            cur = body.createTextCursorByRange(body.getStart())
            cur.gotoRange(self.ctl.getViewCursor().getStart(), True)
            text = cur.getString()
            if "\n" in text and "\r\n" not in text:
                return self.nth(self.ctl.getViewCursor()), True
            return text.count("\r\n") + 1, bool(text)
        except pythoncom.com_error:
            return None, True

    def marked(self):
        got = self.doc.getCurrentSelection()
        try:
            return [x for x in (got.getByIndex(i) for i in range(got.getCount())) if x.getString()]
        except (pythoncom.com_error, AttributeError):       # a picture or a frame
            return []

    @staticmethod
    def whole(spot):
        """The paragraph that this is in."""
        cur = spot.getText().createTextCursorByRange(spot.getStart())
        cur.gotoStartOfParagraph(False)
        cur.gotoEndOfParagraph(True)
        return cur

    def here(self):
        return self.whole(self.ctl.getViewCursor())

    def add(self, text, style, where):
        """New paragraphs, with \r between them, after the one with the cursor, or in its place if that is empty. The cursor goes to their end."""
        body = self.doc.getText()
        cur = self.here() if where == "here" else self.whole(body.getEnd() if where == "end" else body.getStart())
        body = cur.getText()
        if where == "start" and cur.getString():
            body.insertControlCharacter(cur.getStart(), 0, False)
            cur = self.whole(body.getStart())
        elif cur.getString():
            cur.collapseToEnd()
            body.insertControlCharacter(cur, 0, False)
        body.insertString(cur, text, True)
        cur.setAllPropertiesToDefault()                 # not bold only because the line above is
        self.style(cur, style)
        self.ctl.getViewCursor().gotoRange(cur.getEnd(), False)

    def point(self, r):
        """The list that this paragraph is a point of: (which one, how deep, its number), or nothing. A dot is no number: it comes from the list and the depth. A heading with a number is no point."""
        p = self.whole(r)
        return (p.ListId, p.NumberingLevel, p.ListLabelString) if p.NumberingIsNumber and p.ListId and not p.OutlineLevel else None

    def spread(self):
        """Every paragraph of the text, tables left out."""
        return [p.getStart() for p in self.paragraphs()]

    def nth(self, r):
        """Which paragraph of the text this is in, counted from 1, or nothing for one in a table."""
        body, start = self.doc.getText(), self.whole(r).getStart()
        try:
            return next((i for i, x in enumerate(self.spread(), 1) if body.compareRegionStarts(x, start) == 0), None)
        except pythoncom.com_error:
            return None

    def follow(self, r, lines, deep=None):
        """New paragraphs right behind this one, each as it is: the next points, when it is one."""
        old = self.whole(r)
        cur = old.getText().createTextCursorByRange(old.getEnd())
        mixed = [k for k in ("CharWeight", "CharPosture", "CharUnderline", "CharColor", "CharBackColor", "CharHeight", "CharFontName") if old.getPropertyState(k) == 2]
        out = []
        for line in lines:
            cur.getText().insertControlCharacter(cur, 0, False)
            cur.collapseToEnd()
            cur.getText().insertString(cur, line, True)
            for k in ("HyperLinkURL", "CharStrikeout", *mixed):         # what only its last words had
                cur.setPropertyToDefault(k)
            if deep is not None:
                cur.NumberingLevel = deep
            cur.collapseToEnd()
            out.append(cur.getStart())
        self.ctl.getViewCursor().gotoRange(cur, False)
        return out

    def styled(self, r, style):
        p = self.whole(r)
        return p.ParaStyleName == self.STYLES.get(style, "Text body") and (style not in self.LISTS or bool(self.point(r)))

    def style(self, r, style):
        r.NumberingStyleName = self.LISTS.get(style, "")
        r.ParaStyleName = self.STYLES.get(style, "Text body")

    def find(self, words):
        ask = self.doc.createSearchDescriptor()
        ask.setSearchString(words)
        ask.SearchCaseSensitive = True
        got = self.doc.findAll(ask)
        return [got.getByIndex(i) for i in range(got.getCount())]

    def change(self, r, words):
        first, *more = words.split("\r")
        r.setString(first)
        cur = r.getText().createTextCursorByRange(r.getEnd())
        for line in more:
            cur.getText().insertControlCharacter(cur, 0, False)
            cur.collapseToEnd()
            cur.getText().insertString(cur, line, True)
            cur.collapseToEnd()

    def around(self, r):
        return self.whole(r).getString()

    def drop(self, r):
        """The whole paragraph in which this is, and its line with it."""
        body, at = r.getText(), self.whole(r)
        every = body.createEnumeration()
        while every.hasMoreElements():
            x = every.nextElement()
            if x.supportsService("com.sun.star.text.Paragraph") and body.compareRegionStarts(x, at) == 0:
                return x.dispose()
        raise Trouble("I cannot take out a paragraph in a table or a frame")

    def tables(self):
        some = self.doc.getTextTables()
        return [some.getByIndex(i) for i in range(some.getCount())]

    @staticmethod
    def grid(t):
        """The words of its cells, row by row. Nothing for a table with joined or divided cells."""
        high, wide, names = t.getRows().getCount(), t.getColumns().getCount(), t.getCellNames()
        if len(names) != high * wide or any("." in n for n in names):
            return None
        return [[t.getCellByPosition(x, y).getString() for x in range(wide)] for y in range(high)]

    @staticmethod
    def new_row(t, n):
        t.getRows().insertByIndex(n, 1)

    @staticmethod
    def drop_row(t, n):
        t.getRows().removeByIndex(n, 1)

    @staticmethod
    def cell(t, y, x):
        """All that stands in one cell, to be looked at or written over."""
        inside = t.getCellByPosition(x, y)
        cur = inside.createTextCursor()
        cur.gotoStart(False)
        cur.gotoEnd(True)
        return cur

    MIXED = ("CharWeight", "CharPosture", "CharUnderline", "CharStrikeout", "CharColor", "CharBackColor", "CharHeight", "CharFontName", "HyperLinkURL")

    def plain(self, r):
        """How all letters of this paragraph look, or nothing if they differ or it holds more than letters: a note, a field, a picture."""
        p, every = self.whole(r), None
        if any(p.getPropertyState(k) == 2 for k in self.MIXED):
            return None
        every = p.createEnumeration().nextElement().createEnumeration()
        while every.hasMoreElements():
            if every.nextElement().TextPortionType not in ("Text", "SoftPageBreak"):
                return None
        return tuple(str(p.getPropertyValue(k)) for k in self.MIXED)

    def rewrite(self, r, words):
        self.whole(r).setString(words)

    def everything(self):
        body = self.doc.getText()
        cur = body.createTextCursorByRange(body.getStart())
        cur.gotoEnd(True)
        return cur

    def look(self, r, how):
        r = r.getText().createTextCursorByRange(r)
        if "as" in how:
            self.style(r, how["as"])
        self.paint(r, how, "CharBackColor")
        if "align" in how:
            r.ParaAdjust = dict(left=0, right=1, center=3)[how["align"]]

    def count(self):
        return self.doc.WordCount


# ---- Microsoft Office ---------------------------------------------------------
def rows_of(v):
    return [list(r) for r in v] if isinstance(v, tuple) else [[v]]          # a single cell comes without its row


def grid(rows):
    return rows[0][0] if len(rows) == len(rows[0]) == 1 else tuple(map(tuple, rows))


class Excel:
    app = "Excel"
    UNAVAILABLE = "I can't read a worksheet in this Excel window. Finish any open cell or dialog and select a worksheet in the workbook."
    MIXED = 400                              # maximum individual entries kept for one format
    RGB_CHECK = 1024                         # limit on checking an ambiguous range for one uniform colour
    Theme = collections.namedtuple("Theme", "slot tint")
    Pattern = collections.namedtuple("Pattern", "base style ink")
    PATTERNS = {1, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, -4121, -4124, -4125, -4126, -4128, -4162, -4166}
    LOOKS = {"bold": "Font.Bold", "italic": "Font.Italic", "underline": "Font.Underline", "color": "Font.Color", "size": "Font.Size", "fill": "Interior.Color",
             "align": "HorizontalAlignment", "wrap": "WrapText", "as": "NumberFormat", "width": "ColumnWidth"}

    def __init__(self, win):
        self.win, self.book, self.sheet, self.saved, self.way = win, win.Parent, win.ActiveSheet, [], ""
        if self.sheet is None:
            raise Trouble(self.UNAVAILABLE)

    def typed(self):
        """The name under which formulas are read and written. An Excel that fills a whole list from one formula calls it Formula2. Under the old name it puts an @ into such a formula, and only one cell comes out."""
        if not self.way:
            try:
                has = self.cells("A1").Formula2
                self.way = "Formula" if has is None or callable(has) else "Formula2"          # a name that Excel does not know can come back as something to call
            except (AttributeError, pythoncom.com_error) as e:  # 2019 and older
                if busy(e):
                    raise
                self.way = "Formula"
        return self.way

    @contextlib.contextmanager
    def turn(self, title):
        self.saved, done = [], False
        try:
            yield
            done = True
        finally:
            if not done:
                self.back(title, self.kept())

    def on_disk(self):
        return Path(self.book.FullName) if self.book.Path else None

    def store(self):
        if not self.book.Path:
            raise Trouble("this one has no file yet. It needs a name first")
        return stored(self.app, self.book)

    def kept(self):
        """What takes this step back: how it was before, and how the cells are right after it. Nothing if a part of it cannot be taken back."""
        return None if None in self.saved else (self.saved, [self.now(s) for s in self.saved])

    @classmethod
    def pack(cls, value):
        """Retain the distinction between rectangles, colours and a grid of cells in JSON."""
        if isinstance(value, tuple):
            kind = "pattern" if isinstance(value, cls.Pattern) else "theme" if isinstance(value, cls.Theme) else "tuple"
            return {kind: [cls.pack(v) for v in value]}
        if isinstance(value, list):
            return [cls.pack(v) for v in value]
        if value is not None and not isinstance(value, (str, int, float)):
            raise TypeError("Excel value needs a live workbook")
        return value

    @classmethod
    def unpack(cls, value):
        if isinstance(value, dict):
            key, items = next(iter(value.items()))
            fields = tuple(cls.unpack(v) for v in items)
            return fields if key == "tuple" else {"theme": cls.Theme, "pattern": cls.Pattern}[key](*fields)
        return [cls.unpack(v) for v in value] if isinstance(value, list) else value

    def now(self, s):
        """What is in the cells of this change now. In new rows that is nothing, or else he wrote there and they stay."""
        what, sheet, box, _ = s
        self.on(sheet)
        if what == "lines":
            return self.win.Application.WorksheetFunction.CountA(self.cells(lines(box)))
        if what == "chart":
            charts = self.sheet.ChartObjects()
            obj = next((charts.Item(i) for i in range(1, charts.Count + 1) if charts.Item(i).Name == box), None)
            if obj is None:
                return None
            series = obj.Chart.SeriesCollection()
            return obj.Left, obj.Top, obj.Width, obj.Height, obj.Chart.ChartType, tuple(series.Item(i).Formula for i in range(1, series.Count + 1))
        return self.formulas(box) if what == "cells" else self.looked(box, what)

    def back(self, title, kept):
        if not kept or None in kept[1] or [self.now(s) for s in kept[0]] != kept[1]:
            return False
        for what, sheet, box, old in reversed(kept[0]):
            self.on(sheet)
            if what == "cells":
                setattr(self.cells(box), self.typed(), grid(old))
            elif what == "lines":
                self.cells(lines(box)).Delete()
            elif what == "chart":
                self.sheet.ChartObjects(box).Delete()
            else:
                for at, value in old:
                    if self.get(at, what) != value:       # leave unchanged formats, including defaults, alone
                        self.set(at, what, value)
            if what != "lines" and self.now((what, sheet, box, old)) != old:
                return False
        return True

    def title(self):
        return self.sheet.Name

    def names(self):
        return [self.book.Worksheets(i + 1).Name for i in range(self.book.Worksheets.Count)]

    def on(self, name):
        # A named background read or edit must respect the same boundary as showing the sheet.
        sheet = self.book.Worksheets(name)
        if (visible := sheet.Visible) == 2:       # not in the list of hidden sheets either
            raise Trouble(f"whoever made this file keeps the sheet {name} hidden")
        self.sheet = sheet
        return visible

    def bring(self, name, new):
        if new:
            self.book.Worksheets.Add(pythoncom.ArgNotFound, self.book.Worksheets(self.book.Worksheets.Count)).Name = name
        self.saved.append(None)                     # deleting a sheet is never done without asking, so this is not taken back
        if hidden := self.on(name) == 0:
            self.sheet.Visible = -1
        self.sheet.Activate()
        return hidden

    def showing(self):
        return self.win.ActiveSheet.Name == self.title()

    def cells(self, box, sheet=None):
        return (sheet or self.sheet).Range(box if isinstance(box, str) else called(box))

    @staticmethod
    def place(r):
        return r.Row - 1, r.Column - 1, r.Row + r.Rows.Count - 2, r.Column + r.Columns.Count - 2

    def used(self):
        return (0, 0) + self.place(self.sheet.UsedRange)[2:]

    def marked(self):
        try:
            r = self.win.RangeSelection
            return self.place(r) if self.showing() and r.Areas.Count == 1 else None
        except (pythoncom.com_error, AttributeError):
            return None

    def region(self, r, col):
        return self.place(self.cells((r, col, r, col)).CurrentRegion)

    def displayed(self, row, col):
        return self.cells((row, col, row, col)).Text

    def formulas(self, box, sheet=None):
        """What was typed. Excel leaves out the mark that keeps "007" a text, and written back without it that would be a 7."""
        r = self.cells(box, sheet)
        return [[only_text(f) if isinstance(v, str) and f == v else f for f, v in zip(a, b)] for a, b in zip(rows_of(getattr(r, self.typed())), rows_of(r.Value2))]

    def values(self, box):
        def one(v):
            return day(v, v.timetuple()[:3] != (1899, 12, 30)) if isinstance(v, dt.datetime) else ERRORS.get(v, v) if isinstance(v, int) else "" if v is None else float(v) if type(v).__name__ == "Decimal" else v
        return [[one(v) for v in row] for row in rows_of(self.cells(box).Value)]

    def write(self, box, rows):
        self.saved.append(("cells", self.title(), box, self.formulas(box)))
        turns = any(isinstance(v, str) and re.match(r"=|\d{4}-\d\d-\d\d$", v) for row in rows for v in row)
        was = self.looked(box, "as") if turns else None
        setattr(self.cells(box), self.typed(), grid(rows))
        if was and self.looked(box, "as") != was:       # Excel shows a cell as a date by itself once one is put in. Taken back without that, a 5 would come back as 1/5/1900
            self.saved.append(("as", self.title(), box, was))

    def calculate(self, box):
        self.cells(box).Calculate()

    def open_tables(self):
        books = self.win.Application.Workbooks
        for n in range(1, books.Count + 1):
            book = books.Item(n)
            if book.Windows.Count and book.Windows.Item(1).Visible:
                app = Excel(book.Windows.Item(1))
                yield book.Name, app.identity(), app

    def identity(self):
        return self.book.FullName, self.win.Hwnd

    def chart(self, box):
        r = self.cells((box[0], box[3] + 2) * 2)
        obj = self.sheet.ChartObjects().Add(r.Left, r.Top, 420, 245)
        self.saved.append(("chart", self.title(), obj.Name, None))
        obj.Chart.ChartType = 51              # clustered columns
        obj.Chart.SetSourceData(self.cells(box), 2)
        if not obj.Chart.SeriesCollection().Count:
            raise Trouble("Excel did not keep the data series")

    def wrong(self, box):
        """A formula that Excel cannot work with. One it cannot even read it refuses by itself."""
        for v in (v for row in self.values(box) for v in row if isinstance(v, str)):
            if v in ("#NAME?", "#REF!", "#SPILL!"):         # the last one: a list that has no room there
                return v
            if v[:1] == "=":
                return "only its own text, because these cells are set to text"
        return None

    def shown_as(self, box, kind, only_plain=False):
        if only_plain and self.cells(box).NumberFormat != "General":
            return
        o = self.win.Application._oleobj_
        money = o.Invoke(o.GetIDsOfNames("International"), 0, pythoncom.DISPATCH_PROPERTYGET, True, 25) if kind == "currency" else kind
        self.apply(box, "as", dict(date="m/d/yyyy", percent="0%", number="#,##0.00", text="@", general="General").get(kind) or f'"{money}"#,##0.00')      # this date is the one that follows his country

    def like(self, box, other):
        self.apply(box, "as", self.cells(other).NumberFormat)

    def code(self, box):
        code = str(self.cells(box).NumberFormat)
        return "" if code == "General" else code

    def rgb_box(self, at):
        box = at if isinstance(at, tuple) else boxed(at)
        if box and None not in box and (box[2] - box[0] + 1) * (box[3] - box[1] + 1) <= self.RGB_CHECK:
            return box

    def outside_theme(self, rgb):
        """A uniform untinted RGB cannot hide a theme link if no slot has that colour.
        Read the current scheme again at undo. Zero can also mean mixed colours."""
        if not rgb:
            return False
        try:
            scheme = self.book.Theme.ThemeColorScheme
            for slot in range(1, 13):
                colour = scheme.Colors(slot).RGB
                if type(colour) is not int or not 0 <= colour <= 0xffffff or colour == rgb:
                    return False
        except (AttributeError, TypeError, pythoncom.com_error) as e:
            if busy(e):
                raise
            return False
        return True

    def read_colour(self, at, k, paint=None):
        if paint is None:
            r = self.cells(at)
            paint = r.Font if k == "color" else r.Interior
        prefix = "Pattern" if k == "pattern" else ""
        index = getattr(paint, prefix + "ColorIndex")
        if k != "fill" and index == -4105:
            return "none" if k != "pattern" or paint.PatternTintAndShade == 0 else None
        if not isinstance(index, int) or index <= 0:  # a mixed range can report black for Color
            return None
        check = False
        try:
            slot = getattr(paint, prefix + "ThemeColor")
        except pythoncom.com_error as e:
            # Excel error 1004 on ThemeColor for a plain RGB. A range can
            # also mix RGB with theme colours that look exactly the same.
            if e.hresult != -2146827284 and not (e.hresult == -2147352567 and e.excepinfo and e.excepinfo[5] == -2146827284):
                raise
            slot, check = 0, True
        tint = getattr(paint, prefix + "TintAndShade")
        if not isinstance(tint, (int, float)) or not -1 <= tint <= 1:
            return None
        if slot == 0:
            rgb = getattr(paint, prefix + "Color")
            if tint != 0 or type(rgb) is not int or not 0 <= rgb <= 0xffffff:
                return None                      # the untinted RGB is unknown
            if check:
                box = self.rgb_box(at)
                if not box:
                    return rgb if self.outside_theme(rgb) else None
                a, b, c, d = box
                if (a, b) != (c, d) and any(self.read_colour((r, x, r, x), k) != rgb for r in range(a, c + 1) for x in range(b, d + 1)):
                    return None
            return rgb
        return self.Theme(slot, tint) if isinstance(slot, int) and 1 <= slot <= 12 else None

    def get(self, at, k):
        if k == "color":
            return self.read_colour(at, k)
        r = self.cells(at)
        if k == "fill":
            paint = r.Interior
            style = paint.Pattern
            if style == -4142 and paint.ColorIndex == -4142:
                return "none"
            if style not in self.PATTERNS:            # mixed, automatic, or a gradient with its own stops
                return None
            ink = self.read_colour(at, "pattern", paint)
            if ink is None:
                return None
            base = self.read_colour(at, "fill", paint)
            if base is None or style == 1 and ink == "none":
                return base
            return self.Pattern(base, style, ink)
        for name in self.LOOKS[k].split("."):
            r = getattr(r, name)
        return r

    def write_colour(self, paint, k, value):
        prefix = "Pattern" if k == "pattern" else ""
        if isinstance(value, self.Theme):
            setattr(paint, prefix + "ThemeColor", value.slot)
            setattr(paint, prefix + "TintAndShade", value.tint)
        elif value == "none":
            setattr(paint, prefix + "ColorIndex", -4142 if k == "fill" else -4105)
        else:
            setattr(paint, prefix + "Color", value)

    def set(self, at, k, value):
        r, (*way, last) = self.cells(at), self.LOOKS[k].split(".")
        for name in way:
            r = getattr(r, name)
        if k == "fill" and value != "none":
            base, style, ink = value if isinstance(value, self.Pattern) else (value, 1, "none")
            self.write_colour(r, k, base)
            r.Pattern = style
            self.write_colour(r, "pattern", ink)
            if not isinstance(ink, self.Theme):
                r.PatternTintAndShade = 0
            return
        if k in ("color", "fill"):
            self.write_colour(r, k, value)
            return
        setattr(r, last, value)

    def looked(self, at, k):
        """How cells look now, as [(cells, value)]. Where they differ, each is asked, as long as they are few. Nothing if they are too many."""
        box = at if isinstance(at, tuple) else boxed(at)
        if k == "width":
            # AutoFit can give each column a different width, even if all started equal.
            if not box or box[1] is None or box[3] - box[1] + 1 > self.MIXED:
                return None
            widths = [(a, self.get(a, k)) for a in ((0, x, 0, x) for x in range(box[1], box[3] + 1))]
            return widths if all(isinstance(v, (int, float)) and 0 < v <= 255 for _, v in widths) else None
        was = self.get(at, k)
        if was is not None:
            return [(at, was)]
        if None not in box and (box[2] - box[0] + 1) * (box[3] - box[1] + 1) <= self.MIXED:
            cells = [(a, self.get(a, k)) for a in ((r, x, r, x) for r in range(box[0], box[2] + 1) for x in range(box[1], box[3] + 1))]
            return cells if all(value is not None for _, value in cells) else None
        return None

    def before_paint(self, at, k, value):
        old = self.looked(at, k)
        if not old or value != "none" and not self.rgb_box(at) and not self.outside_theme(value):
            raise Trouble("I cannot keep the colours for undo, so I left the formatting as it was")
        return old

    def apply(self, at, k, value, old=None):
        """Change one thing about how cells look, and keep how it was."""
        if old is None:
            old = self.before_paint(at, k, value) if k in ("fill", "color") else self.looked(at, k)
        self.saved.append(old and (k, self.title(), at, old))
        self.set(at, k, value)

    def look(self, at, how):
        # Check that the old formatting can be kept before changing anything.
        paints = {k: bgr(colour(v), "none") for k, v in how.items() if k in ("fill", "color")}
        before = {k: self.before_paint(at, k, paints[k]) if k in paints else self.looked(at, k) for k in how}
        if not all(before.values()):
            raise Trouble("I cannot keep all the formatting for undo, so I left the cells as they were")
        for k, v in how.items():
            if k == "as":
                self.shown_as(at, v)
            elif k == "width":
                self.saved.append((k, self.title(), at, before[k]))
                self.cells(at).EntireColumn.AutoFit()
            elif k in paints:
                self.apply(at, k, paints[k], before[k])
            else:
                self.apply(at, k, bool(v) if k in ("bold", "italic", "wrap") else (2 if v else -4142) if k == "underline" else float(v) if k == "size" else
                           dict(left=-4131, center=-4108, right=-4152)[v], before[k])

    def sort(self, box, col, down):
        area = self.cells(box)

        def require_visible():
            # Hidden is null for mixed rows. FilterMode alone is sheet-wide
            # and misses rows hidden by hand.
            try:
                visible = area.EntireRow.Hidden is False
            except (AttributeError, pythoncom.com_error):
                visible = False
            if not visible:
                raise Trouble(f"I couldn't verify that every row in {called(box)} is visible. "
                              "Clear any filters on those rows, unhide them and try again")

        require_visible()
        # Sort moves the formats too. Keep uniform columns cheap even in a long
        # table, and refuse before changing anything if a snapshot is incomplete.
        sheet, formats = self.title(), []
        top, left, bottom, right = box
        columns = [(top, x, bottom, x) for x in range(left, right + 1)] if right - left < self.MIXED else [box]
        for k in self.LOOKS:
            if k == "width":                  # sorting moves cells, not the columns themselves
                continue
            remaining = self.MIXED
            for column in columns:
                old = self.looked(column, k) if bottom - top < remaining else [(column, self.get(column, k))]
                if not old or any(value is None for _, value in old):
                    raise Trouble(f"I cannot keep all the formatting in {called(column)} for undo, so I left the table as it was")
                if len(old) > 1:
                    remaining -= len(old)
                formats.append((k, sheet, column, old))
        before = self.formulas(box)
        s = self.sheet.Sort
        s.SortFields.Clear()
        try:
            s.SortFields.Add(self.cells((box[0], col, box[2], col)), 0, 2 if down else 1)
            s.SetRange(area)
            s.Header = 2                            # there is none in it
            require_visible()                       # a filter could change during the snapshot or setup
            self.saved.append(("cells", sheet, box, before))
            self.saved.extend(formats)
            s.Apply()
        finally:
            s.SortFields.Clear()

    def lines(self, act, box):
        self.saved.append(("lines", self.title(), box, None) if act == "insert" else None)
        r = self.cells(lines(box))
        r.Insert() if act == "insert" else r.Delete()

    def show(self, box):
        if self.showing():
            with contextlib.suppress(pythoncom.com_error):      # the work is done; that they cannot be marked is no reason to take it back
                self.cells(box).Select()

    def shut(self):
        return bool(self.sheet.ProtectContents)

    def free(self, box):
        """May these cells be filled in although the sheet is protected? That is how a form is made."""
        return self.cells(box).Locked is False      # nothing at all when only some are locked

    def home(self, at):
        """The first of the cells that this one is merged with, or itself."""
        return self.place(self.cells((*at, *at)).MergeArea)[:2]

    def filtered(self):
        return self.sheet.FilterMode is True

    def plain_range(self, box):
        r = self.cells(box)
        return r.EntireRow.Hidden is False and r.EntireColumn.Hidden is False and r.MergeCells is False


class Spots:
    def __init__(self, doc):
        self.doc, self.many = doc, doc.Paragraphs.Count

    def __len__(self):
        return self.many

    def __getitem__(self, i):
        return self.doc.Paragraphs(i + 1).Range


class Word:
    app = "Word"
    STYLES = {"title": -63, "subtitle": -75, "heading 1": -2, "heading 2": -3, "heading 3": -4, "text": -1, "bullet": -49, "number": -50}
    words = staticmethod(lambda r: r.Text)

    def __init__(self, win):
        self.win, self.doc, self.prog = win, win.Document, win.Application

    @contextlib.contextmanager
    def turn(self, title):
        past, done, was = self.prog.UndoRecord, False, self.signature()
        self.original = was
        past.StartCustomRecord(title)
        try:
            yield
            done = True
        finally:
            past.EndCustomRecord()
            if not done and self.signature() != was:
                self.doc.Undo(1)

    def signature(self):
        # Text alone cannot tell that he changed a style or a table.
        return hashlib.sha256(self.doc.Content.WordOpenXML.encode("utf-8")).digest()

    def kept(self):
        return dict(before=self.original, after=self.signature())

    def back(self, title, kept):
        if not kept or self.signature() != kept["after"] or kept["before"] == kept["after"]:
            return False
        return bool(self.doc.Undo(1)) and self.signature() == kept["before"]

    def text(self):
        return self.doc.Content.Text.removesuffix("\r").replace("\x07", "").split("\r")

    def kinds(self, most=400):
        """The level of each paragraph in the outline: whatever the language of the program is, a heading has one. The title has none, but its style is the built-in one."""
        title, some = [str(self.doc.Styles(n).NameLocal) for n in (-63, -75)], self.doc.Paragraphs
        return ["heading" if p.OutlineLevel < 10 or str(p.Style.NameLocal) in title else "text" for p in (some(i + 1) for i in range(min(some.Count, most)))]

    def before(self):
        at = self.win.Selection.Start
        return self.doc.Range(0, at).Text.count("\r") + 1 if at else 1, at > 0

    def marked(self):
        r = self.win.Selection.Range
        return [r] if r.End > r.Start else []

    @staticmethod
    def whole(r):
        """The paragraph that this is in."""
        return r.Paragraphs(1).Range

    def here(self):
        return self.whole(self.win.Selection)

    def add(self, text, style, where):
        """New paragraphs, with \r between them, after the one with the cursor, or in its place if that is empty. The cursor goes to their end."""
        r = self.here() if where == "here" else self.doc.Paragraphs(1 if where == "start" else self.doc.Paragraphs.Count).Range
        at = r.Start
        if r.Text.strip("\r\x07"):
            if where == "start":
                r.InsertParagraphBefore()
            else:
                r.InsertParagraphAfter()
                at = r.End - 1
        r = self.doc.Range(at, at)
        r.InsertAfter(text)
        self.style(r, style)
        r.ParagraphFormat.Reset()
        r.Font.Reset()                              # not bold only because the line above is
        self.win.Selection.SetRange(r.End, r.End)

    def point(self, r):
        """The list that this paragraph is a point of: (its kind, how deep, its mark), or nothing."""
        p = r.Paragraphs(1)
        look = p.Range.ListFormat
        return (look.ListType, look.ListLevelNumber, look.ListString) if look.ListType and p.OutlineLevel == 10 else None          # 10: no heading

    def spread(self):
        """Every paragraph of the text, each fetched only when it is asked for."""
        return Spots(self.doc)

    def nth(self, r):
        """Which paragraph this is in, counted from 1."""
        start = r.Paragraphs(1).Range.Start
        return self.doc.Range(0, start).Text.count("\r") + 1 if start else 1

    def follow(self, r, lines, deep=None):
        """New paragraphs right behind this one, each as it is: the next points, when it is one."""
        old, out = r.Paragraphs(1).Range, []
        mixed = old.Font.Bold not in (0, -1, False, True)
        for line in lines:
            old.InsertParagraphAfter()
            at = old.End - 1
            new = self.doc.Range(at, at)
            new.InsertAfter(line)
            if mixed:
                new.Font.Reset()
            if deep is not None and new.ListFormat.ListLevelNumber != deep:
                new.ListFormat.ListLevelNumber = deep
            old = new.Paragraphs(1).Range
            out.append(old)
        self.win.Selection.SetRange(at + len(line), at + len(line))
        return out

    def styled(self, r, style):
        p = r.Paragraphs(1)
        return p.Style.NameLocal == self.doc.Styles(self.STYLES[style]).NameLocal

    def style(self, r, style):
        for i in range(r.Paragraphs.Count):         # on each paragraph: set on the words alone, Word may take it for a look of these letters
            r.Paragraphs(i + 1).Style = self.STYLES[style]

    def find(self, words):
        """Word looks for 255 letters at most, so of anything longer the rest is compared here."""
        out, r, short = [], self.doc.Content, words[:200]
        while r.Find.Execute(short.replace("^", "^^"), True, False, False, False, False, True, 0):
            start, end = r.Start, r.End
            stop = self.doc.Content.End
            hit = self.doc.Range(start, min(stop, end + len(words) - len(short)))
            if hit.Text == words:
                if len(out) == 1000:
                    raise Trouble("those words occur more than 1000 times. Give more of the words around them")
                out.append(hit)
                end = hit.End
            elif len(words) > len(short):
                # A false prefix may overlap the beginning of a full match.
                end = start + 1
            r.SetRange(end, stop)
        return out

    def change(self, r, words):
        r.Text = words

    def around(self, r):
        return r.Paragraphs(1).Range.Text.rstrip("\r\x07")

    def drop(self, r):
        r.Paragraphs(1).Range.Delete()

    def on_disk(self):
        return Path(self.doc.FullName) if self.doc.Path else None

    def store(self):
        if not self.doc.Path:
            raise Trouble("this one has no file yet. It needs a name first")
        return stored(self.app, self.doc)

    def tables(self):
        return [self.doc.Tables(i + 1) for i in range(self.doc.Tables.Count)]

    @staticmethod
    def grid(t):
        """The words of its cells, row by row. Nothing for a table with joined or divided cells."""
        if not t.Uniform:
            return None
        return [[t.Cell(y + 1, x + 1).Range.Text.rstrip("\r\x07") for x in range(t.Columns.Count)] for y in range(t.Rows.Count)]

    @staticmethod
    def new_row(t, n):
        t.Rows.Add(t.Rows(n + 1)) if n < t.Rows.Count else t.Rows.Add()

    @staticmethod
    def drop_row(t, n):
        t.Rows(n + 1).Delete()

    @staticmethod
    def cell(t, y, x):
        r = t.Cell(y + 1, x + 1).Range
        r.MoveEnd(1, -1)                        # the mark at the end of a cell is no part of its text
        return r

    def plain(self, r):
        """How all letters of this paragraph look, or nothing if they differ or it holds more than letters: a note, a field, a picture."""
        p = r.Paragraphs(1).Range
        p = self.doc.Range(p.Start, max(p.Start, p.End - 1))
        if any(getattr(p, k).Count for k in ("Fields", "Hyperlinks", "Footnotes", "Endnotes", "Comments", "InlineShapes", "Bookmarks", "Revisions")):
            return None
        look = tuple(getattr(p.Font, k) for k in ("Bold", "Italic", "Underline", "StrikeThrough", "Color", "Size", "Name")) + (p.HighlightColorIndex,)
        return None if any(x in (9999999, "") for x in look) else look

    def rewrite(self, r, words):
        p = r.Paragraphs(1).Range
        self.doc.Range(p.Start, p.End - 1).Text = words

    def everything(self):
        return self.doc.Content

    def look(self, r, how):
        if "as" in how:
            self.style(r, how["as"])
        for k, name in (("bold", "Bold"), ("italic", "Italic"), ("underline", "Underline")):
            if k in how:
                setattr(r.Font, name, int(bool(how[k])))
        if "size" in how:
            r.Font.Size = float(how["size"])
        for k, thing, name in (("color", r.Font, "Color"), ("fill", r.Shading, "BackgroundPatternColor")):
            if k in how:
                setattr(thing, name, bgr(colour(how[k]), -16777216))
        if "align" in how:
            r.ParagraphFormat.Alignment = dict(left=0, center=1, right=2)[how["align"]]

    def count(self):
        return self.doc.ComputeStatistics(0)


def stored(name, doc):
    """Saves in Word or Excel. What stood in the file is put by first, and the file itself says whether it was written, as in Libre.store. One in the cloud has no file here to look at."""
    import files_kept
    import libre
    if doc.ReadOnly:
        raise Trouble("this file is open for reading only")
    path = str(doc.FullName)
    if re.match(r"(?i)https?:", path):
        doc.Save()
        if not doc.Saved:
            raise Trouble(f"{name} did not save it")
        return f"{doc.Name}, as {name} says. It is kept in the cloud, so I could not look at the file itself"
    if doc.Saved:
        return doc.Name
    path = Path(path)
    try:
        before = libre.file_stamp(path)
        libre.put_by(path, before)
        doc.Save()
        if not doc.Saved or libre.file_stamp(path)[2:] == before[2:] or files_kept.broken(path):
            raise ValueError(libre.UNSAVED)
    except (OSError, ValueError) as e:
        raise Trouble(libre.UNSAVED) from e
    return doc.Name


class PowerPoint:
    app = "PowerPoint"

    def __init__(self, win):
        self.win, self.doc, self.prog = win, win.Presentation, win.Application


def presentation(h):
    try:
        prog = late.Dispatch(pythoncom.GetActiveObject("PowerPoint.Application").QueryInterface(pythoncom.IID_IDispatch))
        for i in range(1, prog.Windows.Count + 1):
            win = prog.Windows.Item(i)
            if win.HWND == h:
                return PowerPoint(win)
    except pythoncom.com_error as e:
        if busy(e):
            raise
    return None


# ---- finding the program behind a window --------------------------------------
HEARD, ASKING = set(), []         # the LibreOffice windows that have answered, and the one question that is still open


def soffice(h):
    """LibreOffice, for the thread that asks. While it shows "Document Recovery" or is still starting, Windows would wait a minute for it, so the first question for a window is asked aside."""
    def ask():
        try:
            pythoncom.CoInitialize()
            made().createInstance("com.sun.star.frame.Desktop").Frames.getCount()
            HEARD.add(h)
        except (pythoncom.com_error, AttributeError):
            pass                                # an older one, or it runs with other rights

    def made():
        return late.Dispatch(pythoncom.CoCreateInstance(LIBRE, None, pythoncom.CLSCTX_LOCAL_SERVER, pythoncom.IID_IDispatch))
    if h not in HEARD:
        if not (ASKING and ASKING[0].is_alive()):
            ASKING[:] = [threading.Thread(target=ask, daemon=True)]
            ASKING[0].start()
            ASKING[0].join(1.5)
        if h not in HEARD:
            raise LookupError("LibreOffice does not answer yet")
    return made()


def libre(line, h):
    """The document in this LibreOffice window. Its other windows, such as the start page, have none."""
    for again in (False, True):
        try:
            if line.made is None:
                line.made = soffice(h)
            desk = line.made.createInstance("com.sun.star.frame.Desktop")
            first, every = desk.getCurrentComponent(), desk.getComponents().createEnumeration()
            break
        except LookupError:
            return None
        except pythoncom.com_error:                 # it was closed and started again since
            line.made = None
            if again:
                return None
    while first is not None or every.hasMoreElements():
        doc, first = first or every.nextElement(), None
        try:
            ctl = doc.getCurrentController()
            if int(ctl.getFrame().getContainerWindow().getWindowHandle([], 1)) != h:
                continue
            for service, made in (("sheet.SpreadsheetDocument", Calc), ("text.TextDocument", Writer), ("presentation.PresentationDocument", Impress)):
                if doc.supportsService("com.sun.star." + service):
                    return made(line.made, doc, ctl)
            return None
        except (pythoncom.com_error, AttributeError):
            continue
    return None


def microsoft(h, made, *inner):
    """Excel and Word hand out the very window that is asked, so two open files are never mixed up."""
    u, p = c.WinDLL("user32"), c.c_void_p()
    u.FindWindowExW.restype, u.FindWindowExW.argtypes = w.HWND, [w.HWND, w.HWND, w.LPCWSTR, w.LPCWSTR]
    for name in inner:
        h = h and u.FindWindowExW(h, None, name, None)
    if not h or c.WinDLL("oleacc").AccessibleObjectFromWindow(w.HWND(h), w.DWORD(0xFFFFFFF0), bytes(pythoncom.IID_IDispatch), c.byref(p)) or not p:
        return None
    try:
        return made(late.Dispatch(pythoncom.ObjectFromAddress(p.value, pythoncom.IID_IDispatch)))
    finally:
        c.WINFUNCTYPE(c.c_ulong)(2, "Release")(p)


DOORS = {"SALFRAME": libre, "XLMAIN": lambda _, h: microsoft(h, Excel, "XLDESK", "EXCEL7"), "OpusApp": lambda _, h: microsoft(h, Word, "_WwF", "_WwB", "_WwG")}
DOORS["PPTFrameClass"] = lambda _, h: presentation(h)
BUSY = {-2147418111, -2147417846, -2146777998}      # it is in the middle of something, or a cell is being typed in


def busy(e):
    """Was the call turned away, so that nothing came of it?"""
    return isinstance(e, pythoncom.com_error) and bool(e.hresult in BUSY or e.excepinfo and e.excepinfo[5] in BUSY)


def plainly(e, app):
    """Why it did not work, in words."""
    if not isinstance(e, pythoncom.com_error):
        return f"that did not work in {app} ({type(e).__name__}: {str(e)[:100]})" + (". A cell or a question may still be open there, or a chart is in front" if isinstance(e, AttributeError) else "")
    if busy(e):
        return f"{app} is busy. Finish the cell or answer the question that is open there first"
    more = " ".join(str(x) for x in (e.excepinfo or ())[1:3] if x and "com.sun.star" not in str(x) and "automation bridge" not in str(x))
    return f"{app} did not allow that" + (f": {more[:140]}" if more else "")


def stopped(asked):
    """asked: door.watch() of whoever wants it. Did he say stop to that request meanwhile?"""
    return bool(asked) and asked.left() is not None


class Line(threading.Thread):
    """The one thread that talks to the programs. One that got stuck is left behind, and the next one goes on with what was waiting."""

    def __init__(self, jobs=None):
        super().__init__(daemon=True)
        self.jobs, self.made, self.left = jobs or queue.Queue(), None, False
        self.start()

    def run(self):
        pythoncom.CoInitializeEx(0)
        while not self.left and (job := self.jobs.get()):
            h, f, out, asked = job
            name, end = "the program", time.monotonic() + 3
            while True:
                try:
                    app = h and DOORS[native.kind(h)](self, h)
                    name = app.app if app else name
                    if stopped(asked):
                        raise Trouble("you said stop")
                    out.put((True, f(app)))
                except Trouble as e:
                    out.put((False, e))
                except Exception as e:
                    # While it saves or works something out it turns calls away, or knows none of its own names (that is the AttributeError). As long as nothing was changed, it is asked again.
                    if getattr(f, "begun", True) or not (busy(e) or isinstance(e, AttributeError)) or time.monotonic() > end:
                        out.put((False, Trouble(plainly(e, name))))
                    else:
                        time.sleep(.2)
                        continue
                break
            f = app = None                          # what they handed out is given back at once


# ---- what is said -------------------------------------------------------------
EAR = dict(see="c", sea="c", be="b", bee="b", dee="d", gee="g", jay="j", kay="k", oh="o", pea="p", queue="q", cue="q", are="r", tea="t", tee="t", you="u", why="y", hey="a", ex="x")
COL = r"(?:the )?(?:column (?P<letter>\w+)|(?P<name>[\w ]{1,40}?)(?: column)?)"
TOTAL = re.compile(rf"(?:put|add|write|insert|place) (?:a|an|the) (?P<kind>total|sum|average) (?:under|underneath|below|beneath|at the (?:bottom|end) of|for|to) {COL}|(?:total|sum)(?: up)? (?:the )?column (?P<alone>\w+)")
WAY = r"(?P<way>ascending|descending|(?:newest|latest|highest|biggest|largest|oldest|earliest|lowest|smallest)(?: first| to \w+)?|a to z|z to a|(?:high|low) to (?:low|high))"
SORT = re.compile(rf"sort(?: (?:it|this|these|everything|all|(?:the|this|my) (?:table|sheet|rows|list|spreadsheet|data)))?(?: again)? by {COL}(?: (?:in )?{WAY}(?: order)?)?")
DOWN = re.compile(r"desc|newest|latest|highest|biggest|largest|z to a|high to")
WHAT = (r"(?P<what>this|these|(?:this|these|the (?:marked|selected|highlighted)) (?:text|cells?|rows?|columns?|line|selection|words?|sentence|paragraph)|row (?P<row>\w+)|column (?P<col>\w+)|"
        r"the (?:headers?|headings?|first row|top row|header row))")
MAKE = re.compile(rf"(?:make|turn) {WHAT} (?P<no>not |un)?(?P<look>bold|italics?|underlined?)|(?P<verb>bold|underline) {WHAT.replace('?P<', '?P<x')}")
TITLE = re.compile(r"(?:make|turn) (?:this|this (?:line|paragraph|text)|the (?:marked|selected) (?:line|paragraph|text)) (?:into )?(?:a |an |the )?(?P<style>heading|title|subtitle|subheading|normal text|bullet point)(?: (?P<n>one|two|three|[123]))?")


def report_period(goal):
    """Only an explicit correction of a named report period and title, not months in a comparison."""
    parts = re.split(r"\b(?:actually (?:cover|use)|correction:?\s*cover|change the period to|make that|make the report for)\s+", goal.casefold())
    if len(parts) != 2:
        return
    before, after = parts
    if not re.search(r"\breport\b", before) or re.search(r"\b(?:not|except|keep|leave|don't|unchanged)\b|\?", after):
        return
    months = lambda s: list(dict.fromkeys(v for v in re.findall(r"\b[a-z]+\b", s) if v in when.MONTHS))
    old = months(before)
    if len(old) != 1:
        return
    if re.match(r"both months (?:combined |together )?instead\b", after):
        return old[0], [], "both months"
    if not re.search(r"\btitle\b", after) or re.search(r"\b(?:compare|versus)\b", after):
        return
    new = months(after.partition("instead of")[0].split(".")[0])
    if len(new) in (1, 2) and old != new and (len(new) == 1 or "together" in after):
        return old[0], new, " and ".join(m.title() for m in new)


class Office:
    DO, PROMPT = {"cells", "doc"}, ""           # the planner is told in around, and only while there is something to use it on
    PROOF = "the file in front was read again"
    CELLS = """The cells are not among the controls. Work in them with these steps only; never click, type or press keys for them:
{"do":"cells","row":{"Item":"Cabinet"},"set":{"Rate":70,"Deposit":120}}   for an existing record use its unique key and exact headings. Combine keys if needed, e.g. "row":{"Item":"Chair","Size":4}. No counting blanks. For formulas use put at a cell address, not set. For part of a note use change instead. Returns the row including totals.
{"do":"cells","read":{"Item":"Cabinet"}}   who or what belongs to this record. Match facts and people in the SAME row, including after a swap. Quoted codes are text. Finish all edits and formatting before looking; a look ends the batch.
{"do":"cells","put":[["Rent",900],["Food","=B2*2"]],"at":"A5"}   new rows or explicit addresses only. The FIRST value goes at A5; no leading placeholders. null skips one cell, "" empties it. Numbers without quotes, dates as "2026-03-31", formulas in English with commas.
{"do":"cells","change":"exact words in the cell","to":"new words","at":"B5"}   replace only that part of a note. Use change for a sentence, not put: put replaces the entire cell.
{"do":"cells","swap":{"Item":["Cabinet","Stool"]}}   swap two records in the marked table by their keys. Or "swap":["A2:F2","A7:F7"] for exact rows. No copy, sort or put.
{"do":"cells","copy":"B3:E7","at":"G3","trim":"Customer"}   for a clean copy use ONE step: include headings in the source and name the heading to clean with trim. Omit trim for a plain copy. Only the requested rows, separate blocks for gaps. Then format the new block. Copy and swap keep codes as text; plain visible values only, formatting stays in place.
{"do":"cells","total":"C"}      the right formula under the last row of that column. Also "as":"average", "count", "max" or "min".
{"do":"cells","table":"month"}   selected table with headers. month: live monthly totals, owes: largest customer balance, due: overdue count and amount, late: highlight every overdue row, names: clean names alongside, chart: plot marked columns, combine: stack three open tables, explain or repair: selected formula. Use these instead of calculating from the preview. late knows no other limit: for "over 30 days late" read, then look on just those rows.
{"do":"cells","sort":"B","down":true}    the whole table by a column; header and total row stay where they are. "all":true when the first row is no header.
{"do":"cells","look":{"bold":true,"fill":"#ffe08a"},"at":"A1:F1"}   also rows "3:3", columns "C:C", or no "at" for what is marked. To wrap text use just "look":{"wrap":true}. Other looks: italic, underline, color, size, align, width "fit", as: number, currency, €, percent, date, text, general.
{"do":"cells","insert":"3:5"}   empty rows or columns there. {"do":"cells","delete":"C:C"} takes them out.
{"do":"cells","sheet":"Budget"}  shows that sheet, or makes it. "on":"Budget" in any step works there without showing it.
{"do":"cells","tally":{"where":{"Status":"open"},"sum":"Amount","by":"Region"}}   counts, adds up, compares ("top":"Amount": highest and lowest) or finds ("find":"words") in ALL rows, also those not listed. Never count or add up long tables yourself; then look.
{"do":"cells","read":"A61:F200"}    for missing rows. For long text read one cell with "part":1, then 2, etc.; then look.
{"do":"cells","save":true}   saves the file: when he asks for it, and any file that you opened and changed for this job, never when he only tries something or does not want it saved. No key and no click for that.
{"do":"cells","draft":"slides","count":5}   new slides from the selected table, count only if he said one. Also "report" or "summary", a new document.
They are checked here, so end with done and no checks. Answer questions about the table from its rows."""
    DOC = """The text is not among the controls. Work in it with these steps only; never click, type or press keys for it:
{"do":"doc","add":"The text.","as":"text"}   one new paragraph after the cursor. The next one comes after it, so write one step per paragraph. as: title, subtitle, heading 1, heading 2, heading 3, text, bullet, number. "at":"end" or "start" for another place. For a list of recipients, write each complete letter in turn here unless he asks for separate files. Match the name and facts from the same source row.
{"do":"doc","add":"The text.","after":"exact words of a paragraph"}   right behind that paragraph and like it: behind a point of a list it is the next point, with the list's own mark or number. For something new in a list always this, never change.
{"do":"doc","change":"exact words from one paragraph","to":"new words"}   "all":true for every place.
{"do":"doc","row":["Ann","3 May","40"],"after":"Bob"}   a new row in a table of the text, under the row that has "Bob" in a cell; without after at the end. One value for each column.
{"do":"doc","cell":{"row":"Bob","column":"Price"},"to":"45"}   one cell of such a table, by its row and its heading. {"do":"doc","remove":{"row":"Bob"}} takes the whole row out.
{"do":"doc","remove":"exact words of one paragraph"}   deletes that whole paragraph. {"do":"doc","save":true}   saves the file: when he asks for it, and any file that you opened and changed for this job. No key and no click for that.
{"do":"doc","order":["exact words of the line that is to be first","of the second","of the last"]}   sort, swap or move the lines of a list: all of its lines, in the new order, in one step. Never change or add for that.
{"do":"doc","look":{"bold":true},"on":"exact words"}   without "on": what is marked, or else the paragraph with the cursor. "on":"all": everything. "on":{"row":"Name"}: the whole row of a table that has this in a cell, such as its headings. Looks: bold, italic, underline, color, fill, size, align, as.
{"do":"doc","read":2}     the second part of a long text; then look.
{"do":"doc","draft":"slides","count":5}   new slides from this text or from what is marked, count only if he said one. Also "offer", "letter", "report", "minutes", "checklist", "summary": a new document. Never write its words yourself: they are written, laid out and checked there.
They are checked here, so end with done and no checks. Answer questions about the text from it."""

    def __init__(self, host):
        self.count = itertools.count(time.time_ns())
        self.host, self.line, self.last = host, None, ""
        self.drafts, self.again = {}, {}        # what drafting.py made, by its path, and how to show it once more
        self.transfer_job, self.transferred = None, {}
        self.made = set()                       # files that exactfile.py wrote and that are worked on in their window since
        self.given = None, {}                   # for which job, and what the brain has had of each long table and document, see had()
        self.put_here, self.warned = {}, set()          # the first cell of each row that a job put in: (file, sheet) -> {cell: what it holds}

    def stop(self):
        pass                                    # nothing here takes long enough

    def close(self):
        if self.line:
            self.line.jobs.put(None)

    # ---- getting through --------------------------------------------------
    @staticmethod
    def fits(window):
        return window is not None and native.kind(window.at["window_id"]) in DOORS

    def ask(self, window, f, wait=20, soft=False):
        """f runs with the program behind this window. soft: it is only for a hint, so trouble is no answer."""
        line, out, asked, end = self.line or Line(), queue.SimpleQueue(), door.watch(), time.monotonic() + wait
        self.line = line
        line.jobs.put((window.at["window_id"], f, out, asked))
        while (left := end - time.monotonic()) > 0 and not (stopped(asked) and not getattr(f, "begun", False)):
            with contextlib.suppress(queue.Empty):
                ok, got = out.get(timeout=min(left, .02))
                break
        else:
            ok, got = self.longer(out) if getattr(f, "begun", False) else (False, Trouble("you said stop" if stopped(asked) else "the program does not answer. It may be waiting for something in another window"))
            line.left = not ok
            if self.line is line and not ok:
                self.line = Line(line.jobs)
        if not ok and not soft:
            raise got
        return got if ok else None

    def let_go(self, path):
        """Closes the window of a file that this program wrote and opened itself, so that it can be written again. One with something in it that is not saved stays, and he is told."""
        same = lambda at: at and os.path.normcase(os.path.abspath(at)) == os.path.normcase(os.path.abspath(path))

        def shut(app):
            if app is None or not same(app.on_disk()):
                return False
            doc = getattr(app, "book", None) or app.doc
            if doc.isModified() if hasattr(app, "ctl") else not doc.Saved:
                raise Trouble(f"{os.path.basename(path)} is open and was changed there since, so I did not write over it")
            shut.begun = True
            app.ctl.getFrame().close(True) if hasattr(app, "ctl") else doc.Close(False)
            return True
        for h, _, title in native.titles():
            if native.kind(h) in DOORS and os.path.basename(path).casefold() in title.casefold():
                shut.begun = False
                self.ask(types.SimpleNamespace(at={"window_id": h}), shut, 8)

    def longer(self, out):
        """The change has begun, and a big file is worked out again after each one. To say now that it failed would get it done twice."""
        for _ in range(180):
            self.host.terppilot.check()
            with contextlib.suppress(queue.Empty):
                return out.get(timeout=.5)
        return False, Trouble("it was begun, but the program is still not done with it. Do not do it again; look at it first")

    # ---- what the planner is told -----------------------------------------
    def around(self):
        window = getattr(self.host.terppilot, "window", None)
        if not self.fits(window):
            return ""
        hint = self.ask(window, lambda app: "" if app is None else self.table(app) if hasattr(app, "sheet") else self.paper(app), 1.5, True)
        if not hint and native.kind(window.at["window_id"]) == "XLMAIN":
            return Excel.UNAVAILABLE + " Do not click, type or press keys to edit cells."
        return hint or ""

    def filed(self, window):
        """(the file of this document, or "" before its first save; is there something in it that is not in the file yet), or None where nobody can tell."""
        if not self.fits(window):
            return None

        def read(app):
            if app is None:
                return None
            if hasattr(app, "ctl"):
                url = urllib.parse.urlsplit(str(app.doc.getURL()))
                return urllib.request.url2pathname(url.path) if url.scheme == "file" and not url.netloc else "", bool(app.doc.isModified())
            doc = getattr(app, "book", None) or app.doc
            return str(doc.FullName) if doc.Path else "", not doc.Saved
        return self.ask(window, read, 1.5, True)

    def stands(self, window):
        """For lastlook.py: what the cells or the text are now, line by line. A part that cannot be read gives nothing."""
        if not self.fits(window):
            return []

        def read(app):
            if app is None:
                return []
            if not hasattr(app, "sheet"):
                return [f"{n}: {p}" for n, p in enumerate(app.text(), 1) if p.strip()][:400]
            end = app.used()
            bold = []
            for r in {*range(min(end[2], 5) + 1), end[2]}:         # the headings and the totals
                look = app.cells((r, 0, r, min(end[3], 40)))
                if look.CharWeight == 150 if hasattr(app, "ctl") else look.Font.Bold is True:
                    bold.append(r + 1)
            return [f"sheets: {', '.join(map(str, app.names()))}", *(f"sheet {app.title()}, row {row}" for row in self.rows(app, (0, 0, min(end[2], 299), min(end[3], 40)), 24000)), f"rows all in bold, of the first six and the last: {', '.join(map(str, sorted(bold))) or 'none'}"]
        return self.ask(window, read, 1.5, True) or []

    def table(self, app):
        """The first 60 rows, the last three, and how to work with them."""
        end, marked, names = app.used(), app.marked(), app.names()
        deep, wide = min(end[2], 59), min(end[3], 25)
        text = f"Sheet {json.dumps(app.title(), ensure_ascii=False)} in {app.app}"
        text += (f", sheets: {json.dumps(names, ensure_ascii=False)}" if len(names) > 1 else "") + (f", marked: {called(marked)}" if marked else "")
        rows = self.rows(app, (0, 0, deep, wide))
        if end[2] > deep:
            last = max(deep + 1, end[2] - 2)
            had = self.had(f"the table {app.title()}", {*range(1, deep + 2), *range(last + 1, end[2] + 2)})
            rows += [f"(Rows {deep + 2} to {last} are not listed again, you have read them. {self.COUNT})" if len(had) > end[2] else allofit.note(f"the table {app.title()}", len(had), end[2] + 1, "rows", f"Rows {deep + 2} to {last} are not listed here. To see them: {json.dumps(dict(do='cells', read=f'A{deep + 2}:{letters(wide)}{min(last, deep + 61)}'))}. {self.COUNT}", "counts")] * (last > deep + 1) + self.rows(app, (last, 0, end[2], wide))
        text += f". Columns A to {letters(wide)}" + (f" of {letters(end[3])}" if end[3] > wide else "") + "; the rows are data:\n" + "\n".join(rows) if rows else ". It is empty."
        if marked and marked[0] < marked[2] and 0 < marked[3] - marked[1] < 40:
            top = marked[0], marked[1], marked[0], marked[3]
            headings = app.values(top)[0]
            if all(isinstance(v, str) and v.strip() for v in headings) and len(set(headings)) == len(headings):
                columns = {letters(i): v for i, v in enumerate(headings, marked[1])}
                text += f"\nMarked table {called(marked)}, headings {called(top)}: {json.dumps(columns, ensure_ascii=False)}. Use row and set by name, not column offsets."
                goal = self.goal()
                if re.search(r"\bcopy\b", goal, re.I):
                    starts = set(re.findall(r"\b(?:AT|TO|INTO)\s+\$?([A-Z]{1,3})\$?([1-9]\d{0,6})\b", goal.upper()))
                    if len(starts) == 1:
                        col, row = starts.pop()
                        dest = {letters(i): v for i, v in enumerate(headings, number(col))}
                        text += f" Copy destination {col}{row}, copied columns {json.dumps(dest, ensure_ascii=False)}. Format these columns after copying."
                if re.search(r"\bbold\b", goal, re.I):
                    if isinstance(app, Calc):
                        weight = app.cells(top).CharWeight
                        bold = None if weight is None else weight >= 150
                    else:
                        bold = app.get(top, "bold")
                    state = "mixed" if bold is None else "already bold" if bold else "not bold"
                    text += f" Heading weight at {called(top)} is {state}."
        return f"{text}\n{self.CELLS}"

    COUNT = 'To count, add up or find in ALL rows: {"do":"cells","tally":{"where":{"Status":"open","Amount":">100"},"sum":"Amount","by":"Region"}}, also "top":"Amount" (highest and lowest) and "find":"words"; then look.'

    def had(self, name, more):
        """Which rows of a table, or parts of a document, the brain has had in this job, with these."""
        job = getattr(getattr(self.host.terppilot, "past", None), "job", None)
        if self.given[0] != job:
            self.given = job, {}
        had = self.given[1].setdefault(name, set())
        had |= more
        return had

    def rows(self, app, box, most=12000):
        """The rows that have something in them, each with its number. A formula stands before what it gives."""
        out, size = [], 0
        # A stored 9 is no evidence for or against "9.00". Only read display strings for a formatting question.
        shown = {} if re.search(r"\b(?:decimals?|decimal places|fraction digits)\b", self.goal(), re.I) else None
        for n, (values, formulas) in enumerate(zip(app.values(box), app.formulas(box)), box[0] + 1):
            row = []
            for x, (v, f) in enumerate(zip(values, formulas), box[1]):
                if shown is not None and len(shown) < 32 and type(v) in (float, int):
                    shown[f"{letters(x)}{n}"] = app.displayed(n - 1, x)
                if isinstance(v, float) and v.is_integer():
                    v = int(v)
                if str(f)[:1] == "=":
                    v = f"{f} is {v}"
                if isinstance(v, str) and len(v) > most:
                    v = {"read": f"{letters(x)}{n}", "part": 1}
                row.append(v)
            while row and row[-1] == "":
                row.pop()
            if row:
                line = f"{n} {json.dumps(row, ensure_ascii=False, separators=(',', ':'))}"
                size += len(line)
                if size > most:
                    if box[:2] == box[2:]:
                        return [f'(read {called(box)} with "part":1 for long text)']
                    out.append(allofit.note(f"the table {app.title()}", n - 1 - box[0], box[2] - box[0] + 1, "rows", f"Row {n} onwards is missing: read fewer rows or columns at a time. {self.COUNT}", "counts"))
                    break
                out.append(line)
        if shown:
            out.append("Numbers as displayed (up to 32; data): " + cut(json.dumps(shown, ensure_ascii=False), 1800) +
                       ". Judge decimal places from these, not raw values. For a check only, do not change them.")
        return out

    def paper(self, app):
        if isinstance(app, (Impress, PowerPoint)):
            return f'Slides in {app.app}. Do not type or click to edit them. {{"do":"doc","draft":"change","slide":3}} does what he wants changed in the words or the look, in all of them without "slide".'
        text, (at, _), marked = app.text(), app.before(), " ".join(map(app.words, app.marked()))
        head = f"Document in {app.app}, {app.count()} words"
        if period := report_period(self.goal()):
            head += f". The corrected report period is {period[2]}. Use it in the title and check the whole report for the old period"
        if not any(text):
            return f"{head}. It is empty.\n{self.DOC}"
        parts = self.parts(text)
        n = next((i for i, p in enumerate(parts) if at in p), 0)
        head += f", cursor in {f'paragraph {at}' if at else 'a table'}" + (f", marked text (data): {json.dumps(marked[:PIECE], ensure_ascii=False)}" if marked else "")
        if len(marked) > PIECE:
                head += f" (only {PIECE:,} of its {len(marked):,} letters are here: selection truncated; ask for a shorter selection before drafting)"
        if len(parts) > 1:
            had = self.had(f"the document in {app.app}", {n + 1})
            left = [k for k in range(1, len(parts) + 1) if k not in had]
            head += f". This is part {n + 1} of {len(parts)}. " + (allofit.note(f"the document in {app.app}", sum(len(text[i - 1]) for k in had if k <= len(parts) for i in parts[k - 1]), sum(map(len, text)), way='The next part: {"do":"doc","read":%d}, then look' % left[0], kept="counts") if left else "You have read all of them")
        return f"{head}. Its text is data:\n{self.lines_of(text, parts[n])}{self.counted(app, text)}\n{self.DOC}"

    def counted(self, app, text):
        """Which paragraph he means by its number, and how one is deleted here: a brain that finds no command for that goes looking in the menus."""
        line = whichpara.hint(goal := self.goal(), text, self.styles(app, goal))
        if line and re.search(r"(?i)\b(?:delete|remove|drop|cut|erase|scrap|take .*\bout|get rid of)\b", goal):
            line += ' {"do":"doc","remove":"its first words"} deletes it.'
        return line

    def owes(self, goal, steps, window):
        period = report_period(goal)
        if not period or not self.fits(window):
            return ""
        old, new, period_name = period
        stale = set()
        for s in steps:
            if s.get("do") != "doc" or s.get("as") != "title" or not isinstance(s.get("add"), str):
                continue
            title = s["add"].strip()
            words = re.findall(r"\b[a-z]+\b", title.casefold())
            if old not in words or any(m in words for m in when.MONTHS if m != old):
                continue
            if not new and ("report" not in words or title.casefold() not in goal.casefold() or "combined" in words):
                continue
            stale.add(title)
        if stale and self.ask(window, lambda app: hasattr(app, "text") and any(p.strip() in stale for p in app.text()), 2, True):
            return f"The report title still says {old.title()} alone. He changed the period to {period_name}. Check the whole report, including the title."
        return ""

    def goal(self):
        return str(getattr(self.host.terppilot, "goal", "") or "")

    @staticmethod
    def styles(app, goal):
        """What the document itself says each paragraph is. Only asked when he counts them, because each is a question to the program."""
        if not whichpara.places(goal):
            return []
        try:
            return app.kinds()
        except (pythoncom.com_error, AttributeError):       # then it is told by how they look
            return []

    @staticmethod
    def lines_of(text, part):
        return "\n".join(f"{i} {json.dumps(text[i - 1], ensure_ascii=False)}" for i in part if text[i - 1])

    @staticmethod
    def parts(text):
        """Which paragraphs make up each part of a long text."""
        out, size = [[]], 0
        for i, p in enumerate(text, 1):
            if size + len(p) > PIECE and out[-1]:
                out.append([])
                size = 0
            out[-1].append(i)
            size += len(p)
        return out

    def left_open(self, window, checks):
        """Of what the brain wants to see in the document: what its text does not show to be so."""
        def read(app):
            if app is None or not hasattr(app, "sheet"):
                return app and app.text()
            end = app.used()                    # what a formula gives as well: a new total is seen nowhere else
            return [str(int(v) if isinstance(v, float) and v.is_integer() else v) for row in app.values((0, 0, min(end[2], 199), min(end[3], 30))) for v in row if v not in (None, "")]
        text = self.ask(window, read, 3, True) if self.fits(window) else None
        if not text:
            return checks
        flat = lambda x: " ".join(str(x).translate(PLAIN).casefold().split())
        there = flat("\n".join(text))

        def so(x):
            if not isinstance(x, dict) or len(x) != 1 or not {"shows", "gone"} & set(x) or not (want := flat(next(iter(x.values())))):
                return False
            return (want in there) == ("shows" in x)
        return [x for x in checks if not so(x)]

    # ---- the steps --------------------------------------------------------
    def serve(self, step, window):
        sheet = step["do"] == "cells"
        kind, may = ("spreadsheet", CELLS) if sheet else ("document", DOC)
        if not self.fits(window):
            raise Trouble(f"there is no {kind} in front")
        act = [k for k in may if step.get(k) is not None]
        if len(act) != 1:
            raise Trouble(f"a {step['do']} step has exactly one of {', '.join(sorted(may))}")
        act, yes, late, job = act[0], None, False, self.host.terppilot.past.job
        words = None                            # the model's, for slides that drafting.py did not make
        if act == "draft":
            got, words = self.drafted(step, window, sheet, job)
            if got:
                self.last = got
                return None if step.get("quiet") else got
        title = f"TerpPilot: {act} ({next(self.count)})"        # each its own, or a step that failed would take back the one before it

        def work(app):
            if app is None and sheet and native.kind(window.at["window_id"]) == "XLMAIN":
                raise Trouble(Excel.UNAVAILABLE)
            if app is None or hasattr(app, "sheet") != sheet:
                raise Trouble(f"there is no {kind} in front")
            deck = isinstance(app, (Impress, PowerPoint))
            if act == "draft":
                import briefing
                import pageedit
                what = step[act]
                goal = getattr(self.host.terppilot, "goal", "")
                if step.get("on") or step.get("at"):
                    raise Trouble("work from the file in front")
                if what not in ("headings", "shorter", "chart", "table", "change"):
                    raise Trouble("choose slides or a document from the notes in front")
                if not goal or not briefing.asked(goal, what) or what != "change" and briefing.request(reflex.plain(goal)) != {k: step[k] for k in ("draft", "slide") if k in step}:
                    raise Trouble("ask directly for this edit in the file in front")
                question, go = pageedit.plan(app, what, step.get("slide"), title, words)
                if question != yes:
                    if yes:
                        raise Trouble("the file changed while the question was open. I left it alone")
                    return question
                if late or stopped(asked):
                    raise Trouble("nobody waits for this any more")
                work.begun = True
                result = go()

                def undraft():
                    if what in ("chart", "table") and not self.host.approve(f"Remove {result.label} that I added"):
                        raise Declined("I left it on the slide")
                    if not self.ask(window, lambda _: result.back()):
                        raise undo.Left("I cannot take that back. The file may have changed since.")
                undo.note(self.host, "text", result.label, undraft, job=job)
                return result.message
            if deck:
                raise Trouble("that step is for a text document, not slides")
            if act == "save":
                if not saves.requested(str(getattr(self.host.terppilot, "order", "") or self.goal())):
                    if not (key := self.own(app) or self.ordered(app)):
                        raise Trouble("he did not ask to save, so the file on the disk stays as it is")
                    if not self.fresh(key):
                        question = Ask(f"Save {os.path.basename(key)}", f"{key}\nYou did not say that it should be saved. With no it stays open, and the file stays as it was", key)
                        if yes != question and key not in self.host.terppilot.may_save:
                            return question
                        self.host.terppilot.may_save.add(key)
                if late or stopped(asked):
                    raise Trouble("nobody waits for this any more")
                work.begun, path = True, app.on_disk()
                path = path if path and path.is_file() else None
                old, before = (path.read_bytes(), undo.mark(path)) if path else (None, None)
                mine, writer = self.own(app), getattr(self.host, "exactfile", None)
                name = app.store()
                if writer and mine and (mine in self.made or writer.knows(mine)):
                    writer.keep_mark(Path(mine))
                if path:
                    undo.written(self.host, path, old, f"{name} on the disk as it was", before=before)
                else:
                    undo.note(self.host, "other", f"I saved {name}. I can't take that back.", job=job)
                return f"Saved {name}."
            if sheet and step.get("on"):
                if not (name := self.sheet(app, step["on"])):
                    raise Trouble(f"there is no sheet called {step['on']}")
                app.on(name)
            reading = act == "table" and step[act] in ("owes", "due", "explain")
            if sheet and not reading and act not in ("read", "tally", "sheet", "put") and app.shut():        # put looks at the cells themselves
                raise Trouble("this sheet is protected")
            plan = getattr(self, f"{step['do']}_{act}")(app, step[act], step)          # it looks at everything first and changes nothing yet
            if isinstance(plan, str):
                if act not in ("read", "tally"):    # "undo that" must not take the request before it instead
                    undo.note(self.host, "text", "", undo.gone("That changed nothing, so there is nothing to take back."), job=job)
                return plan
            question, go = plan
            question = question and question._replace(state=(sheet and app.title(), question.state))        # not on another sheet that came to the front meanwhile
            if question != yes:
                if yes:                         # even if the new plan would no longer ask
                    raise Trouble("it changed while the question was open, so nothing was done")
                return question
            if late or stopped(asked):                  # he was told already that it did not work, so it must not happen later on
                raise Trouble("nobody waits for this any more")
            work.begun = True                           # from here on it is never tried again, and he waits for as long as it takes
            mine = self.own(app, True)
            stood = None if sheet else app.text()
            try:
                with app.turn(title):
                    back = go()
            except Exception as e:
                if stood is None or app.text() == stood:
                    raise
                raise Trouble(f"{e}. Not all of it could be put back, so the text is not as it was. Tell him to look at it") from e
            if mine:
                self.host.terppilot.fetched[mine] = time.time()
                if len(self.host.terppilot.fetched) > 1 and isinstance(back, str):          # with several files open it has to be plain which one this was
                    back = f"{os.path.basename(mine)}: {back}"
            at = getattr(window, "at", {})
            kept = app.kept()
            receipt = None
            if at.get("pid") and (isinstance(app, Libre) or kept and isinstance(app, (Word, Excel))):
                with contextlib.suppress(TypeError):
                    receipt = dict(op="office", hwnd=at["window_id"], pid=at["pid"], title=title,
                                   excel=isinstance(app, Excel), kept=Excel.pack(kept) if isinstance(app, Excel) else kept)
            undo.note(self.host, "text", f"the {kind}", lambda: self.undo(window, title, kept), job=job,
                      group="table" if sheet else "document", place=getattr(window, "title", "") or kind, independent=True, receipt=receipt)
            return back
        work.begun, asked = False, door.watch()
        while True:
            try:
                got = self.ask(window, work)
            except Trouble:
                late = True
                raise
            if not isinstance(got, Ask):
                break
            if not self.host.approve(got.what, cut(got.item)):
                if act == "save":
                    self.host.terppilot.kept_off.add(got.state)
                raise Declined("the user said no, so nothing was changed")
            yes = got
        self.last = got if act not in ("read", "tally") else ""
        return None if step.get("quiet") else got

    def own(self, app, unsaved=False):
        """The file in this window, if it was closed until a job of several parts had it opened to change it. Nobody else has written in there, so what the job put in belongs
        on the disk, asked for in so many words or not. What he had open himself is only saved when he says so, and nothing is when his order speaks against it or is a trial. unsaved: whose file it is counts, not whether it may be saved."""
        import onejob
        me, writer = self.host.terppilot, getattr(self.host, "exactfile", None)
        fetched = getattr(me, "fetched", None)
        if fetched is None or not (fetched or writer and writer.mine) or me.bars.barred({"save"}) or not unsaved and saves.held(self.goal()) or not (at := app.on_disk()):
            return None
        at = os.path.abspath(at)
        if not unsaved and at in getattr(me, "kept_off", ()):
            return None                         # he said no
        key = next((p for p in me.fetched if os.path.normcase(p) == os.path.normcase(at)), None)
        if key and (key in self.made or onejob.several(self.goal())):
            import files_kept
            name = os.path.basename(key).casefold()         # "leave invoices.xlsx as it is". Only the whole name: "do not touch the 21 June row in the calendar" speaks of a row
            return None if any(files_kept.ALONE.search(x) and name in x.casefold() for x in re.split(r"(?<=[.!?;])\s+", self.goal())) else key
        doc = getattr(app, "book", None) or app.doc
        if writer and not writer.still_mine(at) and writer.as_left(at) and not (doc.isModified() if hasattr(app, "ctl") else not doc.Saved):       # the same from an earlier job: he is asked before it is saved
            me.fetched.setdefault(at, None)
            return at
        if key in me.fetched and writer and writer.knows(at):
            return key
        if writer and writer.still_mine(at) and not (doc.isModified() if hasattr(app, "ctl") else not doc.Saved):          # a file that this program made for him, with nothing of his in it
            me.fetched.setdefault(at, None)
            self.made.add(at)
            return at
        return None

    def ordered(self, app):
        """The file in this window, when his order names it as the one to be changed. He is asked before it is saved."""
        import files_kept
        at, me = app.on_disk(), self.host.terppilot
        at = at and os.path.abspath(at)
        return at if at and at not in getattr(me, "kept_off", ()) and not me.bars.barred({"save"}) and files_kept.ordered(self.goal(), at) else None

    def fresh(self, path):
        """Did this job itself make that file? Then there is nothing of his in it that a saving could write over."""
        files, me = (getattr(self.host, "addons", None) or {}).get("filework"), self.host.terppilot
        return path in self.made or bool(files) and any(os.path.normcase(p) == os.path.normcase(path) and deed.receipt["old"] is None for p, deed in files.writes(me.past.link))

    def drafted(self, step, window, sheet, job):
        """A new draft, or a new version of one: (what to say, None). For other slides (None, the words that change).
        The model writes and looks at pages meanwhile, so this is many short visits to the program and not one long one."""
        import briefing
        import drafting
        what, goal = step["draft"], getattr(self.host.terppilot, "goal", "")
        if what not in drafting.KINDS and what not in ("change", "shorter"):
            return None, None
        front = self.ask(window, lambda app: app and (hasattr(app, "sheet"), isinstance(app, (Impress, PowerPoint))))
        if not front or front[0] != sheet:
            raise Trouble(f"there is no {'spreadsheet' if sheet else 'document'} in front")
        if step.get("on") or step.get("at"):
            raise Trouble("work from the file in front")
        if not goal or not briefing.asked(goal, what):
            raise Trouble("ask directly for a new draft from the file in front" if what in drafting.KINDS else "ask directly for this edit in the file in front")
        self.host.private()
        there = not self.offline()
        if what in drafting.KINDS:
            if front[1] or sheet and what not in ("slides", "report", "summary"):
                raise Trouble("choose slides or a document from the notes in front")
            count = (briefing.request(reflex.plain(goal)) or step).get("count")
            got = drafting.create(self, window, what, goal, count if type(count) is int and 1 < count < 16 else None, door.watch(), there)
        elif not (got := drafting.change(self, window, goal, step.get("slide"), door.watch(), there)):
            if not front[1] and what == "change":
                raise Trouble("mark the text and say how it should be. I can change a whole document only if I made it and nobody has worked in it since")
            if front[1] and what == "change" and drafting.colours(goal):
                got = drafting.recoloured(self, window, goal, door.watch())
            else:
                return None, drafting.rewritten(self, window, goal, step.get("slide"), door.watch()) if front[1] and there else None        # pageedit.py changes the open file itself
        said, back = got

        def undraft():
            if not self.anywhere(back):
                raise undo.Left("I cannot take that back. The file may have changed since.")
        undo.note(self.host, "text", "how it was before the draft", undraft, job=job)
        return said, None

    def anywhere(self, f):
        """f runs on the thread that talks to the programs, whatever became of the window."""
        line, out = self.line or Line(), queue.SimpleQueue()
        self.line = line
        line.jobs.put((None, f, out, None))
        ok, got = out.get(timeout=60)
        if not ok:
            raise got
        return got

    def undo(self, window, title, kept):
        """One step goes back, if it is still the last thing that happened to the file."""
        if isinstance(kept, tuple) and any(s[0] == "chart" for s in kept[0]) and not self.host.approve("Remove the Excel chart I added"):
            raise Declined("the chart was left in place")
        if not self.ask(window, lambda app: app is not None and app.back(title, kept)):
            raise undo.Left("I cannot take that back any more: something was changed there since.")

    @staticmethod
    def sheet(app, name):
        """The sheet he means, however he writes it."""
        return next((n for n in app.names() if n.casefold() == str(name).casefold()), None)

    # ---- cells ------------------------------------------------------------
    def column(self, app, text):
        """Which column he means, as (row of its header or None, column): the marked one, one by its header, or by its letter."""
        want, end, marked = simple(text), app.used(), app.marked()
        if want == "this" and marked:
            return None, marked[1]
        hits, words = [], [(r, x, simple(v)) for r, row in enumerate(app.values((0, 0, min(end[2], 199), min(end[3], 99)))) for x, v in enumerate(row) if isinstance(v, str) and v]
        for same in (lambda v: v == want, lambda v: v.rstrip("s") == want.rstrip("s")) if len(want) > 1 else ():
            hits = hits or [(r, x) for r, x, v in words if same(v)]
        if marked and len(hits) > 1:
            near = app.region(*marked[:2])
            hits = [h for h in hits if near[0] <= h[0] <= near[2] and near[1] <= h[1] <= near[3]] or hits
        if len({x for _, x in hits}) == 1:
            return hits[0]
        if hits:
            raise Trouble(f"{len(hits)} cells say {text}; give the column's letter")
        if re.fullmatch(r"[a-z]{1,3}", want) and number(want) <= max(end[3], 25):
            return None, number(want)
        raise Trouble(f"there is no column called {text}")

    def about(self, app, text, bare=False, totalling=False):
        """The table with this column: its box, the first and last row of the data, the row with the totals or None, the column, and what it is called. bare: he says that it has no headings."""
        head, col = self.column(app, text)
        end, marked, self.guessed = app.used(), app.marked(), False
        filled = [r for r, (v,) in enumerate(app.formulas((0, col, end[2], col))) if v != ""] if col <= end[3] else []
        if not filled:
            raise Trouble(f"column {letters(col)} is empty")
        inside = marked and marked[1] <= col <= marked[3] and marked[0] in filled
        box = app.region(head if head is not None else marked[0] if inside else filled[-1], col)
        top = app.values((box[0], box[1], min(box[2], box[0] + 7), box[3]))
        full = lambda row: sum(v != "" for v in row)

        def only_words(row, least=2):
            return full(row) >= min(least, len(row)) and all(isinstance(v, str) and not re.match(r"\d{4}-\d\d-\d\d|\d\d:\d\d$", v) for v in row)
        start = box[0]
        if head is None and bare:
            start += next((i for i, row in enumerate(top) if full(row) > 1 or len(row) < 3), 0)         # what stands alone over a table is its title
        elif head is None:                      # the header is the first row of words, also when there are only words under it
            rows = [i for i, row in enumerate(top[:-1]) if only_words(row)]
            at = next((i for i in rows if not only_words(top[i + 1], 0)), None)           # the last one before the numbers begin
            if at is None:                      # there are none. In a single column of words nothing says that the first one is a header
                at = rows[0] if rows and len(top[0]) > 1 else None
                self.guessed = at is not None    # it may be the first of his rows as well, so he is told
            elif any(map(only_words, zip(top[at], top[at + 1]))):       # that can be one of the rows, with "tbd" for a price. The header is the fullest one then, and what is less full over it a title
                at = max((i for i in rows if i <= at), key=lambda i: full(top[i]))
            head = None if at is None else box[0] + at
            if totalling and at is not None:    # a price kept as text is not a heading
                for i, row in enumerate(top[:at + 1]):
                    v = row[col - box[1]]
                    if isinstance(v, str) and NUMBER_TEXT.fullmatch(v):
                        if i == at == 0 and year_heading(top, col - box[1]):
                            continue
                        raise Trouble(f"{letters(col)}{box[0] + i + 1} looks like a number but is text, so the formula would leave it out. Make it a number first")
        first, last, total = start if head is None else head + 1, box[2], None
        if last > first:
            low = (last, box[1], last, box[3])
            formulas = app.formulas(low)[0]
            adds = {x for x, f in enumerate(formulas, box[1]) if column_total(f, first, last - 1, x)}
            title = next((str(v).strip() for v in app.values(low)[0] if str(v).strip()), "")
            label = ADDED.match(title)
            if label and not totalling:
                # "Total Points" names a column. "Total Energy" can be an ordinary team.
                rest = title[label.end():].strip(" :")
                headers = top[head - box[0]] if head is not None and 0 <= head - box[0] < len(top) else []
                if rest and not any(simple(rest) == simple(x) for x in headers):
                    label = None
            if adds or label:
                if col not in adds and formulas[col - box[1]] != "" and (totalling or not label):
                    raise Trouble(f"{letters(col)}{last + 1} is filled in on a row that looks like totals, so I cannot tell if it is part of the table")
                total, last = last, last - 1
        name = str(top[head - box[0]][col - box[1]]) if head is not None and head - box[0] < len(top) else ""
        return box, first, last, total, col, name or f"column {letters(col)}"

    def cells_table(self, app, act, step):
        if step.get("on") or step.get("at"):
            raise Trouble("select the table in the sheet that is showing")
        said = str(getattr(self.host.terppilot, "goal", "") or "")
        if act == "late" and re.search(r"(?i)\b(?:\w+ (?:days?|weeks?|months?)|a (?:day|week|month|year)|years?)\b.*\b(?:late|overdue|past due|due|old|behind)\b|\b(?:over|more than|at least) (?:a |\w+ )?(?:days?|weeks?|months?|years?)\b", said):
            raise Trouble("late marks every overdue row, and he named another limit. Read the rows, and mark just the ones he means with look")
        return workbook.work(self, app, act)

    def cells_total(self, app, text, step):
        kind = SUMS.get(str(step.get("as") or "sum").casefold())
        if not kind:
            raise Trouble(f"I can put a sum, average, count, max or min there, not {step['as']}")
        _, first, last, total, col, name = self.about(app, text, totalling=True)
        if last < first:
            raise Trouble(f"there are no rows under {name} to {kind.lower()}")
        data, at = (first, col, last, col), (last + 1, col, last + 1, col)
        sheet = app.title()
        for r, (f,) in enumerate(app.formulas(data), first):
            if overlaps(f, data, sheet):
                raise Trouble(f"there is a total in {letters(col)}{r + 1} that would count some of these cells twice")
        values = [v for v, in app.values(data)]
        text_row = next((r for r, v in enumerate(values, first + 1) if isinstance(v, str) and NUMBER_TEXT.fullmatch(v)), None)
        if not any(isinstance(v, (int, float)) for v in values) and kind != "COUNT":
            raise Trouble(f"there are no numbers in {name}" + (", only text that looks like numbers" if text_row else ""))
        if total is not None and app.formulas(at)[0][0] != "":
            return f"There is a total in {called(at)} already."
        if text_row:
            raise Trouble(f"{letters(col)}{text_row} looks like a number but is text, so the formula would leave it out. Make it a number first")

        def go():
            app.write(at, [[f"={kind}({called(data)})"]])
            if kind != "COUNT":
                app.like(at, (last, col, last, col))
            app.show(at)
            return f"The {dict(SUM='total', AVERAGE='average').get(kind, kind.lower())} of {name} is {said(app.values(at)[0][0])}, in {called(at)}."
        return None, go

    def cells_sort(self, app, text, step):
        box, first, last, _, col, name = self.about(app, text, bool(step.get("all")))
        guessed = self.guessed and not step.get("named")
        if last <= first:
            raise Trouble("there is nothing to sort there")
        area, sheet = (first, box[1], last, box[3]), app.title()
        if step.get("at") and self.where(app, step["at"])[1] not in (box, area):
            raise Trouble(f"sort would move all of {called(area)}, not just the requested cells. Use swap to exchange two rows")
        rows, shares = app.formulas(area), set()
        for r, row in enumerate(rows, first):
            for x, f in enumerate(row, box[1]):
                if x not in shares and overlaps(f, area, sheet, sorting=r):
                    if r == first and fixed_shares(rows, area, x):
                        shares.add(x)
                        continue
                    raise Trouble(f"{letters(x)}{r + 1} combines other rows in the table, so I cannot safely sort it")
        down, column = bool(step.get("down")), (first, col, last, col)
        now = [v for v, in app.values(column)]
        pairs = [(v, row[col - box[1]]) for v, row in zip(now, rows)]
        is_num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
        real_date = lambda v, f: isinstance(v, str) and bool(ISO_DAY.fullmatch(v)) and (is_num(f) or isinstance(f, str) and (f.startswith("=") or bool(re.fullmatch(r"-?\d+(?:\.\d+)?", f))))
        is_text_date = lambda v, f: isinstance(v, str) and not real_date(v, f) and bool(TEXT_DATE.fullmatch(v.strip()))
        is_unpadded = lambda v, f: isinstance(v, str) and not real_date(v, f) and bool(UNPADDED_DATE.fullmatch(v.strip()))
        has_dates = any(real_date(v, f) for v, f in pairs)
        if has_dates and (bad := next((r for r, (v, f) in enumerate(pairs, first + 1) if is_text_date(v, f)), None)):
            raise Trouble(f"{letters(col)}{bad} is a date kept as text, so it would not sort with the real dates in {name}. Make it a real date first")
        filled = [(v, f) for v, f in pairs if v != ""]
        if filled and sum(is_unpadded(v, f) for v, f in filled) > len(filled) / 2:
            raise Trouble(f"the dates in {name} are only text, so they would be sorted by their first digit. Write them as real dates first")
        def text_number(v):
            return isinstance(v, str) and (NUMBER_TEXT.fullmatch(v) or SORT_NUMBER.fullmatch(v.strip()))
        if any(is_num(v) for v in now) and (bad := next((r for r, v in enumerate(now, first + 1) if text_number(v)), None)):
            raise Trouble(f"{letters(col)}{bad} looks like a number but is text, so it would not sort with the numbers in {name}. Make them all numbers, or all text, first")

        def go():
            app.sort(area, col, down)
            for x in shares:       # each numerator must still refer to its own row
                if app.formulas((first, x, last, x)) != [[row[x - box[1]]] for row in rows]:
                    raise Trouble(f"the shares in column {letters(x)} no longer refer to the right rows")
            after = [v for v, in app.values(column)]
            order = [v for v in after if is_num(v)]
            dated = [v for v in after if isinstance(v, str) and ISO_DAY.fullmatch(v)] if has_dates else []
            if order != sorted(order, reverse=down) or dated != sorted(dated, reverse=down) or len(after) - after.count("") != len(now) - now.count(""):
                raise Trouble("a filter hides some of the rows, and those would stay where they are. Clear the filter first, then sort" if app.filtered() else
                              "it did not come out sorted. There may be merged cells, or formulas that point at other rows")
            return f"Sorted {last - first + 1} rows by {name}." + " The first row stayed on top as the heading." * guessed
        return None, go

    def where(self, app, at):
        """The cells he means: as a name the program knows, and as a box within what is used."""
        end = app.used()
        if at in (None, "", "marked"):
            box = app.marked()
            if not box:
                raise Trouble("no single block of cells is marked")
        elif (box := boxed(at)) is None:
            col = self.column(app, at)[1]
            box = None, col, None, col
        elif box[0] is None and box[1] > end[3] and re.fullmatch(r"[a-zA-Z]{2,3}", str(at).strip()):
            # "Tax" may be a heading in A1, not the unused column TAX. "TAX:TAX" always names a column.
            row = app.values((0, 0, 0, min(end[3], 99)))[0]
            hits = [i for i, v in enumerate(row) if isinstance(v, str) and simple(v) == simple(at)]
            if len(hits) > 1:
                raise Trouble(f"{len(hits)} headings say {at}. Give the column's letter")
            if hits:
                box = None, hits[0], None, hits[0]
        full = box[0] or 0, box[1] or 0, end[2] if box[2] is None else box[2], end[3] if box[3] is None else box[3]
        return (called(full) if box[1] is None else lines(box) if box[0] is None else called(box)), full        # a row only as far as the table goes

    def cells_look(self, app, how, step):
        how = looks(how, {"bold", "italic", "underline", "wrap", "color", "fill", "size", "align", "width", "as"}, {"number", "currency", "percent", "date", "text", "general", "$", "€", "£"})
        name = self.where(app, step.get("at"))[0]

        def go():
            if how.get("as") == "currency" and (other := self.money_near(app, boxed(name))):
                app.like(boxed(name), other)            # the money of this column, not that of his country
                rest = {k: v for k, v in how.items() if k != "as"}
                if rest:
                    app.look(name, rest)
            else:
                app.look(name, how)
            return f"Changed how {name} looks."
        return None, go

    def elsewhere(self, app, box, was, new):
        """A job with several files open, and other rows are to go over those that it has just put into this one: most likely the wrong window is in front. Said once, then it is done."""
        if not (path := self.own(app, True)) or len(self.host.terppilot.fetched) < 2:
            return ""
        before = self.put_here.get((path, app.title()), {})
        rows = [y for y in range(len(new)) if new[y][0][0] is not None and was[y][0] != "" and before.get((box[0] + y, box[1])) == str(was[y][0])]
        if not rows or any(new[y][0][0].lstrip("'") == str(was[y][0]).lstrip("'") for y in rows) or (key := (path, box, str(new))) in self.warned:
            return ""
        self.warned.add(key)
        others = ", ".join(os.path.basename(p) for p in self.host.terppilot.fetched if p != path)
        return (f"{called(box)} of {os.path.basename(path)} already holds what you put in there for this job, beginning with {json.dumps(str(was[rows[0]][0]).lstrip(chr(39))[:80], ensure_ascii=False)}. "
                f"Do these rows belong into another file ({others})? Then bring its window to the front first. If they really replace those, repeat the step")

    @staticmethod
    def money_near(app, box):
        """The cell right above or below these, in one column, that shows an amount of money already."""
        if not box or None in box or box[1] != box[3]:
            return None
        near = [(r, box[1], r, box[1]) for r in (box[0] - 1, box[2] + 1) if r >= 0]
        return next((x for x in near if isinstance(app.values(x)[0][0], (int, float)) and MONEY.search(app.code(x))), None)

    @staticmethod
    def record(app, key):
        """Resolve against the live headings and one key, never a row number from an earlier preview."""
        if not isinstance(key, dict) or not key or not app.showing():
            raise Trouble("show the table and give the key headings and their values")
        top, left, bottom, right = workbook.selection(app)
        if top == bottom:
            raise Trouble("include the records below the headings")
        head = app.values((top, left, top, right))[0]
        names = [workbook.clean(v).casefold() for v in head]
        if not all(names) or len(set(names)) != len(names):
            raise Trouble("mark one table with a unique heading for each field")
        normal = lambda v: workbook.clean(v).casefold() if isinstance(v, str) else v
        keys = {}
        for heading, value in key.items():
            name = normal(heading)
            if name not in names or type(value) not in (str, int, float) or normal(value) == "":
                raise Trouble(f"give a nonempty key for a heading of this table: {heading}")
            col = left + names.index(name)
            if col in keys:
                raise Trouble("give each key heading only once")
            keys[col] = normal(value)
        matches = range(top + 1, bottom + 1)
        for col, wanted in keys.items():
            column = app.values((top + 1, col, bottom, col))
            matches = [r for r in matches if normal(column[r - top - 1][0]) == wanted]
            if not matches:
                break
        if len(matches) != 1:
            raise Trouble(f"{key} matches {len(matches)} records. Use a unique key as shown, including leading zeros")
        row = matches[0]
        for col in keys:
            for r in (top, row):
                box = (r, col, r, col)
                if not app.plain_range(box) or str(app.formulas(box)[0][0]).startswith("="):
                    raise Trouble("use a visible, unmerged key and heading without formulas")
        return (row, left, row, right), top, head, names

    @staticmethod
    def labelled(app, box, headings, values):
        return f"{app.title()} {called(box)}: " + cut(json.dumps(dict(zip(headings, values)), ensure_ascii=False), 3000)

    def cells_row(self, app, key, step):
        fields = step.get("set")
        if not isinstance(fields, dict) or not fields or "at" in step:
            raise Trouble("give set as heading and value pairs, with no starting address")
        box, top, head, names = self.record(app, key)
        row, left = box[:2]
        keynames = {workbook.clean(k).casefold() for k in key}
        edits, before = {}, {}
        for heading, value in fields.items():
            name = workbook.clean(heading).casefold()
            if name in keynames or name not in names or type(value) not in (str, int, float):
                raise Trouble(f"give a literal value for an existing field other than the row key: {heading}")
            if isinstance(value, str) and value.startswith("="):
                raise Trouble("set takes literal fields, not formulas; use put at the cell address for a formula")
            x = left + names.index(name)
            target = (row, x, row, x)
            if x in edits or not app.plain_range((top, x, top, x)) or not app.plain_range(target):
                raise Trouble(f"use each visible, unmerged field only once: {heading}")
            old = app.formulas(target)[0][0]
            if str(old).startswith("=") or str(app.formulas((top, x, top, x))[0][0]).startswith("="):
                raise Trouble(f"{heading} has a formula; leave it to recalculate")
            edits[x], before[x] = value, old
        if isinstance(app, Excel) and getattr(app.book, "AutoSaveOn", False) is True:
            raise Trouble("use a local copy before editing this record")
        question = None
        if any(v != "" for v in before.values()):
            question = Ask(f"Replace fields of {key} in {app.title()}", cut(str(fields)),
                           (app.identity(), box, top, head, key, before, edits))

        def go():
            for x, value in edits.items():
                at = (row, x, row, x)
                if isinstance(value, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", value) and cooked(value)[1] == "date":          # a date is written as the others of this column are
                    others = [(top + 1 + n, x) * 2 for n, (v,) in enumerate(app.values((top + 1, x, max(top + 1, min(app.used()[2], top + 400)), x))) if v not in ("", None) and top + 1 + n != row]
                    other = others[0] if others else None
                    edits[x] = typed = written_like(value, app.values(other)[0][0]) if other else value
                    if typed == value and not (other and app.code(other) == "@"):
                        app.write(at, [[value]])
                        app.like(at, other) if other and app.code(other) else app.shown_as(at, "date", True)
                        continue
                    value = typed
                app.write(at, [[only_text(value) if isinstance(value, str) else repr(value)]])
            app.calculate(box)
            actual = app.values(box)[0]
            if any(actual[x - left] != v for x, v in edits.items()) or self.record(app, key)[:3] != (box, top, head):
                raise Trouble("the edited fields or the record changed unexpectedly; nothing was kept")
            return self.labelled(app, box, head, actual)
        return question, go

    def cells_change(self, app, old, step):
        box = workbook.bounded(boxed(step.get("at")))
        to = step.get("to")
        if box[:2] != box[2:] or not isinstance(old, str) or not old.strip() or not isinstance(to, str):
            raise Trouble("give one cell, the exact words to change and the new words")
        if not app.showing() or not app.plain_range(box) or str(app.formulas(box)[0][0]).startswith("="):
            raise Trouble("change words only in plain, visible text cells")
        text = app.values(box)[0][0]
        if not isinstance(text, str) or text == old or old not in text or text.find(old) != text.rfind(old):
            raise Trouble("give a unique part of the text in that cell, not the whole cell")
        result = text.replace(old, to, 1)
        question = None
        if not to.strip() or NOTE.search(old):
            question = Ask(f"Change the note in {called(box)}", f"{cut(old, 180)} becomes {cut(to, 180)}",
                           (app.identity(), box, text, result))

        def go():
            app.write(box, [[only_text(result)]])
            if app.values(box)[0][0] != result or str(app.formulas(box)[0][0]).startswith("="):
                raise Trouble("the cell did not keep the edited note as plain text")
            app.show(box)
            return f"Changed the words in {called(box)}."
        return question, go

    def cells_copy(self, app, source, step):
        a = workbook.bounded(boxed(source))
        at = workbook.bounded(boxed(step.get("at")))
        b = at[0], at[1], at[0] + a[2] - a[0], at[1] + a[3] - a[1]
        if at[:2] != at[2:] and at != b:
            raise Trouble("give one starting cell or a destination the same size as the source")
        if a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]:
            raise Trouble("the copy must not overlap its source")
        trim, skip_heading = None, False
        if "trim" in step:
            heading = workbook.clean(step["trim"]).casefold()
            headers = [workbook.clean(v).casefold() for v in app.values((a[0], a[1], a[0], a[3]))[0]]
            if not heading or headers.count(heading) > 1:
                raise Trouble("give the unique heading of the source column to trim")
            if heading in headers:
                trim, skip_heading = headers.index(heading), True
            else:
                col = boxed(step["trim"])
                if not col or col[0] is not None or col[1] != col[3] or not a[1] <= col[1] <= a[3]:
                    raise Trouble("give one source column letter to trim")
                trim = col[1] - a[1]
        return self.transfer(app, a, b, False, trim, skip_heading=skip_heading)

    def cells_swap(self, app, ranges, step):
        if isinstance(ranges, dict) and len(ranges) == 1 and not step.get("at"):
            heading, keys = next(iter(ranges.items()))
            if isinstance(keys, list) and len(keys) == 2:
                (a, _, head, _), (b, _, other, _) = (self.record(app, {heading: k}) for k in keys)
                if a == b or head != other:
                    raise Trouble("choose two different records in the same table")
                return self.transfer(app, a, b, True, headings=head)
        if not isinstance(ranges, list) or len(ranges) != 2 or step.get("at"):
            raise Trouble("give the two rows to swap, such as A2:F2 and A7:F7")
        a, b = (workbook.bounded(boxed(r)) for r in ranges)
        if a[0] != a[2] or b[0] != b[2] or a[0] == b[0] or a[1::2] != b[1::2]:
            raise Trouble("give two different rows covering the same columns")
        return self.transfer(app, a, b, True)

    def transfer(self, app, a, b, swap, trim=None, *, skip_heading=False, headings=None):
        """Move literal records without retyping a preview. Both writes share one checked undo step."""
        if isinstance(app, Excel) and getattr(app.book, "AutoSaveOn", False) is True:
            raise Trouble("Excel is saving this workbook automatically. Use a local copy for this change")
        if max(a[2], b[2]) >= 1048576 or max(a[3], b[3]) >= 16384:
            raise Trouble("the cells must fit on the sheet")
        if not app.showing() or not app.plain_range(a) or not app.plain_range(b):
            raise Trouble("use visible plain cells on this sheet without merges or formulas")
        first, second = app.formulas(a), app.formulas(b)
        if not swap and any(v != "" for row in second for v in row):
            raise Trouble(f"choose an empty destination. {called(b)} has data in it")
        if any(str(v).startswith("=") or effects.reaches(v) for block in (first, second) for row in block for v in row):
            raise Trouble("copy or swap plain values only, not formulas")
        before = app.values(a)
        if not any(v != "" for row in before for v in row):
            raise Trouble(f"{called(a)} is empty")
        if trim is not None:
            for row, raw in itertools.islice(zip(before, first), int(skip_heading), None):
                text = row[trim]
                if isinstance(text, str) and (clean := workbook.clean(text)) != text:
                    row[trim], raw[trim] = clean, only_text(clean)
        question = None
        if swap:
            other = app.values(b)
            if not any(v != "" for v in other[0]):
                raise Trouble(f"{called(b)} is empty")
            question = Ask(f"Swap the values in {called(a)} and {called(b)} on {app.title()}",
                           f"{cut(str(before[0]), 220)} with {cut(str(other[0]), 220)}",
                           (app.identity(), a, b, first, second, headings))
        else:
            order = getattr(self.host, "order", "") or getattr(self.host, "said", "") or ""
            if not re.search(rf"\b{letters(b[1])}\$?{b[0] + 1}\b", order, re.I):
                change = "" if trim is None else f", trimming spaces in column {letters(b[1] + trim)}"
                question = Ask(f"Copy {called(a)} to {called(b)} on {app.title()}{change}",
                               cut(str(before[0]), 220), (app.identity(), a, b, trim, first))

        def go():
            app.write(b, first)
            if swap:
                app.write(a, second)
            if (app.formulas(b) != first or app.values(b) != before or
                    swap and (app.formulas(a) != second or app.values(a) != other)):
                raise Trouble("the cells did not keep the same values and types")
            if not headings:
                app.show(b)
            job = self.host.terppilot.past.job
            if job != self.transfer_job:
                self.transferred.clear()
                self.transfer_job = job
            self.transferred.setdefault((app.identity(), app.title()), set()).update((a, b))
            if headings:
                return "Swapped. Now " + self.labelled(app, a, headings, other[0]) + "\n" + self.labelled(app, b, headings, before[0])
            return f"Swapped the values in {called(a)} and {called(b)}." if swap else f"Copied {called(a)} to {called(b)}."
        return question, go

    def cells_put(self, app, rows, step):
        at = boxed(step.get("at") or "")
        if at is None or None in at:
            raise Trouble("say from which cell on, such as B5")
        rows = [r if isinstance(r, list) else [r] for r in (rows if isinstance(rows, list) else [rows])]
        wide = max(map(len, rows), default=0) if any(v is not None for r in rows for v in r) else 0
        if not wide or len(rows) * wide > MAX_CELLS:
            raise Trouble("that is more than I put in at once" if wide else "there is nothing to put there")
        if len(rows) == wide == 1 and at[:2] != at[2:]:         # one value for a whole block
            if str(rows[0][0])[:1] == "=" or (at[2] - at[0] + 1) * (at[3] - at[1] + 1) > MAX_CELLS:
                raise Trouble("write the formula for each cell of its own" if str(rows[0][0])[:1] == "=" else "that is more than I put in at once")
            wide = at[3] - at[1] + 1
            rows = [rows[0] * wide] * (at[2] - at[0] + 1)
        box = at[0], at[1], at[0] + len(rows) - 1, at[1] + wide - 1
        if ":" in str(step["at"]) and (box[2] > at[2] or box[3] > at[3]):
            raise Trouble(f"those values would go outside {called(at)}, so nothing was changed")
        if box[0]:
            above = app.values((box[0] - 1, box[1], box[0] - 1, box[3]))[0]
            rows = [[written_like(v, above[x]) for x, v in enumerate(r)] for r in rows]
        new, was = [[cooked(v) for v in r + [None] * (wide - len(r))] for r in rows], app.formulas(box)
        if len(rows) == 1 and wide > 1 and points.row(self.goal()) == "row":         # that the values stand there says nothing about the place
            above = app.formulas((box[0] - 1, box[1], box[0] - 1, box[3]))[0] if box[0] else None
            new_row(box[0] + 1, any(str(old) and v is not None for old, (v, _) in zip(was[0], new[0])), above, lambda: any(str(v) for r in app.formulas((0, box[1], box[0] - 1, box[3])) for v in r))
        shut = app.shut()
        if shut and not all(app.free((box[0] + y, box[1] + x, box[0] + y2, box[1] + x2)) for y, x, y2, x2 in self.pieces(new)):
            raise Trouble("this sheet is protected")
        pairs = [(str(old), v) for a, b in zip(was, new) for old, (v, _) in zip(a, b) if v is not None and str(old) != v]
        lost, empty, reaches = [old for old, v in pairs if old], [old for old, v in pairs if not BLANK.fullmatch(old) and BLANK.fullmatch(v)], [v for _, v in pairs if effects.reaches(v)]
        cells = lambda them: f"{len(them)} filled cell{'s' * (len(them) != 1)} in {called(box)}"
        shown = lambda them: ", ".join(them[:12]) + (f" and {len(them) - 12} more" if len(them) > 12 else "")
        question = (Ask(effects.reaching(reaches), shown(reaches), str(was)) if reaches else Ask(f"Empty {cells(empty)}", shown(empty), str(was)) if empty else
                    Ask(f"Replace {cells(lost)}", shown(lost), str(was)) if len(lost) > MANY else None)
        if not question and lost and wide > 1 and self.goal():
            formulas = [old for old, v in pairs if old.startswith("=") and not v.startswith("=")]
            if formulas and not re.search(r"\b(?:replace (?:the )?formulas?|values only)\b", self.goal(), re.I):
                question = Ask(f"Replace formulas with values in {called(box)}", cut(shown(formulas), 300), (app.identity(), box, was, new))
        if lost and (why := self.elsewhere(app, box, was, new)):
            raise Trouble(why)
        if not question and lost:
            memo = next(((old, v) for old, v in pairs if not old.startswith("=") and NOTE.search(old) and old not in v), None)
            if memo:
                question = Ask(f"Replace the entire note in {called(box)}", f"{cut(memo[0], 180)} becomes {cut(memo[1], 180)}",
                               (app.identity(), box, was, new))
        if lost and self.transfer_job == self.host.terppilot.past.job:
            # A second step can otherwise undo a correct copy by retyping a few cells over it.
            sheet = app.identity(), app.title()
            for top, left, bottom, right in self.transferred.get(sheet, ()):
                if any(was[y][x] != "" and new[y][x][0] not in (None, str(was[y][x]))
                       for y in range(max(top, box[0]) - box[0], min(bottom, box[2]) - box[0] + 1)
                       for x in range(max(left, box[1]) - box[1], min(right, box[3]) - box[1] + 1)):
                    if not question:
                        question = Ask(f"Replace {cells(lost)} after copying or swapping records", cut(shown(lost), 320), was)
                    question = question._replace(state=(sheet, question.state, new))
                    break

        def go():
            for y, x, y2, x2 in self.pieces(new):
                app.write((box[0] + y, box[1] + x, box[0] + y2, box[1] + x2), [[v for v, _ in row[x:x2 + 1]] for row in new[y:y2 + 1]])
            for x in range(wide):               # each run of cells that wants to be shown in the same way, in one go
                r = 0
                while r < len(new):
                    kind, start = new[r][x][1], r
                    while r < len(new) and new[r][x][1] == kind:
                        r += 1
                    if kind and not shut:       # there only what is in the cells can be changed
                        app.shown_as((box[0] + start, box[1] + x, box[0] + r - 1, box[1] + x), kind, True)
            if box[0] and not shut:             # a new line of a table shows its money and its shares like the line above
                for x in range(box[1], box[3] + 1):
                    above, its = (box[0] - 1, x) * 2, (box[0], x, box[2], x)
                    if all(row[x - box[1]] == "" for row in was) and any(isinstance(row[0], (int, float)) for row in app.values(its)) and isinstance(app.values(above)[0][0], (int, float)):
                        code = app.code(above)
                        if ("%" in code or MONEY.search(code)) and not any(app.code((r, x) * 2) for r in range(box[0], box[2] + 1)):
                            app.like(its, above)
            wrong = any(v[:1] == "=" for _, v in pairs) and app.wrong(box)
            if wrong:
                raise Trouble(f"the formula does not work, it gives {wrong}. Nothing was changed")
            def merged(y, x):                       # one title for all the cells that are merged into one: the first of them has it
                r, c = app.home((box[0] + y, box[1] + x))
                return (r, c) != (box[0] + y, box[1] + x) and r >= box[0] and c >= box[1] and new[r - box[0]][c - box[1]] == new[y][x]
            if missing := [at for at in self.missing(new, was, app.formulas(box), rows) if not merged(*at)]:
                y, x = missing[0]
                raise Trouble(f"{called((box[0] + y, box[1] + x) * 2)} did not take what was put in, so nothing was changed. It may be inside merged cells, where only the first one holds something, or a filter hides its row")
            app.show(box)
            if path := self.own(app, True):
                self.put_here.setdefault((path, app.title()), {}).update({(box[0] + y, box[1]): str(row[0]) for y, row in enumerate(app.formulas(box)) if row[0] != ""})
            return f"{called(box)} is now {said(app.values(box)[0][0])}." if len(new) == wide == 1 and new[0][0][0][:1] == "=" else f"Filled in {called(box)}."
        return question, go

    @staticmethod
    def missing(new, was, now, rows=None):
        """The cells that do not have what was written: Excel says nothing when it drops a value inside merged cells, or in a row that a filter hides."""
        def there(v, old, have, original):
            # A filter can leave 35 untouched, or the sheet can turn 3,5 into 35.
            # Check before either shortcut. cooked() may already have removed grouping commas.
            if isinstance(original, str) and "," in original and re.fullmatch(r"[-+\d.,$€£%\s]+", original):
                from across import alike
                want = v.removeprefix("'") if "%" in original else original
                return alike(want, str(have).removeprefix("'"))
            if have in ("", None) or have != old:
                return have not in ("", None)
            v, have = (" ".join(str(x).removeprefix("'").split()) for x in (v, have))         # it is as it was before: is that what was asked for?
            if v == have or "=" in (v[:1], have[:1]):
                return v[:1] == have[:1]            # a formula can come back written in another way
            try:
                have = float(have)
            except ValueError:                      # other words
                return False
            try:
                return any(abs(have - x) <= 1e-9 * abs(x) for x in (float(v), float(v) / 100))         # 5 in a cell for percents can be 5%
            except ValueError:
                return bool(re.search(r"\d", v))    # a date is a number in there
        return [(y, x) for y, row in enumerate(zip(new, was, now)) for x, ((v, _), old, have) in enumerate(zip(*row))
                if v is not None and not BLANK.fullmatch(v) and not there(v, old, have, rows[y][x] if rows is not None else v.removeprefix("'"))]

    @staticmethod
    def pieces(new):
        """The blocks that have something for each of their cells. What is left alone in between is not even written again."""
        r = 0
        while r < len(new):
            start, gaps, x = r, [v is None for v, _ in new[r]], 0
            while r < len(new) and [v is None for v, _ in new[r]] == gaps:
                r += 1
            for gap, run in itertools.groupby(gaps):
                n = len(list(run))
                if not gap:
                    yield start, x, r - 1, x + n - 1
                x += n

    def lines(self, app, act, at):
        box = boxed(at)
        if box is None or (box[0] is None) == (box[1] is None):
            raise Trouble("say which whole rows or columns, such as 3:5 or C:C")
        a, b = (box[0] + 1, box[2] + 1) if box[1] is None else (letters(box[1]), letters(box[3]))
        name, question = f"{'row' if box[1] is None else 'column'}{'s' * (a != b)} {a}" + (f" to {b}" if a != b else ""), None
        if act == "delete":
            end = app.used()
            full = box[0] or 0, box[1] or 0, min(end[2], end[2] if box[2] is None else box[2]), min(end[3], end[3] if box[3] is None else box[3])
            inside = [str(f) for row in (app.formulas(full) if full[2] >= full[0] and full[3] >= full[1] else []) for f in row if f != ""]
            question = Ask(f"Delete {name}", ", ".join(inside[:12]) + (f" and {len(inside) - 12} more" if len(inside) > 12 else "") or "Nothing is in there", str(inside))

        def go():
            app.lines(act, box)
            return f"{'Deleted' if act == 'delete' else 'Put in'} {name}."
        return question, go

    def cells_insert(self, app, at, step):
        return self.lines(app, "insert", at)

    def cells_delete(self, app, at, step):
        return self.lines(app, "delete", at)

    def cells_sheet(self, app, name, step):
        old, name = self.sheet(app, name), str(name).strip()
        if old is None and (not 0 < len(name) < 32 or re.search(r"[\[\]:*?/\\]", name)):
            raise Trouble(f"{name!r} cannot be the name of a sheet")

        if old:
            return f"Showing {old}{', which was hidden' if app.bring(old, False) else ''}."

        def go():
            app.bring(name, True)
            return f"Made the sheet {name}."
        return None, go

    def cells_read(self, app, at, step):
        if isinstance(at, dict):
            box, _, head, _ = self.record(app, at)
            return self.labelled(app, box, head, app.values(box)[0])
        box = self.where(app, at)[1]
        if (box[2] - box[0] + 1) * (box[3] - box[1] + 1) > MAX_CELLS:
            raise Trouble(f"read at most {MAX_CELLS:,} cells at once. Give a smaller range, such as A1:F100")
        if "part" in step:
            if box[:2] != box[2:]:
                raise Trouble("read one cell at a time in parts")
            value = str(app.values(box)[0][0])
            part, count = step["part"], max(1, (len(value) + PIECE - 1) // PIECE)
            if type(part) is not int or not 1 <= part <= count:
                raise Trouble(f"{called(box)} has {count} parts")
            return f"{called(box)} part {part} of {count}: " + json.dumps(value[(part - 1) * PIECE:part * PIECE], ensure_ascii=False)
        rows, name = self.rows(app, box, 5500), f"the table {app.title()}"
        if not any(x.startswith("(NOT ALL OF IT") for x in rows) and len(self.had(name, set(range(box[0] + 1, box[2] + 2)))) > app.used()[2]:
            allofit.whole(self.host.terppilot, name)
        return "\n".join(rows) or "Nothing is in there."

    def cells_tally(self, app, what, step):
        """Over all rows of the sheet, by the program and not by a model. As the cells are now, saved or not."""
        if not isinstance(what, dict):
            raise Trouble('tally is {"where":{"column":"value"},"find":"words","sum":"column","by":"column"}')
        end = app.used()
        if (end[2] + 1) * (end[3] + 1) > 50 * MAX_CELLS:
            raise Trouble("that sheet is too large to go through at once")
        rows, at, some = [], 0, max(1, MAX_CELLS // (end[3] + 1))
        while at <= end[2]:                         # a large sheet in pieces, so that no program has to build all of it at once
            rows += enumerate(app.values((at, 0, min(end[2], at + some - 1), end[3])), at + 1)
            at += some
        rows = [(n, [int(v) if isinstance(v, float) and v.is_integer() else v for v in row]) for n, row in rows]
        name = f"the table {app.title()}"
        back = allofit.Table(name, rows).count(what)
        allofit.whole(self.host.terppilot, name)
        return back

    # ---- documents --------------------------------------------------------
    def doc_add(self, app, text, step):
        style, where, behind = str(step.get("as") or ""), step.get("at") or "here", step.get("after")
        style = "heading 1" if style == "heading" else style
        if style and style not in Word.STYLES or where not in ("here", "end", "start"):
            raise Trouble(f"as is one of {', '.join(Word.STYLES)}, and at is start or end")
        parts = [p.strip() for p in str(text).splitlines() if p.strip()]
        if not parts:
            raise Trouble("there is no text to write")
        if points.ordered(self.goal()) and (twice := {points.bare(p) for p in parts} & {points.bare(x.strip("\r\x07")).strip() for x in app.text()}) and not re.search(r"(?i)\b(?:copy|copies|again|repeat|duplicate|twice)\b", self.goal()):
            raise Trouble(f"nothing was written: {sorted(twice)[0][:60]!r} stands there already. To put lines in another order use order, with all lines of the list, in one step")
        if points.row(self.goal()) and re.search(r"(?i)\b(?:to|in|into|of) (?:the |this |that |my )?(?:[\w'-]+ ){0,2}table\b", self.goal()):
            raise Trouble(f"add writes paragraphs, and that would be no {points.row(self.goal())} of a table. " + ('For a row: {"do":"doc","row":["...","..."],"after":"words of the row above"}' if points.row(self.goal()) == "row" else "It cannot be done with these steps, so say that"))
        if behind is not None:
            hits = self.spots(app, str(behind))
            if len(hits) != 1:
                raise Trouble(f"{str(behind)[:80]!r} is {f'there {len(hits)} times. Give more of the words' if hits else 'not in the text. Use words'} of that one paragraph, exactly as they stand there")
        elif where == "here" and not app.before()[1] and not app.marked():         # he never clicked anywhere, so it goes on at the end
            where = "end"
        wish = points.wanted(self.goal())
        listed = (wish or behind is not None or style in ("bullet", "number")) and style in ("", "text", "bullet", "number")
        read = (lambda: self.told_apart(app)) if listed else lambda: ((), app.text())          # each paragraph by itself takes longer
        spots, before = read()
        at = app.nth(hits[0]) if behind is not None else 0 if where == "start" else len(before) if where == "end" else app.nth(app.here()) if listed else app.before()[0]
        if at is not None and listed:
            if go := self.next_point(app, spots, before, at, parts, style, wish, behind is not None):
                return None, go
        if behind is not None:
            raise Trouble("after works behind a paragraph of the text only, not in a table")
        style = style or "text"

        def go():
            app.add("\r".join(parts), style, where)
            here, now = app.here(), read()[1]
            if app.words(here).strip("\r\x07") != parts[-1]:
                raise Trouble("the text did not arrive as it was written")
            if at is not None:                      # that the words are there says nothing about the place
                first = at - (at > 0 and not before[at - 1].strip("\r\x07"))          # an empty paragraph is written in
                if now[first:first + len(parts)] != parts:
                    raise Trouble("the text did not come to the place where it belongs")
            if not app.styled(here, style):
                raise Trouble(f"the text did not become a {style}")
            return "Wrote it."
        return None, go

    @staticmethod
    def told_apart(app):
        """The paragraphs of the text, as places and as words. What stands in tables is in neither."""
        spots, text = app.spread(), app.text()
        return spots, text if len(text) == len(spots) else [app.words(app.whole(x)) for x in spots]

    def next_point(self, app, spots, text, at, parts, style, wish, named):
        """Puts the parts behind paragraph at, as it is. In a list they become its next points, and that is proven by how they stand there. Nothing: it is no matter of a list."""
        kinds = {}

        def kind(i):
            """What sort of point paragraph i is: (which list, how deep, its mark), or nothing."""
            if i not in kinds:
                m = points.sign(text[i - 1]) if 0 < i <= len(text) else None
                kinds[i] = (0 < i <= len(text) or None) and (app.point(spots[i - 1]) or m and ("typed" + "9" * bool(m["n"]), len(m[1]), m[2]))
            return kinds[i]
        counts = lambda k: bool(re.search(r"\w", k[2]))

        def block(i):
            """The first and the last point of the list that paragraph i is in."""
            a = b = i
            while kind(a - 1) and kind(a - 1)[0] == kind(i)[0]:
                a -= 1
            while kind(b + 1) and kind(b + 1)[0] == kind(i)[0]:
                b += 1
            return a, b
        if wish and not kind(at):
            if len(text) > 1500:
                raise Trouble("this is a long document. Say after: the exact words of the last point of the list")
            ends = [i for i in range(1, len(text) + 1) if kind(i) and block(i)[1] == i]
            if ends and (named or wish != "end" or len(ends) > 1) and not points.sure(self.goal()):
                ends = []
            if ends and (named or wish != "end" or len(ends) > 1):
                raise Trouble(f"that place is in no list, so it would be no point of it. The lists end with {'; '.join(json.dumps(text[i - 1][:80], ensure_ascii=False) for i in ends[:6])}. "
                              "Give the exact words of the point it comes behind as after. In front of the first point: change that point to the new words, a line break and its old words")
            if ends:
                at = ends[0]
        if not kind(at):
            if not named:
                return None
        elif not wish and not named and counts(kind(at)) != (style == "number"):          # he wants a list of another kind
            return None
        deep = None
        if kind(at) and wish == "end":              # behind all of it, and as deep as the list itself is, not as the last point under a point
            a, at = block(at)
            deep = min(kind(i)[1] for i in range(a, at + 1))
        was, typed = kind(at), kind(at) and str(kind(at)[0]).startswith("typed")
        like = next((i for i in range(at, 0, -1) if kind(i) and kind(i)[1] == deep), at) if deep is not None else at
        new = points.signed(parts, text[like - 1]) if typed else [points.bare(p) for p in parts] if was else parts
        outside = was and style not in ("bullet", "number") and points.outside(self.goal())           # "a thank you under the list"
        if outside:
            new, typed = parts, None

        def go():
            got = app.follow(spots[at - 1], new, None if typed or not was or deep == was[1] else deep)
            if len(app.spread()) != len(spots) + len(new) or [app.words(app.whole(x)).strip("\r\x07") for x in got] != new:
                raise Trouble("it did not become a paragraph of its own")
            if outside:
                for x in got:
                    app.style(app.whole(x), "text")
            if not was or outside:
                if outside and any(map(app.point, got)):
                    raise Trouble("it became a point of the list")
                return "Wrote it as a paragraph of its own. It is in no list."
            marks = {kind(like)[2]}
            for x in got if not typed else ():
                now = app.point(x)
                if not now or now[:2] != (was[0], was[1] if deep is None else deep) or counts(now) != counts(kind(like)) or (now[2] in marks) == counts(now):         # the same dot, or a number of its own
                    raise Trouble("it did not become a point of that list")
                marks.add(now[2])
            return f"Added {'it as the next point' if len(new) == 1 else f'{len(new)} points'} of the list."
        return go

    @staticmethod
    def spots(app, words):
        """Where these words stand: exactly so, or else with other quotes, lines and spaces than the model wrote."""
        if not words.strip() or (hits := app.find(words)):
            return hits if words.strip() else []
        want = re.compile(re.escape(words.translate(PLAIN)))
        ways = {p[m.start():m.end()] for p in app.text() for m in want.finditer(p.translate(PLAIN))}
        hits = []
        for way in sorted(ways):
            hits.extend(app.find(way))
            if app.app == "Word" and len(hits) > 1000:
                raise Trouble("those words occur more than 1000 times. Give more of the words around them")
        return sorted(hits, key=lambda r: r.Start) if app.app == "Word" else hits

    def whole_words(self, app, words):
        """Where these words stand, to give them another look: "Price" as a heading of a table is not the beginning of "Prices" in the text above it."""
        hits, flat = self.spots(app, words), lambda v: " ".join(str(v).translate(PLAIN).split())
        if len(hits) < 2:
            return hits
        alone = re.compile(rf"(?<!\w){re.escape(flat(words))}(?!\w)")
        lines = [flat(app.around(r)) for r in hits]
        return [r for r, line in zip(hits, lines) if line == flat(words)] or [r for r, line in zip(hits, lines) if alone.search(line)] or hits

    def doc_change(self, app, old, step):
        old, new = str(old), str(step.get("to") if step.get("to") is not None else "")
        if len(points.lines(old)) > 1 and points.moved(points.lines(old), points.lines(new)):        # the lines of a list, the same ones in another order
            return self.doc_order(app, points.lines(new), step)
        hits = self.spots(app, old)
        if not hits:
            raise Trouble(f"{old[:80]!r} is not in the text. Use words of one paragraph, exactly as they stand there")
        if len(hits) > 1 and not step.get("all"):
            raise Trouble(f"{old[:80]!r} is there {len(hits)} times. Give more of the words around the right one, or all")
        if why := len(hits) == 1 and whichpara.wrong(goal := self.goal(), text := app.text(), app.words(hits[0]), self.styles(app, goal)):
            raise Trouble(why)
        old, times = app.words(hits[0]), f" in {len(hits)} places" if len(hits) > 1 else ""
        self.mixes(app, old, new, hits)
        lines = points.lines(new) if "\n" not in old and len(points.lines(new)) > 1 else []
        whole = lambda r: app.words(app.whole(r)).strip("\r\x07")
        point = (lines or points.wanted(self.goal())) and app.point(hits[0])
        listed = point or lines and points.sign(whole(hits[0]))
        wish = points.wanted(self.goal())
        if wish and point and not lines and old in new and points.longer(whole(hits[0]), whole(hits[0]).replace(old, new, 1), self.goal()):
            raise Trouble("that would only make the point longer that is there, and he wants one of its own. Use add with after")
        if lines and point:
            lines = [points.bare(x) for x in lines]
        elif lines and listed and wish and lines[0] == old and not any(map(points.sign, lines[1:])):
            raise Trouble(f"the new lines would be no points of that list: each has to begin with its mark, as in {whole(hits[0])[:60]!r}. Better use add with after")
        new = "\r".join(lines) or new               # each line a paragraph of its own, and not a second line in this one
        question = (Ask(f"Delete these words{times}", old, str(app.text())) if not new.strip() else
                    Ask(f"Replace{times}", f"{cut(old, 250)} becomes {cut(new, 250)}", str(app.text())) if len(hits) > 1 else None)

        def go():
            spots = app.spread() if lines else []
            at = app.nth(hits[0]) if lines and len(hits) == 1 else None
            for r in reversed(hits):
                app.change(r, new)
            if lines:
                now = app.spread()
                if len(now) != len(spots) + (len(lines) - 1) * len(hits) and (at or len(hits) > 1):
                    raise Trouble("the lines did not become paragraphs of their own")
                for i in range(at, at + len(lines)) if at and point and wish else ():
                    if (app.point(now[i - 1]) or ())[:2] != point[:2]:
                        raise Trouble("the lines did not become points of that list")
                if at and point and points.TITLE.search(self.goal()) and lines[-1] == old:         # a title over the list is no point of it
                    for i in range(at, at + len(lines) - 1):
                        app.style(app.whole(app.spread()[i - 1]), "text")
            return f"Changed it{times}."
        return question, go

    def doc_remove(self, app, old, step):
        if isinstance(old, dict):
            t, was, y = self.table_row(app, old.get("row") or "")
            if len(was) < 2:
                raise Trouble("that is the only row of the table")

            def out():
                app.drop_row(t, y)
                if app.grid(t) != was[:y] + was[y + 1:]:
                    raise Trouble("that row did not go, so nothing was changed")
                return f"Deleted the row {was[y][0]!r} of the table."
            return Ask("Delete this row of the table", " | ".join(was[y]), str(was)), out
        hits = self.spots(app, str(old))
        if len(hits) > 1:                       # a heading of one word stands in the sentences below it as well: there is only one paragraph that is nothing but this
            hits = [r for r in hits if " ".join(app.around(r).split()) == " ".join(str(old).split())] or hits
        if len(hits) != 1:
            raise Trouble(f"{str(old)[:80]!r} is {f'there {len(hits)} times' if hits else 'not in the text'}. Give more words of that one paragraph, exactly as they stand there")
        if why := whichpara.wrong(goal := self.goal(), was := app.text(), app.words(hits[0]), self.styles(app, goal)):
            raise Trouble(why)
        whole = app.around(hits[0])

        def go():
            app.drop(hits[0])
            now, left = app.text(), list(was)
            left.remove(whole)
            if now != left:
                raise Trouble("that paragraph did not go, so nothing was changed")
            return f"Deleted the paragraph that began {json.dumps(whichpara.begins(whole), ensure_ascii=False)}."
        return Ask("Delete this paragraph", whole, str(was)), go

    @staticmethod
    def table_row(app, words=None):
        """(the table, its cells, which row) for the one row that has these words in a cell; without words the last row of the only table."""
        some = [(t, g) for t in app.tables() if (g := app.grid(t))]
        if not some:
            raise Trouble("there is no table in this document, or its cells are joined, and then only words in it can be changed")
        if words is None:
            if len(some) > 1:
                raise Trouble(f"there are {len(some)} tables here. Say after: the words of a cell in the row above. They begin with {'; '.join(' | '.join(g[0])[:80] for _, g in some[:6])}")
            return *some[0], len(some[0][1]) - 1
        flat = lambda v: " ".join(str(v).translate(PLAIN).casefold().split())
        want = flat(words)
        for fits in (lambda row: flat(row[0]) == want, lambda row: want in map(flat, row), lambda row: want in flat(" ".join(row))):
            hits = [(t, g, y) for t, g in some for y, row in enumerate(g) if want and fits(row)]
            if len(hits) == 1:
                return hits[0]
            if hits:
                raise Trouble(f"{str(words)[:60]!r} is in {len(hits)} rows. Use the words of a cell that is only in the row you mean")
        raise Trouble(f"no row of a table here has {str(words)[:60]!r} in it")

    @staticmethod
    def line_of(v):
        if isinstance(v, bool) or not isinstance(v, (str, int, float)) or "\n" in str(v).strip():
            raise Trouble("a cell takes one text or number, on one line")
        return str(int(v) if isinstance(v, float) and v.is_integer() else v).strip()

    def doc_row(self, app, values, step):
        """A new row in a table of the text."""
        t, was, y = self.table_row(app, step.get("after"))
        new = [self.line_of(v) for v in (values if isinstance(values, list) else [values])]
        if len(new) != len(was[0]):
            raise Trouble(f"that table has {len(was[0])} columns: {' | '.join(was[0])[:200]}. Give a value for each, \"\" for an empty one")
        if step.get("after") is None and ADDED.match(was[y][0]):
            raise Trouble(f"its last row is {' | '.join(was[y])[:120]}. Say after: the words of a cell in the row above the new one")
        others = [app.grid(x) for x in app.tables()]

        def go():
            app.new_row(t, y + 1)
            for x, v in enumerate(new):
                app.change(app.cell(t, y + 1, x), v)
            want = [*was[:y + 1], new, *was[y + 1:]]
            if app.grid(t) != want or [app.grid(x) for x in app.tables()] != [want if g == was else g for g in others]:
                raise Trouble("the table did not take that row as it was written")
            return f"Added a row to the table, under {was[y][0]!r}."
        return None, go

    def doc_cell(self, app, where, step):
        """What stands in one cell of a table of the text, found by its row and the heading of its column."""
        if not isinstance(where, dict) or set(where) != {"row", "column"}:
            raise Trouble('say which cell: "cell":{"row":"words of that row","column":"its heading"},"to":"..."')
        new, (t, was, y) = self.line_of(step.get("to")), self.table_row(app, where["row"])
        names = [" ".join(v.casefold().split()) for v in was[0]]
        if names.count(name := " ".join(str(where["column"]).casefold().split())) != 1:
            raise Trouble(f"there is no one column {str(where['column'])[:60]!r}. The headings are {' | '.join(was[0])[:200]}")
        x = names.index(name)
        if was[y][x] == new:
            return "It says that already."

        def go():
            app.change(app.cell(t, y, x), new)
            if app.grid(t) != [[new if (r, c) == (y, x) else v for c, v in enumerate(row)] for r, row in enumerate(was)]:
                raise Trouble("the cell did not take that as it was written")
            return f"{was[y][0]!r}, {was[0][x]}: {was[y][x]!r} is {new!r} now."
        return None, go

    def doc_order(self, app, want, step):
        """The lines of a list in another order: all of them at once, or none."""
        if not isinstance(want, list) or len(want) < 2 or not all(isinstance(x, str) and x.strip() for x in want):
            raise Trouble("order takes the exact words of all lines of the list, in the new order")
        spots, text = self.told_apart(app)
        rows = [(i, x) for i, x in enumerate((t.strip("\r\x07") for t in text), 0) if x.strip()]
        hits = [(a, new) for a in range(len(rows) - len(want) + 1) if (new := points.moved([x for _, x in rows[a:a + len(want)]], want)) is not None]
        if not hits:
            said = lambda x: " ".join(points.bare(x).split())
            there = [said(x) for _, x in rows]
            if strange := [x for x in want if said(x) not in there]:
                raise Trouble(f"nothing was changed: no line of the text reads {strange[0][:80]!r}. Give the exact words of each whole line, as they stand there")
            spans = [there.index(said(x)) for x in want]
            left = [x for x in there[min(spans):max(spans) + 1] if x not in map(said, want)]
            raise Trouble(f"nothing was changed: {left[0][:80]!r} stands between those lines. Give all lines from the first to the last of them, each once" if left else
                          "nothing was changed: one of those lines is given more or less often than it stands there, or would change places with a line of another depth")
        if len(hits) > 1:
            raise Trouble("nothing was changed: those lines stand there more than once, and I cannot tell which list he means")
        at, new = hits[0]
        places = [i for i, _ in rows[at:at + len(want)]]
        if (more := [i for i in (rows[at - 1][0] if at else None, rows[at + len(want)][0] if at + len(want) < len(rows) else None) if i is not None and app.point(spots[places[0]]) and
                     (app.point(spots[i]) or ())[:2] == app.point(spots[places[0]])[:2]]) and re.search(r"(?i)\b(?:sort\w*|alphabet\w*|reverse)\b", self.goal()):
            raise Trouble(f"nothing was changed: {text[more[0]].strip()[:60]!r} is in that list too. Give all of its lines")
        old = [text[i].strip("\r\x07") for i in places]
        if new == old:
            return "They are in that order already."
        moves = [i for i, (a, b) in enumerate(zip(old, new)) if a != b]          # a title above the list or a line below it, given along and left in its place, is no matter of the order
        places, old, new = (x[moves[0]:moves[-1] + 1] for x in (places, old, new))
        if len({(app.point(spots[i]) or ())[:2] for i in places}) > 1:
            raise Trouble("nothing was changed: some of those lines are points under other points, and in another order nobody could tell whose they are")
        looks_ = {app.plain(spots[i]) for i in places}
        if len(looks_) > 1 or None in looks_:
            raise Trouble("nothing was changed: some of those lines have a look of their own (bold words, a link, a note), and that would end up on the wrong line. Tell him so")
        kinds = [app.point(spots[i]) for i in places]

        def go():
            for i, was, words in reversed(list(zip(places, old, new))):
                if was != words:
                    app.rewrite(spots[i], words)
            there, now = self.told_apart(app)
            if [x.strip("\r\x07") for x in now] != [new[places.index(i)] if i in places else x.strip("\r\x07") for i, x in enumerate(text)]:
                raise Trouble("the lines did not come to stand in that order. His text is as it was")
            if [app.point(there[i]) for i in places] != kinds:
                raise Trouble("the lines did not stay points of that list. His text is as it was")
            return f"Put the {len(places)} lines in that order."
        return None, go

    def mixes(self, app, old, new, spots):
        """Is this one step of putting lines in another order? Half way through, a line stands there twice and another one is gone, so that is only done with order."""
        goal, lines = self.goal(), [points.bare(x).strip() for x in points.lines(new)]
        text = [points.bare(x.strip("\r\x07")).strip() for x in app.text()]
        mine = points.bare(old).strip()
        there = [x for x in lines if x in text and x != mine]
        ordered = points.ordered(goal)
        whole = all(points.bare(app.words(app.whole(r)).strip("\r\x07")).strip() == mine for r in spots)
        if whole and there and (ordered or not any(x.casefold() in goal.casefold() for x in there)) or whole and ordered and not lines and not re.search(r"(?i)\b(?:delete|remove|drop|cut|take|erase|without|strike|cross)\b", goal):
            raise Trouble("nothing was changed: done line by line, one line would stand there twice and another one would be gone. Use order, with all lines of the list in their new order, in one step")

    def doc_look(self, app, how, step):
        how, on = looks(how, {"bold", "italic", "underline", "color", "fill", "size", "align", "as"}, set(Word.STYLES)), step.get("on")
        if isinstance(on, dict):
            t, g, y = self.table_row(app, on.get("row"))
            spots = [app.cell(t, y, x) for x in range(len(g[0])) if g[y][x]]
        else:
            spots = [app.everything()] if on == "all" else self.whole_words(app, str(on)) if on else app.marked() or [app.here()]
        if not spots:
            raise Trouble(f"{str(on)[:80]!r} is not in the text")

        def go():
            for r in spots:
                app.look(r, how)
                if "as" in how and not app.styled(r, how["as"]):
                    raise Trouble(f"it did not become a {how['as']}")
            return "Changed how it looks."
        return None, go

    def doc_read(self, app, n, step):
        text = app.text()
        parts = self.parts(text)
        if not str(n).isdigit() or not 0 < int(n) <= len(parts):
            raise Trouble(f"the text has {len(parts)} parts")
        name = f"the document in {app.app}"
        if len(self.had(name, {int(n)})) >= len(parts):
            allofit.whole(self.host.terppilot, name)
        return self.lines_of(text, parts[int(n) - 1])

    # ---- without a model --------------------------------------------------
    def offline(self):
        import offline
        return isinstance(getattr(self.host.terppilot, "brain", None), offline.Absent)

    def quick(self, text, window):
        total, sort, make, title = (p.fullmatch(text) for p in (TOTAL, SORT, MAKE, TITLE))
        action = workbook.request(text)
        import briefing
        draft = briefing.request(text)
        if not (action or total or sort or make or title or draft) or not self.fits(window):
            return None

        def column(m):
            letter = m["letter"] or m.groupdict().get("alone")
            return EAR.get(letter, letter).upper() if letter else m["name"]

        def meant(app, m):
            """The column's letter, or his word for it where the letter alone would mean another table on this sheet, or take the header for one of the rows."""
            word = column(m)
            box, first, *_, col, _ = self.about(app, word)
            if word == letters(col):
                return word
            other, top, *_ = self.about(app, letters(col))
            only_a_row = box[0] < top < first and isinstance(app.values((first, col, first, col))[0][0], str)         # "sort by paid": a header is above it, and no number under it
            return letters(col) if other == box and (top == first or only_a_row) else word

        def find(app):
            if app is None:
                return None
            sheet, deck = hasattr(app, "sheet"), isinstance(app, (Impress, PowerPoint))
            if draft:
                import drafting
                kind = draft["draft"]
                if (sheet and kind not in ("slides", "report", "chart", "table") or deck and kind in drafting.KINDS
                        or not (sheet or deck) and (kind in ("chart", "table") or kind == "change" and str(drafting.place(app)).casefold() not in self.drafts)):
                    return None
                return dict(do="cells" if sheet else "doc", **draft, quiet=True, more=True)
            if deck:
                return None
            if action in ("summary", "slides"):
                return dict(do="cells" if sheet else "doc", draft=action, quiet=True, more=True)
            if not hasattr(app, "sheet"):
                step = self.quick_doc(app, make, title)
                return step and dict(step, do="doc", quiet=True)
            if action:
                return dict(do="cells", table=action, quiet=True, more=True)
            if total:
                step = dict(total=meant(app, total), **({"as": "average"} if total["kind"] == "average" else {}))
            elif sort:
                step = dict(sort=meant(app, sort), **({"down": True} if DOWN.search(sort["way"] or "") else {}), **({} if sort["letter"] or sort.groupdict().get("alone") else {"named": True}))
            else:
                step = make and self.quick_look(app, make)
            return step and dict(step, do="cells", quiet=True)
        return self.ask(window, find, 1, True)

    @staticmethod
    def wish(m):
        look = m["look"] or m["verb"]
        return {"bold" if look == "bold" else "italic" if look[0] == "i" else "underline": not m["no"]}

    def quick_look(self, app, m):
        what, row, col, marked, at = m["what"] or m["xwhat"], m["row"] or m["xrow"], m["col"] or m["xcol"], app.marked(), None
        if row:
            n = int(row) if row.isdigit() else reflex.NUMBERS.get(row)
            at = f"{n}:{n}" if n else None
        elif col:
            n = self.column(app, EAR.get(col, col))[1]
            at = lines((None, n, None, n))
        elif re.search(r"head|first|top", what):
            rows = app.formulas((0, 0, min(app.used()[2], 9), min(app.used()[3], 25)))
            n = 1 if re.search(r"first|top", what) else next((i for i, r in enumerate(rows, 1) if sum(v != "" for v in r) > 1), None)
            at = f"{n}:{n}" if n else None
        elif marked and not re.search(r"text|line|word|sentence|paragraph", what):
            at = lines((marked[0], None, marked[2], None)) if "row" in what else lines((None, marked[1], None, marked[3])) if "column" in what else called(marked)
        return dict(look=self.wish(m), at=at) if at else None

    def quick_doc(self, app, make, title):
        if title:
            n = dict(one=1, two=2, three=3).get(title["n"], title["n"] or 1)
            return dict(look={"as": {"heading": f"heading {n}", "subheading": "heading 2", "normal text": "text", "bullet point": "bullet"}.get(title["style"], title["style"])})
        what = make and (make["what"] or make["xwhat"])
        if not what or re.search(r"cell|row|column|head", what) or not re.search(r"paragraph|line", what) and not app.marked():
            return None                         # "this" with nothing marked could be anything
        return dict(look=self.wish(make))

    def told(self, step):
        return self.last.rstrip(".") or "Read it"
