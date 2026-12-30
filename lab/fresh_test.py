"""Reading a long page once and not again: what is given back without reading must be what a new reading would find.

    python lab/aside.py lab/fresh_test.py            on practice pages in a browser of its own
    python lab/aside.py lab/fresh_test.py deaf       the same with nobody listening for changes: this has to fail
    python lab/fresh_test.py plain                   without a window: the listener and what is kept, with Windows' announcements made up
"""
import collections, functools, http.server, os, random, statistics, subprocess, sys, threading, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
import lab_chrome as lc, page
from fresh import Changes, changes
from undo import until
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
    native.u.SetWindowPos(native.w.HWND(hwnd), None, 60, 60, 900, 600, 0x14)          # Windows makes no window larger than the screen, and on a small one the cover has to be
    P = page.Page(None, pid, hwnd)
    row = until(lambda: next((r for r in P.read().body if r["role"] == "Button" and r["label"] == "Go"), None), 6)
    if not row:
        tab.close()
        raise AssertionError(f"Chrome did not show Go on the practice page: {P.title!r}, {len(P.body)} rows")
    # Cover the actual Chrome window with a normal window, including its edges.
    r = native.w.RECT()
    if not native.u.GetWindowRect(hwnd, native.c.byref(r)): raise native.c.WinError(native.c.get_last_error())
    # WS_MAXIMIZE would discard the requested bounds and clip the cover to
    # the work area. The browser can extend past it on a small runner.
    cover = native.u.CreateWindowExW(0, "STATIC", "Cover", 0x10CF0000, r.left - 32, r.top - 32, r.right - r.left + 64, r.bottom - r.top + 64, None, None, None, None)
    if not cover: raise native.c.WinError(native.c.get_last_error())
    try:
        def bounds(handle):
            box = native.w.RECT()
            if not native.u.GetWindowRect(native.w.HWND(handle), native.c.byref(box)):
                raise native.c.WinError(native.c.get_last_error())
            return box.left, box.top, box.right, box.bottom
        def behind():
            x, y, right, bottom = bounds(hwnd)
            a, b, c, d = bounds(cover)
            return (a <= x < right <= c and b <= y < bottom <= d
                    and not native.u.IsIconic(native.w.HWND(hwnd)) and native.covered(hwnd))
        if not native.u.SetWindowPos(native.w.HWND(cover), None, r.left - 32, r.top - 32,
                                     r.right - r.left + 64, r.bottom - r.top + 64, 0x40):
            raise native.c.WinError(native.c.get_last_error())
        # Chrome reports occlusion asynchronously. The button must change while the page sleeps.
        end = time.monotonic() + 6
        while not (behind() and tab.js("document.hidden")):
            if time.monotonic() >= end:
                check("Chrome went to sleep behind the cover", False,
                      (bounds(hwnd), bounds(cover), behind(), tab.js("document.visibilityState")))
                return
            time.sleep(.05)
        hidden = tab.js("var b=document.querySelector('nav button');b.textContent='Send now';window.hits=0;b.onclick=()=>window.hits++;document.hidden"); time.sleep(.4)
        L = TerpPilot(h, None, lambda *a: False); L.steps, L.served, L.typed, L.prior, L.first, L.began, L.waited = [], 0, None, {}, None, 0, 0
        try: L.act(dict(do="click", id=row["id"]), P); got = "pressed"
        except (Stop, PermissionError) as e: got = str(e)
        time.sleep(.3); hits = tab.js("window.hits")
        check("Chrome behind another window: Go turned into Send now, so nothing was pressed", hidden and "Send now" in got and hits == 0 and behind(), (hidden, got, hits))
        # A part of it shows again: Chrome draws, so its page is read without waiting for that, and what it says is new. It takes Chrome up to 0.2 s to tell of a change, covered or not.
        for side, x, y, wide, high in (("right", r.left - 32, r.top - 32, r.right - r.left - 48, r.bottom - r.top + 64), ("lower edge", r.left - 32, r.top - 32, r.right - r.left + 64, r.bottom - r.top - 48)):
            native.u.SetWindowPos(native.w.HWND(cover), None, x, y, wide, high, 0x40); end = time.monotonic() + 6
            while tab.js("document.hidden") and time.monotonic() < end: time.sleep(.05)
            P.read(); wrong, took = [], []
            for n in range(12):
                tab.js(f"b.textContent='Say {n}';0"); time.sleep(.3); t = time.perf_counter(); P.read(); took.append(time.perf_counter() - t); wrong += [] if any(x["label"] == f"Say {n}" for x in P.body) else [n]
            check(f"a strip at the {side} of Chrome shows: every new word is read, without the wait for one that sleeps", not tab.js("document.hidden") and native.covered(hwnd) and not wrong and statistics.median(took) < .2, (wrong, took))
    finally:
        native.u.DestroyWindow(native.w.HWND(cover)); tab.close()
        native.u.SetWindowPos(native.w.HWND(hwnd), None, 60, 60, 1400, 1000, 0x14)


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
            # A late announcement, even about the browser's title, requires a new reading.
            # Measure only on a quiet page. Never retry a slow answer on a quiet page.
            end = time.monotonic() + 6
            while True:
                P.read(); begun = P.begun
                t = time.perf_counter(); first = says(P); P.recent(); ms = 1000 * (time.perf_counter() - t)
                quiet_page = begun[1] is not None and changes.mark(hwnd) == begun[1]
                if quiet_page or time.monotonic() >= end:
                    break
            check(f"   and again without reading: {ms:.1f} ms", quiet_page and P.begun is begun and says(P) == first and (ms < 25 or "deaf" in sys.argv),
                  (ms, "quiet" if quiet_page else "still changing", "read again" if P.begun is not begun else "kept"))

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


