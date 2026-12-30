"""What things look like, for the pictures easel.py lays out: a cell, a rocket, a sofa from above, the coast of Italy.

    find("sun")            the drawing for a word, or None: better a plain card with the word than the wrong picture
    find("cell").spots     where its parts are, so that a label can point at them

A drawing is a list of outlines on a small sheet of its own: (SVG path, tone, how much of it is filled, dashed). A tone of None is
the thing's own ink, white unless the picture says otherwise; the others are what the thing really has (blood is red, water is blue).
The common things come from the 2,000 line icons in craft/; what an icon cannot show is drawn here.
"""
import difflib
import math
import re
from functools import lru_cache

import scene
from script import ICONS, stock


class Look:
    def __init__(self, w, h, lines, spots=None, tone=None):
        self.w, self.h, self.lines, self.spots, self.tone = w, h, lines, spots or {}, tone       # tone: what it has by nature, unless the picture says otherwise

    @property
    def outlines(self):
        """[(lines of points, tone, fill, dash)], read once."""
        if not hasattr(self, "_read"):
            self._read = [(scene.svg(one[0]), *one[1:], *(None, 0, False)[len(one) - 1:]) for one in self.lines]
        return self._read

    def part(self, name):
        """Where a part of it is: by its name, or by words that are close to it."""
        if isinstance(name, (list, tuple)):
            return scene.pair(name)
        name = plain(name)
        if name in self.spots:
            return self.spots[name]
        words = name.split()                            # "ventricle" may point at either of them, and "the nucleus" is the nucleus
        near = [k for k in self.spots if words and (k in words or k.split()[-1] == words[-1])] or difflib.get_close_matches(name, self.spots, 1, .75)
        return self.spots[near[0]] if near else None


def plain(name):
    return " ".join(re.sub(r"[^\w ]", " ", str(name).casefold().replace("_", " ").replace("-", " ")).split())


# ---- a few outlines that are easier said than written ------------------------
def ring(x, y, r, r2=None, turn=0):
    a, b = r, r2 or r
    c, s = a * math.cos(math.radians(turn)), a * math.sin(math.radians(turn))
    return f"M{x - c:.2f} {y - s:.2f}A{a} {b} {turn} 1 1 {x + c:.2f} {y + s:.2f}A{a} {b} {turn} 1 1 {x - c:.2f} {y - s:.2f}Z"


def slab(x, y, w, h, r=0):
    r = min(r, w / 2, h / 2)
    return (f"M{x + r} {y}H{x + w - r}A{r} {r} 0 0 1 {x + w} {y + r}V{y + h - r}A{r} {r} 0 0 1 {x + w - r} {y + h}H{x + r}A{r} {r} 0 0 1 {x} {y + h - r}V{y + r}A{r} {r} 0 0 1 {x + r} {y}Z" if r
            else f"M{x} {y}H{x + w}V{y + h}H{x}Z")


def ripple(x0, x1, y, high, n):
    step = (x1 - x0) / n
    return f"M{x0} {y}" + "".join(f"q{step / 4:.2f} {-high} {step / 2:.2f} 0t{step / 2:.2f} 0" for _ in range(n))


def star(x, y, r, n, inner=0):
    """Short strokes around a point: rays, spikes, a fan's blades."""
    return "".join(f"M{x + inner * math.cos(a):.2f} {y + inner * math.sin(a):.2f}L{x + r * math.cos(a):.2f} {y + r * math.sin(a):.2f}" for a in (2 * math.pi * i / n - math.pi / 2 for i in range(n)))


def dots(points, r):
    return "".join(ring(x, y, r) for x, y in points)


# ---- things ------------------------------------------------------------------
def cell():
    bean = lambda x, y, t: [(ring(x, y, 11, 5.5, t), "amber", .3), (scene_wiggle(x, y, 7, t), "amber")]
    return Look(150, 106, [
        ("M8 54C6 24 34 4 74 5C116 5 144 24 143 53C142 84 108 101 74 100C34 100 9 84 8 54Z", None, .08),
        (ring(84, 48, 22), "blue", .3), (ring(89, 45, 7), "blue", .75),
        ("M57 34C46 44 48 62 60 70M50 28C36 42 38 66 54 78", None),
        *bean(32, 38, -30), *bean(42, 84, 18), *bean(116, 74, -24),
        ("M108 22C116 20 122 24 126 30M104 28C113 25 119 30 122 36M102 35C109 32 114 36 117 41", None),
        (ring(78, 86, 5), None, .3), (ring(24, 62, 4), None, .3),
        (dots([(48, 40), (43, 52), (46, 66), (52, 74), (56, 88), (96, 88), (100, 78), (130, 52), (126, 58), (66, 14), (76, 13)], 1.3), None, 1)],
        dict(membrane=(143, 53), nucleus=(66, 52), nucleolus=(89, 45), mitochondria=(32, 38), mitochondrion=(32, 38), cytoplasm=(98, 92), ribosomes=(56, 88), ribosome=(56, 88), golgi=(119, 30), vesicle=(78, 86), lysosome=(78, 86),
             **{"cell membrane": (143, 53), "golgi apparatus": (119, 30), "endoplasmic reticulum": (47, 72), "er": (47, 72), "dna": (89, 45)}))


def scene_wiggle(x, y, r, turn):
    c, s, out = math.cos(math.radians(turn)), math.sin(math.radians(turn)), []
    for i in range(7):
        a, b = r * (i / 3 - 1), (2.6 if i % 2 else -2.6) * (0 < i < 6)
        out.append(f"{x + a * c - b * s:.2f} {y + a * s + b * c:.2f}")
    return "M" + "L".join(out)


