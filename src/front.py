"""The front, for a moment, while several mates work and he works too.

Some programs hear a key or open a menu only while they are in front. Every other way comes first. When there is none, one mate at a time gets the front, only after he has
touched nothing for PAUSE seconds, and he has it back a moment later.

He may begin to type in just that moment. The first key ends it: his window comes back, and that key goes there. For this a small helper program looks at the keyboard, only for as
long as the moment lasts. It keeps what he pressed in its own memory until his window is back, normally one key or two, hands it on in the same order and wipes it. Nothing of
it is written down, counted by what it was, or told to anybody, this program included. His clicks are never kept.

This file is both: imported, it is the side of TerpPilot, and run by itself, it is that helper. The helper loads nothing but ctypes, so that it answers at once however busy
TerpPilot is, and when TerpPilot ends in the middle, it gives everything back and ends too.
"""
import ctypes as c
import os
import sys
import threading
import time
from ctypes import wintypes as w

PAUSE, UNWATCHED = .7, 3.0      # seconds without anything from him before it begins; the same when the helper cannot look out for his keys
AWAY = 300.0                    # with "never" on: after so long without him he is not here
never = False                   # his setting: never take the front while I am here
LAB = bool(os.environ.get("TERPPILOT_LAB")) or os.path.basename(os.path.dirname(os.path.abspath(sys.argv[0]))) == "lab"        # a test looks out for no key of whoever uses this PC
PASTES = 5.0                    # seconds after he copied something: he is about to paste it
STAYS = 60.0                    # seconds that the helper of the single way waits for the next moment
TYPING = "the user is typing or using the mouse"
OURS = 0x5451                   # how the marks of physical.py begin
MARK = 0x54504B31               # on what the helper hands on, so that it knows it again
PROBE = 0xE8                    # a key that no keyboard has
REMOTE = {"TscShellContainerClass", "TscShellAxHostClass", "TSSHELLWND", "CtxICADisp", "Transparent Windows Client", "VMUIFrame", "VMPlayerFrame", "QWidgetNxPlayer", "WindowsForms10.Window.8.app.0.VMConnect"}
DISTANT = {"mstsc.exe", "msrdc.exe", "msrdcw.exe", "vmconnect.exe", "wfica32.exe", "cdviewer.exe", "vmware-view.exe", "teamviewer.exe", "anydesk.exe", "rustdesk.exe", "parsecd.exe", "vncviewer.exe", "nxplayer.exe",
           "moonlight.exe", "windowsterminal-remote.exe", "horizon-client.exe", "splashtop.exe", "strwinclt.exe", "remotehelp.exe", "quickassist.exe"}


def use(settings):
    global never
    never = bool(settings["keepfront"])


