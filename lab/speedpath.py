"""Where the time of one typed request goes in our own code. Everything is a stand-in: the AI, the windows, the driver. Nothing opens, nothing is read from this PC's screen.

    python -B lab/speedpath.py            the walk of a request, the waits for a page, the parts asked before the AI, the text that goes out each time
    python -B lab/speedpath.py walk|page|parts|text        one of them

LOOK, LIST, TABS, SOUND and FIRST are what the stand-ins take, in seconds. They are set from the medians in his own logs, not measured here.
"""
import os, sys, tempfile, threading, time
from collections import Counter
from pathlib import Path
from statistics import median
from types import SimpleNamespace as Fake
HERE = Path(__file__).resolve().parent; OWN = Path(tempfile.mkdtemp(prefix="speedpath-"))
os.environ.update(TERPPILOT_SETUP=str(OWN / "none.toml"), TERPPILOT_DATA=str(OWN))          # never the user's own
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import cost, door, fresh, host, page, parts, pc, pilot, reflex

LOOK, LIST, FIRST, LINE = .15, .10, .80, .03       # one reading of a window; the list of windows with their tabs; until the AI's first line; each line after it
SLEEP = time.sleep
now = time.perf_counter
ms = lambda s: round(1000 * s)


class Slept:
    """Counts every time.sleep by the line that asked for it."""
    def __enter__(s): s.rows = Counter(); time.sleep = s.nap; return s
    def __exit__(s, *_): time.sleep = SLEEP
    def nap(s, t):
        f = sys._getframe(1); begun = now(); SLEEP(t)
        s.rows[f"{Path(f.f_code.co_filename).name}:{f.f_lineno}"] += now() - begun
    def told(s): return ", ".join(f"{k} {ms(v)}" for k, v in s.rows.most_common(6) if ms(v) and not k.startswith("speedpath")) or "none"


class Brain:
    name, long, cut, sees, dropped, careful, slow, short = "fake", 160_000, 0, True, False, False, False, True
    def __init__(s, script): s.script, s.asked, s.at = list(script), [], []
    def ask(s, text, on_text=None, picture=None):
        s.asked.append(text); s.at.append(now()); SLEEP(FIRST)
        for line in s.script.pop(0): on_text(line + "\n"); SLEEP(LINE)
        return {}
    def forgets(s, *_): return False
    def drop(s): return True
    def gone(s): return False


def walk():
    """The whole loop of pilot.py with a plain window. Prints when the AI was asked, the first step, the end, and how often each slow thing was done."""
    cost.pretend(); tick = '{"do":"click","id":2}'; say = '{"do":"answer","say":"Fine."}'
    for name, script in (("one answer, step and end together", [[tick, say]]), ("a look between, so two answers", [[tick, '{"do":"look"}'], [say]])):
        times = []
        for _ in range(3):
            count = Counter(); world = cost.Desk(12, "Guest list"); w = world.window(); b = Brain(script)
            read, w.read = w.read, lambda *a, **k: (count.update(["look"]), SLEEP(LOOK), read(*a, **k))[-1]
            d = cost.screen("Guest list", "guests.exe"); listing = d.describe; d.describe = lambda w=None: (count.update(["list"]), SLEEP(LIST), listing(w))[-1]
            l = pilot.TerpPilot(world, b, lambda *a: False); l.reflex, l.onward = lambda *a, **k: None, lambda *a: ""; first = []
            def act(step, *_, **__): first.append(now()); world.change(1); l.steps.append(dict(do="click", id=2, ms=5))
            l.act = act
            with Slept() as slept:
                t = now(); r = l.run("Move the guest from Rome to the next free table", w, 5, d, []); end = now()
            if r["status"] != "answer": raise RuntimeError(r)
            times.append((b.at[0] - t, first[0] - t, end - t))
        asked, acted, over = (ms(median(x)) for x in zip(*times))
        ai = ms(len(b.asked) * FIRST)
        print(f"{name}: AI asked at {asked}, first step at {acted}, over at {over} ms. Of that {ai} is the AI's first lines. Done one after the other: {dict(count)}. Sleeps: {slept.told()}")
        print("   laps:", l.clock)


