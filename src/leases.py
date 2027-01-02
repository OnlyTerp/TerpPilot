"""Who may touch what while several workers of a swarm run at once. Everything has one owner at a time: a window, a file, a sign-in, the clipboard, the front.

    table = LeaseTable()
    table.take("w1", [window(hwnd), CLIPBOARD], timeout=4)     all of them or none, in the order of asking. Another worker that has one: it waits, at most timeout seconds
    with table.using("w1", [window(hwnd)]):                    before every effect: still ours? It is not taken away while the effect runs
    table.release_all("w1")                                    the worker is through or stopped: everything it had is free, and what it waited for is given up

Nobody waits for ever. A request that would close a circle of waiting (Blue has the window Coral waits for, and waits for Coral's clipboard) is refused at once with
DeadlockError, and nothing of it is taken. A lease that nobody used for its time is free again when somebody else needs it, and the late owner hears LeaseLostError
before its next effect. The front, his own keyboard and mouse, is never taken for a window that he typed or clicked in during the last USING seconds: that is his.
touched_user counts how often the swarm did take the front, which is what crewlook.Look.over() shows him at the end.
"""
import contextlib
import ctypes as c
import os
import threading
import time
from urllib.parse import urlsplit

CLIPBOARD, FRONT = "clipboard", "front"
KINDS = ("window", "file", "site")          # these name a thing after the colon: window:<hwnd>, file:<path>, site:<domain>
USING = 5.0                                 # seconds: a window he typed or clicked in so lately is his
TTL = 600.0                                 # seconds a lease lasts without being used, unless the taker says otherwise
WAIT = 4.0                                  # seconds a request waits for its things, unless the taker says otherwise
POLL = .05                                  # who waits looks this often by itself: a lease can run out without anybody letting go of it
OURS = .25                                  # seconds after the swarm gave the front back in which input is still counted as its own


class LeaseError(RuntimeError):
    """Something was not given. The words say who has it."""


class LeaseTimeout(LeaseError):
    """Somebody else kept it for longer than the request could wait."""


class DeadlockError(LeaseError):
    """Waiting would close a circle: everybody in it would wait for ever."""


class LeaseLostError(LeaseError):
    """It was ours, but it ran out or was given back, and somebody else may have it now. Look again before anything else is done there."""


class LeaseCancelled(LeaseError):
    """The worker was stopped while it waited."""


class UserActiveError(LeaseError):
    """He is working in that window himself right now, so the front was left to him."""


def window(hwnd):
    hwnd = int(hwnd)
    if hwnd <= 0:
        raise ValueError(f"no window has the handle {hwnd}")
    return f"window:{hwnd}"


def file(path):
    """The same file is one lease however it is written: case, slashes and dots do not count on Windows."""
    if not str(path or "").strip():
        raise ValueError("a file lease needs a path")
    return "file:" + os.path.normcase(os.path.normpath(os.path.abspath(str(path))))


def site(domain):
    """One sign-in at a time per site: www.example.com, https://Example.com:443/login and example.com are one."""
    text = str(domain or "").strip()
    host = (urlsplit(text if "://" in text else "//" + text).hostname or "").rstrip(".")
    host = host[4:] if host.startswith("www.") else host
    if not host:
        raise ValueError(f"no site in {domain!r}")
    return "site:" + host


def normal(thing):
    """A resource as the table keeps it. Only the kinds above: anything else is a mistake in the caller, not something to lock by accident."""
    thing = str(thing).strip()
    if thing in (CLIPBOARD, FRONT):
        return thing
    kind, _, what = thing.partition(":")
    if kind == "window":
        return window(what)
    if kind == "file":
        return file(what)
    if kind == "site":
        return site(what)
    raise ValueError(f"{thing!r} is no resource. There are {CLIPBOARD}, {FRONT}, " + ", ".join(f"{k}:..." for k in KINDS))


def his_input():
    """Where he is at work on this PC: (the top window in front, seconds since his last key or click). None where Windows cannot say."""
    if os.name != "nt":
        return None
    from ctypes import wintypes as w

    class LastInput(c.Structure):
        _fields_ = [("cbSize", w.UINT), ("dwTime", w.DWORD)]
    u, k = c.WinDLL("user32"), c.WinDLL("kernel32")
    u.GetForegroundWindow.restype, u.GetAncestor.restype, u.GetAncestor.argtypes = w.HWND, w.HWND, [w.HWND, w.UINT]
    k.GetTickCount.restype = w.DWORD
    last = LastInput(c.sizeof(LastInput), 0)
    front = u.GetForegroundWindow()
    if not front or not u.GetLastInputInfo(c.byref(last)):
        return None
    return int(u.GetAncestor(front, 3) or front), ((k.GetTickCount() - last.dwTime) & 0xFFFFFFFF) / 1000


