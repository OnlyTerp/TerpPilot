"""Who may touch what while several pairs of hands work at once. Everything has one owner: a window, a file, a sign-in, the clipboard, the front.

    with leases.HERE.join("blue", name="Blue") as blue:      this thread works as Blue. When the block ends, however it ends, all that Blue had is free
        with leases.HERE.take(None, leases.CLIPBOARD):       None: whoever this thread works as

No step runs without the lease of what it touches: TerpPilot.act, TerpPilot.check, Hands.call and the small functions that press and type all ask here. With no mate at
work they only look at HERE.crew, which is 0.

Nobody waits for ever. A ticket gets all of its things or none, in the order of asking. One that would close a circle of waiting is told so at once. A lease that nobody
used for its time, or whose owner is gone, is free again, and the late owner is told so before its next effect. What is in the middle of an effect is never taken away.
Without a mate's name a thread is TerpPilot's ordinary core, which does what he asked for himself: it may use his windows, but no mate's.
"""
import collections
import contextlib
import ctypes as c
import functools
import os
import re
import sys
import threading
import time
from ctypes import wintypes as w

CLIPBOARD, FRONT, MICROPHONE = ("clipboard",), ("front",), ("microphone",)
CAME = 1.0                      # seconds: a window that comes up so long after his last key or click came by itself
USING = 5.0                     # seconds: a window he had in front, or worked in, so lately is his
LONG, SHORT = 600.0, 5.0        # how long a mate keeps a window it does nothing in; and TerpPilot itself, which has no end at which it would let go
WAIT = 4.0                      # how long a step waits for its window: another mate rarely lets go of one before it is done
MOMENT = .12                    # how long a mate types in front before he has it back and it waits for the next pause
POLL = .05                      # who waits looks this often by itself
LOOK = .1                       # how often it is noted which window he is in, while there is a crew
GRACE = 2.0                     # seconds: an effect outside of a step is on its way for so long after need() at most. Until then nobody else gets the window, whatever ends meanwhile
SAYS = dict(window="{who} is working in that window, so nothing was done there. Use a window of your own",
            file="{who} is writing in {what}, and only one may do that. Do another part first, or read it only",
            browser_focus="{who} is typing in another window of this browser. Wait until that is through",
            site="{who} is signing in at {what} right now. Wait until that is through", clipboard="{who} is using the clipboard right now",
            front="{who} needs the keyboard right now", thread="{who} is dragging something in that program right now", open="{who} is just starting {what}",
            addon="{who} is in the middle of something with {what}", held="{who} is holding a key down", microphone="{who} is using the microphone")
HALF = "the user began to type or click just then and has the front again. The menu may not have been used: look before you choose it again"
PRESSED = "the user began to type or click just then and has the front again, so nothing was sent"
HIS = "the user is working in that window right now, so it was left alone. Use a window of your own, or wait until they are done there"
CIRCLE = "{who} waits for something of yours and has what you need, so nothing was done. Go on with something else first"
LOST = "you did nothing there for so long that the window was given to somebody else meanwhile. Look at it again before you go on"
ENDED = "this part of the work was stopped, so nothing more is done for it"
MET = "the user began to work in that window in the very moment this was done. Look at it again before anything else is done there"
SHEETS = re.compile(r"(?i)^https?://(docs\.google\.com/(?:document|spreadsheets|presentation|forms)(?:/u/\d+)?/d/[\w-]+|[\w.-]*\.(?:officeapps\.live|sharepoint)\.com/[^?#]*|(?:www\.)?notion\.(?:so|com)/[^?#]*)")
NAMED = re.compile(r"[*•●\s]*([^\\/:*?\"<>|]+\.[A-Za-z][A-Za-z0-9]{1,4})(?:[*•●\s]*(?:$| [-\u2013\u2014(\[]))")


class Taken(ValueError):
    """Somebody else has it. The words are for the brain."""


class Member:
    """One pair of hands, from join() to its end. A second join() under the same name is another one."""

    def __init__(self, id, name="", named=(), stopped=bool, thread=None):
        self.id, self.name, self.stopped, self.thread = id, name or str(id).capitalize(), stopped, thread
        self.named, self.ended, self.lost, self.mate = set(named), False, set(), bool(id)
        self.waited = self.front_wait = 0.0
        self.pause_wait = self.no_pause = False
        self.interrupted = False                 # sticky for this member: resume only with a fresh look and a new member
        self.managed = False                     # the lead can put this mate back to work
        self.permission = None                   # job-scoped check shared by workers and their continuation

    def gone(self):
        return self.ended or self.thread is not None and not self.thread.is_alive()

    def __repr__(self):
        return f"<{self.name}>"


