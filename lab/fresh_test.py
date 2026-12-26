"""Reading a long page once and not again: what is given back without reading must be what a new reading would find.

    python lab/aside.py lab/fresh_test.py            on practice pages in a browser of its own
    python lab/aside.py lab/fresh_test.py deaf       the same with nobody listening for changes: this has to fail
"""
import functools, http.server, os, subprocess, sys, threading, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc, page
from fresh import Changes, changes
from hands import Hands; from desktop import Desktop; from pilot import TerpPilot, Stop

good = []
def check(name, ok, seen=""):
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else seen, flush=True)
quiet = type("Quiet", (http.server.SimpleHTTPRequestHandler,), dict(log_message=lambda *a: None))
class Server(http.server.ThreadingHTTPServer):
    def handle_error(self, *a): pass                # the browser hangs up when it is closed
says = lambda P: [(r["id"], r["role"], r["label"], r["value"], r["enabled"], r["selected"], r["focused"]) for r in P.body]
places = lambda P: [r["at"] for r in P.body]

# what a page can do by itself, on the list page
LI, NAV = "document.querySelectorAll('li')", "document.querySelector('nav')"
CHANGES = {
 "a text changes": "tick()", "a tick appears": f"{LI}[1].querySelector('input').checked=true", "a box fills": f"{NAV}.querySelector('input').value='abc'",
 "a button goes grey": f"{LI}[2].querySelectorAll('button')[0].disabled=true", "a name changes": f"{LI}[2].querySelector('input').setAttribute('aria-label','other')",
 "a line goes": f"{LI}[2].style.display='none'", "a link hides": f"{LI}[5].querySelector('a').style.visibility='hidden'", "it scrolls a little": "scrollTo(0,40)",
 "it scrolls far": "scrollTo(0,9000)", "and back": "scrollTo(0,0)", "the cursor moves": f"{LI}[7].querySelector('a').focus()",
 "a button appears": "document.querySelector('ul').prepend(Object.assign(document.createElement('button'),{textContent:'New one'}))",
 "everything moves down": "document.body.style.paddingTop='60px'", "bigger letters": "document.body.style.fontSize='19px'",
 "a pop-up comes": "var d=document.createElement('div');d.style='position:fixed;top:100px;right:0;width:200px;height:100px;overflow:auto;background:#fff';d.innerHTML=Array.from({length:30},(_,i)=>`<p><button>In ${i}</button></p>`).join('');document.body.append(d)",
 "it scrolls inside": "d.scrollTop=300", "the pop-up goes": "d.remove()",
 "a page in the page": "var f=document.createElement('iframe');f.srcdoc='<button>In frame</button>';f.style='position:fixed;top:0;right:0;width:200px;height:80px';document.body.append(f)",
 "that one changes": "f.contentDocument.querySelector('button').textContent='Changed in frame'",
 "a choice": f"var s=document.createElement('select');s.innerHTML='<option>one<option>two';{NAV}.append(s)", "chosen": "s.selectedIndex=1",
 "pressed": f"{NAV}.querySelector('button').setAttribute('aria-pressed','true')",
 "an editor": f"var e=document.createElement('div');e.contentEditable=true;e.textContent='hello';{NAV}.append(e)", "typed into": "e.textContent='hello you'",
 "cut off": "document.querySelector('ul').style.cssText='height:300px;overflow:hidden'",
}


