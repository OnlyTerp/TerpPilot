"""Who may touch what while several pairs of hands work at once: src/leases.py and the places that ask it.

    python lab/leases_test.py              rules, places, 500 random runs with the gate, some without it
    python lab/leases_test.py runs 2000    only the random runs, that many

No window, no clipboard and no key of this PC is touched: Windows is a stand-in here. The same on a real desktop: lab/leases_real_test.py, on a guest.
"""
import contextlib
import random
import sys
import threading
import time
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import leases                                                       # noqa: E402
from leases import CLIPBOARD, FRONT, Taken                         # noqa: E402

bad = []


def check(what, good, more=""):
    print(("ok   " if good else "FAIL ") + what + (f"  {more}" if more and not good else ""))
    good or bad.append(what)


class Desk:
    """A desktop: window -> (thread, what it belongs to, is it only a menu or a loose box)."""

    def __init__(self, windows):
        self.windows, self.up, self.ticks, self.at, self.down, self.copies = dict(windows), None, 0, (0, 0), False, 1

    def root(self, hwnd):
        while (of := self.windows.get(hwnd, (0, 0, 0))[1]):
            hwnd = of
        return hwnd

    def thread(self, hwnd):
        return self.windows.get(hwnd, (0, 0, 0))[0]

    def loose(self, hwnd):
        return bool(self.windows.get(hwnd, (0, 0, 0))[2])

    def front(self):
        return self.up

    def tick(self):
        return self.ticks

    def idle(self):
        return 99.0

    def cursor(self):
        return self.at

    def pressed(self):
        return self.down

    def board(self):
        return self.copies

    def types(self, hwnd):
        """He types there."""
        self.up, self.ticks = hwnd, self.ticks + 1


def table(windows=None, clock=time.monotonic):
    t = leases.HERE = leases.Leases(Desk(windows or {n: (n * 10, 0, 0) for n in range(1, 9)}), clock)
    return t


class Mate:
    """A thread that works as somebody and does what it is told, one thing after the other."""

    def __init__(self, t, name, **more):
        self.t, self.name, self.todo, self.did = t, name, [], []
        self.turn, self.up, self.over = threading.Semaphore(0), threading.Event(), False
        self.thread = threading.Thread(target=self.run, args=(more,), daemon=True)
        self.thread.start()
        self.up.wait(5)

    def run(self, more):
        with self.t.join(self.name, **more) as self.member:
            self.up.set()
            while True:
                self.turn.acquire()
                f, out, done = self.todo.pop(0)
                if f is None:
                    break
                try:
                    out.append(f())
                except BaseException as e:
                    out.append(e)
                done.set()

    def start(self, f):
        out, done = [], threading.Event()
        self.todo.append((f, out, done))
        self.turn.release()
        return lambda wait=5: out[0] if done.wait(wait) else "still waiting"

    def does(self, f, wait=5):
        return self.start(f)(wait)

    def ends(self):
        self.start(None)
        self.thread.join(5)


def said(x, *words):
    return isinstance(x, Exception) and all(w in str(x) for w in words)