class Lease:
    __slots__ = "worker", "thing", "until", "ttl", "busy"

    def __init__(self, worker, thing, until, ttl):
        self.worker, self.thing, self.until, self.ttl, self.busy = worker, thing, until, ttl, 0        # busy: effects running with it right now. Never taken away then


class Ticket:
    __slots__ = "worker", "things", "cancelled"

    def __init__(self, worker, things):
        self.worker, self.things, self.cancelled = worker, things, False


class LeaseTable:
    """clock: for the age of leases and of his last touch; a test has its own. user: his_input or something like it, None to go only by user_touched()."""

    def __init__(self, clock=time.monotonic, user=his_input):
        self.clock, self.user = clock, user
        self.cond = threading.Condition()
        self.held, self.queue, self.lost, self.his = {}, [], {}, {}            # thing: Lease; waiting tickets in order; worker: things it lost; hwnd: when he touched it
        self.touched_user, self.front_ended = 0, float("-inf")

    # ---- asking
    def take(self, worker, things, timeout=WAIT, ttl=TTL, target=None):
        """All of these for this worker, or none. target: the window the front is for, when it is not among them."""
        if not worker:
            raise ValueError("a lease needs a worker")
        things = tuple(dict.fromkeys(map(normal, things)))
        if not things:
            return things
        front = self.front_target(things, target) if FRONT in things else None
        end = time.monotonic() + timeout
        with self.cond:
            if front:
                self.leave_his(front)
            ticket = Ticket(worker, things)
            self.queue.append(ticket)
            try:
                while True:
                    if ticket.cancelled:
                        raise LeaseCancelled(f"{worker} was stopped while it waited for {', '.join(things)}")
                    blockers = self.blockers(ticket)
                    if not blockers:
                        if front:
                            self.leave_his(front)
                        self.grant(worker, things, ttl)
                        return things
                    if self.circle(worker):
                        raise DeadlockError(f"{worker} would wait for {', '.join(sorted(blockers))}, and that waits for {worker}: nothing was taken")
                    left = end - time.monotonic()
                    if left <= 0:
                        raise LeaseTimeout(f"{', '.join(sorted(blockers))} kept {', '.join(things)} for longer than {timeout:g} s")
                    self.cond.wait(min(left, POLL))
            finally:
                if ticket in self.queue:
                    self.queue.remove(ticket)
                    self.cond.notify_all()

    @contextlib.contextmanager
    def hold(self, worker, things, timeout=WAIT, ttl=TTL, target=None):
        """take(), and give back what was taken here when the block ends, however it ends."""
        got = self.take(worker, things, timeout, ttl, target)
        try:
            yield got
        finally:
            self.release(worker, got)

    @contextlib.contextmanager
    def using(self, worker, things):
        """Around one effect: the worker still has all of these, and keeps them at least until the effect is over. Its time starts again."""
        things = tuple(dict.fromkeys(map(normal, things)))
        with self.cond:
            self.check(worker, things)
            now = self.clock()
            for t in things:
                lease = self.held[t]
                lease.busy, lease.until = lease.busy + 1, now + lease.ttl
        try:
            yield
        finally:
            with self.cond:
                now = self.clock()
                for t in things:
                    lease = self.held.get(t)
                    if lease and lease.worker == worker:
                        lease.busy, lease.until = max(0, lease.busy - 1), now + lease.ttl

    def check(self, worker, things):
        """Raises LeaseLostError unless this worker has every one of these right now."""
        things = tuple(map(normal, things))
        with self.cond:
            now = self.clock()
            for t in things:
                lease = self.live(t, now)
                if t in self.lost.get(worker, ()):
                    raise LeaseLostError(f"{worker} had {t} for longer than it used it, so it was given up. Look at it again before you go on")
                if not lease or lease.worker != worker:
                    raise LeaseLostError(f"{worker} does not have {t}" + (f": {lease.worker} has it" if lease else ""))

    def renew(self, worker):
        """Its time starts again, for all that this worker has."""
        with self.cond:
            now = self.clock()
            for lease in list(self.held.values()):
                if lease.worker == worker and self.live(lease.thing, now):
                    lease.until = now + lease.ttl

    # ---- giving back
    def release(self, worker, things=None):
        """These, or all that this worker has. How many were given back."""
        with self.cond:
            gone = [t for t, lease in self.held.items() if lease.worker == worker and (things is None or t in things)]
            for t in gone:
                self.drop(t)
            self.cond.notify_all()
            return len(gone)

    def release_all(self, worker):
        """The worker is through or stopped: all it had is free, what it waits for it will not get, and what it lost is forgotten."""
        with self.cond:
            for ticket in self.queue:
                if ticket.worker == worker:
                    ticket.cancelled = True
            self.lost.pop(worker, None)
            return self.release(worker)

    # ---- him
    def user_touched(self, hwnd, at=None):
        """He typed or clicked in this window just now. Told by whoever watches his input."""
        with self.cond:
            self.his[int(hwnd)] = self.clock() if at is None else at

    def front_target(self, things, target):
        windows = [int(t.split(":", 1)[1]) for t in things if t.startswith("window:")]
        if target is not None:
            return int(target)
        if len(windows) != 1:
            raise ValueError("the front is taken for one window: name it among the things or as target")
        return windows[0]

    def leave_his(self, hwnd):
        """Raises UserActiveError when this window is his right now."""
        now = self.clock()
        at = self.his.get(hwnd)
        if at is not None and now - at < USING:
            raise UserActiveError(f"he is working in window {hwnd} right now, so the front was left to him")
        seen = self.user() if self.user and not self.held.get(FRONT) else None
        if seen and seen[0] == hwnd and seen[1] < USING and now - seen[1] > self.front_ended + OURS:          # input while the swarm had the front was the swarm's own
            self.his[hwnd] = now - seen[1]
            raise UserActiveError(f"he is working in window {hwnd} right now, so the front was left to him")

    # ---- inside, with the lock held
    def live(self, thing, now):
        """Who has it, or None. One that ran out and is not in the middle of an effect is given up here, and its owner is told before its next effect."""
        lease = self.held.get(thing)
        if lease and not lease.busy and now >= lease.until:
            self.lost.setdefault(lease.worker, set()).add(thing)
            self.drop(thing)
            return None
        return lease

    def drop(self, thing):
        if self.held.pop(thing, None) and thing == FRONT:
            self.front_ended = self.clock()

    def grant(self, worker, things, ttl):
        now = self.clock()
        lost = self.lost.get(worker)
        for t in things:
            if lost:
                lost.discard(t)               # taken again: whoever takes it anew has looked again
            lease = self.held.get(t)
            if lease and lease.worker == worker:
                lease.until, lease.ttl = now + ttl, ttl
            else:
                self.held[t] = Lease(worker, t, now + ttl, ttl)
                if t == FRONT:
                    self.touched_user += 1

    def blockers(self, ticket):
        """The workers this ticket waits for: who has one of its things, and who asked for one of them before it did."""
        now, mine = self.clock(), set()
        out = set()
        for t in ticket.things:
            lease = self.live(t, now)
            if lease and lease.worker != ticket.worker:
                out.add(lease.worker)
            elif lease:
                mine.add(t)
        wanted = set(ticket.things) - mine
        for other in self.queue:
            if other is ticket:
                break
            if other.worker != ticket.worker and not other.cancelled and wanted & set(other.things):
                out.add(other.worker)
        return out

    def circle(self, worker):
        """Does what this worker waits for wait, through others, for this worker?"""
        waits = {}
        for t in self.queue:
            if not t.cancelled:
                waits.setdefault(t.worker, set()).update(self.blockers(t))
        seen, todo = set(), list(waits.get(worker, ()))
        while todo:
            w = todo.pop()
            if w == worker:
                return True
            if w not in seen:
                seen.add(w)
                todo += waits.get(w, ())
        return False

    # ---- to look at
    def holder(self, thing):
        with self.cond:
            lease = self.live(normal(thing), self.clock())
            return lease.worker if lease else None

    def holdings(self, worker):
        with self.cond:
            now = self.clock()
            return sorted(t for t in list(self.held) if (lease := self.live(t, now)) and lease.worker == worker)
