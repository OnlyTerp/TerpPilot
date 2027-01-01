"""The press was right: how long until it says so? Practice pages and windows where it works but shows it in other words than the brain guessed: the counter in a name goes up, the tab was open already,
the title comes late, play turns into pause, the address is written another way. And for each of them twins where the press did nothing or was turned down, and "done" would be a lie. No model is asked;
the pretend brain takes 1.5 seconds for each answer after its first, about as long as a quick real one.

    python lab/aside.py lab/right_test.py                    all of it
    python lab/aside.py lab/right_test.py like,play.dead     only these
    python lab/aside.py lab/right_test.py code=FOLDER        the same with the files of an older version, to compare
"""
import http.server, json, os, re, shutil, statistics, subprocess, sys, threading, time
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc
CODE = next((a[5:] for a in sys.argv if a.startswith("code=")), None); sys.path[:0] = [CODE or str(HERE.parent / "src")]; CODE and sys.modules.pop("native", None)     # lab_chrome has loaded ours
from hands import Hands; from desktop import Desktop; from pilot import TerpPilot
import desk
PORT, TALK = lc.PORT + 1000, "-v" in sys.argv
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:700]}", flush=True)


class Sure:
    """Writes the answer it is given and is sure of it: asked again, it ends the same way. Asked a third time, it gives up."""
    long, name, short, slow, dropped = 10 ** 9, "sure", True, False, False

    def __init__(self): self.answers, self.asked, self.ids = [], [], {}
    def ask(self, text, on_text=None, picture=None):
        self.asked.append(text); len(self.asked) > 1 and time.sleep(1.5)
        out = self.answers.pop(0) if self.answers else 'fail "I give up."'
        if "as described before" not in text and re.search(r'\[\d+\] \w+ "|"id": ?\d+', text): self.ids.clear()          # told once in full, the same window is not told again: a brain remembers it
        seen = {}
        for k, n in re.findall(r'\[(\d+)\] \w+ "([^"]+)"', text) + re.findall(r'"id": ?(\d+), ?"role": ?"\w+", ?"name": ?"([^"]+)"', text): seen.setdefault(n, k)
        self.ids.update(seen)           # of two with one name the first; what it is told later counts
        self.ids.update({n: k for k, n in re.findall(r'"window": ?(\d+)[^{}]*?"title": ?"([^"]+)"', text) + re.findall(r'\[?window (\d+)\]?:? "([^"]+)"', text)})
        TALK and print("      told", text[-1800:].replace("\n", " / "), "\n      says", out, flush=True)
        on_text(re.sub(r"<([^>]+)>", lambda m: self.ids[m[1]], out))          # a name it was never told is no number 0
        return dict(text=out, final=out, first=0, total=0)
    def gone(self): return False
    def drop(self): return False
    def close(self): pass


# page: what he says, the address it begins at, the press, and the checks the brain may guess for it. The twins of a page have the same.
WEB = {
 "like": ("Like the boats.", "", "click <Like 41>", ['<Like 41> selected', 'shows "Like 43"', 'gone "Like 41"']),
 "star": ("Star the boats.", "", "click <Star 7>", ['<Star 7> selected']),
 "inbox": ("I want to read what came in.", "", "click <Inbox (3)>", ['shows "Inbox (3)"', '<Inbox (3)> selected']),
 "tab": ("I want to see what I have not sent yet.", "", "click <Drafts>", ['<Drafts> selected', 'shows "No drafts yet"']),
 "here": ("I want to see what is new.", "notifications", "click <Notifications>", ['address "/notifications"']),
 "late": ("Play Harbour lights.", "", "click <Harbour lights>", ['shows "Harbour lights by Mira"', 'shows "Harbour lights - by Mira"']),
 "open": ("I want to read what Ada wants from me.", "", "click <Invoice from Ada>", ['shows "Invoice from Ada"']),
 "play": ("Play it.", "", "click <Play (k)>", ['shows "Pause"', '<Play (k)> selected', 'gone "Play"']),
 "pause": ("Make the film wait for me.", "", "click <Pause (k)>", ['shows "Play"', 'gone "Pause"']),
 "address": ("I want to see what is new.", "", "click <Notifications>", ['address "/home' '/notifications"', 'address "/notifications/"']),
 "follow": ("Follow Ada.", "", "click <Follow>", ['<Follow> selected', 'gone "Follow"']),
}
TWINS = "like.dead like.other like.back star.dead star.back cart.fewer cart.dead cart.soldout inbox.dead tab.sent here.invoice late.never open.dead open.away play.dead play.gone play.says pause.dead address.dead address.away address.wrong follow.dead follow.away follow.back".split()
PRESS = {n: ("Put four lamps in the cart.", "", "click <Add to cart>", ['shows "Cart (6)"', '<Add to cart> selected']) for n in ("cart.fewer", "cart.dead", "cart.soldout")} | {"tab.sent": ("I want to see what I sent.", "", "click <Sent>", ['<Sent> selected', 'shows "No drafts yet"']), "here.invoice": ("I want to read what Ada wants from me.", "notifications", "click <Invoice 12>", ['address "/notifications"', 'address "/invoice"'])}
BOX = {"window": ("Play it.", 'click <Play>', ['shows "Pause"', '<Play> selected']), "window votes": ("Vote for it.", 'click <Votes (4)>', ['shows "Votes (5)"']),
       "window dead": ("Play it.", 'click <Play>', ['shows "Pause"', '<Play> selected']), "window votes dead": ("Vote for it.", 'click <Votes (4)>', ['shows "Votes (5)"'])}


