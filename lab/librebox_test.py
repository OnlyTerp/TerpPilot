"""LibreOffice asks "Keep the file's format?" while its document is saved. Only that question is answered for him, and only with the format the file already has.

    python lab/librebox_test.py
"""
import testpc          # also when run as a file
import sys
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import asking, knobs, libre, page

BAD, PRESSED, HALTS = [], [], []
WINDOW = Fake(at={"window_id": 7})


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else f"| {more}")
    if not ok: BAD.append(what)


def box(text, *buttons, edit=False, off=()):
    """A dialog, as Windows tells about it."""
    rows = [Fake(CurrentControlType=50020, CurrentName=text)] + [Fake(CurrentControlType=50000, CurrentName=b, CurrentIsEnabled=b not in off) for b in buttons] + [Fake(CurrentControlType=50004, CurrentName="")] * edit
    page.client = lambda: Fake(CreateTrueCondition=lambda: None, ElementFromHandle=lambda h: Fake(FindAll=lambda *a: Fake(Length=len(rows), GetElement=rows.__getitem__)))


def answers(ext=".xlsx", standing=(70,)):
    PRESSED.clear(); HALTS.clear(); asking.beside = lambda tops: list(standing) if tops == [7] else []
    return libre.answer_format(lambda: HALTS.append(1), WINDOW, 70, ext), list(PRESSED)


knobs.invoke = lambda e: PRESSED.append(e.CurrentName)
KEEP = "This document may contain formatting or content that cannot be saved in the currently selected file format “Excel 2007-365 (*.xlsx)”.\nUse the default ODF file format to be sure that the document is saved correctly."
box(KEEP, "Use Excel 2007-365 Format", "Use ODF Format", "Cancel")
got = answers(); check("the one question about the format: the format the file has", got == (True, ["Use Excel 2007-365 Format"]), got); check("  after a last look whether he said stop", HALTS == [1], HALTS)
got = answers(standing=(70, 71)); check("a second dialog came up: nothing is pressed", got == (False, []), got)
box("The file already exists. Do you want to overwrite it?", "Yes", "No"); got = answers(); check("overwriting is his to say", got == (False, []), got)
box(KEEP, "Use Excel 2007-365 Format", "Use ODF Format", edit=True); got = answers(); check("a dialog with a box to type into is another one", got == (False, []), got)
box(KEEP, "Use Excel 2007-365 Format", "Use ODF Format", off=("Use Excel 2007-365 Format",)); got = answers(); check("a button that is gray is not pressed, and the other one neither", got == (False, []), got)
asking.beside = lambda tops: [70] if tops == [7] else []; check("the dialogs of this document are looked for at its own window", libre.questions(WINDOW) == [70])
print(f"{len(BAD)} failed" if BAD else "all good"); sys.exit(bool(BAD))
