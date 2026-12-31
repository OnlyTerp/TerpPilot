"""Spreadsheets and documents that are not as tidy as the practice ones: merged and hidden cells, filters, protected forms, a program that is busy, curly quotes.

    python lab/office_odd_test.py

No window and no Office: office.py talks to the sheet and the text of lab/office_stand.py in this very process, and what they lack is added here the way
Microsoft documents it. It says that office.py does the right thing with such answers, not that every version of Office gives them.
"""
from here import LAB, ROOT
import datetime as dt, sys, time, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import across, count, gdocs, native, office, office_stand as stand, pc, undo
import pythoncom
good, DEVICE = [], types.SimpleNamespace(at=dict(window_id=77, pid=0))


def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)
def said(f):
    try: return f()
    except pc.Trouble as e: return f"NO: {e}"


class Refused(pythoncom.com_error):
    """How a call that Excel turns away arrives."""
    def __init__(self, code, words=None): Exception.__init__(self, code, words); self.hresult, self.strerror, self.excepinfo, self.argerror = code, "", words and (0, "Microsoft Excel", words, None, 0, code), None
BUSY = -2147418111


stand.pythoncom = types.SimpleNamespace(Empty=None)          # that is how an empty cell arrives here
stand.Sheets.__call__, stand.Paras.__call__ = stand.Sheets.Item, stand.Paras.Item          # win32com calls the thing itself for that


class Range(stand.Cells):
    """Also merged cells, locked ones and rows that a filter hides. Only the first cell of merged ones can hold anything: what is written to the others is lost without a word."""
    def first(self, k): return all(k == (m[0], m[1]) or not (m[0] <= k[0] <= m[2] and m[1] <= k[1] <= m[3]) for m in self.s.merged)
    def put(self, k, v):
        if self.s.ProtectContents and k not in self.s.unlocked: raise Refused(-2147352567, "The cell is protected")
        if self.first(k) and k[0] not in self.s.hidden: super().put(k, v)
    def all(self, k, v):
        if self.s.ProtectContents: raise Refused(-2147352567, "Unable to set the property of the Range class")
        super().all(k, v)
    @property
    def Locked(self): got = {k not in self.s.unlocked for k in self.keys()}; return got.pop() if len(got) == 1 else None
    @property
    def EntireRow(self):
        if self.s.visibility == "missing": return stand.bag()
        if self.s.visibility == "busy": raise Refused(BUSY)
        states = {r in self.s.hidden for r in range(self.box[0], self.box[2] + 1)}
        return stand.bag(Hidden=states.pop() if len(states) == 1 else None)
    @property
    def MergeArea(self): return next((Range(self.s, *m) for m in self.s.merged if m[0] <= self.box[0] <= m[2] and m[1] <= self.box[1] <= m[3]), self)
    Hidden = False
    @property
    def MergeCells(self):
        a, b, c, d = self.box
        return any(top <= c and left <= d and bottom >= a and right >= b for top, left, bottom, right in self.s.merged)
    def Calculate(self):
        self.s.calculated = {k: self.s.value(k) for k in self.keys()}
    @property
    def Text(self): return self.s.printed[self.box[:2]]
    def Select(self):
        if self.s.stuck: raise Refused(-2147352567, "Select method of Range class failed")
        return super().Select()
    Formula = property(stand.Cells.Formula.fget, lambda s, v: s._set_formula(v))


class Sort(stand.Sort):
    """Rows that a filter hides stay where they are."""
    applied = 0
    def Apply(self):
        self.applied += 1
        kept = {k: v for k, v in self.s.raw.items() if k[0] in self.s.hidden}; rows = [r for r in range(self.where.box[0], self.where.box[2] + 1) if r not in self.s.hidden]
        if not kept: return super().Apply()
        (key, order), x, x2 = self.by[0], self.where.box[1], self.where.box[3]; old = dict(self.s.raw)
        for new, a in zip(rows, sorted(rows, key=lambda a: old[a, key.box[1]], reverse=order == 2)): self.s.raw.update({(new, b): old[a, b] for b in range(x, x2 + 1)})


class Sheet(stand.Sheet):
    merged, hidden, unlocked, stuck, FilterMode, Visible = (), (), (), False, False, -1
    visibility = "available"
    def __init__(self, book, name): super().__init__(book, name); self.Sort = Sort(self)
    def Range(self, at): r = super().Range(at); return Range(self, *r.box)
    def Activate(self):
        if self.Visible != -1: raise Refused(-2147352567, "Activate method of Worksheet class failed")
        super().Activate()


class Host:
    yes = None
    def __init__(self): self.terppilot, self.asked = types.SimpleNamespace(window=DEVICE, past=undo.Past(), check=lambda: None), []
    def approve(self, what, item="", who=""): self.asked.append((what, item)); return self.yes
    def log(self, *a, **k): pass


native.kind = lambda h: "XLMAIN"
class Excel:
    """One sheet with these rows from A1 on, and office.py on it."""
    def __init__(self, rows=(), **odd):
        self.book, self.host = stand.Book(), Host(); self.book.ActiveSheet = self.sheet = Sheet(self.book, "Data"); self.book.Worksheets.all[:] = [self.sheet]
        for y, row in enumerate(rows, 1): self.sheet.raw.update({(y, x): v for x, v in enumerate(row, 1) if v is not None})
        self.sheet.__dict__.update(odd); self.o = office.Office(self.host); self.opened = lambda: office.Excel(self.book); office.DOORS["XLMAIN"] = lambda line, h: self.opened()
    def do(self, **step): return said(lambda: self.o.serve(dict(do="cells", **step), DEVICE))
    def close(self): self.o.close()


def merged():
    x = Excel([["Plan", None, None], ["Rent", 900, None]], merged=[(1, 1, 1, 3)])
    got = x.do(put="May", at="B1"); check("a value for the inside of merged cells is not said to be there", got.startswith("NO:") and "merged" in got and "B1" in got, got)
    got = x.do(put=[["Food", 5], ["Gas", 7]], at="A3"); check("  and beside them everything goes in", got == "Filled in A3:B4." and x.sheet.raw[4, 2] == 7, got)
    got = x.do(put="Budget", at="A1"); check("  and so does the first of them", got == "Filled in A1." and x.sheet.raw[1, 1] == "Budget", got)
    got = x.do(put="Costs", at="A1:C1"); check("  and one title for all of them, as they are marked when he clicks there", got == "Filled in A1:C1." and x.sheet.raw[1, 1] == "Costs", got)
    got = x.do(put=[["Plan", "May", "June"]], at="A1"); check("  but three different ones do not", got.startswith("NO:") and "B1" in got and x.sheet.raw[1, 1] == "Costs", got); x.close()


def sort_visibility():
    rows = [["Item", "Price"], ["Rug", 120.0], ["Zebra", 250.0], ["Desk", 40.0]]
    def command(x, key):
        x.host.terppilot.past.begin()
        step = x.o.quick("sort by " + key, DEVICE)
        return step and said(lambda: x.o.serve(step, DEVICE) or x.o.told(step))

    for case, key, options in (
            ("filtered names", "item", dict(hidden=[3], FilterMode=True)),
            ("filtered prices", "price", dict(hidden=[3], FilterMode=True)),
            ("manually hidden row", "item", dict(hidden=[3])),
            ("all rows hidden", "item", dict(hidden=[2, 3, 4])),
            ("missing visibility", "item", dict(visibility="missing")),
            ("busy visibility", "item", dict(visibility="busy")),
            ("filter during setup", "item", {})):
        x = Excel(rows, **options)
        if case == "filter during setup":
            setup = x.sheet.Sort.SetRange
            def hide(area):
                setup(area)
                x.sheet.hidden, x.sheet.FilterMode = [3], True
            x.sheet.Sort.SetRange = hide
        old = dict(x.sheet.raw)
        got = command(x, key)
        check(f"{case}: no partial sort", got and got.startswith("NO:") and "filter" in got
              and not x.sheet.Sort.applied and x.sheet.raw == old, (got, x.sheet.Sort.applied, x.sheet.raw))
        x.close()

    for hidden in ([], [8]):
        x = Excel(rows, hidden=hidden, FilterMode=bool(hidden))
        if hidden: x.sheet.raw[8, 1] = "Separate table"
        old = dict(x.sheet.raw)
        got = command(x, "item")
        order = [[x.sheet.raw[r, c] for c in (1, 2)] for r in (2, 3, 4)]
        check(f"visible sort with hidden rows {hidden}", got == "Sorted 3 rows by Item"
              and x.sheet.Sort.applied == 1 and order == sorted(rows[1:]), (got, order))
        ok, message = undo.take(x.host.terppilot, {})
        check("visible sort can still be undone", ok and x.sheet.raw == old, (message, x.sheet.raw))
        x.close()


