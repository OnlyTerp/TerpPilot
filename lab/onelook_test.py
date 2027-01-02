"""Three waits before and behind an answer that nobody needs: a page that shows the same as before need not stand still first, the list of windows is made while the window is read, and the window is read while he types.

    python lab/onelook_test.py                      stand-ins. No window, nothing is read from this PC's screen
    python lab/onelook_test.py times                how long each takes, with the same stand-ins
    python lab/aside.py lab/onelook_test.py page    in Chrome: a page that moves all the time, one that turns into another, and one that was read ahead
"""
from here import LAB, ROOT
import os, sys, tempfile, threading, time
from pathlib import Path
from statistics import median
from types import SimpleNamespace as Fake
OWN = Path(tempfile.mkdtemp(prefix="onelook-")); os.environ.update(TERPPILOT_SETUP=str(OWN / "none.toml"), TERPPILOT_DATA=str(OWN))
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import cost, desktop, fresh, page, pilot, speedpath
now, bad = time.perf_counter, []


def check(what, ok, seen=""):
    print("PASS" if ok else "FAIL", what, "" if ok else seen, flush=True)
    bad.append(what) if not ok else None


# ---- one look before an answer is used
class Moving:
    """A page on which something announces a change all the time. turn: what happens to it at which look."""
    def __init__(self, turn=None, at=1, loading=False, stirred=9, idle=False, since=5, lively=False):
        self.turn, self.at, self.busy, self.stirred, self.idle, self.since, self.lively = turn, at, loading, stirred, idle, since, lively
    def go(self):
        kept, known = (fresh.changes.mark, fresh.changes.quiet, page.u), page.Known.of(987654); n = [0]
        fresh.changes.quiet, page.u = lambda h: .005, Fake(IsWindow=lambda h: True)
        def mark(h): n[0] += 1; return 1, n[0]
        fresh.changes.mark = mark
        try:
            p = speedpath.paged(True); p.loading = lambda: self.busy; plain = p.read; known.last = None
            def read():
                if p.looks + 1 == self.at and self.turn: self.turn(p)
                return plain()
            p.read = read; known.lively, known.stirred = now() if self.lively else -99.0, now() - self.stirred; was = p.gist(); t = now()
            return p.outdated(was, self.idle, now() - self.since, lambda: None), now() - t, p.looks
        finally: (fresh.changes.mark, fresh.changes.quiet, page.u) = kept; page.Known.windows.pop(987654, None)


def other(p): p.body = [dict(r, label=f"Seat {i}") for i, r in enumerate(p.body)]
def clock(p): p.body = [dict(p.body[0], label=f"Row {time.perf_counter_ns()}"), *p.body[1:]]
def button(p): p.body = [*p.body, dict(p.body[0], id=999, label="Really delete?")]
def moved(p): p.url = "https://a.example/other"


def looks():
    old, took, n = Moving().go(); check("a page that moves and shows the same: one look", (old, n) == (False, 1) and took < .25, (old, took, n))
    old, took, n = Moving(clock).go(); check("so does one with a clock on it", (old, n) == (False, 1), (old, took, n))
    for what, turn in (("another page", other), ("another address", moved)): check(f"{what}: the answer is not used", Moving(turn).go()[0] is True)
    check("a question that has just come up, soon after a step: the answer is not used", Moving(button, since=1.5).go()[0] is True)
    old, took, n = Moving(other, at=2, stirred=.4, since=.4).go(); check("right after a step it still has to stand still first, because the change can follow a moment later", old is True and n > 1, (old, took, n))
    old, took, n = Moving(other, at=2, loading=True).go(); check("and so does one that is loading", old is True and n > 1, (old, took, n))
    old, took, n = Moving(idle=True, since=.7).go(); check("when nothing had come of the step, the page still gets its second", old is False and took > .28, (old, took, n))
    old, took, n = Moving(other, at=2, idle=True, since=.2).go(); check("and what comes in it counts", old is True, (old, took, n))