def plantcell():
    leaf = lambda x, y, t: [(ring(x, y, 10, 5.5, t), "lime", .4), (f"M{x - 5} {y}h10M{x - 4} {y + 2.4}h8", "lime")]
    return Look(140, 106, [
        (slab(4, 4, 132, 98, 14), None, .05), (slab(10, 10, 120, 86, 10), None, .06),
        ("M44 30C60 20 104 20 114 34C122 48 118 74 106 82C88 90 56 88 46 76C38 62 36 42 44 30Z", "blue", .22),
        (ring(27, 34, 12), None, .25), (ring(29, 32, 4), None, .8), *leaf(26, 62, 80), *leaf(30, 84, 10), *leaf(68, 16.5, 0), *leaf(122, 56, 90), *leaf(104, 90, -10)],
        dict(wall=(136, 60), membrane=(130, 74), vacuole=(82, 56), nucleus=(27, 34), chloroplast=(68, 16), chloroplasts=(68, 16), **{"cell wall": (136, 60), "cell membrane": (130, 74)}))


def heart():
    return Look(100, 112, [
        ("M46 106C28 96 9 76 9 52C9 36 20 28 33 29C40 30 46 33 49 38C51 58 51 84 46 106Z", "blue", .26),
        ("M46 106C66 98 90 78 91 54C92 38 81 28 67 28C59 28 53 32 49 38C51 58 51 84 46 106Z", "red", .26),
        ("M43 32L43 19C43 0 74 -2 74 18L74 28L63 28L63 19C63 12 54 12 54 20L54 32Z", "red", .26),
        ("M18 33L18 6H29V29", "blue", .26),
        ("M10 58C17 61 23 62 27 61M35 60C41 59 46 58 50 56M50 56C56 59 61 60 65 60M74 59C80 58 86 56 91 53", None),
        ("M27 61L30 68M35 60L31 68M65 60L69 67M74 59L70 67", None)],
        {"right atrium": (22, 46), "right ventricle": (32, 80), "left atrium": (74, 43), "left ventricle": (68, 78), "aorta": (48, 9), "vena cava": (23, 14), "superior vena cava": (23, 14), "septum": (50, 76), "valve": (69, 64), "valves": (69, 64),
         "valve left": (69, 64), "valve right": (31, 64), "mitral valve": (69, 64), "tricuspid valve": (31, 64)})


def rocket():
    return Look(64, 150, [
        ("M32 3C42 13 46 25 46 37L18 37C18 25 22 13 32 3Z", None, .3), ("M18 37H46V96H18Z", None, .06),
        (slab(22, 42, 20, 22, 6), "blue", .35), (slab(22, 69, 20, 22, 6), "amber", .35), ("M32 64V69M24 91V97M40 91V97", None),
        ("M27 97H37L35 104H29ZM29 104C28 110 25 114 22 118H42C39 114 36 110 35 104", None, .2),
        ("M18 74L6 98V106L18 96ZM46 74L58 98V106L46 96Z", None, .2),
        ("M24 121C20 130 27 135 32 148C37 135 44 130 40 121Z", "red", .5), ("M29 122C28 127 30 130 32 136C34 130 36 127 35 122Z", "amber", .8)],
        dict(nose=(32, 12), payload=(32, 24), satellite=(32, 24), capsule=(32, 24), oxygen=(38, 52), oxidiser=(38, 52), oxidizer=(38, 52), fuel=(38, 80), engine=(32, 100), pump=(32, 100), pumps=(32, 100), nozzle=(36, 112), fins=(54, 94), fin=(54, 94), flame=(32, 136), exhaust=(32, 140),
             body=(46, 60), **{"oxygen tank": (38, 52), "liquid oxygen": (38, 52), "fuel tank": (38, 80), "combustion chamber": (32, 100), "nose cone": (32, 12), "hot gas": (32, 136)}))


def eye():
    return Look(134, 100, [
        (ring(66, 50, 42), None, .07), ("M31 27C10 34 10 66 31 73", "blue", .16),
        ("M36 25L41 41M36 75L41 59", "blue"), (ring(46, 50, 6, 13), None, .3),
        ("M78 13A39 39 0 0 1 78 87", "red"), ("M106 42C114 44 120 46 130 47M105 59C113 59 119 60 128 62", None)],
        dict(cornea=(17, 48), iris=(39, 34), pupil=(36, 50), lens=(47, 50), retina=(103, 36), nerve=(120, 53), vitreous=(74, 56), sclera=(62, 8), **{"optic nerve": (120, 53)}))


def plant():
    return Look(90, 132, [
        ("M46 96C47 74 44 48 45 28", "lime"), ("M46 72C54 52 70 48 86 52C80 68 64 78 46 72ZM46 72C58 66 68 60 78 57", "lime", .28), ("M45 58C38 38 22 34 5 39C12 54 28 64 45 58ZM45 58C33 52 24 47 14 44", "lime", .28),
        ("M45 30C33 22 34 9 46 2C57 10 57 22 45 30ZM45 28L46 12", "lime", .28), ("M4 96C24 93 66 99 86 95", "amber"),
        ("M46 96C46 106 40 114 34 126M46 102C52 110 58 116 62 128M44 108C36 110 28 110 20 116M50 108C58 108 66 110 74 114", None)],
        dict(leaf=(70, 58), leaves=(70, 58), stem=(46, 84), root=(40, 116), roots=(40, 116), soil=(80, 96), flower=(46, 10), bud=(46, 10)))


