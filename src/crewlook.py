"""What he sees of several that work at once: a pointer with a name for each, the corners of the window it holds, the lines at the bar, the tiles in the panel.

Everything here happened: a pointer is where the driver works, a time is measured, a picture is of the window as it is. crew.py says what goes on, and this file only
shows it. It looks after three things that crew.py need not know: whether a place can be seen or lies under another window, that no private window gets into a picture,
and that the pages hear of a change at most ten times a second. The thread that does it lives as long as there is somebody at work.

    look = Look(push, private=desktop.private)
    look.rows([dict(id, name, title, state, step, n, of, says, hwnd)], took=ms)       whenever something changed
    look.point(id, x, y)            it goes there now, in the pixels of all monitors together        look.point(id, x, y, True)    it presses there now
    look.stop(id)                   gone at once. Nobody named: all of them
    look.over(took, touched, text)  the last word. touched: how often the crew itself moved his mouse or took his keyboard, None if nobody counted

Windows that are only read are not held, and it takes a moment: Glance shows that.
"""
import base64
import ctypes as c
import io
import itertools
import threading
import time
from ctypes import wintypes as w

import native
import stage
import tongue

# The names are colours, so that they can be said. Every one can be read with dark letters on it and seen on white and on black, and no two are equally bright
TONES = {"blue": "#5c9dff", "coral": "#ff8370", "green": "#52c97a", "violet": "#b79bff", "amber": "#ffc247", "teal": "#2fb5bd"}
ENDED = "done", "failed", "stopped"
HANDS_OFF = *ENDED, "waiting"            # it is not working in its window, and he may be: no mark on it, and no picture of it
SAYS = {"asks": "asks you", "waiting": "waits", "blocked": "waits", "checking": "checks", "done": "done", "failed": "did not work", "stopped": "stopped"}
BEAT, SENDS, PICTURES = .1, .1, 1.0      # seconds between two looks at the windows, two messages to the pages, two pictures of one window
LEAST, NEAR, TAG = .6, 24, (196, 48)     # Glance: seconds a pointer stays at least, how close to his own work it may be, and the room it needs with its tag. Both at 100 percent
KEEP, SMALL, ROWS = 3, 480, 200          # steps a tile shows, how wide its picture is, and how much of a table goes to the pages


def named(name):
    """The colour as it is called in his language."""
    return tongue.colour(str(name).casefold())


def box(hwnd):
    """Where this window stands, without its invisible border. Nothing if it is on no screen."""
    r, hidden = w.RECT(), w.DWORD()
    u, d = native.u, c.windll.dwmapi
    if not hwnd or not u.IsWindowVisible(w.HWND(hwnd)) or u.IsIconic(w.HWND(hwnd)):
        return None
    d.DwmGetWindowAttribute(w.HWND(hwnd), 14, c.byref(hidden), 4)
    if hidden.value or d.DwmGetWindowAttribute(w.HWND(hwnd), 9, c.byref(r), 16):
        return None
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def seen(hwnd, x, y, ours=()):
    """Is it this window that he sees at this point, or a menu or a question of its own? What the mouse goes through is not in the way, and neither is what belongs to TerpPilot."""
    top = native.at(round(x), round(y))
    if not top or top == hwnd or top in ours:
        return bool(top)
    native.u.GetAncestor.restype = w.HWND
    return native.u.GetAncestor(w.HWND(top), 3) == hwnd


def picture(hwnd):
    """The window as it is now, small, also when it is covered."""
    import system
    im, out = system.picture(hwnd), io.BytesIO()
    im.thumbnail((SMALL, SMALL))
    im.save(out, "JPEG", quality=70)
    return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()


def room(hwnd, x, y, ours=()):
    """On which sides of this point there is place for a small tag without lying on another window: below on the right, below on the left, above on the right, above on the left."""
    k = (native.u.GetDpiForWindow(w.HWND(hwnd)) or 96) / 96
    return [seen(hwnd, x + a * 22 * k, y + b * 32 * k, ours) and seen(hwnd, x + a * 110 * k, y + b * 32 * k, ours) for b in (1, -1) for a in (1, -1)]