ORDINARY = Member("", "TerpPilot")
HIM = Member("", "The user")


def me():
    """Who this thread works for. A hand of door.py works for whoever sent it."""
    t = threading.current_thread()
    while t is not None:
        if m := t.__dict__.get("crew"):
            return m
        t = t.__dict__.get("by")
    return ORDINARY


def bound(do):
    """The same function, for a thread of its own: it works for whoever is working here."""
    m = me()

    @functools.wraps(do)
    def go(*a, **more):
        threading.current_thread().crew = m
        return do(*a, **more)
    return go


class Entry:
    __slots__ = "member", "until", "limit", "count", "stays", "busy", "thread", "why", "sent"

    def __init__(self, member, thread, why):
        self.member, self.thread, self.why = member, thread, why
        self.until, self.limit, self.count, self.stays, self.busy = 0.0, 0.0, 0, False, 0          # count: how many blocks have it; stays: also after them; busy: effects that are going on
        self.sent = -99.0                       # when need() last said yes to something outside of a step


class Ticket:
    __slots__ = "member", "things"

    def __init__(self, member, things):
        self.member, self.things = member, things


class Desk:
    """What Windows says. A test has its own."""

    @staticmethod
    def count_input():
        import activity
        return activity.Watch(count=True)

    @staticmethod
    def title(hwnd):
        import native
        return native.title(hwnd)

    def __init__(self):
        self.u = u = c.WinDLL("user32")
        for name, args, back in (("GetAncestor", [w.HWND, w.UINT], w.HWND), ("GetForegroundWindow", [], w.HWND), ("IsWindow", [w.HWND], w.BOOL), ("GetWindowLongW", [w.HWND, c.c_int], c.c_long),
                                 ("GetWindowThreadProcessId", [w.HWND, c.c_void_p], w.DWORD), ("GetLastInputInfo", [c.c_void_p], w.BOOL), ("GetCursorPos", [c.POINTER(w.POINT)], w.BOOL)):
            f = getattr(u, name)
            f.argtypes, f.restype = args, back

    def root(self, hwnd):
        return self.u.GetAncestor(hwnd, 3) or hwnd          # through its owners: a dialog belongs to its program's window

    def thread(self, hwnd):
        return self.u.GetWindowThreadProcessId(hwnd, None)

    def loose(self, hwnd):
        """A menu, a list that dropped down, a message box that belongs to nobody: no window that somebody works in by itself."""
        name = c.create_unicode_buffer(20)
        self.u.GetClassNameW(w.HWND(hwnd), name, 20)
        return self.u.GetWindowLongW(hwnd, -16) & 0xC00000 != 0xC00000 or name.value == "#32770"

    def front(self):
        return self.u.GetForegroundWindow()

    def tick(self):
        last = (c.c_uint * 2)(8, 0)
        self.u.GetLastInputInfo(last)
        return last[1]

    def idle(self):
        return ((c.windll.kernel32.GetTickCount() - self.tick()) & 0xFFFFFFFF) / 1000

    def cursor(self):
        p = w.POINT()
        self.u.GetCursorPos(c.byref(p))
        return p.x, p.y

    def board(self):
        return self.u.GetClipboardSequenceNumber()

    def pressed(self):
        import native                           # here, because that one needs this file
        return any([native.since(k, "leases") for k in (1, 2, 4)])


class Hold:
    """What take() gives. Let go of it once, or use it with "with"."""

    def __init__(self, table, member, things):
        self.table, self.member, self.things = table, member, things

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.release()

    def release(self):
        things, self.things = self.things, ()
        if things:
            self.table._let_go(self.member, things)


