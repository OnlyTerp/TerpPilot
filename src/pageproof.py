"""Inspect the program's own PDF, not an estimate based on character counts."""
import re
import tempfile
import time
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import office
import pdfpage
from pc import Trouble

DRAFTS = Path.home() / "TerpPilot Drafts"


def inspect(chars, width, height, minimum, page):
    """Glyph advances and baselines in PDF points. Sweep just the lines near this glyph."""
    active = []
    for left, right, base, size, letter in sorted(chars, key=lambda c: -c[2]):
        if not letter.strip():
            continue
        if size < minimum - .1:
            raise Trouble(f"the text on page {page} is too small ({size:.1f} points)")
        if not (0 <= left <= right <= width and .2 * size <= base <= height - .75 * size):
            raise Trouble(f"text runs off page {page}")
        # Adjacent letters can kern. Different lines, or glyphs painted over each other, cannot.
        active = [a for a in active if a[2] - base < .75 * size + .15 * a[3]]
        for x, end, y, high in active:
            crossing = min(right, end) - max(left, x)
            if crossing > min(.7 * min(right - left, end - x), (.26 if y - base < .25 * min(size, high) else .08) * min(size, high)):
                raise Trouble(f"text overlaps on page {page}")
        active.append((left, right, base, size))


def compact(text):
    return re.sub(r"[\s\u00ad]+", "", pdfpage.flat(text))


def contains(shown, wanted, where):
    text = compact(shown)
    for s in sorted(wanted, key=len, reverse=True):
        word = compact(s)
        if not word:
            continue
        if word not in text:
            raise Trouble(f"some text is missing from {where}. Check the layout before using it")
        text = text.replace(word, "\0", 1)


def check(path, expected, slides, single, chart=None, table=None):
    """Expected: text groups per slide or a single group across the Writer pages."""
    import pypdf
    with path.open("rb") as file:
        doc = pypdf.PdfReader(file)
        count = len(doc.pages)
        if not count or single and count != 1 or slides and count != len(expected):
            raise Trouble(f"the render has {count} pages instead of {len(expected)}")
        rendered, bottoms = [], []
        for n, page in enumerate(doc.pages, 1):
            ink = pdfpage.Print(page, doc)
            if time.perf_counter() > ink.end:
                raise Trouble(f"I could not check all of page {n}")
            size = 16 if slides and chart != n else 10
            inspect(ink.chars, float(page.cropbox.width), float(page.cropbox.height), size, n)
            bottoms.append(max((1 - (y - .25 * size) / float(page.cropbox.height) for _, _, y, size, s in ink.chars if s.strip()), default=0))
            shown = "\n".join(pdfpage.spelt(row) for row in ink.rows)
            if slides:
                if table and n == table[0]:
                    # Removing all whitespace would make a column one character
                    # wide look correct. Require each word on one printed line.
                    lines = [compact(line) for line in shown.splitlines()]
                    for row in table[1]:
                        for cell in row:
                            if any(not any(compact(word) in line for line in lines) for word in cell.split()):
                                raise Trouble(f"a table column on slide {n} is too narrow")
                contains(shown, expected[n - 1], f"slide {n}")
            else:
                rendered.append(shown)
        if not slides:
            contains("\n".join(rendered), expected[0], "the rendered pages")
    return bottoms


def options(app, **settings):
    return [app.struct("beans.PropertyValue", Name=name, Value=value) for name, value in settings.items()]


def render(app, expected, slides=False, single=False, chart=None, table=None):
    """An export does not save or change the location of an open document."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "check.pdf"
        if isinstance(app, office.Libre):
            kind = "impress_pdf_Export" if slides else "writer_pdf_Export"
            app.doc.storeToURL(path.as_uri(), options(app, FilterName=kind))
        elif slides:
            app.doc.SaveCopyAs(str(path), 32)     # ppSaveAsPDF
        else:
            app.doc.ExportAsFixedFormat(str(path), 17)    # wdExportFormatPDF
        if not path.is_file():
            raise Trouble("the program did not render the draft")
        return check(path, expected, slides, single, chart, table)


def editable(path, expected, slides, table):
    with zipfile.ZipFile(path) as package:
        names = [f"ppt/slides/slide{n + 1}.xml" for n in range(len(expected))] if slides else ["word/document.xml"]
        for name, wanted in zip(names, expected):
            page = ElementTree.fromstring(package.read(name))
            if table and page.find(".//{*}tbl") is None:
                raise Trouble("the file did not keep the editable table")
            contains("".join(node.text or "" for node in page.iterfind(".//{*}t")), wanted, "the editable file")


def finish(app, kind, expected, asked):
    """Only a brand-new draft gets a file. Never write to a path from the planner or source."""
    slides = kind == "slides"
    render(app, expected, slides, single=not slides)
    if office.stopped(asked):
        raise Trouble("I stopped before saving. The draft is still open")
    folder = DRAFTS
    folder.mkdir(exist_ok=True)
    if folder.resolve() != folder:
        raise Trouble("the drafts folder points somewhere else. Save the open draft yourself")
    suffix = ".pptx" if slides else ".docx"
    path = folder / f"{kind.title()} {time.strftime('%Y-%m-%d %H%M%S')} {time.time_ns() % 1000000:06d}{suffix}"
    if path.exists():
        raise Trouble("that file already exists. Save the open draft under a different name")
    if isinstance(app, office.Libre):
        fmt = "Impress MS PowerPoint 2007 XML" if slides else "Office Open XML Text"
        app.doc.storeAsURL(path.as_uri(), options(app, FilterName=fmt, Overwrite=False))
    elif slides:
        app.doc.SaveAs(str(path), 24)         # ppSaveAsOpenXMLPresentation
    else:
        app.doc.SaveAs2(str(path), 12)        # wdFormatXMLDocument
    editable(path, expected, slides, kind == "offer")
    if isinstance(app, office.Libre):
        # OOXML reflow can differ from the initial layout. Render the actual saved bytes
        # in a separate, read-only model. Never run macros or update external links.
        desktop = app.made.createInstance("com.sun.star.frame.Desktop")
        flags = options(app, Hidden=True, ReadOnly=True, AsTemplate=True, MacroExecutionMode=0, UpdateDocMode=0)
        copy = desktop.loadComponentFromURL(path.as_uri(), "_blank", 0, flags)
        if not copy or copy.RuntimeUID == app.doc.RuntimeUID:
            raise Trouble("I could not reopen the saved draft to check its layout")
        try:
            render(office.Libre(app.made, copy, copy.getCurrentController()), expected, slides, single=not slides)
        finally:
            copy.close(True)
    return path
