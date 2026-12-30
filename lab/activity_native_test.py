"""Windows guest only: native input hooks install, injected input reaches only our edit box, and hooks close.

    python lab/activity_native_test.py

This is not a real person's keyboard test. The planner's pause and preservation tests are in ledger_test.py.
"""
from pathlib import Path
import ctypes as c
from ctypes import wintypes as w
import gc
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import activity


class NativeInput(unittest.TestCase):
    def test_hook_lifetime_and_injected_typing(self):
        def live_layouts():
            gc.collect()
            return sum(type(t) is type(c.Structure) and t.__module__ == activity.__name__ for t in gc.get_objects())

        self.type_in_own_window()
        warm = live_layouts()
        for _ in range(3):
            self.type_in_own_window()
        self.assertLessEqual(live_layouts(), warm, "closed jobs retained more native input layouts")

    def type_in_own_window(self):
        u = c.WinDLL("user32", use_last_error=True)
        u.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, c.c_int, c.c_int, c.c_int, c.c_int, w.HWND, w.HMENU, w.HINSTANCE, c.c_void_p]
        u.CreateWindowExW.restype = w.HWND
        u.SetForegroundWindow.argtypes = [w.HWND]
        u.SetFocus.argtypes = [w.HWND]
        u.DestroyWindow.argtypes = [w.HWND]
        u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, c.c_int]
        hwnd = u.CreateWindowExW(0, "EDIT", "mine", 0x10CF0000, 50, 50, 400, 120, None, None, None, None)
        self.assertTrue(hwnd)
        try:
            with activity.Watch() as watch:
                self.assertTrue(watch.ready, watch.error)
                u.SetForegroundWindow(hwnd)
                u.SetFocus(hwnd)
                # keybd_event is deliberately injected; it must not look like the owner's typing.
                u.keybd_event(0x58, 0, 0, 0)
                u.keybd_event(0x58, 0, 2, 0)
                until, message = time.monotonic() + .5, w.MSG()
                while time.monotonic() < until:
                    while u.PeekMessageW(c.byref(message), None, 0, 0, 1):
                        u.TranslateMessage(c.byref(message))
                        u.DispatchMessageW(c.byref(message))
                    time.sleep(.01)
                text = c.create_unicode_buffer(80)
                u.GetWindowTextW(hwnd, text, len(text))
                self.assertIn("x", text.value.casefold(), "the synthetic key did not reach our window")
                self.assertEqual(watch.mark(hwnd), (0, 0))
            self.assertFalse(watch.ready)
            self.assertFalse(watch.thread.is_alive())
        finally:
            u.DestroyWindow(hwnd)


if __name__ == "__main__":
    unittest.main(verbosity=2)