class Leases:
    def __init__(self, desk=None, clock=time.monotonic):
        self._desk, self.clock = desk, clock
        self.crew, self.members, self.held, self.queue, self.watcher = 0, {}, {}, [], None         # crew: how many threads of mates there are. Every gate looks at this first
        self.news, self.eyes = threading.Condition(threading.Lock()), threading.Lock()
        self.fronted, self.hands, self.turns = {}, {}, 0        # window -> when he last had it in front; when he last worked in it; how often somebody else had the front
        self.writing = collections.Counter()    # his requests or dictations still open in each window
        self.seen, self.up, self.went = None, None, True        # the last look: (turns, tick, cursor); what was in front then; and did he go there, or did it just come up
        self.last = None                        # the window he went to last himself
        self.away, self.turn, self.touched = False, None, -99.0         # is somebody else in front right now, and its front.Turn; when he last touched the keyboard or the mouse
        self.board, self.wrote, self.copied = None, None, -99.0         # the number of the clipboard at the last look, the one that was ours, and when he last copied something
        self.waits = self.refused = self.met = 0        # met: how often he came to a window between the last look and the end of an effect there
        self.slowest, self.moments = 0.0, collections.deque(maxlen=500)         # how long the front was away: the longest, in seconds, and the last ones, in ms

    @property
    def desk(self):
        self._desk = self._desk or Desk()
        return self._desk

    # ---- who is there
    @contextlib.contextmanager
    def join(self, id, name="", named=(), stopped=bool):
        """This thread works as this mate from now on."""
        t = threading.current_thread()
        m = Member(id, name, [self.desk.root(h) for h in named], stopped, t)
        with self.news:
            if (old := self.members.get(id)) and not old.gone():
                raise Taken(f"{old.name} is at work already")
            if first := not self.at_work():     # before anybody counts as at work: what he does from then on is noted
                self.seen, self.up, self.touched = None, None, self.clock() - self.desk.idle()
                self.look()
            self.members[id], self.crew = m, self.crew + 1
        if first:
            self.watcher = threading.Thread(target=self._watch, daemon=True, name="whose-window")
            self.watcher.start()
        before, t.crew = t.__dict__.get("crew"), m
        try:
            yield m
        finally:
            t.crew = before
            self.free(m)
            with self.news:
                self.crew -= 1
                if self.members.get(id) is m:
                    del self.members[id]
                self.news.notify_all()

    def at_work(self):
        """How many mates are not over. One that was stopped in the middle of a call that never comes back is none, but it counts in `crew` until its thread ends: the gates have to stay for it."""
        return sum(not m.gone() for m in list(self.members.values()))

    def member(self, owner):
        return me() if owner is None else owner if isinstance(owner, Member) else self.members.get(owner) or self._no(f"nobody called {owner!r} is at work")

    @staticmethod
    def _no(why):
        raise Taken(why)

    def allow(self, owner, hwnd):
        """He named this window for that mate."""
        self.member(owner).named.add(self.desk.root(hwnd))

    def free(self, owner):
        """This mate is over. All it has is free at once, but for what it is in the middle of, an effect or a loan of the clipboard: that when it has given it back. Nothing more is done in its name."""
        m = owner if isinstance(owner, Member) else self.members.get(owner)
        if m is None or not m.mate:
            return
        with self.news:
            m.ended = True
            self.queue[:] = [t for t in self.queue if t.member is not m]
            for thing in [x for x, e in self.held.items() if e.member is m and not e.busy and not e.count and self.clock() - e.sent > GRACE]:
                del self.held[thing]
            self.news.notify_all()
        if not self.at_work() and (front := sys.modules.get("front")):
            front.close()                       # its helper ends with the crew

    def who(self, thing):
        """The name of whoever has it, or None."""
        with self.news:
            if thing[0] == "window" and thing[1] in self.writing:
                return HIM.name
            e = self.held.get(thing)
            return e.member.name if e and not self._over(thing, e) else None

    def table(self):
        with self.news:
            return [dict(who=e.member.name, id=e.member.id, thing=x, why=e.why, busy=bool(e.busy)) for x, e in self.held.items()]

    # ---- his windows
    def _watch(self):
        while self.watcher is threading.current_thread() and self.at_work():
            self.look()
            if self.up and not self.went and not self.away:
                self.give_back()
            time.sleep(LOOK)

    def give_back(self):
        """A window of a mate came up by itself, as new ones of many programs do, and took his keyboard. His own comes back, unless he has begun to work in the new one."""
        up, his = self.up, self.last
        if his and his != up and (e := self.held.get(("window", up))) and e.member.mate and not self._his(up, True) and self.desk.root(self.desk.front()) == up and self.desk.thread(his):
            import front                        # here, because that one needs this file
            front.bring(his)

    def look(self):
        """Note which window he is in. Without a hook: when Windows last had any input, and what was in front then. What happened while somebody else had the front was not his."""
        d = self.desk
        with self.eyes:
            tick, at, front, now, pressed, board = d.tick(), d.cursor(), d.front(), self.clock(), d.pressed(), d.board()
            if board != self.board:
                if self.board is not None and board != self.wrote:
                    self.copied = now
                self.board = board
            was, self.seen = self.seen, (self.turns, tick, at)
            if not was and front:               # the crew is just beginning: what is in front is his
                self.up, self.went = d.root(front), True
                self.last = self.up
                self.fronted[self.up] = now
            if self.away or not was or was[0] != self.turns:
                return
            if tick != was[1]:
                self.touched = now
            if not front:
                return
            front = d.root(front)
            if front != self.up:
                if self.went and self.up:
                    self.fronted[self.up] = now         # the five seconds start when he leaves, not at his last key
                self.went, self.up = self.up is None or now - self.touched < CAME, front
            if self.went:
                self.fronted[front], self.last = now, front
            if tick != was[1] and (at == was[2] or pressed):         # a key, a click or the wheel. Moving the mouse over a window is no work in it
                self.went = True
                self.worked(front)
            for all_ in (self.fronted, self.hands):
                while len(all_) > 200:
                    del all_[next(iter(all_))]

    def worked(self, hwnd):
        """He pressed or typed something in this window."""
        root = self.desk.root(hwnd)
        self.hands[root] = self.clock()
        if self.up == root:
            self.went = True
        e = self.held.get(("window", root))
        if e and e.member.managed:
            e.member.interrupted = True

    @contextlib.contextmanager
    def personal(self, hwnd):
        """A whole dictation or local request, never one claim per letter."""
        root = self.desk.root(hwnd)
        with self.news:
            self.writing[root] += 1
            self.worked(root)
            previous = self.held.get(("window", root))
            self.news.notify_all()
        try:
            yield previous if previous and previous.busy and previous.member.mate else None
        finally:
            with self.news:
                self.worked(root)
                self.writing[root] -= 1
                if not self.writing[root]:
                    del self.writing[root]
                self.news.notify_all()

    def his(self, hwnd, only_hand=False):
        """Is he using this window? only_hand: having it in front does not count, as with one that came up by itself."""
        if self.crew:
            self.look()
        root = self.desk.root(hwnd)
        return self._his(root, only_hand)

    def _his(self, root, only_hand=False):
        return root in self.writing or self.clock() - max(self.hands.get(root, -99.0), -99.0 if only_hand else self.fronted.get(root, -99.0)) < USING

    # ---- what is a thing
    def window(self, hwnd):
        """A window with all that belongs to it: its dialogs, its menus, its lists that drop down."""
        d = self.desk
        thing = "window", d.root(hwnd)
        if thing not in self.held and self.held and d.loose(thing[1]):
            thread = d.thread(thing[1])
            near = [x for x, e in list(self.held.items()) if x[0] == "window" and e.thread == thread]
            if thread and len(near) == 1:
                return near[0]
        return thing

    # ---- taking
    def take(self, owner, *things, wait=20.0, why="", limit=LONG, stay=False, cancelled=None):
        """All of these things or none. stay: they are kept after the block too, until the mate ends or does nothing with them for `limit` seconds."""
        m, things = self.member(owner), tuple(dict.fromkeys(things))
        self._get(m, things, wait, limit, why, stay, 0, cancelled)
        return Hold(self, m, things)

    def claim(self, hwnd, why=""):
        """This window came up for me. It may be in front, as new windows are, but not one that he worked in."""
        m = me()
        if not m.mate:
            return
        self.look()
        if self._his(self.desk.root(hwnd), True):
            raise Taken(HIS)
        m.named.add(self.desk.root(hwnd))
        self._get(m, (self.window(hwnd),), 0, LONG, why, True, 0)

    def _get(self, m, things, wait, limit, why, stay, busy, cancelled=None):
        begun, ticket, waited = self.clock(), Ticket(m, things), False
        look = m.mate and any(x[0] == "window" for x in things)
        with self.news:
            self.queue.append(ticket)
            try:
                while True:
                    if m.gone() and m.mate:
                        raise Taken(ENDED)
                    if look:
                        self.look()
                        if busy and m.permission:
                            for item in things:
                                if item[0] == "window":
                                    m.permission(item[1])
                    by, thing = self._blocked(ticket)
                    if m.managed and by is HIM:
                        m.interrupted = True
                    if m.interrupted:
                        raise Taken(HIS)
                    if look:
                        # _blocked can be the first observer of expiry. Don't silently
                        # reacquire the same number for a step based on the old window.
                        for x in things:
                            if x[0] != "window":
                                continue
                            if x in m.lost:
                                m.lost.remove(x)
                                raise Taken(LOST)
                            e = self.held.get(x)
                            if e and e.member is m and e.thread != self.desk.thread(x[1]):
                                if not e.busy and not e.count:
                                    del self.held[x]
                                raise Taken(LOST)
                    if by is None:
                        break
                    if not waited:
                        waited, self.waits = True, self.waits + 1
                    if by is not HIM and self._waits_for(by, m, set()):
                        raise Taken(CIRCLE.format(who=by.name))
                    left = begun + wait - self.clock()
                    if left <= 0 or m.stopped() or cancelled and cancelled():
                        raise Taken(HIS if by is HIM else SAYS[thing[0]].format(who=by.name, what=thing[1] if len(thing) > 1 else ""))
                    self.news.wait(min(POLL, left))          # not only for news: he goes on to another window, and a time runs out, without any
            except Taken:
                self.refused += 1
                raise
            finally:
                if waited and m.mate:
                    if FRONT in things:
                        m.front_wait += self.clock() - begun
                    else:
                        m.waited += self.clock() - begun
                if ticket in self.queue:
                    self.queue.remove(ticket)
                self.news.notify_all()          # whoever stood behind this one
            now = self.clock()
            for x in things:
                e = self.held.get(x)
                if e is None:
                    e = self.held[x] = Entry(m, self.desk.thread(x[1]) if x[0] == "window" else 0, why)
                e.limit, e.count, e.busy = max(limit, e.limit), e.count + (not stay and not busy), e.busy + busy
                e.stays, e.until = e.stays or stay, now + e.limit
                m.lost.discard(x)

    def _let_go(self, m, things):
        with self.news:
            for x in things:
                e = self.held.get(x)
                if e is None or e.member is not m or not e.count:
                    continue
                e.count -= 1
                self._drop(x, e)
            self.news.notify_all()

    def _drop(self, x, e):
        if not e.busy and not e.count and self.clock() - e.sent > GRACE and (e.member.ended or e.member.interrupted or not e.stays):
            del self.held[x]

    def _over(self, thing, e):
        """Is this lease no longer worth anything?"""
        if e.member.thread is not None and not e.member.thread.is_alive():
            return True
        if e.busy or self.clock() - e.sent <= GRACE:
            return False
        return ((e.member.ended or e.member.interrupted) and not e.count or self.clock() > e.until or thing[0] == "window" and self.desk.thread(thing[1]) != e.thread)

    def _blocker(self, m, thing):
        """Who keeps this one from having that thing."""
        e = self.held.get(thing)
        if e and self._over(thing, e):
            e.member.lost.add(thing)
            del self.held[thing]
            e = None
        if e and e.member is not m:
            return e.member
        if thing[0] == "window":
            thread = e.thread if e else self.desk.thread(thing[1])
            if (t := self.held.get(("thread", thread))) and t.member is not m and not self._over(("thread", thread), t):
                return t.member
            if m.mate and (thing[1] not in m.named or m.managed) and self._his(thing[1], e is not None or thing[1] in m.named):
                return HIM
        elif thing[0] == "thread":
            return next((o.member for x, o in self.held.items() if x[0] == "window" and o.thread == thing[1] and (o.busy or o.count) and o.member is not m), None)
        elif thing[0] == "browser_focus":
            # Each browser process has its own keyboard. Native drop-downs
            # and menus (pid None) also need focus across process boundaries.
            if thing[1] is not None:
                popup = ("browser_focus", None)
                other = self.held.get(popup)
                if other and other.member is not m and not self._over(popup, other):
                    return other.member
            else:
                return next((o.member for x, o in self.held.items() if x[0] == "browser_focus"
                             and o.member is not m and not self._over(x, o)), None)

    def _blocked(self, ticket):
        m = ticket.member
        for x in ticket.things:
            if by := self._blocker(m, x):
                return by, x
        for t in self.queue:
            if t is ticket:
                break
            if t.member is not m and (both := set(t.things).intersection(ticket.things)) and not self._waits_for(t.member, m, set()) and not any(self._blocker(t.member, x) is HIM for x in t.things):
                return t.member, both.pop()     # it asked first. Not if it stands there because of me, or because of him: that can take long
        return None, None

    def _waits_for(self, a, b, been):
        """Can a not go on before b lets go of something?"""
        if a in been:
            return False
        been.add(a)
        for t in self.queue:
            if t.member is a:
                for x in t.things:
                    by = self._blocker(a, x)
                    if by is None or by is HIM or by is ORDINARY and (e := self.held.get(x)) and not e.count:       # those end by themselves in a moment
                        continue
                    if by is b or self._waits_for(by, b, been):
                        return True
        return False

    # ---- the gates
    def step(self, hwnd, *more, wait=WAIT):
        """Around an effect in a window: until it ends nobody else gets that window, whatever its time. A mate keeps the window afterwards."""
        return Step(self, me(), self.window(hwnd), more, wait)

    def need(self, hwnd):
        """Right before something is sent to a window: the last look. Between it and the effect he can still come, as Windows has no lock against him; Step looks again behind it."""
        m = me()
        if m.ended:
            raise Taken(ENDED)
        thing = self.window(hwnd)
        if m.permission:
            m.permission(thing[1])
        e = self.held.get(thing)
        if e and e.member is m and (e.busy or self.clock() < e.until) and e.thread == self.desk.thread(thing[1]):
            if m.mate and (m.managed or thing[1] not in m.named) and self.his(thing[1], True):
                m.interrupted = m.managed
                raise Taken(HIS)
            if m.interrupted:
                raise Taken(HIS)
            now = self.clock()
            e.until = now + e.limit
            if not e.busy:
                e.sent = now
                if self.held.get(thing) is not e:            # it ended just now
                    raise Taken(ENDED if m.ended else LOST)
            return
        if thing in m.lost:
            m.lost.discard(thing)
            raise Taken(LOST)
        self._get(m, (thing,), WAIT, LONG if m.mate else SHORT, "", True, 0)
        if e := self.held.get(thing):
            e.sent = self.clock()

    def sure(self, thing):
        """Is this still mine? For what has a time limit and is used in several goes, as the clipboard. Counts from anew."""
        m, e = me(), self.held.get(thing)
        if m.ended:
            raise Taken(ENDED)
        if not e or e.member is not m:
            raise Taken(LOST if not e else SAYS[thing[0]].format(who=e.member.name, what=""))
        e.until = self.clock() + e.limit

    def effect(self, tool, hwnd):
        """Around a call of the driver that does something."""
        if tool in ("bring_to_front", "invoke_menu"):
            self.quiet()
            if self.turn and self.turn.pressed() and me() is self.held[FRONT].member and hwnd != self.turn.his:
                raise Taken(PRESSED)
        return self.step(hwnd) if self.crew and hwnd and tool != "bring_to_front" else contextlib.nullcontext()

    def quiet(self, wait=1.0):
        """Before real keys, or another window in front, outside of front.Turn. For him it waits until nobody has the front; a mate may do that only in its own moment."""
        m, end = me(), time.monotonic() + wait
        e = self.held.get(FRONT)
        if self.away and e and e.member is m:
            return
        if m.mate:
            raise Taken("a mate may only do that in a moment of its own, so nothing was sent")
        while self.away and time.monotonic() < end:
            time.sleep(.01)

    def open_to(self, hwnd):
        """Could this thread work in that window now? Always, while nobody else is at work."""
        if not self.crew:
            return True
        m, thing = me(), self.window(hwnd)
        m.mate and self.look()
        with self.news:
            return self._blocker(m, thing) is None

    def mine(self, hwnd):
        e = self.held.get(self.window(hwnd))
        return bool(e) and e.member is me()

    def done(self, kind):
        """This one needs nothing of this kind any more."""
        m = me()
        if any(x[0] == kind and e.member is m for x, e in list(self.held.items())):
            with self.news:
                for x in [x for x, e in self.held.items() if x[0] == kind and e.member is m and not e.busy and not e.count]:
                    del self.held[x]
                self.news.notify_all()