class Mate:
    """One of them, as it is shown."""

    def __init__(self):
        self.row, self.at, self.steps, self.began, self.ended = {}, None, [], time.time(), 0
        self.sent, self.held, self.shot, self.shot_at, self.fresh = None, None, "", 0, False         # fresh: a picture that the pages have not got yet


class Look:
    def __init__(self, push, private=None, ours=lambda: (), take=picture):
        self.push, self.private, self.ours, self.take = push, private or (lambda hwnd: False), ours, take
        self.mates, self.lock, self.thread = {}, threading.RLock(), None
        self.wake, self.panel = threading.Event(), False
        self.due, self.last, self.more = False, 0, {}
        self.film = None                        # where a film or a game has a whole screen: no tag waits at its edge

    # ---- what crew.py tells
    def rows(self, rows, took=0, touched=None, parts=None):
        """All that is to be seen now, at most one line for each colour: who is not in it any more is gone. parts: dict(done, of) of the whole job, when it has more parts than lines."""
        with self.lock:
            for id in self.mates.keys() - {r["id"] for r in rows}:
                self.away(id, self.mates.pop(id))
            for r in rows:
                m = self.mates.get(r["id"]) or self.mates.setdefault(r["id"], Mate())
                step, was = r.get("step"), m.row
                if isinstance(step, str) and step and step != was.get("step"):
                    m.steps = [*m.steps, step][-KEEP:]
                if r.get("state") in ENDED:
                    m.ended = m.ended or time.time()
                else:
                    m.ended = 0
                m.row = dict(r)
                if (r.get("hwnd") or 0) != (was.get("hwnd") or 0) or r.get("state") in HANDS_OFF:
                    self.drop(m)
                if m.row != was and m.at:
                    self.show(r["id"], m)
                if r.get("state") == "stopped":
                    self.away(r["id"], m)
            self.more, self.due = dict(took=round(took), touched=touched, **(dict(parts=parts) if parts else {})), True
            self.run()

    def point(self, id, x, y, down=False, hwnd=None):
        with self.lock:
            m = self.mates.get(id) or self.mates.setdefault(id, Mate())
            if m.row.get("state") in ENDED:
                return
            m.at = x, y
            if hwnd is not None and hwnd != m.row.get("hwnd"):
                m.row["hwnd"] = hwnd
                self.drop(m)
            self.show(id, m, down)
            self.run()

    def drop(self, m):
        """Its picture goes, here and on the page: it belongs to a window that is not its own any more."""
        if m.shot:
            m.shot, m.fresh, self.due = "", True, True
        m.shot_at = 0

    def stop(self, id=None):
        with self.lock:
            for k, m in list(self.mates.items()):
                if id in (None, k):
                    m.row["state"], m.ended = "stopped", m.ended or time.time()
                    self.drop(m)
                    self.away(k, m)
            self.due = True
        self.wake.set()

    def over(self, took, touched=None, text="", result=None, *, activity=None):
        """All of them are through. What stays is the line at the bar, the page in the panel and what came of it: result is dict(title, columns, rows), shown as plain words."""
        with self.lock:
            for k, m in self.mates.items():
                if m.row.get("state") not in ENDED:
                    m.row["state"], m.ended = "stopped", time.time()
                    self.drop(m)
                    self.away(k, m)
            self.more = dict(self.more, took=round(took), touched=touched, over=True, text=text, **(dict(result=dict(title=str(result.get("title") or ""), columns=[str(x) for x in result["columns"]], rows=[[str(x) for x in r] for r in result["rows"][:ROWS]])) if result else {}))
            if activity is not None:
                self.more["activity"] = activity
            self.send()
            self.mates, self.due = {}, False
        self.wake.set()

    def look(self, on):
        """The page with the tiles is open, or not any more. Without it nobody takes a picture."""
        with self.lock:
            self.panel = bool(on)
            for m in self.mates.values():
                m.shot, m.shot_at, m.fresh = "", 0, False
            self.due = bool(self.mates)
        self.wake.set()

    # ---- what the pages get
    def says(self, m):
        state, doing = m.row.get("state") or "working", str(m.row.get("says") or m.row.get("title") or "")
        short = SAYS.get(state)
        return doing if not short else tongue.bar(short)

    def show(self, id, m, down=False):
        x, y = m.at
        hwnd = m.row.get("hwnd") or 0
        away = "" if not hwnd or seen(hwnd, x, y, self.ours()) else "film" if self.film and self.film[0] <= x < self.film[2] and self.film[1] <= y < self.film[3] else "covered"
        name = m.row.get("name") or id
        now = dict(who=id, name=named(name), room=room(hwnd, x, y, self.ours()) if hwnd and not away else None, tone=TONES.get(str(name).casefold(), TONES["blue"]), x=round(x), y=round(y), state=m.row.get("state") or "working", says=self.says(m), away=away)
        if down or now != m.sent:
            m.sent = now
            self.push(t="draw", k="cursor", down=down, **now)

    def away(self, id, m):
        if m.at or m.held:
            m.at = m.held = m.sent = None
            self.push(t="draw", k="cursor", who=id, gone=True)

    def hold(self, id, m):
        """The corners of its window, wherever he has moved it, and only those that nothing covers."""
        hwnd = m.row.get("hwnd") or 0
        at = box(hwnd) if hwnd and m.row.get("state") not in HANDS_OFF else None
        now = None
        if at:
            x, y, wide, high = at
            ours = self.ours()
            now = at, [seen(hwnd, a, b, ours) for a, b in ((x + 6, y + 6), (x + wide - 7, y + 6), (x + wide - 7, y + high - 7), (x + 6, y + high - 7))]
        if now != m.held:
            name, was, m.held = str(m.row.get("name") or id).casefold(), m.held, now
            if was and now and m.at and was[0] != now[0]:           # he moved the window: the pointer goes with it
                m.at = m.at[0] + now[0][0] - was[0][0], m.at[1] + now[0][1] - was[0][1]
            self.push(t="draw", k="hold", who=id, tone=TONES.get(name, TONES["blue"]), **(dict(rect=list(now[0]), seen=now[1]) if now else {}))

    def line(self, id, m):
        r = m.row
        n, of = r.get("n") or 0, r.get("of") or 0
        return dict(id=id, name=named(r.get("name") or id), tone=TONES.get(str(r.get("name") or id).casefold(), TONES["blue"]), title=r.get("title") or "", state=r.get("state") or "working", n=n, of=of, says=r.get("says") or "",
                    steps=m.steps, since=round(1000 * m.began), took=round(1000 * (m.ended - m.began)) if m.ended else 0, **(dict(thumb=m.shot) if self.panel and m.fresh else {}))

    def send(self):
        self.last, self.due = time.monotonic(), False
        self.push(t="crew", rows=[self.line(k, m) for k, m in self.mates.items()], **self.more)
        for m in self.mates.values():
            m.fresh = False

    # ---- its own thread
    def run(self):
        self.wake.set()
        if not self.thread or not self.thread.is_alive():
            self.thread = threading.Thread(target=self.go, daemon=True, name="crewlook")
            self.thread.start()

    def go(self):
        while True:
            self.wake.wait(BEAT)
            self.wake.clear()
            with self.lock:
                if not self.mates:
                    self.thread = None
                    return
                full = stage.film()
                self.film = full and (full[1]["x"], full[1]["y"], full[1]["x"] + full[1]["w"], full[1]["y"] + full[1]["h"])
                for id, m in list(self.mates.items()):
                    self.hold(id, m)
                    if m.at and m.row.get("state") not in ENDED:
                        self.show(id, m)            # it says something only if the place is covered now, or seen again
                shoot = next((x for x in sorted(self.mates.items(), key=lambda x: x[1].shot_at) if self.panel and x[1].row.get("hwnd") and x[1].row.get("state") not in HANDS_OFF and time.monotonic() - x[1].shot_at > PICTURES), None)
                wait = SENDS - (time.monotonic() - self.last)
                if self.due and wait <= 0:
                    self.send()
            if shoot:
                self.shoot(*shoot)
            time.sleep(BEAT / 4)

    def shoot(self, id, m):
        """One picture, taken without holding anybody up. A window that he keeps private gives none, also when it became one meanwhile."""
        hwnd, shot = m.row["hwnd"], ""
        try:
            if not self.private(hwnd):
                shot = self.take(hwnd)
                if self.private(hwnd):
                    shot = ""
        except Exception:                           # it closed, or does not let itself be pictured: the tile says so
            shot = ""
        with self.lock:
            m.shot_at = time.monotonic()
            if hwnd != (m.row.get("hwnd") or 0) or m.row.get("state") in HANDS_OFF:
                shot = ""                           # it works in another window by now, or not at all: this is a picture of something else
            if shot != m.shot and self.panel:
                m.shot, m.fresh, self.due = shot, True, True


