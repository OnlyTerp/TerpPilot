"""Dragging and drawing in apps, for real, against a practice page and excalidraw.com in the separate test Chrome.

    TERPPILOT_LAB=strokes python lab/aside.py lab/strokes_test.py

What uses the clipboard runs on a window station of its own, because all desktops of a station share one clipboard and that one is his.
There Windows draws nothing, so the board's picture comes from the page's debugging port instead of from the window.
"""
from here import LAB, ROOT, SCRATCH
import base64, ctypes as c, io, json, math, os, subprocess, sys, threading, time
from pathlib import Path
from ctypes import wintypes as w
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
OUT = Path(SCRATCH + "/strokes"); BEST = OUT / "best"; BEST.mkdir(parents=True, exist_ok=True)
PAGE = """<!doctype html><title>Strokes practice</title><style>body{font:16px sans-serif;margin:20px;user-select:text}li,.d{width:220px;padding:10px;margin:4px;background:#dde;list-style:none;user-select:none;touch-action:none}
#track{width:300px;height:12px;background:#ccd;position:relative;margin:24px 0}#thumb,#lift{width:20px;height:20px;background:#36c;position:absolute;top:-4px;left:0;touch-action:none}#shaft{width:12px;height:200px;background:#ccd;position:absolute;left:380px;top:20px}#lift{left:-4px;top:180px}#pad{border:1px solid #999;touch-action:none}#col{position:absolute;left:420px;top:20px}#zone{width:220px;height:60px;border:2px dashed #888}</style>
<p id=text>The quick brown fox jumps over the lazy dog near the river bank.</p>
<label>Loudness <input id=range type=range min=0 max=200 value=20 style="width:300px" aria-label="Loudness"></label>
<div id=track><div id=thumb role=slider tabindex=0 aria-label="Warmth" aria-valuemin=0 aria-valuemax=50 aria-valuenow=0></div></div><div id=shaft><div id=lift role=slider tabindex=0 aria-orientation=vertical aria-label="Height" aria-valuemin=0 aria-valuemax=50 aria-valuenow=0></div></div>
<ul id=list style="padding:0"><li role=button>Alpha<li role=button>Bravo<li role=button>Charlie<li role=button>Delta</ul>
<div class=d draggable=true id=drag5 role=button>Old style card</div><div id=zone role=button aria-label="Drop zone">Drop zone</div>
<div id=col><canvas id=pad width=640 height=420></canvas><br><button id=btn>Press me twice</button><p id=ev></p></div>
<script>window.log=[];window.board={x:0,y:0,pts:[],keys:[]};const $=i=>document.getElementById(i);
thumb.onpointerdown=e=>{thumb.setPointerCapture(e.pointerId);thumb.o=e.clientX-thumb.offsetLeft;thumb.on=1};thumb.onpointermove=e=>{if(!thumb.on)return;let x=Math.max(0,Math.min(280,e.clientX-thumb.o));thumb.style.left=x+'px';thumb.setAttribute('aria-valuenow',Math.round(x/280*50))};thumb.onpointerup=()=>thumb.on=0;
lift.onpointerdown=e=>{lift.setPointerCapture(e.pointerId);lift.o=e.clientY-lift.offsetTop;lift.on=1};lift.onpointermove=e=>{if(!lift.on)return;let y=Math.max(0,Math.min(180,e.clientY-lift.o));lift.style.top=y+'px';lift.setAttribute('aria-valuenow',Math.round((180-y)/180*50))};lift.onpointerup=()=>lift.on=0;
let held=null;list.onpointerdown=e=>{held=e.target.closest('li');list.setPointerCapture(e.pointerId)};list.onpointermove=e=>{if(!held)return;for(const li of list.children){if(li===held)continue;const r=li.getBoundingClientRect();if(e.clientY>r.top&&e.clientY<r.bottom){const after=e.clientY>r.top+r.height/2;list.insertBefore(held,after?li.nextSibling:li);break}}};list.onpointerup=()=>held=null;
drag5.ondragstart=e=>{log.push('dragstart');e.dataTransfer.setData('text','card')};drag5.ondragend=()=>log.push('dragend');zone.ondragover=e=>e.preventDefault();zone.ondrop=e=>{e.preventDefault();log.push('drop')};
const cx=pad.getContext('2d');let on=0,sp=0;addEventListener('keydown',e=>{if(e.code=='Space'){sp=1;e.preventDefault()}});addEventListener('keyup',e=>{if(e.code=='Space')sp=0});
pad.onpointerdown=e=>{pad.setPointerCapture(e.pointerId);on=e.button==1||sp?2:1;board.keys.push([e.shiftKey,e.ctrlKey,e.altKey,e.button]);cx.beginPath();cx.moveTo(e.offsetX,e.offsetY);board.pts.push([])};pad.onpointermove=e=>{if(on==2){board.x+=e.movementX;board.y+=e.movementY;cx.fillStyle='#fc6';cx.fillRect(Math.random()*600,Math.random()*400,20,20)}else if(on==1){for(const q of e.getCoalescedEvents()){board.pts.at(-1).push([q.offsetX,q.offsetY]);cx.lineTo(q.offsetX,q.offsetY)}cx.stroke()}};pad.onpointerup=()=>on=0;pad.onauxclick=e=>e.preventDefault();
btn.ondblclick=()=>log.push('double');btn.oncontextmenu=e=>{e.preventDefault();log.push('menu')};btn.onmouseenter=()=>log.push('hover');</script>"""
FLOW = dict(k="flow", nodes=[["a", "Browser"], ["b", "Server"], ["c", "Database", "blue"], ["d", "Cache", "amber"], ["e", "Queue"], ["f", "Worker", "violet"]],
            edges=[["a", "b", "asks"], ["b", "c", "reads"], ["b", "d", "checks"], ["b", "e", "adds"], ["e", "f", "feeds"], ["f", "c", "writes"]])
WAVE = dict(k="free", tone="white", points=[[60, 700], [120, 500], [200, 420], [280, 500], [330, 640], [400, 700], [470, 560], [540, 420], [620, 500], [660, 660], [740, 690], [800, 560], [860, 430], [930, 500], [960, 640]])
DECIDE = [dict(k="box", id="x", x=100, y=200, w=220, h=120, text="Idea", tone="amber"), dict(k="diamond", id="y", x=440, y=160, w=240, h=220, text="Good?"), dict(k="ellipse", id="z", x=780, y=200, w=200, h=130, text="Ship it", tone="lime"),
          {"k": "arrow", "from": "x", "to": "y"}, {"k": "arrow", "from": "y", "to": "z", "text": "yes"}, dict(k="text", x=380, y=40, text="How we decide", size="l")]
bad = []


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, more, flush=True)
    bad.append(what) if not ok else None


class Host:
    goal, said, asked, seen, notes = "", "", [], [], []
    def push(self, t, **d): self.seen.append((time.perf_counter(), t, d))
    def log(self, kind, **d): self.notes.append(d); print("   note:", d)
    def approve(self, what, item=""): self.asked.append(what); return False
    @property
    def terppilot(self): from pilot import TerpPilot; return TerpPilot(None, None, self.approve)       # what is asked about is decided there


