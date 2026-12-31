"""His stop does not wait for a call that nobody can end: Windows describing a page with thousands of lines, a program that does not answer, a big file.

While a request is at work, such a call runs on a thread of its own ("hand", see door.py), and the request waits for it here. When he says stop, the request
goes on at once and the call is left behind. Its answer is thrown away, and whatever that hand is asked to do from then on, it hears that he said stop.

What is begun has to end well all the same: a mouse button is let go, a list goes back to where it was. For that there is GRACE, in which calls are still
waited for. Where even a slow one has to end, whoever makes it says so with through().

Outside a request nothing changes: then these are ordinary calls. The way over the hand costs about 15 microseconds.
"""
import contextlib
import ctypes
import functools
import re
import sys
import threading
import time
from types import SimpleNamespace

import door

GRACE = .05             # seconds after his stop in which calls are still waited for
TICK = .01              # how often it looks whether he said stop
sys.setswitchinterval(.001)        # see during()


class Halt(Exception):
    """The user said stop."""

    def __init__(self, *given):
        """Giving back what another program lent, such as a row of its page, waits for that program too, and Python does it as soon as nobody has it any more: here, while the request ends.
        So a hand keeps whatever is in use up to here for a moment longer, and then it is the one that waits."""
        super().__init__(*given)
        door.hand(lambda using=sys._getframe(1): pause(.5))


class Watch:
    """Whether he said stop to one request, and since when that is known here."""

    def __init__(self, stopped):
        self.stopped, self.since = stopped, None

    def left(self):
        """Seconds for which a call may still be waited for. Nothing while he has not said stop."""
        if door.left():                         # this hand was left behind, because a side question took too long. That is no stop of his, and the request goes on without it
            return door.Gone.left()
        if self.since is None:
            if not self.stopped():
                return None
            self.since = time.perf_counter()
        return self.since + GRACE - time.perf_counter()


@contextlib.contextmanager
def under(one):
    me = threading.current_thread()
    had = vars(me).get("watch", me)
    me.watch = one
    try:
        yield
    finally:
        if had is me:
            del me.watch
        else:
            me.watch = had


@contextlib.contextmanager
def during(stopped):
    """For as long as this lasts, what this thread does ends when stopped() says so.
    Beside a thread that calculates, such as one that reads a big file, Python hands over only when Windows' clock ticks, usually every 16 ms, and a stop goes through some twenty hands.
    So the clock ticks every millisecond meanwhile, and for a second more: what came of the request is still being told then."""
    clock = ctypes.WinDLL("winmm")
    clock.timeBeginPeriod(1)
    try:
        with under(Watch(stopped)):
            yield
    finally:
        late = threading.Timer(1, clock.timeEndPeriod, (1,))
        late.daemon = True
        late.start()


def through():
    """What is done here is waited for to its end, also after a stop: something is being put back."""
    return under(None)


class Last(Watch):
    """Goes on after his stop as if nothing had happened, but only so long."""

    def __init__(self, stopped, most):
        super().__init__(stopped)
        self.most = most

    def left(self):
        left = super().left()
        return None if left is None or left > GRACE - self.most else 0


def finish(most=.5):
    """A last look at what was done until his stop. It may take longer than GRACE, but a program that does not answer holds nothing up for long."""
    now = door.watch()
    return under(now and Last(now.stopped, most))


def stopped():
    """Did he say stop to the request that this thread works for?"""
    now = door.watch()
    return bool(now) and now.left() is not None


def check():
    """For a long loop: ends it here when he said stop."""
    if stopped():
        raise Halt()


def over(now):
    left = now.left()
    return left is not None and left <= 0


def ask(call, *given, leave=None, **named):
    """call(...), but no longer than his stop allows. leave: told which hand is left behind, right after that."""
    now = door.watch()
    if now is None:
        return call(*given, **named)
    if over(now):
        raise Halt()
    done, lock, got = threading.Event(), threading.Lock(), []

    def job():
        me = threading.current_thread()
        me.watch = None                         # it is waited for here already
        try:
            got[:] = True, call(*given, **named)
        except BaseException as e:
            got[:] = False, e
        finally:
            del me.watch
            with lock:
                done.set()
    hand = door.hand(job)
    while not done.wait(TICK):
        if over(now):
            with lock:
                if done.is_set():
                    break
                hand.left = True
            if leave:
                leave(hand)
            raise Halt()
    ok, answer = got
    if ok:
        return answer
    try:
        raise answer
    finally:
        got.clear()                             # else the error and this frame keep each other alive, and all that was read with them
        answer = None


def aside(call):
    """The same function, asked that way."""
    @functools.wraps(call)
    def asked(*given, **named):
        return ask(call, *given, **named)
    return asked


LOCAL = re.compile(r"Cached|^(?:Create|Compare|condition$|_)|^(?:TransactionTimeout|ConnectionTimeout|AutoSetFocus)$|Handler|NativeArray|Object$|^(?:Poll|Get)\w*Programmatic|^(?:Raw|Control|Content)View|^Reserved|^ProxyFactory|^Length$|^GetElement$")


def windows(parts):
    """Whatever Windows' accessibility asks another program, it asks aside from here on. parts: the module with its interfaces. What it answers by itself stays as it is."""
    for name, kind in list(vars(parts).items()):
        if not (name.startswith("IUIAutomation") and isinstance(kind, type)) or name.endswith(("Condition", "Array", "Request", "Handler", "Factory", "Entry", "Mapping")):
            continue
        for what, call in list(vars(kind).items()):
            if what.startswith("_") or LOCAL.search(what):
                continue
            if isinstance(call, property):
                setattr(kind, what, property(aside(call.fget), call.fset, call.fdel, call.__doc__))
            elif callable(call):
                setattr(kind, what, aside(call))


def sleep(seconds):
    """time.sleep that ends with his stop."""
    now = door.watch()
    if now is None:
        return time.sleep(seconds)
    end = time.perf_counter() + seconds
    while True:
        if over(now):
            raise Halt()
        rest = end - time.perf_counter()
        if rest <= 0:
            return
        time.sleep(min(rest, TICK))


pause = time.sleep              # to its end, also after a stop: for where a button is down
clock = SimpleNamespace(**dict(vars(time), sleep=sleep))         # the module time, for whoever works for a request: its sleep ends with his stop


@contextlib.contextmanager
def held(lock):
    """with lock, but whoever else has it does not hold up his stop."""
    now = door.watch()
    if now is None:
        lock.acquire()
    else:
        while not lock.acquire(timeout=TICK):
            if over(now):
                raise Halt()
    try:
        yield
    finally:
        lock.release()
