"""Whole diagrams on a real excalidraw.com in the separate test Chrome, on a window station of its own.

    TERPPILOT_LAB=strokes python lab/diagram_test.py            scripts from a file, written out at the speed of a model
    TERPPILOT_LAB=strokes python lab/diagram_test.py live       the real model
"""
from here import LAB, ROOT, SCRATCH
import json, os, sys, threading, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]
import strokes_test as st
from strokes_test import check, run, shot, truth
OUT = Path(SCRATCH + "/diagrams"); OUT.mkdir(parents=True, exist_ok=True)
SCRIPTS = Path(__file__).parent / "diagrams"
EYE = """(()=>{window.S=[];const c=document.querySelector('canvas.static'),o=document.createElement('canvas');o.width=240;o.height=120;const x=o.getContext('2d',{willReadFrequently:true});
window.eye=1;const f=()=>{x.clearRect(0,0,240,120);x.drawImage(c,0,0,240,120);const d=x.getImageData(0,0,240,120).data;const b=d[(60*240+2)*4];let k=0;for(let i=0;i<d.length;i+=4)if(Math.abs(d[i]-b)>18||Math.abs(d[i+1]-b)>18)k++;S.push([Math.round(performance.now()),k]);if(eye)requestAnimationFrame(f)};requestAnimationFrame(f)})()"""


class Mind:
    """Writes a script at the speed of the real one."""
    def __init__(self): self.name, self.asked, self.pace = "", [], .045
    def warm(self): pass
    def drop(self): self.name = None
    def ask(self, text, on=None, picture=None):
        self.asked.append(text); time.sleep(1.0); said = (SCRIPTS / f"{self.name}.txt").read_text("utf-8")
        for i in range(0, len(said), 14):
            if self.name is None: raise RuntimeError("stopped")
            on(said[i:i + 14]); time.sleep(self.pace)
        return dict(text=said)


def main(live, names):
    import base64, io, ctypes as c
    from ctypes import wintypes as w
    import numpy as np, strokes, host, lab_chrome as lc
    from PIL import Image
    from native import u
    mind = host.Mind("thinker", 60_000, host.craft()) if live else Mind()
    H = st.Host(); H.brain = lambda kind="fast": mind; H.shown = 0
    g, tab = st.lab("https://excalidraw.com/")
    try:
        if "light" not in names:
            tab.js("localStorage.setItem('excalidraw-theme','dark')"); tab.call("Page.reload"); time.sleep(3); g.read()
        def look(hwnd):
            im = np.array(Image.open(io.BytesIO(base64.b64decode(tab.call("Page.captureScreenshot", format="png")["result"]["data"]))).convert("RGB"))[:, :, ::-1]
            b, R = g.doc.CurrentBoundingRectangle, w.RECT(); u.GetWindowRect(hwnd, c.byref(R)); y, x_ = b.top - R.top, b.left - R.left
            full = np.zeros((R.bottom - R.top, R.right - R.left, 3), np.uint8); full[y:y + im.shape[0], x_:x_ + im.shape[1]] = im[:full.shape[0] - y, :full.shape[1] - x_]; return full, (R.left, R.top)
        strokes.picture = look
        S = strokes.Strokes(H); had = {}
        for n, name in enumerate(x for x in names if x != "light"):
            mind.name = name; tab.js(EYE); t = time.perf_counter()
            step = {"do": "sketch", "diagram": name.replace("_", " ")}
            r, ms, began = run(S, step, g); tab.js("window.eye=0"); shot(tab, OUT / f"{n}-{name.split()[0]}.png")
            e = truth(tab); seen = json.loads(tab.js("JSON.stringify(S)")); now = {q["id"]: (q["x"], q["y"], q["version"]) for q in e}
            # a blink: much less on the board for a moment than just before
            top = 0; dips = []
            for t0, k in seen[len(seen) // 2:]:
                if k < top * .7 and top > 420: dips.append((t0 - seen[0][0], k, top))
                top = max(top, k)
            check(f"{name}", r is None and not H.notes, f"{ms} ms, first move after {began} ms, {len(e) - len(had)} things, {sum(bool(q.get('startBinding')) for q in e if q['type'] == 'arrow')} arrows tied | {r}")
            check("nothing blinked", not dips, str(dips[:6])); check("what was there is as it was", all(now.get(i) == v for i, v in had.items())); H.notes.clear(); had = now
            json.dump(seen, open(OUT / f"{n}-seen.json", "w"))
        if not live:
            mind.name = "dns"; before = len(truth(tab))
            run(S, {"do": "drag", "act": "pan", "way": "blank"}, g)
            r, ms, _ = run(S, {"do": "sketch", "change": "make it about DNS"}, g); check("a change takes the place of the last one", r is None and "He wants it changed" in mind.asked[-1], f"{before} to {len(truth(tab))} things, {ms} ms | {r}"); shot(tab, OUT / "change.png")
            n = len(truth(tab)); r, ms, _ = run(S, {"do": "drag", "act": "undo", "mine": True}, g); check("undo takes all of it away", r is None and len(truth(tab)) < n - 20, f"{n} to {len(truth(tab))}, {ms} ms | {r}")
            n = len(truth(tab)); mind.name = "tax"; threading.Timer(2.2, S.stop).start(); r, ms, _ = run(S, {"do": "sketch", "diagram": "tax"}, g); check("stop while it thinks", "stop" in str(r) and ms < (9000 if os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" else 3300), f"{ms} ms, {len(truth(tab)) - n} things left | {r}")
            n = len(truth(tab)); mind.name = "tax"; mind.pace = .001; threading.Timer(1.9, S.stop).start(); r, ms, _ = run(S, {"do": "sketch", "diagram": "tax"}, g); check("stop while it draws", "stop" in str(r) and len(truth(tab)) == n, f"{ms} ms, {len(truth(tab)) - n} things left | {r}"); shot(tab, OUT / "stopped.png")
    finally:
        lc.stop()
        getattr(mind, "close", int)()


if __name__ == "__main__":
    if sys.argv[1:2] == ["station"]:
        sys.stdout = sys.stderr = open(sys.argv[2], "w", encoding="utf-8", buffering=1)
        try: main("live" in sys.argv, [a for a in json.loads(os.environ["DIAGRAMS"])])
        except BaseException: __import__("traceback").print_exc(); st.bad.append("it broke")
        os._exit(bool(st.bad))
    names = [a for a in sys.argv[1:] if a != "live"]
    os.environ["DIAGRAMS"] = json.dumps(names or ["startup", "swap", "morning"])
    st.__file__ = __file__; st.OUT = OUT
    if "live" in sys.argv: subprocess_args = None
    sys.exit(st.apart(*(["live"] if "live" in sys.argv else [])))
