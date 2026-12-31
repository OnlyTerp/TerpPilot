"""A document, a table or slides with exactly what he said, under the name he said: the file is written here, read back, and then opened.

In the program itself each cell and each bullet is a press of its own, and one that goes astray is only seen by whoever counts. For a new file that is the long way
round. What stands in a file that is open already is changed there, see office.py. Slides and offers made out of his notes, with a look of their own, are briefing.py's.
"""
import csv
from datetime import date
import io
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
from xml.sax.saxutils import escape, quoteattr
import zipfile

import effects
import envelope
import fileproof
import files_kept
import native
import tidy
import tongue
import undo
from pc import Declined, Trouble

SHEETS, PAPERS, DECKS = ("xlsx", "ods", "csv", "tsv"), ("docx", "odt", "txt", "md"), ("pptx", "odp")
KIND = {**dict.fromkeys(SHEETS, "rows"), **dict.fromkeys(PAPERS, "text"), **dict.fromkeys(DECKS, "slides")}
THING = r"(?:documents?|docs?|letters?|reports?|tables?|(?:spread)?sheets?|workbooks?|slides?|slide ?shows?|decks?|presentations?|csv|text files?|files?|excel|word|powerpoint|writer|calc|impress)"
WANTS = re.compile(rf"(?i)\b(?:make|create|write|build|save|put|prepare|set up|start|generate|draft|type)\b.*(?:\b{THING}\b.*\b(?:called|named|titled|as|under|with)\b|\.(?:{'|'.join(KIND)})\b)")
STYLES = ("title", "subtitle", "heading 1", "heading 2", "heading 3", "text", "bullet", "number")
DAY = re.compile(r"(\d{4})-(\d\d)-(\d\d)")


# ---- what it is given --------------------------------------------------------------
# A word for making something is an order for a file only with what is to come of it: "Put Rome into the City box" makes none.
MAKES = re.compile(r"""(?ix) \b(?:
    (?:make|making|create|build|prepare|draft|generate|compile|produce|write|give|need|want|like)\s+(?:(?:me|us|out|up|to\s+have)\s+){0,2}(?:an?|some|two|three|new|another)\s+
      (?!(?:\w+\s+)?(?:message|e?-?mail|reply|answer|comment|post|call|branch|tag|commit|issue|folder|event|meeting|appointment|reminder|timer|alarm|note\s+to|account|channel|playlist|tab|window|hand|minute|moment|second|look)\b)
    | (?:make|making|create|build|prepare|draft|generate|compile|produce|write|export|convert|put|save|turn|collect|gather|list|copy|set\s+up|give|need|want|like)\b (?:(?!\b(?:then|(?:and|,)\s+(?:read|open|find|tell|go|look|check|send|play|set|type|click|press|fill|show|start|search|run|summari[sz]e))\b|[,;:!?]\s|\.\s).)*?
      (?:\b(?:files?|docs?|docx?|documents?|(?:spread|work|time)?sheets?|workbook|excel|word|csv|xlsx?|pptx?|powerpoint|pdf|txt|markdown|slides?|slideshow|presentation|deck|tables?|letters?|reports?|summar(?:y|ies)|overview|budget|invoices?|schedule|agenda
         |checklist|plan|template|minutes|resume|cv|desktop|downloads)\b | \.(?:docx?|xlsx?|csv|tsv|pptx?|txt|md|pdf|html?|json|odt|ods|odp|rtf)\b))""")
NOT = re.compile(r"(?i)\b(?:do not|don['\u2019]?t|never|without)\s+(?:\w+\s+){0,2}?(?:make|creat|writ|sav|export)\w*")          # "don't change the workbook" is no word against the new file he wants beside it


def flat_cells(x):
    """Every text and number in what is to be written."""
    if isinstance(x, dict):
        x = [v for k, v in x.items() if k not in ("do", "file", "in", "open", "ms")]
    if isinstance(x, (list, tuple)):
        for y in x:
            yield from flat_cells(y)
    elif x is not None:
        yield x


def table(rows):
    if not isinstance(rows, list) or not rows:
        raise Trouble('"rows" is a list of rows, each a list of cells')
    out = [[("" if v is None else v) for v in (row if isinstance(row, list) else [row])] for row in rows]
    if any(isinstance(v, (list, dict)) for row in out for v in row):
        raise Trouble("a cell holds one text or one number")
    wide = max(map(len, out))
    return [row + [""] * (wide - len(row)) for row in out]


def sheets(step):
    """[(name of the sheet, its rows)]"""
    given = step.get("sheets")
    if isinstance(given, dict):
        given = list(given.items())
    if given:
        out = [(str(x[0]), table(x[1])) if isinstance(x, (list, tuple)) and len(x) == 2 else (str(x.get("name") or f"Sheet{n}"), table(x.get("rows"))) for n, x in enumerate(given, 1)]
    else:
        out = [(str(step.get("sheet") or "Sheet1"), table(step.get("rows")))]
    names = [n.casefold() for n, _ in out]
    if len(set(names)) < len(names) or any(not n.strip() or len(n) > 31 or re.search(r"[\\/?*\[\]:]", n) for n, _ in out):
        raise Trouble("each sheet needs a name of its own, up to 31 letters, without \\ / ? * [ ] :")
    return out


def paper(step):
    """[(style, words)] or [("table", rows)]"""
    given, out = step.get("text"), []
    if isinstance(given, str):
        given = given.split("\n")
    for x in given or ():
        style, what = (x[0], x[1]) if isinstance(x, (list, tuple)) and len(x) == 2 and isinstance(x[0], str) else ("text", x)
        style = str(style).casefold().replace("heading1", "heading 1")
        style = {"heading": "heading 1", "h1": "heading 1", "h2": "heading 2", "h3": "heading 3", "paragraph": "text", "bullets": "bullet", "numbered": "number"}.get(style, style)
        if style == "table":
            out.append((style, table(what)))
        elif style not in STYLES or isinstance(what, dict):
            raise Trouble(f"there is no style {style!r}; there are {', '.join(STYLES)} and table")
        else:
            out += [(style, str(line)) for item in (what if isinstance(what, list) else [what]) for line in str(item).split("\n")]
    if not out:
        raise Trouble('"text" is a list of [style, words]')
    return out


def deck(step):
    """[(title, [points], notes)]"""
    out = []
    for x in step.get("slides") or ():
        x = x if isinstance(x, dict) else dict(title=x[0], points=x[1]) if isinstance(x, (list, tuple)) and len(x) == 2 else dict(title=x)
        points = x.get("points") or x.get("text") or x.get("bullets") or []
        out.append((str(x.get("title") or ""), [str(p) for p in (points if isinstance(points, list) else str(points).split("\n")) if str(p).strip()], str(x.get("notes") or "")))
    if not out:
        raise Trouble('"slides" is a list of {"title":"...","points":["..."]}')
    return out


