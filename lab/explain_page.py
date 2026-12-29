"""Explanations on the real drawing page, in a browser without a window. For a guest: it needs Chromium, and Segoe UI for the right widths.

    python lab/explain_page.py stills OUT [--light|--dark] [--scale 2] [--answers DIR] [name ...]     each one finished, as a picture
    python lab/explain_page.py play OUT [--scale 2] [--answers DIR] [name ...]                         as it is drawn while a voice reads: frames, and how long the first stroke took

--answers DIR: what a model wrote (name.txt) in place of the answers in drawings.py. The replayed reply arrives with 160 characters a second,
about 40 tokens, and the voice is a running text without sound.
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]
import draw                                                             # noqa: E402
import scene                                                            # noqa: E402
import sheet                                                            # noqa: E402
from draw_test import LOOKS, PAGE, Stand                                # noqa: E402
from drawings import ASKED                                              # noqa: E402
from playwright.sync_api import sync_playwright                         # noqa: E402

PAPER = sheet.fonts((HERE.parent / "src/ui/overlay.html").read_text("utf-8"))


def answer(name, folder=None):
    if folder:
        return (Path(folder) / f"{name}.txt").read_text("utf-8")
    return "\n".join(json.dumps(b, ensure_ascii=False, separators=(",", ":")) for b in ASKED[name][2]) + "\n"


class Silent:
    def __init__(self, scale):
        self.all = [dict(id=0, x=0, y=0, w=1920, h=1080, scale=scale, main=True)]

    def __getattr__(self, name):
        return lambda *a, **k: None

    def screens(self):
        return self.all

    def brain(self, kind):
        return self


def finished(name, scale, folder=None):
    """All of one explanation as groups for the page, by the program's own reader and layout."""
    host = Silent(scale)
    d = draw.Draw(host)
    got = []

    def put(groups, *a, **k):
        got.extend(groups)
        d.made += [dict(id=str(n), name=g["id"], batch=d.batch) for n, g in enumerate(groups, len(got) - len(groups))]
        return [m["id"] for m in d.made[-len(groups):]]
    d.put = put
    d.batch += 1
    one = draw.Lesson(d, ASKED[name][0], None, host.all[0], title=ASKED[name][1])
    one.asked = time.perf_counter()
    one.plate()
    one.feed(answer(name, folder))
    one.read(True)
    shapes = [s for b in one.beats for s in b["shapes"]]
    if hasattr(one, "easel"):
        one.ended = True
        one.sketch(shapes)
    else:
        got += [g for g in one.ink.place(shapes) if g["k"] != "erase"]
    d.closed = True
    if hasattr(one, "easel"):                           # the board as it is in the end
        got[0]["parts"] = next((g["parts"] for g in got[1:] if g["id"] == "board"), got[0]["parts"])
        got = got[:1] + [g for g in got[1:] if g["id"] != "board"]
    else:
        x0, y0, x1, y1 = scene.box_of_all([p for g in got[1:] for p in g["parts"]])
        b, pad = got[0]["parts"][0], one.pad
        x, y = max(b["x"], x0 - pad), max(b["y"], y0 - pad)
        b.update(x=round(x), y=round(y), w=round(min(b["x"] + b["w"], x1 + pad) - x), h=round(min(b["y"] + b["h"], y1 + pad) - y))
    return [dict(id=str(n), at=0, parts=g["parts"], under=bool(g.get("under"))) for n, g in enumerate(got)]


def stills(out, tones, scales, folder, names):
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        for scale in scales:
            for tone in tones:
                page = b.new_page(viewport=dict(width=round(1920 / scale), height=round(1080 / scale)), device_scale_factor=scale)
                page.on("pageerror", lambda e: print("PAGE ERROR", e))
                page.set_content(PAGE % LOOKS[tone] + "<iframe id=ov style='position:fixed;inset:0;width:100vw;height:100vh;border:0'></iframe>")
                page.evaluate("([h, s]) => { const f = document.querySelector('#ov'); f.srcdoc = h.replace('location.search', JSON.stringify('?screen=0&scale=' + s)); return new Promise(r => f.onload = r) }", [PAPER, scale])
                page.evaluate("() => { const d = document.querySelector('#ov').contentWindow.document; return Promise.all(['hand', 'clean'].map(f => d.fonts.load('20px ' + f))) }")
                for name in names:
                    page.evaluate("() => { const w = document.querySelector('#ov').contentWindow; w.eval('groups.clear(); root.replaceChildren()') }")
                    page.evaluate("m => document.querySelector('#ov').contentWindow.eval('take')(m)", dict(t="draw", op="add", screen=0, seq=1, still=True, groups=finished(name, scale, folder)))
                    page.wait_for_timeout(60)
                    page.screenshot(path=str(out / f"{name}-{tone}-{round(100 * scale)}.png"))
                page.close()
        b.close()


