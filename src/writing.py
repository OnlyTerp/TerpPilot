"""He writes on the bar, and meanwhile programs open. His words belong to the bar, whatever comes up.

Windows gives the keyboard to a window that opens, also in the middle of a word: a correction typed while a table was opening went into the table, and nobody heard it. So while he writes:

  nothing of ours brings a window to the front. hands.py asks here first: a window comes up behind the bar, and what works only in front waits until he has sent his words or paused
  programs are started without the keyboard, see behind()
  a window that takes the keyboard all the same gives it back at once. The keys he pressed in between never reach it: they go to the bar, in their order

For the last one each key is looked at before Windows delivers it, only while the bar's text box has the keyboard or has just lost it. A key is kept for the few milliseconds until the bar has it again, and nowhere
written down. Where he goes himself, with a click, alt+tab or the Windows key, nothing holds him.
"""
import contextlib
import ctypes as c
import subprocess
import threading
import time
from ctypes import wintypes as w

import letgo

KEY, OPENED, PAUSE = 2.0, 5.0, 4.0          # seconds: after his last key; after the box opened, while he thinks how to begin; and with words that he has not sent, until that is a pause
WENT, SENT = 1.5, .5                        # so long a window may take to come up after alt+tab; and the bar to close after Enter
TRY, LOST = .02, 1.5                        # so often it takes the keyboard back, and then gives up
SETTLE = .04                                # returning the foreground is asynchronous across input queues
MOST = 90.0                                 # the longest that a step waits for him
MARK = 0x7E4B1                              # on the keys that are handed on to the bar
SHIFT, CTRL, ALT, TAB, ENTER, ESC = (16, 0xA0, 0xA1), (17, 0xA2, 0xA3), (18, 0xA4, 0xA5), 9, 13, 27
WINS, ALTGR, MOUSE = (91, 92), 0xA5, (1, 2, 4, 5, 6)
BUSY = "he is writing on the bar right now, so no other window was brought to the front. It is open behind it: go on there without bringing it up"
NOT_YET = "this works only in front, and he is still writing on the bar, so nothing was done. Try it again when he has sent that"

LONG = c.c_ssize_t
HOOK = c.WINFUNCTYPE(LONG, c.c_int, w.WPARAM, w.LPARAM)
HEARD = c.WINFUNCTYPE(None, w.HANDLE, w.DWORD, w.HWND, w.LONG, w.LONG, w.DWORD, w.DWORD)