def volcano():
    return Look(160, 136, [
        ("M4 92L62 36C66 33 70 36 76 36C82 36 86 33 90 36L152 92", None, .1), ("M22 92L60 54M136 92L94 54M44 92L64 72M112 92L90 72", None),
        ("M70 40C74 60 70 84 66 104M84 40C82 60 86 84 92 104", "red"), ("M36 116C36 104 56 102 78 102C104 102 124 104 124 116C124 128 104 132 78 132C54 132 36 128 36 116Z", "red", .45),
        ("M62 38C56 46 52 50 48 60M90 38C98 48 100 54 106 62", "red"), ("M0 92H160", "amber"),
        ("M58 26C46 26 46 12 58 12C62 2 78 0 84 8C98 4 106 16 96 24C92 30 82 28 78 26C72 32 62 32 58 26Z", "grey", .3)],
        dict(crater=(77, 36), vent=(77, 66), conduit=(77, 66), chamber=(104, 116), magma=(104, 116), lava=(102, 56), ash=(92, 16), rock=(124, 80), crust=(16, 98), **{"magma chamber": (104, 116), "ash cloud": (92, 16)}))


def lungs():
    return Look(130, 120, [
        ("M60 4V40C58 50 50 52 40 58M70 4V40C72 50 80 52 90 58M65 48C62 56 56 60 48 66M65 48C68 56 74 60 82 66", None),
        ("M52 34C36 24 14 52 8 84C4 104 14 108 28 102C42 96 54 98 56 84C58 70 57 56 57 50", "red", .22), ("M78 34C94 24 116 52 122 84C126 104 116 108 102 102C88 96 76 98 74 84C72 70 73 56 73 50", "red", .22),
        ("M40 58C34 64 30 70 26 80M40 58C42 68 40 76 38 86M90 58C96 64 100 70 104 80M90 58C88 68 90 76 92 86", None), ("M6 116C30 102 50 110 65 110C80 110 100 102 124 116", "amber")],
        dict(trachea=(65, 14), windpipe=(65, 14), bronchi=(48, 54), alveoli=(26, 80), lung=(110, 70), diaphragm=(100, 109), **{"air sacs": (26, 80)}))


def tooth():
    return Look(100, 120, [
        ("M18 46C12 22 26 8 40 12C46 14 54 14 60 12C74 8 88 22 82 46C80 66 76 88 70 108C66 116 60 112 58 98C56 82 44 82 42 98C40 112 34 116 30 108C24 88 20 66 18 46Z", None, .1),
        ("M28 46C24 32 32 22 42 24C48 26 52 26 58 24C68 22 76 32 72 46", None), ("M38 44C36 36 42 34 50 36C58 34 64 36 62 44C62 56 66 76 66 98M38 44C38 56 34 76 34 98M44 78C44 60 46 58 50 58C54 58 56 60 56 78", "red", .3),
        ("M0 56C8 48 14 50 20 58M100 56C92 48 86 50 80 58", "red")],
        dict(enamel=(70, 15), dentin=(72, 34), pulp=(50, 47), nerve=(65, 80), root=(72, 92), gum=(92, 52), crown=(24, 22)))


def atom():
    return Look(120, 120, [(ring(60, 60, 54, 20, t), "blue") for t in (0, 60, 120)] + [
        (dots([(55, 55), (66, 58), (57, 66)], 6), "red", .7), (dots([(64, 50), (52, 62), (66, 67)], 6), None, .5), (dots([(6, 60), (87, 13), (87, 107)], 4), "blue", 1)],
        dict(nucleus=(60, 60), electron=(87, 13), electrons=(87, 13), proton=(55, 55), protons=(55, 55), neutron=(66, 67), neutrons=(66, 67), shell=(114, 60), orbit=(114, 60)))


def cylinder(stroke):
    """One of the four strokes of an engine, cut open."""
    top, left, right, gas, fill = dict(intake=(62, 1, 0, "blue", .25), compression=(40, 0, 0, "blue", .55), power=(54, 0, 0, "red", .5), exhaust=(46, 0, 1, "grey", .4))[stroke]
    valve = lambda x, open_: f"M{x} 8V{26 + 7 * open_}M{x - 7} {26 + 7 * open_}H{x + 7}"
    cx, cy = {"intake": (62, 128), "compression": (38, 122), "power": (62, 122), "exhaust": (38, 128)}[stroke]
    lines = [(f"M20 26H80V{top}H20Z", gas, fill), ("M20 104V26H30M44 26H56M70 26H80V104", None), (valve(37, left), None), (valve(63, right), None), (slab(21, top, 58, 20, 3), None, .3),
             (f"M50 {top + 11}L{cx} {cy}", None), (ring(50, 125, 19), None, .06), (ring(cx, cy, 3.4), None, 1)]
    if stroke == "power":
        lines += [("M50 28L44 38H54L48 48", "amber")]
    return Look(100, 148, lines, dict(piston=(66, top + 10), crankshaft=(66, 130), valve=(37, 26), spark=(50, 36), fuel=(50, 40), **{"intake valve": (37, 26), "exhaust valve": (63, 26), "spark plug": (50, 36)}))


