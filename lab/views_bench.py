"""How much of a painted window does src/sight.py find? Pages that look like programs are photographed, and the page itself knows what is in it and where.

    python lab/views_bench.py                    every page in lab/views, light and dark, at 100, 125, 150 and 200 %
    python lab/views_bench.py files 1.5 dark     only these
    python lab/views_bench.py misses             and what was missed
    python lab/views_bench.py json               one line of JSON, to compare two versions

In a page, data-is on an element says what it is (Button, Edit, CheckBox, Icon or Text) and data-name what it is called; without data-name its own words count, an empty one is never compared.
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
    if (before && Math.abs(before[2] - r.top) < 3 && r.left >= before[1] + before[3] - 1 && r.left - before[1] - before[3] < 200) last.push([word, r.left, r.top, r.width, r.height])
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
    const top = e.tagName == "TEXTAREA" ? r.top + parseFloat(s.paddingTop) : r.top + (r.height - high) / 2
    for (const word of text.split(/\s+/).filter(Boolean)) { const wide = pen.measureText(word).width; if (x + wide < r.right) add(word, {left: x, top, width: wide, height: high}); x += wide + pen.measureText(" ").width }
  }
  const things = [...document.querySelectorAll("[data-is]")].map(e => ({e, r: e.getBoundingClientRect()})).filter(({r}) => seen(r)).map(({e, r}) =>
    ({role: e.dataset.is, name: e.dataset.name ?? e.innerText.trim().replace(/\s+/g, " "), box: [r.left, r.top, r.right, r.bottom]}))
  return {lines, things}
}"""


def tight(image, line):
    """Text recognition gives the ink of a word, the page gives the room of its line."""
    out = []
    for text, x, y, wide, high in line:
        l, t, r, b = max(0, int(x)), max(0, int(y)), int(x + wide + 1), int(y + high + 1)
        part = image[t:b, l:r].astype(np.int16)
        if part.size:
            ink = np.abs(part - np.median(part.reshape(-1, 3), axis=0)).max(axis=2) > 60
            rows, cols = np.flatnonzero(ink.any(axis=1)), np.flatnonzero(ink.any(axis=0))
            if len(rows) and len(cols):
                out.append((text, l + int(cols[0]), t + int(rows[0]), int(cols[-1] - cols[0] + 1), int(rows[-1] - rows[0] + 1)))
    return out


def score(truth, found):
    """What of the truth was found. Of things that lie in each other, the smaller one is meant."""
    n, missed, used = Counter(), [], set()
    for t in sorted(truth, key=lambda t: (t["box"][2] - t["box"][0]) * (t["box"][3] - t["box"][1])):
        here = [i for i, f in enumerate(found) if i not in used and sight.holds(t["box"], sight.middle(f[3]))]
        want = sight.loose(t["name"])
        named = [i for i in here if want and sight.loose(found[i][1]) == want]
        right = [i for i in named or here if found[i][0] == t["role"]]
        used.update(here)
        n["all"] += 1
        n["found"] += bool(here)
        n["names"] += bool(want) and t["role"] != "Icon"
        n["named"] += bool(named) and t["role"] != "Icon"
        n["role"] += bool(right)
        if not here or want and t["role"] != "Icon" and not named or not right:
            missed.append((t["role"], t["name"], [round(v) for v in t["box"]], [(found[i][0], found[i][1], found[i][2]) for i in here]))
    extra = [f for i, f in enumerate(found) if i not in used and not any(sight.holds(t["box"], sight.middle(f[3])) for t in truth)]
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
                    truth, image = page.evaluate(TRUTH), cv2.imdecode(np.frombuffer(page.screenshot(), np.uint8), 1)
                    lines = [tight(image, [(t, *(v * scale for v in at)) for t, *at in line]) for line in truth["lines"]]
                    yield path.stem, scale, theme, image, lines, [dict(t, box=[v * scale for v in t["box"]]) for t in truth["things"]]
        browser.close()


def main(args):
    names = [p for p in sorted(VIEWS.glob("*.html")) if not {x.stem for x in VIEWS.glob("*.html")} & set(args) or p.stem in args]
    scales, themes = [s for s in SCALES if str(s) in args or f"{s:g}" in args] or SCALES, [t for t in ("light", "dark") if t in args] or ("light", "dark")
    total, by, took = Counter(), {}, []
    for name, scale, theme, image, lines, truth in shots(names, scales, themes):
        begun = time.perf_counter()
        found = sight.things(image, sight.pieces(lines), scale)
        took.append(1000 * (time.perf_counter() - begun))
        n, missed, extra = score(truth, found)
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
