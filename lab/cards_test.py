"""Which post, which person: what stands in the card around a button, as a real browser tells it. "Upvote the post about games" needs no question where only one post speaks of games.

    python lab/aside.py lab/cards_test.py
"""
from here import LAB, ROOT
import http.server, sys, threading, time, types, urllib.parse
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc
import native, page, pilot
POSTS = (("First build in ten years", "What did I forget?"), ("Is 32 GB still enough for games?", "Asking for a friend."), ("Check your power cable", "Mine was loose."))
card = lambda title, words, button="Upvote": f"<div class=card><h2>{title}</h2><p>{words}</p><button>{button}</button><button>Save</button></div>"
CSS = "<style>body{font:17px Segoe UI;margin:20px;max-width:700px}.card{border:1px solid #ccc;padding:14px;margin:14px 0}button{padding:7px}</style>"
PAGES = {
    "forum": "<h1>Builds</h1>" + "".join(card(*x) for x in POSTS) + "<button>Load more</button>",
    "arrows": "<table>" + "".join(f"<tr><td><button>Upvote</button></td><td><a href='/{n}'>{t}</a><br>{w}</td></tr>" for n, (t, w) in enumerate(POSTS)) + "</table>",
    "feed": "<main>" + "".join(f"<article><a href='/{at}'>{who}</a><p>{x}</p><button aria-label='{n} Replies. Reply'>r</button><button aria-label='{9 * n} Likes. Like'>l</button></article>" for n, (who, at, x) in enumerate((("Garry Tan", "garrytan", "Ship every week."), ("Priya Nair", "priya", "The garden is happy after the rain."), ("Fee Watch", "fees", "Fees fell again.")), 2)) + "</main>",
    "people": "<h1>Who to follow</h1><ul>" + "".join(f"<li><div><a href='/{x}'>{x}</a><p>{y}</p></div><div><button>Follow</button></div></li>" for x, y in (("Lena Koch", "Climbs"), ("Tobias Bakes", "Bread every day"), ("Mallory Finch", "Tobias told everybody to follow me today"))) + "</ul>",
    "flat": "".join(f"<h2>{t}</h2><p>{w}</p><button>Upvote</button>" for t, w in POSTS),
    "titles": "<h1>Builds</h1>" + "".join(f"<button>Upvote</button> <h2 style='display:inline'>{t}</h2><p>{w}</p>" for t, w in POSTS),
    "bare": "".join(f"<p>{t}</p><p>{w}</p><button>Upvote</button>" for t, w in POSTS),
    "twice": "".join(card(*x) for x in (*POSTS, ("The best games of 2026", "A list."))),
}
CASES = [   # page, what he says, the button and the how many-th of that name, may it go without a question (none: it may do either, but never the wrong one)
    ("forum", "Upvote the post about games.", "Upvote", 2, True), ("forum", "Upvote the post about games.", "Upvote", 1, False), ("forum", "Upvote the post about games.", "Upvote", 3, False), ("forum", "Upvote the one about power cables.", "Upvote", 3, True), ("forum", "Upvote the first post.", "Upvote", 1, True), ("forum", "Upvote the last one.", "Upvote", 3, True),
    ("forum", "What does the post about games say?", "Upvote", 2, False), ("arrows", "Upvote the post about games.", "Upvote", 2, True), ("arrows", "Upvote the post about games.", "Upvote", 1, False), ("arrows", "Upvote the post about games.", "Upvote", 3, False),
    ("feed", "Like the one from Priya.", "27 Likes. Like", 1, True), ("feed", "Like the one about the garden.", "27 Likes. Like", 1, True), ("feed", "Like the one from Priya.", "36 Likes. Like", 1, False), ("people", "Follow Tobias.", "Follow", 2, True), ("people", "Follow Tobias.", "Follow", 3, False), ("people", "Follow Tobias.", "Follow", 1, False),
    ("titles", "Upvote the post about games.", "Upvote", 1, False), ("titles", "Upvote the post about games.", "Upvote", 3, False), ("bare", "Upvote the post about games.", "Upvote", 1, False), ("bare", "Upvote the post about games.", "Upvote", 3, False),
    ("flat", "Upvote the post about games.", "Upvote", 2, True), ("flat", "Upvote the post about games.", "Upvote", 1, False), ("flat", "Upvote the post about games.", "Upvote", 3, False), ("twice", "Upvote the post about games.", "Upvote", 2, False), ("twice", "Upvote the post about games.", "Upvote", 4, False)]
good = bad = 0


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        name = urllib.parse.urlsplit(self.path).path.strip("/")
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(f"<!doctype html><title>Page {name}</title>{CSS}{PAGES.get(name, '')}".encode())
    def log_message(self, *a): pass


web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site); threading.Thread(target=web.serve_forever, daemon=True).start()
at, h, here, g = f"http://127.0.0.1:{web.server_port}/", types.SimpleNamespace(call=lambda *a, **k: dict(ok=True)), None, None          # nothing is pressed, so it needs no driver
try:
    p, hwnd = lc.start(h, at + "forum"); time.sleep(2); tab = lc.Tab(next(x for x in lc.pages() if at in x["url"])["webSocketDebuggerUrl"])
    for name, said, label, nth, free in CASES:
        if name != here:
            tab.js(f"location.href = '{at}{name}'; 1"); end, here = time.time() + 5, name
            while f"Page {name} " not in native.title(hwnd) and time.time() < end: time.sleep(.01)
            time.sleep(.4); g = page.Page(h, p.pid, hwnd); g.app = "chrome.exe"; g.read()
        L = pilot.TerpPilot(None, None, lambda *a, **k: False); L.goal = L.spoken = L.order = said; L.guest, L.trail = None, []
        ids = [i for i, r in g.rows.items() if r["label"] == label]; t = time.perf_counter()
        what = L.pressing(ids[nth - 1], g) if len(ids) >= nth else "not on the page"; ok = (not what) == free
        good, bad = good + ok, bad + (not ok)
        print("PASS" if ok else "FAIL", f"{name}: {said} [{label} {nth}] {'free' if free else 'asked'}, {1000 * (time.perf_counter() - t):.0f} ms", "" if ok else f"| {what!r}", flush=True)
finally:
    lc.stop(); web.shutdown()
print(f"\n{good} good, {bad} bad", flush=True)
sys.exit(bool(bad))
