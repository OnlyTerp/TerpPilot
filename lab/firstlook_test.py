"""The first look at a web page with next to nothing on it. "Thank you" can be all there is, and it waited three seconds for more each time. A page that is still coming must not be taken for it.

    python lab/aside.py lab/firstlook_test.py
"""
from here import LAB, ROOT
import http.server, os, statistics, sys, threading, time, urllib.parse, urllib.request
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc
import native
import page
from hands import Hands
LATE = "<script>setTimeout(() => {{ document.body.innerHTML = '<h1>Orders</h1>' + '<p>Lamp</p><button>Open</button>'.repeat(8) }}, {})</script>"
NEVER = "<script>let n = 0; setInterval(() => document.querySelectorAll('.t').forEach(t => {{ {} }}), 10)</script>"
FULL = "<h1>Orders</h1>" + "<p>Lamp</p><button>Open</button>" * 8
CASES = [       # what it is, the page, what has to be there, how soon in seconds (none: as long as it takes)
    ("one line", "<p>Thank you</p>", "Thank you", 1), ("a line and a button", "<h1>Signed out</h1><button>Sign in</button>", "Sign in", 1), ("a short form", "<label>Code <input></label><button>Next</button>", "Next", 1),
    ("a heading that says nothing of more to come", "<h1>Orders</h1>" + LATE.format(1000), "Lamp", None), ("a heading and no more", "<h1>Orders</h1>", "Orders", 1.9), ("a full page", FULL, "Lamp", 1), ("empty, filled after a second", LATE.format(1000), "Lamp", None), ("empty, filled after two", LATE.format(2000), "Lamp", None),
    ("Loading, then filled", "<p>Loading...</p>" + LATE.format(1000), "Lamp", None), ("a turning wheel, then filled", "<div role=progressbar aria-label=Orders>Orders</div>" + LATE.format(1000), "Lamp", None),
    ("a grey frame that says it is busy, then filled", "<main aria-busy=true><h1>Orders</h1></main>" + LATE.format(1000), "Lamp", None),
    ("a server that takes its time", ("<h1>Orders</h1>", FULL), "Lamp", None),
    ("a line, and a ticker further down that never rests", "<p>Thank you</p><div style='height:4000px'></div>" + "<p class=t>0</p>" * 40 + NEVER.format("t.textContent = ++n"), "Thank you", 1),
    ("a button, and a picture that never stands still", "<button>Sign in</button><div style='position:relative'><img class=t alt=Star width=20 height=20 style='position:absolute'></div>" + NEVER.format("t.style.left = ++n % 300 + 'px'"), "Sign in", 1),
    ("a button, and a description that never rests", "<button class=t>Sign in</button>" + NEVER.format("t.setAttribute('aria-description', ++n)"), "Sign in", 1)]
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:300]}", flush=True)


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        n = urllib.parse.urlsplit(self.path).path.strip("/"); body = CASES[int(n)][1] if n.isdigit() else ""
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); first, rest = body if type(body) is tuple else (body, "")
        self.wfile.write((f"<!doctype html><title>Case {n}</title>{first}" + " " * 2000 * bool(rest)).encode()); self.wfile.flush()
        if rest: time.sleep(1.2); self.wfile.write(rest.encode())
    def log_message(self, *a): pass


web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site); threading.Thread(target=web.serve_forever, daemon=True).start()
at, h, took = f"http://127.0.0.1:{web.server_port}/", Hands("firstlook"), {}
try:
    p, hwnd = lc.start(h, at + "3"); time.sleep(2); tab = lc.Tab(next(x for x in lc.pages() if at in x["url"])["webSocketDebuggerUrl"])
    for turn in range(3):
        for n, (name, _, want, soon) in enumerate(CASES):
            tab.js(f"location.href = '{at}{n}?{turn}'; 1"); end = time.time() + 5
            while f"Case {n} " not in native.title(hwnd) and time.time() < end: time.sleep(.01)
            g = page.Page(h, p.pid, hwnd); g.app = "chrome.exe"; t = time.perf_counter(); g.read(); t = time.perf_counter() - t; took.setdefault(name, []).append(t)
            check(f"{name}: read whole{f', in {soon} s' if soon else ''}", want in g.text and (not soon or t < soon), (round(t, 2), g.text))
    CASES.append(("filled between the reading and the look at whether it is all", "<main aria-busy=true><h1>Orders</h1></main>", "Lamp", None)); n = len(CASES) - 1
    for turn in range(3):
        for to in (0, n):                       # by way of another page: the one of the last turn has the same title
            tab.js(f"location.href = '{at}{to}?{turn}'; 1"); end = time.time() + 5
            while f"Case {to} " not in native.title(hwnd) and time.time() < end: time.sleep(.01)
        g = page.Page(h, p.pid, hwnd); g.app = "chrome.exe"; whole, looks = g.is_all, []
        def filled(rests):                      # the worst moment there is: the page was read as a frame, and is filled before anybody asks it whether it is busy
            if not looks: tab.js(f"document.body.innerHTML = `{FULL}`; 1"); time.sleep(.4)
            looks.append(whole(rests)); return looks[-1]
        g.is_all = filled; g.read(); check("filled between the reading and the look at whether it is all: read whole", looks and "Lamp" in g.text, (looks, g.text))
    big = "".join(f"<h2>Part {n}</h2><p>Lamp {n}</p><button>Open {n}</button>" for n in range(1500)); CASES.append(("big", big, "Lamp 0", None)); CASES.append(("many", big.replace("Lamp", "Shade"), "Shade 0", None))
    for n in (len(CASES) - 2, len(CASES) - 1): lc.api(f"/json/new?{at}{n}", "PUT"); time.sleep(1.5)
    for turn in range(6):                       # a tab that comes to the front says that it is empty until the browser has described it. That is where the three seconds came from
        n = len(CASES) - 2 + turn % 2; it = next((x for x in lc.pages() if x["url"] == f"{at}{n}"), None)
        if not it: check("both tabs are open", False, [x["url"] for x in lc.pages()]); break
        urllib.request.urlopen(f"http://127.0.0.1:{lc.PORT}/json/activate/{it['id']}").read(); end = time.time() + 5
        while f"Case {n} " not in native.title(hwnd) and time.time() < end: time.sleep(.005)
        g = page.Page(h, p.pid, hwnd); g.app = "chrome.exe"; t = time.perf_counter(); g.read(); took.setdefault("a tab that comes to the front", []).append(time.perf_counter() - t)
        check("a tab that comes to the front: read whole", CASES[n][2] in g.text, g.text[:200])
finally:
    lc.stop(); web.shutdown(); h.close()
for name, x in took.items(): print(f"     {statistics.median(x):5.2f} s, at most {max(x):.2f} s  {name}")
print(f"\n{good} good, {bad} bad", flush=True)
os._exit(int(bool(bad)))