def filtered():
    rows = [["Item", "Price"], ["Lamp", 40.0], ["Desk", 250.0], ["Rug", 120.0]]
    x = Excel(rows, hidden=[3], FilterMode=True)
    got = x.do(sort="Price"); check("sorting under a filter says that the filter is in the way", "filter" in got and [x.sheet.raw[r, 2] for r in (2, 3, 4)] == [40.0, 250.0, 120.0], got)
    got = x.do(put=[[1], [2], [3]], at="B2"); check("numbers that a hidden row did not take are not said to be there", got.startswith("NO:") and "B3" in got and x.sheet.raw[2, 2] == 40.0, (got, x.sheet.raw)); x.close()
    x = Excel([["Price"], [40.0], [35.0]], hidden=[3], FilterMode=True)
    got = x.do(put=[[1], ["3,5"]], at="A2")
    check("a hidden 35 is not 3,5 and the other row is restored", got.startswith("NO:") and "A3" in got and x.sheet.raw[2, 1] == 40.0 and x.sheet.raw[3, 1] == 35.0, (got, x.sheet.raw)); x.close()
    for old, new in (("open", "done"), ("open", 5), ("=1+1", 5), (7.0, "done")):
        x = Excel([["State"], ["open"], [old]], hidden=[3], FilterMode=True); got = x.do(put=[["x"], [new]], at="A2")
        check(f"  neither is {new!r} where {old!r} still stands", got.startswith("NO:") and "A3" in got and x.sheet.raw[2, 1] == "open", got); x.close()
    lost = lambda v, old: office.Office.missing([[(v, None)]], [[old]], [[old]]); check("  a date that was there comes back as a number, and never as words", lost("2026-03-31", "open") and not lost("2026-03-31", "46112") and not lost("5", "0.05"))
    for same in ("NaN", "inf", "Two  words", "=1+1", 7, "007"):
        x = Excel([["a"], ["b"]]); x.do(put=same, at="A2"); got = x.do(put=[["c"], [same]], at="A1"); check(f"  {same!r} that was there before is no reason to take the rest back", got == "Filled in A1:A2.", got); x.close()


def forms():
    x = Excel([["Name", None], ["Hours", None]], ProtectContents=True, unlocked=[(1, 2), (2, 2)])
    got = x.do(put=[["Mia"], [8]], at="B1"); check("a protected form takes values in the cells that are open", got == "Filled in B1:B2." and x.sheet.raw.get((2, 2)) == 8, got)
    got = x.do(put="2026-03-31", at="B2"); check("  a date as well, although its look is locked", got == "Filled in B2.", got)
    got = x.do(put="x", at="A1"); check("  and the locked ones stay locked", got == "NO: this sheet is protected", got)
    got = x.do(put=[["x", "y"]], at="A1"); check("  also when only some of them are", got == "NO: this sheet is protected", got)
    got = [x.do(**s) for s in (dict(sort="Name"), dict(delete="1:1"), dict(insert="1:1"), dict(look=dict(bold=True), at="B1"))]; check("  and nothing else is done to it", set(got) == {"NO: this sheet is protected"}, got); x.close()


def sheets():
    x = Excel([["a"]]); hid = Sheet(x.book, "Archive"); hid.Visible = 0; very = Sheet(x.book, "Codes"); very.Visible = 2; x.book.Worksheets.all += [hid, very]
    got = x.do(sheet="archive"); check("a hidden sheet comes up when it is asked for, and he hears that it was hidden", got == "Showing Archive, which was hidden." and x.book.ActiveSheet is hid, got)
    got = x.do(read="A1", on="data")
    check("read a different visible sheet without switching", got == '1 ["a"]' and x.book.ActiveSheet is hid, got)
    very.raw[1, 1] = "unchanged"
    for step in (dict(read="A1"), dict(put="changed", at="A1")):
        got = x.do(on="codes", **step)
        check("a named step cannot bypass a very hidden sheet", got.startswith("NO:") and "hidden" in got and very.raw[1, 1] == "unchanged" and x.book.ActiveSheet is hid, got)
    got = x.do(sheet="Codes"); check("one that only its maker can bring back stays hidden", got.startswith("NO:") and "hidden" in got and very.Visible == 2, got); x.close()


def workbook():
    x, requests = Excel([["Q1"]]), []
    class Measured(office.Excel):
        def values(self, box):
            requests.append(box)
            if box != (0, 0, 0, 0): raise pc.Trouble("unexpected large read")
            return super().values(box)
    x.opened = lambda: Measured(x.book)
    got = x.do(read="A1:XFD1048576")
    check("a whole worksheet never becomes one array", "smaller range" in got and not requests, got)
    check("a small read still works", x.do(read="A1") == '1 ["Q1"]' and requests == [(0, 0, 0, 0)], requests)
    x.opened = lambda: None
    hint, got = x.o.around(), x.do(put="changed", at="A1")
    check("an inaccessible Excel window gives guidance instead of blind edits",
          "Do not click" in hint and "select a worksheet" in got and x.sheet.raw[1, 1] == "Q1", (hint, got))
    x.book.ActiveSheet = None
    x.opened = lambda: office.Excel(x.book)
    check("no active sheet cannot be mistaken for an empty grid", "select a worksheet" in x.do(read="A1"))
    x.book.ActiveSheet = x.sheet
    check("an accessible workbook recovers", '1 ["Q1"]' in x.o.around())
    x.close()


def handoff():
    memo = "alpha " * 2020 + "door 54"
    x = Excel([["ID", "Owner", "Notes"], ["230", "  Kai   Yu ", memo]])
    x.book.FullName, x.book.Hwnd = "Directory.xlsx", 42
    try:
        hint = x.o.around()
        check("a long cell has a way to read the omitted end", '"read":"C2"' in hint and "door 54" in x.do(read="C2", part=3))
        check("parts cannot silently skip another cell", x.do(read="B2:C2", part=1).startswith("NO:"))
        x.host.order = "Make a clean copy at E10, trim the names."
        x.host.yes = False
        got = x.do(copy="A1:C2", at="E1", trim="B")
        check("a destination he did not name needs his go-ahead", x.host.asked and "no" in got and (1, 5) not in x.sheet.raw, got)
        x.host.order = "Make a clean copy at e1:g2, trim the names."
        x.host.asked.clear()
        got = x.do(copy="A1:C2", at="E1", trim="B")
        check("no extra question for the named empty destination", not x.host.asked, got)
        check("trim just the named column while copying the full records", x.opened().values((1, 4, 1, 6)) == [["230", "Kai Yu", memo]]
              and x.sheet.raw[2, 2] == "  Kai   Yu ", got)
        got = x.do(put=[["New heading"], ["ID", "Owner", "Notes"]], at="D1")
        check("a later heading must not spill over a freshly copied record without consent", "no" in got and (1, 4) not in x.sheet.raw
              and x.opened().values((1, 4, 1, 6)) == [["230", "Kai Yu", memo]], got)
        x.host.terppilot.past.begin()
        got = x.do(put="Kai Hill", at="F2")
        check("a copy does not block the next job's ordinary edit", x.opened().values((1, 5, 1, 5)) == [["Kai Hill"]], got)
        got = x.do(copy="A1:C2", at="J1", trim="D")
        check("an unknown trim column cannot give a dirty copy", got.startswith("NO:") and (1, 10) not in x.sheet.raw, got)
    finally:
        x.close()
    x = Excel([["Name", "Notes"], ["Amy", "  =1+1 "], ["Bob", None]])
    x.book.FullName, x.book.Hwnd = "Names.xlsx", 52
    try:
        x.host.order = "Copy to D1, trimming spaces from notes."
        got = x.do(copy="A1:B3", at="D1", trim="B")
        check("trimming text never activates a formula", x.opened().values((1, 4, 1, 4)) == [["=1+1"]], got)
        got = x.do(copy="A2:B3", at="B3")
        check("a blank corner does not make an overlapping copy safe", got.startswith("NO:") and (3, 2) not in x.sheet.raw, got)
    finally:
        x.close()