def heatpump():
    x, y = 42, 42
    blades = "".join(f"M{x} {y}C{x + 12 * math.cos(a) - 7 * math.sin(a):.1f} {y + 12 * math.sin(a) + 7 * math.cos(a):.1f} {x + 20 * math.cos(a) - 9 * math.sin(a):.1f} {y + 20 * math.sin(a) + 9 * math.cos(a):.1f} {x + 23 * math.cos(a):.1f} {y + 23 * math.sin(a):.1f}" for a in (2 * math.pi * i / 5 for i in range(5)))
    return Look(114, 88, [(slab(4, 6, 106, 72, 7), None, .1), (ring(x, y, 28), None, .1), (blades, None), (ring(x, y, 4), None, 1), ("M82 18H102M82 27H102M82 36H102M82 45H102", None), ("M16 78V85M98 78V85", None)],
                dict(fan=(42, 42), compressor=(92, 60)))


def moon(lit):
    """lit: how far round the month it is, 0 new, .25 first quarter, .5 full."""
    r, side = 40, 1 if lit <= .5 else -1
    k = math.cos(2 * math.pi * lit) * r
    body = [(ring(50, 50, r), "grey" if lit in (0, 1) else None, .05)]
    if lit % 1:
        body.append((f"M50 {50 - r}A{r} {r} 0 0 {1 if side > 0 else 0} 50 {50 + r}A{abs(k):.2f} {r} 0 0 {(1 if side > 0 else 0) if k < 0 else (0 if side > 0 else 1)} 50 {50 - r}Z", "white", .85))
    return Look(100, 100, body)


def globe(tilt=0):
    a = math.radians(tilt)
    ax = lambda r: (50 + r * math.sin(a), 50 - r * math.cos(a))
    (x0, y0), (x1, y1) = ax(54), ax(-54)
    land = "M34 24C44 16 56 18 58 26C56 34 46 34 44 42C38 44 32 36 34 24ZM50 50C60 46 68 52 66 62C62 74 56 82 52 78C48 70 46 58 50 50ZM72 30C80 34 84 42 82 48C76 46 70 38 72 30Z"
    return Look(100, 100, [(ring(50, 50, 38), "blue", .22), (land, "lime", .3)] + ([(f"M{x0:.1f} {y0:.1f}L{50 + 38 * math.sin(a):.1f} {50 - 38 * math.cos(a):.1f}M{50 - 38 * math.sin(a):.1f} {50 + 38 * math.cos(a):.1f}L{x1:.1f} {y1:.1f}", None)] if tilt else []),
                dict(axis=(x0, y0), equator=(50, 50), north=(58, 14)))


def tides():
    """Seen from above the north pole, the moon on the right. Nothing is to scale."""
    return Look(290, 120, [(ring(84, 60, 80, 52), "blue", .3), (ring(84, 60, 42), None, .25), ("M68 34C78 26 90 28 92 36C90 44 80 44 78 52C72 54 66 46 68 34ZM84 60C94 56 102 62 100 72C96 84 90 92 86 88C82 80 80 68 84 60Z", "lime", .3),
                           (ring(262, 60, 24), "white", .8), ("M232 60H176M186 53L175 60L186 67", "lime")],
                {"near": (156, 60), "far": (12, 60), "high tide": (156, 60), "near side": (156, 60), "far side": (12, 60), "low tide": (84, 13), "low": (84, 13), "earth": (84, 60), "moon": (262, 60), "gravity": (204, 60), "pull": (204, 60)})


def balls(*all_):
    """A molecule: circles that touch."""
    return Look(100, 100, [(ring(x, y, r), tone, .4) for x, y, r, tone in all_])


def antibody(x=50, y=50, k=1.0):
    """A thick Y."""
    p = [(-4, 26), (-4, 3), (-22, -17), (-16, -23), (0, -6), (16, -23), (22, -17), (4, 3), (4, 26)]
    return "M" + "L".join(f"{x + a * k:.1f} {y + b * k:.1f}" for a, b in p) + "Z"


