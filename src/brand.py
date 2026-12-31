"""What the user's own papers look like: a template, a logo, colours and fonts, so that a new draft looks like his and not like ours.

Looked for beside the file in front, in a folder there that is called after it, and among his Office templates. Only names are looked at until one fits.
A file that says it is a template is used as it is. From an earlier presentation the master is used, from any other earlier document only its colours and
fonts, because its header may name another customer.
"""
import collections
import colorsys
import os
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import deckfile
from pack import Pack

Brand = collections.namedtuple("Brand", "template logo colours fonts told", defaults=[None, None, (), (), ""])
NAMED = re.compile(r"(?i)template|vorlage|plantilla|modele|mod[eè]le|\bmaster\b|brand|letterhead|corporate")
LOGO = re.compile(r"(?i)(?:^|[\W_])logo(?:[\W_]|$|\d)")
HOMES = re.compile(r"(?i)templates?|vorlagen?|brand(?:ing)?|logos?|assets|corporate(?: design)?")
FONTS = {"calibri", "calibri light", "cambria", "aptos", "aptos display", "times new roman", "arial", "liberation sans", "liberation serif", "", "+mj-lt", "+mn-lt"}
OURS = re.compile(r"(?i)^(?:slides|offer|letter|report|minutes|checklist|summary) \d{4}-\d\d-\d\d \d{6}")
HEX = re.compile(r"#([0-9a-fA-F]{6})\b")
MANY = 400                      # files in one folder that are looked at


def files(folder):
    try:
        with os.scandir(folder) as all_:
            return [e for e, _ in zip(all_, range(MANY)) if not e.name.startswith(("~", "."))]
    except OSError:
        return []


def near(folder):
    """The files beside his, then those in the folders for such things."""
    out = files(folder) if folder else []
    for e in [e for e in out if e.is_dir() and HOMES.fullmatch(e.name)][:4]:
        out = out + files(e.path)
    for home in (Path.home() / "Documents/Custom Office Templates", Path(os.environ.get("APPDATA") or Path.home()) / "Microsoft/Templates"):
        out = out + [e for e in files(home) if re.search(r"(?i)\.(?:potx|dotx)$", e.name) and not e.name.casefold().startswith("normal")]
    return [e for e in out if e.is_file()]


def of(path):
    """The theme of a file."""
    pack = Pack(path)
    main = next(to for kind, to in pack.links("").values() if kind == "officeDocument")
    master = next((to for kind, to in pack.links(main).values() if kind == "slideMaster"), main)
    at = next(to for kind, to in pack.links(master).values() if kind == "theme")
    return deckfile.Look.of(ElementTree.fromstring(pack.parts[at]), {})


def themed(path):
    """(colours, fonts) that somebody chose for this file, the strongest first."""
    try:
        look = of(path)
    except (StopIteration, OSError, ValueError, KeyError, AttributeError, TypeError, zipfile.BadZipFile, ElementTree.ParseError):
        return (), ()
    colours = [look.theme[k] for k in ("accent1", "dk2", "accent2", "accent3")]
    if colours[0] in deckfile.USUAL:
        colours = []
    return tuple(c for c in colours if vivid(c) or colours.index(c) == 0), (look.head, look.body) if look.head.casefold() not in FONTS else ()


def vivid(rgb):
    h, light, s = colorsys.rgb_to_hls(*(int(rgb[i:i + 2], 16) / 255 for i in (0, 2, 4)))
    return s > .2 and .08 < light < .85


def tones(logo):
    """The colours of a logo, by how much of it they fill."""
    from PIL import Image
    try:
        with Image.open(logo) as im:
            small = im.convert("RGBA")
            small.thumbnail((160, 160))
    except (OSError, ValueError):
        return ()
    flat = small.convert("RGB").quantize(12).convert("RGB")
    seen = collections.Counter(rgb for rgb, a in zip(flat.getdata(), small.getchannel("A").getdata()) if a > 200)
    every = sum(seen.values()) or 1
    out = []
    for rgb, n in seen.most_common():
        name = "%02X%02X%02X" % rgb
        far = all(sum(abs(int(name[i:i + 2], 16) - int(o[i:i + 2], 16)) for i in (0, 2, 4)) > 90 for o in out)
        if n > .03 * every and vivid(name) and far:
            out.append(name)
    return tuple(out[:3])


def find(folder, slides, words="", front=None, libre=False):
    """libre: his program is LibreOffice, so its own templates count too. words: what he said and what stands in his notes, for a colour written as #1f5fbf. front: the open file, if it can lend its look."""
    around = near(folder)
    kinds = ((".potx", ".pptx") if slides else (".dotx", ".docx")) + ((".otp" if slides else ".ott"),) * libre
    ends = lambda e: os.path.splitext(e.name)[1].casefold()
    latest = lambda some: sorted(some, key=lambda e: e.stat().st_mtime, reverse=True)
    sound = lambda e: zipfile.is_zipfile(e.path)
    mine = [e for e in latest(e for e in around if ends(e) in kinds and (ends(e) != kinds[1] or NAMED.search(e.name))) if sound(e)]
    mine.sort(key=lambda e: ends(e) == kinds[1])
    logo = next((e.path for e in latest(e for e in around if ends(e) in (".png", ".jpg", ".jpeg") and LOGO.search(e.name))), None)
    if mine:
        return Brand(mine[0].path, told=f"in your template, {mine[0].name}")
    if said := tuple(c.upper() for c in HEX.findall(words)):
        return Brand(None, logo, said[:3], told="in the colours you named")
    earlier = [e for e in latest(e for e in around if ends(e) in (".pptx", ".docx") and not OURS.match(e.name)) if sound(e)]
    earlier.sort(key=lambda e: (e.path != front, ends(e) != kinds[1]))
    for e in earlier[:6]:
        colours, fonts = themed(e.path)
        if colours:
            if slides and ends(e) == ".pptx":
                return Brand(e.path, told=f"in the look of {e.name}")
            return Brand(None, logo, colours, fonts, f"in the colours of {e.name}")
    if logo and (colours := tones(logo)):
        return Brand(None, logo, colours, told="with your logo and its colours")
    return Brand(None, logo, told="with your logo" if logo else "")


def look(brand, mood, seed):
    out = deckfile.Look(mood, seed, brand.colours)
    if brand.fonts:
        out.head, out.body = brand.fonts
    return out


def repainted(source, path, new):
    """The same presentation or document in other colours and letters: only the theme changes, so whatever uses it follows."""
    pack = Pack(source)
    done = 0
    for name in [n for n in pack.parts if re.fullmatch(r"(?:ppt|word)/theme/theme\d*\.xml", n)]:
        text = pack.parts[name].decode("utf-8")
        mine = deckfile.theme(new)
        for part in ("clrScheme", "fontScheme"):
            text, n = re.subn(rf"<a:{part}\b.*?</a:{part}>", lambda _: re.search(rf"<a:{part}\b.*?</a:{part}>", mine, re.S)[0], text, count=1, flags=re.S)
            done += n
        pack.parts[name] = text.encode()
    if not done:
        raise ValueError("no theme")
    pack.save(path)