def named_records():
    rows = [["Work plan"], [None, "Venue", "Bond", "Owner", "Fee", "Total"],
            [None, "Bay 1", 45, "Vic", 5, "=C3+E3"], [None, "Bay 8", None, "Jo", None, "=C4+E4"]]
    x = Excel(rows)
    x.book.FullName, x.book.Hwnd = "Set.xlsx", 18
    def select():
        x.book.RangeSelection = x.sheet.Range("B2:F4")
    try:
        select()
        original = x.sheet.raw.copy()
        got = x.do(row={"Venue": "Bay 8"}, set={"Fee": 72, "Bond": "=E4+1"})
        check("a formula in a record must not silently become a text label", got.startswith("NO:") and "put" in got and x.sheet.raw == original, got)
        got = x.do(row={"Venue": "Bay 8"}, set={"Fee": 72, "Bond": 830})
        expected = original | {(4, 3): 830, (4, 5): 72}
        check("header order and a gap cannot shift a keyed update across a formula", x.sheet.raw == expected and "Jo" in got and x.sheet.calculated[4, 6] == 902, got)
        select()
        got = x.do(read={"Venue": "Bay 1"})
        check("the row receipt attributes the owner to the selected key", "Vic" in got and "Jo" not in got and "Owner" in got, got)
        def moved(*args):
            x.sheet.raw[3, 2] = "Bay 3"
            return True
        x.host.approve = moved
        got = x.do(row={"Venue": "Bay 1"}, set={"Fee": 100})
        check("a key moved during confirmation cannot receive the new fee", got.startswith("NO:") and x.sheet.raw[3, 5] == 5, got)
        x.sheet.raw[3, 2] = "Bay 1"
        x.host.approve = lambda *_: False
        x.host.terppilot.goal = "Fill the bond and fee for Bay 1."
        got = x.do(put=[[5, 45]], at="E3")
        check("a misplaced entry across a total formula needs a yes", got.startswith("NO:") and x.sheet.raw == expected, got)
        for key, changes in (({"Venue": "Bay"}, {"Fee": 1}), ({"Site": "Bay 1"}, {"Fee": 1}),
                             ({"Venue": "Bay 8"}, {"Fee": 8, "Total": 7}), ({"Venue": "Bay 1"}, {"Fee": 20, "Missing": 3}),
                             ({"Venue": "Bay 1"}, {"Venue": "Bay 9"})):
            select()
            was = x.sheet.raw.copy()
            got = x.do(row=key, set=changes)
            check("wrong key, header, formula or key rewrite leaves every cell alone", got.startswith("NO:") and x.sheet.raw == was, got)
        x.sheet.raw[4, 2] = "Bay 1"
        got = x.do(row={"Venue": "Bay 1"}, set={"Fee": 88})
        check("duplicate key does not silently edit the first record", got.startswith("NO:") and x.sheet.raw[3, 5] == 5, got)
        x.sheet.raw[4, 2], x.sheet.raw[2, 3] = "Bay 8", "Fee"
        got = x.do(row={"Venue": "Bay 1"}, set={"Fee": 88})
        check("duplicate column does not silently edit either fee", got.startswith("NO:") and x.sheet.raw[3, 5] == 5 and x.sheet.raw[3, 3] == 45, got)
    finally:
        x.close()
    x = Excel([["ID", "Buyer", "Memo"], ["040", " J   Long  ", "one"], ["126", " P  Small ", "two"]])
    x.book.FullName, x.book.Hwnd, x.host.order = "Copy.xlsx", 8, "Make a copy at F1, trim Buyer."
    try:
        x.book.RangeSelection = x.sheet.Range("A1:C3")
        x.host.terppilot.goal = "Clean a copy of the table starting at F1 and make the table headings bold."
        hint = x.o.around()
        check("when bold was requested a pending heading change is visible", "A1:C1" in hint and "not bold" in hint, hint[:220])
        check("the copy destination is distinct from the marked source", "A1:C3" in hint and "destination F1" in hint, hint[:440])
        x.host.terppilot.goal += " Actually copy it to K3 instead."
        check("ambiguous destinations do not advise using the first one", "destination F1" not in x.o.around())
        x.do(look={"bold": True}, at="A1:C1")
        hint = x.o.around()
        check("a bold header isn't called unfinished", "already bold" in hint, hint[:220])
        got = x.do(copy="A1:C3", at="F1", trim="Buyer")
        check("the source heading directs cleanup while copying", x.opened().values((1, 5, 2, 7)) == [["040", "J Long", "one"], ["126", "P Small", "two"]]
              and x.sheet.raw[2, 2] == " J   Long  ", got)
    finally:
        x.close()


def saved_content():
    import io, os, tempfile, zipfile
    from pathlib import Path
    from unittest.mock import patch
    import libre, parts
    def letter(text):
        raw = io.BytesIO()
        with zipfile.ZipFile(raw, "w") as f:
            f.writestr("word/document.xml", f"<document><body><p><t>{text}</t></p></body></document>")
        return raw.getvalue()
    with tempfile.TemporaryDirectory() as folder, patch.object(parts, "FILE", Path(folder) / "private" / "setup.toml"):
        path = Path(folder) / "Letter to Jo.docx"
        before, after = letter("Dear XX"), letter("Dear Jo")
        path.write_bytes(before)
        stamp = path.stat().st_mtime_ns
        doc = types.SimpleNamespace(RuntimeUID="one", getURL=path.as_uri, isModified=lambda: True,
                                    getArgs=lambda: [types.SimpleNamespace(Name="FilterName", Value="Office Open XML Text")])
        def export(url, args):
            from urllib.request import url2pathname
            from urllib.parse import urlsplit
            Path(url2pathname(urlsplit(url).path)).write_bytes(after)
        doc.storeToURL = export
        proof = libre.Save(doc)
        doc.isModified = lambda: False
        for data, delta, accepted in [(after, 0, False), (before, 2, False), (letter("Dear Al"), 2, False),
                                      (b"", 2, False), (b"broken", 2, False), (after, 2, True)]:
            path.write_bytes(data)
            ns = stamp + delta * 10**9
            os.utime(path, ns=(ns, ns))
            check(f"only a newer, intact letter containing the edits counts ({len(data)} bytes, {delta}s)", proof.saved(doc) is accepted)
        doc.RuntimeUID = "two"
        check("a different document cannot confirm the save", not proof.saved(doc))
        check("the original survives outside the delivery folder", [p.read_bytes() for p in parts.FILE.parent.rglob("*.docx")] == [before])
        # Word and Excel go by the same guard: their own "Saved" is not enough
        import office
        class Word:
            ReadOnly, Name = False, "Letter to Jo.docx"
            def __init__(self, writes, full=str(path)): self.Saved, self.writes, self.FullName = False, writes, full
            def Save(self):
                self.Saved = True
                if self.writes is not None: path.write_bytes(self.writes); os.utime(path, ns=(stamp + 9 * 10**9,) * 2)
        for writes, good in ((None, False), (b"", False), (b"broken", False), (after, True)):
            path.write_bytes(before); os.utime(path, ns=(stamp,) * 2)
            try: got = office.stored("Word", Word(writes))
            except office.Trouble as e: got = str(e)
            check(f"Word's own word for it is checked on the disk ({writes and len(writes)} bytes)", (got == "Letter to Jo.docx") is good and (good or got == libre.UNSAVED), got)
        check("and each time the old file was put by first", [p.read_bytes() for p in parts.FILE.parent.rglob("*.docx")] == [before] * 5)
        got = office.stored("Word", Word(None, "https://d.docs.live.net/1/Letter to Jo.docx"))
        check("a file in the cloud: he hears that only Word says so", "as Word says" in got and "could not look" in got, got)


def column_money():
    """The money of a new line is the money of its column, not that of his country."""
    euro = '"\u20ac"#,##0.00'
    x = Excel([["Item", "Amount", "Share"], ["Boat", 540, 0.5], ["Coach", 275, 0.25]])
    try:
        for at in ("B2", "B3"): x.sheet.Range(at).NumberFormat = euro
        for at in ("C2", "C3"): x.sheet.Range(at).NumberFormat = "0.0%"
        x.do(put=[["Race", 120, "=B4/480"]], at="A4")
        check("a line under the table looks like the one above it", (x.sheet.Range("B4").NumberFormat, x.sheet.Range("C4").NumberFormat) == (euro, "0.0%"), (x.sheet.Range("B4").NumberFormat, x.sheet.Range("C4").NumberFormat))
        x.do(put=[["Bus", 80]], at="A5"); x.do(look={"as": "currency", "bold": True}, at="B5")
        check("as currency: that of the column", x.sheet.Range("B5").NumberFormat == euro and x.sheet.Range("B5").Font.Bold, x.sheet.Range("B5").NumberFormat)
    finally:
        x.close()


def one_word_heading():
    """A heading that is a word of the sentence below it can be named all the same. Two alike cannot."""
    import office
    def ask(text, old):
        app = types.SimpleNamespace(text=lambda: list(text), words=lambda i: old, around=lambda i: text[i], drop=lambda i: text.pop(i))
        me = types.SimpleNamespace(spots=lambda app, old: [i for i, p in enumerate(text) if old in p], goal=lambda: "take the Parking section out", styles=lambda app, goal: [])
        question, go = office.Office.doc_remove(me, app, old, {})
        return question.item, go(), text
    text = ["Rehearsals", "Every Wednesday.", "Parking", "Parking is free for members.", "Contact"]
    try: got = ask(text, "Parking")
    except office.Trouble as e: got = str(e)
    check("the heading goes, the sentence stays", got == ("Parking", got[1], ["Rehearsals", "Every Wednesday.", "Parking is free for members.", "Contact"]), got)
    try: got = ask(["Parking", "Parking", "x"], "Parking")
    except office.Trouble as e: got = str(e)
    check("two headings alike are still a question", "there 2 times" in str(got), got)


def dates_of_a_column():
    """A field of a record that takes a date: as a date where the column has dates, as the words where it has words."""
    import datetime as dt
    for others, want in (("7 April 2027", "'10 April 2027"), ("", dt.datetime(2027, 4, 10))):
        x = Excel([["Id", "Name", "Joined"], [1, "Ana", ""], [2, "Bo", others]])
        try:
            x.book.RangeSelection = x.sheet.Range("A1:C3")
            got = x.do(row={"Id": 1}, set={"Joined": "2027-04-10"})
            check(f"a date beside {others!r}", x.sheet.raw.get((2, 3)) == want and (others or x.sheet.Range("C2").NumberFormat == "m/d/yyyy"), (got, x.sheet.raw))
        finally:
            x.close()


