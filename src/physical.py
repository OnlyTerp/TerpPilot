"""Last-resort foreground input. Callers retain approval and background-first routing.

A hook receipt proves Windows observed an event, not that an application acted on it.
Text readback is separate; cursor-only progress is never called exact text.
"""
import ctypes as c
from contextlib import contextmanager
from ctypes import wintypes as w
from dataclasses import dataclass
import json
from pathlib import Path
import queue
import secrets
import subprocess
import sys
import threading
import time


class DeliveryError(ValueError):
    pass


class Withheld(DeliveryError):
    """The hook blocked a down before Windows delivered it. There is nothing to release."""


@dataclass(frozen=True)
class TextState:
    identity: tuple
    caret: tuple
    text: str | None = None
    start: int = 0
    end: int = 0


@dataclass
class Progress:
    requested: int
    delivered: int = 0
    verified: int = 0
    exact: bool = False
    method: str = "keys"

    def describe(self):
        delivery = "submitted by paste" if self.method == "paste" else "delivered to Windows"
        return f"{self.verified}/{self.requested} characters read back; {self.delivered} {delivery}"


FAR = {33, 34, 35, 36, 37, 38, 39, 40, 45, 46}


def absolute(pixel, origin, size):
    """Choose the middle of the integer interval that maps back to this pixel."""
    p = round(pixel) - origin
    if not 0 <= p < size or not 0 < size <= 65536:
        raise DeliveryError("the point is outside the addressable desktop")
    lo = (p * 65536 + size - 1) // size
    hi = ((p + 1) * 65536 + size - 1) // size - 1
    return (lo + hi) // 2


def units(text):
    raw = text.encode("utf-16-le")
    return [raw[n] | raw[n + 1] << 8 for n in range(0, len(raw), 2)]