# ---- without a window: Windows' part is played here ------------------------------------------------
class Made:
    """The part of user32 that fresh.py uses. Announcements are handed over while the listener takes its messages, as Windows does it."""
    def __init__(self):
        self.new, self.line, self.hooks, self.next = threading.Condition(), collections.deque(), {}, 100
        self.up, self.owned, self.pid, self.box = {}, {}, collections.defaultdict(lambda: 7), {}         # part: its window; window: whose it is; window: its program; window: where it is
        self.emptied = self.asked = lambda: None            # what happens just then: when the line has just been emptied; while a window is asked for a sign of life
    def says(self, hwnd, thing=0, event=0x800E):
        with self.new: self.line.append((self.pid[self.up.get(hwnd, hwnd)], event, hwnd, thing)); self.new.notify_all()
    def MsgWaitForMultipleObjectsEx(self, n, handles, ms, what, how):
        with self.new: self.line or self.new.wait(ms / 1000)
    def PostThreadMessageW(self, *a):
        with self.new: self.line.append(None); self.new.notify_all()
    def PeekMessageW(self, m, hwnd, a, b, take):
        if not take: return 0
        self.emptied()
        with self.new: got, _ = list(self.line), self.line.clear()
        for x in filter(None, got):
            for hook, (pid, call) in list(self.hooks.items()):
                if pid == x[0]: call(hook, x[1], x[2], x[3], 0, 0, 0)
        return len(got) > 0
    def SetWinEventHook(self, a, b, module, call, pid, thread, how): self.next += 1; self.hooks[self.next] = pid, call; return self.next
    def UnhookWinEvent(self, hook): self.hooks.pop(hook, None)
    def GetAncestor(self, hwnd, how): return self.up.get(hwnd, hwnd)
    def GetWindow(self, hwnd, how): return self.owned.get(hwnd) if how == 4 else None
    def GetWindowThreadProcessId(self, hwnd, to): to._obj.value = self.pid[hwnd]; return 1
    def SendMessageTimeoutW(self, *a): self.asked(); return 1
    def GetWindowRect(self, hwnd, to): to._obj.left, to._obj.top, to._obj.right, to._obj.bottom = self.box.get(getattr(hwnd, "value", hwnd), (0, 0, 9, 9))


