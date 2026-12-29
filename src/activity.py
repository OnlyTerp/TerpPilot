"""Physical input in a job's window. Only window IDs, sequence numbers and times are kept, never keys or text.

Hooks live only during a request. Injected input is ignored. A missing hook is a failure, not permission to type.
Timestamps use perf_counter, the same high-resolution clock as fresh observations.
"""
import ctypes as c
from ctypes import wintypes as w
import threading
import time

QUIET = 1.0


class Watch:
    def __init__(self):
        self.events, self.serial = {}, 0
        self.ready, self.error, self.thread_id = False, "", 0
        self.started = threading.Event()
        self.thread = None

    def record(self, hwnd, injected=False):
        if hwnd and not injected:
            self.serial += 1
            self.events[int(hwnd)] = self.serial, time.perf_counter()

    def mark(self, hwnd):
        return self.events.get(int(hwnd), (0, 0.0))

    def __enter__(self):
        self.thread = threading.Thread(target=self._listen, daemon=True, name="job-input")
        self.thread.start()
        if not self.started.wait(3):
            self.error = "I couldn't watch for your typing, so I left the window alone."
        return self

    def __exit__(self, *exc):
        if self.thread_id:
            u = c.WinDLL("user32", use_last_error=True)
            u.PostThreadMessageW(w.DWORD(self.thread_id), 0x12, 0, 0)
        if self.thread:
            self.thread.join(3)

    def _listen(self):
        u, k = c.WinDLL("user32", use_last_error=True), c.WinDLL("kernel32", use_last_error=True)
        result = c.c_ssize_t
        callback = c.WINFUNCTYPE(result, c.c_int, w.WPARAM, w.LPARAM)
        u.SetWindowsHookExW.argtypes = [c.c_int, callback, w.HINSTANCE, w.DWORD]
        u.SetWindowsHookExW.restype = w.HHOOK
        u.CallNextHookEx.argtypes = [w.HHOOK, c.c_int, w.WPARAM, w.LPARAM]
        u.CallNextHookEx.restype = result
        u.UnhookWindowsHookEx.argtypes = [w.HHOOK]
        u.GetForegroundWindow.restype = w.HWND
        u.WindowFromPoint.argtypes, u.WindowFromPoint.restype = [w.POINT], w.HWND
        u.GetAncestor.argtypes, u.GetAncestor.restype = [w.HWND, w.UINT], w.HWND
        k.GetModuleHandleW.argtypes, k.GetModuleHandleW.restype = [w.LPCWSTR], w.HMODULE
        k.GetCurrentThreadId.restype = w.DWORD

        class Key(c.Structure):
            _fields_ = [("unused", w.DWORD * 2), ("flags", w.DWORD), ("time", w.DWORD), ("extra", c.c_size_t)]

        class Mouse(c.Structure):
            _fields_ = [("point", w.POINT), ("data", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", c.c_size_t)]

        def key(code, message, data):
            if code >= 0 and message in (0x100, 0x101, 0x104, 0x105):
                event = c.cast(data, c.POINTER(Key)).contents
                self.record(u.GetForegroundWindow(), bool(event.flags & 0x10))
            return u.CallNextHookEx(None, code, message, data)

        def mouse(code, message, data):
            if code >= 0 and message in (0x200, 0x201, 0x202, 0x204, 0x205, 0x207, 0x208, 0x20B, 0x20C, 0x20A, 0x20E):
                event = c.cast(data, c.POINTER(Mouse)).contents
                self.record(u.GetAncestor(u.WindowFromPoint(event.point), 2), bool(event.flags & 1))
            return u.CallNextHookEx(None, code, message, data)

        handlers, hooks = (callback(key), callback(mouse)), []
        try:
            self.thread_id = k.GetCurrentThreadId()
            msg = w.MSG()
            u.PeekMessageW(c.byref(msg), None, 0, 0, 0)  # create the queue before another thread may close it
            for kind, handler in zip((13, 14), handlers):
                hook = u.SetWindowsHookExW(kind, handler, k.GetModuleHandleW(None), 0)
                if not hook:
                    raise OSError(c.get_last_error(), "input hook unavailable")
                hooks.append(hook)
            self.ready = True
            self.started.set()
            while u.GetMessageW(c.byref(msg), None, 0, 0) > 0:
                u.TranslateMessage(c.byref(msg))
                u.DispatchMessageW(c.byref(msg))
        except OSError:
            self.error = "I couldn't watch for your typing, so I left the window alone."
        finally:
            self.ready = False
            self.started.set()
            for hook in hooks:
                u.UnhookWindowsHookEx(hook)