class Step:
    def __init__(self, table, member, thing, more, wait):
        self.table, self.member, self.things, self.wait, self.met = table, member, (thing, *more), wait, False

    def __enter__(self):
        t, m = self.table, self.member
        if self.things[0] in m.lost:
            m.lost.discard(self.things[0])
            raise Taken(LOST)
        t._get(m, self.things, self.wait, LONG if m.mate else SHORT, "", False, 1)
        self.begun = t.clock()

    def __exit__(self, *_):
        t, m, root = self.table, self.member, self.things[0][1]
        if m.mate and root not in m.named:      # the second look
            t.look()
            if t.hands.get(root, -99.0) > self.begun or root in t.writing:
                self.met, t.met = True, t.met + 1
        with t.news:
            for x in self.things:
                if (e := t.held.get(x)) and e.member is m:
                    e.busy -= 1
                    e.stays, e.until = e.stays or x[0] in ("window", "file", "site"), t.clock() + e.limit
                    t._drop(x, e)
            t.news.notify_all()


HERE = Leases()


# ---- names of things ---------------------------------------------------------------
def window(hwnd):
    return HERE.window(hwnd)


def file(path):
    """A file by its full path, a document on the web by its address."""
    if m := SHEETS.match(str(path)):
        return "file", re.sub(r"/u/\d+", "", m[1]).casefold()
    return "file", os.path.normcase(os.path.realpath(path))