class Mouse(c.Structure):
    _fields_ = [("x", w.LONG), ("y", w.LONG), ("data", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", c.c_size_t)]


class Key(c.Structure):
    _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", c.c_size_t)]


class Payload(c.Union):
    _fields_ = [("mouse", Mouse), ("key", Key)]


class Input(c.Structure):
    _fields_ = [("kind", w.DWORD), ("payload", Payload)]


class Heard(c.Structure):
    _fields_ = [("vk", w.DWORD), ("scan", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", c.c_size_t)]


class Seen(c.Structure):
    _fields_ = [("point", w.POINT), ("data", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", c.c_size_t)]


# ---- the helper ------------------------------------------------------------------------
ROOM = 256                      # keys. More than anybody types in the time it can take


class Helper:
    """Runs in its own process. Told "on HIS OTHER TICK", "back" and "off"; says "up", "ok", "no", "busy", "key", "back", "off"."""

    def __init__(self):
        self.u, self.k = u, k = c.WinDLL("user32"), c.WinDLL("kernel32")
        self.proc = c.WINFUNCTYPE(c.c_ssize_t, c.c_int, w.WPARAM, w.LPARAM)
        for f, args, back in ((u.SetWindowsHookExW, [c.c_int, self.proc, w.HINSTANCE, w.DWORD], w.HANDLE), (u.CallNextHookEx, [w.HANDLE, c.c_int, w.WPARAM, w.LPARAM], c.c_ssize_t), (u.UnhookWindowsHookEx, [w.HANDLE], w.BOOL),
                              (u.GetForegroundWindow, [], w.HWND), (u.SetForegroundWindow, [w.HWND], w.BOOL), (u.IsWindow, [w.HWND], w.BOOL), (u.GetWindowThreadProcessId, [w.HWND, c.c_void_p], w.DWORD),
                              (u.AttachThreadInput, [w.DWORD, w.DWORD, w.BOOL], w.BOOL), (u.SendInput, [w.UINT, c.POINTER(Input), c.c_int], w.UINT), (u.PostThreadMessageW, [w.DWORD, w.UINT, w.WPARAM, w.LPARAM], w.BOOL),
                              (u.PeekMessageW, [c.POINTER(w.MSG), w.HWND, w.UINT, w.UINT, w.UINT], w.BOOL), (u.GetMessageW, [c.POINTER(w.MSG), w.HWND, w.UINT, w.UINT], w.BOOL), (k.GetModuleHandleW, [w.LPCWSTR], w.HMODULE)):
            f.argtypes, f.restype = args, back
        self.kept, self.n, self.sent = (Input * ROOM)(), 0, 0            # what he pressed: how many came, how many have gone on
        self.hooks, self.his, self.broke, self.probed, self.lost, self.theirs = [], None, False, 0.0, 0, {}         # theirs: the keys that the mate holds right now
        self.calls = [self.proc(self.key), self.proc(self.mouse)]
        self.message, self.me = w.MSG(), k.GetCurrentThreadId()

    def key(self, code, message, at):
        if code >= 0:
            e = c.cast(at, c.POINTER(Heard)).contents
            if e.extra == MARK:
                if e.vk == PROBE:
                    self.probed = time.perf_counter()
                    return 1                    # nobody else sees it
            elif not e.flags & 0x10 or e.extra and e.extra >> 16 != OURS:           # a keyboard on the screen or a tool of his marks what it types for him. What bears no mark comes from the driver
                if self.after and self.sent == self.n and not (self.his and self.u.GetForegroundWindow() in (self.other, None)):
                    return self.u.CallNextHookEx(None, code, message, at)           # his window is back. None: just now it is neither
                if self.n < ROOM:
                    unicode = e.vk == 0xE7
                    self.kept[self.n] = Input(1, Payload(key=Key(0 if unicode else e.vk, e.scan, e.flags & 1 | (2 if e.flags & 0x80 else 0) | 4 * unicode, 0, MARK)))
                    self.n += 1
                else:
                    self.lost += 1
                self.broke = True
                return 1
            elif self.broke:                    # the mate is a moment late: its key would go into his window
                if not (e.flags & 0x80 and self.u.GetAsyncKeyState(e.vk) & 0x8000):
                    return 1                    # but a key that is down has to come up. On a busy PC Windows does not wait for this hook, and lets the first half through
            elif e.flags & 0x80:
                self.theirs.pop(e.vk, None)
            else:
                self.theirs[e.vk] = e.scan, e.flags & 1
        return self.u.CallNextHookEx(None, code, message, at)

    def mouse(self, code, message, at):
        if code >= 0 and message in (0x201, 0x204, 0x207, 0x20B, 0x20A, 0x20E) and not c.cast(at, c.POINTER(Seen)).contents.flags & 1:
            self.broke = True                   # it goes where he pressed. That is the window he wants now
            self.his = None
        return self.u.CallNextHookEx(None, code, message, at)

    def pump(self):
        while self.u.PeekMessageW(c.byref(self.message), None, 0, 0, 1):
            pass

    def on(self, his, other, tick):
        self.his, self.broke, self.probed, self.n, self.sent, self.lost, self.theirs = his, False, 0.0, 0, 0, 0, {}
        self.other, self.after = other, 0.0
        for kind, call in zip((13, 14), self.calls):
            if not (hook := self.u.SetWindowsHookExW(kind, call, self.k.GetModuleHandleW(None), 0)):
                self.off()
                return "no hook"
            self.hooks.append(hook)
        last = (c.c_uint * 2)(8, 0)
        self.u.GetLastInputInfo(last)
        if tick and last[1] != tick:            # he pressed something since TerpPilot looked, and his window may not have fetched it yet: that would go along to the other one
            self.off()
            return "busy"
        probe, begun = Input(1, Payload(key=Key(PROBE, 0, 2, 0, MARK))), time.perf_counter()
        self.u.SendInput(1, c.byref(probe), c.sizeof(Input))
        while not self.probed and time.perf_counter() < begun + .05:
            self.pump()
        if not self.probed:
            self.off()
            return "no answer"
        if not self.broke:
            self.bring(other)
        return f"ok {1000 * (self.probed - begun):.2f}"

    def bring(self, hwnd):
        """This window to the front, and is it there? When Windows refuses, it lets those do it that share their input with the one in front.
        Never with both: what the one in front has not fetched yet would then go to the other, and in a trial his letters stayed with the mate's window for good."""
        u = self.u
        front = u.GetForegroundWindow()
        if front == hwnd:
            return True
        u.SetForegroundWindow(hwnd)
        if u.GetForegroundWindow() == hwnd:
            return True
        them = u.GetWindowThreadProcessId(front, None) if front else 0
        if them and them != self.me and u.AttachThreadInput(self.me, them, True):
            try:
                u.SetForegroundWindow(hwnd)
            finally:
                u.AttachThreadInput(self.me, them, False)
        return u.GetForegroundWindow() == hwnd

    def back(self):
        """His window to the front again."""
        return not self.his or not self.u.IsWindow(self.his) or self.bring(self.his)

    def hand_on(self):
        """What he pressed, to his window, in its order. What he presses meanwhile stands behind it."""
        while True:
            while self.sent < self.n:
                self.u.SendInput(1, c.byref(self.kept[self.sent]), c.sizeof(Input))
                self.sent += 1
            self.pump()
            if self.sent == self.n:
                c.memset(self.kept, 0, c.sizeof(self.kept))
                self.n = self.sent = 0
                return

    def off(self):
        for hook in self.hooks:
            self.u.UnhookWindowsHookEx(hook)
        self.hooks.clear()
        if self.sent < self.n and self.back():          # one came in while Windows took the hook away
            while self.sent < self.n:
                self.u.SendInput(1, c.byref(self.kept[self.sent]), c.sizeof(Input))
                self.sent += 1
        c.memset(self.kept, 0, c.sizeof(self.kept))
        self.n = self.sent = 0

    def end(self):
        """He pressed something: the moment is over. The hook stays until TerpPilot has heard that and says "off": what it was in the middle of can bring the other window up once more."""
        self.after = time.perf_counter()
        for vk, (scan, far) in self.theirs.items():          # a ctrl that the mate holds would make a shortcut of his letter
            unicode = vk == 0xE7
            self.u.SendInput(1, c.byref(Input(1, Payload(key=Key(0 if unicode else vk, scan, 2 | far | 4 * unicode, 0, MARK)))), c.sizeof(Input))
        for _ in range(2 * bool(self.theirs)):  # until that window has fetched them: what is still under way goes to whatever is in front by then
            self.u.SendMessageTimeoutW(w.HWND(self.other), 0, 0, 0, 2, 20, None)
            time.sleep(.001)
        self.theirs.clear()
        end = time.perf_counter() + 1.5         # TerpPilot tries it its own way as well
        while not self.back() and time.perf_counter() < end:
            self.pump()
            time.sleep(.004)
        if not self.his or self.u.GetForegroundWindow() == self.his or not self.u.IsWindow(self.his):
            self.hand_on()
        else:
            self.lost += self.n - self.sent     # better none than into a window they are not meant for
            self.sent = self.n

    def run(self):
        self.u.PeekMessageW(c.byref(self.message), None, 0, 0, 0)
        self.k.SetPriorityClass.argtypes = [w.HANDLE, w.DWORD]
        self.k.GetCurrentProcess.restype = w.HANDLE
        self.k.SetPriorityClass(self.k.GetCurrentProcess(), 0x80)
        told, m = [], self.message

        def listen():
            for line in sys.stdin:
                told.append(line.split())
                self.u.PostThreadMessageW(self.me, 0x8000, 0, 0)
            told.append(["bye"])
            self.u.PostThreadMessageW(self.me, 0x8000, 0, 0)
        threading.Thread(target=listen, daemon=True).start()
        say = lambda text: print(text, flush=True)
        say("up")
        while True:
            if self.hooks:                      # a hook does not end the wait for a message by itself
                self.u.MsgWaitForMultipleObjectsEx(0, None, 4, 0x4FF, 4)
                self.pump()
            elif not told:
                self.u.GetMessageW(c.byref(m), None, 0, 0)
            if self.broke and self.hooks:
                if not self.after:
                    say("key")
                    self.end()
                elif self.his and (self.sent < self.n or self.u.GetForegroundWindow() == self.other):
                    self.back() and self.hand_on()
                if time.perf_counter() > self.after + 2:
                    self.off()
            while told:
                what, *more = told.pop(0)
                if what == "on":
                    say(self.on(*map(int, more)))
                elif what == "back":
                    say(f"back {int(bool(self.back()))}")
                elif what == "bring":
                    say(f"back {int(self.bring(int(more[0])))}")
                elif what == "off":
                    broke, lost = self.broke, self.lost
                    if self.hooks:
                        self.pump()
                        if self.broke and not self.after:           # in this very moment
                            broke = True
                            self.end()
                        self.off()
                    say(f"off {int(broke)} {lost or self.lost}")
                elif what == "bye":
                    if self.hooks:
                        self.end()
                    return


# ---- the side of TerpPilot -------------------------------------------------------------
class Watch:
    """The helper, as this program sees it. It is started before the first moment and ends with the crew."""

    def __init__(self):
        import subprocess
        self.p = subprocess.Popen([sys.executable, "-I", "-S", __file__], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=0x08000000, bufsize=0)
        import queue
        self.said, self.broke, self.delay = queue.Queue(), threading.Event(), 0.0
        threading.Thread(target=self.listen, daemon=True).start()
        self.good = self.hear(3) == ["up"]

    def listen(self):
        with self.p.stdout:
            for line in self.p.stdout:
                line = line.decode("ascii", "replace").split()
                if line == ["key"]:
                    self.broke.set()
                else:
                    self.said.put(line)
        self.good = False
        self.said.put(["gone"])

    def hear(self, wait):
        import queue
        try:
            return self.said.get(timeout=wait)
        except queue.Empty:
            return ["late"]

    def ask(self, text, wait):
        try:
            self.p.stdin.write(text.encode() + b"\n")
        except OSError:
            self.good = False
            return ["gone"]
        r = self.hear(wait)
        self.good = self.good and r != ["late"]
        return r

    def on(self, his, other, tick):
        """None: he pressed something this very moment."""
        self.broke.clear()
        r = self.good and self.ask(f"on {his or 0} {other} {tick}", .3) or ["no"]
        if r[0] == "busy":
            return None
        if r[0] != "ok":
            self.good or self.close()
            return False
        self.delay = float(r[1])
        if self.delay < 25:
            return True
        self.off()                              # Windows drops a hook that is late, and then his key would go to the wrong window
        return False

    def off(self):
        """Gives (did he press something, how many keys were lost)."""
        r = self.ask("off", 2)
        return (r[1] == "1", int(r[2])) if r[0] == "off" else (False, 0)

    def close(self):
        self.good = False
        try:
            self.p.stdin.close()                # it gives everything back and ends
        except OSError:
            pass


_watch, _door, _ends = None, threading.Lock(), None
KEYS = [x for x in range(1, 255) if x not in (3, 0xE7, PROBE)]


def watch():
    global _watch
    with _door:
        if _watch is None or not _watch.good:
            _watch = Watch()
        return _watch


def bring(hwnd):
    """His window to the front again, after another one came up by itself. Not in the middle of somebody's moment."""
    import leases
    try:
        with leases.HERE.take(leases.ORDINARY, leases.FRONT, wait=0):
            return watch().ask(f"bring {hwnd}", .3) == ["back", "1"]
    except leases.Taken:
        return False                            # the next look tries it again


def close():
    """The crew is over."""
    global _watch
    with _door:
        it, _watch = _watch, None
    it and it.close()


class Focus(c.Structure):
    _fields_ = [("size", w.DWORD), ("flags", w.DWORD), ("active", w.HWND), ("focus", w.HWND), ("capture", w.HWND), ("menu", w.HWND), ("moving", w.HWND), ("caret", w.HWND), ("box", w.RECT)]


def reserved(hwnd, idle):
    """Why the front is not taken from this window of his at all, or nothing."""
    import gaming
    import handover
    import native
    import page
    import privacy
    if not hwnd:
        return None
    u, pid = native.u, native.keep_focus.identity(hwnd)[1]
    name = privacy.program(pid).casefold()
    if gaming.games.at(hwnd):
        return "a game is in front"
    if native.kind(hwnd) in REMOTE or name in DISTANT:
        return "another computer is in front"
    if handover.above(pid):
        return "a program with more rights is in front"
    i = Focus(c.sizeof(Focus))
    if u.GetGUIThreadInfo(u.GetWindowThreadProcessId(hwnd, None), c.byref(i)) and i.focus:
        if i.capture or i.flags & 0x1E:         # he holds something with the mouse, or has a menu open
            return "the user has a menu open or is dragging something"
        if "EDIT" in native.kind(i.focus).upper() and u.GetWindowLongW(w.HWND(i.focus), -16) & 0x20:
            return "the user is at a password box"
        if composing(i.focus) and idle < 30:
            return "the user is writing with an input method"
    if handover.IN.search(native.title(hwnd)):
        return "the user is signing in"
    if page.modern(hwnd):
        try:
            e = page.client().GetFocusedElement()
            if e.CurrentIsPassword:
                return "the user is at a password box"
            if handover.AT.search((page.address(hwnd) or "").split("//")[-1].split("?")[0]):
                return "the user is signing in"
        except (page.comtypes.COMError, ValueError, AttributeError):
            pass                                # it is about to change; the next look tells
    return None


def composing(hwnd):
    """Is an input method for Chinese, Japanese or Korean open there? Windows does not tell other programs whether a word is half written, so open counts."""
    u, m = c.WinDLL("user32"), c.WinDLL("imm32")
    u.GetWindowThreadProcessId.argtypes, u.GetKeyboardLayout.argtypes, u.GetKeyboardLayout.restype = [w.HWND, c.c_void_p], [w.DWORD], c.c_void_p
    if (u.GetKeyboardLayout(u.GetWindowThreadProcessId(hwnd, None)) or 0) & 0x3FF not in (0x04, 0x11, 0x12):
        return False
    m.ImmGetDefaultIMEWnd.argtypes, m.ImmGetDefaultIMEWnd.restype = [w.HWND], w.HWND
    u.SendMessageTimeoutW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, c.c_void_p]
    out, ime = c.c_size_t(), m.ImmGetDefaultIMEWnd(hwnd)
    return not ime or not u.SendMessageTimeoutW(ime, 0x283, 5, 0, 2, 100, c.byref(out)) or bool(out.value)


def pressed(native):
    """Did he press a key or a button since this was asked last, or does he hold one? Which one is not kept."""
    return any([native.since(x, "front") for x in KEYS])


def later():
    """The single way needs no helper any more, unless the next moment comes soon."""
    global _ends
    with _door:
        _ends and _ends.cancel()
        _ends = threading.Timer(STAYS, close)
        _ends.daemon = True
        _ends.start()


class Turn:
    """One moment in front. Waits until it is this one's turn and he rests; over() gives everything back. Raises leases.Taken when it does not come to that, and then nothing has happened."""

    def __init__(self, target, wait=None):
        import leases
        import native
        single = not leases.HERE.crew           # nobody else is at work: then moving the mouse is no harm, and nobody has looked before
        wait = wait or (15.0 if single else 60.0)
        self.leases, self.target, self.broke, self.lost, self.watch, self.done = leases, target, False, 0, None, False
        here, m = leases.HERE, leases.me()
        self.his = None
        self.lease = here.take(None, leases.FRONT, wait=wait, limit=30, why="front")
        waiting = time.monotonic()
        try:
            it, end = watch(), time.monotonic() + wait
            why, keyed = TYPING, 0.0
            if single:
                here.seen, here.touched, here.up = None, -99.0, None
                pressed(native)
                keyed = here.clock() - here.desk.idle()
            while True:
                if m.ended or m.stopped():
                    raise leases.Taken(leases.ENDED)
                if time.monotonic() > end:
                    if m.managed and m.pause_wait:
                        m.no_pause = True
                    raise leases.Taken(f"this needs the window in front for a moment, and {why}, so nothing was sent. Try another way or again later, and if that does not help either, ask him for a moment")
                here.look()
                if single and pressed(native):
                    keyed = here.clock()
                idle, his = here.clock() - (keyed if single else here.touched), native.u.GetForegroundWindow()
                if never and not single and idle < AWAY:
                    raise leases.Taken("the user does not want another window in front while they are here, so nothing was sent. Do it another way or leave this part to them")
                if idle >= PAUSE and here.clock() - here.copied >= PASTES and not any(native.u.GetAsyncKeyState(x) & 0x8000 for x in KEYS):
                    why = reserved(his, idle)
                    here.look()                 # asking all that can take a moment, and he may be back
                    if pressed(native) if single else here.clock() - here.touched < PAUSE:
                        keyed, why = here.clock(), TYPING
                    if not why:
                        here.away = True        # before it is: nothing that is pressed from here on was meant for the window in front
                        began = it.good and it.on(his, target, 0 if single else here.seen[1])
                        here.away = bool(began)
                        if began:
                            self.watch = it
                            break
                        if began is None:
                            here.touched, why = here.clock(), TYPING
                        else:
                            why = "I could not look out for the user's keys"
                            if idle >= UNWATCHED:
                                break
                            it = it if it.good else watch()
                if m.managed:
                    m.pause_wait = idle < PAUSE or here.clock() - here.copied < PASTES or why == TYPING
                time.sleep(.03)
            here.away, here.turn, self.began, self.his = True, self, time.perf_counter(), his
        except BaseException:
            self.lease.release()
            raise
        finally:
            if m.mate:
                m.pause_wait = False
                m.front_wait += time.monotonic() - waiting

    def pressed(self):
        """Did he press something, so that this is over?"""
        return bool(self.watch) and self.watch.broke.is_set()

    def back(self):
        """His window to the front again, by the helper. Did it work?"""
        return bool(self.watch) and self.watch.good and self.watch.ask("back", .3) == ["back", "1"]

    def over(self):
        if self.done:
            return
        self.done, here = True, self.leases.HERE
        try:
            if self.watch:
                self.broke, self.lost = self.watch.off()
        finally:
            self.ms = 1000 * (time.perf_counter() - self.began)
            here.slowest = max(here.slowest, self.ms / 1000)
            here.moments.append((self.ms, self.broke, self.lost))
            now = c.windll.kernel32.GetTickCount()
            here.turns += 1                     # what was pressed until now was not his; what he pressed has been handed on
            here.look()
            if (here.seen[1] - now) & 0xFFFFFFFF < 0x80000000:          # but something came since
                here.touched = here.clock()
            here.away, here.turn = False, None
            self.lease.release()
            if self.broke:
                here.touched = here.clock()
                self.his and here.worked(self.his)
            here.crew or later()


if __name__ == "__main__":
    Helper().run()