def tidy(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


_active, _active_lock = set(), threading.Lock()
_last_press = None                      # Across consecutive sessions on the same desktop.


def stop_all(hwnd=None):
    with _active_lock:
        sessions = tuple(_active)
    for session in sessions:
        if hwnd is None or session.hwnd == hwnd:
            session.stop("stopped")


class Session:
    """One foreground target, with no focus stealing or automatic retry."""
    def __init__(self, hwnd, check=lambda: None, backend=None, own=False, kept=None):
        """own: menus and dialogs that this window opens as windows of their own still count as the target. kept: what he types is kept for his window meanwhile, see Kept, so a few letters stop nothing."""
        self.hwnd, self.check = hwnd, check
        self.backend = backend or Windows(hwnd, own)
        self.backend.kept, self.backend.used, self.downs = kept, lambda: self.downs > 0, 0         # downs: how many keys and buttons went down in here
        self.lock, self.cancelled, self.closed = threading.RLock(), "", False
        self.held, self.progress, self.at = {}, None, None         # at: where the pointer was put last
        self.layout = self.backend.layout()
        self.watch = None

    def __enter__(self):
        try:
            self.backend.open()
            self.guard()
            if any(self.backend.down(("key", key)) for key in range(1, 255)):
                raise DeliveryError("a key or button is already held; nothing was sent")
            with _active_lock:
                _active.add(self)
            self.watch = threading.Thread(target=self._watch, daemon=True)
            self.watch.start()
            return self
        except BaseException:
            self.backend.close()
            raise

    def _watch(self):
        while not self.closed:
            if self.backend.interrupted:
                self.stop("you used the mouse or keyboard")
                return
            if self.backend.foreground() != self.hwnd:
                self.stop("the front window changed")
                return
            time.sleep(.008)

    def guard(self):
        self.check()
        why = self.cancelled or self.backend.interrupted
        if why:
            raise DeliveryError(str(why))
        if self.backend.foreground() != self.hwnd:
            raise DeliveryError("the front window changed")
        if self.backend.layout() != self.layout:
            raise DeliveryError("the display or keyboard layout changed")

    def send(self, event, token=None, release=None, point=None):
        with self.lock:
            self.guard()
            if token is not None:
                if self.backend.down(token):
                    raise DeliveryError("that key or button is already held")
                # Arm the independent helper before Windows can receive a down.
                self.backend.arm(token, release)
                self.held[token] = release
            if point is None:
                self.guard()                     # the helper acknowledgement can take time
                self.downs += token is not None
                self.backend.send(event)
                return
            try:
                self.guard()
                if self.backend.where() != point:
                    raise DeliveryError("the pointer moved before the press")
                self.backend.point(*point, True)
            except BaseException:
                self.backend.disarm(token)
                del self.held[token]
                raise
            try:
                self.downs += 1
                self.backend.send(event)
            except Withheld:
                self.downs -= 1
                self.backend.disarm(token)
                del self.held[token]
                raise

    def let_go(self, token):
        with self.lock:
            if token in self.held:
                # Releases deliberately bypass foreground and Stop checks.
                self.backend.send(self.held[token])
                self.backend.disarm(token)
                del self.held[token]

    def release(self):
        errors = []
        for token in tuple(self.held):
            try:
                self.let_go(token)
            except (DeliveryError, OSError) as exc:
                errors.append(exc)
        if errors:
            # The helper retains any release without a hook receipt.
            self.backend.emergency()
            self.held.clear()
            raise DeliveryError("a release was not confirmed; the independent helper was asked to release it") from errors[0]

    def stop(self, why):
        self.cancelled = why
        try:
            with self.lock:
                self.release()
        except (DeliveryError, OSError):
            pass                         # close() also checks the helper's exit

    def __exit__(self, kind, value, tb):
        try:
            self.release()
        finally:
            self.closed = True
            with _active_lock:
                _active.discard(self)
            if self.watch and self.watch is not threading.current_thread():
                self.watch.join(.1)
            self.backend.close()
        return False

    def pause(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.guard()
            time.sleep(min(.008, max(0, end - time.monotonic())))

    def where(self):
        return self.backend.where()

    def wait(self, seconds):
        self.pause(seconds)

    def move(self, x, y, target=False):
        x, y = round(x), round(y)
        self.backend.point(x, y, target)
        self.guard()
        self.at = x, y
        if self.backend.where() == (x, y):
            return                              # Windows need not report a no-op move
        left, top, width, height = self.layout[0]
        self.send((0, absolute(x, left, width), absolute(y, top, height), 0, 0xE001))
        end = time.monotonic() + .5
        while self.backend.where() != (x, y):
            if time.monotonic() >= end:
                raise DeliveryError("the pointer did not reach the requested pixel")
            self.pause(.002)

    def before_drag(self, x, y, name):
        """Windows can count an earlier click as the first half of a double-click."""
        last = _last_press
        if not last or last[:2] != (self.hwnd, self.backend.side(name)):
            return
        u = c.windll.user32
        if abs(x - last[2]) <= u.GetSystemMetrics(36) / 2 and abs(y - last[3]) <= u.GetSystemMetrics(37) / 2:
            self.pause(last[4] + u.GetDoubleClickTime() / 1000 + .005 - time.monotonic())

    def button(self, name, down, point=None):
        global _last_press
        name = self.backend.side(name)
        flags, vk = {"left": ((2, 4), 1), "right": ((8, 16), 2), "middle": ((32, 64), 4)}[name]
        token = ("button", vk)
        if down:
            point = point or self.backend.where()
            self.backend.point(*point, True)
            self.send((0, 0, 0, 0, flags[0]), token, (0, 0, 0, 0, flags[1]), point)
            _last_press = self.hwnd, name, *point, time.monotonic()
        else:
            self.let_go(token)

    def click(self, x, y, button="left", count=1):
        self.move(x, y, True)
        for _ in range(count):
            self.button(button, True, (round(x), round(y)))
            try:
                self.pause(.032)
            finally:
                self.button(button, False)
            self.pause(.04)

    def key(self, vk, down=True):
        import native
        native.MINE[vk] = time.perf_counter()
        token = ("key", vk)
        if not down:
            return self.let_go(token)
        scan = self.backend.scan(vk)
        flags = 8 | (1 if scan & 0xFF00 else 0)
        self.send((1, 0, scan & 255, 0, flags), token, (1, 0, scan & 255, 0, flags | 2))

    def chord(self, codes):
        try:
            for code in codes:
                self.key(code)
                self.pause(.008)
            self.pause(.032)
        finally:
            for code in reversed(codes):
                self.key(code, False)

    def scroll(self, x, y, delta, horizontal=False):
        if not -32768 <= delta <= 32767:
            raise ValueError("wheel delta is out of range")
        self.move(x, y, True)
        self.backend.point(x, y, True)
        self.send((0, 0, 0, int(delta), 0x1000 if horizontal else 0x800))
        self.pause(.016)

    def plain(self, text):
        """As the keys of his keyboard, for a program that takes no letters any other way. Nothing here can be read back, so callers look at the picture.
        A dialog that opens in the middle ends it: the rest would go into that."""
        progress = self.progress = Progress(len(text), method="plain keys")
        front = self.backend.front()
        for char in tidy(text):
            self.guard()
            if self.backend.front() != front:
                raise DeliveryError(f"another part of the program opened; {progress.describe()}")
            code = {"\n": 13, "\t": 9}.get(char) or self.backend.typed(char)
            if code is None:
                self.character(char)
            else:
                codes = [vk for vk, bit in ((16, 0x100), (17, 0x200), (18, 0x400)) if code & bit] + [code & 0xFF]
                try:
                    for vk in codes:
                        self.key(vk)
                finally:
                    for vk in reversed(codes):
                        self.key(vk, False)
            progress.delivered += 1
        return progress

    def character(self, char):
        # Surrogate pairs remain together. Progress counts Unicode code points,
        # not UTF-16 packets, so a half-delivered emoji earns no character.
        for unit in units(char):
            token = ("unicode", unit)
            self.send((1, 0, unit, 0, 4), token, (1, 0, unit, 0, 6))
            self.let_go(token)

    def characters(self, text):
        with self.lock:
            self.guard()
            self.downs += 1
            permit = lambda: not (self.cancelled or self.backend.interrupted) and self.backend.foreground() == self.hwnd
            return self.backend.characters(text, permit, lambda: self.backend.foreground() == self.hwnd)

    def text(self, text, method="auto"):
        text = tidy(text)
        text.encode("utf-16-le")         # reject isolated surrogates before any input
        state = self.backend.text_state()
        progress = self.progress = Progress(len(text), exact=state.text is not None)
        if not text:
            return progress
        if state.text is None and not state.caret:
            raise DeliveryError("this box exposes neither text nor a cursor; nothing was typed")
        prefix = state.text[:state.start] if state.text is not None else None
        suffix = state.text[state.end:] if state.text is not None else None
        try:
            if method not in ("auto", "keys", "paste"):
                raise ValueError("unknown text delivery method")
            if method != "keys" and getattr(self.backend, "pasteable", False):
                return self.paste(text, state, prefix, suffix, progress)
            if method == "paste":
                raise DeliveryError("this box has not established a safe paste route; nothing was typed")
            index, width = 0, 32
            while index < len(text):
                self.guard()
                before = self.backend.text_state()
                if before.identity != state.identity:
                    raise DeliveryError("the text box changed")
                finish = index + 1
                char = text[index]
                if hasattr(self.backend, "characters") and char not in "\t\n()[]{}\"'`":
                    while finish < min(len(text), index + width) and text[finish] not in "\t\n()[]{}\"'`":
                        finish += 1
                    try:
                        arrived, complete = self.characters(text[index:finish])
                    except DeliveryError as exc:
                        progress.delivered = index + getattr(exc, "delivered", 0)
                        raise
                    progress.delivered = index + arrived
                    if not complete:
                        raise DeliveryError("the input run was interrupted; no retry")
                elif char == "\n":
                    self.key(13)
                    try:
                        self.pause(.008)
                    finally:
                        self.key(13, False)
                    progress.delivered = finish
                else:
                    self.character(char)
                    progress.delivered = finish
                char = text[finish - 1]
                began = time.monotonic()
                end = began + .75
                expected = prefix + text[:finish] if prefix is not None else None
                while True:
                    self.guard()
                    now = self.backend.text_state()
                    if now.identity != state.identity:
                        raise DeliveryError("the text box changed")
                    if expected is not None:
                        if now.text == expected + suffix and now.start == now.end == len(expected):
                            progress.verified = finish
                            break
                        # A selected autocomplete suffix is new text produced by
                        # this input, not a selection that belonged to the user.
                        # Remove it rather than accepting it with Tab or Enter.
                        if now.text is not None and now.start == len(expected) < now.end and now.text[:now.start] == expected and now.text[now.end:] == suffix and time.monotonic() < end:
                            self.chord([8])
                            self.pause(.008)
                            continue
                        # Paired punctuation inserted after the cursor is likewise
                        # removable only while both untouched sides still match.
                        tail = (now.text or "")[len(expected):]
                        paired = tail[:-len(suffix)] if suffix and tail.endswith(suffix) else tail if not suffix else ""
                        if paired and all(ch in (")", "]", "}", '"', "'", "`") for ch in paired) and now.text == expected + paired + suffix and now.start == now.end == len(expected) and time.monotonic() < end:
                            self.chord([46])
                            self.pause(.008)
                            continue
                        # Editors may insert indentation after OUR newline. Only
                        # that exact new whitespace may be removed, never his text.
                        extra = (now.text or "")[len(expected):now.start]
                        if char == "\n" and extra and not extra.strip(" \t") and now.text == expected + extra + suffix and now.start == now.end and time.monotonic() < end:
                            # Smart Backspace may remove several spaces at once.
                            # Read again after ONE key; never count keys as spaces.
                            self.chord([8])
                            self.pause(.008)
                            continue
                    elif now.caret and now.caret != before.caret:
                        break
                    if time.monotonic() >= end:
                        raise DeliveryError("the box did not confirm the next character (possibly autocomplete or auto-indent); no retry")
                    self.pause(.004)
                elapsed = time.monotonic() - began
                width = max(1, width // 2) if elapsed > .04 else min(128, width * 2)
                index = finish
            return progress
        except BaseException as exc:
            # Preserve cancellation's type for the planner while adding an exact
            # distinction between readback and hook-only delivery.
            if isinstance(exc, DeliveryError):
                raise DeliveryError(f"{exc}; {progress.describe()}") from exc
            exc.args = (f"{exc}; {progress.describe()}",)
            raise


    def paste(self, text, state, prefix, suffix, progress):
        """Only for an established editable text control; never probe Ctrl+V elsewhere."""
        progress.method = "paste"
        expected = prefix + text + suffix if prefix is not None else None
        with self.backend.clipboard(text):
            self.guard()
            self.chord([17, 86])
            progress.delivered = len(text)
            end = time.monotonic() + 2
            while True:
                self.guard()
                now = self.backend.text_state()
                if now.identity != state.identity:
                    raise DeliveryError("the text box changed")
                if expected is None:
                    if now.caret and now.caret != state.caret:
                        return progress       # cursor evidence, never exact-text proof
                elif now.text == expected and now.start == now.end == len(prefix) + len(text):
                    progress.verified = len(text)
                    return progress
                # Report only a read-back insertion with BOTH original sides
                # preserved. No fallback after a paste may duplicate partial text.
                if expected is not None and now.text is not None and now.text.startswith(prefix) and now.text.endswith(suffix):
                    actual = now.text[len(prefix):len(now.text)-len(suffix) if suffix else len(now.text)]
                    matched = 0
                    for a, b in zip(actual, text):
                        if a != b: break
                        matched += 1
                    progress.verified = matched
                if time.monotonic() >= end:
                    raise DeliveryError("the box did not confirm the paste; no retry")
                self.pause(.008)


# All Win32 definitions live here so the policy above can be tested without input.
class Mouse(c.Structure):
    _fields_ = [("x", w.LONG), ("y", w.LONG), ("data", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", c.c_size_t)]


class Key(c.Structure):
    _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", c.c_size_t)]


class Payload(c.Union):
    _fields_ = [("mouse", Mouse), ("key", Key)]


class Input(c.Structure):
    _fields_ = [("kind", w.DWORD), ("payload", Payload)]


class KeyboardHook(c.Structure):
    _fields_ = [("vk", w.DWORD), ("scan", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", c.c_size_t)]


class MouseHook(c.Structure):
    _fields_ = [("point", w.POINT), ("data", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", c.c_size_t)]


class Gui(c.Structure):
    _fields_ = [("size", w.DWORD), ("flags", w.DWORD), ("active", w.HWND), ("focus", w.HWND), ("capture", w.HWND), ("menu", w.HWND), ("moving", w.HWND), ("caret", w.HWND), ("rect", w.RECT)]


def packet(event, mark):
    kind, x, y, data, flags = event
    return Input(kind, Payload(mouse=Mouse(x, y, data & 0xFFFFFFFF, flags, 0, mark))) if kind == 0 else Input(1, Payload(key=Key(x, y, flags, 0, mark)))


@dataclass
class Batch:
    events: list
    finishes: dict
    permit: object
    seen: object
    target: object = None
    index: int = 0
    delivered: int = 0
    blocked: bool = False

    def observe(self, up):
        if not up:
            # Finish an already-started surrogate pair on Stop, but never send
            # its low surrogate to a different foreground window.
            continuation = self.index > 0 and self.index - 1 not in self.finishes
            allowed = self.target() if continuation and self.target else self.permit()
            if not allowed:
                self.blocked = True
        if not self.blocked:
            self.delivered = self.finishes.get(self.index, self.delivered)
        self.index += 1
        if self.index == len(self.events):
            self.seen.set()
        return up or not self.blocked


class Windows:
    def __init__(self, hwnd, own=False):
        self.hwnd, self.interrupted, self.own, self.kept, self.used = hwnd, "", own, None, lambda: False
        self.above = None
        if own:
            import native
            self.above = native.home(hwnd)
        self.u, self.k = c.WinDLL("user32", use_last_error=True), c.WinDLL("kernel32", use_last_error=True)
        self.proc = c.WINFUNCTYPE(c.c_ssize_t, c.c_int, w.WPARAM, w.LPARAM)
        self.enum = c.WINFUNCTYPE(w.BOOL, w.HANDLE, w.HDC, c.POINTER(w.RECT), w.LPARAM)
        for name, args, result in (
            ("SendInput", [w.UINT, c.POINTER(Input), c.c_int], w.UINT),
            ("GetForegroundWindow", [], w.HWND), ("WindowFromPoint", [w.POINT], w.HWND),
            ("GetAncestor", [w.HWND, w.UINT], w.HWND), ("GetKeyboardLayout", [w.DWORD], c.c_void_p),
            ("GetWindowThreadProcessId", [w.HWND, c.POINTER(w.DWORD)], w.DWORD),
            ("SetWindowsHookExW", [c.c_int, self.proc, w.HINSTANCE, w.DWORD], w.HANDLE),
            ("CallNextHookEx", [w.HANDLE, c.c_int, w.WPARAM, w.LPARAM], c.c_ssize_t),
            ("UnhookWindowsHookEx", [w.HANDLE], w.BOOL),
            ("GetMessageW", [c.POINTER(w.MSG), w.HWND, w.UINT, w.UINT], w.BOOL),
            ("PostThreadMessageW", [w.DWORD, w.UINT, w.WPARAM, w.LPARAM], w.BOOL),
            ("GetGUIThreadInfo", [w.DWORD, c.POINTER(Gui)], w.BOOL),
            ("MapVirtualKeyExW", [w.UINT, w.UINT, c.c_void_p], w.UINT), ("VkKeyScanExW", [w.WCHAR, c.c_void_p], c.c_short),
            ("SetThreadDpiAwarenessContext", [c.c_void_p], c.c_void_p),
            ("EnumDisplayMonitors", [w.HDC, c.POINTER(w.RECT), self.enum, w.LPARAM], w.BOOL),
            ("SendMessageTimeoutW", [w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, c.POINTER(c.c_size_t)], c.c_size_t),
        ):
            f = getattr(self.u, name)
            f.argtypes, f.restype = args, result
        self.k.GetModuleHandleW.argtypes, self.k.GetModuleHandleW.restype = [w.LPCWSTR], w.HMODULE
        self.ready = threading.Event()
        # Windows preserves only the low DWORD for mouse dwExtraInfo on some
        # desktops, although the public structure uses ULONG_PTR.
        self.pending, self.serial = {}, secrets.randbits(16) << 16
        self.target, self.withheld = None, None
        self.helper = self.thread = None
        self.helper_armed, self.helper_uncertain = set(), False
        self.thread_id = None
        self.answers = queue.Queue()
        self.error, self.reader, self.pasteable, self.projected = "", None, False, False

    def layout(self):
        old = self.u.SetThreadDpiAwarenessContext(c.c_void_p(-4))
        try:
            monitors = []
            def visit(monitor, dc, rect, data):
                r = rect.contents
                monitors.append((r.left, r.top, r.right, r.bottom))
                return True
            if not self.u.EnumDisplayMonitors(None, None, self.enum(visit), 0):
                raise DeliveryError("the display layout is unavailable")
            bounds = tuple(self.u.GetSystemMetrics(i) for i in (76, 77, 78, 79))
            thread = self.u.GetWindowThreadProcessId(self.hwnd, None)
            return bounds, tuple(sorted(monitors)), self.u.GetKeyboardLayout(thread)
        finally:
            self.u.SetThreadDpiAwarenessContext(old)

    def front(self):
        return self.u.GetForegroundWindow()

    def foreground(self):
        front = self.front()
        return self.hwnd if self.ours(front) else front

    def ours(self, hwnd):
        """The window itself, or with `own` a menu or a dialog of it."""
        if hwnd == self.hwnd:
            return True
        if not self.own or not hwnd:
            return False
        if hwnd == self.above and self.used():          # a press on "Create" closed the dialog, and the window it belonged to is there again
            return True
        import native
        return native.part_of(hwnd, self.hwnd)

    def typed(self, char):
        """The key for this letter on the keyboard of that window, with 0x100 for shift, or nothing where it has none or one that waits for the next letter."""
        layout = self.layout()[2]
        code = self.u.VkKeyScanExW(char, layout) if len(char) == 1 and ord(char) < 0x10000 else -1
        if code == -1 or code & 0xFF == 0xFF or self.u.MapVirtualKeyExW(code & 0xFF, 2, layout) & 0x80000000:
            return None
        return code & 0xFFFF

    def where(self):
        p = w.POINT()
        if not self.u.GetPhysicalCursorPos(c.byref(p)):
            raise DeliveryError("the pointer position is unavailable")
        return p.x, p.y

    def point(self, x, y, target):
        old = self.u.SetThreadDpiAwarenessContext(c.c_void_p(-4))
        try:
            if not any(l <= x < r and t <= y < b for l, t, r, b in self.layout()[1]):
                raise DeliveryError("the point falls in a gap between displays")
            rect = w.RECT()
            if not self.u.GetClipCursor(c.byref(rect)) or not rect.left <= x < rect.right or not rect.top <= y < rect.bottom:
                raise DeliveryError("the pointer is confined outside that point")
            under = self.u.WindowFromPoint(w.POINT(x, y))
            if target and not self.ours(self.u.GetAncestor(under, 2)):
                raise DeliveryError("another window covers the input point")
            if target:
                self.target = x, y
            info = self.gui()
            if info.capture and not self.ours(self.u.GetAncestor(info.capture, 2)):
                raise DeliveryError("another window has captured the pointer")
        finally:
            self.u.SetThreadDpiAwarenessContext(old)

    def side(self, name):
        return {"left": "right", "right": "left"}.get(name, name) if self.u.GetSystemMetrics(23) else name

    def down(self, token):
        return token[0] != "unicode" and bool(self.u.GetAsyncKeyState(token[1]) & 0x8000)

    def scan(self, code):
        scan = self.u.MapVirtualKeyExW(code, 4, self.layout()[2])
        if not scan:
            raise DeliveryError("this keyboard layout has no scan code for that key")
        # Of delete, insert, home, end, page up and down and the arrows Windows names the twin on the number pad: that one writes a digit or a point.
        return scan | 0xE000 if code in FAR else scan

    def open(self):
        self.thread = threading.Thread(target=self.hooks, daemon=True)
        self.thread.start()
        if not self.ready.wait(2) or self.error:
            raise DeliveryError(self.error or "input hooks did not start")
        self.helper = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--release-watch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL, creationflags=0x08000000, bufsize=0)
        def answers():
            try:
                for line in self.helper.stdout:
                    self.answers.put(line.strip())
                self.answers.put(b"closed")
            finally:
                self.helper.stdout.close()
        threading.Thread(target=answers, daemon=True).start()
        self.acknowledge(b"ready")

    def acknowledge(self, expected):
        try:
            answer = self.answers.get(timeout=1)
        except queue.Empty as exc:
            raise DeliveryError("the release helper did not answer in time") from exc
        if answer != expected:
            raise DeliveryError("the release helper did not acknowledge")

    def hooks(self):
        hooks = []
        def observe(kind, code, message, address):
            if code >= 0:
                item = c.cast(address, c.POINTER(KeyboardHook if kind else MouseHook)).contents
                pending = self.pending.get(item.extra)
                if pending is not None:
                    batch = pending if isinstance(pending, Batch) else None
                    event, seen = (batch.events[batch.index], batch.seen) if batch else pending
                    # A matching mark alone is not sufficient: up/down and device
                    # must also match. Marked mouse movement may be coalesced by apps.
                    flags = event[4]
                    expected = (0x101 if flags & 2 else 0x100) if kind else next(m for f, m in ((2, 0x201), (4, 0x202), (8, 0x204), (16, 0x205), (32, 0x207), (64, 0x208), (0x800, 0x20A), (0x1000, 0x20E), (1, 0x200)) if flags & f)
                    matches = kind == event[0] and bool(item.flags & (0x10 if kind else 1)) and message in ((expected, expected + 4) if kind else (expected,))
                    if kind and matches:
                        matches = bool(item.flags & 0x80) == bool(flags & 2) and item.scan == event[2]
                    if matches:
                        if not kind and flags in (2, 8, 32):
                            # Only our marked down, at its actual dispatch point. Never block an up.
                            if ((item.point.x, item.point.y) != self.target or self.interrupted
                                    or self.foreground() != self.hwnd
                                    or not self.ours(self.u.GetAncestor(self.u.WindowFromPoint(item.point), 2))):
                                self.withheld = item.extra
                                seen.set()
                                return 1
                        if batch:
                            # Every down is checked in the hook, not just when the
                            # batch was queued. Ups must pass even after Stop.
                            if not batch.observe(bool(flags & 2)):
                                return 1
                        else:
                            seen.set()
                elif not (kind and self.kept and self.kept.takes(item)):
                    self.interrupted = "you used the mouse or keyboard"
            return self.u.CallNextHookEx(None, code, message, address)
        callbacks = [self.proc(lambda n, m, p: observe(0, n, m, p)), self.proc(lambda n, m, p: observe(1, n, m, p))]
        try:
            for kind, callback in zip((14, 13), callbacks):
                hook = self.u.SetWindowsHookExW(kind, callback, self.k.GetModuleHandleW(None), 0)
                if not hook:
                    self.error = "Windows refused the input hook"
                    return
                hooks.append(hook)
            self.thread_id = self.k.GetCurrentThreadId()
            message = w.MSG()
            self.u.PeekMessageW(c.byref(message), None, 0, 0, 0)  # create the thread queue
            self.ready.set()
            # GetMessage services low-level hooks immediately. Polling with a
            # Windows Event.wait(1ms) actually waits a scheduler tick on some PCs.
            while self.u.GetMessageW(c.byref(message), None, 0, 0) > 0:
                self.u.TranslateMessage(c.byref(message))
                self.u.DispatchMessageW(c.byref(message))
        finally:
            self.ready.set()
            for hook in hooks:
                self.u.UnhookWindowsHookEx(hook)

    def send(self, event):
        self.serial = (self.serial + 1) & 0xFFFFFFFF or 1
        mark, seen = self.serial, threading.Event()
        self.pending[mark] = event, seen
        try:
            data = packet(event, mark)
            if self.u.SendInput(1, c.byref(data), c.sizeof(Input)) != 1:
                raise DeliveryError("Windows refused input (possibly a higher-rights window)")
            if not seen.wait(.5):
                raise DeliveryError("the input hook did not confirm delivery; no retry")
            if not event[0] and event[4] in (2, 8, 32) and self.withheld == mark:
                self.withheld = None
                raise Withheld("the window or pointer changed at the press")
        finally:
            self.pending.pop(mark, None)

    def characters(self, text, permit, target):
        events, finishes, releases = [], {}, {}
        for count, char in enumerate(text, 1):
            for unit in units(char):
                down, up = (1, 0, unit, 0, 4), (1, 0, unit, 0, 6)
                events.extend((down, up))
                releases[unit] = up
            finishes[len(events)-1] = count
        armed = [(("unicode", unit), event) for unit, event in releases.items()]
        self.command("arm_many", armed)
        self.serial = (self.serial + 1) & 0xFFFFFFFF or 1
        mark = self.serial
        receipt = Batch(events, finishes, permit, threading.Event(), target=target)
        self.pending[mark] = receipt
        try:
            data = (Input * len(events))(*(packet(event, mark) for event in events))
            if self.u.SendInput(len(events), data, c.sizeof(Input)) != len(events):
                raise DeliveryError("Windows refused part of the input run; no retry")
            if not receipt.seen.wait(.5):
                raise DeliveryError("the input hook did not confirm the whole run; no retry")
            self.command("disarm_many", [token for token, _ in armed])
            return receipt.delivered, not receipt.blocked
        except BaseException as exc:
            if isinstance(exc, DeliveryError):
                exc.delivered = receipt.delivered
            self.emergency()
            raise
        finally:
            self.pending.pop(mark, None)

    def command(self, action, token=None, event=None):
        if not self.helper or self.helper.poll() is not None:
            raise DeliveryError("the independent release helper stopped")
        uncertain = self.helper_uncertain
        self.helper_uncertain = True
        self.helper.stdin.write((json.dumps([action, token, event]) + "\n").encode("ascii"))
        self.acknowledge(b"ok")
        if action == "arm":
            self.helper_armed.add(tuple(token))
        elif action == "disarm":
            self.helper_armed.discard(tuple(token))
        elif action == "arm_many":
            self.helper_armed.update(tuple(key) for key, _ in token)
        elif action == "disarm_many":
            self.helper_armed.difference_update(tuple(key) for key in token)
        elif action == "release":
            self.helper_armed.clear()
        # Emergency releases have SendInput results, not our hook receipts.
        self.helper_uncertain = uncertain or action == "release"

    def arm(self, token, event):
        self.command("arm", token, event)

    def disarm(self, token):
        self.command("disarm", token)

    def emergency(self):
        self.command("release")

    def close(self):
        try:
            if self.helper:
                self.helper.stdin.close()       # EOF releases anything still armed
                if not self.helper_armed and not self.helper_uncertain:
                    # All ups already have hook receipts and disarm acknowledgments.
                    # Python process teardown is not input delivery; reap it off the
                    # Stop path rather than spending another scheduler tick here.
                    threading.Thread(target=self.reap, args=(self.helper,), daemon=True).start()
                else:
                    try:
                        code = self.helper.wait(2)
                        if code:
                            raise DeliveryError("the release helper could not release every event")
                    except subprocess.TimeoutExpired as exc:
                        raise DeliveryError("the release helper did not finish; key state is unverified") from exc
        finally:
            if self.thread_id:
                self.u.PostThreadMessageW(self.thread_id, 0x12, 0, 0)
            if self.thread:
                self.thread.join(1)

    @staticmethod
    def reap(helper):
        try:
            helper.wait(2)
        except subprocess.TimeoutExpired:
            helper.terminate()              # no armed or uncertain input remains
            helper.wait(2)

    def gui(self):
        thread = self.u.GetWindowThreadProcessId(self.hwnd, None)
        info = Gui(size=c.sizeof(Gui))
        if not thread or not self.u.GetGUIThreadInfo(thread, c.byref(info)):
            raise DeliveryError("the focused box is unavailable")
        return info

    def text_state(self):
        info, pid = self.gui(), w.DWORD()
        thread = self.u.GetWindowThreadProcessId(info.focus, c.byref(pid))
        identity = (self.hwnd, thread, pid.value, info.focus, info.caret)
        caret = (info.rect.left, info.rect.top, info.rect.right, info.rect.bottom) if info.caret else ()
        if self.reader is None:
            self.reader = self.text_reader(info.focus)
        if self.reader:
            extra, text, start, end = self.reader()
            if self.projected:
                # EditContext is a screen-reader/IME buffer, not the document.
                # An empty editor can expose a synthetic newline. Its selection
                # is useful cursor evidence, but its value cannot prove text.
                return TextState(identity + extra, (start, end), None, start, end)
            return TextState(identity + extra, caret, text, start, end)
        return TextState(identity, caret)

    @contextmanager
    def clipboard(self, text):
        import borrow
        with borrow.Clip() as clip:
            clip.put(text.replace("\n", "\r\n"))
            # Fail before Ctrl+V if Windows did not keep every privacy marker.
            with clip.open():
                if any((clip.raw(number) or b"")[:len(value)] != value for number, value in borrow.QUIET):
                    raise DeliveryError("the clipboard privacy markers were not retained; nothing was pasted")
            yield

    def text_reader(self, focus):
        # UIA is imported only in the foreground typing path, on its caller's COM
        # thread. No clipboard, password values or text are sent to the helper.
        name = c.create_unicode_buffer(256)
        self.u.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, c.c_int]
        self.u.GetWindowLongW.argtypes = [w.HWND, c.c_int]
        self.u.GetClassNameW(focus, name, len(name))
        if "EDIT" in name.value.upper():
            style = self.u.GetWindowLongW(focus, -16)
            if style & 0x20:
                raise DeliveryError("not into a password box")
            self.pasteable = not bool(style & 0x800)
            def native_read():
                def ask(message, a=0, b=0):
                    out = c.c_size_t()
                    if not self.u.SendMessageTimeoutW(focus, message, a, b, 2, 300, c.byref(out)):
                        raise DeliveryError("the text box did not answer")
                    return out.value
                size = ask(14)
                buf = c.create_unicode_buffer(size + 1)
                ask(13, len(buf), c.addressof(buf))
                start, end = w.DWORD(), w.DWORD()
                ask(0xB0, c.addressof(start), c.addressof(end))
                # A cross-process read can catch the edit between the two UTF-16
                # packets of an emoji. Preserve that transient state and wait for
                # the complete readback; do not throw or count it as a character.
                raw = buf.value.encode("utf-16-le", "surrogatepass")
                head = tidy(raw[:2 * start.value].decode("utf-16-le", "surrogatepass"))
                tail = tidy(raw[:2 * end.value].decode("utf-16-le", "surrogatepass"))
                return (), tidy(buf.value), len(head), len(tail)
            return native_read
        import page
        try:
            el = page.client().GetFocusedElement()
            if el.CurrentIsPassword:
                raise DeliveryError("not into a password box")
            runtime = tuple(el.GetRuntimeId())
            pattern = el.GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern)
            try:
                value_pattern = el.GetCurrentPattern(10002).QueryInterface(page.U.IUIAutomationValuePattern)
                self.pasteable = el.CurrentControlType == 50004 and not value_pattern.CurrentIsReadOnly
                self.projected = el.CurrentClassName == "native-edit-context"
            except (page.comtypes.COMError, AttributeError, ValueError):
                value_pattern = None
        except DeliveryError:
            raise
        except (page.comtypes.COMError, AttributeError, ValueError):
            return None
        def read():
            current = page.client().GetFocusedElement()
            if current.CurrentIsPassword or tuple(current.GetRuntimeId()) != runtime:
                raise DeliveryError("the text box changed")
            selection, doc = pattern.GetSelection(), pattern.DocumentRange
            if selection.Length != 1:
                raise DeliveryError("the text selection is unavailable or has several ranges")
            spot = selection.GetElement(0)
            left = doc.Clone()
            left.MoveEndpointByRange(1, spot, 0)
            head, selected = (tidy(x.GetText(-1) or "") for x in (left, spot))
            full = tidy(value_pattern.CurrentValue or "") if value_pattern is not None else tidy(doc.GetText(-1) or "")
            if value_pattern is None and (full == "\ufffc" or full.endswith("\n")):
                # TextPattern can include an empty embedded object or a final
                # paragraph terminator absent from the actual editable value.
                # ValuePattern must prove the difference; never strip real text.
                try:
                    value = current.GetCurrentPattern(10002).QueryInterface(page.U.IUIAutomationValuePattern)
                    actual = tidy(value.CurrentValue or "")
                    if (full == "\ufffc" and not actual and not head and not selected) or full == actual + "\n":
                        full = actual
                except (page.comtypes.COMError, AttributeError, ValueError):
                    pass
            return (runtime,), full, min(len(head), len(full)), min(len(head) + len(selected), len(full))
        return read


def by_hand(item):
    """Did this key come from a keyboard, and not from a program?"""
    return not item.flags & 0x10


class Kept:
    """While another window is in front for a moment, what he types is kept back, and his own window gets it in the same order once it is in front again. The step that runs hears of it and stops."""
    MARK = 0x54505254
    LONG = 2.5                      # seconds in which his letters may wait. Then the step that runs stops

    def __init__(self, hwnd):
        """hwnd: the window that is in front only for a moment."""
        self.hwnd, self.held, self.downs, self.through, self.lost, self.since, self.thread = hwnd, [], set(), False, 0, 0, None
        self.lock, self.ready, self.thread_id = threading.Lock(), threading.Event(), None
        self.windows = Windows(hwnd, True)
        self.u = self.windows.u

    def __enter__(self):
        self.his = self.u.GetForegroundWindow()
        self.thread = None
        if self.his and not self.windows.ours(self.his):        # in that window itself his keys are where they belong
            self.thread = threading.Thread(target=self.hook, daemon=True)
            self.thread.start()
            self.ready.wait(1)
        return self

    def takes(self, item):
        """Is this key only kept, so that nothing has to stop for it? Escape always stops."""
        if not self.thread or not by_hand(item) or item.vk == 27:
            return False
        self.since = self.since or time.monotonic()
        return time.monotonic() - self.since < self.LONG

    def hook(self):
        def see(code, message, address):
            if code >= 0 and not self.through:
                item = c.cast(address, c.POINTER(KeyboardHook)).contents
                up = message in (0x101, 0x105)
                if item.extra != self.MARK and by_hand(item):
                    with self.lock:
                        if not self.through and (self.held or not up and self.u.GetForegroundWindow() != self.his):
                            if up and item.vk not in self.downs:        # it went down before: the window that saw that sees this
                                return self.u.CallNextHookEx(None, code, message, address)
                            (self.downs.discard if up else self.downs.add)(item.vk)
                            self.held.append((1, item.vk, item.scan, 0, (2 if up else 0) | (1 if item.flags & 1 else 0)))
                            return 1
            return self.u.CallNextHookEx(None, code, message, address)
        call = self.windows.proc(see)
        hook = self.u.SetWindowsHookExW(13, call, self.windows.k.GetModuleHandleW(None), 0)
        self.thread_id, message = self.windows.k.GetCurrentThreadId(), w.MSG()
        self.u.PeekMessageW(c.byref(message), None, 0, 0, 0)
        self.ready.set()
        while hook and self.u.GetMessageW(c.byref(message), None, 0, 0) > 0:
            pass
        if hook:
            self.u.UnhookWindowsHookEx(hook)

    def __exit__(self, *_):
        """Call it after his window is back."""
        if not self.thread:
            return False
        end = time.monotonic() + 1
        while self.held and self.u.GetForegroundWindow() != self.his and time.monotonic() < end:
            time.sleep(.005)
        while True:
            with self.lock:
                batch, self.held = self.held, []
                if not batch:
                    self.through = True
                    break
            if self.u.GetForegroundWindow() != self.his:        # he went somewhere else himself, or his window is gone: they are not for that one
                self.lost += sum(not event[4] & 2 for event in batch)
                continue
            data = (Input * len(batch))(*(packet(event, self.MARK) for event in batch))
            self.u.SendInput(len(batch), data, c.sizeof(Input))
        if self.thread_id:
            self.u.PostThreadMessageW(self.thread_id, 0x12, 0, 0)
        self.thread.join(1)
        return False


def release_watch():
    """Separate process: EOF after a parent crash releases only its armed events."""
    u = c.WinDLL("user32")
    u.SendInput.argtypes, u.SendInput.restype = [w.UINT, c.POINTER(Input), c.c_int], w.UINT
    held, failed = {}, False
    def release():
        nonlocal failed
        for event in held.values():
            data = packet(event, 0)
            failed |= u.SendInput(1, c.byref(data), c.sizeof(Input)) != 1
        held.clear()
    print("ready", flush=True)
    try:
        for line in sys.stdin.buffer:
            action, token, event = json.loads(line)
            if action == "arm":
                held[tuple(token)] = event
            elif action == "arm_many":
                held.update((tuple(key), up) for key, up in token)
            elif action == "disarm":
                held.pop(tuple(token), None)
            elif action == "disarm_many":
                for key in token:
                    held.pop(tuple(key), None)
            elif action == "release":
                release()
            print("ok", flush=True)
    finally:
        release()
    return int(failed)


if __name__ == "__main__" and sys.argv[1:] == ["--release-watch"]:
    sys.exit(release_watch())