def site(host):
    return "site", str(host or "").casefold().removeprefix("www.")


def app(name):
    return "open", re.sub(r"(?i)\.exe$", "", str(name)).casefold()


def addon(name):
    return "addon", name


def document(window):
    """The document this window shows, if it can be open in a second one as well: by its address, or by the name in the title. Two of one name count as the same one: they wait for nothing worse than each other."""
    if hasattr(window, "tap"):
        m = SHEETS.match(str(getattr(window, "url", "") or ""))
        return m and file(m[0])
    m = NAMED.match(str(getattr(window, "title", "") or ""))
    return m and ("file", m[1].strip().casefold())


# ---- the hooks -----------------------------------------------------------------------
def need(hwnd, error=Taken):
    """For the functions that press and type: may this thread do that in this window?"""
    if HERE.crew:
        try:
            HERE.need(hwnd)
        except Taken as e:
            if error is Taken:
                raise
            raise error(str(e)) from None


def personal(core, window):
    if me() is ORDINARY and not core.guest and window and (hwnd := window.at.get("window_id")):
        return HERE.personal(hwnd)
    return contextlib.nullcontext()


def request(run):
    @functools.wraps(run)
    def start(self, goal, window, *a, **kw):
        if not HERE.crew:
            return run(self, goal, window, *a, **kw)
        with personal(self, window):
            return run(self, goal, window, *a, **kw)
    return start