def covered(h, at):
    """Our usual test browser stays awake behind other windows. Let this one sleep, as on his PC."""
    import native
    real = subprocess.Popen
    def start(args, *a, **kw):
        if args[0] == lc.CH:
            args = [x.replace("CalculateNativeWinOcclusion,", "") for x in args] + ["--enable-features=CalculateNativeWinOcclusion", "--disable-gpu"]
        return real(args, *a, **kw)
    subprocess.Popen = start
    try: pid, hwnd = lc.reuse(h, at + "?kind=list&n=30")
    finally: subprocess.Popen = real
    tab = lc.Tab(lc.pages()[0]["webSocketDebuggerUrl"])
    P = page.Page(None, pid, hwnd).read(); row = next(r for r in P.body if r["label"] == "Go")
    cover = native.u.CreateWindowExW(0, "STATIC", "Cover", 0x11CF0000, 0, 0, 3500, 2000, None, None, None, None)
    try:
        time.sleep(1)
        hidden = tab.js("document.hidden")
        tab.js("var b=document.querySelector('nav button');b.textContent='Send now';window.hits=0;b.onclick=()=>window.hits++;0"); time.sleep(.4)
        L = TerpPilot(h, None, lambda *a: False); L.steps, L.served, L.typed, L.prior, L.first, L.began, L.waited = [], 0, None, {}, None, 0, 0
        try: L.act(dict(do="click", id=row["id"]), P); got = "pressed"
        except (Stop, PermissionError) as e: got = str(e)
        time.sleep(.3); hits = tab.js("window.hits")
        check("Chrome behind another window: Go turned into Send now, so nothing was pressed", hidden and "Send now" in got and not hits and native.covered(hwnd), (hidden, got, hits))
    finally:
        native.u.DestroyWindow(native.w.HWND(cover)); tab.close()


