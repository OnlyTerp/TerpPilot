"""A wait behind an answer that nobody needs: a page that shows the same as before need not stand still first.

    python lab/onelook_test.py                      stand-ins. No window, nothing is read from this PC's screen
    python lab/onelook_test.py times                how long each takes, with the same stand-ins
    python lab/aside.py lab/onelook_test.py page    in Chrome: a page that moves all the time and one that turns into another
"""
from here import LAB, ROOT
import os, sys, tempfile, threading, time
from pathlib import Path
from statistics import median
from types import SimpleNamespace as Fake
OWN = Path(tempfile.mkdtemp(prefix="onelook-")); os.environ.update(TERPPILOT_SETUP=str(OWN / "none.toml"), TERPPILOT_DATA=str(OWN))
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import fresh, page, speedpath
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
    finally: page.SET_IN = slow; s.tab.close(); lab.lc.stop(); h.close()


def times():
    t = sorted(1000 * Moving().go()[1] for _ in range(9)); print(f"a page that always moves, before the first step: {t[4]:.0f} ms ({t[0]:.0f} to {t[-1]:.0f})")


if os.environ.get("TERPPILOT_LAB") == "hidden" and "page" not in sys.argv: sys.argv.append("page")
if __name__ == "__main__":
    if "page" in sys.argv: in_chrome()
    elif "times" in sys.argv: times()
    else: looks()
    print("all good" if not bad else f"{len(bad)} wrong: {bad}"); sys.stdout.flush(); os._exit(bool(bad))