def two_files_in_one_job():
    """The rows for the calendar went over those for the tasks, because the wrong window was in front."""
    x = Excel([["Task", "Due"], ["Prune", "7 April 2027"]])
    x.book.FullName, x.book.Path = r"C:\\w\\tasks.xlsx", r"C:\\w"
    try:
        me = x.host.terppilot
        x.do(put=[["Net", "2027-04-10"], ["Weld", "2027-04-17"]], at="A3")
        check("a date is written as the text above it", (x.sheet.raw[3, 2], x.sheet.raw[4, 2]) == ("'10 April 2027", "'17 April 2027"), x.sheet.raw)
        x.sheet.raw.pop((3, 1)); x.sheet.raw.pop((4, 1)); x.sheet.raw.pop((3, 2)); x.sheet.raw.pop((4, 2))
        me.goal = "Put each action from the minutes into tasks.xlsx, and add the dates to calendar.xlsx in the same folder"
        import office, os
        here = os.path.abspath("tasks.xlsx")
        own = office.Excel.on_disk; office.Excel.on_disk = lambda app: here
        me.fetched, me.bars = {here: None, os.path.abspath("calendar.xlsx"): 1.0}, types.SimpleNamespace(barred=lambda kinds: None)
        try:
            got = x.do(put=[["Net", "10 April 2027"], ["Weld", "17 April 2027"]], at="A3")
            check("it hears which file that was", got.startswith("tasks.xlsx: Filled in A3:B4"), got)
            got = x.do(put=[["Bottling", "28 April 2027"], ["Open day", "15 May 2027"]], at="A3")
            check("other rows over its own are questioned", "NO:" in got and "calendar.xlsx" in got and "Net" in got and x.sheet.raw[3, 1] == "Net", got)
            got = x.do(put=[["Net", "11 April 2027"], ["Weld", "17 April 2027"]], at="A3")
            check("a correction of the same rows is not", "NO:" not in got and x.sheet.raw[3, 2] == "'11 April 2027", got)
            got = x.do(put=[["Bottling", "28 April 2027"], ["Open day", "15 May 2027"]], at="A3")
            check("and it is said once only", "NO:" not in got, got)
        finally:
            office.Excel.on_disk = own; me.fetched = {}
    finally:
        x.close()


def tables_in_a_text():
    """A row and a cell of a table in a document. The stand-in keeps the cells as lists; the real Writer was tried by hand, Word was not."""
    import office
    def fresh(): return [[["Kind", "Price"], ["Oak", "58"], ["Elm", "45"], ["Oak bark", "58"]], [["Total", "9"]]]
    def ask(act, what, tables, **step):
        app = types.SimpleNamespace(tables=lambda: tables, grid=lambda t: [list(r) for r in t], new_row=lambda t, n: t.insert(n, [""] * len(t[0])), drop_row=lambda t, n: t.pop(n), cell=lambda t, y, x: (t, y, x),
                                    change=lambda at, v: at[0][at[1]].__setitem__(at[2], v))
        me = types.SimpleNamespace(table_row=office.Office.table_row, line_of=office.Office.line_of)
        try: return getattr(office.Office, act)(me, app, what, step)[1]()
        except office.Trouble as e: return f"NO: {e}"
    t = fresh(); got = ask("doc_row", ["Ash", 75.0], t, after="oak")
    check("a new row goes under the one he means, not under one that only begins alike", t[0][2] == ["Ash", "75"] and len(t[0]) == 5 and t[1] == fresh()[1], (got, t))
    t = fresh(); got = ask("doc_cell", {"row": "Oak", "column": "price"}, t, to=85)
    check("the 58 of that row, not the other one", t[0][1] == ["Oak", "85"] and t[0][3] == ["Oak bark", "58"], (got, t))
    for act, what, step, why in (("doc_row", ["Ash", 1], {}, "2 tables"), ("doc_row", ["Ash"], dict(after="Elm"), "2 columns"), ("doc_row", ["Ash", 1], dict(after="58"), "in 2 rows"), ("doc_row", ["Ash", 1], dict(after="Yew"), "no row"),
                                 ("doc_cell", {"row": "Oak", "column": "Size"}, dict(to=1), "no one column"), ("doc_cell", {"row": "Oak"}, dict(to=1), "which cell"), ("doc_row", ["Ash", "1\n2"], dict(after="Elm"), "one line")):
        t = fresh(); got = ask(act, what, t, **step)
        check(f"table: {why}", got.startswith("NO:") and why in got and t == fresh(), got)
    t = fresh(); got = ask("doc_remove", {"row": "Elm"}, t)
    check("a row goes out, the others stay", [r[0] for r in t[0]] == ["Kind", "Oak", "Oak bark"] and t[1] == fresh()[1], (got, t))
    t = fresh()[1:]; got = ask("doc_row", ["x", 1], t)
    check("nothing goes below the total unasked", "last row is Total" in got and t == fresh()[1:], got)
    app = types.SimpleNamespace(around=lambda r: r)
    look = lambda hits: office.Office.whole_words(types.SimpleNamespace(spots=lambda app, w: hits), app, "Price")
    check("the heading Price, not the start of Prices", look(["Prices are in euro", "Price", "The Price list"]) == ["Price"] and look(["Prices", "The Price list"]) == ["The Price list"] and look(["Prices", "Pricey"]) == ["Prices", "Pricey"])


def displayed_amounts():
    x = Excel([["Item", "Charge"], ["Fee", 41.3], ["Rent", 200]], printed={(2, 2): "41.30", (3, 2): "200"})
    x.book.FullName, x.book.Hwnd = "Bills.xlsx", 5
    try:
        original = x.sheet.raw.copy()
        x.host.terppilot.goal = "Check whether Charge shows two decimal places, leave the sheet alone."
        view, read = x.o.around(), x.do(read="B2:B3")
        for result in (view, read):
            check("check formatting against the actual display, not the stored number", '"B2": "41.30"' in result and '"B3": "200"' in result, result[:330])
        check("asking about decimals is read-only", x.sheet.raw == original and not x.sheet.looks and not x.host.asked)
        x.host.terppilot.goal = "What is the rent?"
        check("an ordinary value read never substitutes the display", "41.30" not in x.do(read="B2:B3"))
    finally:
        x.close()


def repeated_keys():
    x = Excel([["Week", "Unit", "Lead"], [1, "Red", "Kay"], [1, "Blue", "Ed"], [2, "Red", "Kay"], [2, "Blue", "Pat"]])
    x.book.FullName, x.book.Hwnd, x.host.yes = "Team.xlsx", 5, True
    x.book.RangeSelection = x.sheet.Range("A1:C5")
    try:
        initial = x.sheet.raw.copy()
        for key in ({"Week": 2}, {"Unit": "Red"}, {"Unit": "Red", "Week": 3}, {"Unit": "Blue", "unit ": "Blue"}):
            got = x.do(row=key, set={"Lead": "Louis"})
            check("no partial or repeated key can stand for a record", got.startswith("NO:") and x.sheet.raw == initial and not x.host.asked, got)
        got = x.do(row={"Unit": "Red", "Week": 2}, set={"Lead": "Louis"})
        check("two keys identify a single record, not the first row matching either", x.sheet.raw == initial | {(4, 3): "Louis"} and len(x.host.asked) == 1 and "Louis" in got, got)
        got = x.do(read={"Week": 1, "Unit": "Red"})
        check("the same unit on a different week still has its own lead", "Kay" in got and "Louis" not in got, got)
        got = x.do(row={"Unit": "Red", "Week": 2}, set={"Week": 1})
        check("neither part of the composite key may itself be replaced", got.startswith("NO:") and x.sheet.raw[4, 1] == 2, got)
    finally:
        x.close()


def report_period():
    # Some Writer bridges return LF for both a new paragraph and a line break inside a paragraph.
    parts = ["Spring report", "North\nSouth", "Conclusion"]
    def paragraphs():
        pending = list(reversed(parts))
        return stand.bag(hasMoreElements=lambda: bool(pending), nextElement=lambda: stand.bag(
            supportsService=lambda name: name == "com.sun.star.text.Paragraph", getString=lambda value=pending.pop(): value))
    text = stand.bag(getString=lambda: "\n".join(parts), createEnumeration=paragraphs)
    doc = office.Writer(None, stand.bag(getText=lambda: text), None)
    check("Writer keeps a soft line in its own paragraph and exposes later headings", doc.text() == parts, doc.text())
    x = Excel()
    source = stand.Paper()
    source.Content.Text = "Summary\rJanuary collections report\rCurrent totals\r"
    x.opened = lambda: office.Word(source)
    order = "Make a January collections report with a title. User: Actually cover January and February together, including the title."
    steps = [dict(do="doc", add="January collections report", **{"as":"title"})]
    try:
        got = x.o.owes(order, steps, DEVICE)
        check("a stale title outside the first paragraph blocks done", "February" in got and "January" in got, got)
        source.Content.Text = "January and February collections report\rJanuary collections were 3.\r"
        check("a prior month in a comparison is not a stale report title", not x.o.owes(order, steps, DEVICE))
        source.Content.Text = "January collections report\r"
        check("a month in a normal request cannot invent a correction", not x.o.owes("Write a title for the January report with February projections.", steps, DEVICE))
        combined = "Prepare a January collections report. Make the report for both months combined instead, one total per branch."
        got = x.o.owes(combined, steps, DEVICE)
        check("a title that repeats the original order still needs the combined period", "both months" in got and "January" in got, got)
        check("a separate earlier report is not a correction", not x.o.owes(combined.replace("instead", "as well"), steps, DEVICE))
        check("an explicit title exception wins", not x.o.owes(combined + " Leave the title unchanged.", steps, DEVICE))
        check("no inferred complaint about an unnamed title", not x.o.owes(combined.replace("collections", "funding"), steps, DEVICE))
        source.Content.Text = "December and January collections report\r"
        check("a corrected title is no longer owing", not x.o.owes(combined, steps, DEVICE))
    finally:
        x.close()