# ---- the list of windows beside the look
def request(during=None, listing=None, look=None, tell=None):
    """One request with stand-ins, up to the first question. Gives when it was put, and what it said."""
    world = cost.Desk(12, "Guest list"); w = world.window(); b = speedpath.Brain([['{"do":"answer","say":"Fine."}']]); read = w.read
    w.read = lambda *a, **k: (time.sleep(speedpath.LOOK if look is None else look), during and during(), read(*a, **k))[-1]
    d = cost.screen("Guest list", "guests.exe"); plain = d.describe
    d.describe = lambda w=None: (time.sleep(speedpath.LIST), listing(plain(w)) if listing else plain(w))[-1]; tell and tell(d)
    l = pilot.TerpPilot(world, b, lambda *a: False); l.reflex, l.onward = lambda *a, **k: None, lambda *a: ""
    t = now(); r = l.run("Move the guest from Rome to the next free table", w, 5, d, []); return b.at[0] - t if b.at else 0, b.asked[0] if b.asked else "", r


def beside():
    cost.pretend(); request()
    took, text, _ = min((request() for _ in range(4)), key=lambda x: x[0]); check("the list is made while the window is read", took < speedpath.LOOK + .7 * speedpath.LIST, took); check("and is in the question", "Open windows:" in text, text[-300:])
    took, text, _ = request(look=0); check("a list that takes longer than the look is waited for", "Open windows:" in text and took > .9 * speedpath.LIST, took)
    n = []
    def once(x):
        n.append(1)
        if len(n) == 1: raise pilot.Stop("the driver was just being started")
        return x
    text = request(listing=once)[1]; check("one that failed is made again", "Open windows:" in text and len(n) == 2, (n, text[-200:]))
    hidden, was, titles = set(), pilot.privacy.names.shut, []
    pilot.privacy.names.shut = lambda hwnd, url=None: "private" if hwnd in hidden else None
    def listed(d): d.listed = [], [dict(window_id=71)], 0.0
    def told(x): titles.append(1); return x + ("\n(private)" if 71 in hidden else "\nMy secret diary")
    try: text = request(during=lambda: hidden.add(71), listing=told, tell=listed)[1]
    finally: pilot.privacy.names.shut = was
    check("the look showed that a window is private: a title from before that is not sent", "secret diary" not in text and "(private)" in text and len(titles) == 2, (titles, text[-200:]))


# ---- read while he types
class Ahead:
    """The desktop that is watched, with everything of Windows made up."""
    def __init__(self, web=True, shut=False, idle=True, kind="CabinetWClass"):
        self.reads, self.lists = [], []; d = self.d = object.__new__(desktop.Desktop); d.front, d.eager, d.apps, d.spoke, d.next, d.ahead, d.hands = 5, False, {}, 0.0, 0.0, threading.Lock(), None
        d.look = d.notice = d.warm = lambda *a: None; d.windows = lambda *a: self.lists.append(1); d.shy = lambda h: shut; d.idle, d.talking = lambda: idle, lambda: False
        me = self
        class Page:
            TELL = desktop.Window.TELL
            def __init__(self, *a): pass
            def recent(self, old=4): me.reads.append(threading.current_thread())
        self.fakes = [(desktop.page, "Page", Page), (desktop, "Window", Page), (desktop.page, "modern", lambda h: web), (desktop.native, "kind", lambda h: kind), (desktop.native, "table", lambda h: 0), (desktop, "owner", lambda h: 1), (desktop.changes, "quiet", lambda h: 9)]
    def watch(self, *typing):
        kept = [(m, k, getattr(m, k)) for m, k, _ in self.fakes]
        for m, k, v in self.fakes: setattr(m, k, v)
        try:
            for on in typing:
                self.d.typing = lambda: on
                self.d.watch_once(); [t.join(2) for t in self.reads]; time.sleep(.02)
        finally:
            for m, k, v in kept: setattr(m, k, v)
        return len(self.reads), len(self.lists)