# ---- windows that are only read --------------------------------------------
def his():
    """Where he is at work himself, as boxes on the screen: his mouse, and the line he writes in as far as Windows knows it."""
    import gecko
    p, at, out = w.POINT(), w.POINT(), []
    if native.u.GetPhysicalCursorPos(c.byref(p)):
        out.append((p.x, p.y, p.x + 20, p.y + 24))
    i = gecko.state(native.u.GetForegroundWindow())
    if i.caret and i.box.bottom > i.box.top:
        at.x, at.y = i.box.left, i.box.top
        native.u.ClientToScreen(w.HWND(i.caret), c.byref(at))
        high, page = i.box.bottom - i.box.top, w.RECT()
        native.u.GetWindowRect(w.HWND(i.caret), c.byref(page))
        out.append((page.left, at.y - high, at.x + 8 * high, at.y + 2 * high))
    return out


def spot(hwnd, at, mine):
    """A place for the pointer in this window: at its title, where nothing stands that he reads or writes, or further down. Only where all of it can be seen, and never near him."""
    k = (native.u.GetDpiForWindow(w.HWND(hwnd)) or 96) / 96
    left, top, wide, high = at
    for across, down in ((.42, 8 * k), (.7, 8 * k), (.15, 8 * k), (.5, .35 * high), (.5, .6 * high), (.5, .8 * high)):
        x, y = round(max(left + 12 * k, min(left + across * wide, left + wide - TAG[0] * k))), round(top + down)
        area = x - 2 * k, y - 2 * k, x + TAG[0] * k, y + TAG[1] * k
        if area[3] < top + high and not near(area, mine, k) and all(seen(hwnd, a, b) for a, b in ((x, y), (x + 20 * k, y + 30 * k), (x + 150 * k, y + 30 * k))):
            return x, y, area, k
    return None