def lab(url, hands=None):
    """The test Chrome with this page. On a station without a screen its window never counts as visible, so it is found by its size."""
    import lab_chrome as lc, native, page
    from native import u
    if hands:
        p, hwnd = lc.start(hands, url)
        time.sleep(3)
    else:
        lc.aside.unseen(); p, hwnd = subprocess.Popen([lc.CH, "--user-data-dir=" + lc.PROFILE, f"--remote-debugging-port={lc.PORT}", "--no-first-run", "--no-default-browser-check", "--disable-sync", "--mute-audio", "--window-position=60,60",
                                    "--window-size=1400,1000", "--hide-crash-restore-bubble", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL), None
        end = time.time() + 20
        while time.time() < end and not hwnd:
            time.sleep(.5)
            found = []

            def visit(x, _):
                z, r = w.DWORD(), w.RECT()
                u.GetWindowThreadProcessId(x, c.byref(z)); u.GetWindowRect(x, c.byref(r))
                if z.value == p.pid and native.kind(x) == "Chrome_WidgetWin_1" and r.bottom - r.top > 700: found.append(x)
                return True
            u.EnumWindows(native.PROC(visit), 0)
            hwnd = found[0] if found else None
        json.dump(dict(pid=p.pid, hwnd=hwnd), open(lc.HOME / "lab.json", "w"))
        time.sleep(4)
    for left in range(80):
        try: tab = lc.Tab(next(x for x in lc.pages() if url.split("/")[2] in x["url"])["webSocketDebuggerUrl"]); break
        except (OSError, StopIteration): time.sleep(.5)
    else: raise RuntimeError(f"the test Chrome never showed {url}")
    if "excalidraw" in url:             # what an earlier run left on the board
        tab.js("localStorage.clear()"); tab.call("Page.reload"); time.sleep(4)
    g = page.Page(hands, p.pid, hwnd); g.app = "chrome.exe"; g.read()
    return g, tab


def truth(tab):
    time.sleep(.6)              # it saves itself half a second after a change
    return [e for e in json.loads(tab.js("localStorage.getItem('excalidraw')") or "[]") if not e.get("isDeleted")]


def shot(tab, path):
    Path(path).write_bytes(base64.b64decode(tab.call("Page.captureScreenshot", format="png")["result"]["data"]))


def run(S, step, g):
    from pc import Trouble
    t = time.perf_counter()
    first = len(S.host.seen)
    try: r = S.serve(step, g)
    except Trouble as e: r = f"Trouble: {e}"
    began = next((s[0] for s in S.host.seen[first:]), t) - t
    return r, round(1000 * (time.perf_counter() - t)), round(1000 * began)


# ---- on the hidden desktop: the practice page, and the board as Windows shows it
def desktop():
    import http.server, strokes, lab_chrome as lc
    from hands import Hands
    from native import u

    class Serve(http.server.BaseHTTPRequestHandler):
        def do_GET(self): self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(PAGE.encode())
        def log_message(self, *a): pass
    threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", lc.PORT + 1000), Serve).serve_forever, daemon=True).start()
    h = Hands("strokes"); h.call("set_agent_cursor_enabled", enabled=False)
    S, real = strokes.Strokes(Host()), []
    for name in ("move", "button"): setattr(strokes.physical.Session, name, staticmethod(lambda *a: real.append(a)))      # the only two ways to his mouse; Windows does not say on this desktop where it is
    try:
        g, tab = lab(f"http://127.0.0.1:{lc.PORT + 1000}/", h)
        js = lambda x: json.loads(tab.js(f"JSON.stringify({x})"))
        front = u.GetForegroundWindow()
        r, ms, began = run(S, {"do": "drag", "id": "Loudness", "slide": 70}, g); check("a plain slider to 70 percent", r is None and js("+range.value") in range(136, 145), f"{js('+range.value')} of 200, {ms} ms, moving after {began} | {r}")
        r, ms, _ = run(S, {"do": "drag", "id": "Loudness", "slide": 0}, g); check("and to nothing", r is None and js("+range.value") == 0, f"{js('+range.value')}, {ms} ms | {r}")
        r, ms, _ = run(S, {"do": "drag", "id": "Warmth", "slide": 40}, g); check("a home-made slider to 40 percent", abs(js("+thumb.getAttribute('aria-valuenow')") - 20) <= 1, f"{js('thumb.getAttribute(`aria-valuenow`)')} of 50, {ms} ms | {r}")
        r, ms, _ = run(S, {"do": "drag", "id": "Warmth", "slide": 100}, g); top = js("+thumb.getAttribute('aria-valuenow')"); r, ms, _ = run(S, {"do": "drag", "id": "Warmth", "slide": 30}, g); check("to its end, and back from there to 30 percent", top == 50 and abs(js("+thumb.getAttribute('aria-valuenow')") - 15) <= 1, f"{top}, then {js('thumb.getAttribute(`aria-valuenow`)')} of 50, {ms} ms | {r}")
        r, ms, _ = run(S, {"do": "drag", "id": "Height", "slide": 60}, g); check("and one that goes up to 60 percent", abs(js("+lift.getAttribute('aria-valuenow')") - 30) <= 1, f"{js('lift.getAttribute(`aria-valuenow`)')} of 50, {ms} ms | {r}")
        # other forms of it: how wide and high the way and the handle are, which way it goes, and what the page says of that
        for name, way, hand, goes, says, to in (("a thin, high handle", (200, 12), (4, 40), "right", "", 40), ("one that goes from right to left", (200, 12), (20, 20), "left", "", 40), ("one that goes upwards and does not say so", (12, 200), (20, 20), "up", "", 40),
                                                ("one that goes down", (12, 200), (20, 20), "down", "vertical", 40), ("a wide, flat handle of an upright one", (12, 200), (40, 12), "up", "vertical", 60), ("a whole slider that is upright and does not say so", (24, 200), None, "up", "", 60)):
            js(f"""(()=>{{shaft.style.display='none';window.odd&&odd.remove();const W={way[0]},H={way[1]},w={hand[0] if hand else 12},h={hand[1] if hand else 12},goes='{goes}',flat=goes=='right'||goes=='left',whole={int(not hand)},L=flat?W-w:H-h;
                document.body.insertAdjacentHTML('beforeend',`<div id=odd style="position:absolute;left:${{flat?200:385}}px;top:${{flat?60:24}}px;width:${{W}}px;height:${{H}}px;background:#ccd;touch-action:none"><div id=knob style="position:absolute;width:${{w}}px;height:${{h}}px;background:#a33;touch-action:none"></div></div>`);
                const k=document.getElementById('knob'),s=whole?document.getElementById('odd'):k;s.setAttribute('role','slider');s.tabIndex=0;s.setAttribute('aria-label','Odd');s.setAttribute('aria-valuemin',0);s.setAttribute('aria-valuemax',50);if('{says}')s.setAttribute('aria-orientation','{says}');
                const put=v=>{{window.stands=Math.round(v*50);s.setAttribute('aria-valuenow',stands);const p=(goes=='left'||goes=='up'?1-v:v)*L;k.style[flat?'left':'top']=p+'px';k.style[flat?'top':'left']=((flat?H-h:W-w)/2)+'px'}};put(0);let on=0,o=0;
                s.onpointerdown=e=>{{s.setPointerCapture(e.pointerId);on=1;const r=k.getBoundingClientRect();o=whole?(flat?w:h)/2:flat?e.clientX-r.left:e.clientY-r.top;move(e)}};const move=e=>{{const r=document.getElementById('odd').getBoundingClientRect(),p=Math.max(0,Math.min(1,((flat?e.clientX-r.left:e.clientY-r.top)-o)/L));put(goes=='left'||goes=='up'?1-p:p)}};
                s.onpointermove=e=>{{if(on)move(e)}};s.onpointerup=()=>on=0;return 1}})()"""); time.sleep(.4); g.read()
            r, ms, _ = run(S, {"do": "drag", "id": "Odd", "slide": to}, g); check(f"{name}, to {to} percent", abs(js("stands") - to / 2) <= 1, f"{js('stands')} of 50, {ms} ms | {r}")
        # the lower handle of a range stands right at the upper one: it cannot go on, and must not be pulled the other way to find out
        js("""(()=>{odd.innerHTML='<div id=knob style="position:absolute;left:90px;top:-4px;width:20px;height:20px;background:#a33;touch-action:none"></div>';odd.style.cssText='position:absolute;left:200px;top:60px;width:200px;height:12px;background:#ccd;touch-action:none';
            odd.removeAttribute('role');const k=document.getElementById('knob');k.setAttribute('role','slider');k.tabIndex=0;for(const [n,v] of [['label','Lowest price'],['valuemin',0],['valuemax',50],['valuenow',25],['orientation','horizontal']])k.setAttribute('aria-'+n,v);window.went=[];let on=0,o=0;
            k.onpointerdown=e=>{k.setPointerCapture(e.pointerId);on=1;o=e.clientX-k.getBoundingClientRect().left};k.onpointermove=e=>{if(!on)return;const p=Math.max(0,Math.min(90,e.clientX-odd.getBoundingClientRect().left-o));k.style.left=p+'px';const v=Math.round(p/180*50);k.setAttribute('aria-valuenow',v);went.push(v)};k.onpointerup=()=>on=0;return 1})()"""); time.sleep(.4); g.read()
        r, ms, _ = run(S, {"do": "drag", "id": "Lowest price", "slide": 80}, g); check("a handle that is held up by the other one: it stays there, and he is told", js("Math.min(25,...went)") == 25 and js("+knob.getAttribute('aria-valuenow')") == 25 and r, f"{js('went.join()')[:80]}, {ms} ms | {r}")
        js("(odd.remove(),shaft.style.display='',1)"); g.read()
        order = lambda: js("[...list.children].map(x=>x.textContent.trim())")
        r, ms, _ = run(S, {"do": "drag", "from": "Alpha", "to": "Charlie", "edge": "after"}, g); check("a list put in another order", order() == ["Bravo", "Charlie", "Alpha", "Delta"], f"{order()}, {ms} ms | {r}")
        r, ms, _ = run(S, {"do": "drag", "from": "Delta", "to": "Bravo", "edge": "before"}, g); check("and upwards", order() == ["Delta", "Bravo", "Charlie", "Alpha"], f"{order()}, {ms} ms | {r}")
        r, ms, _ = run(S, {"do": "drag", "select": "brown fox jumps"}, g); check("text marked", js("getSelection().toString()") == "brown fox jumps", f"{js('getSelection().toString()')!r}, {ms} ms | {r}")
        js("(document.body.insertAdjacentHTML('beforeend','<p id=deep style=\"position:absolute;left:20px;top:4000px\">A lighthouse stands far below everything else.</p>'),getSelection().removeAllRanges(),1)")
        r, ms, _ = run(S, {"do": "drag", "select": "lighthouse stands far"}, g); check("text marked far below what shows", r is None and js("getSelection().toString()") == "lighthouse stands far", f"{js('getSelection().toString()')!r}, {ms} ms | {r}")
        js("(deep.remove(),getSelection().removeAllRanges(),scrollTo(0,0),1)"); time.sleep(.4); g.read()
        b = js("(()=>{const r=pad.getBoundingClientRect();return [r.left,r.top,r.width,r.height,devicePixelRatio]})()"); d = g.doc.CurrentBoundingRectangle; R = w.RECT(); c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(g.at["window_id"]), 9, c.byref(R), 16)
        at = lambda x, y: [1000 * (d.left + (b[0] + x) * b[4] - R.left) / (R.right - R.left), 1000 * (d.top + (b[1] + y) * b[4] - R.top) / (R.bottom - R.top)]
        ring = [at(320 + 120 * math.cos(a / 9), 210 + 120 * math.sin(a / 9)) for a in range(58)]
        r, ms, _ = run(S, {"do": "drag", "points": ring}, g); p = js("board.pts.at(-1)"); off = max((abs(math.dist(q, (320, 210)) - 120) for q in p), default=99)
        check("a circle drawn freehand", r is None and len(p) > 40 and off < 3, f"{len(p)} points, at most {off:.1f} off the line, {ms} ms | {r}"); shot(tab, OUT / "page.png")
        r, ms, _ = run(S, {"do": "drag", "points": [at(100, 100), at(200, 160)], "button": "middle"}, g); check("a canvas pulled with the wheel button", [round(v) for v in js("[board.x,board.y]")] == [100, 60] or abs(js("board.x")) > 60, f"{js('[board.x,board.y,board.keys.at(-1)]')}, {ms} ms | {r}")
        was = js("board.x"); r, ms, _ = run(S, {"do": "drag", "points": [at(300, 100), at(200, 100)], "hold": "space"}, g); check("and with space held", js("board.x") - was < -60, f"{js('board.x')}, {ms} ms | {r}")
        n = js("board.keys.length"); r, ms, _ = run(S, {"do": "drag", "points": [at(20, 380), at(120, 400)], "hold": ["shift"]}, g)
        for _ in range(20):             # on a busy PC the page hears of it a little later
            if js("board.keys.length") > n: break
            time.sleep(.05)
        check("shift held", js("board.keys.at(-1)") == [True, False, False, 0], f"{js('board.keys.at(-1)')} | {r}")
        plain = S.pen
        def held(g): p = plain(g); p.stuck = True; return p             # only the way around a held ctrl; that Windows reports one cannot be staged here
        S.pen = held; r, ms, _ = run(S, {"do": "drag", "points": [at(20, 300), at(120, 330)]}, g); S.pen = plain
        check("the way around a held ctrl draws the same line", r is None and js("board.keys.at(-1)") == [False, False, False, 0] and len(js("board.pts.at(-1)")) > 5, f"{len(js('board.pts.at(-1)'))} points, {ms} ms | {r}")
        for act, word in (("double", "double"), ("right", "menu"), ("hover", "hover")):
            js("log.length=0"); r, ms, _ = run(S, {"do": "drag", "act": act, "at": "Press me twice"}, g); time.sleep(.1); check(act, not r and word in js("log"), f"{js('log')}, {ms} ms | {r}")
        js("log.length=0"); r, ms, _ = run(S, {"do": "drag", "from": "Old style card", "to": "Drop zone"}, g); time.sleep(.5); print("INFO an old style (HTML5) drag with messages:", js("log"), f"{ms} ms | {r}")
        cursor = [s for s in S.host.seen if s[1] == "draw"]; gaps = [b_[0] - a_[0] for a_, b_ in zip(cursor, cursor[1:])]
        check("the second pointer is shown, at most 60 a second", len(cursor) > 50 and sorted(gaps)[len(gaps) // 10] > .012 and all(set(s[2]) == {"k", "x", "y", "down"} for s in cursor), f"{len(cursor)} messages, last {cursor[-1][2]}")
        check("his mouse was never asked for, and the window in front stayed", u.GetForegroundWindow() == front and not real)
        tab.close(); lc.stop(); time.sleep(1)
        g, tab = lab("https://excalidraw.com/", h)
        front = u.GetForegroundWindow()
        x = strokes.Excalidraw(g, S.pen(g)); a = x.area; k = x.css / 1.5          # written on a screen at scaling 150
        for n in range(3): x.tool("r"); x.pen.stroke([(a[0] + k * (60 + 560 * n), a[1] + k * 200), (a[0] + k * (460 + 560 * n), a[1] + k * 700)], 120)
        x.pen.key("escape"); old = truth(tab)
        t = time.perf_counter(); image, _ = strokes.picture(g.at["window_id"]); one = time.perf_counter() - t; t = time.perf_counter(); strokes.empty(image, (300, 200)); print(f"INFO looking takes {1000 * one:.0f} ms, finding room {1000 * (time.perf_counter() - t):.0f} ms")
        q = S.quick("move to a blank area", g); check("he says: move to a blank area", q == {"do": "drag", "act": "pan", "way": "blank"}, str(q))
        r, ms, began = run(S, q, g); view = tab.js("new Promise(f=>setTimeout(()=>f(localStorage.getItem('excalidraw-state')),700))"); s = json.loads(view); e = max(old, key=lambda q: q['x'])
        check("the board is moved until it is empty there", r is None and e["x"] + e["width"] + s["scrollX"] < 420 and len(truth(tab)) == 3, f"{ms} ms, moving after {began}; the box now ends at {e['x'] + e['width'] + s['scrollX']:.0f} of 1386 | {r}"); shot(tab, OUT / "blank.png")
        for said, key, ok in (("zoom out", "zoom", lambda a_, b_: b_ < a_), ("zoom in", "zoom", lambda a_, b_: b_ > a_)):
            z = json.loads(tab.js("localStorage.getItem('excalidraw-state')"))["zoom"]["value"]; r, ms, _ = run(S, S.quick(said, g), g); time.sleep(.7); z2 = json.loads(tab.js("localStorage.getItem('excalidraw-state')"))["zoom"]["value"]; check(said, ok(z, z2), f"{z:.2f} to {z2:.2f}, {ms} ms | {r}")
        x = strokes.Excalidraw(g, S.pen(g)); a = x.area; x.tool("o"); x.pen.stroke([(a[0] + k * 500, a[1] + k * 300), (a[0] + k * 700, a[1] + k * 500)], 150); n = len(truth(tab)); g.read(); r, ms, _ = run(S, S.quick("undo that", g), g); check("undo that", n == 4 and len(truth(tab)) == 3, f"{n} then {len(truth(tab))}, {ms} ms | {r}")
        r, ms, _ = run(S, {"do": "drag", "act": "zoom", "way": "fit"}, g); check("fit it on the screen", r is None, f"{ms} ms | {r}")
        check("again: his mouse never asked for, the window in front stayed", u.GetForegroundWindow() == front and not real)
    finally:
        lc.stop(); h.close()


# ---- on a station of its own: whole drawings and the clipboard
def station():
    import numpy as np, strokes, lab_chrome as lc
    from PIL import Image
    from native import u
    held = strokes.Clip(); held.kept = []; html = u.RegisterClipboardFormatW("HTML Format"); dib = bytes((c.c_uint32 * 10)(40, 2, 2, 1 | 24 << 16)) + bytes(range(16))
    mine = [(13, "his own words\0".encode("utf-16-le")), (html, b"<b>his own words</b>\0"), (8, dib), (u.RegisterClipboardFormatW("Some App"), bytes(range(256)) * 400)]

    def on_it():
        with strokes.Clip() as x: return {n: bytes(d) for n, d in x.kept if isinstance(d, bytes)}
    held.fill(mine); before = on_it()
    with strokes.Clip() as x: x.put("something else"); inside = x.text()
    check("the clipboard comes back: text, web text, picture, an app's own data", inside == "something else" and on_it() == before and all(before[n][:len(d)] == d for n, d in mine), f"{sorted(before)}")
    with strokes.Clip() as x: x.put("something else"); strokes.Clip().put("he copied this meanwhile")
    check("what he copies meanwhile stays", held.text() == "he copied this meanwhile"); held.fill(mine); before = on_it()
    ours = '{"type":"excalidraw/clipboard","elements":[]}'
    def slow(after, text): return lambda: threading.Timer(after, lambda: strokes.Clip.fill(held, [(13, (text + "\0").encode("utf-16-le"))])).start()
    with strokes.Clip() as clip: got = clip.copied(slow(.6, ours), .2)
    time.sleep(.2); early = on_it() == before; time.sleep(.6); check("an answer that comes after we are done does not stay on his clipboard", got is None and early and on_it() == before)
    with strokes.Clip() as clip: clip.copied(slow(.5, ours), .1)
    with strokes.Clip() as clip: got = clip.copied(slow(.05, ours + " "), .5)
    time.sleep(.9); check("nor when the next drawing has begun by then", got == ours + " " and on_it() == before, f"{got!r}")
    with strokes.Clip() as clip: clip.copied(slow(.7, ours), .1)
    time.sleep(.2); slow(0, "he copied this meanwhile")(); time.sleep(.2); check("and what he copies while we wait stays", held.text() == "he copied this meanwhile"); time.sleep(.7); held.fill(mine); before = on_it()
    try:
        g, tab = lab("https://excalidraw.com/")

        def look(hwnd):
            im = np.array(Image.open(io.BytesIO(base64.b64decode(tab.call("Page.captureScreenshot", format="png")["result"]["data"]))).convert("RGB"))[:, :, ::-1]
            b, R = g.doc.CurrentBoundingRectangle, w.RECT(); u.GetWindowRect(hwnd, c.byref(R)); y, x_ = b.top - R.top, b.left - R.left
            full = np.zeros((R.bottom - R.top, R.right - R.left, 3), np.uint8); full[y:y + im.shape[0], x_:x_ + im.shape[1]] = im[:full.shape[0] - y, :full.shape[1] - x_]; return full, (R.left, R.top)
        strokes.picture = look
        S = strokes.Strokes(Host())

        parts, had = [], set()

        def part(e):                    # the rectangle each drawing takes up
            new = [q for q in e if q["id"] not in had]; had.update(q["id"] for q in e)
            if not new: raise RuntimeError(f"nothing was drawn: {r}")
            parts.append((min(q["x"] for q in new), min(q["y"] for q in new), max(q["x"] + q["width"] for q in new), max(q["y"] + q["height"] for q in new)))

        def drawn(e): return {q["id"]: q for q in e}, {q["containerId"]: q["originalText"] for q in e if q["type"] == "text" and q.get("containerId")}
        r, ms, began = run(S, {"do": "sketch", "scene": [FLOW]}, g); e = truth(tab); part(e); by, said = drawn(e); shot(tab, BEST / "1-six-boxes-by-hand.png")
        links = {(said.get(q["startBinding"]["elementId"]), said.get(q["endBinding"]["elementId"]), said.get(q["id"])) for q in e if q["type"] == "arrow" and q["startBinding"] and q["endBinding"]}; names = dict(map(lambda n: (n[0], n[1]), FLOW["nodes"]))
        fills = {said[q["id"]]: q["backgroundColor"] for q in e if q["type"] == "rectangle"}
        check("six boxes and six arrows, by hand, tied and labelled", r is None and links == {(names[a], names[b], t) for a, b, t in FLOW["edges"]} and len(e) == 24 and not S.host.notes, f"{ms} ms, first move after {began}, {len(e)} things | {r}")
        check("in under five seconds", ms < 5000, f"{ms} ms"); check("in the right colours", fills == dict(Browser="#b2f2bb", Server="transparent", Database="#a5d8ff", Cache="#ffec99", Queue="transparent", Worker="#d0bfff"), str(fills))
        check("the clipboard is his again", on_it() == before, repr(held.text()[:90])); first = {q["id"]: (q["x"], q["y"], q["version"]) for q in e}
        r, ms, _ = run(S, {"do": "sketch", "scene": [WAVE]}, g); e = truth(tab); part(e); line = next((q for q in e if q["type"] == "freedraw"), None); check("a freehand line", r is None and line and len(line["points"]) > 40, f"{len(line['points']) if line else 0} points, {ms} ms | {r}"); shot(tab, BEST / "2-freehand.png")
        r, ms, _ = run(S, {"do": "sketch", "scene": DECIDE}, g); e = truth(tab); part(e); shot(tab, BEST / "3-decision.png"); check("a decision, with a diamond, an ellipse and a title", r is None and {q["type"] for q in e} >= {"diamond", "ellipse", "text"}, f"{ms} ms | {r}")
        r, ms, _ = run(S, {"do": "sketch", "scene": [FLOW], "way": "paste"}, g); e = truth(tab); part(e); check("the six boxes in one go", r is None and sum(q["type"] == "arrow" for q in e) == 14, f"{ms} ms | {r}")
        chart = [dict(k="chart", type="bar", title="Sales", data=[["Mon", 4], ["Tue", 7], ["Wed", 5], ["Thu", 9]])]; r, ms, _ = run(S, {"do": "sketch", "scene": chart}, g); check("a chart", r is None, f"{ms} ms | {r}"); shot(tab, OUT / "chart.png")
        e = truth(tab); part(e); write, lost = strokes.Excalidraw.label, []
        def skip(self, text): lost.append(text) if not lost else write(self, text)          # a busy moment swallows the first label
        strokes.Excalidraw.label = skip; n = len(e); r, ms, _ = run(S, {"do": "sketch", "scene": DECIDE[:5]}, g); strokes.Excalidraw.label = write; e = truth(tab); part(e)
        check("a label got lost: only that drawing is taken away and done again", r is None and lost and S.host.notes and len(e) == n + 9, f"{len(e) - n} new things, {ms} ms | {r}"); now = {q["id"]: (q["x"], q["y"], q["version"]) for q in e}; check("nothing that was there has changed", all(now.get(i) == v for i, v in first.items()))
        over = [(n, m) for n, p in enumerate(parts) for m, q in enumerate(parts[:n]) if p[0] < q[2] and q[0] < p[2] and p[1] < q[3] and q[1] < p[3]]
        check("and no drawing lies on top of another", len(parts) == 6 and not over, str(over))
        run(S, {"do": "drag", "act": "zoom", "way": "fit"}, g); time.sleep(.8); shot(tab, BEST / "4-whole-board.png")
        check("the clipboard is still his", on_it() == before, repr(held.text()[:90]))
        for what, view in (("the last drawing goes, all of it, although the board was moved", None), ("and the one before it", None)):
            was = {q["id"]: (q["x"], q["y"]) for q in truth(tab)}; gone = S.mine[-1][1]; r, ms, _ = run(S, {"do": "drag", "act": "undo", "mine": True}, g); here = {q["id"]: (q["x"], q["y"]) for q in truth(tab)}
            check(what, r is None and here == {i: v for i, v in was.items() if i not in gone} and gone, f"{len(was)} to {len(here)}, {ms} ms | {r}")
        r, ms, _ = run(S, {"do": "sketch", "scene": [FLOW]}, g); was = truth(tab); r, ms, _ = run(S, {"do": "drag", "act": "undo", "mine": True}, g); check("straight after drawing", r is None and len(was) - len(truth(tab)) == 24, f"{ms} ms | {r}"); check("and the clipboard is his, still", on_it() == before, repr(held.text()[:90]))
        S.halt = False; threading.Timer(.9, S.stop).start(); r, ms, _ = run(S, {"do": "sketch", "scene": [FLOW]}, g); check("stop stops it", "stop" in str(r) and ms < 2500, f"{ms} ms | {r}"); check("and the clipboard is his", on_it() == before, repr(held.text()[:90]))
    finally:
        lc.stop()


def sliders():
    """Sliders that jump to where they are pressed and cannot be set, with only the track or only the handle to be seen. How near do they come?"""
    import strokes; from types import SimpleNamespace as N; from pc import Trouble
    def slid(size, start, goal, way, track=0, up=False):
        """track: how long the way of the handle is; 0: size is the track itself."""
        at, kept = [start], (strokes.Aim, strokes.time, strokes.u, strokes.pages)
        def rect():
            if not track: return N(left=0, top=0, right=size[0], bottom=size[1])
            x, y = (0, -at[0] / 100 * track) if up else (at[0] / 100 * track, 0); return N(left=x - size[0] / 2, right=x + size[0] / 2, top=y - size[1] / 2, bottom=y + size[1] / 2)
        def stroke(points, ms, **_):
            (ax, ay), (bx, by) = points; long = size[1] if up else size[0]
            at[0] = round(100 * max(0, min(1, at[0] / 100 + (ay - by if up else bx - ax) / track if track else 1 - by / long if up else bx / long)))
        class Range:
            CurrentMinimum, CurrentMaximum, CurrentSmallChange, CurrentValue = 0, 100, 1, property(lambda _: at[0])
            def QueryInterface(self, _): return self
            def SetValue(self, v): raise strokes.comtypes.COMError(0, "", None)
        class El: CurrentBoundingRectangle, CurrentOrientation = property(lambda _: rect()), way; GetCurrentPattern = lambda *_: Range()
        s = N(background=lambda w: 0, find=lambda w, n: (0, dict(el=El())), pen=lambda w: N(stroke=stroke), asked=lambda *a: 0); clock = iter(range(10 ** 9))
        strokes.Aim, strokes.time, strokes.u, strokes.pages = lambda *a: N(slow=0), N(sleep=lambda x: None, perf_counter=lambda: next(clock)), N(GetDpiForWindow=lambda h: 96), N(U=N(IUIAutomationRangeValuePattern=None))
        try: strokes.Strokes.slide(s, N(at=dict(window_id=1), point=lambda r: ((rect().left + rect().right) / 2, (rect().top + rect().bottom) / 2)), "Volume", goal); return ""
        except Trouble as e: return str(e)
        finally: strokes.Aim, strokes.time, strokes.u, strokes.pages = kept
    pairs = [(a, b) for a in (0, 20, 50, 100) for b in (30, 40, 75, 90)]
    for size in ((50, 4), (50, 8), (200, 8)):
        got = [slid(size, a, b, 1) for a, b in pairs], [slid(size[::-1], a, b, 2, up=True) for a, b in pairs]; check(f"a slider whose track is {size[0]} long, and one that goes up", not any(got[0] + got[1]), got)
    for size in ((16, 17), (6, 20), (12, 40)): got = [slid(size, a, b, 1, 200) for a, b in pairs]; check(f"only its handle, {size[0]} wide and {size[1]} high", not any(got), got)
    got = [slid((16, 17), a, b, 1, 200, True) for a, b in pairs]; check("a handle that goes up, and the page does not say so", not any(got), got)


def longlist():
    """A row dragged to one that was far out of sight. When the page does nothing with it, nobody says that it is there."""
    import strokes; from types import SimpleNamespace as N
    # Stop just after the list scrolled: the page has moved but Windows still says it is at the top.
    top, s = [0], object.__new__(strokes.Strokes)
    scroll = N(CurrentHorizontalScrollPercent=-1, CurrentVerticalScrollPercent=0, SetScrollPercent=lambda x, y: top.__setitem__(0, y))
    box = N(CachedControlType=50008, GetCachedPropertyValue=lambda p: p == 30058, GetCurrentPattern=lambda p: N(QueryInterface=lambda i: scroll))
    s.fetch = lambda r: setattr(scroll, "CurrentVerticalScrollPercent", top[0])
    saved, strokes.pages.client = strokes.pages.client, lambda: N(CreateCacheRequest=lambda: N(AddProperty=lambda p: None), RawViewWalker=N(GetParentElementBuildCache=lambda up, ask: None if up is box else box))
    try: rolled = s.rolled(N(doc=1), dict(el=2)); top[0] = 60; rolled.back()
    finally: strokes.pages.client = saved
    check("stop before the list has told Windows that it scrolled: back to the top", top[0] == 0, top)
    def busy(_): raise strokes.comtypes.COMError(0, "", None)
    s.fetch = busy
    top[0] = scroll.CurrentVerticalScrollPercent = 40
    rolled.back()
    check("stop when refresh is busy still restores a responsive list", top[0] == 0, top)
    row = dict(id=1, role="ListItem", label="Film", value="", at=(0, 0, 100, 38))
    target = dict(row, id=2, label="Edit", at=(0, 120, 100, 158))
    s, page = object.__new__(strokes.Strokes), N(body=[row, target])
    s.rolled = lambda *a: lambda: (0, 0)
    look = s.landed(N(steady=lambda: page), row, target, "after", "down", N(before=None, slow=0))
    page.body = [dict(row, at=(120, 120, 220, 158)), target]
    check("after a card, but it landed beside it in another column: he is told", "did not land" in str(look(1)))

    def arrival(what, after, accepted, paint, got):
        page.body = [row, target]
        aim = N(before=0, slow=0, goal=(50, 139), look=lambda at: int(paint), differ=lambda a, b: a != b)
        check_drop = s.landed(N(steady=lambda: page), row, target, None, "down", aim)
        page.body = after
        result = check_drop(got)
        check(what, (result is None) == accepted, result)

    away = dict(target, at=(200, 120, 300, 158))
    over = dict(row, at=target["at"])
    for what, after, accepted, paint, got in (
        ("the target moved away without the card", [row, away], False, False, 1),
        ("a hover glow without a move", [row, target], False, True, None),
        ("a badge changed but the card did not arrive", [row, dict(target, value="Updated")], False, False, 1),
        ("the card moved to the old spot and the target vanished", [over], False, False, 1),
        ("the source and target both disappeared during the drop", [], False, False, 1),
        ("a copy landed at the old spot after the target moved", [row, away, dict(over, id=3)], False, False, 1),
        ("a copy landed on the moving target", [row, away, dict(row, id=3, at=away["at"])], True, False, 1),
        ("the card followed the moving target", [dict(row, at=away["at"]), away], True, False, 1),
        ("an unchanged card and target", [row, target], False, False, None),
        ("a target which refused the drop", [row, target], False, True, False),
        ("the card stopped at the old spot when the target slid sideways", [over, away], False, False, 1),
        ("a refused drop while the card is still hovering over the target", [over, target], False, False, False),
        ("the source vanished without a receipt from the destination", [target], False, False, None),
        ("a disappearing source and a highlight are not a receipt", [target], False, True, None),
        ("the destination kept the item and removed it from the list", [target], True, False, 1),
        ("a different card went into the destination", [dict(row, label="Music", at=target["at"]), target], False, False, None),
    ):
        arrival(what, after, accepted, paint, got)

    # A board: a heading, its cards below it. He names the heading, and the page puts the card at the end of that column.
    head = lambda key, label, x, y=0: dict(id=key, role="Text", label=label, value="", at=(x, y, x + 100, y + 20)); card = lambda key, label, x, y: dict(row, id=key, label=label, at=(x, y, x + 100, y + 38))
    board = [head(8, "To do", 0), head(9, "Doing", 200), card(3, "Cut", 200, 40), card(4, "Song", 200, 80)]
    for what, after, accepted in (
        ("dropped on the heading of a column, it stands at its end", [*board, card(1, "Film", 200, 120)], True),
        ("it went into the column beside it", [*board, card(1, "Film", 400, 40)], False),
        ("it slid down in its own column", [*board, card(1, "Film", 0, 120)], False),
        ("it stands under another heading further down", [*board, head(7, "Done", 200, 160), card(1, "Film", 200, 200)], False),
        ("the heading came to where the card had been, and the card slid", [head(9, "Doing", 0), card(1, "Film", 0, 120)], False),
    ):
        mine = card(1, "Film", 0, 40); page.body = [*board, mine]
        check_drop = s.landed(N(steady=lambda: page), mine, board[1], None, "across", N(before=None, slow=0)); page.body = after
        check(what, (check_drop(1) is None) == accepted)
    link = dict(row, role="Hyperlink", label="Notes", value="https://notes.invalid/")
    for what, got, paint, accepted in (("a link that a shelf took: the shelf looks different", 1, True, True), ("nobody took the link, whatever glows there", None, True, False), ("taken, and nothing to be seen of it", 1, False, False)):
        page.body = [link, target]; check_drop = s.landed(N(steady=lambda: page), link, target, None, "down", N(before=0, slow=0, goal=(50, 139), look=lambda at: int(paint), differ=lambda a, b: a != b)); check(what, (check_drop(got) is None) == accepted)
    # what it showed on the way still stands for a moment after the button went up. Only what stays is where it went
    right, wrong = [dict(row, id=2, label="Edit", at=(0, 0, 100, 38)), dict(row, at=(0, 40, 100, 78)), dict(row, id=5, label="Last", at=(0, 80, 100, 118))], [dict(row, id=2, label="Edit", at=(0, 0, 100, 38)), dict(row, id=5, label="Last", at=(0, 40, 100, 78)), dict(row, at=(0, 80, 100, 118))]
    page.body = [row, target]; check_drop = s.landed(N(steady=lambda: page), row, target, "after", "down", N(before=None, slow=0))
    check("right for a moment and then somewhere else: he is told where", "now after 'Last'" in str((setattr(s, "fetch", lambda r: None), threading.Timer(.1, lambda: setattr(page, "body", wrong)).start(), setattr(page, "body", right), check_drop(1))[-1]))

    for what, order, accepted in (
        ("one remounted target with the card after it", [(5, "Edit"), (1, "Film")], True),
        ("two new namesakes at the target", [(5, "Edit"), (1, "Film"), (6, "Edit")], False),
        ("two namesakes, one with the old number", [(2, "Edit"), (1, "Film"), (6, "Edit")], False),
        ("two new cards with the same name on the list", [(2, "Edit"), (5, "Film"), (6, "Film")], False),
    ):
        page.body = [row, target]
        check_drop = s.landed(N(steady=lambda: page), row, target, "after", "down", N(before=None, slow=0))
        page.body = [dict(row, label=label, id=key, at=(0, i*40, 100, i*40+38)) for i, (key, label) in enumerate(order)]
        result = check_drop(1)
        check(what, (result is None) == accepted, result)

    def dropped(edge, got, moves, gone=False, cost=.02, into=False):
        """A list of 100 rows of which 15 are to be seen. moves: the page does it. gone: the list has no rows but those in sight, so the first cannot be brought back. into: it goes into the other one, and out of the list."""
        names, top = [f"Task {i}" for i in range(100)], [0]
        def steady():
            time.sleep(cost); return N(body=[dict(id=int(n[5:]), role="ListItem", label=n, value="", at=(0, 40 * k - top[0], 400, 40 * k - top[0] + 38)) for k, n in enumerate(names) if 0 <= 40 * k - top[0] < 600])
        def fetch(r):
            if gone and r["label"] == "Task 3": raise strokes.comtypes.COMError(0, "", None)
            if r["label"] not in names: raise strokes.comtypes.COMError(0, "", None)
            y = 40 * names.index(r["label"]); top[0] = min(top[0], y) if y < top[0] else max(top[0], y - 560)
        s = object.__new__(strokes.Strokes); s.rolled, s.fetch = lambda w, r: lambda: (0, top[0]), fetch
        row, target = next(r for r in steady().body if r["label"] == "Task 3"), dict(id=60, role="ListItem", label="Task 60", value="", at=(0, 2400, 400, 2438))
        look = s.landed(N(steady=steady), row, target, edge, "down", N(before=None, slow=0, goal=(0, 0)), True); fetch(target)
        if moves: names.remove("Task 3"); names.insert(names.index("Task 60") + (edge == "after"), "Task 3")
        if into: names.remove("Task 3")
        return look(got)
    for cost in (.02, .12):
        for edge in ("before", "after", None):
            r = dropped(edge, 1, True, cost=cost); check(f"to a row far away, {edge or 'onto it'}, and it is there", r is None, r)
            for got, want in ((None, "nothing on the page moved"), (False, "does not take it"), (1, "nothing on the page changed")): r = dropped(edge, got, False, cost=cost); check(f"  the page does nothing with it ({got}): he is told", want in str(r), r)
    r = dropped("before", 1, False, True); check("  and when it cannot be seen any more, that is what he hears", "do not see it" in str(r), r)
    r = dropped(None, 1, False, into=True); check("  onto a folder far away that took it: it is in no list any more, and that is right", r is None, r)
    r = dropped(None, False, False, True); check("  a place that refused it has not got it", "does not take it" in str(r), r)


def farhand(lifts=False, stop=False):
    """A card at (100, 100), to be dragged to one that is far out of sight, on a screen at 200%. lifts: it comes along. stop: he says stop once it is held. Gives the moves, where it was let go, and what he is told."""
    import strokes; from types import SimpleNamespace as N; from pc import Trouble
    s, moves, ends, kept, jumps = object.__new__(strokes.Strokes), [], [], (strokes.picture, strokes.stretch, strokes.carry.Trip, strokes.native.zoom), iter(range(10 ** 6))
    class P(strokes.Pen):
        def spot(self, x, y): return round(x), round(y)
        def send(self, messages, hold=()): [(ends if m[0] == 0x202 else moves).append(m[2]) for m in messages if m[0] in (0x200, 0x202)]
    class Moving: CurrentName, CurrentBoundingRectangle = "Card", N(left=60, top=80, right=140, bottom=120); CurrentIsOffscreen = property(lambda _: next(jumps) + 1)         # it lies elsewhere each time: bringing one into view moves the other away
    held = []
    def going():
        if stop and moves[-1][1] > 110: held.append(time.perf_counter())
        if held and time.perf_counter() - held[0] > .4: raise Trouble("you said stop")
    def picture(hwnd): im = strokes.np.zeros((600, 800, 3), strokes.np.uint8); im[80:120, 60:140] = 0 if lifts and moves and moves[-1][1] > 110 else 200; return im, (0, 0)
    card, far = dict(label="Card", role="Button", web=True, at=(60, 80, 140, 120), el=Moving()), dict(label="Later", role="Button", web=True, at=(60, 2080, 140, 2120), el=N(CurrentIsOffscreen=True, GetCurrentPattern=lambda _: None))
    s.host, s.halt, s.going, s.pen = N(said=""), False, going, lambda w: P(0, going=going); s.meant = s.asked = lambda *a: None; s.held = lambda *a: ""
    s.find = lambda w, v: ((100, 100), card) if v == "Card" else ((100, 500), far); s.apart = lambda *a: ((100, 100), (100, 2100), far); s.rolled = lambda w, r: type("R", (), dict(__call__=lambda _: (0, 0), back=staticmethod(lambda: None)))(); s.landed = lambda *a: lambda got: None
    page = N(tap=1, at=dict(window_id=0), url="https://mail.test/", rows={}, body=[card], doc=N(CurrentBoundingRectangle=N(left=0, top=0, right=800, bottom=600)), point=lambda r: (100, 100))
    strokes.picture, strokes.stretch, strokes.native.zoom = picture, lambda h: 1, lambda h: 2; strokes.carry.Trip = lambda *a, **k: N(set=lambda: None, end=lambda: None, on=lambda: False, lost=lambda: False, began=False)
    try: s.drag({"from": "Card", "to": "Later"}, page); why = ""
    except Trouble as e: why = str(e)
    finally: strokes.picture, strokes.stretch, strokes.carry.Trip, strokes.native.zoom = kept
    return moves, ends, why


def farhands():
    """What the hand does on the way to something far out of sight."""
    import strokes; from pc import Trouble
    kept = strokes.picture, strokes.stretch; strokes.picture, strokes.stretch = lambda h: (strokes.np.zeros((600, 800, 3), strokes.np.uint8), (0, 0)), lambda h: 1
    def late(at, lift=None):
        aim = strokes.Aim(0, (100, 100), lambda: (100, 500), (0, 4), lift); aim.first = aim.there = time.perf_counter() - 7
        try: return aim(at)
        except Trouble as e: return str(e)
    try: r = late((100, 390)), late((100, 500)), late((100, 504)), late((100, 128), lambda: False)
    finally: strokes.picture, strokes.stretch = kept
    check("a PC that is far too busy: nothing is let go on the way, over something else", "put it back" in str(r[0]) and "put it back" in str(r[3]), r); check("  but where it was to go it is", r[1:3] == (None, None), r)
    moves, ends, why = farhand(); check("at 200% the first pull is as long for the page as at 100%", max(y for x, y in moves[:60] if x == 100) == 128, moves[:60])
    x, y = ends[0]; check("something that cannot be dragged is not clicked by that: it is let go beside it", len(ends) == 1 and not (54 <= x <= 146 and 74 <= y <= 126) and "nothing on the page moved" in why, (ends, why))
    moves, ends, why = farhand(stop=True); x, y = ends[0]; check("  nor when he says stop meanwhile", len(ends) == 1 and not (54 <= x <= 146 and 74 <= y <= 126) and "stop" in why, (ends, why))
    moves, ends, why = farhand(lifts=True, stop=True); check("  what did come along goes back to where it was", ends == [(100, 100)] and "stop" in why, (ends, why))


def escapes():
    """The app's own carrying is given up with one escape. A second one is for an app that missed it, not for one that hangs: there all of them would arrive later."""
    import strokes; carry = strokes.carry; from types import SimpleNamespace as N
    def given(hangs=0, misses=0):
        """hangs: so many seconds it answers nobody. misses: so many escapes it does not hear. Gives how many the page itself gets to hear in the end, and whether the carrying is over."""
        now, waits, page, on, missed = [0.0], [], [], [True], [misses]
        def work():
            while waits and now[0] >= hangs:
                waits.pop(0)
                if missed[0]: missed[0] -= 1
                elif on[0]: on[0] = False
                else: page.append(27)
        def pump(until, wait):
            end = now[0] + wait
            while not until():
                if now[0] > end: return False
                now[0] += .05; work()
            return True
        t, kept = object.__new__(carry.Trip), (carry.u, carry.carried); t.hwnd, t.came, t.follow, t.pump = 5, 0, lambda: None, pump
        carry.u, carry.carried = N(PostMessageW=lambda h, m, a, b: waits.append(a) if m == 0x100 else None, SendMessageTimeoutW=lambda *a: int(now[0] >= hangs)), lambda h: on[0]
        try: t.release()
        finally: carry.u, carry.carried = kept
        now[0] += 99; work(); return len(page), on[0]
    for what, r in (("an app that listens", given()), ("one that hangs for four seconds", given(4)), ("one that hangs for longer than anybody waits", given(60)), ("one that misses the first", given(0, 1)), ("one that hangs and then misses it", given(2, 1))): check(f"giving up a carrying, {what}: the page hears no escape", r == (0, False), r)


def hover_checks():
    """A move can become stale while the pointer settles over the source."""
    from types import SimpleNamespace as N
    from unittest.mock import patch
    import pilot, strokes

    home, start, end = (50, 60), (100, 100), (300, 200)
    for path in ("browser", "borrowed mouse"):
        for change in (None, pilot.BoardChanged, pilot.Halt):
            events, board, caught = [], N(changed=None), None
            def settle(seconds):
                if events == ["hover"]:
                    events.append("settled")
                    board.changed = change
            def before_down():
                events.append("check")
                if board.changed:
                    raise board.changed()
            class Pen(strokes.Pen):
                def spot(self, x, y): return round(x), round(y)
                def send(self, messages, hold=()):
                    for code, keys, at in messages:
                        if code == 0x200 and not keys and at == start:
                            events.append("hover")
                        elif code in (0x201, 0x202):
                            events.append("down" if code == 0x201 else "up")
            class Mouse:
                at = home
                def where(self): return self.at
                def move(self, x, y):
                    self.at = x, y
                    if self.at == start: events.append("hover")
                def wait(self, seconds): settle(seconds)
                def button(self, name, down): events.append("down" if down else "up")
            mouse = Mouse()
            hand = Pen(0) if path == "browser" else strokes.Real(mouse)
            with patch.object(strokes.pages, "fox", return_value=False), \
                 patch.object(strokes, "u", N(MapVirtualKeyW=lambda *a: 0)), \
                 patch.object(strokes, "time", N(sleep=settle, perf_counter=time.perf_counter)):
                try:
                    hand.stroke([start, end], ms=32, before_down=before_down)
                except (pilot.BoardChanged, pilot.Halt) as e:
                    caught = type(e)
            expected = ["hover", "settled", "check"] + ([] if change else ["down", "up"])
            case = change.__name__ if change else "unchanged"
            check(f"{path}, {case} during hover", events == expected and caught is change and mouse.at == home, events)

    # A hand on the mouse during validation owns it even when Stop wins.
    for stop in (False, True):
        mouse, events = Mouse(), []
        def took_over():
            mouse.move(720, 440)
            if stop:
                raise pilot.Halt()
        try:
            strokes.Real(mouse).stroke([start, end], ms=32, before_down=took_over)
        except (pilot.Halt, strokes.Trouble) as e:
            check(f"give the pointer back, Stop={stop}", isinstance(e, pilot.Halt if stop else strokes.Trouble)
                  and mouse.at == (720, 440) and events == ["hover", "settled"], events)
        else:
            check("must not press after a takeover", False)


def painted():
    """A name that a program only paints is not double-clicked, for nobody knows what that opens. A scene in Godot's own list is."""
    from types import SimpleNamespace as Fake
    from unittest.mock import patch
    import native, pc, sent, strokes
    real = [(m, n, getattr(m, n)) for m, n in ((native, "kind"), (sent, "veiled"), (strokes, "picture"))]
    import injection_test as rig                # puts made-up answers in their place, and the desktop part after this one looks at real windows
    for m, n, was in real: setattr(m, n, was)
    for app in ("Godot_v4.8-stable_win64.exe", "example.exe"):
        for role in ("Text", "Button"):
            for text in ("main.tscn", "old level.scn", "x.exe", "Installer.msi", "task.py", "tool.lnk", "tscn", "Run x.tscn.exe", "Delete", "Delete x.tscn", "Buy", "project.godot"):
                row = dict(seen=True, web=True, el=None, role=role, label=text, plain=False, look=0, box=(0, 40, 200, 70), read=1, guess="")
                window = rig.Native(row, app=app, title="Project", url=""); window.look = window.read
                planner = rig.TerpPilot(None, None, None); planner.order = planner.goal = planner.spoken = "Open the main scene"; planner.window = window
                hand, cards = object.__new__(strokes.Strokes), []
                hand.host, hand.careful = Fake(terppilot=planner, approve=lambda what, *a: cards.append(what) or False), None
                hand.pen, hand.unchanged = lambda window: Fake(press=lambda *a, **k: window.did.append(text)), lambda *a: lambda: False
                with patch.object(strokes, "kind", lambda hwnd: "Engine"), patch.object(strokes, "popups", lambda hwnd: []), patch.object(strokes.knobs, "under", lambda hwnd, *p: hwnd):
                    try: hand.poke(window, "double", 1, {}); why = ""
                    except pc.Trouble as e: why = str(e)
                want = 2 if app.startswith("Godot") and text in ("main.tscn", "old level.scn") else 0
                check(f"{app[:7]}, painted as {role}: {text!r} gets {want} presses", len(window.did) == want, (window.did, cards, why))


def once():
    """The brain double-clicks a button that asks: his yes was for one press. A page counts two presses as two payments."""
    from types import SimpleNamespace as Fake
    from unittest.mock import patch
    import strokes
    for text, asks, want, said in (("Pay $240.00", True, 1, "pay the 240 dollars"), ("Delete account", True, 1, "close my account"), ("Alpha", False, 2, "open Alpha"), ("Sell", True, 2, "double click Sell")):
        row = dict(web=True, el=None, role="Button", label=text, box=(0, 40, 200, 70))
        for page in (False, True):
            window = Fake(at=dict(window_id=1), app="example.exe", title="Club", rows={1: row}, body=[row], **(dict(tap=1) if page else {})); window.read = lambda window=window: window
            presses, hand = [], object.__new__(strokes.Strokes)
            hand.host, hand.careful = Fake(terppilot=Fake(card=None), said=said), None
            hand.meant, hand.ask, hand.background = lambda *a: f"Press {text}" if asks else None, lambda *a: True, lambda *a: None
            hand.aim = lambda *a, **k: ((100, 50), row, window.at["window_id"]); hand.under = lambda *a: [row]
            hand.pen, hand.unchanged = lambda w_: Fake(press=lambda x, y, which="left", n=1, after=0: presses.extend([which] * n)), lambda *a: lambda: False
            with patch.object(strokes, "kind", lambda hwnd: "Engine"), patch.object(strokes.pages, "tabs", lambda hwnd: []):
                hand.poke(window, "double", 1, {})
            check(f"double click on {text!r} {'on a page' if page else 'in a program'}: {want} press{'es' * (want > 1)}", len(presses) == want, presses)


def rules():
    """What needs no window: his own mouse, faked; what is said; and the layout."""
    import numpy as np
    import strokes
    from pc import Trouble
    hover_checks()

    def seen(big, *spots):              # rows and columns of a page that look different now: did something happen there?
        now, old = (np.full((400, 600, 3), 255, np.uint8) for _ in "ab"); Page = type("Page", (), dict(at=dict(window_id=1), url="", tap=1, steady=lambda self: type("S", (), dict(body=[]))))
        for y, x in spots: now[y, x] = 0
        kept, pictures = (strokes.picture, strokes.native.zoom, strokes.stretch), iter([(old, (0, 0))])
        strokes.picture, strokes.native.zoom, strokes.stretch = (lambda hwnd: next(pictures, (now, (0, 0)))), (lambda hwnd: big), (lambda hwnd: 1)
        try: return not strokes.Strokes.unchanged(None, Page())()
        finally: strokes.picture, strokes.native.zoom, strokes.stretch = kept
    for big in (1, 1.5):
        check(f"scaling {big:.0%}: a line of one point, 80 long, is seen on every row", all(seen(big, (y, slice(8, 88))) for y in range(100, 112)))
        check(f"scaling {big:.0%}: and one that goes down, or slanting", seen(big, (slice(30, 240), 101)) and seen(big, (np.arange(50, 110), np.arange(201, 261))))
        check(f"scaling {big:.0%}: the cursor that blinks, a digit of a clock and dots here and there are no line", not any(seen(big, *s) for s in ([(slice(50, 50 + int(40 * big)), slice(70, 72))], [(slice(50, 62), 71), (50, slice(71, 78)), (61, slice(71, 78))], [(y, 7 * y) for y in range(3, 80, 9)])))

    # two looks compared the quick way: the same pixels as the plain sum says, however the pictures lie in memory
    from PIL import Image, ImageFilter
    dice, wrong = np.random.default_rng(3), []
    plain = lambda a, b, least: np.abs(a.astype(np.int16) - b).max(2) > least
    for n in range(400):
        high, wide = dice.integers(1, 40, 2); first = np.frombuffer((dice.integers(0, 256, (high * wide, 4), np.uint8) & ((255, 255, 255, 0) if n % 2 else (255,) * 4)).astype(np.uint8).tobytes(), np.uint8).reshape(high, wide, 4)
        near = np.clip(first.astype(int) + dice.integers(-70, 71, first.shape) * (dice.random(first.shape) < .3), 0, 255).astype(np.uint8); near[..., 3] = 255 - first[..., 3] if n % 3 else dice.integers(0, 256, near.shape[:2])
        cut = (slice(int(dice.integers(0, high)), None), slice(int(dice.integers(0, wide)), None), slice(1, 4) if n % 5 == 4 else slice(3))
        a, b = first[cut], near[cut]; a = a.copy() if n % 7 == 6 else a; least = int(dice.choice([0, 3, 24, 60, 254, 255]))
        if not np.array_equal(strokes.changed(a, b, least), plain(a, b, least)): wrong.append((n, a.shape, least))
    check("two looks: the same pixels differ as in the plain sum", not wrong, wrong[:3])
    page = strokes.Page((0, 0, 30, 20)); page.over = []; ink = np.zeros((20, 30, 4), np.uint8); ink[9, 14, 3] = ink[0, 0, 3] = 200
    old, now = np.zeros((20, 30, 4), np.uint8)[..., :3], np.full((20, 30, 4), 90, np.uint8)[..., :3]
    left = int((np.asarray(Image.fromarray(ink[..., 3].copy()).filter(ImageFilter.MaxFilter(9))) == 0).sum())
    check("what my ink covers, and four pixels round it, does not count", strokes.Strokes.other(now, old, page, but=ink[..., 3]) == left == 600 - 81 - 25, left)
    check("ink without a side, and looks of two sizes", strokes.Strokes.other(now, old, page, but=ink[:0, :, 3]) == 600 and strokes.Strokes.other(now[1:], old, page) == 1e9)

    class Fake:
        def __init__(self, grab=None): self.at, self.did, self.n, self.grab = (50, 60), [], 0, grab
        def where(self): return self.at
        def move(self, x, y): self.n += 1; self.at = (x, y); self.did.append(("move", x, y))
        def button(self, name, down): self.did.append((name, down))
        def wait(self, s):
            if self.grab and self.n == self.grab: self.at = (900, 900)
    f = Fake(); strokes.Real(f).stroke([(100, 100), (300, 200)]); check("his mouse, borrowed: pressed once, let go once, put back", f.did.count(("left", True)) == 1 and f.did[-2:] == [("left", False), ("move", 50, 60)] and ("move", 300, 200) in f.did)
    f, why = Fake(20), ""
    try: strokes.Real(f).stroke([(100, 100), (300, 200)])
    except Trouble as e: why = str(e)
    check("he moves it: let go at once and left where he has it", why and f.did[-1] == ("left", False) and f.at == (900, 900) and f.n == 20, why)
    f = Fake(1); why = ""
    try: strokes.Real(f).stroke([(100, 100), (300, 200)])
    except Trouble as e: why = str(e)
    check("he moves it before the press: nothing is pressed", why and ("left", True) not in f.did)
    f = Fake(); why = ""
    def stop(): raise Trouble("you said stop")
    try: strokes.Real(f).stroke([(100, 100), (300, 200)], going=stop)
    except Trouble as e: why = str(e)
    check("stop: let go and put back", f.did[-2:] == [("left", False), ("move", 50, 60)] and why)
    from types import SimpleNamespace as N
    def hand(top, opens, points):
        """His mouse in window 7, where window `top` lies over the place, and `opens` once 7 was told to come to the front: how often it was used, what came up, and why not."""
        s, sent, up, over = object.__new__(strokes.Strokes), [], [], [top]; real, win, free = strokes.Real, strokes.u, strokes.gaming.keys_free
        s.host = N(said="use my mouse", desktop=N(front_of=lambda x: (up.append(x["window_id"]), over.__setitem__(0, opens))))
        s.halt, s.meant, s.held, s.find, s.rect = False, lambda *a: None, lambda *a: "", lambda w, p: (tuple(p), None), lambda w: N(left=0, top=0, right=500, bottom=500)
        strokes.Real, strokes.gaming.keys_free = lambda **kw: N(stroke=lambda *a: sent.append(a)), lambda: None
        strokes.u = N(WindowFromPoint=lambda p: over[0] if p.x < 500 else 99, GetAncestor=lambda h, n: h)
        try: s.drag(dict(points=points, real=True), N(at=dict(pid=1, window_id=7), app="paper.exe")); why = ""
        except Trouble as e: why = str(e)
        finally: strokes.Real, strokes.u, strokes.gaming.keys_free = real, win, free
        return len(sent), up, why
    two = [(100, 100), (200, 200)]; r = hand(5, 7, two); check("his mouse, and the window lies behind another: it comes to the front first", r == (1, [7], ""), r)
    r = hand(5, 5, two); check("still covered: his mouse is left alone", r[0] == 0 and "another window" in r[2], r)
    r = hand(7, 7, two), hand(7, 7, [(100, 100), (900, 100)]); check("in front, also with an end outside of the window: at once", r == ((1, [], ""),) * 2, r)
    def looked_at(do, trace):
        """What do gives while the picture of the window has a trace on the way from (100, 100) to (200, 200), one far from it, or none."""
        was, now = strokes.picture, np.zeros((500, 600, 3), np.uint8); now[dict(way=slice(140, 150), far=slice(450, 460)).get(trace, slice(0, 0)), 150:170] = 255
        strokes.picture = lambda h: (now, (0, 0))
        try: return do()
        finally: strokes.picture = was
    def differs(changes=True):
        def same(): same.now = strokes.picture(0)[0]; return not changes
        same.look = np.zeros((500, 600, 3), np.uint8); return same
    def dragged(changes):
        s = object.__new__(strokes.Strokes); s.host, s.halt = N(said=""), False
        s.meant, s.held, s.find, s.rect = lambda *a: None, lambda *a: "", lambda w, p: (tuple(p), None), lambda w: N(left=0, top=0, right=500, bottom=500)
        s.unchanged = lambda window: differs(changes)
        try: return s.drag({"points": two}, N(at=dict(pid=1, window_id=0), app="mixer.exe", hands=N(call=lambda *a, **k: dict(ok=True))))
        except Trouble as e: return str(e)
    def stopped(asked=None, start=None, body=(), onto=False, lost=False, slow=0):
        """A page that follows the pointer by itself. He says stop while the card is held at (400, 300), where it is to go. start: what he is asked when a press where it began is one.
        onto: to a control, not a place. lost: the browser breaks it off by itself, and nobody says stop. slow: so many seconds the page is behind. Gives where it was let go each time, how long after it was brought there, and whether the list was put back."""
        s, ends, rolled = object.__new__(strokes.Strokes), [], []; was = strokes.picture, strokes.stretch, strokes.carry.Trip
        class P(strokes.Pen):
            def spot(self, x, y): return round(x), round(y)
            def send(self, messages, hold=()):
                for m in messages: self.last = time.perf_counter() if m[0] == 0x200 else self.last; ends.append((m[2], time.perf_counter() - self.last)) if m[0] == 0x202 else None; self.at = m[2]
        def going():
            if lost: return
            if p.at == (400, 300) and (since := p.__dict__.setdefault("since", time.perf_counter())) and time.perf_counter() - since > .03 + slow: raise Trouble("you said stop")
        p = P(0, going=going); p.last = 0; back = lambda: rolled.append(1); two = [(100, 100), (400, 300)]
        rows = [dict(label=x, role="Button", web=True, at=at, el=N(CurrentName=x, CurrentIsOffscreen=False, CurrentBoundingRectangle=N(left=at[0], top=at[1], right=at[2], bottom=at[3]))) for x, at in (("Card", (60, 80, 140, 120)), ("Bin", (350, 270, 450, 330)))]
        s.host, s.halt, s.going, s.pen = N(said=""), False, going, lambda w: p; s.asked, s.held = lambda *a: asked and (asked, ""), lambda *a: ""; s.meant = lambda w, a, b: start if a == b else asked
        s.find = lambda w, v: (tuple(v), None) if not isinstance(v, int) else (two[v], rows[v]); s.unchanged = lambda w: lambda: False; s.rolled = lambda w, r: type("R", (), dict(__call__=lambda self: (0, 0), back=staticmethod(back)))(); s.landed = lambda *a: lambda got: None
        strokes.picture, strokes.stretch = lambda h: (strokes.np.zeros((600, 800, 3), strokes.np.uint8), (0, 0)), lambda h: 1
        strokes.carry.Trip = lambda *a, **k: N(set=lambda: None, end=lambda: None, on=lambda: False, lost=lambda: lost, began=False)
        page = N(tap=1, at=dict(window_id=0), url="https://cards.test/", rows={}, body=[r for r in rows] + [dict(at=b) for b in body], doc=N(CurrentBoundingRectangle=N(left=0, top=0, right=800, bottom=600)), point=lambda r: two[rows.index(r)])
        try: s.drag({"from": 0, "to": 1} if onto else {"points": two}, page); why = ""
        except Trouble as e: why = str(e)
        finally: strokes.picture, strokes.stretch, strokes.carry.Trip = was
        return [e[0] for e in ends], ends[-1][1], len(rolled), why
    for onto in (False, True):
        way = "onto a control" if onto else "to a place"; r = stopped(onto=onto); check(f"{way}, stop while it is held there: let go where it began", r[0] == [(100, 100)] and "stop" in r[3] and r[2] == onto, r)
        r = stopped("Drop that on Bin", onto=onto); check(f"{way}, and he had said yes to it: the same, and not in the bin", r[0] == [(100, 100)] and "stop" in r[3] and r[2] == onto, r)
        r = stopped("Drag Pay there", "Pay", onto=onto); (x, y), = r[0]; check(f"{way}, and a press where it began is one to ask about: let go beside it, where nothing lies", not (54 <= x <= 146 and 74 <= y <= 126) and math.dist((x, y), (100, 100)) < 60, r)
        r = stopped("Drag Pay there", "Pay", [(0, 0, 800, 600)], onto); check(f"{way}, and the page is full: let go outside of it", r[0] == [(-9, 100)], r)
        r = stopped("Drop that on Bin", onto=onto, lost=True); check(f"{way}, broken off by the browser: one yes is good for one try", len(r[0]) == 1, r)
    r = stopped(lost=True); check("without a yes it is tried again", len(r[0]) == 3, r); r = stopped("Drop that on Bin", slow=.3); check("a page that is behind gets the time to see that it has left the bin", r[0] == [(100, 100)] and r[1] > .5, r)
    r = looked_at(lambda: dragged(True), "way"); check("a normal window took the drag", r is None, r)
    for trace in ("far", ""): r = looked_at(lambda: dragged(True), trace); check(f"something painted was dragged, and what changed is {'elsewhere' if trace else 'nothing to be seen'}: neither done nor failed", str(r).startswith("I dragged it, but I can't see whether it landed.") and "Do not drag it again" in r, r)
    r = looked_at(lambda: dragged(False), ""); check("a normal window did nothing with it: it says so", "nothing in the window changed" in str(r), r)
    def screened(drag_answer=None, shots=True):
        """A driver like 0.85.0, which refuses a drag unless the window's latest read had a screenshot, and drops the frame when it moved."""
        box, state, calls, notes = [N(left=10, top=20, right=410, bottom=320)], {}, [], []
        def call(tool, **a):
            calls.append((tool, dict(a)))
            if tool == "get_window_state":
                state["latest"] = bool(a.get("include_screenshot"))
                if not a.get("include_screenshot"):
                    return dict(ok=True, text="", data={})
                if not shots:
                    return dict(ok=False, text="camera unavailable", data={})
                state["box"] = (box[0].left, box[0].top, box[0].right, box[0].bottom)
                return dict(ok=True, text="", data={"frame_scale": .5}, image="SECRET-PIXELS")
            if tool == "drag":
                if not state.get("latest") or state.get("box") != (box[0].left, box[0].top, box[0].right, box[0].bottom):
                    return dict(ok=False, text="No screenshot frame for window 0: its latest read had no screenshot and the window changed size since the last one (or it was never captured). Call get_window_state with the default screenshot and take x,y from that image.", data={}, ms=1)
                return drag_answer(a) if drag_answer else dict(ok=True, text="", data={}, ms=1)
            return dict(ok=True, text="", data={})
        s = object.__new__(strokes.Strokes); s.host, s.halt = N(said="", log=lambda *a, **k: notes.append(a), push=lambda *a, **k: notes.append(a)), False
        s.asked, s.meant, s.held = lambda *a: None, lambda *a: None, lambda *a: ""
        s.find, s.rect, s.unchanged = lambda w, p: (tuple(p), None), lambda w: box[0], lambda w: differs()
        w = N(at=dict(pid=1, window_id=0), app="mixer.exe", hands=N(call=call))
        def go():
            try: return looked_at(lambda: s.drag({"points": [(100, 100), (200, 200)]}, w), "way"), calls, notes, s, w
            except Trouble as e: return str(e), calls, notes, s, w
        return go, box
    go, box = screened(); r, calls, notes, s, w = go()
    check("a window drag takes a screenshot frame immediately before it", r is None and [c[0] for c in calls] == ["get_window_state", "drag"] and calls[0][1].get("include_screenshot") is True and calls[0][1].get("include_accessibility_tree") is False and calls[1][1]["from_x"] == 45 and calls[1][1]["to_x"] == 95, calls)
    check("  and its picture stays out of notes, window and state", not notes and "SECRET-PIXELS" not in repr((s.__dict__, w.__dict__)), (notes, s.__dict__))
    w.hands.call("get_window_state", pid=1, window_id=0, include_screenshot=False)
    r, calls, notes, s, w = go()
    check("  a read without a screenshot clears the frame; the next drag takes a fresh one", r is None and [c[0] for c in calls][-3:] == ["get_window_state", "get_window_state", "drag"] and calls[-3][1].get("include_screenshot") is False and calls[-2][1].get("include_screenshot") is True, calls)
    box[0] = N(left=20, top=20, right=410, bottom=320)
    r, calls, notes, s, w = go()
    check("  after the window moved, the next drag takes a fresh frame", r is None and [c[0] for c in calls][-2:] == ["get_window_state", "drag"], calls)
    real_closed = strokes.gaming.closed
    strokes.gaming.closed = lambda *a, **k: "it is private: he asked for Vault to be left alone"
    try: go, box = screened(); got, calls, notes, s, w = go()
    finally: strokes.gaming.closed = real_closed
    check("a private window takes no picture and refuses the drag truthfully", "Vault" in str(got) and not calls and "real mouse" not in str(got), (got, calls))
    go, box = screened(shots=False); got, calls, notes, s, w = go()
    check("a driver that cannot picture the window refuses before the drag, with its reason", "camera unavailable" in str(got) and [c[0] for c in calls] == ["get_window_state"] and "real mouse" not in str(got), (got, calls))
    go, box = screened(drag_answer=lambda a: dict(ok=False, text="No screenshot frame for window 0: call get_window_state with the default screenshot", data={}, ms=1)); got, calls, notes, s, w = go()
    check("a no-frame refusal quotes the driver, not a real mouse", "No screenshot frame for window 0" in str(got) and "real mouse" not in str(got), got)
    go, box = screened(drag_answer=lambda a: dict(ok=False, text="background drag is not deliverable to a WPF target", data={"code": "background_unavailable"}, ms=1)); got, calls, notes, s, w = go()
    check("only a driver that says background delivery is unavailable gets the real-mouse hint", "background drag is not deliverable" in str(got) and "real mouse" in str(got), got)
    def landing(before, after, step=None, trace="way"):
        state = {"rows": [dict(r) for r in before]}
        calls = []
        def call(tool, **a):
            calls.append((tool, dict(a)))
            if tool == "get_window_state": return dict(ok=True, text="", data={"frame_scale": 1}, image="X")
            if tool == "drag":
                state["rows"] = [dict(r) for r in after]
                return dict(ok=True, text="", data={})
            return dict(ok=True, text="", data={})
        w = N(at=dict(pid=1, window_id=0), app="mixer.exe", hands=N(call=call, life=0, session=""))
        def read():
            w.rows = {i: dict(r) for i, r in enumerate(state["rows"])}
            w.text = ""
            return w
        w.read = read
        read()
        s = object.__new__(strokes.Strokes); s.host, s.halt = N(said=""), False
        s.asked = s.meant = s.held = lambda *a: None
        s.find, s.rect, s.unchanged = lambda w, p: (tuple(p), None), lambda w: N(left=0, top=0, right=600, bottom=500), lambda w: differs()
        try:
            return looked_at(lambda: s.drag(step or {"points": [(140, 130), (400, 200)]}, w), trace), calls
        except Trouble as e:
            return str(e), calls
    card = dict(role="Pane", label="Card", automation_id="card", at=(100, 100, 180, 160))
    bin_ = dict(role="Pane", label="Bin", automation_id="bin", at=(360, 160, 480, 260))
    r, calls = landing([card, bin_], [dict(card, at=(360, 170, 440, 230)), bin_])
    check("a control that landed on the target is done", r is None, r)
    r, calls = landing([card, bin_], [dict(card, at=(89, 331, 169, 391)), bin_])
    check("a control that landed far from the target is told, not done", "did not land there" in str(r) and "129" in str(r), r)
    r, calls = landing([card, bin_], [dict(card, at=(360, 170, 440, 230)), bin_], {"points": [(130, 120), (400, 200)]})
    check("  and the grab point offset is allowed for", r is None, r)
    r, calls = landing([card, bin_], [card, bin_])
    check("a control that did not move at all is told, not done", "did not land there" in str(r), r)
    tray = dict(role="Pane", label="Tray", automation_id="tray", at=(0, 0, 600, 500))
    r, calls = landing([card, tray], [card, tray])
    check("a card put back at its start is not a drop just because both are inside the tray", "did not land" in str(r), r)
    r, calls = landing([tray, bin_], [tray, bin_])
    check("a painted thing inside one control is not judged by the control's own place", r is None, r)
    r, calls = landing([tray, bin_], [tray, bin_], trace="far")
    check("  and with no trace of it on its way nobody knows", "can't see whether it landed" in str(r), r)
    import pilot
    def asked_for(trace, *answers):
        """A whole request with a scripted brain, on a window that paints what is dragged. How it ends, how often it was dragged, and what the brain heard."""
        class Brain:
            long, name, short, slow, asking, dropped = 10 ** 9, "m", False, False, False, False
            def __init__(self): self.heard, self.left = [], list(answers)
            def ask(self, text, on_text=None, picture=None): self.heard.append(text); on_text("".join(json.dumps(x) + "\n" for x in (self.left.pop(0) if self.left else [dict(do="fail", say="No more.")]))); return {}
            def gone(self): return False
            def drop(self): return True
        w = N(at=dict(pid=1, window_id=0), app="mixer.exe", title="", rows={0: dict(tray, label=tray["label"])}, text="Tray", describe=lambda: "A window.", stir=lambda: None, tree=""); w.read = lambda: w; w.holds = lambda x: w.sees; w.sees = False; pulls = []
        def call(tool, **a):
            if tool == "drag": pulls.append(1); w.sees = trace == "shows"
            return dict(ok=True, text="", ms=1, image=None, data={"frame_scale": 1})
        w.hands = N(call=call); s = object.__new__(strokes.Strokes); L = pilot.TerpPilot(w.hands, Brain(), lambda *a: True)
        s.asked = s.meant = s.held = lambda *a: None; s.leaving = lambda w: None
        s.find, s.rect, s.unchanged = lambda w, p: (tuple(p), None), lambda w: N(left=0, top=0, right=600, bottom=500), lambda w: differs()
        s.host = L.host = N(said="", terppilot=L, addons=dict(strokes=s), owner=lambda do: s if do == "drag" else None, log=lambda *a, **k: None, push=lambda **k: None, noted=lambda *a: None, prompt=lambda *a, **k: "", goal="")
        L.reflex = lambda *a, **k: None
        return looked_at(lambda: L.run("Move the card into the bin", w, 6, N(describe=lambda w: "", current=lambda: w, seen={}, numbers={}, windows=lambda: []), []), trace if trace != "shows" else "far"), len(pulls), L.brain.heard
    pull, end = dict(do="drag", points=[[100, 100], [200, 200]]), dict(do="done", say="The card is in the bin.")
    ended, n, heard = asked_for("way", [pull, end]); check("seen to come along: done", ended["status"] == "done" and n == 1, (ended, n, heard[1:]))
    ended, n, heard = asked_for("far", [pull, end], [end], [end], [end]); check("not seen, and the brain only says it is done: he hears that nobody can see it", ended["status"] != "done" and "can't see whether it landed" in ended["say"] and "in the bin" not in ended["say"] and n == 1, (ended, n, heard[1:]))
    check("  and the brain was told before it could end", len(heard) > 1 and "can't see whether it landed" in heard[1] and "ask him" in heard[1], heard[1:])
    ended, n, heard = asked_for("far", [pull, end], [pull, end], [dict(do="ask", say="Did it land?")]); check("the brain drags it once more: that does not happen", n == 1 and ended["status"] == "ask" and "not dragged a second time" in heard[2], (ended, n, heard[1:]))
    ended, n, heard = asked_for("shows", [pull, end], [dict(end, expect=[dict(shows="1 card in the bin")])]); check("the brain looks, and the window says so: done", ended["status"] == "done" and n == 1, (ended, n, heard[1:]))
    zone = dict(role="Pane", label="Zone", automation_id="zone", at=(360, 160, 480, 260))
    r, calls = landing([card, zone], [zone])
    check("a control that disappeared without a delete target is not called done", "can no longer see" in str(r), r)
    r, calls = landing([card, bin_], [bin_])
    check("a control dropped on a Bin target may disappear", r is None, r)
    def bare(boxes):
        calls = []
        w = N(at=dict(window_id=0), rows={})
        s = object.__new__(strokes.Strokes); s.host, s.halt = N(said=""), False
        it = iter(boxes)
        was = strokes.knobs.rect, strokes.u.IsWindow
        strokes.knobs.rect = lambda h: next(it)
        strokes.u.IsWindow = lambda h: True
        try:
            return ("ok", s.landed_native(w, None, (140, 130), (400, 200), None, child=777), calls)
        except Trouble as e:
            return str(e), calls
        finally:
            strokes.knobs.rect, strokes.u.IsWindow = was
    r = bare([(100, 100, 180, 160), (360, 170, 440, 230)])
    check("a bare control that landed on the target is done", r == ("ok", True, []), r)
    r = bare([(100, 100, 180, 160), (89, 331, 169, 391)])
    check("a bare control that landed far away is told, not done", "did not land there" in str(r) and "129" in str(r), r)
    r = bare([(0, 0, 600, 500), (89, 331, 169, 391)])
    check("a painted thing inside one child window is not judged by that window's own place", r == ("ok", False, []), r)
    sent, posts = [], []
    was = strokes.u.ScreenToClient, strokes.u.SendMessageTimeoutW, strokes.u.PostMessageW, strokes.knobs.under
    strokes.knobs.under = lambda hwnd, x, y: 777
    strokes.u.ScreenToClient = lambda hwnd, at: (sent.append(("s2c", hwnd)), 1)[1]
    strokes.u.PostMessageW = lambda hwnd, msg, wp, lp: posts.append((msg, wp, lp)) or 1
    def fake_send(hwnd, msg, wp, lp, flags, timeout, out):
        x, y = c.c_short(lp & 0xFFFF).value, c.c_short((lp >> 16) & 0xFFFF).value
        sent.append(("msg", hwnd, msg, wp, x, y))
        return 0 if fail_at is not None and len([m for m in sent if m[0] == "msg"]) >= fail_at else 1
    fail_at = None
    strokes.u.SendMessageTimeoutW = fake_send
    try:
        s = object.__new__(strokes.Strokes); s.host, s.halt = N(said=""), False
        probe = []
        s.child_stroke(777, [(100, 100), (300, 200)], "left", lambda: probe.append(len([m for m in sent if m[0] == "msg"])))
        msgs = [m for m in sent if m[0] == "msg"]
        check("a normal-window drag sends press, 20 moves, the last once more, then lets go", [m[2] for m in msgs] == [0x200, 0x201] + [0x200] * 21 + [0x202], msgs)
        check("  the repeated last move is straight before the release", msgs[-2][2] == 0x200 and msgs[-1][2] == 0x202 and msgs[-2][4:] == (300, 200) and msgs[-1][4:] == (300, 200), msgs[-3:])
        check("  each message asks again where the control is now", len([c for c in sent if c[0] == "s2c"]) == len(msgs), sent[:5])
        check("  the way is looked at about halfway, before the release", probe == [12], probe)
        fail_at = 3
        posts.clear()
        sent.clear()
        try:
            s.child_stroke(777, [(100, 100), (300, 200)], "left")
            got = None
        except Trouble as e:
            got = str(e)
        check("  a window that stops answering is told, not hung on, and the button is let go", "did not take the drag" in str(got) and any(p[0] == 0x202 for p in posts), (got, posts))
        fail_at = None
        sent.clear()
        posts.clear()
        boxes = iter([(100, 100, 180, 160), (89, 331, 169, 391), (360, 170, 440, 230)])
        rect_was = strokes.knobs.rect
        strokes.knobs.rect = lambda h: next(boxes)
        try:
            s.child_stroke(777, [(140, 130), (400, 200)], "left")
        finally:
            strokes.knobs.rect = rect_was
        msgs = [m for m in sent if m[0] == "msg"]
        check("a moving control that slipped under the real pointer is sent to the end again before release", [m[2] for m in msgs] == [0x200, 0x201] + [0x200] * 22 + [0x202] and msgs[-2][4:] == (400, 200), [m[2] for m in msgs])
        sent.clear(); sleeps = []
        orig_kind, orig_time = strokes.native.kind, strokes.time
        strokes.native.kind = lambda h: "SysListView32"
        strokes.time = N(sleep=lambda t: sleeps.append(t), perf_counter=orig_time.perf_counter)
        try:
            def paced(kind, *probe): sleeps.clear(); strokes.native.kind = lambda h: kind; s.child_stroke(777, [(140, 130), (400, 200)], "left", *probe); return len(sleeps)
            got = [paced("SysListView32", lambda: True), paced("Own", lambda: True), paced("Own", lambda: False), paced("Own")]
        finally:
            strokes.native.kind, strokes.time = orig_kind, orig_time
        check("a list keeps the old pace. Another control is dragged quickly, if it is seen to come along half way, and at the old pace from there if not, or if nobody looks", got == [20, 0, 11, 20] and set(sleeps) == {.012}, got)
        import access
        try:
            access.use(dict(hand_speed="fast"))
            sent.clear()
            s.child_stroke(777, [(140, 130), (400, 200)], "left", lambda end=False: True, fast=True)
            path = [m[4:] for m in sent if m[0] == "msg" and m[2] == 0x200 and m[3] == 1]
            check("Fast still crosses the middle, then finishes exactly without twenty moves", 4 <= len(path) < 20 and (270,165) in path and path[-1] == (400,200), path)
            seen = []
            def behind(end=False):
                seen.append(end)
                return not end or len(seen) == 4
            sent.clear()
            strokes.time = N(sleep=lambda t: None, perf_counter=orig_time.perf_counter)
            s.child_stroke(777, [(140, 130), (400, 200)], probe=behind, fast=True)
            check("a late canvas catches up before the only release", seen == [False, True, True, True] and [m[4:] for m in sent if m[0] == "msg" and m[2] == 0x202] == [(400, 200)], seen)
            sent.clear()
            s.child_stroke(777, [(140, 130), (400, 200)], probe=lambda end=False: False, fast=True)
            path = [m[4:] for m in sent if m[0] == "msg" and m[2] == 0x200 and m[3] == 1]
            check("no response halfway: give the app the full second half, in order", len([x for x,y in path if x > 270]) >= 10 and path == sorted(path) and path[-1] == (400,200), path)
            access.use(dict(hand_speed="careful"))
            sleeps.clear()
            strokes.time = N(sleep=sleeps.append, perf_counter=orig_time.perf_counter)
            s.child_stroke(777, [(140, 130), (400, 200)], probe=lambda: True)
            check("Careful spaces even the moves a control followed at once", len(sleeps) == 20, sleeps)
        finally:
            strokes.time = orig_time
            access.use(dict(hand_speed="normal"))
    finally:
        fail_at = None
        strokes.u.ScreenToClient, strokes.u.SendMessageTimeoutW, strokes.u.PostMessageW, strokes.knobs.under = was
    original_speed = access.wants["hand_speed"]
    try:
        host = Host()
        host.asked = []
        s = object.__new__(strokes.Strokes)
        s.host, s.halt = host, False
        w = N(at=dict(window_id=0), rows={
            1: dict(role="Text", label="Alpha", frame=dict(x=10,y=10,w=50,h=20)),
            2: dict(role="Button", label="Delete", frame=dict(x=240,y=10,w=50,h=20))})
        for speed in ("careful", "normal", "fast"):
            access.use(dict(hand_speed=speed))
            host.asked.clear()
            try: s.drag({"from": 1, "to": 2}, w)
            except strokes.Declined:
                check(f"{speed}: dropping on Delete asks and stops on no", len(host.asked) == 1 and "Delete" in host.asked[0], host.asked)
            else: check(f"{speed}: dropping on Delete should have stopped", False)
    finally:
        access.use(dict(hand_speed=original_speed))
    def twice(answer):
        state, calls = {"child": (100, 100, 180, 160)}, {"drive": 0, "probe": 0, "drag": 0}
        w = N(at=dict(window_id=777), rows={}, read=lambda: w, hands=N(call=lambda tool, **a: (calls.__setitem__("drag", calls["drag"] + 1), dict(ok=True, text="", data={}))[1]))
        s = object.__new__(strokes.Strokes); s.host, s.halt = N(said=""), False
        s.asked = s.meant = s.held = lambda *a: None
        s.find, s.rect = lambda w, p: (tuple(p), None), lambda w: N(left=0, top=0, right=600, bottom=500)
        s.unchanged = lambda w: lambda: True
        def framed(w):
            calls["drive"] += 1
            return N(left=0, top=0, right=600, bottom=500), 1.0
        s.framed = framed
        def child_stroke(leaf, points, button, probe=None, *, fast=False):
            calls["probe"] += 1
            if answer:
                state["child"] = (360, 170, 440, 230)
                probe()
                state["child"] = (100, 100, 180, 160)     # the app put it back
            else:
                probe()                                    # nothing happened at all
        s.child_stroke = child_stroke
        s.real_drag = lambda *args: "asked for the real mouse"
        was = strokes.knobs.under, strokes.knobs.rect, strokes.u.IsWindow
        strokes.knobs.under = lambda hwnd, x, y: 888 if x < 300 else hwnd
        strokes.knobs.rect = lambda h: state["child"]
        strokes.u.IsWindow = lambda h: True
        try:
            try:
                return s.drag({"points": [(140, 130), (400, 200)]}, w), calls
            except Trouble as e:
                return str(e), calls
        finally:
            strokes.knobs.under, strokes.knobs.rect, strokes.u.IsWindow = was
    got, calls = twice(False)
    check("one ignored drag goes to the real mouse gate, not another background drag", got == "asked for the real mouse" and calls == {"drive": 0, "probe": 1, "drag": 0}, (got, calls))
    got, calls = twice(True)
    check("a window that moved it and put it back is told, and it is not dragged a second time", "put it back" in str(got) and "did not land there" in str(got) and calls == {"drive": 0, "probe": 1, "drag": 0}, (got, calls))
    def comes_along(moves):
        """Half way, the picture shows it further on. moves: is it a control of its own, whose place says so too?"""
        s, at, seen = object.__new__(strokes.Strokes), [(100, 100, 180, 160)], []; s.host, s.halt = N(said=""), False; s.asked = s.meant = s.held = lambda *a: None
        s.find, s.rect, s.unchanged, s.landed_native = lambda w, p: (tuple(p), None), lambda w: N(left=0, top=0, right=600, bottom=500), lambda w: differs(), lambda *a: True
        def stroke(leaf, points, button, probe, *, fast=False): at[0] = (230, 135, 310, 195) if moves else at[0]; seen.append(probe())
        s.child_stroke = stroke; was = strokes.knobs.under, strokes.knobs.rect, strokes.u.IsWindow
        strokes.knobs.under, strokes.knobs.rect, strokes.u.IsWindow = lambda hwnd, x, y: 888, lambda h: at[0], lambda h: True
        try: looked_at(lambda: s.drag({"points": [(140, 130), (400, 200)]}, N(at=dict(window_id=777), rows={})), "way")
        finally: strokes.knobs.under, strokes.knobs.rect, strokes.u.IsWindow = was
        return seen
    check("only a control whose place can be read is dragged quickly: something painted half way could be let go there", (comes_along(True), comes_along(False)) == ([True], [False]), (comes_along(True), comes_along(False)))
    def marks(*places):
        """Text to mark whose place the browser tells like this, one answer after the other. Where the drag began, or what he hears."""
        places, words, pulled = list(places), "brown fox", []
        class Range:
            def GetBoundingRectangles(self): return places.pop(0) if len(places) > 1 else places[0]
            def ScrollIntoView(self, top): pass
            def GetText(self, most): return words if pulled else ""
            def FindText(self, *a): return self
            def Select(self): pass
        one = Range(); text = N(DocumentRange=one, GetSelection=lambda: N(Length=1, GetElement=lambda n: one)); text.QueryInterface = lambda kind: text
        s = object.__new__(strokes.Strokes); s.halt, s.background, s.pen = False, lambda w: None, lambda w: N(stroke=lambda points, *a, **k: pulled.append(points[0]))
        try: return s.select(N(steady=lambda: None, doc=N(GetCurrentPattern=lambda n: text)), words) or pulled
        except Trouble as e: return str(e)
    here, moving = (100., 200., 80., 20.), (100., 900., 80., 20.)
    check("text whose place the browser tells a moment later is marked", marks((), (), (), here) == [(101., 210.)], marks((), (), (), here))
    check("  and only once the page has stopped moving", marks((), (), moving, here) == [(101., 210.)], marks((), (), moving, here))
    check("  text that never shows is told, not dragged at", marks(()) == "that text is not on the screen", marks(()))
    def looks(new, words="a"):
        """unchanged() for a normal window: what it says after the picture and the words became these, and how often it read the words"""
        was, arr, reads = strokes.picture, np.zeros((60, 80, 3), np.uint8), []
        window = N(at=dict(window_id=777), text="a", rows={}); window.read = lambda: reads.append(1) or window
        try:
            strokes.picture = lambda h: (arr, (0, 0)); same = strokes.Strokes.unchanged(None, window); strokes.picture = lambda h: (new, (0, 0)); window.text = words
            return same(), len(reads)
        finally: strokes.picture = was
    plain = np.zeros((60, 80, 3), np.uint8); other = plain.copy(); other[10, 10:30] = 255
    saved = strokes.picture, strokes.time, strokes.stretch
    clock, events = [1.], []
    try:
        strokes.time = N(perf_counter=lambda: clock[0], sleep=lambda n: clock.__setitem__(0, clock[0] + n))
        def read():
            events.append(("read", clock[0]))
            clock[0] += .04
        def snap(hwnd, **_):
            events.append(("look", clock[0]))
            return (other if len(events)>1 else plain), (0,0)
        strokes.picture, strokes.stretch = snap, lambda h: 1
        window = N(at=dict(window_id=777), text="A", rows={}, read=read, lately=lambda: True, turned=lambda: False)
        pen = object.__new__(strokes.Strokes)
        pen.host = N(terppilot=N(window=window, coming=lambda: {"do":"drag", "from":"Next card"}))
        same = pen.unchanged(window, drag=True)
        check("preparing the next named card overlaps, but never substitutes for, the settled picture",
              not same() and [e[0] for e in events] == ["look","read","look"] and 1.08 <= events[-1][1] < 1.1, events)
        trip = N(takes=0)
        aim = strokes.Aim(777, (10,20), lambda:(40,40), (0,4))
        aim.fast = True
        aim(aim.goal, trip)
        clock[0] += .035
        refused = aim(aim.goal, trip)
        trip.takes = 2
        check("a steady target still must accept the drop; then Fast can let go", refused == aim.goal and aim(aim.goal, trip) is None)
    finally:
        strokes.picture, strokes.time, strokes.stretch = saved
    check("a normal window that looks different has changed, and its words need not be read once more for that", looks(other) == (False, 1), looks(other))
    check("  and it has when only its words are different", looks(plain, "b") == (False, 2), looks(plain, "b"))
    S, W = strokes.Strokes(Host()), type("P", (), dict(url="https://excalidraw.com/", tap=1, rows={}, body=[], at=dict(window_id=0)))()
    for said, ok in (("use my mouse to drag it", 1), ("take my mouse and draw a circle", 1), ("my mouse is broken", 0), ("click the mouse settings", 0)): check(f"may it take his mouse: {said}", bool(strokes.MINE.search(said)) == bool(ok))
    for said, want in (("move to a blank area", "pan"), ("go to an empty spot on the board", "pan"), ("find a blank space", "pan"), ("zoom out a bit", "zoom"), ("zoom in", "zoom"), ("undo that", "undo"), ("redo", "redo"), ("undo the follow", None), ("zoom in on the problem with me", None), ("draw a box", None), ("move to the next tab", None)):
        q = S.quick(said, W); check(f"said: {said}", (q or {}).get("act") == want, str(q))
    W.url = "https://x.com/home"; check("only on a canvas", S.quick("undo that", W) is None)
    t = time.perf_counter(); [S.quick("could you write something nice about the way the river moves to a blank page", W) for _ in range(1000)]; check("deciding is quick", time.perf_counter() - t < 1, f"{1000 * (time.perf_counter() - t):.0f} microseconds each")
    for name, scene in dict(loop=[dict(k="flow", nodes=[["a", "Plan"], ["b", "Do"], ["c", "Check"], ["d", "Act"]], edges=[["a", "b"], ["b", "c"], ["c", "d"], ["d", "a", "again"]])], down=[dict(FLOW, way="down")], both=[dict(k="flow", nodes=["Me", "You"], edges=[["Me", "You", "hi"], ["You", "Me", "hello"]])]).items():
        items = strokes.plan(scene, 1150, 680); boxes = [i["box"] for i in items if i["k"] == "box"]; through = 0
        for i in items:
            if i["k"] == "link":
                for p, q in zip(i["points"], i["points"][1:]): through += any(o[0] < p[0] + (q[0] - p[0]) * n / 40 < o[2] and o[1] < p[1] + (q[1] - p[1]) * n / 40 < o[3] for o in boxes for n in range(41))
        check(f"no arrow runs through a box: {name}", not through and len({i['points'][0] + i['points'][-1] for i in items if i['k'] == 'link'}) == sum(i['k'] == 'link' for i in items))


def apart(*more, file=None, most=180, turn=15):
    """Start the second half on a window station of its own, with a clipboard of its own."""
    import aside
    k, u, s, p = aside.k, aside.u, aside.Startup(), aside.Made()
    u.CreateWindowStationW.restype = u.GetProcessWindowStation.restype = u.CreateDesktopW.restype = w.HANDLE; u.SetProcessWindowStation.argtypes = [w.HANDLE]
    u.CreateWindowStationW.argtypes, u.CreateDesktopW.argtypes, u.GetUserObjectInformationW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p], [w.LPCWSTR, c.c_void_p, c.c_void_p, w.DWORD, w.DWORD, c.c_void_p], [w.HANDLE, c.c_int, c.c_void_p, w.DWORD, c.c_void_p]
    aside.alone(turn); old, new, name = u.GetProcessWindowStation(), u.CreateWindowStationW(None, 0, 0x2037F, None), c.create_unicode_buffer(200)
    u.GetUserObjectInformationW(new, 2, name, 400, None); u.SetProcessWindowStation(new); u.CreateDesktopW("Desk", None, None, 0, 0x10000000, None); u.SetProcessWindowStation(old)
    s.cb, s.desktop, log = c.sizeof(s), name.value + "\\Desk", OUT / "station.log"
    os.environ["TERPPILOT_LAB"] = os.environ.get("TERPPILOT_LAB", "") + "strokest"       # a browser and a port of its own also when two copies are tested at once
    subprocess.run([sys.executable, "-c", "import sys, time; sys.path[:0] = " + repr([str(Path(__file__).resolve().parent)]) + "; import aside; aside.sweep(); time.sleep(1.5)"])       # a test Chrome that is still on its way out
    if not k.CreateProcessW(None, c.create_unicode_buffer(subprocess.list2cmdline([sys.executable, "-u", file or __file__, "station", str(log), *more])), None, None, False, 0x08000000, None, None, c.byref(s), c.byref(p)): sys.exit(f"no station: {c.get_last_error()}")
    if k.WaitForSingleObject(p.process, most * 1000):                       # else it goes on drawing beside the next run
        k.TerminateProcess(p.process, 1); k.WaitForSingleObject(p.process, 5000); print(f"stopped after {most} s")
    code = w.DWORD(); k.GetExitCodeProcess(p.process, c.byref(code)); print(log.read_text("utf-8")); return code.value


if __name__ == "__main__":
    if sys.argv[1:2] == ["station"]:
        sys.stdout = sys.stderr = open(sys.argv[2], "w", encoding="utf-8", buffering=1)
        __import__("native").ahead()            # as the app does
        try: station()
        except BaseException: __import__("traceback").print_exc(); bad.append("it broke")
        os._exit(bool(bad))
    part = sys.argv[1:] or ["rules", "desktop", "drawings"]
    if "rules" in part: rules(), painted(), once(), sliders(), longlist(), farhands(), escapes()
    if "desktop" in part: desktop()
    if "drawings" in part and os.environ.get("TERPPILOT_BROWSER") == "firefox": print("SKIP the drawings and the clipboard: on a station of its own Firefox shows no window. Chrome does that part")
    elif "drawings" in part and apart(): bad.append("drawings")
    print("all good" if not bad else f"{len(bad)} wrong: {bad}"); sys.exit(bool(bad))