# ---- the rules ------------------------------------------------------------------------
def rules():
    t = table()
    check("nobody at work: nothing is asked and nothing runs", t.crew == 0 and leases.need(1) is None and not t.held and not [x for x in threading.enumerate() if x.name == "whose-window"])
    a, b = Mate(t, "blue"), Mate(t, "coral")
    check("a mate gets its window at the first step", a.does(lambda: leases.need(1)) is None and t.who(("window", 1)) == "Blue")
    leases.WAIT = .1
    check("another one does not, and hears who has it", said(b.does(lambda: leases.need(1)), "Blue"))
    check("TerpPilot itself does not either", said(raised(lambda: leases.need(1)), "Blue"))
    check("a dialog of that window belongs to it", said(with_window(t, 11, (99, 1, 0), lambda: b.does(lambda: leases.need(11))), "Blue"))
    check("so does a menu without an owner of the same program", said(with_window(t, 12, (10, 0, 1), lambda: b.does(lambda: leases.need(12))), "Blue"))
    check("a window of its own in the same program is another thing", with_window(t, 13, (10, 0, 0), lambda: b.does(lambda: leases.need(13))) is None)
    a.ends()
    check("at the end of a mate its window is free", b.does(lambda: leases.need(1)) is None and t.who(("window", 1)) == "Coral")
    b.ends()
    check("after the last one it is quiet again", t.crew == 0 and until(lambda: not [x for x in threading.enumerate() if x.name == "whose-window"]))

    t = table()
    a, b, d = (Mate(t, x) for x in ("blue", "coral", "green"))
    hold = a.does(lambda: t.take(None, FRONT, CLIPBOARD))
    one = b.start(lambda: t.take(None, CLIPBOARD, FRONT, wait=5))
    time.sleep(.1)
    two = d.start(lambda: t.take(None, CLIPBOARD, wait=5))
    time.sleep(.1)
    check("all or none: who waits for two things holds neither", t.who(CLIPBOARD) == t.who(FRONT) == "Blue")
    hold.release()
    got = one()
    check("the one that asked first gets it first", isinstance(got, leases.Hold) and two(.15) == "still waiting", got)
    got.release()
    check("and then the next", isinstance(two(), leases.Hold))
    for x in (a, b, d):
        x.ends()

    t = table()
    a, b = Mate(t, "blue"), Mate(t, "coral")
    a.does(lambda: t.take(None, ("window", 1), stay=True)), b.does(lambda: t.take(None, ("window", 2), stay=True))
    one, begun = a.start(lambda: t.take(None, ("window", 2), wait=5)), time.monotonic()
    time.sleep(.1)
    two = b.does(lambda: t.take(None, ("window", 1), wait=5))
    check("two that wait for each other: the second is told at once", said(two, "Blue", "waits for something of yours") and time.monotonic() - begun < 1, two)
    b.ends()
    check("and the first goes on when that one is over", isinstance(one(), leases.Hold))
    a.ends()

    now = [100.0]
    t = table(clock=lambda: now[0])
    a, b = Mate(t, "blue"), Mate(t, "coral")
    a.does(lambda: leases.need(1))
    now[0] += leases.LONG + 1
    check("what nobody used for its time is free", b.does(lambda: leases.need(1)) is None)
    check("and the late one hears that before its next step", said(a.does(lambda: leases.need(1)), "somebody else"))
    inside, go = threading.Event(), threading.Event()

    def slow():
        with t.step(3):
            inside.set()
            go.wait(5)
        return "done"
    late = a.start(slow)
    inside.wait(5)
    now[0] += leases.LONG + 1
    check("an effect that is going on is never cut in two, however long it takes", said(b.does(lambda: raise_after(lambda: t.take(None, ("window", 3), wait=0))), "Blue"))
    t.free("blue")
    check("stop: the rest of what it has is free at once, that window only after the effect", said(b.does(lambda: t.take(None, ("window", 3), wait=0)), "Blue"))
    go.set()
    check("then it is free", late() == "done" and isinstance(b.does(lambda: t.take(None, ("window", 3), wait=1)), leases.Hold))
    check("nothing more is done in its name", said(a.does(lambda: leases.need(4)), "stopped"))
    a.ends()
    again = Mate(t, "blue")
    check("a new one of that name is another one", again.does(lambda: leases.need(4)) is None)
    hung, go = Mate(t, "green"), threading.Event()
    late = hung.start(lambda: (go.wait(20), leases.need(5))[1])
    for x in "blue", "coral", "green":
        t.free(x)
    t.free("green")
    check("one that hangs for ever after stop is no work and no watching any more", t.at_work() == 0 and until(lambda: not t.watcher.is_alive()))
    go.set()
    check("and when it wakes up after all, it still may do nothing", said(late(), "stopped"))
    hung.ends()
    again.ends(), b.ends()

    t = table()
    b = Mate(t, "coral")

    def dies():
        threading.current_thread().crew = m = leases.Member("blue", thread=threading.current_thread())
        t.take(m, ("window", 1), FRONT, stay=True)
    x = threading.Thread(target=dies)
    x.start(), x.join()
    check("one whose thread is gone holds nothing", isinstance(b.does(lambda: t.take(None, ("window", 1), FRONT, wait=1)), leases.Hold))
    b.ends()

    t = table()
    t.desk.up = 2
    a = Mate(t, "blue")
    check("what is in front when they begin is his", said(a.does(lambda: leases.need(2)), "the user is working"))
    t.desk.types(5), time.sleep(.25), t.desk.types(5)
    check("the window he types in is his", said(a.does(lambda: leases.need(5)), "the user is working"))
    leases.USING, was = .3, leases.USING
    t.desk.types(6), time.sleep(.45)
    check("a while after he has left it, it is not", a.does(lambda: leases.need(5)) is None)
    check("unless he named it", a.does(lambda: (t.allow(None, 6), leases.need(6))[1]) is None)
    t.touched = t.clock() - 9
    t.desk.up = 7
    time.sleep(.2)
    check("a window that came up by itself is nobody's", a.does(lambda: t.claim(7)) is None and not t.his(8))
    t.desk.up, t.desk.at = 8, (5, 5)
    t.touched = t.clock() - 9
    t.desk.ticks += 1
    time.sleep(.15)
    check("a moving mouse is no work in the window under it", 8 not in t.hands)
    t.away = True
    t.desk.types(3), time.sleep(.2)
    check("what comes while a mate has the front is not his", 3 not in t.hands)
    t.away, t.turns = False, t.turns + 1
    leases.USING = was
    a.ends()

    t = table()
    a = Mate(t, "blue")
    out = []
    a.does(lambda: threading.Thread(target=leases.bound(lambda: out.append(leases.me().name))).start())
    until(lambda: out)
    import door
    a.does(lambda: door.Round([("x", "x", lambda: out.append(leases.me().name), 1)], {}).wait(2))
    check("helpers of a mate work in its name", out == ["Blue", "Blue"], out)
    a.ends()


def raised(f):
    try:
        return f()
    except Exception as e:
        return e


def raise_after(f):
    return raised(f)


def with_window(t, n, what, f):
    t.desk.windows[n] = what
    return f()


