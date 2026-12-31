"""A story (story.py) on paper: an offer, a letter, a report, minutes or a checklist as a document with real styles.

Everything that is seen comes from a style, from the theme's colours and from its two fonts, so "Modify style" in Word or Writer changes the whole
document. In the user's own template its styles, header, footer and margins stay as they are, and only the words are new.
"""
import posixpath
import re
from xml.etree import ElementTree

import deckfile
import draftwords
from pack import HEAD, Pack, about, esc, width

WNS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" xmlns:w14="http://schemas.microsoft.com/office/word/2010/wordml" '
       'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
THEMED = dict(dk1="dark1", lt1="light1", dk2="dark2", lt2="light2")
SIZES = dict(letter=(12240, 15840), a4=(11906, 16838))
MARGIN = 1300               # twentieths of a point, at the left and the right
# What a style of ours is called in a template, in the order in which it is looked for
NAMES = {"Title": ["title"], "Subtitle": ["subtitle"], "Head": ["heading 1", "heading 2"], "Bullet": ["list bullet", "list paragraph"], "Text": ["body text", "normal"], "Lead": ["body text", "normal"], "Meta": ["normal"], "Cell": ["normal"]}


class Paper:
    def __init__(self, look=None, template=None, logo=None, size="letter"):
        self.look, self.logo, self.out, self.n = look, logo, [], 0
        self.pack = Pack(template) if template else Pack()
        self.main = next((to for kind, to in self.pack.links("").values() if kind == "officeDocument"), "word/document.xml")
        self.own = not template
        if template:
            self.clear()
        else:
            self.size = SIZES[size]
            self.wide = self.size[0] - 2 * MARGIN
            self.names = {k: k for k in NAMES}

    # ---- colours and letters --------------------------------------------------------
    def colour(self, role):
        name = self.look.roles[role].partition(":")[0]
        slot = self.look.map.get(name, name)
        return f'<w:color w:val="{self.look.rgb(role)}"' + (f' w:themeColor="{THEMED.get(slot, slot)}"' if ":" not in self.look.roles[role] else "") + "/>"

    def shade(self, role):
        name = self.look.roles[role].partition(":")[0]
        slot = self.look.map.get(name, name)
        return f'<w:shd w:val="clear" w:color="auto" w:fill="{self.look.rgb(role)}"' + (f' w:themeFill="{THEMED.get(slot, slot)}"' if ":" not in self.look.roles[role] else "") + "/>"

    @staticmethod
    def font(kind):
        name = "major" if kind == "head" else "minor"
        return f'<w:rFonts w:asciiTheme="{name}HAnsi" w:hAnsiTheme="{name}HAnsi" w:cstheme="{name}Bidi"/>'

    def run(self, words, how=""):
        return f'<w:r>{f"<w:rPr>{how}</w:rPr>" if how else ""}<w:t xml:space="preserve">{esc(words)}</w:t></w:r>'

    def para(self, words, style="Text", more="", how=""):
        name = self.names.get(style, style)
        bullet = "<w:numPr><w:ilvl w:val=\"0\"/><w:numId w:val=\"77\"/></w:numPr>" if style == "Bullet" and not self.own and self.bare else ""
        runs = words if words.startswith("<w:") else self.run(words, how) if words else ""
        return f'<w:p><w:pPr><w:pStyle w:val="{esc(name)}"/>{more if not bullet else bullet + more}</w:pPr>{runs}</w:p>'

    def add(self, *a, **k):
        self.out.append(self.para(*a, **k))

    # ---- our own styles ----------------------------------------------------------------
    def styles(self, tight):
        look, k, big = self.look, {1: .75, 0: 1, -1: 1.35}[tight], 1 if tight < 0 else 0         # a short paper gets larger letters and more air
        def one(name, title, size, role="ink", font="body", before=0, after=0, line=1.15, extra="", based="Normal", after_style="Text", more=""):
            return (f'<w:style w:type="paragraph" {"" if name in ("Title", "Subtitle") else "w:customStyle=" + chr(34) + "1" + chr(34)} w:styleId="{name}"><w:name w:val="{title}"/><w:basedOn w:val="{based}"/><w:next w:val="{after_style}"/><w:qFormat/>'
                    f'<w:pPr>{extra}<w:spacing w:before="{round(20 * before * k)}" w:after="{round(20 * after * k)}" w:line="{round(240 * line)}" w:lineRule="auto"/>{more}</w:pPr>'
                    f'<w:rPr>{self.font(font)}{self.colour(role)}<w:sz w:val="{round(2 * (size + big))}"/><w:szCs w:val="{round(2 * (size + big))}"/></w:rPr></w:style>')
        head = one("Head", "heading 1", 15, "accent" if not look.dark else "ink", "head", 20, 5, 1.0, "<w:keepNext/>", more="<w:outlineLvl w:val=\"0\"/>").replace(' w:customStyle="1"', "")
        fonts = f'<w:rPrDefault><w:rPr>{self.font("body")}<w:sz w:val="21"/><w:szCs w:val="21"/><w:lang w:val="{self.look.words["code"]}"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="0"/></w:pPr></w:pPrDefault>'
        return (f'<w:styles {WNS}><w:docDefaults>{fonts}</w:docDefaults><w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/></w:style>'
                '<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/><w:tblPr><w:tblInd w:w="0" w:type="dxa"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/><w:left w:w="0" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar></w:tblPr></w:style>'
                + one("Title", "Title", 28, "ink", "head", 0, 5, .98, "<w:keepNext/>", after_style="Subtitle") + one("Subtitle", "Subtitle", 13, "muted", "body", 0, 14) + head
                + one("Text", "Body Text", 10.5, before=0, after=7, line=1.22) + one("Lead", "Lead", 13, after=12, line=1.22) + one("Meta", "Details", 10.5, "muted", after=2)
                + one("Bullet", "List Bullet", 10.5, after=4, line=1.2, extra='<w:numPr><w:numId w:val="1"/></w:numPr>').replace(' w:customStyle="1"', "")
                + one("Cell", "Table Text", 10.5, line=1.1) + one("CellHead", "Table Heading", 9.5, "muted", line=1.1) + one("Figure", "Key Figure", 17, "ink", "head", line=1.0) + one("Label", "Key Figure Label", 9.5, "muted", after=3)
                + one("Header", "header", 9.5, "muted").replace(' w:customStyle="1"', "") + one("Footer", "footer", 9.5, "muted").replace(' w:customStyle="1"', "") + "</w:styles>")

    def dots(self):
        """What the style for list points draws in front of them."""
        return (f'<w:numbering {WNS}><w:abstractNum w:abstractNumId="1"><w:multiLevelType w:val="hybridMultilevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:pStyle w:val="Bullet"/><w:lvlText w:val="&#8226;"/><w:lvlJc w:val="left"/>'
                f'<w:pPr><w:ind w:left="300" w:hanging="300"/></w:pPr><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial"/>{self.colour("accent")}</w:rPr></w:lvl></w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="1"/></w:num></w:numbering>')

    # ---- his template --------------------------------------------------------------------
    def clear(self):
        """Only the words go. Styles, margins, headers, footers and what they show are the user's, byte for byte."""
        pack, tree = self.pack, ElementTree.fromstring(self.pack.parts[self.main])
        body, raw = tree.find(f"{W}body"), pack.parts[self.main].decode("utf-8")
        found = list(re.finditer(r"<w:sectPr\b.*?</w:sectPr>", raw, re.S))
        self.section = found[-1][0] if found else f'<w:sectPr><w:pgSz w:w="{SIZES["letter"][0]}" w:h="{SIZES["letter"][1]}"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>'
        self.root = re.search(r"<w:document\b[^>]*>", raw)[0]
        for prefix in ("w14", "wp", "a", "pic", "r"):
            if f"xmlns:{prefix}=" not in self.root:
                self.root = self.root[:-1] + " " + re.search(rf'xmlns:{prefix}="[^"]+"', WNS)[0] + ">"
        page, margin = (body.find(f"{W}sectPr/{W}{k}") if body.find(f"{W}sectPr") is not None else None for k in ("pgSz", "pgMar"))
        size = int(page.get(f"{W}w")) if page is not None else SIZES["letter"][0]
        self.size = size, int(page.get(f"{W}h")) if page is not None else SIZES["letter"][1]
        self.wide = size - sum(int(margin.get(f"{W}{k}")) if margin is not None else 1440 for k in ("left", "right"))
        links = pack.links(self.main)
        styles = ElementTree.fromstring(pack.parts[next(to for kind, to in links.values() if kind == "styles")])
        ids = {s.find(f"{W}name").get(f"{W}val").casefold(): s.get(f"{W}styleId") for s in styles.findall(f"{W}style") if s.get(f"{W}type") == "paragraph" and s.find(f"{W}name") is not None}
        plain = ids.get("normal", "Normal")
        self.names = {k: next((ids[n] for n in v if n in ids), plain) for k, v in NAMES.items()}
        self.bare = "list bullet" not in ids
        if self.bare:
            at = next((to for kind, to in links.values() if kind == "numbering"), None)
            mine = '<w:abstractNum w:abstractNumId="77"><w:multiLevelType w:val="hybridMultilevel"/><w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="&#8226;"/><w:lvlJc w:val="left"/><w:pPr><w:ind w:left="300" w:hanging="300"/></w:pPr></w:lvl></w:abstractNum>'
            num = '<w:num w:numId="77"><w:abstractNumId w:val="77"/></w:num>'
            if at:
                text = pack.parts[at].decode("utf-8")
                first = re.search(r"<w:num\b", text)
                text = text[:first.start()] + mine + text[first.start():] if first else re.sub(r"</w:numbering>", mine + "</w:numbering>", text)
                pack.parts[at] = re.sub(r"</w:numbering>", num + "</w:numbering>", text).encode()
            else:
                pack.link(self.main, "numbering", pack.add("word/numbering.xml", f"<w:numbering {WNS}>{mine}{num}</w:numbering>", "wordprocessingml.numbering"))
        theme = next((to for kind, to in links.values() if kind == "theme"), None)
        self.look = deckfile.Look.of(ElementTree.fromstring(pack.parts[theme]), {}) if theme else deckfile.Look("serious")
        pack.types[self.main] = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"

    # ---- blocks ------------------------------------------------------------------------------
    def table(self, rows, wide, head=False, sums=False, right=(), lines=True, lead=None, pad=70, fill=None, styles=None):
        """Lines between the rows only."""
        edge = lambda tag, size, role: f'<w:{tag} w:val="single" w:sz="{size}" w:space="0" w:color="{self.look.rgb(role)}"/>'
        out = f'<w:tbl><w:tblPr><w:tblW w:w="{sum(wide)}" w:type="dxa"/><w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar><w:tblLook w:val="0{"4" if not head else "6"}20"/></w:tblPr><w:tblGrid>' + "".join(f'<w:gridCol w:w="{w}"/>' for w in wide) + "</w:tblGrid>"
        for i, row in enumerate(rows):
            top, last = head and i == 0, i == len(rows) - 1
            total = sums and last
            under = edge("bottom", 8, "ink") if top or sums and i == len(rows) - 2 else edge("bottom", 4, "line") if lines and not last else ""
            out += f'<w:tr><w:trPr><w:cantSplit/>{"<w:tblHeader/>" if top else ""}</w:trPr>'
            for c, words in enumerate(row):
                size = '<w:sz w:val="19"/>' if top and not self.own else ""
                how = (self.font("head") + self.colour("ink") if self.own else "<w:b/>") if total else self.colour("accent") if lead == c and not top else ""
                just = f'<w:jc w:val="{"right" if c in right else "left"}"/>'
                keep = "" if last else "<w:keepNext/>"
                side = f'<w:ind w:left="{0 if c == 0 and not fill else 160}" w:right="{0 if c == len(row) - 1 and not fill else 160}"/>'
                room = f'<w:spacing w:before="{pad}" w:after="{pad}"/>'
                texts = words if isinstance(words, list) else [words]
                kinds = styles or ["CellHead" if top and self.own else "Cell"] * len(texts)
                paras = "".join(self.para(t, s, keep + (room if len(texts) == 1 else f'<w:spacing w:before="{140 if n == 0 else 0}" w:after="{0 if n == 0 else 140}"/>') + side + just, how + size) for n, (t, s) in enumerate(zip(texts, kinds)))
                out += f'<w:tc><w:tcPr><w:tcW w:w="{wide[c]}" w:type="dxa"/><w:tcBorders>{under}</w:tcBorders>{self.shade(fill) if fill else ""}<w:vAlign w:val="{"bottom" if top else "top"}"/></w:tcPr>{paras}</w:tc>'
            out += "</w:tr>"
        self.out.append(out + "</w:tbl>")

    def gap(self, points):
        """The little room after a table, which has none of its own."""
        self.out.append(f'<w:p><w:pPr><w:pStyle w:val="{self.names["Cell"]}"/><w:spacing w:before="0" w:after="0" w:line="{round(20 * points)}" w:lineRule="exact"/></w:pPr></w:p>')

    def widths(self, rows, right):
        """What the words need, and the rest to the columns with sentences."""
        cols = range(len(rows[0]))
        need = [round(20 * max(width(str(r[c]), self.look.head, 10.5) for r in rows)) + 340 for c in cols]
        spare = self.wide - sum(need)
        if spare >= 0:
            texts = [c for c in cols if c not in right] or list(cols)
            most = max(texts, key=lambda c: need[c])
            out = [n + (spare if c == most else 0) for c, n in zip(cols, need)]
        else:
            fixed = {c for c in cols if need[c] <= self.wide / len(need)}
            left, soft = self.wide - sum(need[c] for c in fixed), sum(need[c] for c in cols if c not in fixed)
            out = [need[c] if c in fixed else int(left * need[c] / soft) for c in cols]
        out[-1] += self.wide - sum(out)
        return out

    def facts(self, pairs):
        """The two to four things that decide, large, at the top."""
        n = len(pairs)
        size = min(17, *(int(17 * (self.wide / n - 340) / max(1, 20 * width(v, self.look.head, 17))) for _, v in pairs))
        if n > 4 or size < 11:
            return self.rows(pairs)
        wide = [self.wide // n] * (n - 1)
        wide.append(self.wide - sum(wide))
        if self.own:
            self.table([[[k, v] for k, v in pairs]], wide, fill="tint", styles=["Label", "Figure"])
            if size < 17:                   # the longest of them decides for all
                self.out[-1] = re.sub(r'(<w:pStyle w:val="Figure"/>.*?<w:r>)', rf'\1<w:rPr><w:sz w:val="{2 * size}"/></w:rPr>', self.out[-1])
        else:
            self.rows(pairs)
        self.gap(8)

    def rows(self, pairs):
        first = min(int(self.wide * .4), round(20 * max(width(str(k), self.look.head, 10.5) for k, _ in pairs)) + 400)
        self.table([list(p) for p in pairs], [first, self.wide - first], lead=0)
        self.gap(4)

    def figures(self, b):
        rows = ([b["head"]] if b.get("head") else []) + [[str(c) for c in r] for r in b["rows"]]
        data = rows[1:] if b.get("head") else rows
        right = [c for c in range(1, len(rows[0])) if all(re.fullmatch(r"[-+(]?\W{0,3}\d[\d.,:'’ ]*\W{0,3}(?:[a-zA-Z%/]{0,8})\)?|[-–—]?", r[c].strip()) for r in data)]
        self.table(rows, self.widths(rows, right), bool(b.get("head")), bool(b.get("total")), right)
        self.gap(4)

    def tasks(self, items):
        rows = [list(t) + [""] * (3 - len(t)) for t in items]
        keep = [0] + [c for c in (1, 2) if any(r[c] for r in rows)]
        if len(keep) == 1:
            for r in rows:
                self.add(r[0], "Bullet")
            return
        rows = [[self.look.words[("what", "who", "when")[c]] for c in keep]] + [[r[c] for c in keep] for r in rows]
        self.table(rows, self.widths(rows, [c for c in range(1, len(keep))]), True, right=())
        self.gap(4)

    def checks(self, items):
        """Boxes that can be ticked with a click, and printed as empty ones."""
        rows = []
        for item in items:
            do, *more = [item] if isinstance(item, str) else item
            rows.append([do, " · ".join(m for m in more if m)])
        side = max((round(20 * width(m, self.look.body, 10.5)) for _, m in rows), default=0)
        side = min(int(self.wide * .4), side + 200) if side else 0
        out = f'<w:tbl><w:tblPr><w:tblW w:w="{self.wide}" w:type="dxa"/><w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>'
        wide = [440, self.wide - 440 - side] + [side] * bool(side)
        out += "".join(f'<w:gridCol w:w="{w}"/>' for w in wide) + "</w:tblGrid>"
        for i, (do, more) in enumerate(rows):
            self.n += 1
            tick = ('<w:sdt><w:sdtPr><w:rPr><w:rFonts w:ascii="Segoe UI Symbol" w:hAnsi="Segoe UI Symbol" w:eastAsia="MS Gothic"/><w:sz w:val="26"/></w:rPr>' + f'<w:id w:val="{7000 + self.n}"/>'
                    '<w14:checkbox><w14:checked w14:val="0"/><w14:checkedState w14:val="2612" w14:font="Segoe UI Symbol"/><w14:uncheckedState w14:val="2610" w14:font="Segoe UI Symbol"/></w14:checkbox></w:sdtPr><w:sdtContent>'
                    f'<w:r><w:rPr><w:rFonts w:ascii="Segoe UI Symbol" w:hAnsi="Segoe UI Symbol" w:eastAsia="MS Gothic"/>{self.colour("accent")}<w:sz w:val="26"/></w:rPr><w:t>&#9744;</w:t></w:r></w:sdtContent></w:sdt>')
            edge = f'<w:tcBorders><w:bottom w:val="single" w:sz="4" w:space="0" w:color="{self.look.rgb("line")}"/></w:tcBorders>'
            room = '<w:spacing w:before="80" w:after="80"/>'
            cell = lambda w, inner: f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{edge}<w:vAlign w:val="center"/></w:tcPr>{inner}</w:tc>'
            out += '<w:tr><w:trPr><w:cantSplit/></w:trPr>' + cell(wide[0], self.para(tick, "Cell", '<w:spacing w:before="20" w:after="20"/>')) + cell(wide[1], self.para(do, "Cell", room))
            out += (cell(wide[2], self.para(more, "Cell", room + '<w:jc w:val="right"/>', self.colour("muted"))) if side else "") + "</w:tr>"
        self.out.append(out + "</w:tbl>")
        self.gap(4)

    def block(self, b):
        if b.get("head") and b["b"] != "table":
            self.add(b["head"], "Head")
        elif b.get("title"):
            self.add(b["title"], "Head")
        kind = b["b"]
        if kind == "text":
            for t in b["text"].split("\n"):
                self.add(t, "Text")
        elif kind == "points":
            pairs = deckfile.pairs(b["points"])
            if len(pairs) > 1 and all(d for _, d in pairs):
                return self.rows(pairs)
            for lead, detail in pairs:
                self.add(f"{lead}: {detail}" if detail else lead, "Bullet")
        else:
            {"facts": lambda: self.facts(b["facts"]), "table": lambda: self.figures(b), "tasks": lambda: self.tasks(b["tasks"]), "checks": lambda: self.checks(b["checks"])}[kind]()

    # ---- the kinds of paper ----------------------------------------------------------------------
    def picture(self, path, high, most):
        """The logo, inside a line of text."""
        at, ratio = self.pack.picture(path, posixpath.dirname(self.main))
        w = min(most, high * ratio)
        return at, f'<w:extent cx="{round(w * 914400)}" cy="{round(w / ratio * 914400)}"/>'.replace("w:", "wp:")

    def write(self, story):
        if story["kind"] == "letter":
            self.letter(story)
        else:
            self.add(story["title"], "Title")
            under = " · ".join(filter(None, (story.get("sub"), story.get("by"), story.get("date"))))
            if under:
                self.add(under, "Subtitle")
            if story.get("intro"):
                self.add(story["intro"], "Lead")
            for b in story["blocks"]:
                self.block(b)
            if story.get("open"):
                self.add(self.look.words["open"], "Head")
                for t in story["open"]:
                    self.add(t, "Bullet")
            if story["kind"] == "offer":
                self.accept()

    def accept(self):
        """Where the customer signs."""
        gap, half = 500, (self.wide - 500) // 2
        side = f'<w:tcBorders><w:top w:val="single" w:sz="6" w:space="0" w:color="{self.look.rgb("ink")}"/></w:tcBorders>'
        cell = lambda w, words, edge: f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{edge}</w:tcPr>{self.para(words, "CellHead" if self.own else "Cell", chr(60) + "w:spacing w:before=" + chr(34) + "60" + chr(34) + "/>")}</w:tc>'
        self.gap(46)
        self.out.append(f'<w:tbl><w:tblPr><w:tblW w:w="{self.wide}" w:type="dxa"/><w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid><w:gridCol w:w="{half}"/><w:gridCol w:w="{gap}"/><w:gridCol w:w="{half}"/></w:tblGrid>'
                        f'<w:tr><w:trPr><w:cantSplit/></w:trPr>{cell(half, self.look.words["accepted"], side)}{cell(gap, "", "")}{cell(half, self.look.words["date"], side)}</w:tr></w:tbl>')

    def letter(self, s):
        for t in s.get("from") or []:
            self.add(t, "Meta")
        self.gap(26)
        if s.get("date"):
            self.add(s["date"], "Text")
            self.gap(12)
        for t in s.get("to") or []:
            self.add(t, "Text", '<w:spacing w:after="0"/>')
        self.gap(26)
        if s.get("title"):
            self.add(s["title"], "Head")
        self.add(s["greeting"], "Text")
        for t in s["body"]:
            self.block(t) if isinstance(t, dict) else self.add(t, "Text")
        self.gap(6)
        self.add(s["closing"], "Text")
        self.gap(34)
        for t in s.get("sign") or []:
            self.add(t, "Text", '<w:spacing w:after="0"/>')
        if s.get("open"):
            self.add("Still open before this goes out" if self.look.words["name"] == "English" else self.look.words["open"], "Head")
            for t in s["open"]:
                self.add(t, "Bullet")

    def save(self, path, story, tight=0):
        pack = self.pack
        body = "".join(self.out)
        if self.own:
            pack.link("", "officeDocument", self.main)
            pack.link(self.main, "styles", pack.add("word/styles.xml", self.styles(tight), "wordprocessingml.styles"))
            pack.link(self.main, "theme", pack.add("word/theme/theme1.xml", deckfile.theme(self.look), "theme"))
            pack.link(self.main, "numbering", pack.add("word/numbering.xml", self.dots(), "wordprocessingml.numbering"))
            pack.link(self.main, "settings", pack.add("word/settings.xml", f'<w:settings {WNS}><w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat></w:settings>', "wordprocessingml.settings"))
            refs = ""
            if self.logo:
                pack.add("word/header1.xml", "", "wordprocessingml.header")
                at, size = self.picture(self.logo, .5, 2.2)
                i = pack.link("word/header1.xml", "image", at)
                ext = size.replace("wp:extent", "a:ext")
                pack.add("word/header1.xml", f'<w:hdr {WNS}><w:p><w:pPr><w:pStyle w:val="Header"/><w:jc w:val="right"/></w:pPr><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">{size}<wp:docPr id="1" name="Logo" descr="Logo"/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                         f'<pic:pic><pic:nvPicPr><pic:cNvPr id="1" name="Logo"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="{i}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/>{ext}</a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p></w:hdr>')
                refs += f'<w:headerReference w:type="default" r:id="{pack.link(self.main, "header", "word/header1.xml")}"/>'
            if story["kind"] != "letter":
                field = lambda name: f'<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> {name} </w:instrText></w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>'
                pack.add("word/footer1.xml", f'<w:ftr {WNS}><w:p><w:pPr><w:pStyle w:val="Footer"/><w:tabs><w:tab w:val="right" w:pos="{self.wide}"/></w:tabs></w:pPr>{self.run(story["name"])}<w:r><w:tab/></w:r>{self.run(self.look.words["page"] + " ")}{field("PAGE")}{self.run(" " + self.look.words["of"] + " ")}{field("NUMPAGES")}</w:p></w:ftr>', "wordprocessingml.footer")
                refs += f'<w:footerReference w:type="default" r:id="{pack.link(self.main, "footer", "word/footer1.xml")}"/>'
            top = 1250 if tight < 1 else 900
            section = f'<w:sectPr>{refs}<w:pgSz w:w="{self.size[0]}" w:h="{self.size[1]}"/><w:pgMar w:top="{top + 350 * bool(self.logo)}" w:right="{MARGIN}" w:bottom="{top}" w:left="{MARGIN}" w:header="600" w:footer="560" w:gutter="0"/></w:sectPr>'
            pack.add(self.main, f"<w:document {WNS}><w:body>{body}{section}</w:body></w:document>", "wordprocessingml.document.main")
        else:
            pack.parts[self.main] = (HEAD + f"{self.root}<w:body>{body}{self.section}</w:body></w:document>").encode()
        about(pack, story["name"])
        pack.save(path)


def write(story, path, look=None, template=None, logo=None, size="letter", tight=0):
    """The document as a file. tight: 1 sets the lines closer, -1 gives them more room. Gives the words that must all be found again in what is rendered."""
    paper = Paper(look or deckfile.Look(story.get("mood") if story.get("mood") != "bold" else "serious", story.get("seed", 0)), template, logo, size)
    paper.look.words = draftwords.words(story)
    paper.write(story)
    paper.save(path, story, tight)
    return [re.sub(r"\s+", " ", t).strip() for t in said(paper.out)]


def said(parts):
    """Every paragraph of the document, in order."""
    tree = ElementTree.fromstring(f"<x {WNS}>{''.join(parts)}</x>")
    texts = ("".join(t.text or "" for t in p.iter(f"{W}t")) for p in tree.iter(f"{W}p"))
    return [t for t in texts if t.strip() and t != "\u2610"]
