"""A story of a few pages (story.py) as a presentation: a master, one layout for each kind of page, placeholders, theme colours and theme fonts.

Every page is worked out as a handful of things with a place, in inches: text, lines, areas, a table, a chart, a picture. With our own look those
places become a layout, and the slide only fills in its placeholders, so a change in the master reaches every page. With the user's own template the
master and the layouts stay exactly as they are: the title goes into the template's title, and the rest is drawn inside the room its layout leaves
free, in the template's colours and fonts.
"""
import collections
import io
import re
from xml.etree import ElementTree

import draftwords
from pack import Pack, about, esc, lettering, lines, width

NS = ('xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"')
A, P = "{http://schemas.openxmlformats.org/drawingml/2006/main}", "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
GROUP = '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
W, H, LEFT = 13.333, 7.5, .85
Area = collections.namedtuple("Area", "x y w h")
Level = collections.namedtuple("Level", "size color font before align bullet", defaults=["ink", "body", 0, "l", False])
Thing = collections.namedtuple("Thing", "kind at data fill levels anchor name", defaults=[None, None, (), "t", ""])
Sheet = collections.namedtuple("Sheet", "name ground things")     # the first text is the title

# ink, paper, deep, tint, accent, three more for charts, muted, line. Each accent can carry white letters, and be read on its paper.
LOOKS = {
    "calm": [("17242B", "FFFFFF", "0F3D3E", "EDF3F1", "0B7067", "A9CCC6", "C28A2C", "3E5C76", "56666B", "CBD6D4", "Segoe UI Semibold", "band"),
             ("1C2333", "FFFFFF", "1F3557", "EEF2F7", "1F5FA8", "ABC0DC", "D08A3A", "4B7F6B", "5A6475", "CCD4DF", "Segoe UI Semibold", "round")],
    "serious": [("16191F", "FFFFFF", "1B2A41", "F0F2F5", "274C77", "B4C3D3", "A65E2E", "5B7553", "596170", "CDD2DA", "Segoe UI Semibold", "foot"),
                ("1B1B1B", "FFFFFF", "2B2B2B", "F2F2F0", "8C1C2B", "CBC7BF", "3C5A73", "B08A3E", "5F5F5C", "D0D0CC", "Segoe UI Semibold", "band")],
    "warm": [("22291F", "FFFFFF", "24452F", "F0F4EA", "2E7041", "B6CBAF", "C9862B", "55708A", "5B6656", "D0D9C8", "Georgia", "round"),
             ("2A2320", "FFFFFF", "5B2333", "F7F0F0", "9B2C46", "DFBCC4", "39707A", "C08A3E", "6B5F5C", "E0D3D2", "Georgia", "foot")],
    "playful": [("20202B", "FFFFFF", "B93412", "FDF0EA", "C8401B", "F0A48C", "1F6F78", "E0A526", "66606A", "EBD8CF", "Segoe UI Black", "round"),
                ("132A2E", "FFFFFF", "0A5C6B", "E9F5F5", "0A7387", "A9D5DB", "E08E1B", "C4483B", "51686C", "C6DDDF", "Segoe UI Black", "band")],
    "bold": [("121418", "F6F5F1", "FFC83D", "22262D", "FFC83D", "6A717E", "5FB3A1", "E5704B", "A9AFBA", "3B414B", "Segoe UI Black", "band"),
             ("141B2B", "F5F4F0", "FF8552", "222C40", "FF8552", "68738A", "F2C14E", "6FB6C9", "A7B0C2", "38445C", "Segoe UI Black", "round")]}


USUAL = {"4472C4", "156082", "4F81BD", "5B9BD5", "18A303", "0F6FC6"}            # nobody chose the colours that a new file has by itself


class Tight(ValueError):
    """Too many words for the room there is: {number of the page: what is too long}."""
    def __init__(self, pages):
        super().__init__("; ".join(f"page {n}: {why}" for n, why in pages.items()))
        self.pages = pages


def mix(a, b, k):
    """k parts of a in b."""
    return "".join(f"{round(int(a[i:i + 2], 16) * k + int(b[i:i + 2], 16) * (1 - k)):02X}" for i in (0, 2, 4))


