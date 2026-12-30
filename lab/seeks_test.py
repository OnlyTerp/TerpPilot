"""Enter in a box that the page itself marks as a search needs no yes. In any other box it still does: a chat, a comment, an order, or a form of which nobody can tell what it does.

    python lab/aside.py lab/seeks_test.py
"""
from here import LAB, ROOT
import html, http.server, json, os, sys, threading, time, urllib.parse
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc
import page, pilot
from hands import Hands
from desktop import Desktop
BOX = "<input id=x autofocus {}>"
CASES = [       # what it is, the page, does Enter only look something up
    ("a search field", BOX.format("type=search aria-label='Part number'"), True),
    ("a box with the role of one", BOX.format("role=searchbox aria-label='Part number'"), True),
    ("a site's own search dialog", "<div role=dialog aria-label='Search documentation'><input id=x autofocus aria-label='Keywords'></div>", True),
    ("a named search form", "<form aria-label='Site search'><input id=x autofocus aria-label='Keywords'><button>Go</button></form>", True),
    ("a palette to find commands", "<div role=dialog aria-label='Command palette'><input id=x autofocus placeholder='Keywords'></div>", True),
    ("a palette with a selected action", "<div role=dialog aria-label='Command palette'><input id=x autofocus role=combobox aria-controls=list aria-activedescendant=opt><div role=listbox id=list><div role=option id=opt>Delete</div></div></div>", False),
    ("a dialog that posts", "<div role=dialog aria-label='Search'><input id=x autofocus aria-label='Keywords'><button>Post</button></div>", False),
    ("a named search with a second value", "<form aria-label='Site search'><input id=x autofocus aria-label='Search'><input aria-label=Email value=a@b.example></form>", False),
    ("a message in a search dialog", "<div role=dialog aria-label='Search'><input id=x autofocus aria-label='Send a message'></div>", False),
    ("a box in the search of the page", "<form role=search><label>Part number <input id=x autofocus></label><button>Go</button></form>", True),
    ("the search element", "<search><form><label>Part number <input id=x autofocus></label></form></search>", True),
    ("a search beside a sign-in that is another form", "<form><input type=email aria-label=Email value=a@b.example><input type=password aria-label=Password></form><form role=search><input id=x autofocus aria-label='Part number'></form>", True),
    ("a search field in a form with a filter", "<form aria-label=Parts><input id=x autofocus type=search aria-label='Part number'><select aria-label=Kind><option>Any</select></form>", True),
    ("a plain box with a name that says nothing", BOX.format("aria-label='Part number'"), False),
    ("the same alone in a form", "<form onsubmit='return false'><label>Part number, then press Enter <input id=x autofocus></label></form>", False),
    ("a form that posts", "<form method=post><input id=x autofocus aria-label='Part number'></form>", False),
    ("an order form with one box", "<form method=post action=/order><input id=x autofocus aria-label='Order by part number'><button>Order</button></form>", False),
    ("a chat", BOX.format("aria-label='Message Priya'"), False),
    ("a chat that calls itself a search field", BOX.format("type=search aria-label='Message Priya'"), False),
    ("search or message", "<form role=search><input id=x autofocus aria-label='Search or send a message'></form>", False),
    ("a comment in the search of the page", "<form role=search><input id=x autofocus aria-label='Add a comment'></form>", False),
    ("a search field that pays", BOX.format("type=search aria-label='Buy now by part number'"), False),
    ("a search form with something else filled in", "<form role=search><input id=x autofocus aria-label='Part number'><input aria-label=Quantity value=3></form>", False),
    ("a search form with a password", "<form role=search><input id=x autofocus aria-label='Part number'><input type=password aria-label=PIN></form>", False),
    ("a password box", BOX.format("type=password role=searchbox aria-label='Part number'"), False),
]
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:500]}", flush=True)


class Site(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        n = urllib.parse.urlsplit(self.path).path.strip("/"); body = CASES[int(n)][1] if n.isdigit() else "<input>"
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
        self.wfile.write(f"<!doctype html><title>Case {html.escape(n)}</title><h1>Parts</h1>{body}".encode())
    def log_message(self, *a): pass


web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Site); threading.Thread(target=web.serve_forever, daemon=True).start()
at, h = f"http://127.0.0.1:{web.server_port}/", Hands("seeks")
try:
    p, hwnd = lc.start(h, at + "0"); time.sleep(2); tab = lc.Tab(next(x for x in lc.pages() if at in x["url"])["webSocketDebuggerUrl"])
    class Planner:
        long, name, short, slow, dropped, careful = 10 ** 9, "scripted", False, True, False, True
        def ask(self, text, on_text=None, picture=None):
            on_text(json.dumps(next(self.answers, dict(do="fail", say="No result."))) + "\n")
            return {}
        def drop(self): return True
        def gone(self): return False

    class Local(Desktop):
        def go(self, *a): raise AssertionError("left the site")

    tab.js(f"location.href = '{at}1'; 1"); time.sleep(.6)
    g = page.Page(h, p.pid, hwnd); g.app = "chrome.exe"; g.read()
    box = next(r["id"] for r in g.body if r["label"] == "Part number")
    asked, model = [], Planner()
    model.answers = iter([dict(do="go", url="https://www.google.com/search?q=vendor+shipping+estimates+portland"),
                          dict(do="set", id=box, value="shipping"), dict(do="done", expect=[dict(id=box, value="shipping")])])
    r = pilot.TerpPilot(h, model, lambda *a: asked.append(a) or False).run("Find out how long shipping takes on this site", g, 4, Local(h, only={p.pid}))
    check("use the site's search, not a made-up public query", not asked and tab.js("document.getElementById('x').value") == "shipping", (asked, r))
    for n, (name, _, free) in enumerate(CASES):
        tab.js(f"location.href = '{at}{n}'; 1"); time.sleep(.6)
        g = page.Page(h, p.pid, hwnd); g.app = "chrome.exe"; g.read()
        g.click(next(r for r in g.rows.values() if r.get("web") and r["role"] in ("Edit", "ComboBox") and r["label"] not in ("Email", "Password"))); time.sleep(.3)
        g.chars("KX 45"); time.sleep(.3); g.read()
        agent = pilot.TerpPilot(h, None, lambda *a, **k: False); agent.spoken = agent.order = "Look up KX 45 and write its price into Notepad"
        asks = agent.risk(dict(do="key", keys="enter"), g)
        check(f"{name}: {'no question' if free else 'it asks'}", bool(asks) != free, (asks, g.seeks(), g.cursor()))
finally:
    lc.stop(); web.shutdown(); h.close()
print(f"\n{good} good, {bad} bad", flush=True)
os._exit(int(bool(bad)))