def main():
    if "deaf" in sys.argv:
        changes.mark = lambda hwnd: (1, 1, 1, 1)
    # Windows hands announcements over one by one; none may still be on its way when the count is given
    p = subprocess.Popen([sys.executable, "-c", "import ctypes as c,sys;u=c.windll.user32;h=u.CreateWindowExW(0,'STATIC','a',0,0,0,9,9,None,None,None,None);print(h,flush=True)\n"
                          "import threading\nm=c.create_string_buffer(64)\nfor line in sys.stdin:\n [u.SetWindowTextW(h,str(i)) for i in range(int(line))]\n print('ok',flush=True)\n"],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    hwnd, ear, off = int(p.stdout.readline()), Changes(), []
    # this little window does not answer while it waits for its next line, so ask the listener itself and not the window
    import fresh
    real, fresh.u.SendMessageTimeoutW = fresh.u.SendMessageTimeoutW, lambda *a: 1
    ear.mark(hwnd)
    for n in (1, 7, 400, 1, 2500):
        was = ear.mark(hwnd); p.stdin.write(f"{n}\n"); p.stdin.flush(); p.stdout.readline(); off.append((n, ear.mark(hwnd)[2] - was[2]))
    fresh.u.SendMessageTimeoutW = real; p.kill()
    check("every announcement is counted by the time it is asked for", all(a <= b for a, b in off), off)

    server = Server(("127.0.0.1", 0), functools.partial(quiet, directory=str(ROOT / "lab"))); threading.Thread(target=server.serve_forever, daemon=True).start()
    at = f"http://127.0.0.1:{server.server_port}/big.html"
    h = Hands("freshlab"); h.call("set_agent_cursor_enabled", enabled=False); d = None
    try:
        if os.environ.get("TERPPILOT_BROWSER") != "firefox":
            covered(h, at)
            if "covered" in sys.argv: sys.exit(not all(good))
        pid, hwnd = lc.reuse(h, at + "?kind=article&n=100")
        P, a = page.Page(None, pid, hwnd), page.client(); P.read()
        # the quicker question finds the same, in the same order
        for kind, n in (("article", 1500), ("list", 1000), ("table", 1000), ("form", 40)):
            lc.reuse(h, f"{at}?kind={kind}&n={n}"); time.sleep(1); P.read(); known, ms = page.Known.of(hwnd), []
            def timed(what):
                x = []
                for _ in range(5):
                    t = time.perf_counter(); found = page.tidy(page.rows_of(P.doc.FindAllBuildCache(4, what, a.wanted), known, True)); x.append(1000 * (time.perf_counter() - t))
                return [{k: v for k, v in r.items() if k != "el"} for r in found], sorted(x)[2]
            (old, was), (new, now) = timed(a.visible), timed(a.showing)
            check(f"{kind} {n}: the same {len(new)} rows, {was:.0f} ms before, {now:.0f} ms now", old == new and len(new) > 40, (len(old), len(new)))
            check("   the far link that floats over the page is in it", any("Floats over" in r["label"] for r in new))
            time.sleep(1.3); P.read(); t = time.perf_counter(); first = says(P); P.recent(); ms = 1000 * (time.perf_counter() - t)
            check(f"   and again without reading: {ms:.1f} ms", says(P) == first and (ms < 25 or "deaf" in sys.argv), ms)

        lc.reuse(h, at + "?kind=list&n=800"); time.sleep(1.5); P.read(); tab = lc.Tab(lc.pages()[0]["webSocketDebuggerUrl"])
        for name, js in CHANGES.items():
            time.sleep(.2); P.read(); was = says(P), places(P); tab.js(js + ";0"); time.sleep(.7)
            quick = page.Page(None, pid, hwnd).recent(); full = page.Page(None, pid, hwnd).read()
            check(name, says(quick) == says(full) and places(quick) == places(full) and (says(full), places(full)) != was,
                  "nothing changed at all" if (says(full), places(full)) == was else [x for x in zip(says(quick), says(full)) if x[0] != x[1]][:2])

        reads = []; real = page.Page.once
        page.Page.once = lambda self: (reads.append(1), real(self))[1]
        many = lambda do: (reads.clear(), do(), len(reads))[-1]
        time.sleep(1.4); P.read()
        check("nothing happened: not read again", many(P.recent) == 0)
        P.hover(); check("something was done here: read again", many(P.recent) == 1)
        time.sleep(.5); check("and still read again half a second later", many(P.recent) == 1)
        time.sleep(1.4); P.read(); time.sleep(4.2); check("never for longer than four seconds", many(P.recent) == 1)

        # a reading that must not be used: one that ended while something was being done, and one that is wrong about the button
        P.read(); known = page.Known.of(hwnd); was = known.last; P.stir(); known.last = was
        check("a reading from before something was done is never given back", not P.still(4))
        tab.close(); lc.reuse(h, at + "?kind=list&n=100"); time.sleep(1.5); tab = lc.Tab(lc.pages()[0]["webSocketDebuggerUrl"])
        for now_, js in (("Next", "Next"), ("Send", "Send now")):
            tab.js(f"b=document.querySelector('nav button');b.textContent='Next';window.hits=0;b.onclick=()=>window.hits++;0"); time.sleep(1.4); P.read(); row = next(r for r in P.body if r["label"] == "Next")
            begun, mark, place, done, was = known.last; tab.js(f"b.textContent='{js}';0"); time.sleep(.4); now = time.perf_counter()
            P.stir = lambda: None; known.stirred, known.last = 0, (now, changes.mark(hwnd), place, now, was)          # as if nothing had been announced
            L = TerpPilot(h, None, lambda *a: False); L.steps, L.served, L.typed, L.prior, L.first, L.began, L.waited = [], 0, None, {}, None, 0, 0
            try: L.act(dict(do="click", id=row["id"]), P); got = "pressed"
            except (Stop, PermissionError) as e: got = str(e)
            del P.stir; time.sleep(.6); hits = tab.js("window.hits")
            check(f"the button {'still says' if now_ == 'Next' else 'turned into'} {js}: {got}", (got == "pressed") == (now_ == "Next") and hits == (now_ == "Next"), (got, hits))

        # while he talks, and not when he does not
        d = Desktop(h, only={pid}); d.front, d.front_of, d.apps, talks = hwnd, lambda x: d.at(x), {}, [False]; d.talking = lambda: talks[0]; d.eager = True
        time.sleep(1.5); check("quiet: nothing is read", many(lambda: time.sleep(5)) == 0, len(reads))
        talks[0] = True; got = many(lambda: time.sleep(6)); check("he talks: read now and then, not all the time", 1 <= got <= 4, got)
        talks[0] = False; check("and it is there when he is done", many(d.current().recent) == 0)
        tab.js("window.x=setInterval(tick,60);0"); time.sleep(4); talks[0] = True; got = many(lambda: time.sleep(4)); talks[0] = False
        check("a page that never rests is left alone meanwhile", got <= 1, got)
        tab.js("clearInterval(window.x);0"); tab.close()
    finally:
        if d: d.watching = False
        lc.stop(); h.close()
    print(f"{sum(good)}/{len(good)}", flush=True); os._exit(not all(good))


if __name__ == "__main__":
    main()
