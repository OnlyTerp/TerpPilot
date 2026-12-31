"""Wait for the user's own keys before pressing, typing or turning the wheel.

With the Alt of Alt+Y still down, Chrome downloads a link instead of opening it.
Never release a key for the user: they can be holding it in another program.
"""
import contextlib
import contextvars
import ctypes as c
import functools
import time

import letgo

MOST = 10.0
KEYS = {0xA4: "Alt", 0xA5: "Alt", 0xA2: "Ctrl", 0xA3: "Ctrl", 0xA0: "Shift", 0xA1: "Shift", 0x5B: "the Windows key", 0x5C: "the Windows key"}
u = c.WinDLL("user32", use_last_error=True)
checked = contextvars.ContextVar("checked", default=False)


class Held(ValueError):
    pass


def down():
    return [k for k in KEYS if u.GetAsyncKeyState(k) & 0x8000]


@contextlib.contextmanager
def step():
    """Leave the last checks in force until this step is over, even in a nested hand."""
    token = checked.set(checked.get())
    try:
        yield
    finally:
        checked.reset(token)


def before_checks(check):
    """Wait before reading the target and checking his veto. After that, never wait and dispatch on stale checks."""
    free(check)
    checked.set(True)


def free(check=letgo.check):
    """A timeout stops the step, including callers that wait here directly."""
    if not (held := down()):
        return
    end = time.perf_counter() + MOST
    while held:
        check()
        if checked.get() or time.perf_counter() >= end:
            names = " and ".join(dict.fromkeys(KEYS[k] for k in held))
            raise Held(f"You are holding {names}, so nothing was pressed. Let go and try again.")
        time.sleep(.01)
        if not (held := down()):
            time.sleep(.03)                     # let the program hear the release too
            check()
            held = down()


@contextlib.contextmanager
def up(check=letgo.check):
    free(check)
    yield


def clear(do):
    @functools.wraps(do)
    def pressed(*given, **named):
        free()
        return do(*given, **named)
    return pressed