def until(f, wait=3):
    end = time.monotonic() + wait
    while not f() and time.monotonic() < end:
        time.sleep(.01)
    return bool(f())


# ---- the places that ask ----------------------------------------------------------------
def places():
    import borrow
    import chords
    import desktop
    import hands
    import native
    import page
    import physical
    import pilot
    import went
    t = table()
    leases.WAIT = .1
    a, b = Mate(t, "blue"), Mate(t, "coral")
    a.does(lambda: leases.need(1))
    sent = []
    h = hands.Hands.__new__(hands.Hands)
    h.pass_on = lambda tool, **args: sent.append(tool) or dict(ok=True, text="", data={}, ms=0, image=None)
    call = lambda who, tool, hwnd: who.does(lambda: h.call(tool, window_id=hwnd, pid=1))
    r = call(b, "click", 1)
    check("the driver is not asked to press in another one's window", not r["ok"] and "Blue" in r["text"] and not sent, r)
    check("it is in one's own", call(a, "click", 1)["ok"] and sent == ["click"])
    check("reading is free", call(b, "get_window_state", 1)["ok"])
    sent.clear()
    r = [call(b, x, 2) for x in ("bring_to_front", "invoke_menu")]
    check("a mate does not bring a window to the front outside of its moment", not any(x["ok"] for x in r) and not sent, r)
    L = pilot.TerpPilot(h, None, lambda *_: sent.append("asked") or True)
    win = types.SimpleNamespace(at=dict(window_id=1, pid=1), app="x", title="", rows={}, text="")
    r = b.does(lambda: L.act(dict(do="click", id=1), win))
    check("a step there stops before anything is read, asked or sent", isinstance(r, pilot.Stop) and "Blue" in str(r) and not sent, repr(r))
    check("check() ends whoever is over", b.does(L.check) is None and (t.free("coral"), isinstance(b.does(L.check), pilot.Halt))[1])
    b.ends()
    b = Mate(t, "coral")
    P = page.Page.__new__(page.Page)
    P.at = dict(window_id=1)
    real, posted = (page.u.PostMessageW, chords.u.PostMessageW), []
    chords.u.PostMessageW = page.u.PostMessageW = lambda *x: posted.append(x) or 1
    try:
        r = [b.does(lambda: P.tap(5, 5)), b.does(lambda: P.chord("ctrl+a")), b.does(lambda: P.put({}, "x")), b.does(lambda: chords.post(1, 0x100, 65, 0))]
    finally:
        page.u.PostMessageW, chords.u.PostMessageW = real
    check("no press and no key in another one's page, also below the planner", all(said(x, "Blue") for x in r) and not posted, r)
    s = physical.Session.__new__(physical.Session)
    check("no real key by a mate outside of its moment", said(b.does(s.__enter__), "moment of its own"))
    D = desktop.Desktop.__new__(desktop.Desktop)
    D.hands, D.at = types.SimpleNamespace(call=lambda *x, **y: sent.append("driver")), lambda x: "window"
    sent.clear()
    check("a mate goes to a window without bringing it up", b.does(lambda: D.front_of(dict(window_id=4, pid=1))) == "window" and not sent and t.who(("window", 4)) == "Coral")
    check("and not to the one of another", isinstance(b.does(lambda: D.front_of(dict(window_id=1, pid=1))), pilot.Stop))
    lent = a.does(lambda: t.take(None, CLIPBOARD))
    was, borrow.Clip.open = borrow.Clip.open, lambda *_: sent.append("opened")
    try:
        x = borrow.Clip()
        r = b.does(lambda: x.put("words"))
        check("nothing is put on the clipboard that somebody else has", isinstance(r, borrow.Trouble) and "Blue" in str(r) and not sent, r)
    finally:
        borrow.Clip.open = was
        lent.release()
    keys, was = {}, native.u.GetAsyncKeyState
    try:
        native.u.GetAsyncKeyState = lambda k: keys.pop(k, 0)
        one, two = went.Went(), went.Went()
        went.pressed(("went", id(one))), went.pressed(("went", id(two)))
        keys[1] = 1
        check("two that look for his clicks both hear of each", went.pressed(("went", id(one))) == {1} == went.pressed(("went", id(two))))
    finally:
        native.u.GetAsyncKeyState = was
    a.ends(), b.ends()
    page_ = lambda url: types.SimpleNamespace(tap=1, url=url, title="")
    check("one document in two windows is one thing", leases.document(page_("https://docs.google.com/document/u/1/d/AbC-1/edit#x")) == leases.document(page_("https://docs.google.com/document/d/AbC-1/edit?tab=2")) != leases.document(page_("https://docs.google.com/document/d/other/edit")))
    title = lambda x: leases.document(types.SimpleNamespace(title=x))
    check("so is one file in two editors", title("*Report.txt - Notepad") == title("report.txt \u2013 WordPad") == ("file", "report.txt") and not title("Untitled - Notepad") and not title("Version 2.1 is here"))