def note_edits():
    start = "Collect from service desk.  Bring two boxes.\nKeep the stubs."
    x = Excel([["Memo", "Total"], [start, 10]])
    x.book.FullName, x.book.Hwnd = "Runs.xlsx", 57
    x.host.yes = False
    read = lambda: x.opened().values((1, 0, 1, 1))[0]
    try:
        got = x.do(put=[["Due Friday.", 25]], at="A2")
        check("putting one sentence over a whole memo needs consent before either cell is touched",
              x.host.asked and "no" in got and read() == [start, 10], got)
        got = x.do(change="Keep the stubs.", to="Due Friday.", at="A2")
        edited = start.replace("Keep the stubs.", "Due Friday.")
        check("change one sentence without losing spaces, newlines or other fields", read() == [edited, 10], got)
        for word in ("absent", " ", edited):
            got = x.do(change=word, to="X", at="A2")
            check("missing, repeated or whole-cell words cannot silently replace a memo", got.startswith("NO:") and read()[0] == edited, got)
        got = x.do(change="Collect", to="=5", at="A2")
        check("an edit at the start of a note stays literal", read()[0] == edited.replace("Collect", "=5"), got)
        x.sheet.raw[2, 1] = "aaaa"
        got = x.do(change="aaa", to="b", at="A2")
        check("overlapping matches are ambiguous too", got.startswith("NO:") and read()[0] == "aaaa", got)
    finally:
        x.close()


def records():
    note = "On arrival, check with the porter. " * 9 + "Use the west gate."
    rows = [["Contact", "Code", "Memo"], ["Lou", "007", note], ["Kai", "120", "Other"], ["Bea", "035", "South"]]
    x = Excel(rows)
    x.book.FullName, x.book.Hwnd = "Roster.xlsx", 77
    pilot = x.host.terppilot
    read = lambda: x.opened().values((0, 0, 3, 2))
    swap = dict(swap=["A2:C2", "A4:C4"])
    try:
        check("the preview and requested cell both include the end of a note", note in x.o.around() and note in x.do(read="C2"))
        x.host.yes = False
        got = x.do(**swap)
        check("declining the row exchange leaves both records alone", x.host.asked and "no" in got and read() == rows, got)
        x.host.yes = True
        pilot.past.begin()
        got = x.do(**swap)
        moved = read() == [rows[0], rows[3], rows[2], rows[1]]
        check("the two records move intact and the middle stays put", moved, got)
        if moved:
            check("a single undo restores both records", undo.take(pilot, {})[0] and read() == rows)
        got = x.do(copy="A1:C4", at="E1")
        check("copy preserves text IDs and the end of every note", x.opened().values((0, 4, 3, 6)) == rows and read() == rows, got)
        got = x.do(copy="A1:C2", at="A3")
        check("a copy cannot replace an occupied destination", "empty" in got and read() == rows, got)
        got = x.do(sort="Code", down=True, at="A3:C4")
        check("a two-row range is not permission to sort the other records", got.startswith("NO:") and read() == rows, got)
        for bad in (["A2:C2", "A3:B3"], ["A2:C2", "B2:D2"], ["A2:C3", "A3:C4"]):
            check("mismatched or overlapping rows stay put", x.do(swap=bad).startswith("NO:") and read() == rows)
        x.host.approve = lambda *a: x.sheet.raw.update({(2, 3): "Changed"}) or True
        got = x.do(copy="A1:C4", at="J1")
        check("no stale consent for a suggested copy after a record changed", "changed" in got and (1, 10) not in x.sheet.raw, got)
        x.sheet.raw[2, 3] = note
        x.host.approve = lambda *a: x.sheet.raw.update({(4, 3): "East"}) or True
        got = x.do(**swap)
        check("no stale consent after one record changes", "changed" in got and read() == rows[:3] + [["Bea", "035", "East"]], got)
    finally:
        x.close()
    for odd in (dict(hidden=[4]), dict(merged=[(2, 2, 2, 3)]), {}):
        x = Excel(rows, **odd)
        x.book.FullName, x.book.Hwnd, x.host.yes = "Roster.xlsx", 77, True
        if not odd:
            x.sheet.raw[4, 2] = "=B2"
        old = x.sheet.raw.copy()
        got = x.do(**swap)
        check("hidden, merged or formula rows are not rewritten", got.startswith("NO:") and not x.host.asked and x.sheet.raw == old, got)
        x.close()


def picked():
    for headers, row, letter in ((["Tax", "ID", "Item"], [25, 1, "Lamp"], "A"), (["ID", "Tax", "Item"], [1, 25, "Lamp"], "B")):
        x = Excel([headers, row])
        got = x.do(read="Tax")
        check(f"read Tax under {letter} after moving columns", "Tax" in got and "25" in got, got)
        got = x.do(look={"bold": True}, at="tax")
        check(f"format the column headed Tax in {letter}", got == f"Changed how {letter}:{letter} looks.", got)
        got = x.do(read="TAX:TAX")
        check("an explicit column range stays literal", "25" not in got, got)
        x.close()
    x = Excel([["Tax", "Tax"], [5, 7]])
    got = x.do(read="Tax")
    check("ask which Tax column", got.startswith("NO:") and "letter" in got, got)
    x.close()
    x = Excel([["a", 1]], stuck=True)
    got = x.do(put=5, at="B1"); check("cells that cannot be marked are filled in all the same", got == "Filled in B1." and x.sheet.raw[1, 2] == 5, got); x.close()


def busy():
    """Another program's question, a recalculation or a save: Excel turns calls away for a moment. What was turned away did not happen."""
    for name, error in (("a refusal", lambda: Refused(BUSY)), ("a name that it does not know for a moment", lambda: AttributeError("Excel.Application.UsedRange"))):
        x, start, was = Excel([["Item", "Price"], ["Lamp", 40.0]]), time.time(), None; was = x.opened; x.book.Application.Ready = False
        def opened():
            if time.time() - start < .7: raise error()
            return was()
        x.opened = opened; got = x.do(put=5, at="B2"); check(f"busy for a moment ({name}): it waits and does it once", got == "Filled in B2.", got); x.close()
    x = Excel([["a"]]); real = time.monotonic; x.opened = lambda: (_ for _ in ()).throw(Refused(BUSY)); start = time.time(); got = x.do(put=5, at="B2")
    check("busy for longer: he is told what to do", "Finish the cell" in got and time.time() - start < 8, (got, time.time() - start)); x.close()
    x, wrote = Excel([["a"]]), []
    class Once(office.Excel):
        def write(self, box, rows): wrote.append(box); raise Refused(BUSY)
    x.opened = lambda: Once(x.book); got = x.do(put=5, at="B2"); check("turned away while it was writing: it does not begin again", len(wrote) == 1 and got.startswith("NO:"), (wrote, got)); x.close()


def slow():
    """A big file is worked out again after each change, and that can take longer than anybody would wait for an answer."""
    x, ask = Excel([["a"]]), None
    class Slow(office.Excel):
        def write(self, box, rows): time.sleep(1.2); super().write(box, rows)
    x.opened = lambda: Slow(x.book); ask = x.o.ask; x.o.ask = lambda window, f: ask(window, f, .4)
    got = x.do(put=5, at="B2"); check("a change that takes long is waited for, and not said to have failed", got == "Filled in B2.", got); x.close()


def counted():
    """The list he counts into, in an Excel that is saving at that moment, and one that was made where 8,5 is eight and a half."""
    x, turned, wrote = Excel([["Item", "Count"], ["Mugs", 4.0], ["Pens", 9.0]]), [0], []; was = x.opened; x.host.office = x.o; book = count.Book(x.host, DEVICE); book.load()
    def opened():
        turned[0] += 1
        if turned[0] in (1, 2, 4): raise Refused(BUSY)
        return was()
    x.opened = opened; got = said(lambda: book.write(1, 1, "14")); check("a number counted while Excel is busy for a moment goes in", got == "14" and x.sheet.raw[2, 2] == 14, (got, turned))
    class Once(office.Excel):
        def write(self, box, rows): wrote.append(box); raise Refused(BUSY)
    x.opened = lambda: Once(x.book); got = said(lambda: book.write(1, 1, "15")); check("  and one that was turned away while it was written is not written again", len(wrote) == 1 and got.startswith("NO:"), (got, wrote)); x.close()
    for text, n in (("8,5", 8.5), ("1.200,50", 1200.5), ("1,200", 1200), ("$1,200.50", 1200.5), ("14", 14), ("5%", None), ("ill", None), ("", None)): check(f"{text!r} in a list counts as {n}", count.amount(text) == n, count.amount(text))