def gated(error, more=lambda step, window: ()):
    """Around TerpPilot.act: the window, and what else the step needs, belong to this one until the step has ended."""
    def wrap(act):
        @functools.wraps(act)
        def step(self, step, window, *a, **named):
            try:
                if not HERE.crew:
                    return act(self, step, window, *a, **named)
                with personal(self, window), (one := HERE.step(window.at["window_id"], *more(step, window))):
                    back = act(self, step, window, *a, **named)
                if one.met:
                    self.told.append(MET)       # not taken back: that would be one more effect in a window he works in
                return back
            except Taken as e:
                raise error(str(e)) from e
        return step
    return wrap


# ---- one keyboard for each thread of a program -----------------------------------------
_joins, _joining = {}, threading.Lock()


def joined(hwnd):
    """While one of our threads shares the keyboard of a window's thread. A second one there would press its keys with the ctrl of the first; one in another program is no matter."""
    thread = HERE.desk.thread(hwnd)
    with _joining:
        return _joins.setdefault(thread, threading.RLock())


def alone(do):
    """One of these at a time for the windows of one thread. The window is the first thing it is given, or belongs to the object."""
    @functools.wraps(do)
    def go(it, *a, **more):
        with joined(it if isinstance(it, int) else getattr(it, "hwnd", None) or it.at["window_id"]):
            return do(it, *a, **more)
    return go