# ---- writing -------------------------------------------------------------------------
def pack(path, parts, kind=""):
    """kind: OpenDocument says what it is in the first entry, and that one is not pressed together."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        if kind:
            z.writestr(zipfile.ZipInfo("mimetype"), kind, zipfile.ZIP_STORED)
        for name, text in parts.items():
            z.writestr(name, text if text.startswith("<?xml") else '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + text)


def day(v):
    m = isinstance(v, str) and DAY.fullmatch(v)
    try:
        return m and date(*map(int, m.groups()))
    except ValueError:
        return None


def xlsx(path, made):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    from openpyxl.utils import get_column_letter
    book = Workbook()
    book.remove(book.active)
    for name, rows in made:
        page = book.create_sheet(name)
        for r, row in enumerate(rows, 1):
            for x, v in enumerate(row, 1):
                if v == "":
                    continue
                cell = page.cell(r, x)
                if d := day(v):
                    cell.value, cell.number_format = d, "yyyy-mm-dd"
                else:
                    cell.value = v
                    if isinstance(v, str) and v[:1] == "=" and len(v) == 1:
                        cell.data_type = "s"
        if headed(rows):
            for cell in page[1]:
                cell.font = Font(bold=True)
        for x, wide in enumerate(widths(rows), 1):
            page.column_dimensions[get_column_letter(x)].width = wide
    book.save(path)


def headed(rows):
    return len(rows) > 1 and all(isinstance(v, str) and v and not v.startswith("=") for v in rows[0]) and any(not isinstance(v, str) or day(v) or v.startswith("=") for row in rows[1:] for v in row)


def widths(rows):
    return [min(60, max(9, 2 + max(len(str(v)) if not str(v).startswith("=") else 8 for v in col))) for col in zip(*rows)]


def separated(path, made, by):
    if len(made) > 1:
        raise Trouble("this kind of file holds one sheet only")
    out = io.StringIO()
    csv.writer(out, delimiter=by, lineterminator="\r\n").writerows(made[0][1])
    Path(path).write_bytes(out.getvalue().encode("utf-8-sig"))


W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
TYPES = '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>{}</Types>'
RELS = '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{}</Relationships>'
OF = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
rel = lambda n, kind, to: f'<Relationship Id="rId{n}" Type="{OF}{kind}" Target="{to}"/>'
over = lambda name, kind: f'<Override PartName="{name}" ContentType="application/vnd.openxmlformats-officedocument.{kind}+xml"/>'
STRONG = "<w:rPr><w:b/></w:rPr>"
IDS = {"title": "Title", "subtitle": "Subtitle", "heading 1": "Heading1", "heading 2": "Heading2", "heading 3": "Heading3", "text": "Normal", "bullet": "ListBullet", "number": "ListNumber"}


def docx(path, made):
    def style(id, name, size, bold=False, more="", level=None):
        first = ' w:default="1"' if id == "Normal" else ""
        return (f'<w:style w:type="paragraph" w:styleId="{id}"{first}><w:name w:val="{name}"/>' + ('<w:basedOn w:val="Normal"/>' if id != "Normal" else "")
                + f'<w:qFormat/><w:pPr><w:spacing w:before="{0 if level is None else 240}" w:after="120"/>{more}' + (f'<w:outlineLvl w:val="{level}"/>' if level is not None else "")
                + f'</w:pPr><w:rPr>{"<w:b/>" * bold}<w:sz w:val="{2 * size}"/></w:rPr></w:style>')
    listed = lambda n: f'<w:numPr><w:ilvl w:val="0"/><w:numId w:val="{n}"/></w:numPr>'
    styles = (f'<w:styles {W}><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/><w:sz w:val="22"/></w:rPr></w:rPrDefault></w:docDefaults>'
              + style("Normal", "Normal", 11) + style("Title", "Title", 26, True) + style("Subtitle", "Subtitle", 14) + style("Heading1", "heading 1", 18, True, level=0) + style("Heading2", "heading 2", 14, True, level=1)
              + style("Heading3", "heading 3", 12, True, level=2) + style("ListBullet", "List Bullet", 11, more=listed(1)) + style("ListNumber", "List Number", 11, more=listed(2)) + "</w:styles>")
    level = lambda n, kind, sign: f'<w:abstractNum w:abstractNumId="{n}"><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="{kind}"/><w:lvlText w:val="{sign}"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'
    numbers = f'<w:numbering {W}>' + level(1, "bullet", "\u2022") + level(2, "decimal", "%1.") + '<w:num w:numId="1"><w:abstractNumId w:val="1"/></w:num><w:num w:numId="2"><w:abstractNumId w:val="2"/></w:num></w:numbering>'
    para = lambda words, id="Normal", bold=False: f'<w:p><w:pPr><w:pStyle w:val="{id}"/></w:pPr>' + (f'<w:r>{STRONG * bold}<w:t xml:space="preserve">{escape(str(words))}</w:t></w:r>' if words != "" else "") + "</w:p>"
    body = []
    for style_, what in made:
        if style_ == "table":
            edge = "".join(f'<w:{x} w:val="single" w:sz="4" w:space="0" w:color="808080"/>' for x in ("top", "left", "bottom", "right", "insideH", "insideV"))
            body.append(f'<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/><w:tblBorders>{edge}</w:tblBorders></w:tblPr><w:tblGrid>' + f'<w:gridCol w:w="{9000 // len(what[0])}"/>' * len(what[0]) + "</w:tblGrid>"
                        + "".join("<w:tr>" + "".join(f'<w:tc><w:tcPr><w:tcW w:w="{9000 // len(what[0])}" w:type="dxa"/></w:tcPr>{para(v, bold=not n)}</w:tc>' for v in row) + "</w:tr>" for n, row in enumerate(what)) + "</w:tbl>" + para(""))
        else:
            body.append(para(what, IDS[style_]))
    kind = "wordprocessingml."
    pack(path, {"[Content_Types].xml": TYPES.format(over("/word/document.xml", kind + "document.main") + over("/word/styles.xml", kind + "styles") + over("/word/numbering.xml", kind + "numbering")),
                "_rels/.rels": RELS.format(rel(1, "officeDocument", "word/document.xml")), "word/_rels/document.xml.rels": RELS.format(rel(1, "styles", "styles.xml") + rel(2, "numbering", "numbering.xml")),
                "word/styles.xml": styles, "word/numbering.xml": numbers,
                "word/document.xml": f'<w:document {W}><w:body>{"".join(body)}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1304" w:right="1304" w:bottom="1304" w:left="1304" w:header="700" w:footer="700" w:gutter="0"/></w:sectPr></w:body></w:document>'})


# ---- slides for PowerPoint ---------------------------------------------------------------
P = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"'
TREE = '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
MAP = 'bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"'
TITLE, BODY, CONTENT = 'type="title"', 'type="body" idx="1"', 'idx="1"'
TITLE_AT, BODY_AT, NOTES_AT = (838200, 457200, 10515600, 1143000), (838200, 1825625, 10515600, 4351338), (685800, 4400550, 5486400, 3600450)


def holder(id, name, kind, paras, at=None):
    place = f'<a:xfrm><a:off x="{at[0]}" y="{at[1]}"/><a:ext cx="{at[2]}" cy="{at[3]}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>' if at else ""
    text = "".join(f'<a:p><a:r><a:rPr lang="en-US"/><a:t>{escape(p)}</a:t></a:r></a:p>' if p else "<a:p/>" for p in paras or [""])
    return f'<p:sp><p:nvSpPr><p:cNvPr id="{id}" name="{name}"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph {kind}/></p:nvPr></p:nvSpPr><p:spPr>{place}</p:spPr><p:txBody><a:bodyPr><a:normAutofit/></a:bodyPr><a:lstStyle/>{text}</p:txBody></p:sp>'


def theme():
    colours = "".join(f'<a:{n}><a:srgbClr val="{v}"/></a:{n}>' for n, v in dict(dk1="1B1F23", lt1="FFFFFF", dk2="24405A", lt2="F1F4F6", accent1="24608A", accent2="C8553D", accent3="4C8C6B", accent4="D9A441", accent5="6B5B95", accent6="7A8790", hlink="24608A", folHlink="6B5B95").items())
    line = '<a:ln w="{}"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>'
    fill, none = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>', "<a:effectStyle><a:effectLst/></a:effectStyle>"
    font = lambda kind: f'<a:{kind}><a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface=""/></a:{kind}>'
    return (f'<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Plain"><a:themeElements><a:clrScheme name="Plain">{colours}</a:clrScheme><a:fontScheme name="Plain">{font("majorFont")}{font("minorFont")}</a:fontScheme>'
            f'<a:fmtScheme name="Plain"><a:fillStyleLst>{fill * 3}</a:fillStyleLst><a:lnStyleLst>{line.format(6350)}{line.format(12700)}{line.format(19050)}</a:lnStyleLst><a:effectStyleLst>{none * 3}</a:effectStyleLst><a:bgFillStyleLst>{fill * 3}</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>')


def pptx(path, made):
    kind, back = "presentationml.", '<p:bg><p:bgPr><a:solidFill><a:schemeClr val="bg1"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'
    noted = [n for n, (_, _, notes) in enumerate(made, 1) if notes]
    none, dot, heavy = "<a:buNone/>", '<a:buFont typeface="Arial"/><a:buChar char="\u2022"/>', ' b="1"'
    level = lambda size, sign, left, bold="": f'<a:lvl1pPr marL="{left}" indent="-{left}" algn="l"><a:spcBef><a:spcPts val="800"/></a:spcBef>{sign}<a:defRPr sz="{size}"{bold}><a:solidFill><a:schemeClr val="tx1"/></a:solidFill><a:latin typeface="+mn-lt"/></a:defRPr></a:lvl1pPr>'
    master = (f'<p:sldMaster {P}><p:cSld>{back}<p:spTree>{TREE}{holder(2, "Title", TITLE, [], TITLE_AT)}{holder(3, "Body", BODY, [], BODY_AT)}</p:spTree></p:cSld><p:clrMap {MAP}/><p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>'
              f'<p:txStyles><p:titleStyle>{level(3600, none, 0, heavy)}</p:titleStyle><p:bodyStyle>{level(2400, dot, 342900)}</p:bodyStyle><p:otherStyle/></p:txStyles></p:sldMaster>')
    layout = f'<p:sldLayout {P} type="obj" preserve="1"><p:cSld name="Title and Content"><p:spTree>{TREE}{holder(2, "Title", TITLE, [])}{holder(3, "Content", CONTENT, [])}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'
    parts, types, links = {}, "", rel(1, "slideMaster", "slideMasters/slideMaster1.xml") + rel(2, "theme", "theme/theme1.xml")
    for n, (title, points, notes) in enumerate(made, 1):
        body = holder(3, "Content", CONTENT, points) if points else ""
        parts[f"ppt/slides/slide{n}.xml"] = f'<p:sld {P}><p:cSld><p:spTree>{TREE}{holder(2, "Title", TITLE, [title])}{body}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'
        parts[f"ppt/slides/_rels/slide{n}.xml.rels"] = RELS.format(rel(1, "slideLayout", "../slideLayouts/slideLayout1.xml") + (rel(2, "notesSlide", f"../notesSlides/notesSlide{n}.xml") if notes else ""))
        types += over(f"/ppt/slides/slide{n}.xml", kind + "slide")
        links += rel(n + 10, "slide", f"slides/slide{n}.xml")
        if notes:
            parts[f"ppt/notesSlides/notesSlide{n}.xml"] = f'<p:notes {P}><p:cSld><p:spTree>{TREE}{holder(2, "Notes", BODY, notes.splitlines(), NOTES_AT)}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:notes>'
            parts[f"ppt/notesSlides/_rels/notesSlide{n}.xml.rels"] = RELS.format(rel(1, "notesMaster", "../notesMasters/notesMaster1.xml") + rel(2, "slide", f"../slides/slide{n}.xml"))
            types += over(f"/ppt/notesSlides/notesSlide{n}.xml", kind + "notesSlide")
    if noted:
        parts["ppt/notesMasters/notesMaster1.xml"] = f'<p:notesMaster {P}><p:cSld>{back}<p:spTree>{TREE}{holder(2, "Notes", BODY, [], NOTES_AT)}</p:spTree></p:cSld><p:clrMap {MAP}/></p:notesMaster>'
        parts["ppt/notesMasters/_rels/notesMaster1.xml.rels"] = RELS.format(rel(1, "theme", "../theme/theme2.xml"))
        parts["ppt/theme/theme2.xml"] = theme()
        types += over("/ppt/notesMasters/notesMaster1.xml", kind + "notesMaster") + over("/ppt/theme/theme2.xml", "theme")
        links += rel(3, "notesMaster", "notesMasters/notesMaster1.xml")
    talks = '<p:notesMasterIdLst><p:notesMasterId r:id="rId3"/></p:notesMasterIdLst>' if noted else ""
    slides = "".join(f'<p:sldId id="{255 + n}" r:id="rId{n + 10}"/>' for n in range(1, len(made) + 1))
    pack(path, {"[Content_Types].xml": TYPES.format(over("/ppt/presentation.xml", kind + "presentation.main") + over("/ppt/slideMasters/slideMaster1.xml", kind + "slideMaster") + over("/ppt/slideLayouts/slideLayout1.xml", kind + "slideLayout") + over("/ppt/theme/theme1.xml", "theme") + types),
                "_rels/.rels": RELS.format(rel(1, "officeDocument", "ppt/presentation.xml")), "ppt/_rels/presentation.xml.rels": RELS.format(links),
                "ppt/presentation.xml": f'<p:presentation {P}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>{talks}<p:sldIdLst>{slides}</p:sldIdLst><p:sldSz cx="12192000" cy="6858000"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>',
                "ppt/slideMasters/slideMaster1.xml": master, "ppt/slideMasters/_rels/slideMaster1.xml.rels": RELS.format(rel(1, "slideLayout", "../slideLayouts/slideLayout1.xml") + rel(2, "theme", "../theme/theme1.xml")),
                "ppt/slideLayouts/slideLayout1.xml": layout, "ppt/slideLayouts/_rels/slideLayout1.xml.rels": RELS.format(rel(1, "slideMaster", "../slideMasters/slideMaster1.xml")), "ppt/theme/theme1.xml": theme(), **parts})


# ---- the same for LibreOffice's own kinds ---------------------------------------------------
NS = " ".join(f'xmlns:{k}="urn:oasis:names:tc:opendocument:xmlns:{v}:1.0"' for k, v in dict(office="office", style="style", text="text", table="table", draw="drawing", presentation="presentation", number="datastyle", svg="svg-compatible", fo="xsl-fo-compatible", manifest="manifest").items()) + ' xmlns:of="urn:oasis:names:tc:opendocument:xmlns:of:1.2"'


def odf(path, kind, body, auto="", styles=""):
    mime = f"application/vnd.oasis.opendocument.{kind}"
    pack(path, {"content.xml": f'<office:document-content {NS} office:version="1.3"><office:automatic-styles>{auto}</office:automatic-styles><office:body>{body}</office:body></office:document-content>',
                "styles.xml": f'<office:document-styles {NS} office:version="1.3">{styles}</office:document-styles>',
                "META-INF/manifest.xml": f'<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.3"><manifest:file-entry manifest:full-path="/" manifest:media-type="{mime}"/><manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/><manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/></manifest:manifest>'}, mime)


def spaced(text):
    """More than one space in a row would come out as one."""
    return re.sub(r"  +", lambda m: f' <text:s text:c="{len(m[0]) - 1}"/>', escape(str(text))).replace("\t", "<text:tab/>")


def formula(text):
    """=SUM(B2:B4) as OpenDocument writes it: of:=SUM([.B2:.B4])"""
    ref = r"(?:(?:'([^']+)'|([A-Za-z_]\w*))!)?(\$?[A-Z]{1,3}\$?\d+)(?::(\$?[A-Z]{1,3}\$?\d+))?(?![\w(])"

    def one(m):
        sheet = f"$'{m[1]}'" if m[1] else f"${m[2]}" if m[2] else ""
        return f"[{sheet}.{m[3]}" + (f":.{m[4]}]" if m[4] else "]")
    parts = re.split(r'("(?:[^"]|"")*")', text[1:])
    return "of:=" + "".join(p if n % 2 else re.sub(ref, one, p).replace(",", ";") for n, p in enumerate(parts))


def cell(v, style=""):
    how = f' table:style-name="{style}"' if style else ""
    if v == "":
        return "<table:table-cell/>"
    if isinstance(v, bool):
        return f'<table:table-cell{how} office:value-type="boolean" office:boolean-value="{str(v).lower()}"><text:p>{str(v).upper()}</text:p></table:table-cell>'
    if isinstance(v, (int, float)):
        return f'<table:table-cell{how} office:value-type="float" office:value="{v}"><text:p>{v}</text:p></table:table-cell>'
    if day(v):
        return f'<table:table-cell table:style-name="day" office:value-type="date" office:date-value="{v}"><text:p>{v}</text:p></table:table-cell>'
    if v[:1] == "=" and len(v) > 1:
        return f"<table:table-cell{how} table:formula={quoteattr(formula(v))}/>"
    return f'<table:table-cell{how} office:value-type="string">' + "".join(f"<text:p>{spaced(line)}</text:p>" for line in v.split("\n")) + "</table:table-cell>"


def ods(path, made):
    auto, body = '<number:date-style style:name="iso"><number:year number:style="long"/><number:text>-</number:text><number:month number:style="long"/><number:text>-</number:text><number:day number:style="long"/></number:date-style><style:style style:name="day" style:family="table-cell" style:data-style-name="iso"/><style:style style:name="head" style:family="table-cell"><style:text-properties fo:font-weight="bold"/></style:style>', ""
    for n, (name, rows) in enumerate(made):
        body += f"<table:table table:name={quoteattr(name)}>"
        for x, wide in enumerate(widths(rows)):
            auto += f'<style:style style:name="c{n}_{x}" style:family="table-column"><style:table-column-properties style:column-width="{wide * .2:.2f}cm"/></style:style>'
            body += f'<table:table-column table:style-name="c{n}_{x}"/>'
        head = headed(rows)
        body += "".join("<table:table-row>" + "".join(cell(v, "head" if head and not r else "") for v in row) + "</table:table-row>" for r, row in enumerate(rows)) + "</table:table>"
    odf(path, "spreadsheet", f"<office:spreadsheet>{body}</office:spreadsheet>", auto)


def odt(path, made):
    names, body = {"title": "Title", "subtitle": "Subtitle", "text": "Standard"}, []
    heavy, strong, inside = ' fo:font-weight="bold"', ' text:style-name="strong"', '<table:table-cell office:value-type="string" table:style-name="cell">'
    style = lambda name, size, bold, more="": f'<style:style style:name="{name.replace(" ", "_20_")}" style:display-name="{name}" style:family="paragraph" style:parent-style-name="Standard"{more}><style:paragraph-properties fo:margin-top="0.3cm" fo:margin-bottom="0.2cm"/><style:text-properties fo:font-size="{size}pt"{heavy * bold}/></style:style>'
    styles = ('<office:styles><style:style style:name="Standard" style:family="paragraph" style:class="text"><style:paragraph-properties fo:margin-bottom="0.2cm"/><style:text-properties fo:font-size="11pt"/></style:style>' + style("Title", 26, True) + style("Subtitle", 14, False)
              + "".join(style(f"Heading {n}", size, True, f' style:default-outline-level="{n}"') for n, size in ((1, 18), (2, 14), (3, 12))) + "</office:styles>")
    before = ""
    for kind, what in made:
        if kind != before and before in ("bullet", "number"):
            body.append("</text:list>")
        if kind in ("bullet", "number") and kind != before:
            body.append(f'<text:list text:style-name="{kind}">')
        if kind == "table":
            body.append(f'<table:table table:name="Table{len(body)}">' + "<table:table-column/>" * len(what[0]) + "".join("<table:table-row>" + "".join(f"{inside}<text:p{strong * (not n)}>{spaced(v)}</text:p></table:table-cell>" for v in row) + "</table:table-row>" for n, row in enumerate(what)) + "</table:table>")
        elif kind in ("bullet", "number"):
            body.append(f"<text:list-item><text:p>{spaced(what)}</text:p></text:list-item>")
        elif kind.startswith("heading"):
            body.append(f'<text:h text:style-name="Heading_20_{kind[-1]}" text:outline-level="{kind[-1]}">{spaced(what)}</text:h>')
        else:
            body.append(f'<text:p text:style-name="{names[kind]}">{spaced(what)}</text:p>')
        before = kind
    if before in ("bullet", "number"):
        body.append("</text:list>")
    at = '<style:list-level-properties text:space-before="0.6cm" text:min-label-width="0.6cm"/>'
    auto = ('<style:style style:name="strong" style:family="paragraph" style:parent-style-name="Standard"><style:text-properties fo:font-weight="bold"/></style:style><style:style style:name="cell" style:family="table-cell"><style:table-cell-properties fo:border="0.5pt solid #808080" fo:padding="0.1cm"/></style:style>'
            f'<text:list-style style:name="bullet"><text:list-level-style-bullet text:level="1" text:bullet-char="\u2022">{at}</text:list-level-style-bullet></text:list-style><text:list-style style:name="number"><text:list-level-style-number text:level="1" style:num-format="1" style:num-suffix=".">{at}</text:list-level-style-number></text:list-style>')
    odf(path, "text", f"<office:text>{''.join(body)}</office:text>", auto, styles)


def odp(path, made):
    auto = ('<style:style style:name="page" style:family="drawing-page"/><style:style style:name="plain" style:family="graphic"><style:graphic-properties draw:stroke="none" draw:fill="none" draw:fit-to-size="shrink-to-fit"/></style:style>'
            '<style:style style:name="big" style:family="paragraph"><style:text-properties fo:font-size="36pt" fo:font-weight="bold"/></style:style><style:style style:name="point" style:family="paragraph"><style:text-properties fo:font-size="24pt"/></style:style>'
            '<text:list-style style:name="dots"><text:list-level-style-bullet text:level="1" text:bullet-char="\u2022"><style:list-level-properties text:min-label-width="0.9cm"/></text:list-level-style-bullet></text:list-style>')
    styles = '<office:automatic-styles><style:page-layout style:name="wide"><style:page-layout-properties fo:page-width="28cm" fo:page-height="15.75cm" style:print-orientation="landscape"/></style:page-layout></office:automatic-styles><office:master-styles><style:master-page style:name="Plain" style:page-layout-name="wide"/></office:master-styles>'
    frame = lambda kind, at, inside: f'<draw:frame presentation:class="{kind}" draw:style-name="plain" svg:x="{at[0]}cm" svg:y="{at[1]}cm" svg:width="{at[2]}cm" svg:height="{at[3]}cm"><draw:text-box>{inside}</draw:text-box></draw:frame>'
    body = ""
    for n, (title, points, notes) in enumerate(made, 1):
        body += f'<draw:page draw:name="Slide {n}" draw:style-name="page" draw:master-page-name="Plain">' + frame("title", (1.9, 1, 24.2, 2.6), f'<text:p text:style-name="big">{spaced(title)}</text:p>')
        if points:
            body += frame("outline", (1.9, 4.2, 24.2, 10), '<text:list text:style-name="dots">' + "".join(f'<text:list-item><text:p text:style-name="point">{spaced(p)}</text:p></text:list-item>' for p in points) + "</text:list>")
        if notes:
            body += "<presentation:notes>" + frame("notes", (2, 14, 17, 12), "".join(f"<text:p>{spaced(x)}</text:p>" for x in notes.split("\n"))) + "</presentation:notes>"
        body += "</draw:page>"
    odf(path, "presentation", f"<office:presentation>{body}</office:presentation>", auto, styles)


def plain(path, made):
    marks = {"title": "# ", "subtitle": "", "heading 1": "## ", "heading 2": "### ", "heading 3": "#### ", "bullet": "- ", "text": ""}
    md, lines, n = str(path).casefold().endswith(".md"), [], 0
    for kind, what in made:
        n = n + 1 if kind == "number" else 0
        if kind == "table":
            rows = [[str(v) for v in row] for row in what]
            lines += [f"| {' | '.join(r)} |" for r in rows[:1]] + ["|" + " --- |" * len(rows[0])] + [f"| {' | '.join(r)} |" for r in rows[1:]] if md else ["\t".join(r) for r in rows]
        else:
            lines.append((f"{n}. " if n else marks[kind] if md else "- " if kind == "bullet" else "") + what)
            if md and kind in ("title", "subtitle", "heading 1", "heading 2", "heading 3", "text"):
                lines.append("")
    Path(path).write_text("\n".join(lines).rstrip("\n") + "\n", "utf-8", newline="\r\n")


WRITES = dict(xlsx=xlsx, ods=ods, csv=lambda p, m: separated(p, m, ","), tsv=lambda p, m: separated(p, m, "\t"), docx=docx, odt=odt, txt=plain, md=plain, pptx=pptx, odp=odp)


def contents(made, kind):
    """All that has to stand in the file, to be read back."""
    cells = lambda rows: [v for row in rows for v in row]
    all_ = [v for _, rows in made for v in cells(rows)] if kind == "rows" else [v for style, what in made for v in (cells(what) if style == "table" else [what])] if kind == "text" else [v for title, points, notes in made for v in (title, *points, *notes.split("\n"))]
    lines = [x for v in all_ if not isinstance(v, bool) for x in str(v).splitlines()]
    return [x for x in dict.fromkeys(map(files_kept.flat, lines)) if x and x[:1] != "=" and not DAY.fullmatch(x)]


def write(path, step):
    """Writes the whole file beside its place first, reads it back, and only then gives it its name."""
    end = files_kept.ending(path)
    kind = KIND[end]
    made = dict(rows=sheets, text=paper, slides=deck)[kind](step)
    f, rough = tempfile.mkstemp("." + end, "~terppilot", os.path.dirname(path))
    os.close(f)
    try:
        WRITES[end](rough, made)
        if why := files_kept.broken(rough):
            raise Trouble(f"I wrote it, but {why}")
        if gone := files_kept.lacks(rough, contents(made, kind)):
            raise Trouble(f"I wrote it, but {gone[0][:60]!r} is missing in it")
        os.replace(rough, path)
    finally:
        if os.path.exists(rough):
            os.remove(rough)
    return made


# ---- a copy with its gaps filled in ---------------------------------------------------------------
FORMS = {"docx": r"word/(?:document|header\d*|footer\d*|footnotes)\.xml", "odt": r"(?:content|styles)\.xml", "pptx": r"ppt/slides/slide\d+\.xml", "odp": r"content\.xml"}
GAPS = re.compile(r"\[[^\[\]\n]{2,40}\]|\{[^{}\n]{2,40}\}|<<[^<>\n]{2,40}>>|\u00ab[^\u00ab\u00bb\n]{2,40}\u00bb|_{4,}")


def lines_in(tree):
    """The text nodes of each paragraph. One in a text box belongs to its own paragraph, not to the one around it."""
    out = {}

    def walk(node, own):
        for x in node.childNodes:
            if x.nodeType == x.TEXT_NODE:
                if own is not None and (node.localName == "t" or node.namespaceURI and "opendocument" in node.namespaceURI):
                    out.setdefault(id(own), []).append(x)
            elif x.nodeType == x.ELEMENT_NODE:
                walk(x, x if x.localName in ("p", "h") else own)
    walk(tree, None)
    return list(out.values())


def fill(source, target, put):
    """Copies a document and puts new words for old ones into the copy. All else, the look above all, is as in the first one: a word keeps its letters' look also where the
    program has cut it into pieces. Gives what is still open in it."""
    from xml.dom import minidom
    end = files_kept.ending(source)
    find, seen, left = re.compile("|".join(re.escape(k) for k in sorted(put, key=len, reverse=True))), set(), []
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as new:
        for item in old.infolist():
            data = old.read(item)
            if re.fullmatch(FORMS[end], item.filename):
                tree = minidom.parseString(data)
                for nodes in lines_in(tree):
                    text = "".join(n.data for n in nodes)
                    for m in reversed(list(find.finditer(text))):
                        seen.add(m[0])
                        at, first = 0, True
                        for n in nodes:
                            a, b, size = max(m.start() - at, 0), min(m.end() - at, len(n.data)), len(n.data)
                            if a < b:
                                n.data = n.data[:a] + (put[m[0]] if first else "") + n.data[b:]
                                if first and n.parentNode.localName == "t" and end == "docx":
                                    n.parentNode.setAttribute("xml:space", "preserve")
                                first = False
                            at += size
                    left += GAPS.findall("".join(n.data for n in nodes))
                if seen:
                    data = tree.toxml("UTF-8")
            new.writestr(item, data)
    if missing := [k for k in put if k not in seen]:
        raise Trouble(f"{missing[0][:60]!r} does not stand in {os.path.basename(source)}. " + (f"Its gaps are {', '.join(dict.fromkeys(left))[:400]}" if left else "Give the old words exactly as they stand there"))
    return list(dict.fromkeys(left))


# ---- the document in front, under another name or as another kind -----------------------------
FILTERS = {
    "text.TextDocument": dict(pdf="writer_pdf_Export", docx="MS Word 2007 XML", odt="writer8", txt="Text (encoded)", html="HTML (StarWriter)", rtf="Rich Text Format"),
    "sheet.SpreadsheetDocument": dict(pdf="calc_pdf_Export", xlsx="Calc MS Excel 2007 XML", ods="calc8", csv="Text - txt - csv (StarCalc)", html="HTML (StarCalc)"),
    "presentation.PresentationDocument": dict(pdf="impress_pdf_Export", pptx="Impress MS PowerPoint 2007 XML", odp="impress8", png="impress_png_Export"),
    "drawing.DrawingDocument": dict(pdf="draw_pdf_Export", odg="draw8", png="draw_png_Export", svg="draw_svg_Export")}
OPTIONS = dict(csv="44,34,76,1", txt="UTF8")
GOES_ON = {"docx", "odt", "xlsx", "ods", "pptx", "odp", "odg"}         # the window goes on with this file, as after "Save as"
AS = re.compile(rf"(?i)\b(?:save|export|convert|turn|make|store|print|download)\b.*(?:\bpdf\b|\.(?:{'|'.join(sorted({*KIND, 'pdf', 'png', 'html', 'rtf', 'svg'}))})\b|\b(?:as|under|copy)\b)")


def picked(names, given):
    """The sheets he named, as the workbook calls them."""
    given, names = [str(x).strip() for x in (given if isinstance(given, list) else [given])], list(names)
    out = [next((n for n in names if n.casefold() == x.casefold()), None) for x in given]
    if None in out:
        raise Trouble(f"there is no sheet {given[out.index(None)]!r}. There are {', '.join(names)}")
    return list(dict.fromkeys(out))


def keep(app, h, path, copy, only=None):
    """Has the program itself write the document in this window. only: these sheets of a workbook, as a PDF; the workbook is not touched for that. Runs on the thread that talks to Office."""
    import office
    end = files_kept.ending(path)
    if only and end != "pdf":
        raise Trouble('"only" is for the sheets of a PDF')
    if native.kind(h) == "SALFRAME":
        try:
            made = office.soffice(h)
        except LookupError as e:
            raise Trouble(str(e)) from None
        every = made.createInstance("com.sun.star.frame.Desktop").getComponents().createEnumeration()
        doc = None
        while every.hasMoreElements() and doc is None:
            one = every.nextElement()
            try:
                doc = one if int(one.getCurrentController().getFrame().getContainerWindow().getWindowHandle([], 1)) == h else None
            except (office.pythoncom.com_error, AttributeError):
                continue
        kinds = doc is not None and next((x for service, x in FILTERS.items() if doc.supportsService("com.sun.star." + service)), None)
        if not kinds or end not in kinds:
            raise Trouble(f"LibreOffice does not write this as .{end}")
        given = dict(FilterName=kinds[end], Overwrite=True, **(dict(FilterOptions=OPTIONS[end]) if end in OPTIONS else {}))
        libre = office.Libre(made, doc, None)
        prop = lambda name, value: libre.struct("beans.PropertyValue", Name=name, Value=value)
        props = [prop(name, value) for name, value in given.items()]
        if only:
            if not doc.supportsService("com.sun.star.sheet.SpreadsheetDocument"):
                raise Trouble('"only" is for the sheets of a workbook')
            sheets, area = doc.getSheets(), doc.createInstance("com.sun.star.sheet.SheetCellRanges")
            for name in picked(sheets.getElementNames(), only):
                used = sheets.getByName(name).createCursor()
                used.gotoStartOfUsedArea(False)
                used.gotoEndOfUsedArea(True)
                area.addRangeAddress(used.getRangeAddress(), False)
            data = libre.raw(made, "Bridge_GetValueObject")
            libre.raw(data, "Set", "[]com.sun.star.beans.PropertyValue", [prop("Selection", area)])
            props.append(prop("FilterData", data))
        url = Path(path).as_uri()
        doc.storeToURL(url, props) if copy or end not in GOES_ON else doc.storeAsURL(url, props)
        return True
    if app is None:
        raise Trouble("there is no document in front that I can write")
    doc = app.book if app.app == "Excel" else app.doc
    if only and app.app != "Excel":
        raise Trouble('"only" is for the sheets of a workbook')
    if only:
        doc.Worksheets(tuple(picked([doc.Worksheets(n).Name for n in range(1, doc.Worksheets.Count + 1)], only))).Copy()      # into a new workbook of their own, which goes again
        part = doc.Application.ActiveWorkbook
        try:
            if part.FullName == doc.FullName:
                raise Trouble("Excel did not hand out those sheets, so nothing was written")
            part.ExportAsFixedFormat(0, str(path))
        finally:
            if part.FullName != doc.FullName:
                part.Close(False)
    elif end == "pdf":
        doc.ExportAsFixedFormat(0, str(path)) if app.app == "Excel" else doc.ExportAsFixedFormat(str(path), 17)
    elif copy and app.app == "Excel":
        doc.SaveCopyAs(str(path))
    elif not copy and end in ("xlsx", "docx"):
        if app.app == "Excel":
            if doc.HasVBProject:
                raise Trouble("this workbook holds macros, and an .xlsx file cannot keep them")
            alerts = doc.Application.DisplayAlerts
            doc.Application.DisplayAlerts = False           # the yes for replacing a file was given here already. Excel would ask again and wait behind its own dialog
            try:
                doc.SaveAs(str(path), 51)
            finally:
                doc.Application.DisplayAlerts = alerts
        else:
            doc.SaveAs2(str(path), 16)
    else:
        raise Trouble(f'use "Save as" of {app.app} for this kind')
    return True


class Exactfile:
    DO, PROMPT = {"write"}, ""                  # the planner is told in around, and only when his words are about a new file

    HOW = """A new document, table or slides under a name: write the file itself in one step, never cell by cell in the program. It is read back and opens by itself, so end with done and no checks:
{"do":"write","file":"Budget.xlsx","in":"documents","rows":[["Item","Cost"],["Rent",900],["Total","=SUM(B2:B2)"]]}   also .ods, .csv. Numbers without quotes, dates as "2026-03-31", formulas in English. "sheet" names it; "sheets":[["Name",[rows]]] for several.
{"do":"write","file":"Plan.docx","in":"desktop","text":[["title","Plan"],["heading 1","Goals"],["text","..."],["bullet","..."],["number","..."],["table",[["A","B"]]]]}   also .odt, .txt, .md
{"do":"write","file":"Talk.pptx","slides":[{"title":"Why","points":["..."],"notes":"..."}]}   also .odp
{"do":"write","from":"Documents/Club/letter.docx","in":"Documents/Club","files":[{"file":"Ann Lee.docx","put":{"{name}":"Ann Lee","{address}":"4 Mill Lane"}},{"file":"..."}]}   letters, forms and certificates out of a .docx, .odt, .pptx or .odp that is there: a copy for each with the old words exchanged for the new ones, the look and all else kept, the first one untouched. put: each gap exactly as it stands in the document. All of them in one step, also for one file. You need to have read the document and the list first.
file: his own name and ending; without an ending the one of the program he named. in: documents if he said nothing. Use exactly his words and numbers. For a file that is open already, change it there."""

    KEEP = """The document in this window as a file of another name or kind, with no dialog: {"do":"write","file":"Report.pdf","in":"documents"} without rows, text or slides. pdf, docx, odt, xlsx, ods, csv, pptx, odp, html. Without "in" it goes beside the document. Of a workbook only some sheets as a PDF: "only":["Bread","Cakes"]; the workbook stays as it is, nothing has to be hidden. "copy":true if the window should stay with the old file. A plain save of the same file is ctrl+s. After it done and no checks."""

    PROOF = "the file was read back"

    def __init__(self, host):
        self.host, self.line, self.named = host, "", ""
        self.mine = {}                          # what this part wrote itself: path -> (for which job, how the file was right after it)

    def quick(self, text, window):
        return None                             # what goes into the file is for the planner to write down

    def around(self):
        me = self.host.terppilot
        window, job = getattr(me, "window", None), getattr(me, "goal", "") or ""
        # an answer to a question of ours carries on the job he gave before it, so that one still says what he wants
        said = " ".join([self.host.said or "", job, *(x for x in tuple(getattr(me, "talk", ()) or ())[-6:] if isinstance(x, str) and x.startswith("user:"))])
        out = []
        if mine := [p for p in self.mine if self.still_mine(p)][-6:]:
            out.append(f"You wrote {', '.join(os.path.basename(p) for p in mine)} for this job and nobody has touched {'it' if len(mine) == 1 else 'them'} since. When he changes his mind about what is in there, write the whole file "
                       "again under the SAME name; its window is closed for that by itself. Never a second file beside it.")
            out.append(self.HOW)
        out += [self.HOW] if not mine and (WANTS.search(said) or re.search(r"(?i)\b(?:templates?|fill (?:\w+ ){0,4}?(?:in|out)|forms?|letters?)\b", said)) else []
        if (AS.search(said) or re.search(r"(?i)\bpdfs?\b", said)) and self.fits(window):
            out.append(self.KEEP)
        return "\n".join(out)

    def fits(self, window):
        """Is there a document of an office program in this window?"""
        part = getattr(self.host, "office", None)
        return bool(part and window is not None and part.fits(window))

    def told(self, step):
        return self.line or f"Writing {step.get('file') or 'the file'}"

    outcome = property(lambda self: self.line)

    def homes(self):
        places = getattr(getattr(getattr(self.host, "system", None), "files", None), "places", {})
        return [Path(p) for some in places.values() for p in some]

    def agreed(self, step, base, path=None, again=False):
        """A file that he did not order, because his words ask for none and a page or a mail may have, and formulas that reach out of the file, are his to say."""
        cells = "\n".join(" ".join(str(x).split()) for x in flat_cells(step))
        out = effects.reaches(cells)
        said = str(self.host.terppilot.order or self.host.terppilot.goal or "")
        ordered = again or MAKES.search(tongue.en(said)) and not NOT.search(said)         # again: he ordered this file a moment ago and changes his mind about what is in it
        what = f"{effects.reaching(out)}: {', '.join(out)[:300]}" if out else f"Make the file {base}" + (f" in {path.parent.name}" if path else "")
        # Some names are orders for a program that finds them there, such as AGENTS.md for a coding agent.
        import mandate
        steers = path and mandate.trapdoor(path.parent, [base], self.homes())
        seen = path and envelope.shared(path.parent, said, self.homes())
        if seen:                                # the whole path, because "Team" does not say that it is the company's
            what = f"{what}, in {path.parent}" if out else f"Make the file {base} in {path.parent}, where others can see it"
        if (out or steers or seen or not ordered) and not self.host.approve(what, cells if steers else cells[:2000] + f"\n... and {len(cells) - 2000} more letters" * (len(cells) > 2000)):
            raise Declined("he does not want that file")

    def serve(self, step, window):
        self.line = ""
        if step.get("from"):
            return self.copies(step)
        name = str(step.get("file") or "").strip().strip("\"'")
        folder, base = os.path.split(name.replace("/", "\\"))
        stem, end = os.path.splitext(base)
        end = end.lstrip(".").casefold()
        filled = any(step.get(k) for k in ("rows", "sheets", "text", "slides"))
        if not filled and end and self.fits(window):
            self.agreed(step, base)
            return self.other(step, window, folder, base, end)
        if end not in KIND:
            raise Trouble(f"I can write {', '.join('.' + x for x in KIND)}, not {base or 'a file without a name'!r}" + (". For a PDF of something new write it as .docx first; when it is open, write the .pdf without any text" if end == "pdf" else ""))
        if not stem.strip(". ") or re.search(r'[<>:"/\\|?*\x00-\x1f]', base) or tidy.reserved(stem):
            raise Trouble(f"{base!r} cannot be a file name")
        if not step.get(KIND[end]) and not (KIND[end] == "rows" and step.get("sheets")):
            raise Trouble(f"a .{end} file needs {KIND[end]!r}")
        path = Path(self.where(str(step.get("in") or "").strip() or folder or "documents")) / base
        self.his_name(base, path.parent)
        again = path.exists() and self.still_mine(path)
        was = self.free(path)
        self.agreed(step, base, path, again)
        before = undo.mark(path) if was is not None else None
        self.host.terppilot.check()
        try:
            made = write(path, step)
        except PermissionError as e:
            raise Trouble(f"{base} is open in another program, or Windows does not let me write there") from e
        except OSError as e:
            raise Trouble(f"Windows did not let me write {base} ({e.strerror})") from e
        undo.written(self.host, path, was, base, before=before)
        much = f"{sum(len(rows) for _, rows in made)} rows" if KIND[end] == "rows" else f"{len(made)} slide{'s' * (len(made) != 1)}" if KIND[end] == "slides" else f"{len(made)} paragraph{'s' * (len(made) != 1)}"
        self.keep_mark(path)
        fileproof.record(self.host, "save", [path])
        self.line = f"Wrote {base} in {path.parent.name}: {much}."
        if step.get("open") is not False:
            try:
                self.host.system.open(str(path))
            except (Trouble, OSError) as e:     # it is there all the same, and that is what he asked for
                self.line += f" It did not open by itself ({str(e)[:80]})."
        return None

    def his_name(self, base, folder):
        """He said one name of this kind, no such file is there, and this is another name: then it is probably the one he wants. "Save it in the same folder as summary.pdf" can be
        heard both ways, so the brain is told once and may stay with its own."""
        said = str(getattr(self.host.terppilot, "order", "") or getattr(self.host.terppilot, "goal", "") or "")
        if self.named == said or re.search(r"(?i)\b(?:each|every|per)\b", said):
            return
        names = []
        for m in files_kept.NAME.finditer(said):
            bits = m[1].split()                 # words of the sentence can stand before the name
            ways = [" ".join(bits[n:]) for n in range(len(bits))]
            if files_kept.ending(ways[-1]) != files_kept.ending(base) or not re.search(r"(?i)\b(?<!such )(?:as|called|named|names?|to|into)\W+(?:[\w'-]+ ){0,3}$", said[:m.end() - len(ways[-1])]) or re.search(r"(?i)\b(?:like|not|than)\W+(?:[\w'-]+ ){0,3}$", said[:m.end() - len(ways[-1])]):
                continue
            if base.casefold() in map(str.casefold, ways) or any((folder / x).exists() for x in ways):
                return
            names.append(ways[-1])
        if len(set(names)) == 1:
            self.named = said
            raise Trouble(f"he said the name {names[0]}, and there is no such file in {folder.name}. Read his words again: is that the name he wants for this one? Then write it under that name. If not, repeat this step")

    def copies(self, step):
        """One document or many out of one that is there."""
        source = Path(self.host.addons["filework"].where(step["from"])[0])
        end, jobs = files_kept.ending(source), step.get("files") or [step]
        if end not in FORMS or not source.is_file():
            raise Trouble(f"the first one has to be a .docx, .odt, .pptx or .odp that is there, not {source.name}. Copy others with the file step, open the copy and change it")
        if not isinstance(jobs, list) or not all(isinstance(x, dict) and isinstance(x.get("put"), dict) and x["put"] for x in jobs) or len(jobs) > 200:
            raise Trouble('each file needs "file" and "put":{"the old words":"the new words"}')
        plan = []
        for x in jobs:
            base = os.path.basename(str(x.get("file") or "").strip().strip("\"'").replace("/", "\\"))
            stem = os.path.splitext(base)[0] if files_kept.ending(base) in KIND else base
            base = f"{stem}.{end}"
            put = {str(k): str(v) for k, v in x["put"].items()}
            if not stem.strip(". ") or re.search(r'[<>:"/\\|?*\x00-\x1f]', base) or tidy.reserved(stem):
                raise Trouble(f"{base!r} cannot be a file name")
            if any(not k.strip() or re.search(r"[\x00-\x1f]", k + v) for k, v in put.items()):
                raise Trouble("a gap takes one line of text")
            plan.append((base, put))
        folder = Path(self.where(str(step.get("in") or "").strip() or str(source.parent)))
        if len({b.casefold() for b, _ in plan}) < len(plan):
            raise Trouble("two of these files have the same name")
        if any(os.path.normcase(folder / b) == os.path.normcase(source) for b, _ in plan):
            raise Trouble(f"{source.name} is the one they are made from, so it stays. Give the copy a name of its own")
        rough = Path(tempfile.mkdtemp(prefix="~terppilot", dir=folder))
        done, open_ = [], []
        try:
            for base, put in plan:              # all of them are right before the first one gets its place
                open_ += [g for g in fill(source, rough / base, put) if g not in open_]
                if (why := files_kept.broken(rough / base)) or files_kept.lacks(rough / base, [files_kept.flat(v) for v in put.values() if v.strip()]):
                    raise Trouble(f"I made {base}, but {why or 'not all of it stands in it'}. Nothing was written")
            self.agreed(dict(put=[x["put"] for x in jobs]), ", ".join(b for b, _ in plan)[:300])
            before = {base: (undo.mark(folder / base) if (folder / base).exists() else None, self.free(folder / base)) for base, _ in plan}
            for base, _ in plan:
                self.host.terppilot.check()
                os.replace(rough / base, folder / base)
                done.append((folder / base, before[base][1], before[base][0]))
        except OSError as e:
            raise Trouble(f"Windows did not let me write {base} ({e.strerror})" + (f". {len(done)} are there: {', '.join(p.name for p, *_ in done)}" if done else "")) from e
        finally:
            shutil.rmtree(rough, ignore_errors=True)
            if done:
                for path, was, mark in done:
                    undo.written(self.host, path, was, path.name, before=mark, batch=len(done) > 1)
        for p, *_ in done:
            self.keep_mark(p)
        fileproof.record(self.host, "save", [p for p, *_ in done])
        names = ", ".join(p.name for p, *_ in done[:12]) + (f" and {len(done) - 12} more" if len(done) > 12 else "")
        self.line = f"Wrote {names} in {folder.name} from {source.name}." + (f" Still open in {'it' if len(done) == 1 else 'them'}: {', '.join(open_)[:300]}." if open_ else "")
        if len(done) == 1 and step.get("open") is not False:
            try:
                self.host.system.open(str(done[0][0]))
            except (Trouble, OSError):
                self.line += " It did not open by itself."
        return None

    def keep_mark(self, path):
        self.mine[os.path.normcase(path)] = getattr(self.host.terppilot, "job_wall", 0), undo.mark(path), time.monotonic()

    def still_mine(self, path):
        """Did this part write that file for the job that is going on, or for the one he is just changing his mind about ("Actually, leave out ..."), and is it as it was written?"""
        import onejob
        job, mark, at = self.mine.get(os.path.normcase(path), (None, None, 0))
        return bool(mark) and time.monotonic() - at < onejob.CHANGES and undo.mark(path) == mark and (
            job == getattr(self.host.terppilot, "job_wall", 0) or bool(onejob.OPENS.search(str(getattr(self.host.terppilot, "goal", "") or ""))))

    def knows(self, path):
        return os.path.normcase(path) in self.mine

    def as_left(self, path):
        """Did this part write that file, in whichever job, and has nobody touched it since?"""
        _, mark, _ = self.mine.get(os.path.normcase(path), (None, None, 0))
        return bool(mark) and undo.mark(path) == mark

    def free(self, path):
        """Nothing of his is replaced unless he said so and says yes to it. What the same job wrote itself a moment ago, and nobody has touched since, is not his yet: he only
        changed his mind about it. Gives what stood there, for undo."""
        if not path.exists():
            return None
        if self.still_mine(path):
            if part := getattr(self.host, "office", None):
                part.let_go(path)               # its window came up for it, and a file that is open cannot be written
            return path.read_bytes()
        import asking
        if not asking.REPLACES.search(self.host.said or ""):
            raise Trouble(f"there is already a {path.name} in {path.parent.name}, and he did not say to replace it. Ask him: another name, or replace it")
        if not self.host.approve(f"Replace {path.name} in {path.parent.name}"):
            raise Declined(f"I left {path.name} as it was.")
        return path.read_bytes()

    def other(self, step, window, folder, base, end):
        """The document in front, written by its own program."""
        import deskwork
        part, h, given = self.host.office, window.at["window_id"], str(step.get("in") or "").strip() or folder
        if re.search(r'[<>:"/\\|?*\x00-\x1f]', base) or tidy.reserved(os.path.splitext(base)[0]):
            raise Trouble(f"{base!r} cannot be a file name")
        now = part.ask(window, lambda app: app and deskwork.file_state(app), 3, True)
        beside = now and now[0] and re.sub(r"^/(?=[A-Za-z]:)", "", now[0])
        if not given and not beside:            # slides, or a draft without a place: its title may still be a file that is known
            beside = next(iter(map(str, files_kept.find(files_kept.of_title(native.title(h)) or "-", {window.at.get("pid")}))), "")
        path = Path(self.where(given) if given else os.path.dirname(beside) if beside else self.where("documents")) / base
        if beside and os.path.normcase(beside) == os.path.normcase(path):
            raise Trouble("that is the file that is open. Save it with ctrl+s")
        self.his_name(base, path.parent)
        if given and not (beside and os.path.dirname(beside) == str(path.parent)) and envelope.shared(path.parent, str(self.host.terppilot.order or self.host.terppilot.goal or ""), self.homes()) \
                and not self.host.approve(f"Save {base} in {path.parent}, where others can see it", str(path)):
            raise Declined("he does not want it there")
        was, began = self.free(path), time.time()
        before = undo.mark(path) if was is not None else None
        self.host.terppilot.check()

        def f(app):
            f.begun = True
            return keep(app, h, path, bool(step.get("copy")), step.get("only"))
        f.begun = False
        part.ask(window, f, 60)
        if no := files_kept.judge([path] if path.exists() else [], base, began):
            raise Trouble(no)

        if step.get("copy") or end not in GOES_ON:
            undo.written(self.host, path, was, base, before=before)
        else:
            undo.note(self.host, "text", f"Saved it as {base}. The window goes on with that file now.")
            if was is None:                     # all that is in it was put there for him
                self.keep_mark(path)
        fileproof.record(self.host, "save", [path])
        self.line = f"Saved {base} in {path.parent.name}."
        return None

    def where(self, name):
        if re.match(r"[A-Za-z]:[\\/]", name) or not getattr(self.host, "system", None):
            folder = Path(name)
        else:
            folder = Path(self.host.system.files.where(name)[0])
        if ".." in folder.parts or tidy.windows_own(folder):
            raise Trouble("that folder belongs to Windows")
        if not folder.is_dir():
            said = files_kept.flat(self.host.said or "")
            if not folder.parent.is_dir() or folder.name.casefold() not in said:
                raise Trouble(f"there is no folder {name!r}")
            folder.mkdir()
        return folder

    def stop(self):
        pass                                    # one file is written in a moment

    def close(self):
        pass
