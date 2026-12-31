"""Inspect the program's own PDF, not an estimate based on character counts."""
import re
import tempfile
import time
from pathlib import Path

import office
import pdfpage
from pc import Trouble

DRAFTS = Path.home() / "TerpPilot Drafts"
LEAST = 12, 9                   # points of the smallest letters on a slide, and on paper


class Unfit(Trouble):
    """The rendering shows a fault. Fewer words may mend it."""


def inspect(chars, width, height, minimum, page):
    """Glyph advances and baselines in PDF points. Sweep just the lines near this glyph."""
    active = []
    for left, right, base, size, letter in sorted(chars, key=lambda c: -c[2]):
        if not letter.strip():
            continue
        if size < minimum - .1:
            raise Unfit(f"the text on page {page} is too small ({size:.1f} points)")
        if not (0 <= left <= right <= width and .2 * size <= base <= height - .75 * size):
            raise Unfit(f"text runs off page {page}")
        # Adjacent letters can kern. Different lines, or glyphs painted over each other, cannot.
        active = [a for a in active if a[2] - base < .75 * size + .15 * a[3]]
        for x, end, y, high in active:
            crossing = min(right, end) - max(left, x)
            if crossing > min(.7 * min(right - left, end - x), (.26 if y - base < .25 * min(size, high) else .08) * min(size, high)):
                raise Unfit(f"text overlaps on page {page}")
        active.append((left, right, base, size))


def compact(text):
    return re.sub(r"[\s\u00ad]+", "", pdfpage.flat(text))


def contains(shown, wanted, where):
    """shown: the same page read in several ways, line by line across it and in the order in which it was painted. Two columns can be read only the second way."""
    ways = [compact(t) for t in shown]
    for s in sorted(wanted, key=len, reverse=True):
        word = compact(s)
        if not word:
            continue
        if not any(word in t for t in ways):
            raise Unfit(f"some text is missing from {where}: {s[:50]!r}. Check the layout before using it")
        ways = [t.replace(word, "\0", 1) for t in ways]


def check(path, expected, slides, single, charts=(), table=None):
    """Expected: text groups per slide or a single group across the Writer pages. Gives how far down each page is filled."""
    import pypdf
    with path.open("rb") as file:
        doc = pypdf.PdfReader(file)
        count = len(doc.pages)
        if not count or single and count != 1 or slides and count != len(expected):
            raise Unfit(f"the render has {count} pages instead of {len(expected)}")
        rendered, bottoms = [], []
        for n, page in enumerate(doc.pages, 1):
            ink = pdfpage.Print(page, doc)
            if time.perf_counter() > ink.end:
                raise Trouble(f"I could not check all of page {n}")
            size = LEAST[0] if slides and n not in charts else 10 if slides else LEAST[1]
            inspect(ink.chars, float(page.cropbox.width), float(page.cropbox.height), size, n)
            bottoms.append(max((1 - (y - .25 * size) / float(page.cropbox.height) for _, _, y, size, s in ink.chars if s.strip() and (slides or y > .085 * float(page.cropbox.height))), default=0))
            shown = "\n".join(pdfpage.spelt(row) for row in ink.rows)
            painted = "".join(c[4] for c in ink.chars)
            if slides:
                if table and n == table[0]:
                    # Removing all whitespace would make a column one character
                    # wide look correct. Require each word on one printed line.
                    lines = [compact(line) for line in shown.splitlines()]
                    for row in table[1]:
                        for cell in row:
                            if any(not any(compact(word) in line for line in lines) for word in cell.split()):
                                raise Unfit(f"a table column on slide {n} is too narrow")
                contains((shown, painted), expected[n - 1], f"slide {n}")
            else:
                rendered.append((shown, painted))
        if not slides:
            contains(["\n".join(way) for way in zip(*rendered)], expected[0], "the rendered pages")
    return bottoms


def options(app, **settings):
    return [app.struct("beans.PropertyValue", Name=name, Value=value) for name, value in settings.items()]