OWN = dict(
    cell=cell, plantcell=plantcell, heart=heart, rocket=rocket, eye=eye, plant=plant, volcano=volcano, lungs=lungs, tooth=tooth, atom=atom, heatpump=heatpump,
    intake=lambda: cylinder("intake"), compression=lambda: cylinder("compression"), power=lambda: cylinder("power"), exhaust=lambda: cylinder("exhaust"),
    newmoon=lambda: moon(0), crescent=lambda: moon(.14), firstquarter=lambda: moon(.25), gibbous=lambda: moon(.37), fullmoon=lambda: moon(.5), waninggibbous=lambda: moon(.63), lastquarter=lambda: moon(.75), waningcrescent=lambda: moon(.86),
    earth=lambda: globe(), tiltedearth=lambda: globe(-23), tidalearth=tides,
    mountain=lambda: Look(110, 84, [("M3 80L36 20L54 46L68 28L107 80Z", None, .1), ("M25 40L33 36L38 44L45 33M59 40L66 38L71 44L77 40", None)], dict(peak=(36, 20))),
    sea=lambda: Look(110, 60, [(ripple(4, 106, 14, 7, 3), "blue"), (ripple(4, 106, 30, 7, 3), "blue"), (ripple(4, 106, 46, 7, 3), "blue")]),
    raincloud=lambda: Look(110, 100, [("M28 58C10 58 8 34 26 32C28 12 56 6 66 22C80 14 98 26 94 40C108 46 100 60 88 58Z", None, .14), ("M34 68L28 82M52 68L46 86M70 68L64 82M84 68L78 82", "blue")]),
    germ=lambda: Look(100, 100, [(star(50, 50, 44, 12, 30), "red"), (dots([(50 + 45 * math.cos(math.pi * i / 6), 50 + 45 * math.sin(math.pi * i / 6)) for i in range(12)], 3), "red", .8), (ring(50, 50, 29), "red", .28), (dots([(42, 42), (60, 46), (47, 60)], 4), "red")]),
    antibody=lambda: Look(100, 100, [(antibody(50, 50, 1.7), "blue", .3)]),
    antibodies=lambda: Look(110, 100, [(antibody(26, 32), "blue", .3), (antibody(84, 30), "blue", .3), (antibody(55, 70), "blue", .3)]),
    whitecell=lambda: Look(100, 100, [("M50 8C62 4 70 14 80 18C94 24 90 38 94 50C98 64 86 70 82 80C74 94 62 88 50 93C36 98 30 86 20 80C6 74 12 60 7 50C4 36 14 32 20 20C28 6 38 12 50 8Z", None, .1), ("M36 40C40 28 56 32 54 44C66 42 70 58 58 62C54 74 36 70 38 58C28 54 28 44 36 40Z", "blue", .4)]),
    oxygen=lambda: balls((36, 50, 22, "red"), (68, 50, 22, "red")), carbondioxide=lambda: balls((20, 50, 17, "red"), (80, 50, 17, "red"), (50, 50, 20, "grey")), watermolecule=lambda: balls((28, 66, 14, None), (72, 66, 14, None), (50, 44, 23, "blue")),
    glucose=lambda: Look(100, 100, [("M28 24H72L94 52L72 80H28L6 52Z", "amber", .22), (dots([(28, 24), (72, 24), (94, 52), (72, 80), (28, 80), (6, 52)], 5), "amber", 1)]),
    airmolecules=lambda: Look(130, 100, [(dots([(x + n * 11, y + n * 4) for x, y in ((20, 24), (70, 14), (104, 42), (40, 60), (84, 76), (14, 84)) for n in (0, 1)], 7), "blue", .35)]),
    butterfly=lambda: Look(110, 90, [("M54 40C44 6 10 0 6 16C2 34 24 48 54 46ZM54 48C30 48 16 60 22 74C30 88 50 74 54 52Z", None, .16), ("M56 40C66 6 100 0 104 16C108 34 86 48 56 46ZM56 48C80 48 94 60 88 74C80 88 60 74 56 52Z", None, .16), ("M55 34V66M55 34C52 24 48 20 44 17M55 34C58 24 62 20 66 17", None), (dots([(26, 24), (84, 24)], 5), None)]),
    compressor=lambda: Look(100, 100, [("M30 34A22 16 0 0 1 74 34V78A22 12 0 0 1 30 78Z", None, .14), ("M30 40H74", None), ("M4 66H30M74 30H100M52 18V8", None), (ring(52, 60, 11), None, .1), ("M52 60L58 53", None), ("M38 88V94M66 88V94", None)]),
    sunset=lambda: Look(110, 80, [("M4 62H106M24 74H86", None), ("M29 62A26 26 0 0 1 81 62Z", None, .3), ("M55 26V12M34 32L26 21M76 32L84 21M22 45L9 38M88 45L101 38", None)], None, "amber"),
    radiator=lambda: Look(110, 80, [("".join(slab(x, 8, 13, 58, 6) for x in (6, 23, 40, 57, 74, 91)), None, .12), ("M14 66V76M96 66V76", None)]),
    prism=lambda: Look(100, 90, [("M50 6L94 82H6Z", None, .12)]),
    spanner=lambda: Look(140, 50, [("M34 16H128A9 9 0 0 1 128 34H34C28 44 14 44 8 36L20 30V20L8 14C14 6 28 6 34 16Z", None, .16)]),
    football=lambda: Look(100, 100, [(ring(50, 50, 40), None, .1), ("M50 32L67 44L60 64H40L33 44ZM50 32V11M67 44L87 36M60 64L73 82M40 64L27 82M33 44L13 36", None, .0)]),
    neuron=lambda: Look(170, 90, [("M30 30L16 14M30 30L10 34M34 56L18 72M34 56L36 78M40 26L42 8", None), (ring(42, 42, 19), None, .14), (ring(42, 42, 7), "blue", .7), ("M60 44C90 50 110 36 138 44M138 44L156 28M138 44L160 46M138 44L154 64", None),
                                  ("".join(slab(x, y, 16, 12, 6) for x, y in ((68, 41), (89, 37), (110, 34))), "amber", .4)], dict(dendrites=(16, 14), nucleus=(42, 42), axon=(64, 45), myelin=(97, 43), terminals=(158, 30), **{"cell body": (42, 28), "axon terminals": (158, 30)})),
)
DETAILED = ("animal cell, plant cell, heart, lungs, eye, tooth, neuron, plant, rocket, volcano, butterfly, atom, heat pump, compressor, radiator, tilted earth, earth, tides, new moon, crescent, first quarter, waxing gibbous, full moon, mountain, sea, rain cloud, "
            "virus, antibodies, white blood cell, oxygen, carbon dioxide, water molecule, glucose, air molecules, and the engine strokes intake, compression, power, exhaust")
