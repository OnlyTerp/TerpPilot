"""Ask Windows for a lit display only while a request is using one.

The execution state belongs to a thread. A request can use several hands, and
Stop can leave one of them behind inside an app. None of those threads owns
this request: one short-lived thread sets it and gives it back, even on Stop.
"""
import contextlib
import ctypes as c
import threading
import time
import uuid

import door
import letgo
import native
from native import k, u, w

LOCKED = "Your PC is locked, so I'm waiting. Unlock it and ask again."
DARK = "The screen is off, so I can't read the page. Turn the screen on and ask again."
SAVER = "The screen saver is running, so I can't read the page. Dismiss it and ask again."
UNKNOWN = "Windows couldn't confirm the screen is on. Check the display and ask again."
enabled = True
CONTINUOUS, DISPLAY = 0x80000000, 2
SESSION_DISPLAY = uuid.UUID("2b84c20e-ad23-4ddf-93db-05ffbd7efca5").bytes_le
u.RegisterPowerSettingNotification.restype = w.HANDLE
u.RegisterPowerSettingNotification.argtypes = [w.HANDLE, c.c_void_p, w.DWORD]
u.UnregisterPowerSettingNotification.argtypes = [w.HANDLE]


class Unavailable(Exception):
    """Not an empty page, a step to repair or permission to try another window."""


def blocked():
    if native.locked() is not False:
        return LOCKED
    running = w.BOOL()
    if u.SystemParametersInfoW(114, 0, c.byref(running), 0) and running.value:  # SPI_GETSCREENSAVERRUNNING
        return SAVER
    return ""


@native.CALL
def notice(hwnd, message, a, b):
    if message == 0x218 and a == 0x8013 and b:  # WM_POWERBROADCAST, PBT_POWERSETTINGCHANGE
        if c.string_at(b, 16) == SESSION_DISPLAY and w.DWORD.from_address(b + 16).value == 4:
            threading.current_thread().level = w.DWORD.from_address(b + 20).value
    return u.DefWindowProcW(hwnd, message, a, b)


class Display(threading.Thread):
    level = None
    error = ""
    woke = 0

    def __init__(self):
        super().__init__(daemon=True, name="active display")
        self.ready, self.end = threading.Event(), threading.Event()

    def wait_for(self, hwnd, old, seconds):
        until, msg = time.monotonic() + seconds, w.MSG()
        while self.level == old and not self.end.is_set() and time.monotonic() < until:
            while u.PeekMessageW(c.byref(msg), w.HWND(hwnd), 0, 0, 1):
                u.DispatchMessageW(c.byref(msg))
            if self.level == old:
                self.end.wait(.01)

    def run(self):
        # Registration supplies the current state, even if TerpPilot started
        # after Windows blanked the display. This window is message-only.
        name = "TerpPilotDisplay"
        hwnd, sub, previous = None, None, 0
        try:
            u.RegisterClassW(c.byref(native.Class(does=notice, name=name)))
            hwnd = u.CreateWindowExW(0, name, "", 0, 0, 0, 0, 0, -3, None, None, None)
            if not hwnd:
                self.error = UNKNOWN
                return
            sub = u.RegisterPowerSettingNotification(hwnd, SESSION_DISPLAY, 0)
            if sub:
                self.wait_for(hwnd, None, .5)
            if self.level is None:
                self.error = UNKNOWN
                return
            if self.level == 0:
                self.error = blocked()
                if self.error or self.end.is_set() or not enabled:
                    self.error = self.error or DARK
                    return
                # SetThreadExecutionState prevents idle blanking, but by itself
                # doesn't reliably wake an already dark session. No input,
                # broadcast to other apps, change of power plan or unlock.
                u.DefWindowProcW(hwnd, 0x112, 0xF170, -1)  # SC_MONITORPOWER, on
                self.wait_for(hwnd, 0, 1)
                self.woke = time.perf_counter()
            self.error = blocked() or (DARK if self.level == 0 else "")
            msg = w.MSG()
            while not self.error and not self.end.is_set():
                if enabled and not previous:
                    previous = k.SetThreadExecutionState(CONTINUOUS | DISPLAY)
                    # A newly lit session may have only a second left on its previous
                    # idle timer. Reset it once as well as holding the continuous flag.
                    if not previous or self.woke and not k.SetThreadExecutionState(DISPLAY):
                        self.error = UNKNOWN
                        return
                elif previous and not enabled:
                    k.SetThreadExecutionState(previous)
                    previous = 0
                self.ready.set()
                if self.end.wait(.25):
                    break
                while u.PeekMessageW(c.byref(msg), w.HWND(hwnd), 0, 0, 1):
                    u.DispatchMessageW(c.byref(msg))
                self.error = blocked() or (DARK if self.level == 0 else "")
        except Exception:
            self.error = UNKNOWN
            raise
        finally:
            if previous:
                k.SetThreadExecutionState(previous)
            if sub:
                u.UnregisterPowerSettingNotification(sub)
            if hwnd:
                u.DestroyWindow(w.HWND(hwnd))
            self.ready.set()


class Job:
    display = None
    closed = False

    def __init__(self):
        self.lock = threading.Lock()

    def release(self, *, close=False):
        with self.lock:
            self.closed |= close
            held, self.display = self.display, None
        if held:
            held.end.set()
            held.join()

    def need(self):
        if why := blocked():
            self.release(close=True)
            raise Unavailable(why)
        with self.lock:
            if self.closed or door.left():
                raise letgo.Halt()
            if self.display is None:
                self.display = Display()
                self.display.start()
            held = self.display
        held.ready.wait()
        if held.end.is_set():
            raise letgo.Halt()
        if held.error:
            raise Unavailable(held.error)
        return held.woke

    def check(self):
        held = self.display
        if held and held.error:
            raise Unavailable(held.error)


def current():
    return next((t.screen_job for t in door.above() if hasattr(t, "screen_job")), None)


def need():
    if job := current():
        return job.need()


def woke():
    job = current()
    held = job and job.display
    return held and held.woke


def resting():
    if job := current():
        job.release()


@contextlib.contextmanager
def job():
    """An idle desktop scan, microphone or watcher never starts a display request."""
    if active := current():
        yield active
        return
    me = threading.current_thread()
    me.screen_job = active = Job()
    try:
        yield active
    finally:
        del me.screen_job
        active.release(close=True)