def light(rgb):
    out = []
    for i in (0, 2, 4):
        c = int(rgb[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4)
    return .2126 * out[0] + .7152 * out[1] + .0722 * out[2]


def contrast(a, b):
    a, b = sorted((light(a), light(b)))
    return (b + .05) / (a + .05)


class Look:
    """What the colours and letters are called in the theme, and what they are, to see whether one can be read on the other."""
    words = draftwords.TONGUES["en"]            # ours on the page, in the language of the notes

    def __init__(self, mood="calm", seed=0, colours=()):
        """colours: the user's own, taken from a logo or from an earlier file."""
        kind = LOOKS.get(mood, LOOKS["calm"])
        *rgb, self.head, self.shape = kind[seed % len(kind)]
        self.body, self.own, self.dark, self.faces = "Segoe UI", True, mood == "bold", {}
        ink, paper, deep, tint, accent, second, third, fourth, muted, line = rgb
        if colours:
            deep, accent = self.brand(colours, paper if not self.dark else ink)
            second = mix(accent, "FFFFFF", .5)
            tint = mix(accent, ink if self.dark else paper, .16 if self.dark else .07)
            line = mix(accent, ink if self.dark else paper, .3 if self.dark else .22)
            third = next((c for c in colours if c not in (accent, deep)), third)
        self.theme = dict(dk1=ink, lt1=paper, dk2=tint if self.dark else deep, lt2=paper if self.dark else tint, accent1=accent, accent2=second, accent3=third, accent4=fourth, accent5=muted, accent6=line, hlink=accent, folHlink=muted)
        self.map = dict(bg1="dk1", tx1="lt1", bg2="dk2", tx2="lt2") if self.dark else dict(bg1="lt1", tx1="dk1", bg2="lt2", tx2="dk2")
        self.roles = dict(paper="bg1", ink="tx1", tint="bg2", deep="accent1" if self.dark else "tx2", on="bg1", accent="accent1", muted="accent5", line="accent6", soft="accent2", third="accent3")

    @staticmethod
    def brand(colours, paper):
        """The strongest of the colours that can be read on the paper is for accents, the darkest for large areas."""
        strong = [c for c in colours if contrast(c, paper) >= 4.5]
        accent = strong[0] if strong else colours[0]
        while contrast(accent, paper) < 4.5:        # the same tone, only darker, or lighter on a dark paper
            accent = "".join(f"{round(int(accent[i:i + 2], 16) * .92 + (0 if light(paper) > .4 else 20.4)):02X}" for i in (0, 2, 4))
        return min(strong or [accent], key=light) if light(paper) > .4 else accent, accent

    @classmethod
    def of(cls, theme, mapping):
        """From a template: the user's own colours and fonts, under the names his file has for them."""
        self = cls.__new__(cls)
        self.own, self.shape, self.faces, self.theme, self.map = False, "", {}, {}, dict(dict(bg1="lt1", tx1="dk1", bg2="lt2", tx2="dk2"), **mapping)
        for x in theme.find(f".//{A}clrScheme"):
            self.theme[x.tag.removeprefix(A)] = (x[0].get("lastClr") or x[0].get("val")).upper()
        fonts = [theme.find(f".//{A}{k}/{A}latin") for k in ("majorFont", "minorFont")]
        self.head, self.body = (f.get("typeface") for f in fonts)
        at = lambda name: self.theme[self.map.get(name, name)]
        self.dark = light(at("bg1")) < .3
        far = lambda name: contrast(at(name), at("bg1"))
        accent = next((n for n in ("accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "tx2") if far(n) >= 4.5), "tx1")
        deep = "tx2" if contrast(at("tx2"), at("bg1")) >= 7 else accent
        self.roles = dict(paper="bg1", ink="tx1", tint="bg2" if at("bg2") != at("bg1") and contrast(at("bg2"), at("tx1")) >= 7 else "tx1:5", deep=deep, on="bg1", accent=accent, muted="tx1:70", line="tx1:22",
                          soft=next((n for n in ("accent2", "accent3") if n != accent), "accent2"), third="accent3")
        return self

    def painted(self, tree, master, pages):
        """The letters that this layout really has. A template made in LibreOffice has its colours and fonts there and not in its theme, which then says what nobody chose."""
        for role, kind, styled in (("head", "title", "titleStyle"), ("body", "body", "bodyStyle")):
            spots = [sp.find(f"{P}txBody/{A}lstStyle/{A}lvl1pPr/{A}defRPr") for t in (tree, master) for sp in t.iter(f"{P}sp") if (ph := sp.find(f".//{P}ph")) is not None and ph.get("type", "body") == kind]
            spots = [s for s in [*spots, master.find(f"{P}txStyles/{P}{styled}/{A}lvl1pPr/{A}defRPr")] if s is not None]
            face = next((x.get("typeface") for s in spots if (x := s.find(f"{A}latin")) is not None), "+")
            if not face.startswith("+"):
                setattr(self, role, face)
                self.faces[role] = face
            if role == "body":
                ink = next((x.get("val").upper() for s in spots if (x := s.find(f"{A}solidFill/{A}srgbClr")) is not None), None)
        if self.theme["accent1"] not in USUAL or not ink:
            return
        said = " ".join(pages)
        seen = [c for c, _ in collections.Counter(re.findall(r'srgbClr val="([0-9A-Fa-f]{6})"', said)).most_common()]
        back = next((x.get("val").upper() for t in (tree, master) if (x := t.find(f"{P}cSld/{P}bg//{A}srgbClr")) is not None), None)
        paper = back if back and contrast(back, ink) > 3 else "FFFFFF" if light(ink) < .3 else "202428"
        strong = [c for c in seen if max(int(c[i:i + 2], 16) for i in (0, 2, 4)) - min(int(c[i:i + 2], 16) for i in (0, 2, 4)) > 50]
        accent = next((c for c in strong if contrast(c, paper) >= 4.5), ink)
        self.dark = light(paper) < .3
        self.roles = {k: "#" + v for k, v in dict(paper=paper, ink=ink, tint=mix(ink, paper, .06), deep=accent, on=paper, accent=accent, muted=mix(ink, paper, .8), line=mix(ink, paper, .25), soft=mix(accent, paper, .4), third=(strong + [accent])[0]).items()}

    def rgb(self, role):
        if self.roles[role][0] == "#":
            return self.roles[role][1:]
        name, _, part = self.roles[role].partition(":")
        value = self.theme[self.map.get(name, name)]
        if part:
            value = mix(value, self.theme[self.map["bg1"]], int(part) / 100)
        return value

    def colour(self, role):
        if self.roles[role][0] == "#":
            return f'<a:srgbClr val="{self.roles[role][1:]}"/>'
        name, _, part = self.roles[role].partition(":")
        if not part:
            return f'<a:schemeClr val="{name}"/>'
        k = int(part) * 1000
        return f'<a:schemeClr val="{name}"><a:lumMod val="{k}"/><a:lumOff val="{100000 - k}"/></a:schemeClr>' if not self.dark else f'<a:schemeClr val="{name}"><a:lumMod val="{k}"/></a:schemeClr>'

    def fill(self, role):
        return f"<a:solidFill>{self.colour(role)}</a:solidFill>" if role else "<a:noFill/>"

    def family(self, font):
        return self.head if font == "head" else self.body

    def tall(self, font):
        """A line of this font for each point of its size."""
        got = lettering(self.family(font), False)[0]
        return sum(got.getmetrics()) / 100 if got else 1.25


# ---- what stands where ----------------------------------------------------------
def high(look, paras, levels, wide, k=1):
    """Inches that these paragraphs take in this width."""
    total = 0
    for i, (text, n) in enumerate(paras):
        v = levels[n]
        size, font = round(v.size * k), look.family(v.font)
        room = 72 * wide - (1.1 * size if v.bullet else 0)
        total += lines(text, font, size, room) * size * look.tall(v.font) * (.94 if v.font == "head" else 1) + (v.before * k if i else 0)
    return total / 72


def fit(look, paras, levels, at, name="text", least=16):
    """The levels in the largest size that fits, from the one asked for down to the least."""
    for k in (1, .94, .88, .82, .76, .7, .64, .58):
        sized = tuple(v._replace(size=max(min(least, v.size), round(v.size * k)), before=round(v.before * k)) for v in levels)
        if high(look, paras, sized, at.w) <= at.h:
            return sized
    raise Tight({0: f"too many words for the room: {name}, {paras[0][0][:60]!r}"})


def text(look, at, paras, *levels, anchor="t", name="Text", least=16):
    at = Area(*at)
    return Thing("text", at, [(t, n) for t, n in paras if t], None, fit(look, [p for p in paras if p[0]], levels, at, name, least), anchor, name)


def rule(x, y, w, h=0, role="line", thick=1):
    return Thing("line", Area(x, y, w, h), thick, role)


def pairs(points):
    """[(lead, detail)], also from plain strings."""
    return [(p, "") if isinstance(p, str) else (p[0], p[1] if len(p) > 1 else "") for p in points]


def even(look, items, wide, levels, high_all, least):
    """The same letters in every column or row, so the size comes from the fullest of them."""
    for k in (1, .94, .88, .82, .76, .7, .64, .58):
        sized = tuple(v._replace(size=max(min(least, v.size), round(v.size * k))) for v in levels)
        if all(high(look, [(t, n) for t, n in zip(pair, (0, 1)) if t], sized, wide) <= high_all for pair in items):
            return sized
    worst = max(items, key=lambda pair: len(" ".join(pair)))
    raise Tight({0: f"too many words for the room: {worst[0][:60]!r}"})


def stack(look, points, a, big=28, small=24):
    """Up to four points under each other, with a line between them, spread over the height."""
    points, out = pairs(points), []
    pad = min(.32, a.h / len(points) * .16)
    levels = Level(big if any(d for _, d in points) else big + 2, "ink", "head"), Level(small, "muted", before=4)
    for k in (1, .94, .88, .82, .76, .7, .64, .58):             # a long point may take the room that a short one leaves
        sized = tuple(v._replace(size=max(16, round(v.size * k))) for v in levels)
        tall = [high(look, [(t, n) for t, n in zip(p, (0, 1)) if t], sized, a.w) for p in points]
        if sum(tall) + 2 * pad * len(points) <= a.h:
            break
    else:
        raise Tight({0: f"too many words for the room: {max(points, key=lambda p: len(' '.join(p)))[0][:60]!r}"})
    gap = min(.55, (a.h - sum(tall)) / len(points) / 2)
    y = a.y
    for i, (pair, h) in enumerate(zip(points, tall)):
        if i:
            out.append(rule(a.x, y, a.w))
            y += gap
        out.append(Thing("text", Area(a.x, y, a.w, h + .04), [(t, n) for t, n in zip(pair, (0, 1)) if t], None, sized, "t", f"Point {i + 1}"))
        y += h + gap
    return out


def grid(look, head, rows, a, size=20, sums=False, accent=None, most=.95):
    """A table with lines between the rows only. Numbers stand under each other on the right."""
    rows = [[str(c) for c in r] for r in rows]
    cols = range(len(rows[0]))
    number = [all(re.fullmatch(r"[-+(]?\W{0,3}\d[\d.,:'’ ]*\W{0,3}(?:[a-zA-Z%/]{0,8})\)?|[-–—]?", r[c].strip()) for r in rows) and any(r[c].strip() for r in rows) for c in cols]
    for size, whole in [(s, True) for s in range(size, 19, -1)] + [(s, False) for s in range(size, 15, -1)]:        # a little smaller is better than a name on two lines
        need = [max(max(width(t, look.head, size), width(t, look.body, size, True)) / 72 for t in ([head[c]] if head else []) + [r[c] for r in rows]) + .36 for c in cols]
        words = [max((width(w, look.head, size) / 72 for r in ([head] if head else []) + rows for w in r[c].split()), default=0) + .36 for c in cols]
        spare = a.w - sum(need)
        if whole and spare < 0:
            continue
        if spare >= 0:
            texts = [c for c in cols if not number[c]] or list(cols)
            wide = [n + (spare / len(texts) if c in texts else 0) for c, n in zip(cols, need)]
        else:                                       # only the columns with sentences give way
            fixed = {c for c in cols if need[c] <= a.w / len(need)}
            left, soft = a.w - sum(need[c] for c in fixed), sum(need[c] for c in cols if c not in fixed)
            wide = [need[c] if c in fixed else left * need[c] / soft for c in cols]
        if any(w < least for w, least in zip(wide, words)):
            continue
        line = size * look.tall("body") / 72
        tall = [max(lines(r[c], look.body, size, 72 * (wide[c] - .3)) for c in cols) * line + .2 for r in rows]
        top = .5 if head else 0
        if sum(tall) + top <= a.h:
            more = min(max(0, (a.h - top - sum(tall)) / len(rows)), max(0, most - sum(tall) / len(rows)))
            return Thing("table", Area(a.x, a.y, sum(wide), top + sum(tall) + more * len(rows)), dict(head=head, rows=rows, wide=wide, tall=[t + more for t in tall], number=number, sums=sums, size=size, accent=accent), None, (), "t", "Table")
    raise Tight({0: "the table has too many rows or words for one page"})


def titled(look, at, words):
    """The largest size in which a title fits its place in a template, up to the template's own."""
    return next((s for s in range(look.natural, max(17, round(look.natural * .5)), -1) if lines(words, look.head, s, 72 * (at.w - .25)) * s * look.tall("head") <= 72 * (at.h - .08)), None)


def title(look, at, words, size=32, color="ink", anchor="t", least=26):
    if not look.own:                                # in his template a title has his size, and a smaller one only if it would not fit
        size, least = look.natural, max(18, round(look.natural * .6))
        return text(look, at, [(words, 0)], Level(size, color, "head"), anchor=anchor, name="Title", least=least)._replace(levels=(Level(titled(look, at, words) or least, color, "head"),))
    return text(look, at, [(words, 0)], Level(size, color, "head"), anchor=anchor, name="Title", least=least)


def cover(look, p, _, by):
    """The first page. The user's own colour from edge to edge, the statement large at the bottom left."""
    x = [Thing("area", Area(W - 1.55, 0, 1.55, H), None, "accent"), Thing("round", Area(W - 4.1, -2.2, 6.2, 6.2), None, "accent"), Thing("area", Area(0, H - 1.25, W, 1.25), None, "accent")]
    decor = [x[("band", "round", "foot").index(look.shape)]]
    fore = "tint" if look.dark else "accent"
    if look.rgb(fore) == look.rgb("deep"):          # his logo has one strong colour: then its second one, or none
        fore = "third"
    decor = [d._replace(fill=fore) for d in decor]
    if look.dark and look.shape != "round":
        decor = [d._replace(fill="ink") for d in decor]
    wide, foot = (7.6 if look.shape == "round" else 9.9), H - 1.25 if look.shape == "foot" else H - .5
    out = [title(look, (LEFT, 1.65, wide, 3.1), p["title"], 60, "on", "b", 36)]
    if p.get("sub"):
        out.append(text(look, (LEFT, 4.98, wide, .95), [(p["sub"], 0)], Level(26, "on"), name="Subtitle", least=20))
    if by:
        out.append(text(look, (LEFT, foot - .02 if look.shape == "foot" else foot - .55, 9, .5), [(by, 0)], Level(18, "on"), anchor="ctr", name="Date and author"))
        if look.shape == "foot":
            out[-1] = out[-1]._replace(at=Area(LEFT, H - .88, 9, .5))
    return Sheet("Title", "deep", decor + out)


def beside(look, words, items, name):
    """The statement on the left and what proves it on the right. Two short points move towards the middle of the page, together with their statement."""
    things = stack(look, items, Area(6.35, .98, W - LEFT - 6.35, 5.55), 32, 26)
    head = title(look, (LEFT, .85, 4.75, 5.2), words, 36)
    used = max(things[-1].at.y + things[-1].at.h - .98, high(look, head.data, head.levels, 4.75))
    down = max(0, (5.4 - used) * .42)
    moved = [t._replace(at=t.at._replace(y=t.at.y + down, h=t.at.h - down if t is head else t.at.h)) for t in [head, *things]]
    return Sheet(name, "paper", moved)


def left_open(look, p):
    return [[look.words["open"], x[0].lower() + x[1:] if x[1:2].islower() else x] for x in p.get("open") or []]


def carries(look, p):
    """Has this page a place of its own for what is open? Otherwise it gets a line at the foot."""
    many = len(p.get("points") or []) + len(p.get("open") or [])
    return p.get("page") == "next" or look.own and many < (5 if p.get("page") == "number" else 6 if p.get("page") == "points" else 0)


def points(look, p, a, by):
    items = (p.get("points") or []) + (left_open(look, p) if carries(look, p) else [])
    if look.own and len(items) <= 1:
        x = [title(look, (LEFT, 1.3, 10.6, 3.4), p["title"], 48, "ink", "b", 34)]
        lead = [(": ".join(filter(None, pairs(items)[0])) if items else "", 0)]
        return Sheet("Statement", "tint", x + ([text(look, (LEFT, 4.95, 9.6, 1.4), lead, Level(28, "muted"), name="Proof", least=20)] if items else []))
    if look.own and len(items) <= 3:
        return beside(look, p["title"], items, f"Statement and {len(items)} points")
    both = pairs(items)
    if len(items) >= 4 and all(d for _, d in both):
        table = grid(look, None, both, a, 25, accent="lead")
        return Sheet("Statement and rows", "paper", [title(look, a.title, p["title"]), table])
    rest = stack(look, items, a, 24)
    down = max(0, a.h - (rest[-1].at.y + rest[-1].at.h - a.y)) * .3 if rest and len(items) < 3 else 0
    return Sheet(f"Statement and list of {len(items)}", "paper", [title(look, a.title, p["title"]), *(t._replace(at=t.at._replace(y=t.at.y + down)) for t in rest)])


def number(look, p, a, by):
    more = (p.get("points") or []) + (left_open(look, p) if carries(look, p) else [])
    if look.own:
        half = 6.0 if more else 7.2
        sizes = [text(look, (LEFT, 1.55, half - LEFT - .45, 2.6), [(p["number"], 0)], Level(s, "on", "head"), anchor="b", name="Number", least=s) for s in (150, 130, 112, 96, 84, 72, 60, 48) if width(p["number"], look.head, s) <= 72 * (half - LEFT - .5) and s * look.tall("head") * .94 <= 72 * 2.6][:1]
        if not sizes:
            raise Tight({0: "the big number is too long; put the unit into its label"})
        label = text(look, (LEFT, 4.3, half - LEFT - .5, 1.9), [(p["label"], 0)], Level(28, "on"), name="What it is", least=20)
        right = half + .75
        wide = W - LEFT - right
        head = title(look, (right, .85, wide, 1.9 if more else 5.4), p["title"], 32 if more else 38, "ink", "t" if more else "ctr", 24)
        rest = stack(look, more, Area(right, 3.05, wide, 3.5), 28, 24) if more else []
        down = max(0, 6.4 - rest[-1].at.y - rest[-1].at.h) * .42 if rest else 0
        head, *rest = [t._replace(at=t.at._replace(y=t.at.y + down)) for t in [head, *rest]]
        return Sheet(f"Number and {len(more)} points", "paper", [Thing("area", Area(0, 0, half, H), None, "deep"), head, sizes[0], label, *rest])
    half = a.w * .42 if more else a.w
    size = next((s for s in (120, 96, 80, 66, 54, 44) if width(p["number"], look.head, s) <= 72 * half), 36)
    x = [title(look, a.title, p["title"]), text(look, (a.x, a.y, half, a.h * .55), [(p["number"], 0)], Level(size, "accent", "head"), anchor="b", name="Number", least=36),
         text(look, (a.x, a.y + a.h * .58, half, a.h * .4), [(p["label"], 0)], Level(24, "ink"), name="What it is")]
    rest = stack(look, more, Area(a.x + half + .5, a.y, a.w - half - .5, a.h), 26, 22) if more else []
    down = (a.h - (rest[-1].at.y + rest[-1].at.h - a.y)) * .45 if rest else 0
    return Sheet("Number", "paper", x + [t._replace(at=t.at._replace(y=t.at.y + down)) for t in rest])


def compare(look, p, a, by):
    gap, out = .35, [title(look, a.title, p["title"])]
    wide, sides = (a.w - gap) / 2, [p["left"], p["right"]]
    texts = [[(s["name"], 0)] + [(": ".join(filter(None, q)), 1) for q in pairs(s["points"])] for s in sides]
    better = {"left": 0, "right": 1}.get(p.get("better"))
    levels = Level(32, "ink", "head"), Level(26, "ink", before=14, bullet=True)
    inner = Area(0, 0, wide - .8, a.h - .75)
    sized = min((fit(look, t, levels, inner, "comparison", 18) for t in texts), key=lambda v: v[1].size)
    tall = min(a.h, max(high(look, t, sized, inner.w) for t in texts) + 1.15)
    tall = max(tall, min(a.h, 4.2))
    for i, t in enumerate(texts):
        x, best = a.x + i * (wide + gap), i == better
        out.append(Thing("area", Area(x, a.y, wide, tall), None, "deep" if best else "tint"))
        out.append(Thing("text", Area(x + .4, a.y + .36, wide - .8, tall - .6), t, None, tuple(v._replace(color="on") for v in sized) if best else sized, "t", s_name(i)))
    return Sheet("Comparison" + ("" if better is None else f", {'left' if better == 0 else 'right'} is better"), "paper", out)


def s_name(i):
    return ("Left side", "Right side")[i]


def timeline(look, p, a, by):
    steps = pairs(p["steps"])
    if len(steps) > 5:
        return Sheet("Dates in rows", "paper", [title(look, a.title, p["title"]), grid(look, None, steps, a, 24, accent="lead")])
    n, gap = len(steps), .3
    wide = (a.w - gap * (n - 1)) / n
    y = a.y + a.h * .36
    for big, small in ((34, 26), (30, 24), (26, 22), (24, 20), (22, 18)):
        sized = Level(big, "accent", "head"), Level(small, "ink")
        if all(lines(d, look.head, big, 72 * wide) == 1 and high(look, [(t, 1)], sized, wide) <= a.h * .55 for d, t in steps):
            break
    out = [title(look, a.title, p["title"]), rule(a.x, y, a.w, role="accent", thick=2.5)]
    for i, (when, what) in enumerate(steps):
        x, last = a.x + i * (wide + gap), i == n - 1
        r = .15 if last else .1
        out.append(Thing("round", Area(x, y - r, 2 * r, 2 * r), None, "accent" if last else "paper", ("accent",)))
        out.append(text(look, (x, a.y, wide, a.h * .36 - .25), [(when, 0)], sized[0], anchor="b", name=f"Date {i + 1}"))
        if what:
            out.append(text(look, (x, y + .36, wide, a.h * .55), [(what, 0)], sized[1], name=f"Step {i + 1}"))
    return Sheet(f"Timeline of {n}", "paper", out)


def process(look, p, a, by):
    steps = pairs(p["steps"])
    n, gap = len(steps), .45
    if n > 5:
        return Sheet("Steps in rows", "paper", [title(look, a.title, p["title"]), grid(look, None, [(str(i), " · ".join(filter(None, s))) for i, s in enumerate(steps, 1)], a, 24, accent="lead")])
    wide = (a.w - gap * (n - 1)) / n
    sized = even(look, steps, wide, (Level(30 if n < 5 else 24, "ink", "head"), Level(24 if n < 5 else 20, "muted", before=6)), a.h - 1.6, 18)
    used = 1.25 + max(high(look, [(t, k) for t, k in zip(s, (0, 1)) if t], sized, wide) for s in steps)
    top = a.y + (a.h - used) * .38
    out = [title(look, a.title, p["title"])]
    for i, pair in enumerate(steps):
        x = a.x + i * (wide + gap)
        out.append(text(look, (x, top, wide - .3, 1.05), [(str(i + 1), 0)], Level(60, "accent", "head"), anchor="b", name=f"Number {i + 1}"))
        if i < n - 1:
            out.append(Thing("arrow", Area(x + .85, top + .68, wide + gap - 1.05, 0), 1.75, "line"))
        out.append(Thing("text", Area(x, top + 1.25, wide, a.y + a.h - top - 1.25), [(t, k) for t, k in zip(pair, (0, 1)) if t], None, sized, "t", f"Step {i + 1}"))
    return Sheet(f"Process of {n}", "paper", out)


def table(look, p, a, by):
    note = p.get("note")
    if len(p["rows"][0]) < 4 and len(p["rows"]) < 7 and all(len(c) < 28 for r in p["rows"] for c in r):         # a small table is no wider than the eye can follow, and larger
        t = grid(look, p["head"], p["rows"], a._replace(w=a.w * (.62 if note else .8)), 28, bool(p.get("total")), most=.8)
        side = text(look, (a.x + a.w * .7, a.y + .2, a.w * .3, t.at.h - .2), [(note, 0)], Level(24, "ink"), anchor="ctr", name="Note", least=18) if note else None
        return Sheet("Small table", "paper", [title(look, a.title, p["title"]), t] + [side] * bool(note))
    room = a._replace(h=a.h - .65) if note else a
    t = grid(look, p["head"], p["rows"], room, 24, bool(p.get("total")), most=.72)
    out = [title(look, a.title, p["title"]), t]
    return Sheet("Table", "paper", out + ([text(look, (a.x, t.at.y + t.at.h + .25, a.w, .5), [(note, 0)], Level(18, "muted"), name="Note")] if note else []))


def chart(look, p, a, by):
    note = p.get("note")
    if p.get("kind") == "line" and len(p["values"]) < 7:        # a few numbers are compared more easily as columns
        p = dict(p, kind="column")
    side = a.w * .3 if note else 0
    out = [title(look, a.title, p["title"]), Thing("chart", Area(a.x, a.y, a.w - side - (.5 if note else 0), a.h), p, None, (), "t", "Chart")]
    if note:
        out.append(text(look, (a.x + a.w - side, a.y + .3, side, a.h - .6), [(note, 0)], Level(24, "ink"), anchor="ctr", name="What it means", least=18))
    return Sheet("Chart" + (" and note" if note else ""), "paper", out)


def quote(look, p, a, by):
    words = "\u201c" + p["words"].strip("\"\u201c\u201d ") + "\u201d"
    if look.own:
        x = [title(look, (LEFT + .3, 1.1, 10.4, 4.1), words, 44, "ink", "ctr", 28)._replace(name="Quote")]
        return Sheet("Quote", "tint", x + [text(look, (LEFT + .3, 5.45, 10, .6), [(p.get("by") or "", 0)], Level(20, "accent", "head"), name="Who said it")] * bool(p.get("by")))
    x = [title(look, a.title, p.get("title") or p.get("by") or "In their words"), text(look, (a.x, a.y, a.w, a.h * .75), [(words, 0)], Level(36, "ink", "head"), anchor="ctr", name="Quote", least=24)]
    return Sheet("Quote", "paper", x + [text(look, (a.x, a.y + a.h * .8, a.w, .6), [(p.get("by") or "", 0)], Level(18, "muted"), name="Who said it")] * bool(p.get("by") and p.get("title")))


def picture(look, p, a, by):
    items = p.get("points") or []
    if look.own:
        x = 7.1
        head = title(look, (LEFT, .85, x - LEFT - .7, 2.4 if items else 5.4), p["title"], 34, anchor="t" if items else "ctr")
        rest = stack(look, items, Area(LEFT, 3.45, x - LEFT - .7, 3.1), 24, 18) if items else []
        return Sheet(f"Picture and {len(items)} points", "paper", [Thing("picture", Area(x, 0, W - x, H), p["file"], None, (), "t", p.get("alt") or p["title"]), head, *rest])
    half = a.w * .5
    x = [title(look, a.title, p["title"]), Thing("picture", Area(a.x + half + .3, a.y, a.w - half - .3, a.h), p["file"], None, (), "t", p.get("alt") or p["title"])]
    return Sheet("Picture", "paper", x + (stack(look, items, Area(a.x, a.y, half - .1, a.h), 26, 22) if items else []))


def following(look, p, a, by):
    """Who does what by when, and beside it, once, what the notes left open."""
    steps, still = [list(s) + [""] * (3 - len(s)) for s in p.get("steps") or []], p.get("open") or []
    if look.own and not still and len(steps) < 2:              # one thing to do is a statement, not a table with one row
        what, who, when = steps[0] if steps else ("", "", "")
        when = "" if when.casefold() in ("now", "next", "soon") else when
        seen = p["title"].casefold()
        rest = " · ".join(x for x in (who, when) if x and x.casefold() not in seen)
        new = {w for w in re.findall(r"\w{4,}", what.casefold()) if w[:5] not in seen}
        return points(look, dict(p, points=[x for x in [": ".join(filter(None, (what if len(new) > 1 else "", rest)))] if x]), a, by)
    if look.own and len(steps) == len(still) == 1 and not steps[0][1] and steps[0][2].casefold() in p["title"].casefold() and len({w for w in re.findall(r"\w{4,}", steps[0][0].casefold()) if w[:5] not in p["title"].casefold()}) < 3:
        return points(look, dict(p, points=[f"{look.words['open']}: " + (still[0][0].lower() + still[0][1:] if still[0][1:2].islower() else still[0])]), a, by)       # the title says the step already
    if look.own and not steps and len(still) <= 4:
        return beside(look, p["title"], still, f"Open points, {len(still)}")
    out = [title(look, a.title, p["title"])]
    if steps:
        side = 4.4 if still else 0
        room = a._replace(w=a.w - side - .45 * bool(side))
        keep = [0] + [c for c in (1, 2) if any(s[c] for s in steps)]
        head = [look.words[("what", "who", "when")[c]] for c in keep] if len(keep) > 1 else None
        out.append(grid(look, head, [[s[c] for c in keep] for s in steps], room, 26, accent="last" if 2 in keep else None, most=1.15))
        if still:
            box = Area(a.x + a.w - side, a.y, side, a.h)
            words = [(look.words["open"], 0)] + [(s, 1) for s in still]
            sized = fit(look, words, (Level(26, "ink", "head"), Level(24, "ink", before=9, bullet=True)), Area(0, 0, side - .7, a.h - .7), "open points", 18)
            tall = min(a.h, max(out[-1].at.h, high(look, words, sized, side - .7) + .8, 3.2))
            out += [Thing("area", box._replace(h=tall), None, "tint"), Thing("text", Area(box.x + .35, box.y + .32, side - .7, tall - .5), words, None, sized, "t", "Still open")]
    else:
        out += stack(look, still, a, 24)
    return Sheet("Next steps" + " and open points" * bool(steps and still), "paper", out)


PAGES = dict(title=cover, points=points, number=number, compare=compare, timeline=timeline, process=process, table=table, chart=chart, quote=quote, picture=picture, next=following)


class Room(Area):
    """The free area of a page, which also knows where the title goes."""
    title = None

    def _replace(self, **k):
        new = Room(*super()._replace(**k))
        new.title = self.title
        return new


# ---- as XML ------------------------------------------------------------------------
def emu(v):
    return round(v * 914400)


def frame(at, tag="a:xfrm"):
    return f'<{tag}><a:off x="{emu(at.x)}" y="{emu(at.y)}"/><a:ext cx="{emu(at.w)}" cy="{emu(at.h)}"/></{tag}>'


def style(look, v, tag):
    """One level of a text, as the layout has it."""
    marks = f'<a:buClr>{look.colour(v.color)}</a:buClr><a:buFont typeface="Arial"/><a:buChar char="&#8226;"/>' if v.bullet else "<a:buNone/>"
    dent = round(v.size * 1.1 * 12700) if v.bullet else 0
    pct = 94000 if v.font == "head" else 100000
    return (f'<a:{tag} marL="{dent}" indent="{-dent}" algn="{v.align}"><a:lnSpc><a:spcPct val="{pct}"/></a:lnSpc><a:spcBef><a:spcPts val="{round(100 * v.before)}"/></a:spcBef><a:spcAft><a:spcPts val="0"/></a:spcAft>{marks}'
            f'<a:defRPr sz="{round(100 * v.size)}" b="0" i="0" cap="none">{look.fill(v.color)}{latin(look, v.font)}</a:defRPr></a:{tag}>')


def latin(look, font):
    return f'<a:latin typeface="{esc(look.faces[font])}"/>' if font in look.faces else f'<a:latin typeface="+m{"j" if font == "head" else "n"}-lt"/>'


def styles(look, levels):
    return "<a:lstStyle>" + "".join(style(look, v, f"lvl{i}pPr") for i, v in enumerate(levels, 1)) + "</a:lstStyle>"


def body(look, thing, extra="", inside="<a:lstStyle/>", size=None):
    def how(n):
        """LibreOffice gives the dots of one text the colour of another one's, unless it stands with the words."""
        dot = f"<a:buClr>{look.colour(thing.levels[n].color)}</a:buClr>" if n < len(thing.levels) and thing.levels[n].bullet else ""
        return f'<a:pPr lvl="{n}">{dot}</a:pPr>' if n else ""
    size = f' sz="{100 * size}"' if size else ""
    paras = "".join(f'<a:p>{how(n)}<a:r><a:rPr lang="en-US"{size} dirty="0"/><a:t>{esc(t)}</a:t></a:r></a:p>' for t, n in thing.data)
    return f"<p:txBody>{extra or '<a:bodyPr/>'}{inside}{paras}</p:txBody>"


def box(anchor):
    return f'<a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="{anchor}"><a:noAutofit/></a:bodyPr>'


def shape(n, look, t):
    """A line, an area, a dot: nothing in it to read."""
    if t.kind in ("line", "arrow"):
        end = '<a:tailEnd type="triangle"/>' if t.kind == "arrow" else ""
        return (f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{n}" name="Line {n}"/><p:cNvCxnSpPr/><p:nvPr userDrawn="1"/></p:nvCxnSpPr><p:spPr>{frame(t.at)}<a:prstGeom prst="line"><a:avLst/></a:prstGeom>'
                f'<a:ln w="{round(12700 * t.data)}">{look.fill(t.fill)}{end}</a:ln></p:spPr></p:cxnSp>')
    edge = f'<a:ln w="28575">{look.fill(t.levels[0])}</a:ln>' if t.levels else "<a:ln><a:noFill/></a:ln>"
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="Area {n}"/><p:cNvSpPr/><p:nvPr userDrawn="1"/></p:nvSpPr><p:spPr>{frame(t.at)}<a:prstGeom prst="{"ellipse" if t.kind == "round" else "rect"}"><a:avLst/></a:prstGeom>'
            f'{look.fill(t.fill)}{edge}</p:spPr></p:sp>')


def cells(n, look, t):
    d, size, at = t.data, t.data["size"], t.at
    if size * look.tall("body") / 72 + .2 > min(d["tall"]) + .01:
        raise Tight({0: "the rows of the table are too low"})
    none = "".join(f'<a:{k} w="0"><a:noFill/></a:{k}>' for k in ("lnL", "lnR"))

    def cell(words, c, role, font, under, thick=9525, over=False, sz=size, bold=0):
        right = d["number"][c] and len(d["wide"]) > 1 and d["accent"] is None
        edge = f'<a:lnB w="{thick}">{look.fill(under)}</a:lnB>' if under else '<a:lnB w="0"><a:noFill/></a:lnB>'
        top = f'<a:lnT w="19050">{look.fill("ink")}</a:lnT>' if over else '<a:lnT w="0"><a:noFill/></a:lnT>'
        run = f'<a:r><a:rPr lang="en-US" sz="{100 * sz}" b="{bold}" dirty="0">{look.fill(role)}{latin(look, font)}</a:rPr><a:t>{esc(words)}</a:t></a:r>' if words else f'<a:endParaRPr lang="en-US" sz="{100 * sz}"/>'
        return (f'<a:tc><a:txBody><a:bodyPr/><a:lstStyle/><a:p><a:pPr algn="{"r" if right else "l"}"/>{run}</a:p></a:txBody>'
                f'<a:tcPr marL="{0 if c == 0 else emu(.15)}" marR="{0 if right and c == len(d["wide"]) - 1 else emu(.15)}" marT="{emu(.08)}" marB="{emu(.08)}" anchor="ctr">{none}{top}{edge}<a:noFill/></a:tcPr></a:tc>')
    out = ""
    if d["head"]:
        out += f'<a:tr h="{emu(.5)}">' + "".join(cell(w, c, "muted", "body", "ink", 19050, sz=min(20, size)) for c, w in enumerate(d["head"])) + "</a:tr>"
    for i, row in enumerate(d["rows"]):
        last = i == len(d["rows"]) - 1
        total = d["sums"] and last
        out += f'<a:tr h="{emu(d["tall"][i])}">' + "".join(
            cell(w, c, "accent" if d["accent"] == "lead" and c == 0 or d["accent"] == "last" and c == len(row) - 1 else "ink", "head" if d["accent"] == "lead" and c == 0 else "body",
                 None if last or d["sums"] and i == len(d["rows"]) - 2 else "line", over=total, bold=int(total)) for c, w in enumerate(row)) + "</a:tr>"
    wide = "".join(f'<a:gridCol w="{emu(w)}"/>' for w in d["wide"])
    return (f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{n}" name="Table {n}"/><p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>{frame(at, "p:xfrm")}'
            f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table"><a:tbl><a:tblPr{" firstRow=" + chr(34) + "1" + chr(34) if d["head"] else ""}/><a:tblGrid>{wide}</a:tblGrid>{out}</a:tbl></a:graphicData></a:graphic></p:graphicFrame>')


def number_format(p):
    """How the numbers of a chart are written: with their own sign, and with as many decimals as the notes have."""
    unit, places = p.get("unit") or "", max((len(str(v).partition(".")[2]) if v != int(v) else 0) for v in p["values"])
    core = "#,##0" + ("." + "0" * places if places else "")
    sign = unit.replace('"', "")
    if sign in ("$", "€", "£", "¥"):
        return f'"{sign}"{core}'
    return f'{core}"{sign}"' if len(sign) < 2 and sign else core         # a word behind every number only takes its room


def series(p):
    """[(name, its numbers)], one row of numbers or two."""
    return [(p.get("name") or "Value", p["values"])] + ([(p["second"]["name"], p["second"]["values"])] if p.get("second") else [])


def workbook(p):
    """The numbers behind the chart, for "Edit data"."""
    book = Pack()
    main = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    cell = lambda at, v: f'<c r="{at}"><v>{v}</v></c>' if isinstance(v, (int, float)) else f'<c r="{at}" t="inlineStr"><is><t>{esc(v)}</t></is></c>'
    columns = [["", *p["labels"]]] + [[name, *values] for name, values in series(p)]
    rows = "".join(f'<row r="{i}">' + "".join(cell(f"{'ABC'[c]}{i}", v) for c, v in enumerate(row)) + "</row>" for i, row in enumerate(zip(*columns), 1))
    book.add("xl/workbook.xml", f'<workbook xmlns="{main}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>', "spreadsheetml.sheet.main")
    book.add("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{main}"><sheetData>{rows}</sheetData></worksheet>', "spreadsheetml.worksheet")
    book.link("xl/workbook.xml", "worksheet", "xl/worksheets/sheet1.xml")
    book.link("", "officeDocument", "xl/workbook.xml")
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def plot(look, p):
    """One set of numbers. The one that matters is in the accent colour and the others step back."""
    two = len(series(p)) > 1
    n, kind, mark, form = len(p["values"]), p.get("kind", "column"), None if two else p.get("mark"), esc(number_format(p))
    size = lambda s, role: f'<c:txPr><a:bodyPr/><a:lstStyle/><a:p><a:pPr><a:defRPr sz="{s}00" b="0">{look.fill(role)}{latin(look, "body")}</a:defRPr></a:pPr><a:endParaRPr lang="en-US"/></a:p></c:txPr>'
    cats = "".join(f'<c:pt idx="{i}"><c:v>{esc(v)}</c:v></c:pt>' for i, v in enumerate(p["labels"]))
    line = kind == "line"
    dots = "" if line or mark is None else f'<c:dPt><c:idx val="{mark}"/><c:invertIfNegative val="0"/><c:bubble3D val="0"/><c:spPr>{look.fill("accent")}</c:spPr></c:dPt>'
    show = '<c:showLegendKey val="0"/><c:showVal val="1"/><c:showCatName val="0"/><c:showSerName val="0"/><c:showPercent val="0"/><c:showBubbleSize val="0"/>'
    mute = "".join(f'<c:dLbl><c:idx val="{i}"/><c:delete val="1"/></c:dLbl>' for i in range(1, n - 1) if line and i != mark and p["values"][i] != max(p["values"]))
    labels = f'<c:dLbls>{mute}<c:numFmt formatCode="{form}" sourceLinked="0"/><c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>{size(20 if n < 9 else 16, "ink")}<c:dLblPos val="{"t" if line else "outEnd"}"/>{show}</c:dLbls>'
    ser = ""
    for k, (name, values) in enumerate(series(p)):
        col, role = "BC"[k], "soft" if k or mark is not None else "accent"
        vals = "".join(f'<c:pt idx="{i}"><c:v>{v}</c:v></c:pt>' for i, v in enumerate(values))
        paint = (f'<c:spPr><a:ln w="44450" cap="rnd">{look.fill(role)}<a:round/></a:ln></c:spPr><c:marker><c:symbol val="circle"/><c:size val="9"/><c:spPr>{look.fill(role)}<a:ln><a:noFill/></a:ln></c:spPr></c:marker>' if line else
                 f'<c:spPr>{look.fill(role)}</c:spPr><c:invertIfNegative val="0"/>')
        ser += (f'<c:ser><c:idx val="{k}"/><c:order val="{k}"/><c:tx><c:strRef><c:f>Sheet1!${col}$1</c:f><c:strCache><c:ptCount val="1"/><c:pt idx="0"><c:v>{esc(name)}</c:v></c:pt></c:strCache></c:strRef></c:tx>{paint}{dots}{labels}'
                f'<c:cat><c:strRef><c:f>Sheet1!$A$2:$A${n + 1}</c:f><c:strCache><c:ptCount val="{n}"/>{cats}</c:strCache></c:strRef></c:cat>'
                f'<c:val><c:numRef><c:f>Sheet1!${col}$2:${col}${n + 1}</c:f><c:numCache><c:formatCode>General</c:formatCode><c:ptCount val="{n}"/>{vals}</c:numCache></c:numRef></c:val>' + ('<c:smooth val="0"/>' if line else "") + "</c:ser>")
    drawn = (f'<c:lineChart><c:grouping val="standard"/><c:varyColors val="0"/>{ser}<c:marker val="1"/><c:axId val="111"/><c:axId val="222"/></c:lineChart>' if line else
             f'<c:barChart><c:barDir val="{"bar" if kind == "bar" else "col"}"/><c:grouping val="clustered"/><c:varyColors val="0"/>{ser}<c:gapWidth val="{45 if n > 3 else 80}"/>{"<c:overlap val=" + chr(34) + "-5" + chr(34) + "/>" if two else ""}<c:axId val="111"/><c:axId val="222"/></c:barChart>')
    every = [v for _, values in series(p) for v in values]
    low = min(every)
    base = low - (max(every) - low) * .35 if line and low > 0 else None
    flat = kind == "bar"
    legend = f'<c:legend><c:legendPos val="t"/><c:overlay val="0"/>{size(20, "ink")}</c:legend>' if two else ""
    axes = (f'<c:catAx><c:axId val="111"/><c:scaling><c:orientation val="{"maxMin" if flat else "minMax"}"/></c:scaling><c:delete val="0"/><c:axPos val="{"l" if flat else "b"}"/><c:numFmt formatCode="General" sourceLinked="0"/><c:majorTickMark val="none"/><c:minorTickMark val="none"/><c:tickLblPos val="low"/>'
            f'<c:spPr><a:ln w="12700">{look.fill("line")}</a:ln></c:spPr>{size(20 if n < 9 else 16, "muted")}<c:crossAx val="222"/><c:crosses val="autoZero"/><c:auto val="0"/><c:lblAlgn val="ctr"/><c:lblOffset val="100"/><c:noMultiLvlLbl val="1"/></c:catAx>'
            f'<c:valAx><c:axId val="222"/><c:scaling><c:orientation val="minMax"/>{f"<c:min val={chr(34)}{max(0, base):.6g}{chr(34)}/>" if base is not None else "" if low < 0 else "<c:min val=" + chr(34) + "0" + chr(34) + "/>"}</c:scaling><c:delete val="1"/><c:axPos val="{"b" if flat else "l"}"/><c:numFmt formatCode="{form}" sourceLinked="0"/><c:majorTickMark val="none"/><c:minorTickMark val="none"/><c:tickLblPos val="nextTo"/><c:crossAx val="111"/><c:crosses val="autoZero"/></c:valAx>')
    return (f'<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" {NS.partition(" xmlns:p=")[0]}><c:roundedCorners val="0"/><c:chart><c:autoTitleDeleted val="1"/><c:plotArea><c:layout/>{drawn}{axes}<c:spPr><a:noFill/></c:spPr></c:plotArea>{legend}'
            f'<c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart><c:spPr><a:noFill/><a:ln><a:noFill/></a:ln></c:spPr>{size(16, "ink")}<c:externalData r:id="rId1"><c:autoUpdate val="0"/></c:externalData></c:chartSpace>')


def theme(look, name="TerpPilot"):
    rgb = "".join(f'<a:{k}><a:srgbClr val="{v}"/></a:{k}>' for k, v in look.theme.items())
    fonts = "".join(f'<a:{k}><a:latin typeface="{esc(f)}"/><a:ea typeface=""/><a:cs typeface=""/></a:{k}>' for k, f in (("majorFont", look.head), ("minorFont", look.body)))
    fill, ln = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>' * 3, "".join(f'<a:ln w="{w}"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln>' for w in (9525, 19050, 28575))
    return (f'<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="{name}"><a:themeElements><a:clrScheme name="{name}">{rgb}</a:clrScheme><a:fontScheme name="{name}">{fonts}</a:fontScheme>'
            f'<a:fmtScheme name="{name}"><a:fillStyleLst>{fill}</a:fillStyleLst><a:lnStyleLst>{ln}</a:lnStyleLst><a:effectStyleLst>{"<a:effectStyle><a:effectLst/></a:effectStyle>" * 3}</a:effectStyleLst><a:bgFillStyleLst>{fill}</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>')


def ground(look, role):
    return f"<p:bg><p:bgPr>{look.fill(role)}<a:effectLst/></p:bgPr></p:bg>"


def holder(n, look, t, kind, idx, prompt=None):
    """A placeholder: with its place and its letters in a layout, with nothing but its words on a slide."""
    ph = '<p:ph type="title"/>' if kind == "title" else f'<p:ph type="{kind}" sz="quarter" idx="{idx}"/>'
    lay = prompt is not None
    inner = body(look, Thing("text", t.at, [(prompt, 0)]), box(t.anchor), styles(look, t.levels)) if lay else body(look, t, size=t.levels[0].size if kind == "title" and not look.own and t.levels[0].size != look.usual else None)
    return f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="{esc(t.name)}"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr>{ph}</p:nvPr></p:nvSpPr><p:spPr>{frame(t.at) if lay else ""}</p:spPr>{inner}</p:sp>'


def foot(look, n, lay=True):
    """The number of the page. Nothing else stands at the bottom."""
    inner = f"{box('ctr')}{styles(look, [Level(12, 'muted', align='r')])}" if lay else "<a:bodyPr/><a:lstStyle/>"
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="Page number"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="sldNum" sz="quarter" idx="91"/></p:nvPr></p:nvSpPr>'
            f'<p:spPr>{frame(Area(W - LEFT - 1, 6.93, 1, .3)) if lay else ""}</p:spPr><p:txBody>{inner}<a:p><a:fld id="{{B6F15528-21DE-4FAA-801E-634DDDAF4B2B}}" type="slidenum"><a:rPr lang="en-US"/><a:t>‹#›</a:t></a:fld></a:p></p:txBody></p:sp>')


class Deck:
    """The file as it grows."""

    def __init__(self, look, template=None, logo=None):
        self.look, self.logo, self.layouts, self.n = look, logo, {}, 0
        self.pack = Pack(template) if template else Pack()
        self.main = next((to for kind, to in self.pack.links("").values() if kind == "officeDocument"), "ppt/presentation.xml")
        if template:
            self.clear()
        else:
            self.found()

    # ---- our own master ---------------------------------------------------------
    def found(self):
        look, pack = self.look, self.pack
        pack.link("", "officeDocument", self.main)
        size = f'<p:sldSz cx="{emu(W)}" cy="{emu(H)}"/><p:notesSz cx="6858000" cy="9144000"/>'
        pack.add(self.main, f'<p:presentation {NS}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst></p:sldIdLst>{size}</p:presentation>', "presentationml.presentation.main")
        pack.link(self.main, "slideMaster", "ppt/slideMasters/slideMaster1.xml")
        pack.link(self.main, "theme", pack.add("ppt/theme/theme1.xml", theme(look), "theme"))
        t = Thing("text", Area(LEFT, .62, W - 2 * LEFT, 1.2), [("Title", 0)], None, (Level(32, "ink", "head"),), "t", "Title")
        b = Thing("text", Area(LEFT, 2.1, W - 2 * LEFT, 4.5), [("Text", 0)], None, (Level(20, "ink"),), "t", "Text")
        one = f'<p:cSld>{ground(look, "paper")}<p:spTree>{GROUP}{holder(2, look, t, "title", 0, "Title")}{holder(3, look, b, "body", 1, "Text")}{foot(look, 4)}</p:spTree></p:cSld>'
        names = " ".join(f'{k}="{v}"' for k, v in self.look.map.items()) + " " + " ".join(f'{k}="{k}"' for k in ("accent1", "accent2", "accent3", "accent4", "accent5", "accent6", "hlink", "folHlink"))
        levels = "".join(style(look, Level(20, "ink", bullet=i > 1), f"lvl{i}pPr") for i in range(1, 6))
        self.master = (f'<p:sldMaster {NS}>{one}<p:clrMap {names}/><p:sldLayoutIdLst>%s</p:sldLayoutIdLst><p:hf hdr="0" dt="0"/>'
                       f'<p:txStyles><p:titleStyle>{style(look, t.levels[0], "lvl1pPr")}</p:titleStyle><p:bodyStyle>{levels}</p:bodyStyle><p:otherStyle/></p:txStyles></p:sldMaster>')
        pack.add("ppt/slideMasters/slideMaster1.xml", "", "presentationml.slideMaster")
        pack.link("ppt/slideMasters/slideMaster1.xml", "theme", "ppt/theme/theme1.xml")
        self.room = Room(LEFT, 2.1, W - 2 * LEFT, 4.5)
        self.room.title = Area(LEFT, .62, W - 2 * LEFT, 1.25)

    def layout(self, sheet, first):
        """The layout for this page. Pages that are laid out alike share one."""
        key = (sheet.name, sheet.ground, tuple((t.kind, t.at, t.levels, t.fill, t.anchor) for t in sheet.things if t.kind not in ("table", "chart")))
        if key in self.layouts:
            return self.layouts[key]
        look, out, idx = self.look, "", 10
        for n, t in enumerate(sheet.things, 2):
            if t.kind == "text":
                head = not any(x.kind == "text" for x in sheet.things[:n - 2])
                out += holder(n, look, t, "title" if head else "body", idx + n, t.name)
            elif t.kind == "picture":
                out += (f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="Picture"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="pic" idx="{idx + n}"/></p:nvPr></p:nvSpPr><p:spPr>{frame(t.at)}{look.fill("tint")}</p:spPr>'
                        f'<p:txBody>{box("ctr")}<a:lstStyle/><a:p><a:r><a:rPr lang="en-US"/><a:t>Picture</a:t></a:r></a:p></p:txBody></p:sp>')
            elif t.kind not in ("table", "chart"):
                out += shape(n, look, t)
        if self.logo and first:
            out += self.stamp(len(sheet.things) + 9)
        elif numbered(sheet):
            out += foot(look, len(sheet.things) + 5)
        n = len(self.layouts) + 1
        name = f"ppt/slideLayouts/slideLayout{n}.xml"
        same = sum(k[0] == sheet.name for k in self.layouts)
        self.pack.add(name, f'<p:sldLayout {NS} preserve="1" userDrawn="1"><p:cSld name="{esc(sheet.name + (f" ({same + 1})" if same else ""))}">{ground(look, sheet.ground)}<p:spTree>{GROUP}{out}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>', "presentationml.slideLayout")
        self.pack.link(name, "slideMaster", "ppt/slideMasters/slideMaster1.xml")
        if self.logo and first:
            self.pack.link(name, "image", self.mark)
        self.layouts[key] = name
        return name

    def stamp(self, n):
        """The user's logo on the first page, on paper of its own so that any logo can be seen."""
        self.mark, ratio = self.pack.picture(self.logo, "ppt")
        h = .62 if ratio < 4 else 2.5 / ratio
        w = h * ratio
        pad = .16
        self.stamped = Area(LEFT, .75, w + 2 * pad, h + 2 * pad)
        paper = Thing("area", self.stamped, None, "ink" if self.look.dark else "paper")
        return shape(n, self.look, paper) + (f'<p:pic><p:nvPicPr><p:cNvPr id="{n + 1}" name="Logo" descr="Logo"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr userDrawn="1"/></p:nvPicPr>'
                                             f'<p:blipFill><a:blip r:embed="rId2"/><a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr>{frame(Area(LEFT + pad, .75 + pad, w, h))}<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')

    # ---- his template -------------------------------------------------------------
    def clear(self):
        """Take the old slides out of a template. Its master, layouts, theme and pictures stay byte for byte."""
        pack, main = self.pack, ElementTree.fromstring(self.pack.parts[self.main])
        links = pack.links(self.main)
        gone = {i for i, (kind, _) in links.items() if kind in ("slide", "customXml")}
        for i in gone:
            part = links[i][1]
            for kind, to in pack.links(part).values():
                if kind in ("notesSlide", "chart", "comments", "package", "tags", "slideUpdateInfo"):
                    for _, deeper in pack.links(to).values():
                        if "/embeddings/" in deeper:
                            pack.drop(deeper)
                    pack.drop(to)
            pack.drop(part)
        raw = pack.parts[pack.rels(self.main)].decode()
        for i in gone:
            raw = re.sub(rf'<Relationship\b[^>]*\bId="{re.escape(i)}"[^>]*/>', "", raw)
        pack.parts[pack.rels(self.main)] = raw.encode()
        text = pack.parts[self.main].decode("utf-8")
        text = re.sub(r"<p:sldIdLst>.*?</p:sldIdLst>|<p:sldIdLst\s*/>|<p:extLst>.*?</p:extLst>|<p:custShowLst>.*?</p:custShowLst>", "", text, flags=re.S)
        pack.parts[self.main] = re.sub(r"(<p:sldSz\b)", r"<p:sldIdLst></p:sldIdLst>\1", text, count=1).encode()
        pack.types[self.main] = "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"          # a .potx says it is a template
        size = main.find(f"{P}sldSz")
        self.wide, self.tall = int(size.get("cx")) / 914400, int(size.get("cy")) / 914400
        first = main.find(f"{P}sldMasterIdLst/{P}sldMasterId").get(f"{R}id")
        self.of = links[first][1]
        master = ElementTree.fromstring(pack.parts[self.of])
        order = [pack.links(self.of)[x.get(f"{R}id")][1] for x in master.findall(f"{P}sldLayoutIdLst/{P}sldLayoutId")]
        trees = {name: ElementTree.fromstring(pack.parts[name]) for name in order}
        look = next(to for kind, to in pack.links(self.of).values() if kind == "theme")
        self.look = Look.of(ElementTree.fromstring(pack.parts[look]), master.find(f"{P}clrMap").attrib)
        kinds = {tree.get("type"): name for name, tree in reversed(trees.items())}
        self.opening = kinds.get("title") or order[0]
        self.look.natural = self.look.usual = 32
        below = lambda n: (at := self.places(trees[n], master).get("title")) and at.w * (self.tall - at.y - at.h) or 0
        self.plain = kinds.get("titleOnly") or kinds.get("obj") or max(order, key=below)          # else the one with the most room under its title
        self.look.usual, self.look.cover = self.letters(trees[self.plain], master, 32), self.letters(trees[self.opening], master, 40)
        self.look.natural = self.look.usual
        self.look.painted(trees[self.plain], master, [pack.parts[n].decode() for n in [self.of, *order]])
        spots = self.places(trees[self.plain], master)
        at = spots.get("title") or Area(.07 * self.wide, .06 * self.tall, .86 * self.wide, .16 * self.tall)
        low = min([a.y for k, a in spots.items() if k in ("ftr", "sldNum", "dt")] + [self.tall * .93])
        top = at.y + at.h + .3
        base = low if low > top + 2.5 else self.tall * .93
        self.room = Room(at.x + .1, top, at.w - .2, base - top - .1)
        self.room.title, self.first = at, self.places(trees[self.opening], master)

    @staticmethod
    def letters(tree, master, usual):
        """The size of a title in this layout, in points."""
        for sp in [sp for t in (tree, master) for sp in t.iter(f"{P}sp")]:
            ph, size = sp.find(f".//{P}ph"), sp.find(f"{P}txBody/{A}lstStyle/{A}lvl1pPr/{A}defRPr")
            if ph is not None and ph.get("type") in ("title", "ctrTitle") and size is not None and size.get("sz"):
                return int(size.get("sz")) // 100
        size = master.find(f"{P}txStyles/{P}titleStyle/{A}lvl1pPr/{A}defRPr")
        return int(size.get("sz")) // 100 if size is not None and size.get("sz") else usual

    @staticmethod
    def places(tree, master):
        """{kind of placeholder: its place}, from the layout or else from the master."""
        out = {}
        for t in (master, tree):
            for sp in t.iter(f"{P}sp"):
                ph, off = sp.find(f".//{P}ph"), sp.find(f".//{A}xfrm")
                if ph is not None:
                    kind = {"ctrTitle": "title"}.get(ph.get("type"), ph.get("type", "obj"))
                    if off is not None:
                        out[kind] = Area(*(int(off.find(f"{A}{k}").get(v)) / 914400 for k, v in (("off", "x"), ("off", "y"), ("ext", "cx"), ("ext", "cy"))))
        return {k: v for k, v in out.items() if t is tree}

    # ---- pages ----------------------------------------------------------------------
    def add(self, sheet, page):
        self.n += 1
        first, look, own = page["page"] == "title", self.look, self.look.own
        part, out = f"ppt/slides/slide{self.n}.xml", ""
        lay = self.layout(sheet, first) if own else self.opening if first else self.plain
        self.pack.add(part, "", "presentationml.slide")
        self.pack.link(part, "slideLayout", lay)
        for n, t in enumerate(sheet.things, 2):
            head = t.kind == "text" and not any(x.kind == "text" for x in sheet.things[:n - 2])
            if t.kind == "text" and (own or head):
                out += holder(n, look, t, "title" if head else "body", 10 + n)
            elif t.kind == "text":
                out += (f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="{esc(t.name)}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr>{frame(t.at)}<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
                        f'{body(look, t, box(t.anchor), styles(look, t.levels))}</p:sp>')
            elif t.kind == "table":
                out += cells(n, look, t)
            elif t.kind == "chart":
                at = f"ppt/charts/chart{self.n}.xml"
                self.pack.add(at, plot(look, t.data), "drawingml.chart")
                self.pack.usual["xlsx"] = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                self.pack.link(at, "package", self.pack.add(f"ppt/embeddings/terp{self.n}.xlsx", workbook(t.data)))
                said = page["title"] + ": " + ", ".join(f"{a} {b}" for a, b in zip(t.data["labels"], t.data["values"])) + (f"; {t.data['second']['name']}: {t.data['second']['values']}" if t.data.get("second") else "")
                out += (f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{n}" name="Chart" descr="{esc(said)}"/><p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr>{frame(t.at, "p:xfrm")}<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart">'
                        f'<c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" r:id="{self.pack.link(part, "chart", at)}"/></a:graphicData></a:graphic></p:graphicFrame>')
            elif t.kind == "picture":
                file, ratio = self.pack.picture(t.data, "ppt")
                want, cut = t.at.w / t.at.h, ""
                if ratio > want:
                    cut = f'<a:srcRect l="{(k := round(50000 * (1 - want / ratio)))}" r="{k}"/>'
                elif ratio < want:
                    cut = f'<a:srcRect t="{(k := round(50000 * (1 - ratio / want)))}" b="{k}"/>'
                ph = f'<p:ph type="pic" idx="{10 + n}"/>' if own else ""
                out += (f'<p:pic><p:nvPicPr><p:cNvPr id="{n}" name="Picture" descr="{esc(t.name)}"/><p:cNvPicPr><a:picLocks noGrp="1" noChangeAspect="1"/></p:cNvPicPr><p:nvPr>{ph}</p:nvPr></p:nvPicPr>'
                        f'<p:blipFill><a:blip r:embed="{self.pack.link(part, "image", file)}"/>{cut}<a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr>{frame(t.at)}<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')
            elif not own:
                out += shape(n, look, t)
        if own and numbered(sheet):
            out += foot(look, len(sheet.things) + 5, False)
        self.pack.add(part, f'<p:sld {NS}><p:cSld><p:spTree>{GROUP}{out}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')
        text = self.pack.parts[self.main].decode()
        self.pack.parts[self.main] = text.replace("</p:sldIdLst>", f'<p:sldId id="{900 + self.n}" r:id="{self.pack.link(self.main, "slide", part)}"/></p:sldIdLst>').encode()
        if page.get("say"):
            self.speak(part, page["say"])

    def speak(self, part, words):
        """What the user says to this page, in the notes under it."""
        pack = self.pack
        master = next((to for kind, to in pack.links(self.main).values() if kind == "notesMaster"), None)
        place = lambda y, h: f'<a:xfrm><a:off x="685800" y="{y}"/><a:ext cx="5486400" cy="{h}"/></a:xfrm>'
        def two(text=None):
            say = "".join(f'<a:p><a:r><a:rPr lang="en-US"/><a:t>{esc(t)}</a:t></a:r></a:p>' for t in (text or "Notes").split("\n"))
            return (f'<p:sp><p:nvSpPr><p:cNvPr id="2" name="Slide"/><p:cNvSpPr><a:spLocks noGrp="1" noRot="1" noChangeAspect="1"/></p:cNvSpPr><p:nvPr><p:ph type="sldImg"/></p:nvPr></p:nvSpPr><p:spPr>{"" if text else place(1143000, 3086100) + "<a:prstGeom prst=" + chr(34) + "rect" + chr(34) + "><a:avLst/></a:prstGeom>"}</p:spPr></p:sp>'
                    f'<p:sp><p:nvSpPr><p:cNvPr id="3" name="Notes"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="body" sz="quarter" idx="1"/></p:nvPr></p:nvSpPr><p:spPr>{"" if text else place(4400550, 3600450)}</p:spPr><p:txBody><a:bodyPr/><a:lstStyle/>{say}</p:txBody></p:sp>')
        if not master:
            master = pack.add("ppt/notesMasters/notesMaster1.xml", f'<p:notesMaster {NS}><p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:effectLst/></p:bgPr></p:bg><p:spTree>{GROUP}{two()}</p:spTree></p:cSld><p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/></p:notesMaster>', "presentationml.notesMaster")
            pack.link(master, "theme", pack.add("ppt/theme/themeNotes.xml", theme(Look(), "Notes"), "theme"))
            i, text = pack.link(self.main, "notesMaster", master), pack.parts[self.main].decode()
            pack.parts[self.main] = text.replace("</p:sldMasterIdLst>", f'</p:sldMasterIdLst><p:notesMasterIdLst><p:notesMasterId r:id="{i}"/></p:notesMasterIdLst>').encode()
        note = pack.add(f"ppt/notesSlides/terp{self.n}.xml", f'<p:notes {NS}><p:cSld><p:spTree>{GROUP}{two(words)}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:notes>', "presentationml.notesSlide")
        pack.link(note, "notesMaster", master)
        pack.link(note, "slide", part)
        pack.link(part, "notesSlide", note)

    def save(self, path, name):
        if self.look.own:
            master = "ppt/slideMasters/slideMaster1.xml"
            ids = "".join(f'<p:sldLayoutId id="{2147483649 + i}" r:id="{self.pack.link(master, "slideLayout", lay)}"/>' for i, lay in enumerate(self.layouts.values()))
            self.pack.add(master, self.master % ids)
        about(self.pack, name)
        self.pack.save(path)


def opening(deck, page, by):
    """The first page in his own template: its title and its subtitle, nothing else."""
    look, spots = deck.look, deck.first
    tree = ElementTree.fromstring(deck.pack.parts[deck.opening])
    ids = {ph.get("type", "obj"): ph.get("idx", "0") for ph in tree.iter(f"{P}ph")}
    words = [w for w in (page.get("sub"), by) if w]
    deck.n += 1
    part = f"ppt/slides/slide{deck.n}.xml"
    at, natural = spots.get("title"), look.cover
    for size in range(natural, max(19, round(natural * .45)), -1):
        if not at or lines(page["title"], look.head, size, 72 * (at.w - .2)) * size * look.tall("head") <= 72 * at.h + 2:
            break
    else:
        room = int(72 * (at.w - .2) / width("n", look.head, size)) * max(1, int(72 * at.h / size / look.tall("head")))
        raise Tight({deck.n: f"the title may have only {int(room * .85)} letters in this template"})
    plain = '<a:pPr marL="0" indent="0"><a:buNone/></a:pPr>'
    sp = lambda n, ph, paras, title, more="": (f'<p:sp><p:nvSpPr><p:cNvPr id="{n}" name="{title}"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr>{ph}</p:nvPr></p:nvSpPr><p:spPr/><p:txBody><a:bodyPr><a:normAutofit/></a:bodyPr><a:lstStyle/>'
                                      + "".join(f'<a:p>{plain}<a:r><a:rPr lang="en-US"{more}/><a:t>{esc(t)}</a:t></a:r></a:p>' for t in paras) + "</p:txBody></p:sp>")
    kind = "ctrTitle" if "ctrTitle" in ids else "title"
    out = sp(2, f'<p:ph type="{kind}"/>', [page["title"]], "Title", f' sz="{100 * size}"' if at and size < natural else "")
    under = next((k for k in ("subTitle", "body") if k in ids), None)
    if words and under:
        out += sp(3, f'<p:ph type="{under}" idx="{ids[under]}"/>', words, "Subtitle")
    deck.pack.add(part, f'<p:sld {NS}><p:cSld><p:spTree>{GROUP}{out}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>', "presentationml.slide")
    deck.pack.link(part, "slideLayout", deck.opening)
    text = deck.pack.parts[deck.main].decode()
    deck.pack.parts[deck.main] = text.replace("</p:sldIdLst>", f'<p:sldId id="{900 + deck.n}" r:id="{deck.pack.link(deck.main, "slide", part)}"/></p:sldIdLst>').encode()
    if page.get("say"):
        deck.speak(part, page["say"])


def write(story, path, look=None, template=None, logo=None):
    """The deck as a file. Gives the words of each page, which must all be found again in what is rendered."""
    deck = Deck(look or Look(story.get("mood"), story.get("seed", 0)), template, logo)
    deck.look.words = draftwords.words(story)
    by = " · ".join(filter(None, (story.get("by"), story.get("date"))))
    pages, wrong, done = story["pages"], {}, []
    if not deck.look.own:                   # one size for all titles, that of the longest one
        fits = [titled(deck.look, deck.room.title, p.get("title") or p.get("by") or "") for p in pages[1:]]
        deck.look.natural = min([s for s in fits if s], default=deck.look.usual)
    for n, page in enumerate(pages, 1):
        try:
            if page["page"] == "title" and not deck.look.own:
                opening(deck, page, by)
                done.append([page["title"]] + [w for w in (page.get("sub"), by) if w])
            else:
                foot = bool(page.get("open")) and not carries(deck.look, page)
                sheet = PAGES[page["page"]](deck.look, page, deck.room._replace(h=deck.room.h - .85) if foot else deck.room, by)
                if foot:
                    said = "; ".join(x for _, x in left_open(deck.look, page))
                    sheet = sheet._replace(name=sheet.name + ", open", things=[*sheet.things, text(deck.look, (deck.room.x, deck.room.y + deck.room.h - .7, deck.room.w, .7), [(f"{deck.look.words['open']}: {said}", 0)], Level(22, "accent"), anchor="b", name="Still open")])
                deck.add(sheet, page)
                done.append(words(sheet))
        except Tight as e:
            wrong[n] = " and ".join(e.pages.values())
    if wrong:
        raise Tight(wrong)
    for name in [n for n in deck.pack.parts if re.match(r"ppt/slides/slide\d+\.xml$", n)]:                 # what the spelling is checked in
        deck.pack.parts[name] = deck.pack.parts[name].replace(b'lang="en-US"', f'lang="{deck.look.words["code"]}"'.encode())
    deck.save(path, story["name"])
    return done


def numbered(sheet):
    """Not on the first page, nor on top of a picture."""
    return sheet.name != "Title" and not any(t.kind == "picture" for t in sheet.things)


def words(sheet):
    out = []
    for t in sheet.things:
        if t.kind == "text":
            out += [s for s, _ in t.data]
        elif t.kind == "table":
            out += [c for row in ([t.data["head"]] if t.data["head"] else []) + t.data["rows"] for c in row if c]
        elif t.kind == "chart":
            out += t.data["labels"] + ([name for name, _ in series(t.data)] if t.data.get("second") else [])
    return out