SAME = {k: v for v, names in dict(
    cell="animal cell|human cell", plantcell="plant cell", heart="human heart", rocket="space rocket|launch vehicle|spaceship", eye="human eye|eyeball", plant="seedling|crop|green plant", lungs="lung", tooth="teeth|molar", heatpump="heat pump|outdoor unit|air conditioner|ac unit|condenser unit",
    intake="intake stroke|suck", compression="compression stroke|squeeze", power="power stroke|combustion stroke|bang|combustion", exhaust="exhaust stroke|blow", newmoon="new moon", crescent="waxing crescent|crescent moon", firstquarter="first quarter|half moon", gibbous="waxing gibbous",
    fullmoon="full moon", waninggibbous="waning gibbous", lastquarter="last quarter|third quarter", waningcrescent="waning crescent", earth="planet|planet earth|world", tiltedearth="tilted earth|earth tilted", tidalearth="earth with tides|tides|tide|tidal bulge|tidal earth", mountain="mountains|hill|hills",
    sea="ocean|lake|river|waves|water surface", raincloud="rain cloud|rain|rainfall|precipitation", germ="virus|bacteria|bacterium|pathogen|germs|viruses|microbe", antibodies="antibody group", whitecell="white blood cell|immune cell|immune system|t cell|b cell|white cell",
    oxygen="o2|oxygen molecule", carbondioxide="co2|carbon dioxide", watermolecule="h2o", glucose="sugar|glucose molecule|starch", airmolecules="air molecules|molecules|gas molecules|air|atmosphere|gas", radiator="heater panel|underfloor heating", spanner="long spanner|lever",
    football="soccer ball", sunset="evening|sunrise|dusk|dawn", neuron="nerve cell|brain cell",
).items() for k in names.split("|")}
ICON = {k: v for v, names in {
    "house": "home|building|living room|indoors|inside", "lightbulb": "lamp bulb|light bulb|bulb|light", "laptop": "computer|your computer|your pc|pc|browser|your browser", "server": "web server|website server|dns server|mail server|web host|host|data center", "smartphone": "phone|mobile", "router": "wifi router|wi fi router|modem|resolver", "wifi": "wi fi|wireless",
    "globe": "website|web|internet|the internet|web page", "book-open": "phone book|directory|dictionary", "bed-double": "bed|bedroom|sleep", "tree-pine": "tree|forest|wood", "trees": "woods", "cloud": "clouds|vapour|vapor|steam", "droplet": "drop|liquid|water", "droplets": "humidity|drops|evaporation", "car": "electric car|petrol car|vehicle", "fuel": "petrol|gas station|petrol station|gasoline",
    "zap": "electricity|spark|energy|current|lightning", "banknote": "money|cash|payment", "piggy-bank": "savings|saving", "landmark": "bank|parliament|government|court|museum", "coins": "interest|cost|costs|income", "users": "people|crowd|voters|family|audience|team", "user": "person|you|customer|man|woman|human|sender|receiver|patient|player|runner|defender|striker|attacker|referee|goalkeeper|keeper|teacher|worker|scientist", "stethoscope": "doctor|gp", "hospital": "clinic",
    "syringe": "vaccine|injection|jab|vaccination", "shield-check": "protection|immunity|protected|defence|defense", "brain": "mind|memory", "wheat": "flour|grain|grass|crops", "cooking-pot": "pot|boil|cook", "flame": "fire|heat|burn", "snowflake": "cold|cool|winter|freeze", "wind": "airflow|breeze", "sprout": "seed|spring", "leaf": "autumn|leaves", "gauge": "pressure|speed", "fan": "blower|ventilator",
    "factory": "power plant|industry|power station|plant works", "utility-pole": "grid|power line|power lines", "mail": "email|letter|message|e mail|inbox", "file-text": "document|bill|draft|paper|form|law|contract", "vote": "ballot|election|voting", "pen-line": "signature|sign|signing|write", "gavel": "judge|ruling", "scale": "balance|justice", "clock": "time|wait|rest|resting", "calendar-days": "date|month|calendar",
    "shopping-cart": "shop|buy|shopping", "store": "market|shop front|seller|supermarket", "truck": "delivery|lorry", "plane": "airplane|flight|aeroplane|aircraft", "ship": "boat", "train-front": "train|railway", "bike": "bicycle", "footprints": "walk|walking|moon landing", "satellite": "sputnik|probe", "rabbit": "hare", "cat": "fox|lion|predator", "bird": "hawk|eagle|owl", "bug": "insect|beetle|caterpillar",
    "croissant": "bread|loaf|dough", "chef-hat": "baker|bake", "microwave": "oven", "egg-fried": "eggs", "milk": "dairy", "headphones": "headset|earphones", "mic": "microphone", "volume-2": "speaker|loudspeaker|sound|noise", "ear": "hearing|your ear", "cpu": "chip|processor|noise chip|model", "hard-drive": "disk|storage drive", "database": "storage|records", "key-round": "key|password", "brick-wall": "wall", "circle-dollar-sign": "dollar|coin", "lock": "encryption|secure|security",
    "refrigerator": "fridge", "washing-machine": "washer", "thermometer": "temperature", "thermometer-sun": "warm", "wrench": "repair|tool|mechanic", "cog": "gear|motor|engine|machine", "tv": "television|smart tv", "gamepad-2": "console|games console", "printer": "printers", "graduation-cap": "school|student|university", "baby": "child", "trophy": "winner|prize|win", "swords": "battle|war|fight", "flag": "goal|finish", "castle": "king|kingdom|empire",
    "crown": "ruler|president|leader|ceo", "search": "lookup|find|search engine", "circle-help": "question", "package": "parcel|goods|product|order|box", "recycle": "recycling", "trash-2": "waste|rubbish|bin", "battery-full": "battery", "plug": "socket|charger|power supply", "plug-zap": "charging|charging station", "arrow-down-to-line": "valve", "rainbow": "colours|colors|spectrum", "radio-tower": "antenna|radio", "rat": "mouse animal|rodent|mice", "cloud-fog": "condensation|fog|mist",
    "umbrella": "insurance", "heart-pulse": "health|pulse", "map-pin": "place|location|city", "mountain-snow": "snow|snowy mountain", "sun": "sunlight|sunshine|summer|day|solar", "eye": "observer|your eye|viewer|sight", "handshake": "deal|agreement", "code-xml": "code|program", "git-merge": "merge", "git-branch": "branch", "rocket": "launch|liftoff", "hammer": "build|construction", "milestone": "step", "circle": "ball|sphere", "orbit": "space|outer space|universe|solar system|cosmos", "waves": "wave",
}.items() for k in names.split("|")}


