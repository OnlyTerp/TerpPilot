"""How much of a painted window does src/sight.py find? Pages that look like programs are photographed, and the page itself knows what is in it and where.

    python lab/views_bench.py                    every page in lab/views, light and dark, at 100, 125, 150 and 200 %
    python lab/views_bench.py files 1.5 dark     only these
    python lab/views_bench.py misses             and what was missed
    python lab/views_bench.py json               one line of JSON, to compare two versions

In a page, data-is on an element says what it is (Button, Edit, CheckBox, Icon or Text) and data-name what it is called; without data-name its own words count, an empty one is never compared.
With a name that is only part of its words ("Dentist" of "Dentist 8:30"), all of its words are right as well: that is how one box is read. Where two say it equally well, data-is has both, the usual one first:
"Text Button" is a tab, a heading of a table or a selected row that has a box of its own, and a press takes either. data-may="Edit" is a place that is right to find without a name, like an empty cell, but not missed.
The words come from the page, so this measures the finding and not the text recognition, and it needs no Windows. A thing counts as
    found     if something in sight.things() has its middle in it, so that a press on that lands on it
    named     if that also has its name
    role      if that is also said to be what it is. For a list row or a link "Text" is right: that is how it can be pressed
    extra     is what was found where the page has nothing
"""
from here import LAB, ROOT          # noqa: F401
import json, sys, time
from collections import Counter
from pathlib import Path
sys.path[:0] = [ROOT, LAB]
import cv2, numpy as np
import sight

VIEWS, SCALES = Path(LAB) / "views", (1.0, 1.25, 1.5, 2.0)
TRUTH = r"""() => {
  const seen = r => r.width > 0 && r.height > 0 && r.bottom > 0 && r.right > 0 && r.left < innerWidth && r.top < innerHeight
  const lines = [], walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT)
  const add = (word, r) => {
    const last = lines.at(-1), before = last?.at(-1)
    if (before && Math.abs(before[2] - r.top) < 1 && Math.abs(r.left - before[1] - before[3]) < .5) { before[0] += word; before[3] += r.width }     // one word in two parts: an underlined first letter
    else if (before && Math.abs(before[2] - r.top) < 3 && r.left >= before[1] + before[3] - 1 && r.left - before[1] - before[3] < 200) last.push([word, r.left, r.top, r.width, r.height])
    else lines.push([[word, r.left, r.top, r.width, r.height]])
  }
  while (walk.nextNode()) {
    const n = walk.currentNode, style = getComputedStyle(n.parentElement)
    if (/^(STYLE|SCRIPT|OPTION)$/.test(n.parentElement.tagName) || style.visibility == "hidden" || +style.opacity == 0) continue
    for (const m of n.data.matchAll(/\S+/g)) {
      const range = document.createRange(); range.setStart(n, m.index); range.setEnd(n, m.index + m[0].length)
      const r = range.getBoundingClientRect(); if (seen(r)) add(m[0], r)
    }
  }
  const pen = document.createElement("canvas").getContext("2d")
  for (const e of document.querySelectorAll("input,textarea,select")) {       // what is in a box is no text of the page
    const text = e.tagName == "SELECT" ? e.selectedOptions[0]?.text : e.value || e.placeholder, r = e.getBoundingClientRect(), s = getComputedStyle(e)
    if (!text || /checkbox|radio|range|password/.test(e.type) || !seen(r)) continue
    pen.font = s.font; let x = r.left + parseFloat(s.borderLeftWidth) + parseFloat(s.paddingLeft); const high = parseFloat(s.fontSize) * 1.17
    const free = Math.max(0, r.width - parseFloat(s.borderLeftWidth) - parseFloat(s.borderRightWidth) - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight) - pen.measureText(text).width)
    x += /right|end/.test(s.textAlign) ? free : s.textAlign == "center" ? free / 2 : 0       // amounts stand on the right
    const top = e.tagName == "TEXTAREA" ? r.top + parseFloat(s.paddingTop) : r.top + (r.height - high) / 2
    for (const word of text.split(/\s+/).filter(Boolean)) { const wide = pen.measureText(word).width; if (x + wide < r.right) add(word, {left: x, top, width: wide, height: high}); x += wide + pen.measureText(" ").width }
  }
  const words = e => (e.innerText ?? e.textContent ?? "").trim().replace(/\s+/g, " ")
  const things = [...document.querySelectorAll("[data-is]")].map(e => ({e, r: e.getBoundingClientRect()})).filter(({r}) => seen(r)).map(({e, r}) =>
    ({role: e.dataset.is, name: e.dataset.name ?? words(e), also: e.dataset.name ? words(e) : "", box: [r.left, r.top, r.right, r.bottom]}))
  const may = [...document.querySelectorAll("[data-may]")].map(e => ({role: e.dataset.may, r: e.getBoundingClientRect()})).filter(({r}) => seen(r)).map(({role, r}) => ({role, box: [r.left, r.top, r.right, r.bottom]}))
  return {lines, things, may}
}"""


BARE = "*, *::placeholder { -webkit-text-fill-color: transparent !important; text-decoration-color: transparent !important }"