def paged(busy, turns=None):
    """A page as page.py sees it. busy: something on it announces a change all the time, a clock or a video."""
    p = page.Page.__new__(page.Page); p.at, p.url, p.title, p.asks = dict(window_id=987654, pid=1), "https://a.example/", "A", ""
    p.body = [dict(id=i, role="Hyperlink", label=f"Row {i}", value="", at=(0, i, 9, i + 1), enabled=True, selected=None) for i in range(200)]
    p.rows, p.left, p.canvas, p.blind, p.tabs = {}, None, None, False, []; p.looks = 0
    def read(): p.looks += 1; SLEEP(turns or .05); return p
    p.read, p.coming, p.loading, p.still = read, lambda: False, lambda: False, lambda *a: not busy
    return p


def pages():
    """What settle() and outdated() wait when nothing that matters changed. The page itself is a stand-in, the waiting is the real code."""
    kept = fresh.changes.mark, fresh.changes.quiet; u, page.u = page.u, Fake(IsWindow=lambda h: True); known = page.Known.of(987654)
    try:
        for name, busy in (("a calm page", False), ("a page where something always moves", True)):
            began, n = now(), [0]; known.lively, known.stirred, known.last = -99.0, now(), None
            fresh.changes.quiet = lambda h: .005 if busy else now() - began
            def mark(h): n[0] += busy; return 1, n[0]
            fresh.changes.mark = mark
            p = paged(busy); t = now(); p.settle(); print(f"{name}: settle() after a step {ms(now() - t)} ms, {p.looks} looks")
            p = paged(busy); known.lively = -99.0; known.stirred = now() - 2; was = p.gist(); mark(0); t = now()
            old = p.outdated(was, False, now() - 5, lambda: None); print(f"{name}: outdated() before the first step {ms(now() - t)} ms, {p.looks} looks, says {old}")
            t = now(); p.read(); same = p.gist()[1:] == was[1:]; print(f"{name}: one look and a comparison instead {ms(now() - t)} ms, the same: {same}")
    finally: (fresh.changes.mark, fresh.changes.quiet), page.u = kept, u; page.Known.windows.pop(987654, None)


def rounds():
    """The real rules for short commands and the way through door.py, and the wait for what is playing."""
    texts = ["scroll down", "open youtube", "pause", "next tab", "move the guest from rome to the next free table", "write a short thank you note to the harbour office"]
    for what, f in (("reflex.plain and smooth", lambda t: reflex.plain(reflex.smooth(t))), ("reflex.several", lambda t: reflex.several(t, Fake()))):
        for t in texts: f(t)
        took = []
        for t in texts:
            a = now(); f(t); took.append(now() - a)
        print(f"{what}: {1000 * median(took):.2f} ms in the middle, {1000 * max(took):.2f} at most")
    h = Fake(addons={f"p{i}": Fake(quick=lambda *a: None, on=lambda: False) for i in range(45)}, push=lambda **k: None, log=lambda *a, **k: None)
    for what, f in (("door.ask of one part", lambda: door.ask(h, "p1", "on")), ("door.each of 45 parts that know nothing", lambda: door.each(h, "quick", "x", None))):
        f(); took = []
        for _ in range(200): a = now(); f(); took.append(now() - a)
        print(f"{what}: {1000 * median(took):.2f} ms")
    class Mute(pc.Player):
        def ask(s, what, wait=5): SLEEP(.7); s.silent = time.monotonic(); raise pc.Trouble("no answer")
    p = Mute(); a = now(); p.glance(); first = now() - a; SLEEP(.5); a = now(); p.glance(); soon = now() - a
    p.silent = time.monotonic() - 61; a = now(); p.glance(); print(f"what is playing, from a service that never answers: {ms(first)} ms, {ms(soon)} within a minute, {ms(now() - a)} after a minute")
    p = Mute(); p.last = time.monotonic(), dict(title="x"); a = now(); p.glance(); print(f"   the same with an answer from a moment ago in hand: {ms(now() - a)} ms")


def text():
    """How much is sent, in characters."""
    told, talks = cost.measure(); print("instructions, once in a conversation:", {k: v for k, v in told.items()})
    for (name, slow), asked in talks.items():
        if slow: continue
        for n, p in enumerate(asked[:4]):
            row = cost.split(p); print(f"{name}, question {n + 1}: {len(p):6} characters, {cost.again(p, asked[:n]):6} of them sent before;", ", ".join(f"{k} {v}" for k, v in row.most_common(5)))


ALL = dict(walk=walk, page=pages, parts=rounds, text=text)
if __name__ == "__main__":
    for name in sys.argv[1:] or ALL:
        print(f"\n== {name}"); ALL[name]()
    sys.stdout.flush(); os._exit(0)