# ---- the moment in front, without a desktop ------------------------------------------------
class Watch:
    """The helper as front.py sees it."""

    def __init__(self, on=True):
        self.good, self.broke, self.says, self.did = True, threading.Event(), on, []

    def on(self, his, other, tick):
        self.did.append("on")
        return self.says

    def ask(self, text, wait):
        self.did.append(text)
        return ["back", "1"]

    def off(self):
        self.did.append("off")
        return self.broke.is_set(), 0

    def close(self):
        pass


def moments():
    import front
    import native
    t = table()
    was = front.watch, front.reserved, front.PAUSE, front.UNWATCHED, native.u
    it, why = [Watch()], [None]
    front.watch, front.reserved, front.PAUSE, front.UNWATCHED = lambda: it[0], lambda hwnd, idle: why[0], .15, .6
    native.u = types.SimpleNamespace(GetForegroundWindow=lambda: 7, GetAsyncKeyState=lambda x: 0)
    a, b = Mate(t, "blue"), Mate(t, "coral")

    def moment(wait=.5):
        begun = time.monotonic()
        x = front.Turn(1, wait)
        took = time.monotonic() - begun
        x.over()
        return took
    try:
        t.touched = t.clock()
        got = a.does(moment)
        check("a moment in front begins only after his pause", isinstance(got, float) and got > .13 and it[0].did == ["on", "off"] and t.who(FRONT) is None, got)
        for x in "a game is in front", "the user is at a password box":
            it[0], why[0] = Watch(), x
            check(f"and not at all while {x}", said(a.does(moment), x) and not it[0].did)
        why[0], front.never, it[0] = None, True, Watch()
        check("nor with his setting, while he is here", said(a.does(moment), "does not want") and not it[0].did)
        front.never, it[0] = False, Watch()
        was_, front.PASTES = front.PASTES, .4
        t.look()
        t.desk.copies += 1                      # he copies something
        got = a.does(lambda: moment(2))
        t.wrote = t.desk.copies = 9             # this time it was TerpPilot
        ours = a.does(lambda: moment(2))
        front.PASTES, t.copied = was_, -99.0
        check("not in the seconds after he copied something, and what TerpPilot puts there does not count", isinstance(got, float) and got > .35 and isinstance(ours, float) and ours < .3, (got, ours))
        it[0] = Watch(False)
        t.touched = t.clock()
        got = a.does(lambda: moment(2))
        check("without a hook that answers it waits for a longer pause", isinstance(got, float) and got > .55, got)
        it[0] = Watch(None)
        check("he is back at the keyboard right then: it waits again", said(a.does(moment), "typing"))
        it[0], t.touched = Watch(), -99
        inside = a.does(lambda: front.Turn(1))
        if isinstance(inside, Exception):
            raise inside
        check("one at a time", said(b.does(moment), "Blue"))
        it[0].broke.set()
        a.does(inside.over)
        check("a key of his in it makes his window his again", inside.broke and t.his(7) and t.clock() - t.touched < 1)
    finally:
        front.watch, front.reserved, front.PAUSE, front.UNWATCHED, native.u = was
        front.never = False
    a.ends(), b.ends()


def single():
    """One pair of hands: its moments in front go the same way, and he does not have to let go of the mouse for it."""
    import front
    import native
    t = table()
    was = front.watch, front.reserved, front.PAUSE, front.close, front.STAYS, native.u, native.since
    it, keys, closed = Watch(), [False], threading.Event()
    front.watch, front.reserved, front.PAUSE, front.close, front.STAYS = lambda: it, lambda hwnd, idle: None, .15, closed.set, .05
    native.u, native.since = types.SimpleNamespace(GetForegroundWindow=lambda: 7, GetAsyncKeyState=lambda x: 0), lambda x, who: keys[0]
    try:
        t.touched = t.clock()                           # the mouse moves
        x = front.Turn(1, 1)
        check("the single way has its moment while he only moves the mouse", it.did == ["on"] and t.turn is x)
        x.over()
        check("it gives all back, and the helper ends when no other moment comes", it.did == ["on", "off"] and t.turn is None and t.who(FRONT) is None and closed.wait(2))
        keys[0] = True
        try:
            front.Turn(1, .4)
            check("he types: no moment", False)
        except Taken as e:
            check("he types: no moment", said(e, "nothing was sent") and it.did == ["on", "off"] and t.who(FRONT) is None, e)
        act = leases.gated(RuntimeError)(lambda self, step, window: front.Turn(1, .3))
        check("and the step says so as any other that did not work", isinstance(got := raised(lambda: act(None, {}, None)), RuntimeError), got)
    finally:
        front.watch, front.reserved, front.PAUSE, front.close, front.STAYS, native.u, native.since = was
        front._ends and front._ends.cancel()


def lacking():
    """A program that takes only real keys: what did not get into its box is not sent off, and he is not asked about it."""
    import pilot
    p = pilot.TerpPilot(None, None, lambda *a: True)
    box = dict(role="Edit", label="Note", value="")
    window = types.SimpleNamespace(at=dict(window_id=5), rows={1: box})
    window.read = lambda: window
    p.lacking[5, ("Edit", "Note")] = "Key 12 is back."
    press = lambda label: p.lacks(dict(do="click", id=2), window, dict(role="Button", label=label), True)
    check("a press that would send it off without the text is held back", "does not have the text" in (press("Submit") or ""))
    check("a way out is not", press("Cancel") is None)
    box["value"] = "Key 12 is back."
    check("he typed it himself meanwhile: it goes on", press("Submit") is None and not p.lacking)