def deck_pdf(app, path):
    """An independent copy, including unsaved edits in this presentation."""
    if isinstance(app, office.Impress):
        app.doc.storeToURL(path.as_uri(), options(app, FilterName="impress_pdf_Export", Overwrite=True))
    else:
        app.doc.SaveCopyAs(str(path), 32)     # ppSaveAsPDF


def render(app, expected, slides=False, single=False, chart=None, table=None):
    """An export does not save or change the location of an open document."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "check.pdf"
        if slides:
            deck_pdf(app, path)
        elif isinstance(app, office.Libre):
            app.doc.storeToURL(path.as_uri(), options(app, FilterName="writer_pdf_Export"))
        else:
            app.doc.ExportAsFixedFormat(str(path), 17)    # wdExportFormatPDF
        if not path.is_file():
            raise Trouble("the program did not render the draft")
        return check(path, expected, slides, single, {chart} if chart else (), table)


# ---- a draft on the disk -------------------------------------------------------------
def export(app, path, pdf, slides, kind=None):
    """kind: another format than PDF, for LibreOffice. How his own program shows this file, as a PDF. It is opened out of sight, for reading only, without macros or links."""
    if isinstance(app, office.Libre):
        flags = options(app, Hidden=True, ReadOnly=True, MacroExecutionMode=0, UpdateDocMode=0)
        doc = app.made.createInstance("com.sun.star.frame.Desktop").loadComponentFromURL(path.as_uri(), "_blank", 0, flags)
        if not doc:
            raise Trouble("I could not open the draft to check it")
        try:
            doc.storeToURL(pdf.as_uri(), options(app, FilterName=kind or ("impress_pdf_Export" if slides else "writer_pdf_Export")))
        finally:
            doc.close(True)
    elif slides:
        doc = office.late.Dispatch("PowerPoint.Application").Presentations.Open(str(path), True, False, False)
        try:
            doc.SaveCopyAs(str(pdf), 32)        # ppSaveAsPDF
        finally:
            doc.Close()
    else:
        doc = office.late.Dispatch("Word.Application").Documents.Open(str(path), False, True, False, Visible=False)
        try:
            doc.ExportAsFixedFormat(str(pdf), 17)       # wdExportFormatPDF
        finally:
            doc.Close(False)
    if not pdf.is_file():
        raise Trouble("the program did not render the draft")


def copied(app, path):
    """The slides in front as they are now, saved or not, as another file."""
    if isinstance(app, office.Libre):
        app.doc.storeToURL(path.as_uri(), options(app, FilterName="Impress MS PowerPoint 2007 XML"))
    else:
        app.doc.SaveCopyAs(str(path), 24)       # ppSaveAsOpenXMLPresentation


def opened(app, path, slides):
    """The draft in front of him. Gives the document."""
    if isinstance(app, office.Libre):
        doc = app.made.createInstance("com.sun.star.frame.Desktop").loadComponentFromURL(path.as_uri(), "_blank", 0, [])
    else:
        prog = office.late.Dispatch("PowerPoint.Application" if slides else "Word.Application")
        prog.Visible = True
        doc = (prog.Presentations if slides else prog.Documents).Open(str(path))
        doc.Saved = True                        # Word counts the fields it worked out while opening
    if not doc:
        raise Trouble("the draft is saved, but the program did not open it")
    return doc


def clean(app):
    """Nothing was written into it since it was opened or saved."""
    return not app.doc.isModified() if isinstance(app, office.Libre) else bool((app.book if hasattr(app, "sheet") else app.doc).Saved)


def shut(doc, libre):
    """Closes a draft, unless he wrote something into it. One that he has closed already counts as closed."""
    try:
        if doc.isModified() if libre else not doc.Saved:
            return False
        doc.close(True) if libre else doc.Close()
    except (AttributeError, office.pythoncom.com_error):
        pass
    return True