def plain():
    import fresh, pilot, digits
    made = fresh.u = Made(); fresh.changes = page.changes = digits.changes = C = fresh.Changes(); real = pilot.native.kind; pilot.native.kind = lambda hwnd: "#32770"
    shows = {"text": "one"}
    class Seen(fresh.Fresh):
        """A window whose text stands in shows. meanwhile: what happens in the middle of reading it."""
        kept, blind, canvas, keeps, meanwhile = ["text"], False, None, type("Mine", (fresh.Kept,), dict(windows={})), staticmethod(lambda: None)
        def __init__(self, hwnd=1): self.at, self.rows, self.reads = dict(window_id=hwnd), {}, 0
        def read(self): self.reads += 1; begun = self.now(); self.text = shows["text"]; self.meanwhile(); self.keep(begun); return self
    def later(do, hwnd=1, was=None):
        """Read long after anything was done here, then something happens. Is it read again?"""
        w = Seen(hwnd); w.read(); do(); return w.recent().reads == 2
    C.mark(1)
    check("nothing happened: not read again", not later(lambda: None))
    w = Seen()
    w.holds = lambda x: w.text == x
    w.busy = lambda: False
    p = TerpPilot(None, None, lambda *a: False)
    def painted():
        shows["text"] = "two"
        made.says(1)
    delay = threading.Timer(.24, painted)
    delay.start()
    pending = p.shows(w, ["two"])
    delay.join()
    check("proof reads only the first view and the announced change", not pending and w.reads == 2, (pending, w.reads))
    # A WinForms child is already unparented by the time the hook sees EVENT_OBJECT_DESTROY.
    w.read()
    made.says(99, event=0x8001)
    began = time.perf_counter()
    fresh.wait_for_change(w, lambda: None)
    check("an orphaned child still wakes proof for its process", time.perf_counter() - began < .06)
    check("the window, a part of it: read again", later(lambda: made.says(1)) and (made.up.update({11: 1}), later(lambda: made.says(11)))[1])
    check("only the mouse pointer: not read again", not later(lambda: made.says(1, -9)))
    check("another window of the same program: not read again", not later(lambda: made.says(2)))
    made.owned[3] = 1; made.up[31] = 3; made.owned[4] = 3
    check("a small window that belongs to it, such as a browser's question or a dialog", all(later(lambda: made.says(h)) for h in (3, 31, 4)), [later(lambda: made.says(h)) for h in (3, 31, 4)])
    check("and what belongs to that one is not quiet for the window either", (time.sleep(.2), made.says(4), C.mark(1), 0 < C.quiet(1) < .15)[-1])
    check("a part that is gone by now can have been anywhere", later(lambda: (made.up.update({12: 0}), made.says(12))))
    check("it moved, and it went away and came back at the same place", later(lambda: made.box.update({1: (5, 5, 14, 14)})) and later(lambda: made.says(1, 0, 0x16)))
    def other(): made.pid[1] = 8
    check("another program's window with the same number", later(other)); made.pid[1] = 7
    w = Seen(); w.meanwhile = lambda: made.says(1); w.read(); w.meanwhile = lambda: None; check("something changed while it was being read: read again", w.recent().reads == 2, w.reads)
    w = Seen(); w.read(); made.asked = w.stir; got = w.still(4); made.asked = lambda: None; check("something is done to it while it is asked whether it changed: read again", not got)
    w = Seen(); w.meanwhile = w.stir; w.read(); check("something was done to it while it was being read: not kept", not w.still(4))

    # a press on a normal window by its number, after the brain has thought for a while
    from unittest.mock import patch
    row = lambda name: dict(role="Button", label=name)
    def pressed(change, *, inside=(5,), waited=0, do="click", names=("Save", "Delete"), later=False):
        """The brain saw Save as 1. What it gets for that number once this has happened, and how often the window was read."""
        w, t = pilot.Window(None, 7, 1), pilot.TerpPilot(None, None, None); stands, reads = [*names], []
        def read(): reads.append(1); w.read_at = time.perf_counter(), C.mark(1); w.rows = {i + 1: row(n) for i, n in enumerate(stands)}; return w
        w.read = read; w.keeps = type("Theirs", (fresh.Kept,), dict(windows={})); w.read(); seen = w.rows; change(stands, w); w.read_at = w.read_at[0] - waited, w.read_at[1]
        with patch.object(pilot.knobs, "children", lambda h: list(inside)):
            try: got = t.still(dict(do=do, id=1), w, ("Button", "Save"), seen, later)["id"]
            except pilot.Stop as e: got = str(e)
        return got, len(reads) - 1
    def swap(stands, w, says=True): stands.reverse(); says and made.says(1)
    check("nothing changed: pressed at once", pressed(lambda *_: None) == (1, 0) == pressed(lambda *_: None, waited=5), pressed(lambda *_: None))
    check("Save and Delete changed places while the brain was thinking: Save is pressed", pressed(swap) == (2, 1) == pressed(swap, do="set"), pressed(swap))
    check("another button stands there: nothing is pressed", pressed(lambda s, w: (s.__setitem__(0, "Pay"), made.says(1))) == ("that control now says 'Pay'", 1), pressed(lambda s, w: (s.__setitem__(0, "Pay"), made.says(1))))
    check("a number from a look after his yes is not read once more: it could mean another line then", pressed(swap, later=True) == (1, 0), pressed(swap, later=True))
    def hung(stands, w): made.pid[1] = 0
    check("a window that hangs is not read once more", pressed(hung) == (1, 0), made.pid); made.pid[1] = 7
    silent = lambda s, w: swap(s, w, False)
    check("a window that draws its controls itself says nothing: read again when that was a while ago", pressed(silent, inside=(), waited=1) == (2, 1) and pressed(lambda *_: None, inside=()) == (1, 0), pressed(silent, inside=(), waited=1))
    check("what the job itself did there is no reason to read it before each field", pressed(lambda s, w: (made.says(1), w.stir()), do="set") == (1, 0), pressed(lambda s, w: (made.says(1), w.stir()), do="set"))

    # the question comes in the moment in which the listener has just taken what there was
    took = []
    for _ in range(5):
        time.sleep(.03); asks, done = threading.Event(), []
        def ask(): t = time.perf_counter(); done.append((C.mark(1), time.perf_counter() - t))
        def emptied():
            made.emptied = lambda: None; t = threading.Thread(target=ask); t.start(); n = time.perf_counter() + 1
            while not made.line and time.perf_counter() < n: time.sleep(.001)
            asks.set(); took.append(t)
        made.emptied = emptied; made.says(2); asks.wait(2); took[-1].join(); took[-1] = done[0]
    check("a question that comes while the listener is just emptying its line is answered at once", all(m and s < .3 for m, s in took), took)

    # many readers, and a window that changes all the time: nobody gets what was there before he asked
    stop, wrong, asked, again = time.perf_counter() + 1.5, [], [], []; shows["text"] = 0
    def changes_():
        while time.perf_counter() < stop:
            shows["text"] += 1; made.says(random.choice((1, 11, 3, 31))); shows["told"] = shows["text"]; time.sleep(random.random() * .004)
    def reads():
        while time.perf_counter() < stop:
            w, was = Seen(), shows.get("told", 0); w.recent(); asked.append(1); again.append(w.reads)
            if w.text < was: wrong.append((was, w.text))
    crowd = [threading.Thread(target=x) for x in (changes_, reads, reads, reads)]; [t.start() for t in crowd]; [t.join() for t in crowd]
    check(f"asked {len(asked)} times by three at once while it changes, read {sum(again)} times: never what was there before", asked and not wrong and sum(again) < len(asked), wrong[:5])

    # what uses it
    dialog = dict(snapshot_id="s", window_title="Files", app_name="x.exe", tree_markdown='- Window "Files"\n  - Text "Delete 40 files for good?"\n  - [0] Button "OK"', elements=[dict(element_index=0, role="Button", label="OK", frame=None)])
    hands = type("H", (), dict(call=lambda s, tool, **a: dict(ok=True, data=dialog, text="")))(); pilot.Window(hands, 7, 5).read(); w = pilot.Window(hands, 7, 5); held = w.still(4)
    check("a dialog that was read ahead: the question beside its OK is known as well", held and "Delete 40 files" in w.around(0)[0], (held, w.around(0)))
    P = page.Page(None, 7, 6); looks = []; P.coming, P.body, P.title, P.url = lambda: False, [1, 2, 3], "t", "u"; made.SendMessageTimeoutW = lambda *a: 0
    def look(): now = time.perf_counter(); looks.append(now); time.sleep(.03); page.Known.of(6).last = (now, None, fresh.frame_of(6), time.perf_counter(), dict(rows={}))        # nothing about it is wrong but that the window did not say whether it changes
    look(); looks.clear(); P.read, P.holds_still = look, lambda was: True; begun = time.perf_counter(); P.settle(2); took = time.perf_counter() - begun
    check("a window that cannot tell whether it changed is looked at until three looks agree, and what it said before never counts", len(looks) >= 3 and looks[-1] - looks[0] > .2 and .3 < took < 1.5, (len(looks), round(took, 2))); del made.SendMessageTimeoutW
    S = object.__new__(digits.Seen); S.at, S.rows, S.frame = dict(window_id=6), {1: 1}, lambda: None; S.still = lambda old: (made.says(6), True)[1]; S.steady = lambda: "read"; modern, page.modern = page.modern, lambda hwnd: True
    S.first(); check("numbers over a page: what changed while the kept reading was taken over is not missed", S.recent() == "read"); page.modern = modern

    # what the rules for short commands have read, the brain is told, and not read once more
    pilot.native.kind = lambda hwnd: "Practice"         # an ordinary program: it does not announce its changes
    class Orders:
        """A program with some buttons. between: what happens right after the first look. half: the driver does not get to the end of it."""
        def __init__(self, between=lambda w: None, half=False): self.looks, self.between, self.half = 0, between, half
        def call(self, tool, **a):
            if tool != "get_window_state": return dict(ok=True, data={}, text="")
            self.looks += 1
            return dict(ok=True, text="", data=dict(snapshot_id=f"s{self.looks}", window_title="Orders", app_name="x.exe", tree_markdown="", elements=[dict(element_index=n, role="Button", label=x) for n, x in enumerate(("Save", "Export", f"Look {self.looks}"))], **(dict(elements_complete=False) if self.half else {})))
    class Brain:
        long, name, slow, short, sees, careful, dropped = 10 ** 9, "b", False, False, False, False, False
        def ask(self, text, feed, picture=None): self.told = text; feed('{"do":"answer","say":"ok"}\n'); return {}
        def drop(self): return True
        def gone(self): return False
        def forgets(self, *a): return False
    class Desk:
        seen, apps, describe = {}, {}, staticmethod(lambda w=None: "")
        def __getattr__(self, name): return lambda *a, **k: None
    def told(said, orders):
        """How often the window was read for this, and which of the looks the brain got."""
        w, b, find = pilot.Window(orders, 7, 9), Brain(), pilot.reflex.find
        def found(*a): got = find(*a); orders.between(w); return got
        pilot.reflex.find = found
        try: pilot.TerpPilot(orders, b, lambda *a: False).run(said, w, 5, Desk())
        finally: pilot.reflex.find = find
        return orders.looks, b.told.count("Look "), f"Look {orders.looks}" in b.told
    check("no short command after all: one look at the window is enough for the rules and the brain", all(told(x, Orders()) == (1, 1, True) for x in ("Show me the late orders.", "Tick lunch.", "Scroll down.")), [told(x, Orders()) for x in ("Show me the late orders.", "Tick lunch.", "Scroll down.")])
    def pressed(w): w.old = True
    def newer(w): pilot.Window(w.hands, 7, 9).read()
    for what, orders in {"something was pressed in it": Orders(pressed), "something was done to it": Orders(lambda w: w.stir()), "it moved": Orders(lambda w: made.box.update({9: (3, 3, 12, 12)})), "it took a while": Orders(lambda w: time.sleep(.3)),
                         "only a part of it was read": Orders(half=True), "somebody else has read it, so its numbers are others now": Orders(newer)}.items():
        looks, _, last = told("Show me the late orders.", orders); check(f"  but it is read again when {what}", looks == 2 + (orders.between is newer) and last, (looks, last)); made.box.pop(9, None)

    # which windows cover all of a browser
    class Front:
        """Windows from the front to the back, each with its place and style. The browser is number 1, at 100, 100 to 900, 700, on a screen of 1000 by 800."""
        def __init__(self, *over, at=(100, 100, 900, 700), below=()): self.all = [*[(n + 2, *x) for n, x in enumerate(over)], (1, at, 0), *[(n + 50, *x) for n, x in enumerate(below)]]
        def one(self, h): return next(x for x in self.all if x[0] == getattr(h, "value", h))
        def GetWindowRect(self, h, to): to._obj.left, to._obj.top, to._obj.right, to._obj.bottom = self.one(h)[1]; return 1
        def GetWindowLongW(self, h, what): return self.one(h)[2]
        def IsWindowVisible(self, h): return 1
        def IsIconic(self, h): return 0
        def EnumWindows(self, visit, _): any(not visit(x[0], 0) for x in self.all)
        def MonitorFromPoint(self, at, how): return 1 if 0 <= at.x < 1000 and 0 <= at.y < 800 else None
    def buried(*over, **k):
        was, page.native.u = page.native.u, Front(*over, **k)
        try: return page.native.buried(1)
        finally: page.native.u = was
    all_, left, right = ((90, 90, 910, 710), 0), ((90, 90, 500, 710), 0), ((500, 90, 910, 710), 0)
    check("a browser is covered by one window over it, or by two side by side", buried(all_) and buried(left, right) and buried(((100, 100, 900, 700), 0)))
    check("  and not when one lies over a part of it, is behind it, or lets the mouse through", not (buried(left) or buried(right) or buried(((300, 300, 600, 500), 0)) or buried(below=[all_]) or buried((all_[0], 0x20)) or buried()))
    check("  only its frame shows, or a part that is off the screen: covered", buried(((90, 90, 880, 710), 0)) and buried(((90, 90, 1000, 710), 0), at=(100, 100, 1400, 700)))

    # a page on which something always changes
    def waited(stood=9.0, stirred=9.0, hand=9.0, url="u", loading=False, rows=9, says="Tom: hello"):
        """What asking for the rest of the page costs: how often it is looked at. The first three: so many seconds ago it came, was worked in, and somebody touched the PC."""
        P, looks, now, was = page.Page(None, 7, 8), [], time.perf_counter(), page.native.untouched
        P.tabs, P.url, P.body = [dict(id=1, selected=True)], "u", [dict(role="Text", label=says) for _ in range(rows)]; P.still, P.loading, P.steady = lambda old: False, lambda: loading, lambda: looks.append(1)
        known = page.Known.of(8); known.stood, known.stirred = ((1, url), now - stood), now - stirred; page.native.untouched = lambda: hand
        try: P.filled(.1)
        finally: page.native.untouched = was
        return len(looks)
    check("a chat goes on on a page that has long been there: nobody waits for it to stand still", waited() == 0, waited())
    check("  but the page is waited for when it has just come, was just worked in, or somebody just used the mouse", waited(stood=1) and waited(stirred=1) and waited(hand=1))
    check("  and when it has another address, is loading or says so, or has next to nothing on it", waited(url="v") and waited(loading=True) and waited(says="Loading...") and waited(rows=3))
    def watched(silent, loading=False, grows=0, rows=9, says="Tom: hello"):
        """A page that he asked about soon after it came: how long is it watched? silent: so many seconds it has announced nothing. grows: so often it gets longer from now on."""
        P, now, was = page.Page(None, 7, 8), time.perf_counter(), (page.native.untouched, page.changes.quiet); left = [grows]
        P.tabs, P.url, P.body = [dict(id=1, selected=True)], "u", [dict(role="Text", label=says) for _ in range(rows)]; P.loading = lambda: loading
        def steady(): time.sleep(.02); left[0] > 0 and P.body.append(P.body[0]); left[0] -= 1
        P.still, P.steady = lambda old: silent > 0, steady; page.Known.of(8).stood = ((1, "u"), now - 1); page.native.untouched, page.changes.quiet = lambda: 0, lambda hwnd: silent + time.perf_counter() - now
        try: P.filled()
        finally: page.native.untouched, page.changes.quiet = was
        return round(time.perf_counter() - now, 2)
    check("a page that has stood still long enough already is not watched for as long again", watched(.5) < .1, watched(.5))
    check("  one that has only been still for a moment is watched for the rest of that time", .1 < watched(.2) < .35, watched(.2))
    check("  and as long as ever when it still announces something, or grows", watched(0) >= .35 and watched(0, grows=3) >= .5, (watched(0), watched(0, grows=3)))
    check("  or when the browser says that it is loading, the page does, or there is next to nothing on it", min(watched(.5, loading=True), watched(.5, says="Loading..."), watched(.5, rows=3)) >= .35, (watched(.5, loading=True), watched(.5, says="Loading..."), watched(.5, rows=3)))
    pilot.native.kind = real
    print(f"{sum(good)}/{len(good)}", flush=True); os._exit(not all(good))


if __name__ == "__main__":
    plain() if "plain" in sys.argv else main()