class Key(c.Structure):
    _fields_ = [("code", w.DWORD), ("scan", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", c.c_size_t)]


class Press(c.Structure):
    _fields_ = [("code", w.WORD), ("scan", w.WORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", c.c_size_t), ("rest", c.c_ubyte * 8)]          # rest: a mouse event is that much longer


class Event(c.Structure):
    _fields_ = [("kind", w.DWORD), ("press", Press)]


class Threads(c.Structure):
    _fields_ = [("size", w.DWORD), ("flags", w.DWORD), *[(n, w.HWND) for n in ("active", "focus", "capture", "menu", "move", "caret")], ("box", w.RECT)]


def press(code, scan, up=False, wide=False, mark=MARK):
    """One key as SendInput takes it."""
    if code == 0xE7:                            # a letter that no key makes, from a keyboard on the screen
        return Event(1, Press(0, scan, 4 | 2 * up, 0, mark))
    return Event(1, Press(code, scan, wide | 2 * up, 0, mark))


class Bar:
    def __init__(self):
        self.windows = lambda: ()               # the bar, and the board beside it
        self.words = lambda: False              # is there text of his that he has not sent
        self.push = lambda **m: None
        self.held = self.away = self.hook = None        # the window of ours with the keyboard; since when another one has it; and the look at the keys
        self.last = self.opened = self.went = self.sent = self.called = -99.0          # called: when he pressed the key for the text box
        self.kept, self.downs, self.passing, self.lent, self.taken = [], set(), False, 0, []
        self.back = None                        # since when the box has its keyboard back
        self.thread, self.number, self.lock, self.u = None, 0, threading.Lock(), None

    # ---- what the others ask ----------------------------------------------------
    def has(self):
        """The window of ours that the keyboard belongs to, or nothing. While another one has just taken it, it is still the bar's."""
        if self.held or not self.thread:
            return self.held
        front = self.u.GetForegroundWindow()
        return front if front and front in self.windows() else None

    def on(self):
        """Does he write there right now?"""
        now = time.perf_counter()
        if now - self.called < LOST:
            return True
        if not self.has():
            return False
        if self.sent > self.last and now - self.sent < SENT:
            return False                        # sent, and the bar is just closing
        return now - self.last < KEY and self.last > self.sent or now - self.opened < OPENED and self.sent < self.opened or bool(self.words())

    def call(self):
        """He pressed the key for the text box. It opens in a moment, and what he types from now on is for it, also when another window opens just then."""
        if self.thread:
            self.called = time.perf_counter()
            self.u.PostThreadMessageW(self.number, 0, 0, 0)

    def paused(self):
        now = time.perf_counter()
        return now - self.last > PAUSE and now - self.opened > OPENED

    def keeps(self, target):
        """Must this window stay behind for now?"""
        return bool(self.on() and not self.lent and target not in self.windows())

    def wait(self, check=letgo.check, most=MOST, told=None):
        """Before something that works only in front. Gives whether it may be done now: he has sent what he wrote, or paused."""
        end, said = time.perf_counter() + most, False
        while self.on() and not self.paused():
            check()
            if time.perf_counter() > end:
                return False
            if not said and told:
                said = True
                told()
            time.sleep(.03)
        return True

    @contextlib.contextmanager
    def lend(self):
        """A window of ours is in front for a moment and goes back by itself. What he types meanwhile is kept for the bar all the same."""
        with self.lock:
            self.lent += 1
        try:
            yield
        finally:
            with self.lock:
                self.lent -= 1

    def stays(self):
        """The bar has lost the keyboard and asks whether that is for good."""
        return bool(self.held and (self.away or self.on()) and not self.gave_up())

    # ---- the watch --------------------------------------------------------------
    def begin(self, windows, words, push):
        self.windows, self.words, self.push = windows, words, push
        u = self.u = c.WinDLL("user32", use_last_error=True)
        u.SetWindowsHookExW.argtypes, u.SetWindowsHookExW.restype = [c.c_int, HOOK, w.HINSTANCE, w.DWORD], w.HHOOK
        u.CallNextHookEx.argtypes, u.CallNextHookEx.restype = [w.HHOOK, c.c_int, w.WPARAM, w.LPARAM], LONG
        u.UnhookWindowsHookEx.argtypes = [w.HHOOK]
        u.SetWinEventHook.argtypes, u.SetWinEventHook.restype = [w.DWORD, w.DWORD, w.HMODULE, HEARD, w.DWORD, w.DWORD, w.DWORD], w.HANDLE
        u.GetForegroundWindow.restype = u.WindowFromPoint.restype = u.GetAncestor.restype = w.HWND
        u.WindowFromPoint.argtypes, u.GetAncestor.argtypes = [w.POINT], [w.HWND, w.UINT]
        u.SendInput.argtypes, u.SendInput.restype = [w.UINT, c.POINTER(Event), c.c_int], w.UINT
        u.GetAsyncKeyState.argtypes, u.GetAsyncKeyState.restype = [c.c_int], c.c_short
        u.GetGUIThreadInfo.argtypes = [w.DWORD, c.POINTER(Threads)]
        for f in (u.SetForegroundWindow, u.BringWindowToTop, u.IsWindowVisible, u.IsHungAppWindow):
            f.argtypes = [w.HWND]
        u.GetWindowThreadProcessId.argtypes, u.GetWindowLongW.argtypes = [w.HWND, c.POINTER(w.DWORD)], [w.HWND, c.c_int]
        self.thread = threading.Thread(target=self.run, daemon=True, name="bar-keys")
        self.thread.start()
        return self

    def run(self):
        u, k = self.u, c.WinDLL("kernel32")
        k.GetModuleHandleW.argtypes, k.GetModuleHandleW.restype = [w.LPCWSTR], w.HMODULE
        k.SetThreadPriority(k.GetCurrentThread(), 2)        # each of his keys waits for this thread while the box is open
        self.module, self.look, self.number = k.GetModuleHandleW(None), HOOK(self.key), k.GetCurrentThreadId()
        heard = HEARD(lambda *_: self.changed())
        ear, m = u.SetWinEventHook(3, 3, None, heard, 0, 0, 0), w.MSG()          # a window comes to the front
        self.changed()
        try:
            while True:
                rest = 8 if self.away or self.kept or self.hook and not self.held else 200 if self.held else 1000
                u.MsgWaitForMultipleObjectsEx(0, None, rest, 0x04FF, 4)
                while u.PeekMessageW(c.byref(m), None, 0, 0, 1):
                    if m.message == 0x12:
                        return
                    u.DispatchMessageW(c.byref(m))
                try:
                    self.changed()
                except Exception:               # whatever goes wrong here, he keeps his keyboard
                    self.rest()
        finally:
            u.UnhookWinEvent(w.HANDLE(ear))
            self.rest()

    def arm(self, front):
        now = time.perf_counter()
        self.held, self.opened, self.last, self.went, self.sent = front, now, -99.0, -99.0, -99.0
        self.clicked()                          # what he pressed before counts for nothing
        self.watch()

    def watch(self):
        if not self.hook:
            self.hook = self.u.SetWindowsHookExW(13, self.look, self.module, 0)

    def rest(self):
        """He is done there, or somewhere else."""
        self.held, self.away, self.back, self.called = None, None, None, -99.0
        if self.hook:
            self.u.UnhookWindowsHookEx(self.hook)
            self.hook = None
        self.kept, self.passing = [], False
        self.downs.clear()

    def gave_up(self):
        """The bar itself let the keyboard go, after Enter or Esc: from then on it takes none, see typing() in main.js."""
        return not self.u.IsWindowVisible(self.held) or bool(self.u.GetWindowLongW(self.held, -20) & 0x08000000)

    def clicked(self):
        """Did he press the mouse since the last look, anywhere but on the bar?"""
        import native
        if not any([native.since(b, "writing", self.u.GetAsyncKeyState) for b in MOUSE]):          # all of them are asked
            return False
        at = w.POINT()
        self.u.GetCursorPos(c.byref(at))
        return self.u.GetAncestor(self.u.WindowFromPoint(at), 2) not in self.windows()

    def stolen(self):
        """Another window has the keyboard. Did it take it by itself, out of his hands?"""
        return not self.gave_up() and self.on() and time.perf_counter() - self.went > WENT and not self.clicked()

    def changed(self):
        front = self.u.GetForegroundWindow()
        if front and front in self.windows() and not self.u.GetWindowLongW(front, -20) & 0x08000000:
            if front != self.held:
                self.arm(front)
            self.called = -99.0
            if self.away or self.kept:
                self.hand_on()
            return
        self.back = None
        if not self.held:
            if self.hook and time.perf_counter() - self.called > LOST:          # it did not open
                return self.left() if self.kept else self.rest()
            if time.perf_counter() - self.called > LOST:
                return
            self.watch()
            bar = next(iter(self.windows()), None)
            if not bar or self.u.GetWindowLongW(bar, -20) & 0x08000000:
                return
            called = self.called                # it is open, and another window came before it
            self.arm(bar)
            self.away, self.called = called, -99.0
        if self.away:
            if self.gave_up():
                return self.rest()
            if self.lent:                       # whoever lent it brings the bar back
                return
            if time.perf_counter() - self.away > LOST:
                return self.left()
            return self.take()
        if not front:                           # between two windows there is none for a moment
            return
        if not self.stolen():
            return self.rest()
        now = self.away = time.perf_counter()
        self.taken = [t for t in self.taken if now - t < 3] + [now]
        if len(self.taken) > 12:                # a program that insists. He sees it, and both cannot have it
            return self.left()
        if not self.lent:
            self.take()

    def take(self):
        """Windows lets only the program that had the last key or press say what is in front. So this one presses a key that means nothing first. Some programs hold on even then: joined to their thread it is allowed."""
        u, bar = self.u, self.held
        if not any(u.GetAsyncKeyState(key) & 0x8000 for key in (16, 17, 18, *WINS)):
            u.SendInput(2, (Event * 2)(press(0xE8, 0), press(0xE8, 0, True)), c.sizeof(Event))
        u.SetForegroundWindow(bar)
        front = u.GetForegroundWindow()
        if front != bar and front and time.perf_counter() - self.away > TRY and not u.IsHungAppWindow(front):
            one, two = u.GetWindowThreadProcessId(front, None), u.GetWindowThreadProcessId(bar, None)
            if one and u.AttachThreadInput(one, two, True):
                try:
                    u.BringWindowToTop(bar)
                    u.SetForegroundWindow(bar)
                finally:
                    u.AttachThreadInput(one, two, False)
        if u.GetForegroundWindow() == bar:
            self.hand_on()
        elif time.perf_counter() - self.away > 5 * TRY:
            self.push(t="shell", do="stay")     # the bar can ask for it as well

    def hand_on(self):
        """The bar has it again: what he typed meanwhile, in its order. What he goes on typing waits behind that."""
        at = Threads(c.sizeof(Threads))
        if not self.u.GetGUIThreadInfo(self.u.GetWindowThreadProcessId(self.held, None), c.byref(at)) or not at.focus:
            self.back = None
            return                              # its window is in front, and its box not ready
        if self.away:
            # A window can already be in front but still processing the loss of
            # focus. Keep the next keys behind these until the box stays there.
            now = time.perf_counter()
            if self.back is None:
                self.back = now
            if now - self.back < SETTLE or self.u.GetForegroundWindow() != self.held:
                return
        self.passing = True
        try:
            while self.kept:
                now, self.kept = self.kept, []
                went = self.u.SendInput(len(now), (Event * len(now))(*now), c.sizeof(Event))
                if went < len(now):
                    self.fell_short(now + self.kept, went)
                    break
        finally:
            self.passing, self.away, self.back = False, None, None

    def fell_short(self, events, went):
        """Windows took only the first of these keys. None is sent twice: the bar gets the letters of the others as text, and he is told. An Enter among them sends nothing."""
        self.kept, down = [], set()
        for e in events[:went]:
            (down.discard if e.press.flags & 2 else down.add)(e.press.code)
        if ups := [e for e in events[went:] if e.press.flags & 2 and e.press.code in down]:       # these went down there, and nobody holds them any more
            self.u.SendInput(len(ups), (Event * len(ups))(*ups), c.sizeof(Event))
        self.push(t="kept words", text=self.read(events, went))
        self.push(t="note", text="Windows did not pass on all that you typed just now. I put the rest at the end of your text. Look it over before you send it.")

    def left(self):
        """It cannot be had back. His words are not lost: the bar gets them as text."""
        words = self.read(self.kept)
        self.rest()
        self.push(t="kept words", text=words)
        self.push(t="note", text="Another window took the keyboard while you were writing. Your words are still on the bar.")

    def read(self, events, went=0):
        """The letters that these keys make. went: so many of the first are there already, and only a Shift among them still counts."""
        out, state, text = "", (c.c_ubyte * 256)(), c.create_unicode_buffer(9)
        layout = self.u.GetKeyboardLayout
        layout.restype = self.u.ToUnicodeEx.argtypes = None
        layout.restype = c.c_void_p
        self.u.ToUnicodeEx.argtypes = [w.UINT, w.UINT, c.c_void_p, w.LPWSTR, c.c_int, w.UINT, c.c_void_p]
        of = layout(self.u.GetWindowThreadProcessId(self.held, None)) if self.held else None
        for at, e in enumerate(events):
            p = e.press
            if at < went and p.code not in (*SHIFT, *CTRL, *ALT):
                continue
            if p.flags & 4:
                out += "" if p.flags & 2 else chr(p.scan)
                continue
            down = 0 if p.flags & 2 else 0x80
            state[p.code & 255] = down
            for family in (SHIFT, CTRL, ALT):
                if p.code in family:
                    state[family[0]] = down
            if not down or p.code in (*SHIFT, *CTRL, *ALT):
                continue
            if p.code == 8:
                out = out[:-1]
            elif p.code >= 32 and (n := self.u.ToUnicodeEx(p.code, p.scan, state, text, 8, 4, of)) > 0:
                out += text[:n]
        return "".join(x for x in out if x.isprintable())

    def key(self, code, message, data):
        try:
            if code == 0:
                e = c.cast(data, c.POINTER(Key)).contents
                if e.extra != MARK and self.catches(e.code, e.scan, e.flags):
                    return 1
        except Exception:                       # then the key goes its usual way
            pass
        return self.u.CallNextHookEx(None, code, message, data)

    def catches(self, code, scan, flags):
        """One key of his. True: it is kept for the bar, and nobody else gets it."""
        up = bool(flags & 0x80)
        if up and code not in self.downs and code not in SHIFT:        # it went down before that, and has to come up there
            return False
        if not self.held and time.perf_counter() - self.called < LOST:
            pass
        elif not self.away and not self.passing and not self.kept:
            front = self.u.GetForegroundWindow()
            if front == self.held:
                self.downs.discard(code)
                if not up:
                    self.noted(code)
                return False
            if not self.held or front and not self.stolen():
                return False
            self.away = time.perf_counter()     # Windows has not told of it yet
        if up:
            self.downs.discard(code)
        else:
            self.noted(code)
            self.downs.add(code)
        self.kept.append(press(code, scan, up, bool(flags & 1)))
        return True

    def noted(self, code):
        """What this key says: he writes, he has sent it, or he is on his way to another window. Which letter it is does not matter."""
        now, down = time.perf_counter(), lambda *keys: any(self.u.GetAsyncKeyState(x) & 0x8000 for x in keys)
        alt = down(*ALT)
        if code in WINS or alt and code in (TAB, ESC) or code == ESC and down(*CTRL) or alt and down(CTRL[0]) and not down(ALTGR) and code not in (*SHIFT, *CTRL, *ALT):
            self.went = now
        elif code == ENTER and not down(*SHIFT) or code == ESC:
            self.sent = now
        elif code not in (*SHIFT, *CTRL, *ALT):
            self.last, self.went = now, -99.0
            self.clicked()


bar = Bar()


def behind():
    """For os.startfile: while he writes, a program is started without the keyboard (SW_SHOWNOACTIVATE), else as usual."""
    return dict(show_cmd=4) if bar.on() else {}


def begun():
    """The same for subprocess.Popen."""
    return dict(startupinfo=subprocess.STARTUPINFO(dwFlags=1, wShowWindow=4)) if bar.on() else {}