def whole():
    """A window that takes only a real keyboard and mouse: text and press in one moment, and a key of his in it."""
    import deaf
    u = types.SimpleNamespace(back=[], SetCursorPos=lambda x, y: (u.back.append((x, y)), setattr(it, "at", (x, y))))
    it = types.SimpleNamespace(at=(500, 400), did=[], held={}, his=False, box="", loses=False, moments=0, comes=None, submit=[(8, 100)], up=False, clicks=0)
    frame = lambda x, y: dict(x=x, y=y, w=10, h=10)
    window = types.SimpleNamespace(at=dict(window_id=5, pid=1))

    def looks():
        return [dict(role="Edit", label="Note", value=it.box, frame=frame(0, 0))] + [dict(role="Button", label="Submit", frame=frame(*p)) for p in it.submit]

    class Hand:
        held = it.held

        def did(self, what):
            if it.his:
                raise ValueError("you used the mouse or keyboard")
            it.did.append(what)
            if it.comes == what:                # his key comes right behind this
                it.his, it.comes = True, None

        def where(self):
            return it.at

        def move(self, x, y):
            self.did("move")
            it.at = x, y

        def click(self, x, y):
            self.did("into the box")
            it.at = x, y

        def chord(self, codes):
            self.did("all of it")

        def text(self, text, method="auto"):
            self.did("text")
            it.box = text[:-1] if it.loses else text

        def button(self, name, down):
            if down:
                self.did("down")
                it.held[1] = 1
            else:
                it.did.append("up")
                it.held.clear()
                it.up = True

        def pause(self, seconds):
            if it.up:                           # only now does the program get to it, and it asks where the mouse is
                it.up, it.clicks = False, it.clicks + (it.at in [(x + 5, y + 5) for x, y in it.submit])
            self.did("wait")

    def front(me, window, tool, args):
        it.moments, it.his = it.moments + 1, False
        try:
            args["do"](Hand(), types.SimpleNamespace(turn=types.SimpleNamespace(pressed=lambda: it.his)))
            return dict(ok=True, text="", back=None, ms=1)
        except ValueError as e:
            return dict(ok=False, text=str(e), back=None, ms=1)
    was = deaf.front, deaf.u, deaf.corner, deaf.tk
    deaf.front, deaf.u, deaf.corner, deaf.tk = front, u, lambda hwnd: (0, 0), types.SimpleNamespace(on_top=lambda hwnd, at: True)

    def go(comes=None, box="", loses=False, submit=((8, 100),)):
        it.did.clear(), it.held.clear(), u.back.clear()
        it.up, it.clicks = False, 0
        it.at, it.box, it.loses, it.moments, it.comes, it.submit, it.his = (500, 400), box, loses, 0, comes, submit, False
        return deaf.whole(types.SimpleNamespace(check=lambda: None), window, [("Edit", "Note", "Key 12 is back.")], dict(role="Button", label="Submit", frame=frame(8, 100)), looks)
    try:
        r = go()
        check("text and press in one moment, and his mouse is back to the pixel", r["ok"] and it.moments == 1 and it.box == "Key 12 is back." and it.did[it.did.index("down"):][:3] == ["down", "wait", "up"] and it.at == (500, 400), (r, it.did))
        check("the mouse stays until the window has taken the press, or it would be no click", it.clicks == 1, it.did)
        r = go(box="Key 12 is back.")
        check("what stands there already is not typed again", r["ok"] and "text" not in it.did)
        for when in "into the box", "text", "move":
            r = go(comes=when)
            check(f"his key comes after {when!r}: no press then, and all of it in his next pause, once", r["ok"] and it.moments == 2 and it.did.count("down") == 1 and it.at == (500, 400), (r, it.did))
        r = go(comes="down")
        check("his key comes while the button is down: it is let go of, never pressed again, and that is said", r["sent"] and r["broke"] and it.moments == 1 and it.did.count("down") == 1 and "up" in it.did, (r, it.did))
        r = go(loses=True)
        check("the box does not have the text: nothing is pressed", not r["ok"] and "down" not in it.did and "nothing was pressed" in r["text"] and it.at == (500, 400), r)
        check("two buttons of that name: the one that stood there", go(submit=((8, 50), (8, 100)))["ok"] and it.did.count("down") == 1)
        check("the button is somewhere else and has a twin: nothing is pressed", not go(submit=((8, 50), (8, 60)))["ok"] and "down" not in it.did)
    finally:
        deaf.front, deaf.u, deaf.corner, deaf.tk = was
    yes, no = ("Rejected: use a real mouse click in front", "Only real typing in this window is accepted", "This needs physical keyboard input"), \
        ("Rejected: the note is empty", "Vault refused the entry. Try again.", "Entry recorded", "Use the search box", "Front desk opened", "The real estate form is required")
    check("a window that wants real input is known by its words, and a no to the entry itself is none", all(map(deaf.REFUSES.search, yes)) and not any(map(deaf.REFUSES.search, no)), [x for x in no if deaf.REFUSES.search(x)])