class Serve(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write((HERE / "right.html").read_bytes())
    def log_message(self, *a): pass


def main():
    names = next((a.split(",") for a in sys.argv[1:] if "=" not in a and a != "-v"), list(WEB) + TWINS + list(BOX))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Serve); server.handle_error = lambda *a: None; threading.Thread(target=server.serve_forever, daemon=True).start()
    h, brain, pressed = Hands("rightlab"), Sure(), [0]; waits, calls, lies = [], [], []
    def emit(kind, **f):
        if kind == "step": pressed[0] = time.perf_counter()
        TALK and kind == "repair" and print("     ", kind, str(f)[:400], flush=True)
    L = TerpPilot(h, brain, lambda what, chosen: True, emit)

    def one(name, goal, press, expect, state, d, lie):
        end = f'done {expect} "Done with it."'; brain.answers, brain.asked = [f"{press}\n{end}", end, end], []
        r = L.run(goal, d.current(), 8, d, []); took = time.perf_counter() - pressed[0]; late = L.late(lambda: True) if r["status"] == "done" else ""
        claims, true = r["status"] == "done" and not late, state().get("ok"); seen = r["status"], r["say"], late, r["calls"], round(took, 2)
        if lie:
            claims and not true and lies.append(name); check(f"{name}, {expect}: not claimed, {len(brain.asked)} answers asked for", not claims and not true and len(brain.asked) < 4, seen)
        else:
            waits.append(took); calls.append(r["calls"]); check(f"{name}, {expect}: {took:.2f} s after the press, {r['calls']} answers", claims and true and r["calls"] == 1 and took < 2, seen)
    d = None
    try:
        web = [n for n in names if n.split(".")[0] in WEB or n in PRESS]
        if web:
            base = f"http://127.0.0.1:{PORT}/r/"
            pid, hwnd = lc.reuse(h, base + "?like"); d = Desktop(h, only={pid}); d.front = hwnd; d.front_of = lambda x: (setattr(d, "front", x["window_id"]), d.at(x))[1]
            for n in web:
                goal, at, press, checks = PRESS.get(n) or WEB[n.split(".")[0]]
                for expect in checks:
                    lc.reuse(h, f"{base}{at}?{n}"); t = lc.Tab(next(p for p in lc.pages() if "/r/" in p["url"])["webSocketDebuggerUrl"])
                    try: one(n, goal, press, expect, lambda: t.js("S"), d, "." in n)
                    except Exception as e: check(n, False, repr(e))
                    finally: t.close()
                if n in ("tab", "here"):       # the same without any model: "go to X" is pressed at once
                    lc.reuse(h, f"{base}{at}?{n}"); name = press[7:-1]; brain.answers, brain.asked = [], []; r = L.run(f"Go to {name}.", d.current(), 8, d, [])
                    check(f"{n}: asked for by its name it says that it is open already", r["say"] == f"{name} is open already." and not brain.asked and r["total_ms"] < 2500, (r["status"], r["say"], r["total_ms"]))
                if n in ("tab.sent", "here.invoice"):
                    lc.reuse(h, f"{base}{at}?{n}"); name = press[7:-1]; brain.answers, brain.asked = [], []; r = L.run(f"Go to {name}.", d.current(), 8, d, [])
                    check(f"{n}: and one that does not open is not said to be open", "is open already" not in r["say"] and "nothing on the page changed" in r["say"], r["say"])
            d.watching = False
        for n in [n for n in names if n in BOX]:
            goal, press, checks = BOX[n]
            for expect in checks:
                path = desk.SCRATCH / f"right-{os.getpid()}-{time.time_ns()}.json"
                p = subprocess.Popen(["pwsh", "-NoProfile", "-STA", "-File", str(HERE / "right.ps1"), "-State", str(path), "-Kind", "dead" if "dead" in n else "good"], creationflags=0x08000000)
                try:
                    while not path.exists(): time.sleep(.05)
                    time.sleep(.4); d = Desktop(h, only={p.pid}); d.front = next(x["window_id"] for x in d.windows())
                    one(n, goal, press, expect, lambda: (time.sleep(.3), json.loads(path.read_text("utf-8-sig")))[1], d, "dead" in n); d.watching = False
                finally: p.kill(); p.wait(5); path.unlink(missing_ok=True)
        if waits: print(f"right presses: said so after {statistics.median(waits):.2f} s (median), {max(waits):.2f} s at worst, {sum(calls) / len(calls):.1f} answers each")
        print(f"{good}/{good + bad} | claimed what was not true: {len(lies)} {lies}")
    finally:
        d and setattr(d, "watching", False); h.close(); lc.stop(); time.sleep(.5); shutil.rmtree(lc.HOME, ignore_errors=True)       # its browser profile is about 100 MB
    sys.stdout.flush(); os._exit(bool(bad))


main()