def abroad():
    """A Google sheet from a country that writes 8,5. There 8.5 is the eighth of May."""
    def typed(texts, want):
        g, out = gdocs.Gdocs(Host()), []; window = types.SimpleNamespace(at=DEVICE.at, body=[], url="https://docs.google.com/spreadsheets/d/abc/edit#gid=0", chord=lambda k: None, chars=lambda text, sure=False, stay=None: out.append(text)); g.lags.append(.01)
        g.kept[77] = gdocs.Gdocs.key(window.url), time.time(), None, types.SimpleNamespace(cells={(n, 0): dict(text=x) for n, x in enumerate(texts)}); getattr(g, "note", lambda *a: None)(g.kept[77][0], g.kept[77][3])
        on = dict(name=None, bar=dict(el=types.SimpleNamespace(CurrentClassName="")), cells=types.SimpleNamespace(CurrentHasKeyboardFocus=True)); g.stay = lambda *a: None; g.type = lambda window, on, text, at: out.append(text); g.shows = lambda on, want=None: ""; g.tour = lambda window, cells, do, leave=None: {at: do(on, at) for at in cells}; g.walk = lambda window, cells, want=None: {at: want[at] for at in cells}
        g.write(window, {(2, n): x for n, x in enumerate(want)}, {(2, n): "" for n in range(len(want))}, {})
        return out
    german = ["Preis", "12,50", "1.200,00 \u20ac", "7"]
    got = typed(german, ["8.5", "-0.25", "12", "A 8.5", "2026-03-31"]); check("numbers go into a sheet that writes 8,5 the way it writes them", got == ["8,5", "-0,25", "12", "A 8.5", "2026-03-31"], got)
    for name, texts in (("one that writes 8.5", ["12.50", "1,200.00", "7"]), ("one that has both", [*german, "3.75"]), ("one with a single such word", ["Page", "3,4"]), ("one that tells nothing", ["Name", "7"]), ("one with thousands", ["1,200", "3,400"])):
        got = typed(texts, ["8.5"]); check(f"  and into {name} as they are", got == ["8.5"], got)
    g, page = gdocs.Gdocs(Host()), lambda *texts: types.SimpleNamespace(cells={(n, 0): dict(text=x) for n, x in enumerate(texts)}); key = "file", "spreadsheets", "0"
    g.note(key, page(*german)); g.note(("file", "spreadsheets", "5"), page("Name", "7")); got = g.local(key, "8.5"); check("  an empty second sheet of that file does not make it forget", got == "8,5", got)
    g.note(key, page("3.75", "2.50")); got = g.local(key, "8.5"); check("  one with points in its numbers does", got == "8.5", got)
    g = gdocs.Gdocs(Host()); window = types.SimpleNamespace(at=DEVICE.at, url="https://docs.google.com/spreadsheets/d/abc/edit#gid=0"); g.whole = lambda *a: types.SimpleNamespace(text=lambda r, c: "#ERROR!")
    plain = said(lambda: g.sums(window, [(2, 1)])); g.commas.add(g.key(window.url)[0]); got = said(lambda: g.sums(window, [(2, 1)]))
    check("a formula that fails there: it says what such a sheet wants", plain == "NO: the formula in B2 gives #ERROR!" and got.startswith(plain) and "want ;" in got, (plain, got))


def quotes():
    for start, end, want in ((0, 5, ["Alpha", "New", "Beta"]), (0, 0, ["Alpha", "Beta", "New"]), (1, 5, ["Alpha", "New", "Beta"])):
        paper = stand.Paper()
        paper.t = [[ch, False, -1] for ch in "Alpha\rBeta\r"]
        paper.Selection.SetRange(start, end)
        doc = office.Word(paper)
        _, write = office.Office(Host()).doc_add(doc, "New", {})
        write()
        check(f"first paragraph, selection {start} to {end}", doc.text() == want, doc.text())
    """Word makes curly quotes and French spaces while he types, and a model writes the plain ones."""
    for app, text in ((office.Word, "It\u2019s \u201cdone\u201d.\rIt's here.\rPrix\u00a0: 5\u00a0\u20ac\r"),):
        paper = stand.Paper(); paper.t = [[ch, False, -1] for ch in text]; host = Host(); o = office.Office(host); native.kind = lambda h: "OpusApp"; office.DOORS["OpusApp"] = lambda line, h: app(paper)
        do = lambda **s: said(lambda: o.serve(dict(do="doc", **s), DEVICE)); now = lambda: "".join(x[0] for x in paper.t)
        got = do(change="It's \"done\"", to="Finished"); check("words with plain quotes are found where curly ones stand", got == "Changed it." and now().startswith("Finished.\r"), (got, now()))
        got = do(change="Prix : 5 \u20ac", to="Prix : 6 \u20ac"); check("  and with plain spaces where they are fixed ones", got == "Changed it." and "6 \u20ac" in now(), (got, now()))
        got = do(look=dict(bold=True), on="It's here"); check("  words that stand there exactly are taken as they are", got == "Changed how it looks.", got)
        paper.t = [[ch, False, -1] for ch in "Don\u2019t. Don't.\rDon\u2019t \u2018x\u2019. don't\r"]
        got = do(change="Don't \u2018x'", to="y"); check("  mixed ones too", got == "Changed it." and "\ry. don't" in now(), (got, now()))
        got = do(change="nowhere's", to="y"); check("  what is not there is still not there", "is not in the text" in got, got); o.close()
    native.kind = lambda h: "XLMAIN"


def many_matches():
    for n in (1000, 1001):
        text = "cat " * n + "\r"
        paper = stand.Paper()
        paper.t = [[ch, False, -1] for ch in text]
        doc = office.Word(paper)
        got = said(lambda: office.Office(Host()).doc_change(doc, "cat", dict(to="dog", all=True)))
        ok = len(got) == 2 and callable(got[1]) if n == 1000 else isinstance(got, str) and "more than 1000" in got
        check(f"count all {n} matches or stop before changing anything", ok and paper.Content.Text == text)
    o = office.Office(Host())
    text = "a\u2019b " * 501 + "a\u2018b " * 500 + "\r"
    paper.t = [[ch, False, -1] for ch in text]
    got = said(lambda: o.doc_change(doc, "a'b", dict(to="dog", all=True)))
    check("count the different curly quotes together", isinstance(got, str) and "more than 1000" in got and paper.Content.Text == text)
    for old, text in (("a" * 201, "a" * 401), ("a" * 201, "a" * 402), ("a" * 200 + "b", "a" * 201 + "b")):
        paper.t = [[ch, False, -1] for ch in text + "\r"]
        _, change = o.doc_change(doc, old, dict(to="x", all=True))
        with doc.turn("Replace"):
            change()
        check("only whole non-overlapping matches of a long phrase", paper.Content.Text == text.replace(old, "x") + "\r")
        check("undo the long replacement", doc.back("Replace", doc.kept()) and paper.Content.Text == text + "\r")
    with doc.turn("Write"):
        paper.Content.InsertAfter("more")
    kept = doc.kept()
    paper.keep()
    paper.t[0][1] = True
    check("a formatting-only change of his stays", not doc.back("Write", kept) and paper.t[0][1])


def numbers():
    same = across.alike
    for a, b in (("1200", "1,200.00"), ("8.5", "8,5"), ("0,5", "0,50"), ("1.200,00", "1200,00"), ("1,200", "$1,200.00"), ("1.200,50 \u20ac", "1200.5"), ("1,00,000", "100000"), ("-3,5", "-3.50"), ("0,500", "0.5")): check(f"{a} is {b}", same(a, b) and same(b, a))
    for a, b in (("8,5", "85"), ("1,25", "125"), ("5%", "5"), ("1,200", "1.2"), ("1.200", "1200"), ("12.05.2024", "12.5"), ("0,5", "5"), ("0,500", "500")): check(f"{a} is not {b}", not same(a, b) and not same(b, a))
    check("0012 is not 12", not same("0012", "12"))
    for want, seen, ok in (("3,5", 35, False), ("+3,5", "35", False), ("3,5", "3.50", True), ("3,5", "'3,5", True),
                           ("3,5 €", "€3.50", True), ("3,5 €", "$3.50", False), ("1,200", "1200", True), ("1,200", "1.2", False)):
        for old in ("", seen):
            missed = office.Office.missing([[office.cooked(want)]], [[old]], [[seen]], [[want]])
            check(f"{want!r} read as {seen!r}, previously {old!r}", missed == ([] if ok else [(0, 0)]))


def fit_undo():
    widths = {2: 9., 3: 13.}

    class Columns(stand.Cells):
        @property
        def ColumnWidth(self): return widths[self.Column]
        @ColumnWidth.setter
        def ColumnWidth(self, value): widths[self.Column] = value
        def AutoFit(self):
            for i in range(self.Column, self.Column + self.Columns.Count):
                widths[i] = 17. + i

    book = stand.Book()
    sheet = book.ActiveSheet
    original = sheet.Range
    sheet.Range = lambda at: Columns(sheet, *original(at).box)
    app = office.Excel(book)
    for moved in (False, True):
        with app.turn("Fit"):
            app.look("B2:C3", {"width": "fit", "bold": True})
        kept = app.kept()
        check("each column fitted", widths == {2: 19., 3: 20.} and app.get("B2", "bold"))
        if moved:
            widths[2] = 27.
        import json
        undone = app.back("Fit", office.Excel.unpack(json.loads(json.dumps(office.Excel.pack(kept)))))
        if moved:
            check("leave the new width and bold alone", not undone and widths == {2: 27., 3: 20.} and app.get("B2", "bold"))
        else:
            check("undo both widths and bold", undone and widths == {2: 9., 3: 13.} and not app.get("B2", "bold"))