def files():
    """What is cut in File Explorer is kept beside his clipboard."""
    import borrow
    import moves
    drop = (0x14).to_bytes(4, "little") + bytes(12) + b"\1\0\0\0" + "C:\\none\\a.txt\0C:\\none\\b.txt\0\0".encode("utf-16-le")
    move, copy = [(borrow.FILES, drop), (moves.DROP, b"\2\0\0\0")], [(borrow.FILES, drop), (moves.DROP, b"\5\0\0\0")]
    check("the names of files that are to be moved", moves.Files.names(move) == ["C:\\none\\a.txt", "C:\\none\\b.txt"] and moves.asked(dict(do="menu", path=["Cu&t\tCtrl+X"])) == "cut" and moves.asked(dict(do="menu", path=["Einf\u00fcgen"])) == "paste" and moves.asked(dict(do="menu", path=["Copy as path"])) is None and moves.asked(dict(do="key", keys="Ctrl + V")) == "paste")
    x, put = moves.Files(), []
    was, moves.Clip = moves.Clip, lambda: types.SimpleNamespace(fill=put.append)
    table()
    try:
        for held, used, good, want in ((copy, False, True, 1), (copy, True, True, 0), (copy, False, False, 0), (None, False, True, 0)):
            x.held, x.used = held, used
            put.clear()
            x.end(good)
            check(f"at the end: copied {bool(held)}, pasted {used}, not stopped {good}: {'on' if want else 'not on'} his clipboard", len(put) == want and x.held is None)
    finally:
        moves.Clip = was


# ---- between the last look and the effect ----------------------------------------------------
def between():
    """What can happen after the gate has said yes and before the press is there: each of it put exactly there."""
    now = [100.0]
    leases.WAIT = 0

    def scene():
        now[0] += 1000
        t = table(clock=lambda: now[0])
        a, b = Mate(t, "blue"), Mate(t, "coral")
        t.desk.up = None
        return t, a, b

    def effect(t, a, then, inside=True):
        """a passes the gate of window 1, then this happens, then comes the effect. Gives whose window it is at that moment, and what the look behind it says."""
        def go():
            if not inside:
                leases.need(1)
                then()
                return t.who(("window", 1)), None
            with (one := t.step(1)):
                leases.need(1)
                then()
                whose = t.who(("window", 1))
            return whose, one.met
        return a.does(go)

    for inside, where in ((True, "in a step"), (False, "outside of one")):
        for what, happens in {
                "stop": lambda t: t.free("blue"),
                "its time runs out": lambda t: now.__setitem__(0, now[0] + leases.LONG + 1),
                "the window closes and its number goes to a new one": lambda t: t.desk.windows.update({1: (77, 0, 0)})}.items():
            if not inside and what == "its time runs out":
                continue                        # ten minutes between two lines of code: then GRACE is over as well, and nothing says that it is still on its way
            t, a, b = scene()
            tried = []

            def then():
                happens(t)
                tried.append(b.does(lambda: raised(lambda: leases.need(1))))
            got = effect(t, a, then, inside)
            check(f"{what}, {where}: nobody else gets the window while the effect is on its way", isinstance(got, tuple) and got[0] == "Blue" and said(tried[0], "Blue"), (got, tried))
            now[0] += leases.GRACE + .1
            check("and then it is free" if what != "its time runs out" else "and afterwards it is still its own", b.does(lambda: raised(lambda: leases.need(1))) is None or what == "its time runs out")
            a.ends(), b.ends()
    t, a, b = scene()
    got = effect(t, a, lambda: (now.__setitem__(0, now[0] + .001), t.desk.types(1)))
    check("he comes right then: it cannot be held back, but it is told", got == ("Blue", True) and t.met == 1, got)
    check("and the next one waits until he is gone", said(a.does(lambda: raised(lambda: leases.need(1))), "the user is working"))
    now[0] += leases.USING + .1
    check("then it goes on", a.does(lambda: leases.need(1)) is None)
    with t.personal(1) as busy:
        got = a.does(lambda: raised(lambda: t.step(1, wait=0).__enter__()))
        check("he dictates there: nothing of a mate begins", busy is None and said(got, "the user is working"), (busy, got))
    now[0] += leases.USING + .1
    talk = t.personal(1)
    got = effect(t, a, lambda: talk.__enter__())
    check("he begins to dictate right then: told as well", got[1] is True, got)
    talk.__exit__(None, None, None)
    a.ends(), b.ends()

    t, a, b = scene()
    L = types.SimpleNamespace(told=[], guest=None)
    act = leases.gated(ValueError)(lambda self, step, window: (now.__setitem__(0, now[0] + .001), t.desk.types(1), "done")[2])
    check("the brain hears that he came in between", a.does(lambda: act(L, {}, types.SimpleNamespace(at=dict(window_id=1)))) == "done" and L.told == [leases.MET], L.told)
    a.ends(), b.ends()


