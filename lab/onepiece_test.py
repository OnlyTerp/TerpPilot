"""A page is asked for in one piece: the same controls in the same order as Windows finds one by one, only sooner. When that does not work it is asked the old way.

    python lab/onepiece_test.py                       made-up elements. No window
    python lab/aside.py lab/onepiece_test.py page     in Chrome: both ways on practice pages, on top, scrolled and with a dialog
"""
from here import LAB, ROOT
import os, statistics, sys, time, types
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import page
bad, clock, Fake = [], time.perf_counter, types.SimpleNamespace


def check(what, ok, more=""):
    print("PASS" if ok else "FAIL", what, "" if ok else more, flush=True)
    bad.append(what) if not ok else None


def array(things):
    return Fake(Length=len(things), GetElement=things.__getitem__)


def made_up():
    def el(name, *kids): return Fake(name=name, GetCachedChildren=lambda: array(kids) if kids else None)
    top = el("top", el("a", el("b"), el("c", el("d"))), el("e"), el("f", el("g")))
    check("in the order of the page, without the page itself", [e.name for e in page.flat(top).things] == list("abcdefg"))
    check("an empty page is empty", page.flat(el("top")).Length == 0)
    deep = el("n0")
    for n in range(1, 5000): deep = el(f"n{n}", deep)
    check("a page nested very deep", page.flat(deep).Length == 4999)

    class Ask:
        TreeFilter = TreeScope = None
        def Clone(self): return Ask()
    calls = []
    client = Fake(whole={}, visible="visible", kinds="kinds", wanted=Ask(), CreateAndCondition=lambda a, b: (a, b))
    def broken(code): return page.comtypes.COMError(code, "x", (None,) * 5)
    def doc(once): return Fake(BuildUpdatedCache=lambda ask: (calls.append("one"), once())[1], FindAllBuildCache=lambda how, rule, view: (calls.append((how, rule)), "old way")[1])
    def fails(code):
        def go(): raise broken(code)
        return go
    was = page.client, page.native.kind, page.ONE_QUESTION
    page.client = lambda: client
    try:
        page.native.kind = lambda h: "Chrome_WidgetWin_1"
        def ask(window, once): calls.clear(); return page.asked(window, doc(once), "visible")
        got = ask(990001, lambda: top); check("a browser of Chrome's kind is asked once", calls == ["one"] and got.Length == 7, calls)
        got = ask(990001, lambda: el("top")); check("nothing came: the old way has the last word", calls == ["one", (4, "visible")] and got == "old way", calls)
        got = ask(990001, fails(-2147220991)); check("it went away meanwhile: the old way", calls == ["one", (4, "visible")] and got == "old way", calls)
        try: ask(990001, fails(page.TIMED_OUT - (1 << 32))); said = False
        except page.comtypes.COMError: said = True
        check("a program that does not answer is not asked a second time", said and calls == ["one"], calls)
        page.native.kind = lambda h: "MozillaWindowClass"
        check("Firefox is asked the old way", ask(990002, lambda: top) == "old way" and calls == [(4, "visible")], calls)
        page.native.kind, page.ONE_QUESTION = lambda h: "Chrome_WidgetWin_1", False
        check("and so is everything when it is switched off", ask(990003, lambda: top) == "old way" and calls == [(4, "visible")], calls)
    finally: page.client, page.native.kind, page.ONE_QUESTION = was
    repo = os.path.dirname(ROOT)
    if repo not in sys.path: sys.path.insert(0, repo)
    from addons.snippets import render as snippets_render
    bash_for = snippets_render.write({"act": "for", "count": "config.retries"}, "bash")[0]
    check("bash counting loop strips braces from dotted variable", bash_for.startswith("for ((i = 0; i < config_retries; i++)); do"), bash_for)
    py_for = snippets_render.write({"act": "for", "count": 10, "over": "5"}, "python")[0]
    check("explicit count is not overwritten by numeric over", py_for.startswith("for i in range(10):"), py_for)
    bool_for = snippets_render.write({"act": "for", "over": True}, "python")[0]
    check("bool over is not treated as an integer count", "range(" not in bool_for, bool_for)


def in_chrome():
    from hands import Hands
    import pages as lab
    h = Hands("onepiece"); h.call("set_agent_cursor_enabled", enabled=False); s = lab.Site(h)
    told = lambda rows: [{k: v for k, v in r.items() if k != "el"} for r in rows]
    count = [0]

    def both(g, what):
        """Old, new, old: only what holds still between the two old looks can be compared."""
        for rule in ("showing", "visible", "kinds"):
            for _ in range(20):
                looks = []
                for one in (False, True, False):
                    page.ONE_QUESTION = one
                    looks.append(told(page.rows_of(page.asked(g.at["window_id"], g.doc, rule), g.known_page, True)))
                if looks[0] == looks[2]: break
                time.sleep(.2)
            else: check(f"{what}, {rule}: it never held still", False); continue
            count[0] += len(looks[0]); odd = [(a, b) for a, b in zip(looks[0], looks[1]) if a != b][:2]
            check(f"{what}, {rule}: {len(looks[0])} the same", looks[0] == looks[1], f"{len(looks[0])} and {len(looks[1])}, {odd}")
    try:
        for name in sorted(x for x in os.listdir(LAB + "/pages") if x.endswith(".html")):
            try: g = s.show(name)
            except Exception as e: check(f"{name} opens", False, repr(e)[:200]); continue
            g.read(); both(g, name)
            s.js("window.scrollTo(0, document.body.scrollHeight / 2)"); time.sleep(.5); g.read(); both(g, name + " scrolled")
            s.js("(d => { d.innerHTML = '<p>Sure?</p><button>Yes</button><button>No</button>'; document.body.append(d); d.showModal() })(document.createElement('dialog'))"); time.sleep(.5); g.read(); both(g, name + " with a dialog")
        s.show("arrived.html"); s.js("for (let i = 0; i < 1000; i++) { const p = document.createElement('p'); p.innerHTML = `Ship ${i} <a href=#${i}>Log ${i}</a> <button>Call ${i}</button>`; document.body.append(p) }"); time.sleep(1)
        g = page.Page(h, s.pid, s.hwnd); g.app = lab.APP; g.read(); both(g, "a long page"); check("there was something to compare", count[0] > 5000, count)
        s.js("for (const p of document.querySelectorAll('p')) p.style.cssText = 'display: inline-block; margin: 2px; font-size: 9px'"); time.sleep(1); g.read(); took = {False: [], True: []}
        for n in range(30):
            page.ONE_QUESTION, began = bool(n % 2), clock(); g.read(); took[bool(n % 2)].append(1000 * (clock() - began))
        old, new = statistics.median(took[False]), statistics.median(took[True]); print(f"a full page read one by one {old:.0f} ms, in one piece {new:.0f} ms")
        check("and it is quicker", new < old, (old, new))
    finally: page.ONE_QUESTION = True; s.tab.close(); lab.lc.stop(); h.close()


if os.environ.get("TERPPILOT_LAB") == "hidden" and "page" not in sys.argv: sys.argv.append("page")         # lab/hidden.py wants the part with a browser
(in_chrome if "page" in sys.argv else made_up)()
print("all good" if not bad else f"{len(bad)} wrong: {bad}"); sys.exit(bool(bad))
