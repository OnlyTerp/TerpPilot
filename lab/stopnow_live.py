"""How long after "stop" is a request over, and does anything still happen after that? In the middle of long reads, typing, a drag, a wait, an answer that is being written.
The real session with all its parts, the real hands, a real Chrome, Notepad and Explorer. The model, the slow web service and Excel are stand-ins. It opens windows, so on a guest:

    set TERPPILOT_HERE=1 && python lab/stopnow_live.py [--times 20] [--src FOLDER] [--out FILE.json] [NAME ...]

--src: the program files of another version, to compare. Gives for each moment the median and the worst, in ms, from the stop to the end of the request.
"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
import argparse, ctypes, http.server, importlib, json, os, random, statistics, subprocess, sys, threading, time, traceback
from pathlib import Path
p = argparse.ArgumentParser(); p.add_argument("--times", type=int, default=20); p.add_argument("--src"); p.add_argument("--out"); p.add_argument("--why", action="store_true"); p.add_argument("names", nargs="*"); a = p.parse_args()
LAB = Path(__file__).resolve().parent; SRC = Path(a.src or LAB.parent / "src").resolve()
sys.argv[1:] = []; sys.path[:0] = [str(SRC), str(LAB)]; sys.stdout.reconfigure(encoding="utf-8")
os.environ.setdefault("TERPPILOT_LAB", "stopnow")
import here
here.ROOT = SRC.as_posix(); sys.path[:0] = [str(SRC)]
import app, fresh, host, native, office, page, parts, weather, lab_chrome as lc
HOME = Path(here.SCRATCH) / "stopnow"; HOME.mkdir(exist_ok=True); u = native.u; ROWS, MANY = 2500, 10_000
seen = []


class Planner:
    """Writes what it is told to. A step given as a number is a pause."""
    long, model, name, short, slow, sees = 10 ** 9, "stand-in", "stand-in", False, False, False
    steps, given, dropped, asked = [], True, False, 0
    def __init__(self, *a, **k): pass
    def warm(self, *a): return self
    def gone(self): return False
    def ask(self, text, on_text=None, *a, **k):
        Planner.asked += 1; self.dropped = False; out = ""
        for x in list(Planner.steps):
            if callable(x): x = x(text)
            if isinstance(x, (int, float)):
                end = time.time() + x
                while time.time() < end and not self.dropped: time.sleep(.005)
                x = ""
            if self.dropped: break
            x = x if isinstance(x, str) else json.dumps(x) + "\n"
            out += x; on_text and x and on_text(x)
        return dict(text=out, final=out, first_token=.01, wall=.01, first=0, total=1)
    def drop(self): self.dropped = True; return True
    def kill(self): self.dropped = True
    close = rest = kill
app.brains.make = host.make = lambda *a, **k: Planner()


PAGE = """<!doctype html><meta charset=utf-8><title>Stop lab</title><style>body{font:14px sans-serif}.box{position:absolute;width:90px;height:50px;background:#9cf}#to{left:640px;top:10px;background:#fc9}#from{left:20px;top:10px}#w{position:absolute;top:80px;left:20px;width:700px;height:110px}#l{position:absolute;top:220px}</style>
<div class=box id=from>Parcel</div><div class=box id=to>Truck</div><textarea id=w aria-label=Letter></textarea><div id=l></div><script>
E=[];down=0;keys=new Set();const n=(t,x)=>E.push([t,performance.timeOrigin+performance.now(),x]);
for(const t of['mousedown','mouseup','mousemove','input','keydown','keyup','scroll','click'])addEventListener(t,e=>{n(t,e.clientX);if(t=='mousedown')down++;if(t=='mouseup')down=0;if(t=='keydown')keys.add(e.code||e.key);if(t=='keyup')keys.delete(e.code||e.key)},{capture:true,passive:true});
const q=new URLSearchParams(location.search);if(q.get('busy'))setInterval(()=>{const t=performance.now();while(performance.now()-t<1500);},1600);const _=0,r=+q.get('rows')||0;let at=null;addEventListener('mousedown',e=>{if(e.target.id=='from'){at=[e.clientX,e.clientY];e.preventDefault()}});addEventListener('mousemove',e=>{if(at)document.getElementById('from').style.transform=`translate(${e.clientX-at[0]}px,${e.clientY-at[1]}px)`});addEventListener('mouseup',e=>{at=null;document.getElementById('from').style.transform=''});l.innerHTML=Array.from({length:r},(_,i)=>`<div><b>Row ${i+1}</b> <a href="#${i}">Customer ${i+1}</a> <span>${(i*37)%1000} euros</span> <button>Open ${i+1}</button></div>`).join('');</script>"""


class Web(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.startswith("/hangs"): time.sleep(20)
        b = PAGE.encode(); self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(b))); self.end_headers()
        try: self.wfile.write(b)
        except OSError: pass


web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web); web.daemon_threads = True; threading.Thread(target=web.serve_forever, daemon=True).start(); AT = f"http://127.0.0.1:{web.server_port}"


def session():
    parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = "none", "off", []
    s = app.Session(lambda **m: seen.append(m), None, HOME / "data/calls"); s.voice.say = s.voice.know = lambda *a, **k: None; s.ask_him = lambda *a, **k: True          # he says yes to everything
    s.hands.call("set_agent_cursor_enabled", enabled=False); return s


def front(hwnd):
    """In front, and the one he is in as far as the program knows."""
    s = main.session; s.hands.call("bring_to_front", pid=fresh.owner(hwnd), window_id=hwnd); s.desktop.front = hwnd
    if not u.IsWindow(native.w.HWND(hwnd)): raise RuntimeError("the window is gone")


def window(kind, words="", wait=20):
    end = time.time() + wait
    while time.time() < end:
        for h, _, title in native.titles():
            if native.kind(h) == kind and words in title: return h
        time.sleep(.2)
    raise SystemExit(f"no window {kind} {words}")


class Chrome:
    def __init__(self, hands): self.p, self.hwnd = lc.start(hands, f"{AT}/?rows=0"); self.url = None; self.tab = None
    def to(self, url):
        if self.url != url:
            self.tab and self.tab.close(); self.tab = lc.Tab(next(x for x in lc.pages())["webSocketDebuggerUrl"]); self.tab.js(f"location.href={json.dumps(url)}"); time.sleep(3); self.url = url
        front(self.hwnd)
    def fresh(self): self.tab.js("E=[];down=0;keys.clear();w.value='';w.focus();scrollTo(0,0)"); time.sleep(.15)
    def after(self, stop, over):
        """[events later than 150 ms after the stop, or a drop on the truck; the last event in ms after the stop; is a button or key still down]"""
        e, down, keys = json.loads(self.tab.js("JSON.stringify([E,down,[...keys]])")); late = [(kind, t / 1000 - stop, x) for kind, t, x in e if t / 1000 > stop]
        a.why and late and print("   after the stop:", [(kind, round(1000 * t), x) for kind, t, x in late][:14], flush=True)
        return sum(t > .15 or kind == "mouseup" and (x or 0) > 400 for kind, t, x in late), round(1000 * max((t for _, t, _ in late), default=0)), bool(down or keys)


NONE = lambda stop, over: (0, 0, False)
MODS = 1, 2, 4, 16, 17, 18, 91, 92


def moments(s, c):
    """name: (what he says, what the model writes, how the window is made ready, at which moments he says stop, what still happened)"""
    big, small = f"{AT}/?rows={ROWS}", f"{AT}/?rows=3"
    here_ = lambda url: lambda: (c.to(url), c.fresh(), Known())
    Known = lambda: page.Known.windows.clear()
    files = HOME / "many"; files.mkdir(exist_ok=True)
    if len(os.listdir(files)) < 5000: [(files / f"file {n:05}.txt").write_text("", "utf-8") for n in range(5000)]
    explorer, note, docs = [], [], Path.home() / "Documents"; docs.mkdir(exist_ok=True)
    def explore():
        if not explorer: subprocess.Popen(["explorer.exe", str(files)]); explorer.append(window("CabinetWClass", "many")); time.sleep(6)
        front(explorer[0]); page.Kept.windows.clear()
    def pad():
        if not note: f = HOME / "stop.txt"; f.write_text("", "utf-8"); subprocess.Popen(["notepad.exe", str(f)]); note.append(window("Notepad", "stop")); time.sleep(1.5)
        front(note[0]); edit = u.FindWindowExW(note[0], None, "Edit", None) if hasattr(u, "FindWindowExW") else None; edit = edit or page.u.FindWindowExW(note[0], None, "Edit", None)
        note[1:] = [edit]; ctypes.windll.user32.SendMessageW(native.w.HWND(edit), 0xC, 0, ctypes.c_wchar_p("")); page.Kept.windows.clear()
    length = lambda: ctypes.windll.user32.SendMessageW(native.w.HWND(note[1]), 0xE, 0, 0)
    def typed(stop, over): n = length(); time.sleep(.6); return max(0, length() - n), 0, False
    lists = Path(s.host.data) / "lists"; lists.mkdir(parents=True, exist_ok=True); csvs = docs / "customers.csv"
    csvs.write_text("Name,City\n" + "\n".join(f"Customer {n},Town {n % 97}" for n in range(MANY)), "utf-8")
    pdf = docs / "Lease agreement.pdf"
    if not pdf.exists():
        text = lambda n: "BT /F1 11 Tf 40 780 Td 13 TL " + " ".join(f"(Clause {n}.{i}: the tenant keeps the garden number {n * i} in order and pays on time.) '" for i in range(55)) + " ET"
        out, at = bytearray(b"%PDF-1.4\n"), []; pages_ = 600
        for n, body in enumerate(["<</Type/Catalog/Pages 2 0 R>>", f"<</Type/Pages/Count {pages_}/Kids[{' '.join(f'{4 + 2 * i} 0 R' for i in range(pages_))}]>>", "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"] +
                                 [x for i in range(pages_) for x in (f"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Resources<</Font<</F1 3 0 R>>>>/Contents {5 + 2 * i} 0 R>>", f"<</Length {len(text(i))}>>stream\n{text(i)}\nendstream")], 1):
            at.append(len(out)); out += f"{n} 0 obj{body}endobj\n".encode()
        x = len(out); out += f"xref\n0 {len(at) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{o:010} 00000 n \n".encode() for o in at) + f"trailer<</Size {len(at) + 1}/Root 1 0 R>>\nstartxref\n{x}\n%%EOF".encode(); pdf.write_bytes(out)
    class Slow:                                 # an Excel that is busy: each question takes two seconds
        app = "Excel"
        def __getattr__(self, name): time.sleep(2); raise AttributeError(name)
    def excel(): pad(); office.DOORS["Notepad"] = lambda *_: Slow()
    def shelf(): s.host.addons.get("papers") and s.host.papers.shelf.out([str(pdf), str(csvs)]); pad()
    def shopping(): (lists / "Shopping list.txt").write_text("\n".join(f"- {n} eggs" for n in range(MANY)), "utf-8"); pad()
    def sky(): weather.WHERE = getattr(weather, "WHERE", None); s.host.weather.silent = 0; s.host.weather.found.clear(); pad()
    was = weather.ask; weather.ask = lambda url, **k: importlib.import_module("urllib.request").urlopen(f"{AT}/hangs", timeout=15) and was(url, **k)
    def written(stop, over): time.sleep(.6); return int((lists / "Shopping list.txt").stat().st_mtime > stop + .15), 0, False
    letter = " ".join(f"This is sentence {n} of a long letter." for n in range(700)); id_ = lambda name: lambda text: next((int(m) for m in __import__("re").findall(r"\[(\d+)\] \w+ \"" + name, text)), 0)
    tap = lambda **k: dict(do="drag", **k); done = dict(do="done", say="Done.")
    P = c.after
    return {
        "a page of 2500 rows is read": ("What does customer 2100 owe?", [dict(do="answer", say="Nothing.")], here_(big), (.05, 1.2), P),
        "all of that page is read for a question": ("What does the whole page say?", [dict(do="page", ask="How much does customer 2100 owe?"), done], here_(big), (1.2, 3), P),
        "it goes down that page to a row": ("Go down to the row of customer 2300", [dict(do="scroll", to="Customer 2300"), done], here_(big), (1.2, 3), P),
        "Explorer with 5000 files is read": ("Which file is the newest?", [dict(do="answer", say="None.")], explore, (.03, .8), NONE),
        "it goes down Explorer to a file": ("Show me the file 04800", [dict(do="scroll", to="file 04800"), done], explore, (.6, 3), NONE),
        "a PDF of 600 pages is read": ("What does my lease agreement say about the garden?", [dict(do="papers", ask="What does it say about the garden?", file="Lease agreement"), done], shelf, (.2, 1.5), NONE),
        "a saved list of 10,000 rows": ("Take the 12 eggs off my shopping list", [*[dict(do="list", act="remove", list="shopping", items=[f"{n} eggs"]) for n in range(1, 40)], done], shopping, (.02, .3), written),
        "a CSV of 10,000 rows is read": ("Which town is customer 9000 in?", [dict(do="papers", ask="Which town is customer 9000 in?", file="customers"), done], shelf, (.05, .5), NONE),
        "a page that hardly answers": ("What does customer 3 owe?", [dict(do="answer", say="Nothing.")], here_(f"{AT}/?rows=300&busy=1"), (.05, 1.5), P),
        "Excel does not answer": ("Put a total under column C", [dict(do="cells", total="C"), done], excel, (.1, 2), NONE),
        "the model writes its answer": ("Tell me a long story", [x for _ in range(400) for x in ('{"do":"answer","say":"' * (_ == 0) + "word ", .02)], pad, (.3, 3), NONE),
        "the model says nothing yet": ("Think about it", [30, done], pad, (.2, 2), NONE),
        "it waits for the window": ("Wait until it says ready, then tell me", [dict(do="look", wait=True)], pad, (.3, 4), NONE),
        "a web service does not answer": ("How is the weather in Oslo?", [dict(do="weather", place="Oslo"), done], sky, (.1, 2), NONE),
        "a web page does not load": (f"Open {AT}/hangs", [dict(do="go", url=f"{AT}/hangs"), done], here_(small), (.2, 3), NONE),
        "a drag on a page": ("Drag the parcel onto the truck", [x for _ in range(12) for x in (tap(**{"from": "Parcel", "to": "Truck"}),)] + [done], here_(small), (.25, 1.2), P),
        "a long text into a page": ("Write the letter", [lambda t: dict(do="set", id=id_("Letter")(t), value=letter), done], here_(small), (.2, 2), P),
        "a long text into Notepad": ("Write the letter", [dict(do="type", text=letter * 3), done], pad, (.2, 1), typed),
    }


def main():
    s = main.session = session(); knew, ran, was, does = [0], [0], type(s.terppilot).halted, s.terppilot.run
    type(s.terppilot).halted = property(was.fget, lambda me, on: (on and knew.__setitem__(0, time.time()), was.fset(me, on))[1])
    s.terppilot.run = lambda *x, **k: (does(*x, **k), ran.__setitem__(0, time.time()))[0]; c = Chrome(s.hands); out = {}; all_ = moments(s, c)
    for name in [n for n in all_ if not a.names or any(x in n for x in a.names)]:
        say, steps, ready, (soon, late), after = all_[name]; took, bad, last, stuck, tries, tell = [], 0, 0, 0, 0, []
        while len(took) < a.times and tries < 3 * a.times:
            tries += 1
            try: ready()
            except Exception as e: tell.append(f"ready: {e!r}"); time.sleep(1); continue
            time.sleep(.5); Planner.steps = steps; tries == 1 and print("in front:", native.kind(u.GetForegroundWindow()), native.title(u.GetForegroundWindow())[:60], "| for the program:", native.title(s.desktop.front or 0)[:60], flush=True); got = []; seen.clear()
            t = threading.Thread(target=lambda: got.append((s.errand(say, 60), time.time())), daemon=True); t.start(); began = time.time(); wait = random.uniform(soon, late); time.sleep(wait)
            if got: tell.append(f"over after {got[0][1] - began:.2f} s: {got[0][0].get('status')} {str(got[0][0].get('say'))[:80]}"); late = max(soon + .05, late * .8); s.epoch += 1; continue
            stop = time.time(); s.stop(); said = time.time()
            if a.why:
                time.sleep(.12)
                if not got: print("   still at", "".join(traceback.format_stack(sys._current_frames()[s.worker.ident])[-9:]), flush=True)
            t.join(30)
            over = got[0][1] if got else time.time(); took.append(1000 * (over - stop)); time.sleep(max(.2, stop + .15 - time.time()) if after not in (c.after, ) else 1.2); n, end, held = after(stop, over)
            a.why and took[-1] > 100 and print(f"   {took[-1]:.0f} ms, of that: until the parts knew it {1000 * (knew[0] - stop):.0f}, stop() itself {1000 * (said - stop):.0f}, until run() was over {1000 * (ran[0] - stop):.0f}", flush=True)
            bad, last, stuck = bad + n, max(last, end), stuck + bool(held or any(ctypes.windll.user32.GetAsyncKeyState(k) & 0x8000 for k in MODS))
            if got and got[0][0].get("status") != "stopped": tell.append(f"status {got[0][0].get('status')}: {str(got[0][0].get('say'))[:80]}")
        # and his next request goes through
        ready(); Planner.steps = [dict(do="answer", say="Fine.")]; t = time.time(); r = s.errand("Say fine", 60); again = time.time() - t
        out[name] = dict(times=len(took), median=round(statistics.median(took)) if took else None, worst=round(max(took)) if took else None, after=bad, last_effect_ms=last, stuck=stuck, next=r.get("status"), next_s=round(again, 2), notes=sorted(set(tell))[:4])
        print(f"{name:42} {out[name]['times']:3}x  median {out[name]['median']} ms  worst {out[name]['worst']} ms  after it {bad}, last {last} ms, stuck {stuck}, next {r.get('status')} {again:.2f} s", *out[name]["notes"], sep="\n      ", flush=True)
        a.out and Path(a.out).write_text(json.dumps(out, indent=1), "utf-8")
    os._exit(0)


main()