def near(area, mine, k):
    return any(area[0] - NEAR * k < r and l < area[2] + NEAR * k and area[1] - NEAR * k < b and t < area[3] + NEAR * k for l, t, r, b in mine)


class Glance:
    """A look at several windows at once. Each gets a pointer that says so; it stays long enough to be seen, also when the reading is over before that, and nobody waits for it.
    It goes when its window is read, moved or covered, or when he comes near with his mouse or his writing, and does not come back.

        glance = Glance(push, {n: hwnd}, works=lambda hwnd: ..., halted=lambda: ...)      works: is he busy in this window right now? halted: he said stop
        glance.read(n)      this one is through. Without n: all of them
    """
    count = itertools.count(1)

    def __init__(self, push, windows, works=lambda hwnd: False, halted=lambda: False, *, pressed=None):
        self.push, self.windows, self.works, self.halted = push, windows, works, halted
        self.pressed = pressed
        self.of, self.shown, self.through = next(self.count), {}, set()
        threading.Thread(target=self.go, daemon=True, name="glance").start()

    def read(self, n=None):
        self.through |= set(self.windows) if n is None else {n}

    def leave(self, n, slowly=True):
        del self.shown[n]
        self.push(t="draw", k="cursor", who=f"read-{self.of}-{n}", gone=True, slowly=slowly)

    def go(self):
        film, mine = stage.film(), his()
        for (n, hwnd), (name, tone) in zip(self.windows.items(), itertools.cycle(TONES.items())):
            at = box(hwnd)
            if not at or film and film[0] == hwnd or self.works(hwnd) or self.halted():
                continue
            sides = None
            if self.pressed:
                index, (l, t, r, b) = self.pressed
                k = (native.u.GetDpiForWindow(w.HWND(hwnd)) or 96) / 96
                # Keep the tip inside the switch, with the badge clear of its text baseline.
                x, y = (l + r) // 2, (t + b) // 2 - min(round(4 * k), (b - t) // 4)
                area = x - 110 * k, y - 36 * k, x + 110 * k, y + 40 * k
                if near(area, mine, k) or not seen(hwnd, x, y) or not any(sides := room(hwnd, x, y)):
                    continue
                if sides[2] or sides[3]:       # above the tip, not over the words on the next line
                    sides[0] = sides[1] = False
                tones = list(TONES.items())
                name, tone = tones[index % len(tones)]
                place = x, y, area, k
            elif not (place := spot(hwnd, at, mine)):
                continue
            self.shown[n] = hwnd, at, *place
            self.push(t="draw", k="cursor", who=f"read-{self.of}-{n}", name=named(name), tone=tone, x=place[0], y=place[1],
                      down=bool(self.pressed), state="working", says="" if self.pressed else tongue.bar("Reading"), away="", room=sides)
        began = time.monotonic()
        while self.shown:
            time.sleep(BEAT / 4)
            stop, mine, old = self.halted(), his(), time.monotonic() - began >= LEAST
            for n, (hwnd, at, x, y, area, k) in list(self.shown.items()):
                if stop:
                    self.leave(n, False)
                elif old and n in self.through or self.works(hwnd) or near(area, mine, k) or box(hwnd) != at or not seen(hwnd, x, y):
                    self.leave(n)