NATURAL = {"sun": "amber", "flame": "red", "droplet": "blue", "droplets": "blue", "waves": "blue", "snowflake": "blue", "zap": "amber"}


def own(name):
    """The drawing of our own with exactly this name."""
    name = plain(name)
    key = SAME.get(name) or name.replace(" ", "")
    return OWN[key]() if key in OWN else None


@lru_cache(512)
def find(name, loose=True):
    """The drawing for a word or two. loose: "melting snow" is snow too, but only for a word that is a thing by itself."""
    name = plain(name)
    if not name:
        return None
    for v in (name, re.sub(r"(?<=[^s])s$", "", name), re.sub(r"ies$", "y", name)):
        if mine := own(v):
            return mine
        icons = stock("icons")
        mark = next((n for n in (ICON.get(v), v.replace(" ", "-"), ICONS.get(v), ICONS.get(v.replace(" ", "-"))) if n in icons), None)
        if mark:
            return Look(24, 24, [(ring(*dot, .95), None, 1) if (dot := point(d)) else (d, None, .12 if shut(d) else 0) for d in icons[mark]], None, NATURAL.get(mark))
    words = name.split()
    if loose and len(words) > 1:                        # in English the thing itself comes last
        for v in reversed(words):
            if len(v) > 2 and v not in LOOSE and (hit := find(v, False)):
                return hit
    return None


LOOSE = set("the and for with from into your our its his her one two three off out back front left right top bottom high low big small new old more less first last step part point line text type list table link play stop move form".split())


def point(d):
    """An icon's dot is written as a line of no length: where it is."""
    lines = scene.svg(d)
    return lines[0][0] if len(lines) == 1 and math.dist(lines[0][0], lines[0][-1]) < .1 and len(lines[0]) == 2 else None


def shut(d):
    """Does this outline close?"""
    lines = scene.svg(d)
    return len(lines) == 1 and len(lines[0]) > 6 and math.dist(lines[0][0], lines[0][-1]) < .5


# ---- a room from above, in metres --------------------------------------------
FURNITURE = dict(sofa=(2.2, .95), couch=(2.2, .95), armchair=(.9, .9), chair=(.5, .5), table=(1.6, .9), desk=(1.4, .7), tv=(1.4, .3), bed=(1.6, 2.0), wardrobe=(1.8, .6), shelf=(1.6, .35), plant=(.5, .5), rug=(2.4, 1.7), lamp=(.4, .4),
                 fridge=(.6, .65), stove=(.6, .6), sink=(.8, .55), toilet=(.4, .65), bath=(1.7, .75), shower=(.9, .9), fireplace=(1.4, .4), piano=(1.5, .6), counter=(2.4, .6), island=(1.8, .9))
FURNISHED = {k: v for v, names in dict(sofa="settee|sectional", table="dining table|round table", tv="television|tv stand|tv unit|media unit|screen", shelf="bookshelf|bookcase|shelves|shelving", wardrobe="closet|dresser|cupboard|sideboard|cabinet|storage", bed="double bed|single bed", plant="plants|potted plant",
                                       rug="carpet", lamp="floor lamp|light", stove="oven|cooker|hob", fridge="refrigerator", chair="stool|dining chair|office chair|chairs", bath="bathtub|tub", armchair="reading chair|recliner", desk="work desk", counter="worktop|kitchen counter").items() for k in names.split("|")}
FURNISHED["coffee table"] = FURNISHED["coffee"] = "coffeetable"
FURNITURE["coffeetable"] = (1.1, .6)


def piece(name):
    """Which kind of furniture that is."""
    name = plain(name)
    return name if name in FURNITURE else FURNISHED.get(name) or next((FURNISHED.get(w, w) for w in reversed(name.split()) if w in FURNITURE or w in FURNISHED), None)


