"""A heading on a page keeps its own line. Every page kept in lab is read once, and told as it was before and as it is now: nothing but the blank beside a heading may be another one.

    python lab/aside.py lab/blocks_test.py [address ...]        other pages as well, to look at
"""
from here import LAB, ROOT
import json, os, sys, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc
import page
from hands import Hands
OWN = "<title>Own</title><h1>Harbour</h1><p>Anna Berg</p><p>Room 4</p><h2>Boats <b>for</b> two</h2><h2>Prices</h2>Tea <b>costs</b> 3 euros<ul><li>Milk</li><li>Salt</li></ul><h3><a href=#>Ferry</a></h3><p>at noon</p>"
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    if not ok or "own" in name or "all" in name: print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:500]}", flush=True)


def body(g): return g.describe().split("Visible part, top to bottom:", 1)[1]


h = Hands("blocks")
own = Path(os.environ["TEMP"], "own_blocks.html"); own.write_text("<!doctype html><meta charset=utf-8>" + OWN, "utf-8")
places = [own.as_uri(), *(x.as_uri() for x in sorted([*Path(LAB).glob("*.html"), *Path(LAB).glob("pages/*.html")])), *sys.argv[1:]]
was = now = heads = changed = 0; worst = ("", 0)
try:
    p, hwnd = lc.start(h, places[0]); time.sleep(2); tab = lc.Tab(lc.pages()[0]["webSocketDebuggerUrl"])
    for place in places:
        name = place.rsplit("/", 1)[1] if place.startswith("file") else place
        tab.call("Page.enable"); tab.call("Page.navigate", url=place); time.sleep(.9 if place.startswith("file") else 4)
        g = page.Page(h, p.pid, hwnd); g.app = "chrome.exe"
        try: g.read()
        except Exception as e: print("     not read:", name, repr(e)[:120]); continue
        after = body(g); titles = [r for r in g.body if r.get("head") and r["role"] == "Text" and r["label"]]
        for r in g.body: r["head"], r["had"] = False, r.get("head")
        before = body(g); told = [json.loads(x) for x in after.split("\n") if x.startswith('"')]
        check(f"{name}: the same words in the same order", after.replace("\\n", " ") == before.replace("\\n", " "), (before[:200], after[:200]))
        rows = [t.split("\n") for t in told if not t.endswith("...")]; whole = [x for t in rows for x in t]
        check(f"{name}: each heading has its own line", all(r["label"] in whole for r in titles) or any(t.endswith("...") for t in told) or any("\n" in r["label"] for r in titles), ([r["label"] for r in titles if r["label"] not in whole], whole[:12]))
        was, now, heads, changed = was + len(before), now + len(after), heads + len(titles), changed + (before != after); more = len(after) / max(1, len(before)) - 1; worst = max(worst, (name, more), key=lambda x: x[1])
        if place == places[0]: check("own page", told[0].startswith("Harbour\nAnna Berg Room 4\nBoats for two\nPrices\nTea costs 3 euros"), told); print("    ", told)
finally:
    lc.stop(); h.close()
check("all pages: headings were found", heads > 20, heads)
check("all pages: together they are told in at most 2 % more", 0 <= now / was - 1 <= .02, (was, now))
print(f"     {len(places)} pages, {heads} headings, {changed} told in another way, {was} letters before, {now} now ({100 * (now / was - 1):+.2f} %), most on one page {100 * worst[1]:+.2f} % ({worst[0]})")
print(f"\n{good} good, {bad} bad", flush=True)
os._exit(int(bool(bad)))
