"""How long text takes to stand in a page: said in one go, said into a long draft, corrected, and written again by the brain. Practice pages of its own, each on a desktop nobody sees.

    python lab/aside.py lab/pace_test.py
"""
from here import LAB, ROOT, SCRATCH
import functools, http.server, json, os, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import dictate, dictate_test, lab_chrome as lc, page as pages, rewrite
from hands import Hands; from pilot import TerpPilot
WORDS = "the lamp on the second floor is broken again and nobody has called about it since last week so please ask them to send somebody before noon on friday ".split()
def said(n): return " ".join(WORDS[i % len(WORDS)] for i in range(n)).capitalize() + "."
h = Hands("pacelab"); risk = TerpPilot(h, None, lambda *a: False).risk
quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None)); web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(quiet, directory=str(Path(LAB))))
threading.Thread(target=web.serve_forever, daemon=True).start(); pid, hwnd = lc.reuse(h, f"http://127.0.0.1:{web.server_port}/write.html"); time.sleep(2)
tab = lc.Tab(next(p for p in lc.pages() if "write.html" in p["url"])["webSocketDebuggerUrl"])
def fresh():
    w = pages.Page(h, pid, hwnd); w.app = "chrome.exe"
    s, d, _ = dictate_test.pad(); s.hands = h; s.terppilot.risk = risk; s.desktop = Fake(current=lambda: w, front=None); return s, d
def put(name, text, a=None, b=None):
    tab.js(f"(e=>{{const t={json.dumps(text)};if(e.value===undefined){{e.innerText=t;e.focus();const r=document.createRange(),n=e.firstChild;if(n){{r.setStart(n,{a if a is not None else len(text)});r.setEnd(n,{b if b is not None else len(text)})}}else r.selectNodeContents(e);const s=getSelection();s.removeAllRanges();s.addRange(r)}}else{{e.value=t;e.focus();e.setSelectionRange({a if a is not None else len(text)},{b if b is not None else len(text)})}}}})(document.getElementById('{name}'))"); time.sleep(.5)
value = lambda name: tab.js(f'(e=>e.value??e.innerText)(document.getElementById("{name}"))')
rows = []
def row(what, n, took, ok): rows.append(ok); print(f"PACE  {what:52} {n:5} letters {1000 * took:7.0f} ms  {n / max(took, 1e-6):7.0f} a second  {'' if ok else 'NOT AS IT SHOULD BE'}", flush=True)
for name in ("body", "rich"):
    for draft in (0, 2000, 8000):
        text, old = said(60), (said(draft // 5) + " ")[:draft]
        put(name, old); s, d = fresh(); t = time.perf_counter(); d.add(text); took = time.perf_counter() - t; time.sleep(.3); row(f"{name}: 60 words behind {draft} letters", len(text), took, text[1:40] in value(name))
        t = time.perf_counter(); d.add("Call me on Tuesday."); d.add("No, make that Friday."); took = time.perf_counter() - t; time.sleep(.3); row(f"{name}: a sentence and a correction", 19, took, "Friday" in value(name))
    old, new = said(120), " ".join(reversed(said(110).split()))
    put(name, old, 0, len(old)); s, d = fresh(); mark = rewrite.Marked(s); t = time.perf_counter(); why = mark.write(new); took = time.perf_counter() - t; time.sleep(.5); row(f"{name}: 120 words written again, all other ones", len(new), took, value(name).strip() == new.strip())
    if why: print("      it said:", why)
print("this is only a measurement, so it ends like a test that failed: that way what it found is shown"); os._exit(1)