class Replay:
    def __init__(self, text):
        self.text = text

    def ask(self, prompt, feed, picture=None, **more):
        for i in range(0, len(self.text), 4):
            feed(self.text[i:i + 4])
            time.sleep(.025)

    def __getattr__(self, name):
        return lambda *a, **k: self


class Show(Stand):
    """The program's own Draw and Lesson against the page, over its socket."""

    def __init__(self, scale, tone, b):
        self.model = None
        super().__init__(dict(x=0, y=0, w=1920, h=1080, scale=scale))
        self.draw = draw.Draw(self)
        self.context = b.new_context(viewport=dict(width=round(1920 / scale), height=round(1080 / scale)), device_scale_factor=scale)
        self.page, self.errors = self.context.new_page(), []
        self.page.on("pageerror", lambda e: self.errors.append(str(e)))
        self.page.goto(f"http://127.0.0.1:{self.port}/overlay?k=test&screen=0&scale={scale}")
        self.page.evaluate("tone => document.body.style.background = tone === 'light' ? '#ffffff' : '#12151b'", tone)
        self.page.wait_for_timeout(150)

    def brain(self, kind):
        return self.model

    def log(self, kind, **d):
        pass


def play(out, scales, folder, names):
    import draw_test
    draw_test.UI = type("Page", (), dict(read_text=staticmethod(lambda *a: PAPER)))
    results = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        for i, name in enumerate(names):
            scale, tone = scales[i % len(scales)], ("dark", "light")[i % 2]
            h = Show(scale, tone, b)
            h.model = Replay(answer(name, folder))
            h.draw.batch += 1
            one = h.draw.lesson = draw.Lesson(h.draw, ASKED[name][0], None, h.all[0], title=ASKED[name][1])
            started = time.perf_counter()
            one.start()
            first, frames, last = None, 0, 0.0
            (out / name).mkdir(exist_ok=True)
            while not one.over.is_set() and time.perf_counter() - started < 90:
                h.page.wait_for_timeout(8)
                now = time.perf_counter() - started
                if first is None:
                    seen = h.page.evaluate("ids => ids.some(id => { const g = groups.get(id); return g && [...g.querySelectorAll('path')].some(p => p.getAttribute('d')) })", [m["id"] for m in h.draw.made if m["name"] not in ("board", "title")])
                    if seen:
                        first = 1000 * (time.perf_counter() - started)
                elif now - last > .35:
                    last = now
                    h.page.screenshot(path=str(out / name / f"{round(1000 * now):06}.jpg"), type="jpeg", quality=60)
                    frames += 1
            h.page.wait_for_timeout(400)
            h.page.screenshot(path=str(out / name / "end.png"))
            r = dict(name=name, scale=scale, tone=tone, first_ms=first and round(first), seconds=round(time.perf_counter() - started, 1), frames=frames, whole=one.over.is_set(), errors=h.errors)
            print(json.dumps(r), flush=True)
            results.append(r)
            h.draw.close()
            h.context.close()
        b.close()
    (out / "times.json").write_text(json.dumps(results, indent=1), "utf-8")


def main(args):
    take = lambda flag, other: (args.pop(args.index(flag) + 1), args.remove(flag))[0] if flag in args else other
    scale, folder = take("--scale", None), take("--answers", None)
    tones = [t for t in ("light", "dark") if f"--{t}" in args] or ["light", "dark"]
    kind, out, *names = [a for a in args if not a.startswith("--")]
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    names = names or [n for n in ASKED if not folder or (Path(folder) / f"{n}.txt").exists()]
    scales = [float(scale)] if scale else [1, 2]
    stills(out, tones, scales, folder, names) if kind == "stills" else play(out, scales, folder, names)


if __name__ == "__main__":
    main(sys.argv[1:])