def mixed_look():
    fit_undo()
    for size, mixed, change in ((400, True, True), (401, False, True), (401, True, False)):
        x = Excel([["Item", "Quantity"], ["Apples", 2]])
        if mixed:
            x.sheet.looks[2, 2] = dict(FontBold=True)
        at = f"B2:B{size + 1}"
        got = x.do(look=dict(italic=True, bold=True), at=at)
        if change:
            check(f"can format {size} cells when undo fits", got.startswith("Changed how") and x.sheet.looks[3, 2]["FontBold"], got)
        else:
            check("no partial change when undo will not fit", "undo" in got and x.sheet.looks == {(2, 2): dict(FontBold=True)}, got)
        x.close()


def total_bounds():
    mixed_look()
    for rows in ([["Item", "Price"]], [["Item", "Price"], [None, None], ["Lamp", 40]]):
        x = Excel(rows)
        got = x.do(total="Price", **{"as": "count"})
        check("no circular count below a heading with no rows", got.startswith("NO:") and x.sheet.raw.get((2, 2)) in (None, ""), got)
        x.close()
    x = Excel([["Item", "Price"], ["Lamp", 40]])
    got = x.do(total="Price", **{"as": "count"})
    check("a single row can be counted", x.sheet.raw.get((3, 2)) in ("=COUNT(B2:B2)", "=COUNT(B2)"), got)
    x.close()
    for text in ("USD 12.50", "12.50 usd", "EUR 1.234,56", "CHF 1'123.45", "CAD 15", "12.50 €", "US$12", "15 zł"):
        x = Excel([["Item", "Price"], ["A", 10], ["B", text], ["C", 20]])
        got = x.do(total="Price")
        check(f"text price {text} is named before a total", got.startswith("NO:") and "B3" in got and "text" in got and (5, 2) not in x.sheet.raw, got)
        x.close()
    for formula in ('=SUMIF(A2:A3,"A",B2:B3)', '=SUMIFS(B2:B3,A2:A3,"B")', '=COUNTIF(B2:B3,">5")', '=MAX(B2:B3)', '=COUNT(B2:B3)'):
        x = Excel([["Item", "Price"], ["A", 10], ["B", 20], ["Group", formula], ["C", 30]])
        got = x.do(total="Price")
        check(f"no double count of {formula}", got.startswith("NO:") and "B4" in got and (6, 2) not in x.sheet.raw, got)
        x.close()
    for text in ("Item 5", "USD", "N/A"):
        check(f"ordinary text {text} is not a price", not office.NUMBER_TEXT.fullmatch(text))
    check("a conditional sum on a different sheet is not this column's total",
          not office.overlaps('=SUMIF(Other!A2:A3,"A",Other!B2:B3)', (1, 1, 4, 1), "Data"))
    for formula in ("=MAX(B2:B3)", "=COUNT(B2:B3)"):
        x = Excel([["Item", "Price"], ["A", 10], ["B", 20], ["", formula]])
        got = x.do(total="Price")
        check(f"existing {formula} stays alone", "already" in got and (5, 2) not in x.sheet.raw, got)
        x.close()
    x = Excel([["Item", "Price"], ["A", 10], ["B", 20]])
    for at in ("A2:A3", "A2:B2", "A2:A2"):
        before = dict(x.sheet.raw)
        got = x.do(put=[[1, 2], [3, 4]], at=at)
        check(f"no writes past {at}", got.startswith("NO:") and "outside" in got and x.sheet.raw == before, got)
    got = x.do(put=[[1, 2], [3, 4]], at="A4:B5")
    check("an exact rectangle still fits", got == "Filled in A4:B5." and x.sheet.raw[5, 2] == 4, got)
    x.close()


def times():
    x = Excel([[dt.datetime(1899, 12, 30, 8, 30), dt.datetime(2026, 3, 2, 8, 30), dt.datetime(2026, 3, 2)]])
    got = office.Excel(x.book).values((0, 0, 0, 2)); check("a time of day is told as a time, not as a day in 1899", got == [["08:30", "2026-03-02 08:30", "2026-03-02"]], got); x.close()


def sort_dates():
    """Dates in two orders or numbers kept as text must not be silently mis-sorted."""
    for label in ("  Total", "Totals", "Grand Total", " Grand   Totals: ", " Summe ", "Subtotal", "Total Points"):
        x = Excel([["Team", "Points"], ["Blue", 3], ["Red", 8], ["Green", 5], [label, 16]])
        got = x.do(sort="Points", down=True)
        check(f"keep {label!r} below a descending sort", [x.sheet.raw[i, 1] for i in range(2, 6)] == ["Red", "Green", "Blue", label], got)
        x.close()
    for label in ("Total Energy", "Blue Total", "Average Joe", "Totally Blue"):
        x = Excel([["Team", "Points"], ["Blue", 3], ["Red", 8], ["Green", 5], [label, 12]])
        got = x.do(sort="Points", down=True)
        check(f"sort the last team named {label!r}", [x.sheet.raw[i, 1] for i in range(2, 6)] == [label, "Red", "Green", "Blue"], got)
        x.close()
    for label, value, cases in (
            ("Date", dt.datetime(2026, 3, 4), ["March 3", "3 Mar 2026", "2026-01-01T09:30:00Z"]),
            ("Price", 10, ["1e3", "-2.5E-4", "1/2", "5+", "<5"])):
        for text in cases:
            for down in (False, True):
                x = Excel([["Item", label], ["A", value], ["B", "'" + text], ["C", value]])
                old = dict(x.sheet.raw)
                got = x.do(sort=label, down=down)
                check(f"{text} mixed with {label}, descending={down}",
                      got.startswith("NO:") and "B3" in got and not x.sheet.Sort.applied and x.sheet.raw == old, got)
                x.close()
    for label, rows, col, needle in (
            ("one text date among real dates", [["Item", "Date"], ["A", dt.datetime(2026, 3, 4)], ["B", "25/03/2026"], ["C", dt.datetime(2026, 4, 1)], ["D", dt.datetime(2026, 2, 10)]], "Date", "B3"),
            ("half real dates, half text dates", [["Item", "Date"], ["A", dt.datetime(2026, 3, 4)], ["B", "25/03/2026"]], "Date", "B3"),
            ("text dates with blank rows", [["Item", "Date"], ["A", "25/03/2026"], ["B", ""], ["C", "02/04/2026"], ["D", ""]], "Date", "text"),
            ("ISO text date among real dates", [["Item", "Date"], ["A", dt.datetime(2026, 3, 4)], ["B", "'2026-02-10"], ["C", dt.datetime(2026, 4, 1)]], "Date", "B3"),
            ("unpadded ISO text dates", [["Item", "Date"], ["A", "'2026-10-1"], ["B", "'2026-3-4"]], "Date", "text"),
            ("text number among real numbers", [["Item", "Price"], ["Desk", 250.0], ["Rug", 120.0], ["Lamp", "'40"]], "Price", "B4")):
        x = Excel(rows); old = dict(x.sheet.raw)
        got = x.do(sort=col)
        check(f"{label}: refuses before sorting", got.startswith("NO:") and needle in got and not x.sheet.Sort.applied and x.sheet.raw == old, (got, x.sheet.Sort.applied, x.sheet.raw))
        x.close()

    for label, rows, col, want in (
            ("all real dates", [["Item", "Date"], ["A", dt.datetime(2026, 3, 4)], ["B", dt.datetime(2026, 2, 10)], ["C", dt.datetime(2026, 4, 1)]], "Date", ["B", "A", "C"]),
            ("zero-padded ISO text dates", [["Item", "Date"], ["A", "'2026-03-04"], ["B", "'2026-01-15"], ["C", "'2026-02-10"]], "Date", ["B", "C", "A"]),
            ("numbers with a word like tbd", [["Item", "Price"], ["Desk", 250.0], ["Rug", "tbd"], ["Lamp", 40.0]], "Price", ["Lamp", "Desk", "Rug"]),
            ("text codes", [["Item", "Code"], ["Desk", "'007"], ["Rug", "'002"], ["Lamp", "'012"]], "Code", ["Rug", "Desk", "Lamp"])):
        x = Excel(rows)
        got = x.do(sort=col)
        order = [x.sheet.raw[r, 1] for r in range(2, len(rows) + 1)]
        check(f"{label}: still sorts", got.startswith("Sorted ") and order == want, (got, order))
        x.close()

    x = Excel([["Item", "Date"], ["A", dt.datetime(2026, 3, 4)], ["B", dt.datetime(2026, 2, 10)], ["C", dt.datetime(2026, 4, 1)]])
    x.sheet.Sort.Apply = lambda: None
    got = x.do(sort="Date")
    check("a date sort that fails to reorder rows is caught", got.startswith("NO:") and "not come out sorted" in got, got)
    x.close()