# ---- what he hears ---------------------------------------------------------
def opening(parts):
    """The one sentence at the beginning: how many, and what each does."""
    return tongue.bar("{} at once: {}.").format(len(parts), ", ".join(str(p) for p in parts))


def one(row):
    """What one of them is doing: "Blue, hotel: reads the prices, step 3 of 7."."""
    state, r = row.get("state"), row
    now = tongue.bar(SAYS[state]) if state in SAYS else r.get("says") or r.get("step") or ""
    count = tongue.bar("step {} of {}").format(r["n"], r["of"]) if state not in ENDED and r.get("n") and r.get("of") else ""
    now = ", ".join(x for x in (str(now), count) if x)
    return who(row) + (f": {now}." if now else ".")


def all_of(rows):
    """Who is working: whoever needs him first, and nobody twice."""
    if not rows:
        return tongue.bar("Nobody is at work")
    ranks = {s: i for i, s in enumerate(("asks", "failed", "blocked", "waiting", "working", "checking", "done", "stopped"))}
    order = sorted(rows, key=lambda r: ranks.get(r.get("state") or "working", len(ranks)))
    return " ".join(one(r) for r in order)


def who(row):
    """Who asks, for the card and for the voice: "Coral, prices"."""
    return ", ".join(x for x in (named(row.get("name") or row["id"]), row.get("title")) if x)