def tight(image, bare, line):
    """Text recognition gives the ink of a word, the page gives the room of its line. bare: the same picture without its words, because a picture behind them is no ink, and pale words are."""
    out = []
    for text, x, y, wide, high in line:
        l, t, r, b = max(0, int(x)), max(0, int(y)), int(x + wide + 1), int(y + high + 1)
        if r > l and b > t and image[t:b, l:r].size:
            ink = cv2.absdiff(image[t:b, l:r], bare[t:b, l:r]).max(axis=2) > 24
            rows, cols = np.flatnonzero(ink.any(axis=1)), np.flatnonzero(ink.any(axis=0))
            if len(rows) and len(cols):
                out.append((text, l + int(cols[0]), t + int(rows[0]), int(cols[-1] - cols[0] + 1), int(rows[-1] - rows[0] + 1)))
    return out


def score(truth, found, may=()):
    """What of the truth was found. Of things that lie in each other, the smaller one is meant. may: what is right to find, and not missed."""
    n, missed, used = Counter(), [], set()
    for t in sorted(truth, key=lambda t: (t["box"][2] - t["box"][0]) * (t["box"][3] - t["box"][1])):
        here = [i for i, f in enumerate(found) if i not in used and sight.holds(t["box"], sight.middle(f[3]))]
        want, icon = {sight.loose(t[k]) for k in ("name", "also")} - {""}, t["role"] == "Icon"
        named = [i for i in here if sight.loose(found[i][1]) in want]
        right = [i for i in named or here if found[i][0] in t["role"].split()]
        used.update(here)
        n["all"] += 1
        n["found"] += bool(here)
        n["names"] += bool(want) and not icon
        n["named"] += bool(named) and not icon
        n["role"] += bool(right)
        if not here or want and not icon and not named or not right:
            missed.append((t["role"], t["name"], [round(v) for v in t["box"]], [(found[i][0], found[i][1], found[i][2]) for i in here]))
    extra = [f for i, f in enumerate(found) if i not in used and not any(sight.holds(t["box"], sight.middle(f[3])) for t in truth)
             and not any(f[0] == m["role"] and not f[1] and sight.holds(m["box"], sight.middle(f[3])) for m in may)]
    n["extra"] = sum(f[0] != "Text" for f in extra)         # words that nobody marked can be read, but not more than that
    return n, missed, [f for f in extra if f[0] != "Text"]


def shots(names, scales, themes):
    """Every page as a picture, with what is in it."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:                       # on a PC with a Chrome of its own
            browser = p.chromium.launch(channel="chrome")
        for scale in scales:
            page = browser.new_context(viewport=dict(width=1000, height=640), device_scale_factor=scale).new_page()
            for path in names:
                for theme in themes:
                    page.goto(path.as_uri())
                    page.evaluate("dark => document.documentElement.classList.toggle('dark', dark)", theme == "dark")
                    photo = lambda: cv2.imdecode(np.frombuffer(page.screenshot(), np.uint8), 1)
                    truth, image = page.evaluate(TRUTH), photo()
                    page.add_style_tag(content=BARE)
                    bare = photo()
                    lines = [tight(image, bare, [(t, *(v * scale for v in at)) for t, *at in line]) for line in truth["lines"]]
                    yield path.stem, scale, theme, image, lines, *([dict(t, box=[v * scale for v in t["box"]]) for t in truth[k]] for k in ("things", "may"))
        browser.close()


def main(args):
    names = [p for p in sorted(VIEWS.glob("*.html")) if not {x.stem for x in VIEWS.glob("*.html")} & set(args) or p.stem in args]
    scales, themes = [s for s in SCALES if str(s) in args or f"{s:g}" in args] or SCALES, [t for t in ("light", "dark") if t in args] or ("light", "dark")
    total, by, took = Counter(), {}, []
    for name, scale, theme, image, lines, truth, may in shots(names, scales, themes):
        begun = time.perf_counter()
        found = sight.things(image, sight.pieces(lines), scale)
        took.append(1000 * (time.perf_counter() - begun))
        n, missed, extra = score(truth, found, may)
        total += n
        by.setdefault(name, Counter()).update(n)
        if "misses" in args:
            for m in missed:
                print(f"{name} {scale:g} {theme}: {m[0]} {m[1]!r} at {m[2]} was {m[3] or 'not found'}")
            for f in extra:
                print(f"{name} {scale:g} {theme}: extra {f[0]} {f[1]!r} at {f[3]}")
    if "json" in args:
        return print(json.dumps(dict(total=total, pages=by, ms=round(float(np.median(took)), 1))))
    for name, n in [*by.items(), ("ALL", total)]:
        print(f"{name:12} found {n['found'] / n['all']:6.1%}  named {n['named'] / max(1, n['names']):6.1%}  role {n['role'] / n['all']:6.1%}  extra {n['extra']:4}  of {n['all']}")
    print(f"{np.median(took):.0f} ms for one picture, {max(took):.0f} at most")


if __name__ == "__main__":
    main(sys.argv[1:])