def ahead():
    check("nobody types: nothing is read", Ahead().watch(False, False) == (0, 0))
    check("he types: the page and the list of windows are read", Ahead().watch(True) == (1, 1))
    check("and Explorer", Ahead(web=False).watch(True) == (1, 1))
    check("not a program that does not say when it changes, because that reading could not be used", Ahead(web=False, kind="Notepad").watch(True)[0] == 0)
    check("not Explorer while a job works in it", Ahead(web=False, idle=False).watch(True)[0] == 0)
    check("a private window is not read", Ahead(shut=True).watch(True, True)[0] == 0)
    check("nor in the moment after he stopped typing", Ahead(shut=True).watch(True, False, False)[0] == 0)
    import app
    s = object.__new__(app.Session); s.drafting, s.drafted, s.mode, s.active = True, now(), "", None
    typing = lambda: app.Session.grows(s)
    check("words grow on the bar", typing()); s.drafted = now() - 3; check("a draft that was left there is no typing", not typing())
    s.drafted = now(); s.mode = "hold"; check("nor is it while he talks to somebody else", not typing()); s.mode, s.active = "", "x"; check("nor while a request runs", not typing())


# ---- the same in Chrome
def in_chrome():
    from hands import Hands
    import pages as lab
    h = Hands("onelook"); h.call("set_agent_cursor_enabled", enabled=False); s = lab.Site(h); slow = page.SET_IN
    fill = "document.body.innerHTML=Array.from({length:150},(_,i)=>`<p>Ship ${i} <button>Call ${i}</button></p>`).join('')+'<button id=c>0 seconds</button>';"
    tick = "document.body.prepend(c);clearInterval(window.t);window.t=setInterval(()=>{c.textContent=parseInt(c.textContent)+1+' seconds'},60)"
    def one(set_in, then="", wait=0.0):
        page.SET_IN = set_in; g = page.Page(h, s.pid, s.hwnd); g.app = lab.APP; g.read(); known = page.Known.of(s.hwnd); known.lively, known.stirred, was = -99.0, now() - 9, g.gist()
        if then: s.js(then)
        time.sleep(wait or .1); t = now(); old = g.outdated(was, False, now() - 5, lambda: None); return old, 1000 * (now() - t)
    try:
        s.show("arrived.html"); s.js(fill + tick); time.sleep(1); took = {1e9: [], slow: []}; said = []
        for _ in range(12):
            for set_in in took: old, t = one(set_in); took[set_in].append(t); said.append(old)
        a, b = took[1e9], took[slow]; print(f"before the first step, a page with a counter: {median(a):.0f} ms ({min(a):.0f} to {max(a):.0f}) when it has to stand still, {median(b):.0f} ms ({min(b):.0f} to {max(b):.0f}) with one look")
        check("the answer is used either way", not any(said), said); check("and one look is quicker", median(b) < .6 * median(a), (a, b))
        turn = "clearInterval(window.t);document.body.innerHTML='<h1>Sign in</h1><input aria-label=Name><button>Go</button>';1"; right = 0
        for _ in range(6): s.js(fill + tick); time.sleep(.5); right += one(slow, turn, .6)[0]
        check("another page that came up meanwhile is noticed", right == 6, right)
        s.js("clearInterval(window.t);" + fill); time.sleep(1.5); page.Known.of(s.hwnd).stirred = now() - 9; d = object.__new__(desktop.Desktop); d.hands, d.spoke, d.next, d.ahead, d.front, d.shy = h, 0.0, 0.0, threading.Lock(), s.hwnd, lambda x: False; cold, warm = [], []
        for _ in range(12):
            page.Known.of(s.hwnd).last = None; g = page.Page(h, s.pid, s.hwnd); t = now(); g.recent(); cold.append(1000 * (now() - t)); page.Known.of(s.hwnd).last = None
            d.next = 0; d.prepare(s.hwnd, True); time.sleep(.6); g = page.Page(h, s.pid, s.hwnd); t = now(); g.recent(); warm.append(1000 * (now() - t))
        print(f"the first look of a request: {median(cold):.0f} ms ({min(cold):.0f} to {max(cold):.0f}) without, {median(warm):.0f} ms ({min(warm):.0f} to {max(warm):.0f}) when it was read while he typed"); check("read ahead is quicker", median(warm) < .5 * median(cold), (cold, warm))
        d.next = 0; d.prepare(s.hwnd, True); time.sleep(.6); s.js("document.querySelector('button').textContent='Changed'"); time.sleep(.3); g = page.Page(h, s.pid, s.hwnd); g.recent(); check("what changed after that is seen", any(r["label"] == "Changed" for r in g.body), [r["label"] for r in g.body][:4])
        s.js("clearInterval(window.t);document.body.innerHTML=Array.from({length:900},(_,i)=>`<span style='display:inline-block;font-size:9px'>Ship ${i} <a href=#${i}>Log ${i}</a> <button>Call ${i}</button></span>`).join('')"); time.sleep(1.5)
        d = desktop.Desktop(h, only={s.pid}); d.watching = False; time.sleep(.5); after, beside, list_ = [], [], []
        def listed(): d.listed = [], [], 0.0; t = now(); d.describe(g); list_.append(1000 * (now() - t))
        for n in range(24):
            page.Known.of(s.hwnd).last = None; g = page.Page(h, s.pid, s.hwnd); t = now()
            if n % 2: g.read(); listed(); after.append(1000 * (now() - t))
            else: x = threading.Thread(target=listed); x.start(); g.read(); x.join(); beside.append(1000 * (now() - t))
        print(f"a full page and the list of windows: {median(after):.0f} ms ({min(after):.0f} to {max(after):.0f}) one after the other, {median(beside):.0f} ms ({min(beside):.0f} to {max(beside):.0f}) side by side; the list {median(list_):.0f} ms"); check("side by side is quicker", median(beside) < median(after), (after, beside))
    finally: page.SET_IN = slow; s.tab.close(); lab.lc.stop(); h.close()