def drafting():
    import reflex
    x = Excel()
    source = stand.Paper()
    source.Content.Text = "Scope: Build two lamps.\rPrice: TBD\rDelivery: Friday.\r"
    x.opened = lambda: office.Word(source)
    try:
        for words, act in [
            ("Make a one-page offer from these notes", "offer"), ("turn this into five slides", "slides"),
            ("make the headings the same", "headings"), ("shorter", "shorter"),
            ("Don't shorten this", None), ("make an offer and send it", None),
            ("make a five page offer", None), ("change slide 3", None), ("Are the headings the same?", None),
            ("Make a single-page proposal from my upholstery notes for the spring job", "offer"),
            ("Build five slides about the rooftop project from the notes in Writer", "slides"),
            ("Make all the section headings in our funding proposal look identical", "headings"),
            ("Tighten up the writing in the proposal but keep the figures", "shorter"),
            ("Make the table shorter", None), ("Please don't make the headings uniform", None),
            ("Shorten the proposal then send it", None), ("Make the headings the same except the introduction", None),
            ("Why would you make five slides from this?", None), ("Use three slides instead of five slides", None), ("make three slides from this", "slides"), ("turn this into minutes", "minutes"), ("make slide 3 punchier", None), ("summarize this in word", "summary"),
            ("Make a one-page proposal with a new price of $320", None),
            ("Use my prep notes and make a one-page offer that I can send later", "offer"),
            ("Make a one-page offer then send the draft to me", None),
            ("Make a one-page offer I can send, and email your own copy", None),
            ("Tighten this proposal and don't change the amounts", "shorter"),
            ("Don't tighten this proposal or change any amounts", None),
            ("Make a one-page proposal and change the deadline", None),
            ("I have a draft with five slides", None),
            ("Make slide five taller", None),
            ("Can you make the headings match and shorten the document?", None),
            ("Read the notes and make a one-page offer for management review", "offer"),
            ("Turn this into five slides for the design review", "slides"),
            ("Review a one-page offer", None),
            ("These headings match each other", None),
            ("Make the headings of this one page offer uniform", "headings"),
        ]:
            step = x.o.quick(reflex.plain(words), DEVICE) or {}
            check(words, step.get("draft") == act, step)
        import briefing
        for words, n in [("Move a copy of the graph in the expenses spreadsheet onto slide three", 3),
                         ("Take the chart from the spreadsheet and put it on slide three", 3),
                         ("Delete the chart from the spreadsheet and put it on slide three", None),
                         ("Take the chart from the sheet and put it on slide three then share the deck", None),
                         ("Put the chart on slide three and slide four", None),
                         ("Put the second chart from the workbook on slide three", None),
                         ("Put the chart on slide three and merge these files", None)]:
            parsed = briefing.request(reflex.plain(words)) or {}
            check(words, parsed.get("slide") == n, parsed)
        x.host.terppilot.goal = "read my notes"
        check("a step from notes cannot authorize a change", "ask directly" in said(lambda: x.o.serve(dict(do="doc", draft="shorter"), DEVICE)))
        x.host.terppilot.goal = ""
        check("empty user goal cannot authorize a new file", "ask directly" in said(lambda: x.o.serve(dict(do="doc", draft="slides"), DEVICE)))
        check("no broken negation", briefing.concise("We do not promise a refund of $80.") == "We do not promise a refund of $80.")
        check("keep the deadline and price", briefing.concise("In order to save $80, arrive by Monday.") == "To save $80, arrive by Monday.")
    finally:
        x.close()


def layout():
    import pageproof, pdf_pages, tempfile
    from pathlib import Path
    # PDF letter bounds, in points, in reading order. One bad page invalidates the entire deck.
    line = [(20, 32, 60, 18, "A"), (32, 44, 60, 18, "B")]
    pageproof.inspect(line, 100, 100, 12, 1)
    for what, bad in [("right", (98, 107, 35, 18, "C")), ("bottom", (20, 32, 1, 18, "C")),
                      ("tiny", (20, 32, 40, 6, "C")), ("overprint", (22, 34, 60, 18, "C")),
                      ("lines cross", (28, 40, 55, 18, "C"))]:
        got = said(lambda: pageproof.inspect(line + [bad], 100, 100, 12, 4))
        check(f"refuse {what} on page four", isinstance(got, str) and got.startswith("NO:") and "4" in got, got)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "slides.pdf"
        title = pdf_pages.text((35, 700, "First slide", 25))
        body = pdf_pages.text((35, 680, "Price $120", 21))
        def render(second):
            path.write_bytes(pdf_pages.pdf([(title, []), (second, [])]))
            return said(lambda: pageproof.check(path, [["First slide"], ["Price $120"]], True, False))
        check("read both pages of the actual PDF", isinstance(render(body), list))
        for why, content in (("lost digit", body.replace("120", "12")), ("painted twice", body + body),
                             ("too small", body.replace("21 Tf", "8 Tf")), ("outside", body.replace("35 680", "590 680"))):
            got = render(content)
            check(f"a good first slide does not hide a bad second slide: {why}", isinstance(got, str) and got.startswith("NO:") and "2" in got, got)
        got = said(lambda: pageproof.check(path, [["First slide"]], False, True))
        check("a one-page offer must not spill onto another page", isinstance(got, str) and "2 pages" in got, got)
        broken = pdf_pages.text(*[(100, 660 - i * 30, c, 20) for i, c in enumerate("Expense")])
        path.write_bytes(pdf_pages.pdf([(broken, [])]))
        got = said(lambda: pageproof.check(path, [["Expense"]], True, False, table=(1, [["Expense"]])))
        check("the letters are present but the table heading wrapped one letter per line",
              isinstance(got, str) and got.startswith("NO:") and "column" in got, got)


def currencies():
    import workbook as wb
    table = lambda other: wb.Table((0, 0, 2, 3), [["Customer", "Balance", "Currency", "Date"], ["Ada", 10, "USD", "2026-01-02"], ["Bo", 9, other, "2026-01-03"]])
    for ask in (lambda t: t.debtor(), lambda t: t.months()):
        check("dollars and euros are not added up", "more than one currency" in str(said(lambda: ask(table("EUR")))))
        check("one currency is", "NO:" not in str(said(lambda: ask(table("usd")))))


def invoices():
    rows = [["Customer", "Date", "Amount", "Paid", "Due Date"], ["  Ada   Lee", "2024-02-28", 120, 40, "2024-03-01"],
            [None] * 5, ["Ben", "2025-02-10", 135, 0, "2099-01-01"], ["Ada Lee", "2024-02-29", 90, 0, "2024-03-03"],
            ["Cy", "2024-03-01", 900, 900, "2024-03-10"]]
    x = Excel(rows)
    x.sheet.raw.update({(1, 7): "Customer", (1, 8): "Balance", (2, 7): "Wrong", (2, 8): 99999})
    x.book.RangeSelection = x.sheet.Range("A1:E6")
    def ask(text):
        x.host.terppilot.past.begin()
        step = x.o.quick(text, DEVICE)
        if step and "draft" in step:
            x.host.terppilot.goal = text
        return said(lambda: x.o.serve(step, DEVICE) or x.o.last) if step else ""
    try:
        got = ask("who owes us the most")
        check("groups unpaid balances across gaps, inside the marked table only", "Ada Lee" in got and "170" in got, got)
        x.host.terppilot.goal = "flag the ones over thirty days late"; got = ask("highlight everything overdue"); x.host.terppilot.goal = ""
        check("another limit is not answered with every overdue row", "NO:" in got and "another limit" in got and x.sheet.Range("A2").Interior.Pattern == -4142, got)
        got = ask("highlight everything overdue")
        check("only outstanding, past due rows highlighted", "2 rows" in got and x.sheet.Range("A2").Interior.Color == x.sheet.Range("E5").Interior.Color != x.sheet.Range("A6").Interior.Color, got)
        back = undo.take(x.host.terppilot, {})
        check("one undo restores both highlights", back and back[0] and all(x.sheet.Range(at).Interior.Pattern == -4142 for at in ("A2", "E5", "A6")), back)
        x.sheet.raw[2, 2] = "03/04/2024"
        got = ask("sum this by month")
        check("ambiguous text date names the cell, no guessed month", "B2" in got and "NO:" in got, got)
        x.sheet.raw[2, 2] = "2024-02-28"
        x.sheet.raw[4, 3] = "135 dollars"
        got = ask("sum this by month")
        check("no silent omission of a text amount", "C4" in got and "NO:" in got, got)
        x.sheet.raw[4, 3] = 135
        x.sheet.raw[1, 10] = "=SUM(C2:C6)"
        x.book.RangeSelection = x.sheet.Range("J1")
        got = ask("explain this formula")
        check("explains the live cell and its result", "C2:C6" in got and "1245" in got.replace(",", ""), got)
        x.sheet.raw[1, 10] = "=WEBSERVICE(A2)"
        got = ask("fix this formula")
        check("never guesses a repair for an external function", "NO:" in got and x.sheet.raw[1, 10] == "=WEBSERVICE(A2)", got)
    finally:
        x.close()


for part in (drafting, layout, currencies, invoices, merged, filtered, sort_visibility, forms, sheets, workbook, records, handoff, note_edits, named_records, repeated_keys, displayed_amounts, column_money, one_word_heading, tables_in_a_text, two_files_in_one_job, dates_of_a_column, saved_content, report_period, picked, busy, slow, counted, abroad, quotes, many_matches, numbers, times, total_bounds, sort_dates):
    try: part()
    except Exception as e: check(f"{part.__name__} ran to its end", False, e)
print(f"{sum(good)}/{len(good)}"); sys.stdout.flush(); raise SystemExit(not all(good))