# ---- random runs ------------------------------------------------------------------------
class Open(leases.Leases):
    """The gate is off: everybody gets everything."""

    def _get(self, *_, **__):
        pass

    def need(self, hwnd):
        pass

    def sure(self, thing):
        pass

    def _let_go(self, *_):
        pass


class World:
    """What really happens, noted without asking the leases."""

    def __init__(self, seed, gate):
        self.r, self.gate = random.Random(seed), gate
        self.windows = {n: ((n + 1) // 2 * 10, 0, 0) for n in range(1, 13)}        # two windows in each program
        self.windows.update({100 + n: ((n + 1) // 2 * 10, n, 0) for n in range(1, 13)})            # and a dialog for each
        self.desk = Desk(self.windows)
        self.t = leases.HERE = (leases.Leases if gate else Open)(self.desk, time.perf_counter)
        self.lock, self.board, self.text = threading.Lock(), "his", {n: [] for n in range(1, 13)}
        self.inside, self.his = {}, {}               # window -> who is in the middle of a piece of work there; window -> when he worked there last
        self.held, self.up = {}, None               # program -> who drags something there
        self.wrong, self.late, self.mixed, self.crossed, self.refused, self.done = 0, 0, 0, 0, 0, 0         # late: into his window although the last look could have seen him
        self.met, self.silent, self.gaps = 0, 0, []         # met: he came between the last look and the effect. Nobody can rule that out; silent: and the second look did not say so
        self.stop = threading.Event()

    def nap(self, r, most=.0012):
        time.sleep(r.random() ** 3 * most)

    def write(self, core, hwnd, text, r):
        """One effect, as the small functions do it: the last look right before it. Here a busy PC can come in between."""
        looked, hwnd = time.perf_counter(), self.desk.root(hwnd)
        leases.need(hwnd)
        passed = time.perf_counter()
        if r.random() < .3:
            self.nap(r, .004)
        with self.lock:
            now, came = time.perf_counter(), self.his.get(hwnd, -9)
            self.wrong += self.inside.get(hwnd, core) != core
            if came >= looked:
                self.met += 1
                self.gaps.append(now - came)
                threading.current_thread().met = True
            elif passed - came < leases.USING:          # by then his time there was not over, however long this thread had to wait for the processor
                self.late += 1
            if self.held.get(self.windows[hwnd][0], core) != core:
                self.crossed += 1                   # his button is down in that program, so this was a drag
            self.text[hwnd].append(text)

    def he(self):
        """Goes from window to window and types, and copies now and then."""
        r = random.Random(self.r.random())
        until(lambda: self.t.crew)              # what he did before a crew began nobody has noted
        while not self.stop.is_set():
            hwnd = r.randint(1, 12)
            with self.lock:                     # what he presses in somebody's moment in front: lab/front_real_test.py
                if self.t.away:
                    continue
                self.his[hwnd] = time.perf_counter()
                self.desk.types(hwnd)
                self.t.look()                   # a hand stays longer than the tenth of a second between two looks
            self.nap(r, .02)

    def core(self, name, seed):
        r = random.Random(seed)
        try:
            with self.t.join(name) as m:
                for job in range(4):
                    if r.random() < .06:
                        raise RuntimeError("a crash")
                    try:
                        getattr(self, r.choice(("types_", "pastes", "fronts", "drags", "two", "types_")))(name, r, r.randint(1, 12))
                        self.done += 1
                    except (Taken, ValueError):
                        self.refused += 1
                        self.nap(r)
                    if m.ended:
                        return
        except RuntimeError:
            pass

    def at(self, name, hwnd):
        """From here to left() this core is in the middle of something in that window."""
        with self.lock:
            if self.inside.setdefault(hwnd, name) != name:
                self.wrong += 1

    def left(self, name, hwnd):
        with self.lock:
            if self.inside.get(hwnd) == name:
                del self.inside[hwnd]

    @contextlib.contextmanager
    def step(self, hwnd, *more):
        t = threading.current_thread()
        t.met = False
        with (one := self.t.step(hwnd, *more)):
            yield
        self.silent += t.met and not one.met

    def types_(self, name, r, hwnd):
        with self.step(hwnd):
            self.at(name, hwnd)
            try:
                for i in range(3):
                    self.nap(r)
                    self.write(name, hwnd + 100 * (i == 1), name, r)
            finally:
                self.left(name, hwnd)

    def pastes(self, name, r, hwnd):
        with self.step(hwnd), self.t.take(None, CLIPBOARD, wait=3):
            self.at(name, hwnd)
            kept = self.board
            try:
                self.nap(r)
                self.t.sure(CLIPBOARD)
                self.board = name
                self.nap(r)
                self.write(name, hwnd, self.board, r)
                self.mixed += self.board != name
                self.nap(r)
                self.mixed += kept != "his"
            finally:
                self.board = kept
                self.left(name, hwnd)

    def fronts(self, name, r, hwnd):
        with self.step(hwnd), self.t.take(None, FRONT, wait=3):
            self.at(name, hwnd)
            with self.lock:
                self.t.away, self.up = True, hwnd
            try:
                self.nap(r)
                with self.lock:
                    self.wrong += self.up != hwnd       # real keys go to whatever is in front
                self.write(name, self.up or hwnd, name, r)
                self.nap(r)
            finally:
                with self.lock:                 # as front.Turn.over does it
                    self.up, self.t.turns = None, self.t.turns + 1
                    self.t.look()
                    self.t.away = False
                self.left(name, hwnd)

    def drags(self, name, r, hwnd):
        thread = self.windows[hwnd][0]
        with self.step(hwnd), self.t.take(None, ("thread", thread), wait=1):
            self.at(name, hwnd)
            self.held[thread] = name
            try:
                self.nap(r)
                self.write(name, hwnd, name, r)
                self.nap(r)
            finally:
                self.held.pop(thread, None)
                self.left(name, hwnd)

    def two(self, name, r, hwnd):
        """From one window into another, as each of them comes: two of these can want them the other way round."""
        with self.t.take(None, ("window", hwnd), wait=1):
            self.nap(r)
            other = r.randint(1, 12)
            with self.step(other, CLIPBOARD):
                self.at(name, other)
                try:
                    self.nap(r)
                    self.write(name, other, name, r)
                finally:
                    self.left(name, other)

    def run(self):
        cores = [threading.Thread(target=self.core, args=(f"core{n}", self.r.random()), daemon=True) for n in range(6)]
        him = threading.Thread(target=self.he, daemon=True)
        him.start()
        [x.start() for x in cores]
        if self.r.random() < .5:
            time.sleep(self.r.random() * .02)
            self.t.free(f"core{self.r.randint(0, 5)}")             # stop one, at any moment
        end = time.monotonic() + 15
        [x.join(max(.01, end - time.monotonic())) for x in cores]
        stuck = sum(x.is_alive() for x in cores)
        self.stop.set()
        him.join(2)
        return stuck


def runs(n, gate, seed=0):
    was, leases.USING, leases.WAIT, leases.POLL = leases.USING, .03, .5, .004
    sums, stuck, begun = dict.fromkeys(("wrong", "late", "mixed", "crossed", "met", "silent", "refused", "done"), 0), 0, time.perf_counter()
    left, gaps = 0, []
    try:
        for i in range(n):
            x = World(seed + i, gate)
            stuck += x.run()
            for k in sums:
                sums[k] += getattr(x, k)
            gaps += x.gaps
            left += gate and len([1 for e in x.t.held.values() if e.member.mate])
            if stuck:
                print(f"     run {seed + i} is stuck")
                break
    finally:
        leases.USING = was
    print(f"     {n} runs {'with' if gate else 'without'} the gate, 6 cores each: {sums}, stuck {stuck}, not given back {left}, {time.perf_counter() - begun:.0f} s")
    if gate and gaps:
        gaps.sort()
        print(f"     he came between the last look and the effect {len(gaps)} times, by ms: half {1000 * gaps[len(gaps) // 2]:.2f}, longest {1000 * gaps[-1]:.2f}, with delays put there on purpose")
    return sums, stuck, left


def cost():
    t = table()
    L = types.SimpleNamespace()
    act = leases.gated(ValueError)(lambda self, step, window: None)
    win, step = types.SimpleNamespace(at=dict(window_id=1)), dict(do="click")

    def one():                                  # what a step of the planner meets on its way: the gate, about six looks of check() and six of the small functions
        act(L, step, win)
        for _ in range(6):
            leases.HERE.crew and leases.me().ended
            leases.need(1)
    n = 20000

    def ms():
        best = 9e9
        for _ in range(5):
            begun = time.perf_counter()
            for _ in range(n):
                one()
            best = min(best, time.perf_counter() - begun)
        return 1000 * best / n
    alone = ms()
    a = Mate(t, "blue")
    n = 2000
    crew = a.does(ms, 60)
    a.ends()
    print(f"     a step costs {alone:.5f} ms more alone, {crew:.4f} ms in a crew")
    check("one core pays under 0.05 ms a step", alone < .05, alone)


def main(how):
    if how[:1] == ["runs"]:
        s, stuck, left = runs(int(how[1]), True, random.randrange(10 ** 6))
        check("all kept apart", not (s["wrong"] or s["late"] or s["silent"] or s["mixed"] or s["crossed"] or stuck or left))
    else:
        rules()
        places()
        moments()
        single()
        lacking()
        whole()
        files()
        between()
        cost()
        s, stuck, left = runs(int((how or [500])[0]), True)
        check("random runs: no effect in the window of another mate", s["wrong"] == 0)
        check("none in his, as far as the last look before it could know", s["late"] == 0)
        check("where he came after that look, the look behind it said so, every time", s["silent"] == 0 and s["met"] > 0, s)
        check("no mixed clipboard, no key in somebody's drag", s["mixed"] == s["crossed"] == 0)
        check("nobody waits for ever, and all is given back", stuck == left == 0)
        check("and work was done", s["done"] > 0, s["done"])
        s, *_ = runs(40, False)
        check("the same runs without the gate do go wrong", s["wrong"] > 0 and s["late"] > 0 and s["mixed"] > 0 and s["crossed"] > 0)
    print(f"{len(bad)} failed" if bad else "all good")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main(sys.argv[1:])