def times():
    cost.pretend(); request(); t = sorted(1000 * request()[0] for _ in range(9)); print(f"AI asked after {t[4]:.0f} ms ({t[0]:.0f} to {t[-1]:.0f})")
    t = sorted(1000 * Moving().go()[1] for _ in range(9)); print(f"a page that always moves, before the first step: {t[4]:.0f} ms ({t[0]:.0f} to {t[-1]:.0f})")


def teamchat_inside_missing_unread():
    import teamchat
    chat = teamchat.Teamchat(Fake(order="what did I miss in design"))
    unread_conv = teamchat.Conv("design", "channel", {"id": 1}, unread=True)
    open_view = Fake(here=teamchat.Here("general", "channel", "Acme"), list=[unread_conv], messages=[], me=lambda: "Me")
    design_msg = teamchat.Message("Ana", "10:00", [], "Please review the mockup", [], "design", False)
    design_view = Fake(here=teamchat.Here("design", "channel", "Acme"), list=[unread_conv], messages=[design_msg], me=lambda: "Me")
    chat.view = lambda app, w: open_view
    chat.open = lambda app, w, place, kind="": (design_view, dict(was=open_view.here, unread=True))
    chat.leave = lambda app, w, went: None
    seen = []
    chat.reader = lambda app, ask, data, me="": seen.append(data) or "ok"
    # Case 1: overview() returns empty list (neither Unread nor Mentions loaded)
    chat.overview = lambda app, w: ("Me", [], lambda: None)
    try:
        chat.inside({}, "slack", Fake(), "design")
        empty_ok = len(seen) == 1 and "Please review the mockup" in seen[0]
    except IndexError as e:
        empty_ok = False; seen.append(repr(e))
    check("teamchat.inside falls back cleanly when overview returns no sections", empty_ok, seen)
    # Case 2: overview() returns only Mentions (already read), not Unread
    seen.clear()
    old_mention = teamchat.Message("Bob", "yesterday", [], "Already read ping", [], "design", False)
    chat.overview = lambda app, w: ("Me", [("Mentions of him, also read ones", [old_mention])], lambda: None)
    chat.inside({}, "slack", Fake(), "design")
    mentions_ok = len(seen) == 1 and "Already read ping" not in seen[0] and "Please review the mockup" in seen[0]
    check("teamchat.inside does not treat Mentions as Unread when Unread section is missing", mentions_ok, seen)


if os.environ.get("TERPPILOT_LAB") == "hidden" and "page" not in sys.argv: sys.argv.append("page")
if __name__ == "__main__":
    if "page" in sys.argv: in_chrome()
    elif "times" in sys.argv: times()
    else: looks(); beside(); ahead(); teamchat_inside_missing_unread()
    print("all good" if not bad else f"{len(bad)} wrong: {bad}"); sys.stdout.flush(); os._exit(bool(bad))
