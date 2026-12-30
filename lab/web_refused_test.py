"""Refused web saves: pure snapshots, or a loopback server in real Chrome on a guest.

python lab/web_refused_test.py
python lab/elsewhere.py lab/web_refused_test.py browser [code=OLD_SRC]
Browser mode needs Playwright and Google Chrome; it never uses a personal profile.
The browser adapter reads visible DOM fields into the same row contract as Page.
Windows UIA and the full planner are not exercised by this adapter.
"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
import ast
import collections
import http.server
import json
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
CODE = Path(next((x[5:] for x in sys.argv if x.startswith("code=")), str(ROOT / "src")))
sys.path.insert(0, str(CODE))
import native
import proof
import saves
import tongue

# Only native window discovery is replaced. Save and Press are production code.
saves.root = lambda h: h
saves.boxes = lambda *h: []
native.title = lambda h: "Travel form"
tongue.use("en")

# Exercise the actual pilot hook without importing unrelated audio/desktop services.
tree = ast.parse((CODE / "pilot.py").read_text("utf-8"))
owner = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "TerpPilot")
method = next(n for n in owner.body if isinstance(n, ast.FunctionDef) and n.name == "once_more")
space = dict(saves=saves, tongue=tongue)
exec(compile(ast.Module(body=[method], type_ignores=[]), str(CODE / "pilot.py"), "exec"), space)

TEXT = "Seven days in Rome"
# name, HTTP response, visible refusal, presentation
CASES = [
    ("inline", 422, "Nights must be less than 6.", "line"),
    ("toast", 422, "Could not save. Try again.", "toast"),
    ("conflict", 409, "409 Conflict", "line"),
    ("rate", 429, "429 Too Many Requests", "toast"),
    ("server", 500, "500 Internal Server Error", "line"),
    ("gateway", 502, "502 Bad Gateway", "line"),
    ("unavailable", 503, "503 Service Unavailable", "line"),
    ("timeout", 504, "504 Gateway Timeout", "line"),
    ("offline", 503, "You are offline", "line"),
    ("lost", 503, "Connection lost", "line"),
    ("expired", 401, "Your session has expired. Sign in again.", "line"),
    ("signin", 401, "Sign in to continue", "replace"),
    ("required", 422, "Please fill out this field.", "native"),
    ("invalid", 422, "", "invalid"),
    ("denied", 403, "Access denied", "line"),
    ("quota", 507, "Storage quota exceeded", "line"),
    ("retry", 503, "Please try again later", "line"),
    ("readonly", 403, "This form is read-only", "line"),
    ("duplicate", 409, "An entry with that name already exists", "line"),
    ("validation", 422, "Name is required", "line"),
    ("optimistic", 503, "Save failed. Try again.", "optimistic"),
    ("cleared", 500, "", "clear"),
    ("removed", 500, "", "remove"),
    ("redirect", 503, "", "redirect"),
    ("silent", 500, "", "line"),
    ("retained", 500, "", "retained"),
    ("mixed", 422, "Saved. Name is required.", "line"),
    ("disconnected", 503, "", "offline-network"),
    ("accepted_error", 503, "Something went wrong.", "line"),
    ("accepted_silent", 500, "", "line"),
]
COUNTS = collections.Counter()
GETS = collections.Counter()
ACCEPTED = collections.Counter()


def rows(text=TEXT, message="", form=True, wrong=False):
    values = ([dict(id=1, role="Edit", label="Text", value=text, wrong=wrong),
               dict(id=2, role="Button", label="Save", value="")] if form else [])
    if message:
        values.append(dict(id=3, role="Text", label=message, value=""))
    for r in values:
        r.update(enabled=True, selected=None, web=True, is_password=False)
    return values


class Page:
    at = dict(window_id=1, pid=0)
    tabs = [dict(id=1, selected=True)]
    options = {}
    painted = {}
    labels = ()
    title = "Travel form"
    def __init__(self, browser=None):
        self.browser = browser
        self.url = "http://127.0.0.1/form"
        self.body = rows()
        self.read()
    def read(self):
        if self.browser:
            self.url, self.title = self.browser.url, self.browser.title()
            self.body = self.browser.evaluate("""() => [...document.querySelectorAll('input,button,[data-message]')]
                .filter(e => e.getClientRects().length).map(e => ({
                id: Number(e.dataset.row), role: e.tagName==='INPUT'?'Edit':e.tagName==='BUTTON'?'Button':'Text',
                label: e.tagName==='INPUT'?e.getAttribute('aria-label'):e.innerText,
                value:e.tagName==='INPUT'?e.value:'', wrong:e.getAttribute('aria-invalid')==='true'||
                    (e.tagName==='INPUT'&&!e.validity.valid), enabled:!e.disabled, selected:null,
                web:true, is_password:false}))""")
        self.rows = {r["id"]: r for r in self.body}
        return self
    def tap(self, row):
        self.browser.locator("button").click()
    def coming(self):
        return False
    def travel(self, direction):
        if self.browser:
            self.browser.reload()
        else:
            raise AssertionError("A verification must not reload a submitted form")
    def set(self, row, value):
        if self.browser:
            self.browser.locator("input").fill(value)
    def holds(self, check):
        return False


class Serve(http.server.BaseHTTPRequestHandler):
    def out(self, code, text, kind="text/html"):
        data = text.encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        name = self.path.strip("/").split("?")[0]
        if name == "destination":
            return self.out(200, '<title>Travel</title><p data-message data-row=3>Continue</p>')
        case = next((c for c in CASES if c[0] == name), None)
        if not case:
            return self.out(404, "Missing fixture")
        GETS[name] += 1
        style = case[3]
        required = 'required value=""' if style == "native" else 'value="Seven days in Rome"'
        # Each press has one POST. Failure handling never retries for itself.
        self.out(200, f'''<!doctype html><title>Travel form</title>
<form><input aria-label="Text" data-row=1 {required}><button data-row=2>Save</button></form>
<p data-message data-row=3 role="{'alert' if style == 'toast' else 'status'}"></p>
<script>
const form=document.querySelector('form'), input=document.querySelector('input'), message=document.querySelector('p');
form.onsubmit=async e=>{{e.preventDefault();
 if ({json.dumps(style)}==='optimistic') message.textContent='Saved';
 const response=await fetch('/{name}',{{method:'POST',body:input.value}});
 const text=await response.text();
 if ({json.dumps(style)}==='optimistic') await new Promise(r=>setTimeout(r,350));
 if ({json.dumps(style)}==='invalid') input.setAttribute('aria-invalid','true');
 if ({json.dumps(style)}==='clear') input.value='';
 if (['remove','replace'].includes({json.dumps(style)})) form.remove();
 if ({json.dumps(style)}==='redirect') {{location.href='/destination';return;}}
 message.textContent=text;
}};
</script>''')
    def do_POST(self):
        name = self.path.strip("/")
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        COUNTS[name] += 1
        if name.startswith("accepted_"):
            ACCEPTED[name] += 1
        _, code, message, _ = next(c for c in CASES if c[0] == name)
        self.out(code, message, "text/plain")
    def log_message(self, *args):
        pass


results = []
def check(name, ok, evidence):
    results.append(bool(ok))
    print("PASS" if ok else "FAIL", name, json.dumps(evidence, ensure_ascii=False), flush=True)


def trial(case, browser=None, origin=""):
    name, code, message, style = case
    if browser:
        browser.goto(origin + "/" + name)
    page = Page(browser)
    if not browser and style == "native":
        page.body = rows(text="", wrong=True)
        page.read()
    press = proof.Press(dict(do="click", id=2), "Save", page, [dict(do="set", id=1, value=TEXT)])
    save = saves.Save("Save", press, page, [("Text", TEXT)])
    if browser:
        if style == "offline-network":
            browser.context.set_offline(True)
        page.tap(2)
        if style == "redirect":
            browser.wait_for_url("**/destination")
    else:
        page.body = rows(text="" if style == "clear" else TEXT, message=message,
                         form=style not in ("remove", "replace", "redirect"), wrong=style in ("invalid", "native"))
        if style == "redirect":
            page.url += "/destination"
        page.read()
    save.look(wait=.12)
    if browser and style == "offline-network":
        browser.context.set_offline(False)
    p = SimpleNamespace(kept=save, guest=False, open=False, bars=SimpleNamespace(barred=lambda kinds: None))
    ending = space["once_more"](p, "Save this form")
    said = ending[1] if ending else save.say()
    count = COUNTS[name] if browser else None
    expected = 0 if style in ("native", "offline-network") else 1
    check(name, save.state != "yes" and ending is not None and ending[0] != "done"
          and said.count("?") == bool(message or style in ("invalid", "native")) and (not browser or count == expected)          # a second press is only offered when the page itself said that the first one failed
          and ("text is still" in said if style not in ("clear", "remove", "replace", "redirect", "native") else "cannot confirm your text" in said.lower()),
          dict(state=save.state, ending=ending, posts=count))
    # Neither a failure nor an uncertain response is a reason to reload a POST.
    reloaded = False
    try:
        if hasattr(save, "fetch"):
            save.fetch({"Text": "Old text"})
    except AssertionError:
        reloaded = True
    check(name + " no reload", not reloaded and (not browser or GETS[name] == 1), dict(gets=GETS[name], state=save.state))


def controls():
    page = Page()
    press = proof.Press(dict(do="click", id=2), "Save", page)
    save = saves.Save("Save", press, page, [("Text", TEXT)])
    page.body = rows(message="Saved")
    save.look(wait=.12)
    check("positive receipt remains usable", save.state == "yes", save.how)
    # Existing invalid flags still defeat a stale all-saved banner.
    page = Page()
    page.body = rows(wrong=True, message="All changes saved")
    page.read()
    save = saves.Save("Save", proof.Press(dict(do="click", id=2), "Save", page), page)
    save.look(wait=.12)
    p = SimpleNamespace(kept=save, guest=True, open=False, bars=SimpleNamespace(barred=lambda kinds: None))
    ending = space["once_more"](p, "Save this form")
    check("guest is not offered another submit", save.state != "yes" and ending and ending[0] == "unproven" and "?" not in ending[1], ending)
    page = Page()
    page.body = rows(message="All changes saved")
    page.read()
    save = saves.Save("Save", proof.Press(dict(do="click", id=2), "Save", page), page)
    save.began -= 1
    save.look(wait=.12)
    check("old all-saved banner is not a receipt", save.state != "yes", save.how)
    page = Page()
    press = proof.Press(dict(do="click", id=2), "Save", page)
    save = saves.Save("Save", press, page)
    page.body = rows(message="Saved") + [dict(id=10+i, role="Text", label=f"News {i}") for i in range(20)]
    page.body.append(dict(id=40, role="Text", label="Name is required"))
    save.look(wait=.12)
    check("large redraw cannot hide an inline refusal", save.state == "no", save.why)
    page = Page()
    page.body = rows(text="The wrong trousers")
    page.read()
    press = proof.Press(dict(do="click", id=2), "Save", page, [dict(do="set", id=1, value="The wrong trousers")])
    save = saves.Save("Save", press, page, [("Text", "The wrong trousers")])
    page.body = rows(text="The wrong trousers", message="The wrong trousers, 2 nights")
    save.look(wait=.12)
    check("user's own words are not an error", save.state == "yes", save.how)


if __name__ == "__main__":
    if "browser" in sys.argv:
        from playwright.sync_api import sync_playwright
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Serve)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="chrome", headless=True)
                print("Google Chrome", browser.version, flush=True)
                try:
                    tab = browser.new_page()
                    for case in CASES:
                        trial(case, tab, f"http://127.0.0.1:{server.server_port}")
                finally:
                    browser.close()
        finally:
            server.shutdown()
            server.server_close()
        print("SERVER POSTS", json.dumps(COUNTS, sort_keys=True), "ACCEPTED", json.dumps(ACCEPTED, sort_keys=True),
              "DOUBLE SUBMITS", sum(max(0, n - 1) for n in COUNTS.values()))
    else:
        saves.SURE = .06
        for case in CASES:
            trial(case)
        controls()
    print(f"{sum(results)}/{len(results)} passed")
    sys.exit(0 if all(results) else 1)