def above(kind, w, h, side):
    """A piece of furniture seen from above, w by h metres, its back to that side of the room: outlines in metres."""
    turned = side in ("left", "right")
    a, b = (h, w) if turned else (w, h)                 # drawn with its back at the top, then turned
    arm = min(.2, a / 7)
    draw = dict(
        sofa=lambda: [(slab(0, 0, a, b, .12), .16), (slab(arm, .24, a - 2 * arm, b - .3, .08), 0)],
        armchair=lambda: [(slab(0, 0, a, b, .14), .16), (slab(arm, .22, a - 2 * arm, b - .28, .08), 0)], chair=lambda: [(slab(0, .08, a, b - .08, .1), .16), (f"M.02 .02H{a - .02}", 0)],
        table=lambda: [(slab(0, 0, a, b, .08), .1)], desk=lambda: [(slab(0, 0, a, b, .04), .1), (slab(a / 2 - .28, .1, .56, .06, .02), .6)], tv=lambda: [(slab(0, 0, a, b, .04), .12), (f"M.12 {b - .05}H{a - .12}", 0)],
        bed=lambda: [(slab(0, 0, a, b, .08), .1), (slab(.1, .1, a / 2 - .15, .38, .08), .2), (slab(a / 2 + .05, .1, a / 2 - .15, .38, .08), .2), (f"M0 .7H{a}", 0)],
        wardrobe=lambda: [(slab(0, 0, a, b, .02), .12), (f"M{a / 2} 0V{b}", 0)], shelf=lambda: [(slab(0, 0, a, b, .02), .12), ("".join(f"M{a * i / 4} 0V{b}" for i in (1, 2, 3)), 0)],
        plant=lambda: [(ring(a / 2, b / 2, min(a, b) * .24), .3), (star(a / 2, b / 2, min(a, b) / 2, 9, min(a, b) * .1), 0)], rug=lambda: [(slab(0, 0, a, b, .06), .06), (slab(.12, .12, a - .24, b - .24, .04), 0)],
        lamp=lambda: [(ring(a / 2, b / 2, min(a, b) / 2), .12), (ring(a / 2, b / 2, min(a, b) / 8), .9)], stove=lambda: [(slab(0, 0, a, b, .03), .12), (dots([(a * x, b * y) for x in (.28, .72) for y in (.3, .72)], .1), 0)],
        sink=lambda: [(slab(0, 0, a, b, .05), .12), (slab(.1, .1, a - .2, b - .2, .1), 0)], bath=lambda: [(slab(0, 0, a, b, .08), .12), (slab(.08, .08, a - .16, b - .16, .25), 0)], toilet=lambda: [(slab(0, 0, a, .18, .03), .2), (ring(a / 2, b * .62, a * .45, b * .36), .1)],
        shower=lambda: [(slab(0, 0, a, b, .03), .1), (f"M0 0L{a} {b}M{a} 0L0 {b}", 0)], piano=lambda: [(slab(0, 0, a, b, .03), .14), (f"M0 {b * .62}H{a}", 0)]).get(kind, lambda: [(slab(0, 0, a, b, .04), .12)])()
    put = dict(left=lambda p: (p[1], h - p[0]), right=lambda p: (w - p[1], p[0]), bottom=lambda p: (w - p[0], h - p[1])).get(side, lambda p: p)
    return [([[put(p) for p in line] for line in scene.svg(d)], fill) for d, fill in draw]


# ---- a circuit ----------------------------------------------------------------
SYMBOLS = dict(                                         # on a wire that runs along y 0 from x 0 to 100: (outline, fill). The wire itself ends where they begin and goes on where they end
    battery=(30, 70, [("M30 0H40M40 -11V11M47 -22V22M54 -11V11M61 -22V22M61 0H70", 0)]), cell=(38, 62, [("M38 0H45M45 -11V11M55 -22V22M55 0H62", 0)]),
    lamp=(28, 72, [(ring(50, 0, 22), .16), ("M34.5 -15.5L65.5 15.5M65.5 -15.5L34.5 15.5", 0)]), switch=(28, 72, [(ring(30, 0, 3) + ring(70, 0, 3), 1), ("M31 -2L67 -20", 0)]), closed=(28, 72, [(ring(30, 0, 3) + ring(70, 0, 3), 1), ("M32 -2H68", 0)]),
    resistor=(22, 78, [("M22 0L27 -12L36 12L45 -12L54 12L63 -12L72 12L78 0", 0)]), motor=(28, 72, [(ring(50, 0, 22), .16), ("M41 9V-9L50 3L59 -9V9", 0)]), fuse=(26, 74, [(slab(26, -9, 48, 18, 3), .1), ("M26 0H74", 0)]),
    capacitor=(42, 58, [("M45 -20V20M55 -20V20M42 0H45M55 0H58", 0)]), led=(34, 66, [("M36 -16V16L62 0Z", .3), ("M63 -16V16M60 -20L70 -30M68 -14L78 -24", 0)]), meter=(28, 72, [(ring(50, 0, 22), .16), ("M41 9L50 -10L59 9M44.5 2H55.5", 0)]))
PARTS = {k: v for v, names in dict(battery="power supply|power|source|batteries|plug|socket", lamp="bulb|light|light bulb|lightbulb|heater element", resistor="resistance|heating element|heater", switch="open switch", closed="closed switch|switch closed", motor="fan|engine", led="diode|light emitting diode", meter="ammeter|voltmeter",
                                   capacitor="condenser").items() for k in names.split("|")}


def symbol(name):
    name = plain(name)
    return SYMBOLS.get(PARTS.get(name, name)) or next((SYMBOLS[PARTS.get(w, w)] for w in reversed(name.split()) if PARTS.get(w, w) in SYMBOLS), None)


# ---- the earth ------------------------------------------------------------------
@lru_cache(1)
def land():
    """Coasts and borders as lists of (longitude, latitude)."""
    def line(q):
        x = y = 0
        out = []
        for a, b in zip(q[::2], q[1::2]):
            x, y = x + a, y + b
            out.append((x / 50, y / 50))
        return out
    return {k: [line(q) for q in v] for k, v in stock("land").items()}
