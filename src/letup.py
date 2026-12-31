"""He still holds Alt, Ctrl, Shift or the Windows key, and something of ours is about to be pressed.

A program asks Windows what is held when a press arrives, whoever it came from. With the Alt of his Alt+Y still down, Chrome downloaded a link instead of opening it. So every press, key and turn of the wheel
waits here until he has let go, for two seconds at most. Whoever holds on longer keeps it for something else, or a key hangs. Then it is let go for the moment of the press and put back,
if nothing else is down and Windows lets us see when he lets go himself. Else nothing is pressed, and he is told.
"""
import contextlib
import ctypes as c
import functools
import threading
import time
from ctypes import wintypes as w

import letgo
import writing

MOST = 2.0                      # seconds
KEYS = {0xA4: "Alt", 0xA5: "Alt", 0xA2: "Ctrl", 0xA3: "Ctrl", 0xA0: "Shift", 0xA1: "Shift", 0x5B: "the Windows key", 0x5C: "the Windows key"}
WIDE = {0xA5, 0xA3, 0x5B, 0x5C}             # these stand on the right side of the keyboard, or have a second one there
NOTHING = 0xE8                  # a key that no program knows. Alt or the Windows key alone would open a menu when it comes up
talks = lambda: False           # is it the key he talks or dictates with? That is no hold for something else. app.py says it
now = None                      # the one that is let go for a moment
u = c.WinDLL("user32", use_last_error=True)


class Held(ValueError):
    pass


def down():
    """What he holds right now, by its keys."""
    held = [k for k in KEYS if u.GetAsyncKeyState(k) & 0x8000]
    return [] if held and talks() else held


def names(held):
    return " and ".join(dict.fromkeys(KEYS[k] for k in held))


def press(*events):
    some = (writing.Event * len(events))(*events)
    return u.SendInput(len(events), some, c.sizeof(writing.Event)) == len(events)


def free(check=letgo.check, most=MOST):
    """Waits until he holds none of them. Gives those that he still holds after that."""
    held = down()
    if held:
        end = time.perf_counter() + most
        if {0xA4, 0xA5} & set(held):            # his Alt alone would open the menu when it comes up, and what we press next would go into that
            press(writing.press(NOTHING, 0), writing.press(NOTHING, 0, True))
        while held and time.perf_counter() < end:
            check()
            time.sleep(.01)
            held = down()
        if not held:
            time.sleep(.03)                     # the program he let go in has to hear of it as well
    return held


class Lift:
    """These keys are up for a moment, although his fingers are on them. When he lets go meanwhile, they stay up; when he presses another key, they are down again before that one arrives."""

    def __init__(self, held):
        self.held, self.gone, self.over, self.ready, self.ok = held, set(), threading.Event(), threading.Event(), False
        self.thread = threading.Thread(target=self.run, daemon=True, name="let-up")

    def put_back(self):
        back, self.held = [k for k in self.held if k not in self.gone], []
        if back:
            press(*[writing.press(k, u.MapVirtualKeyW(k, 0), wide=k in WIDE) for k in back])

    def key(self, code, message, data):
        if code == 0 and self.held:
            e = c.cast(data, c.POINTER(writing.Key)).contents
            if e.extra != writing.MARK:
                up = bool(e.flags & 0x80)
                if e.code in self.held:         # Windows repeats a key that is held; and one that is up already does not come up again
                    if up:
                        self.gone.add(e.code)
                    return 1
                if not up:
                    self.put_back()
                    press(writing.press(e.code, e.scan, wide=bool(e.flags & 1)))
                    return 1
        return self.api.CallNextHookEx(None, code, message, data)

    def run(self):
        api, k = c.WinDLL("user32", use_last_error=True), c.WinDLL("kernel32")
        self.api = api
        api.SetWindowsHookExW.argtypes, api.SetWindowsHookExW.restype = [c.c_int, writing.HOOK, w.HINSTANCE, w.DWORD], w.HHOOK
        api.CallNextHookEx.argtypes, api.CallNextHookEx.restype = [w.HHOOK, c.c_int, w.WPARAM, w.LPARAM], writing.LONG
        api.UnhookWindowsHookEx.argtypes = [w.HHOOK]
        k.GetModuleHandleW.argtypes, k.GetModuleHandleW.restype = [w.LPCWSTR], w.HMODULE
        call, m = writing.HOOK(self.key), w.MSG()
        hook = api.SetWindowsHookExW(13, call, k.GetModuleHandleW(None), 0)
        try:
            if hook:
                was, end = list(self.held), time.perf_counter() + .3
                press(writing.press(NOTHING, 0), writing.press(NOTHING, 0, True), *[writing.press(x, u.MapVirtualKeyW(x, 0), True, x in WIDE) for x in was])
                while any(u.GetAsyncKeyState(x) & 0x8000 for x in was) and time.perf_counter() < end:
                    api.PeekMessageW(c.byref(m), None, 0, 0, 1)
                    time.sleep(.002)
                self.ok = not any(u.GetAsyncKeyState(x) & 0x8000 for x in was)       # not where a program with more rights is in front
            self.ready.set()
            while self.ok and not self.over.is_set() and self.held:
                api.MsgWaitForMultipleObjectsEx(0, None, 5, 0x04FF, 4)
                while api.PeekMessageW(c.byref(m), None, 0, 0, 1):
                    api.DispatchMessageW(c.byref(m))
        finally:
            self.put_back()
            if hook:
                api.UnhookWindowsHookEx(hook)
            self.ready.set()

    def __enter__(self):
        self.thread.start()
        self.ready.wait(1)
        return self

    def __exit__(self, *_):
        self.over.set()
        self.thread.join(1)


def alone(held):
    """Is nothing else down, no letter and no button of the mouse? Else he is in the middle of something with it."""
    same = {16, 17, 18, *KEYS}
    return not any(u.GetAsyncKeyState(k) & 0x8000 for k in range(1, 255) if k not in same)


@contextlib.contextmanager
def up(check=letgo.check):
    """Around everything that is pressed: he holds none of these keys meanwhile, or nothing is pressed."""
    global now
    if now or not (held := free(check)):
        yield
        return
    if not alone(held):
        raise Held(f"he is holding {names(held)} down for something else, so nothing was pressed. Do it again when he has let go")
    with Lift(held) as lift:
        if not lift.ok:
            raise Held(f"he is holding {names(held)} down and has not let go, so nothing was pressed. Say so, and do it again then")
        now = lift
        try:
            check()
            yield
        finally:
            now = None


def clear(do):
    """The same as a mark on a function that presses something."""
    @functools.wraps(do)
    def pressed(*given, **named):
        with up():
            return do(*given, **named)
    return pressed
