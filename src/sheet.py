"""A finished diagram on the page that lies over everything, for when he is not in Excalidraw.

    diagram.make(script) -> diagram.excalidraw(): shapes -> strokes(): the same shapes as lines the overlay can draw, in the same order

The look is Excalidraw's own dark mode: its letters, its colours turned around, and a line that is drawn twice.
"""
import base64
import math
import re
from pathlib import Path

import diagram
import scene
from geometry import soft_corners

HERE = Path(__file__).parent
RISE = dict(hand=.881, clean=1.004, loud=.9265, code=.875)              # from the top of a row down to the line the letters stand on, in letter sizes
FACE = {code: (name, high) for name, (_, code, high) in diagram.FONTS.items()}


def fonts(html):
    """The overlay page with the letters in it: it may not load anything."""
    face = "".join(f"@font-face{{font-family:{n};src:url(data:font/woff2;base64,{base64.b64encode((HERE / 'ui/fonts' / (n + '.woff2')).read_bytes()).decode()})}}" for n in RISE)
    return html.replace("/*fonts*/", face)


def turned(colour):
    """What Excalidraw's dark mode makes of a colour: inverted by 93 percent, then half way round the colour circle."""
    if not re.fullmatch(r"#[0-9a-f]{6}", colour):
        return None
    r, g, b = (.93 - .86 * int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))
    out = (-.574 * r + 1.43 * g + .144 * b, .426 * r + .43 * g + .144 * b, .426 * r + 1.43 * g - .856 * b)
    return "#" + "".join(f"{round(255 * min(1, max(0, v))):02x}" for v in out)


def outline(e):
    """The line around a shape, or along it."""
    x, y, w, h = e["x"], e["y"], e["width"], e["height"]
    if e["type"] == "rectangle":
        return scene.round_box(x, y, w, h, min(32, .25 * min(w, h)) if e["roundness"] else 0)
    if e["type"] == "ellipse":
        return scene.arc(x + w / 2, y + h / 2, w / 2, h / 2, -100, 360)
    if e["type"] == "diamond":
        return soft_corners([(x + w / 2, y), (x + w, y + h / 2), (x + w / 2, y + h), (x, y + h / 2), (x + w / 2, y)], 14)
    pts = [(x + a, y + b) for a, b in e["points"]]
    if e.get("elbowed"):
        return soft_corners(pts, 16)
    return scene.smooth(pts) if e.get("roundness") else pts


def head(pts):
    """Two short lines at the end of an arrow, leaning on the way it came."""
    tip, back = pts[-1], pts[0]
    for p in reversed(pts):
        if math.dist(p, tip) > 16:
            back = p
            break
    long, turn = min(21, .45 * sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))), math.atan2(back[1] - tip[1], back[0] - tip[0])
    return [[tip, (tip[0] + long * math.cos(turn + a), tip[1] + long * math.sin(turn + a))] for a in (.38, -.38)]


def strokes(e, x, y, k, t=0):
    """One shape of the board as parts for overlay.html. The board's (0, 0) lies at (x, y) and everything is k times as large."""
    put = lambda p: (x + k * p[0], y + k * p[1])
    if e["type"] == "text":
        face, high = FACE[e["fontFamily"]]
        size, rows, at = e["fontSize"], e["text"].split("\n"), dict(left="start", center="middle", right="end")[e["textAlign"]]
        turn = dict(r=[round(math.degrees(e["angle"]), 2), *(round(v, 1) for v in put((e["x"] + e["width"] / 2, e["y"] + e["height"] / 2)))]) if e.get("angle") else {}
        a = e["x"] + dict(start=0, middle=.5, end=1)[at] * e["width"]
        return [dict(k="text", v=row, x=round(put((a, 0))[0], 1), y=round(put((0, e["y"] + (n * high + RISE[face]) * size))[1], 1), s=round(k * size, 2), col=turned(e["strokeColor"]), c="", at=at, b=400, f=face,
                     w=round(k * diagram.wide(row, size, face), 1), **turn, t=round(t + 45 * n), ms=min(300, 90 + 7 * len(row))) for n, row in enumerate(rows) if row.strip()]
    line, seed = outline(e), sum(map(ord, e["id"])) % 63 / 10
    shut = e["type"] not in ("line", "arrow") or e.get("polygon")
    if e.get("angle"):
        cx, cy, c, s = e["x"] + e["width"] / 2, e["y"] + e["height"] / 2, math.cos(e["angle"]), math.sin(e["angle"])
        line = [(cx + (p[0] - cx) * c - (p[1] - cy) * s, cy + (p[0] - cx) * s + (p[1] - cy) * c) for p in line]
    colour, fill = turned(e["strokeColor"]), turned(e["backgroundColor"])
    if not colour and not (fill and shut):
        return []                                                       # only there for arrows to hold on to
    lines, dash = [line], e["strokeStyle"] == "dashed"
    if colour and e["roughness"]:                                       # by hand: gone over twice, never quite the same
        long = scene.even(line, min(7, max(1.5, (e["width"] + e["height"]) / 18)))
        lines = [scene.hand(long, .75 * e["roughness"], seed)] + ([scene.hand(long, 1.1 * e["roughness"], seed + 2.4)] if not dash else [])
    for end, way in (("endArrowhead", 1), ("startArrowhead", -1)):
        if e["type"] == "arrow" and e.get(end):
            lines += head(line[::way])
    flat = lambda pts: [round(v, 1) for p in pts for v in put(p)]
    far = sum(math.dist(a, b) for a, b in zip(line, line[1:]))
    return [dict(k="shape", p=[flat(q) for q in lines] if colour else [], heads=0 if not dash else len(lines) - 1, area=flat(lines[0]) if fill and shut else None, col=colour, fill=fill, w=round(k * e["strokeWidth"], 2), dash=dash, t=round(t), ms=round(min(520, 150 + .55 * far)))]


def around(elements):
    """The rectangle around shapes."""
    xs, ys = [], []
    for e in elements:
        for a, b in e.get("points") or [(0, 0), (e["width"], e["height"])]:
            xs.append(e["x"] + a)
            ys.append(e["y"] + b)
    return min(xs), min(ys), max(xs), max(ys)


def groups(elements, x, y, k, first=0):
    """The whole diagram in the order a hand would draw it: one group per step, each with when it begins, in ms. Gives also when the last one does."""
    out, at = [], first
    for n, step in enumerate(diagram.steps(elements)):
        own = {}                                                        # one thing after the other within a step: the box, then what is in it
        for e in step:
            own.setdefault(e["stage"], []).append(e)
        parts, t = [], 0
        for es in own.values():
            for i, e in enumerate(es):
                parts += strokes(e, x, y, k, t + min(260, 14 * i))
            t += 70
        out.append(dict(id=f"step{n}", k="diagram", at=at, parts=parts))
        at += 100 + min(140, 45 * len(own))
    return out, at


def things(elements, x, y, k, old, first=0):
    """The things of a diagram that is still being thought up, each a drawing of its own. `old`: the ones that are there already, by their place in the order; they are only moved."""
    out, all_ = [], {}
    for e in elements:
        if 1 <= e["stage"] < 90:
            all_.setdefault(e["stage"], []).append(e)
    late, n = min(145, 850 / max(1, len(all_.keys() - old.keys()))), 0
    for stage, es in all_.items():
        parts = [p for i, e in enumerate(es) for p in strokes(e, x, y, k, min(220, 32 * i))]
        if parts:
            out.append(dict(id=f"thing{stage}", k="diagram", thing=stage, same=old.get(stage), at=first + late * n, parts=parts))
            n += stage not in old
    return out, first + late * n
