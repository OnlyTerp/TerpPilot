"""An Office file is a zip of small XML parts that point at each other. This reads one, adds parts and writes it again.

deckfile.py makes presentations with it and paperfile.py documents. Both write files for the user's own program to open, so nothing has to be drawn
through that program shape by shape, and what comes out has a real master, real styles and a real theme.
"""
import functools
import io
import posixpath
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
KINDS = "application/vnd.openxmlformats-officedocument."
HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
LINKS = "http://schemas.openxmlformats.org/package/2006/relationships"
TYPES = "http://schemas.openxmlformats.org/package/2006/content-types"
PICTURES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}
MOST = 60 << 20                 # bytes a template may unpack to


def esc(text):
    return escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(text)), {'"': "&quot;"})


class Pack:
    def __init__(self, source=None):
        self.parts, self.types, self.usual = {}, {}, {"rels": "application/vnd.openxmlformats-package.relationships+xml", "xml": "application/xml"}
        if source:
            with zipfile.ZipFile(source) as z:
                if sum(i.file_size for i in z.infolist()) > MOST:
                    raise ValueError("that template is too big")
                self.parts = {i.filename: z.read(i) for i in z.infolist() if not i.is_dir()}
            for x in ElementTree.fromstring(self.parts.pop("[Content_Types].xml")):
                if x.tag.endswith("Default"):
                    self.usual[x.get("Extension").casefold()] = x.get("ContentType")
                else:
                    self.types[x.get("PartName").lstrip("/")] = x.get("ContentType")

    @staticmethod
    def rels(part):
        folder, name = posixpath.split(part)
        return f"{folder}/_rels/{name}.rels".lstrip("/")

    def links(self, part):
        """{id: (kind, part or address)} of what this part points at."""
        raw, out = self.parts.get(self.rels(part)), {}
        for x in ElementTree.fromstring(raw) if raw else ():
            to = x.get("Target")
            if x.get("TargetMode") != "External":
                to = to.lstrip("/") if to.startswith("/") else posixpath.normpath(posixpath.join(posixpath.dirname(part), to))
            out[x.get("Id")] = x.get("Type").rsplit("/", 1)[-1], to
        return out

    def add(self, name, data, kind=None):
        self.parts[name] = data if isinstance(data, bytes) else (HEAD + data).encode()
        if kind:
            self.types[name] = kind if "/" in kind else f"{KINDS}{kind}+xml"
        return name

    def link(self, part, kind, to):
        """part points at another one from now on. Gives the id to write into its XML."""
        had, at = self.parts.get(self.rels(part)), posixpath.dirname(part)
        text = had.decode() if had else f'{HEAD}<Relationships xmlns="{LINKS}"></Relationships>'
        n = max((int(x) for x in re.findall(r'Id="rId(\d+)"', text)), default=0) + 1
        new = f'<Relationship Id="rId{n}" Type="{kind if "/" in kind else f"{OFFICE}/{kind}"}" Target="{esc(posixpath.relpath(to, at) if at else to)}"/>'
        text = re.sub(r"<Relationships([^>]*)/>", r"<Relationships\1></Relationships>", text)
        self.parts[self.rels(part)] = text.replace("</Relationships>", new + "</Relationships>").encode()
        return f"rId{n}"

    def drop(self, part):
        for name in (part, self.rels(part)):
            self.parts.pop(name, None)
            self.types.pop(name, None)

    def picture(self, path, folder):
        """The picture's part, and how wide it is for its height."""
        from PIL import Image
        raw = Path(path).read_bytes()
        with Image.open(io.BytesIO(raw)) as im:
            wide, high, kind = *im.size, (im.format or "").casefold()
            if kind not in PICTURES:
                out = io.BytesIO()
                im.convert("RGBA").save(out, "PNG")
                raw, kind = out.getvalue(), "png"
        self.usual[kind] = PICTURES[kind]
        n = 1 + sum(name.startswith(f"{folder}/media/terp") for name in self.parts)
        return self.add(f"{folder}/media/terp{n}.{kind}", raw), wide / high

    def save(self, path):
        body = "".join(f'<Default Extension="{esc(k)}" ContentType="{esc(v)}"/>' for k, v in self.usual.items())
        body += "".join(f'<Override PartName="/{esc(k)}" ContentType="{esc(v)}"/>' for k, v in self.types.items() if k in self.parts)
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", f'{HEAD}<Types xmlns="{TYPES}">{body}</Types>')
            for name, data in self.parts.items():
                z.writestr(name, data)


def about(pack, title):
    """Who made it stays empty: that is the user's to fill in."""
    pack.add("docProps/core.xml", '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/">'
             f"<dc:title>{esc(title)}</dc:title></cp:coreProperties>", "application/vnd.openxmlformats-package.core-properties+xml")
    if not any(to == "docProps/core.xml" for _, to in pack.links("").values()):
        pack.link("", "http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties", "docProps/core.xml")


# ---- how much room words take ---------------------------------------------------
FONTS = [Path("C:/Windows/Fonts"), Path("/fonts")]
FILES = {"segoe ui": "segoeui", "segoe ui semibold": "seguisb", "segoe ui black": "seguibl", "georgia": "georgia", "calibri": "calibri", "arial": "arial"}


@functools.lru_cache(200)
def lettering(family, bold):
    """The font as Pillow has it, wider if it is one we do not know, because nobody can say what stands in for it."""
    from PIL import ImageFont
    name = FILES.get(family.casefold())
    for file in filter(None, (name and name + "b" * bool(bold), name, "arialbd" if bold else "arial")):
        for folder in FONTS:
            if (folder / f"{file}.ttf").is_file():
                return ImageFont.truetype(str(folder / f"{file}.ttf"), 100), 1.0 if name and file.startswith(name) else 1.2
    return None, 1.0


@functools.lru_cache(4000)
def width(text, family, size, bold=False):
    """In points."""
    font, more = lettering(family, bold)
    return (font.getlength(text) if font else 56 * len(text)) * size / 100 * more


def lines(text, family, size, room, bold=False):
    """How many lines these words take in this many points, or a thousand if a word does not fit at all."""
    n, at, gap = 1, 0, width(" ", family, size, bold)
    for word in str(text).split():
        w = width(word, family, size, bold)
        if w > room:
            return 1000
        if at and at + gap + w > room:
            n, at = n + 1, w
        else:
            at += gap * bool(at) + w
    return n
