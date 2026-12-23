"""Small read-only OS helpers the driver does not cover (Windows Win32 and macOS Quartz/AppKit)."""
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

WIN = sys.platform == "win32"


def no_window():
    """Subprocess kwargs to hide console windows on Windows; empty on POSIX."""
    return dict(creationflags=0x08000000) if WIN else {}


def kill_tree(pid):
    """Force-stop a process (and its children on Windows)."""
    if not pid:
        return
    if WIN:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, **no_window())
        return
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return
    end = time.time() + 1.0
    while time.time() < end:
        try:
            os.kill(pid, 0)
        except OSError:
            return
        time.sleep(0.05)
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


if WIN:
    import ctypes as c
    from ctypes import wintypes as w

    u, k = c.WinDLL("user32", use_last_error=True), c.WinDLL("kernel32", use_last_error=True)
    PROC = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    u.SendMessageTimeoutW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, c.POINTER(c.c_size_t)]
    u.EnumChildWindows.argtypes = [w.HWND, PROC, w.LPARAM]
    u.GetForegroundWindow.restype = w.HWND
    for f in (u.SetForegroundWindow, u.IsWindow, u.GetWindowThreadProcessId):
        f.argtypes = [w.HWND] + ([c.POINTER(w.DWORD)] if f is u.GetWindowThreadProcessId else [])
    u.GetClassNameW.argtypes = [w.HWND, w.LPWSTR, c.c_int]
    u.GetWindowRect.argtypes = [w.HWND, c.POINTER(w.RECT)]
    u.SetProcessDpiAwarenessContext(c.c_void_p(-4))
    u.GetDpiForWindow.argtypes = [w.HWND]
    u.MonitorFromWindow.argtypes, u.MonitorFromWindow.restype = [w.HWND, w.DWORD], w.HMONITOR
    CB_GETCOUNT, CB_GETLBTEXT, CB_GETLBTEXTLEN = 0x146, 0x148, 0x149

    def send(hwnd, message, a=0, b=0):
        out = c.c_size_t()
        if not u.SendMessageTimeoutW(hwnd, message, a, b, 2, 60, c.byref(out)):
            return -1
        return c.c_int(out.value & 0xFFFFFFFF).value

    def is_window(window_id):
        return bool(window_id and u.IsWindow(w.HWND(window_id)))

    def foreground_window():
        return int(u.GetForegroundWindow() or 0)

    def window_pid(window_id):
        if not window_id:
            return 0
        pid = w.DWORD()
        u.GetWindowThreadProcessId(w.HWND(window_id), c.byref(pid))
        return int(pid.value)

    def window_title(window_id):
        if not window_id:
            return ""
        name = c.create_unicode_buffer(300)
        u.GetWindowTextW(w.HWND(window_id), name, 300)
        return name.value

    def set_foreground(window_id):
        if window_id:
            u.SetForegroundWindow(w.HWND(window_id))

    def escape_pressed():
        return bool(u.GetAsyncKeyState(0x1B) & 0x8000)

    def options(hwnd, rows):
        """Options of each native drop-down, read without opening it. Other kinds are left out."""
        boxes = {i: e["frame"] for i, e in rows.items() if e["role"] == "ComboBox" and e.get("frame")}
        found = {}
        if not boxes:
            return found

        def visit(child, _):
            name = c.create_unicode_buffer(128)
            u.GetClassNameW(child, name, 128)
            if "COMBOBOX" in name.value.upper():
                r = w.RECT()
                u.GetWindowRect(child, c.byref(r))
                for i, f in boxes.items():
                    if abs(r.left - f["x"]) < 4 and abs(r.top - f["y"]) < 4 and abs(r.right - r.left - f["w"]) < 6:
                        found[i] = [text(child, n) for n in range(min(max(send(child, CB_GETCOUNT), 0), 60))]
            return True

        def text(child, n):
            size = send(child, CB_GETLBTEXTLEN, n)
            if not 0 <= size < 400:
                return ""
            buffer = c.create_unicode_buffer(size + 2)
            send(child, CB_GETLBTEXT, n, c.addressof(buffer))
            return buffer.value

        u.EnumChildWindows(hwnd, PROC(visit), 0)
        return found

    def stretch(hwnd):
        """How much Windows enlarges an app that ignores display scaling. 1.0 for apps that handle it themselves."""
        x, y = w.UINT(), w.UINT()
        c.windll.shcore.GetDpiForMonitor(w.HMONITOR(u.MonitorFromWindow(hwnd, 2)), 0, c.byref(x), c.byref(y))
        own = u.GetDpiForWindow(hwnd) or 96
        return max(1.0, x.value / own) if own == 96 else 1.0

    class keep_focus:
        """Menus can only open in the active window. Hand the keyboard back straight after, and record how long it was away."""

        def __init__(self, target, bring):
            self.target, self.bring, self.ms, self.back = target, bring, 0.0, True

        def __enter__(self):
            self.before, self.start = u.GetForegroundWindow(), time.perf_counter()
            return self

        def __exit__(self, *_):
            end = time.perf_counter() + .08
            while u.GetForegroundWindow() == self.before and time.perf_counter() < end:
                time.sleep(.005)
            if self.before and u.GetForegroundWindow() != self.before and u.IsWindow(self.before):
                pid = w.DWORD()
                u.GetWindowThreadProcessId(self.before, c.byref(pid))
                for _ in range(3):
                    self.bring(pid=pid.value, window_id=self.before)
                    time.sleep(.02)
                    self.back = u.GetForegroundWindow() == self.before
                    if self.back:
                        break
                self.ms = 1000 * (time.perf_counter() - self.start)
            return False

    def launch(command):
        """Start an installed app from its Start menu entry, the way a click on it would."""
        shell = c.windll.shell32
        if command.lower().startswith(("shell:", "https://", "http://")):
            exe, rest = command, None
        else:
            n = c.c_int()
            shell.CommandLineToArgvW.restype = c.POINTER(w.LPWSTR)
            parts = shell.CommandLineToArgvW(w.LPCWSTR(command), c.byref(n))
            exe = parts[0]
            after = command[len(exe) + 2:] if command.startswith('"') else command[len(exe):]
            rest = after.strip() or None
        shell.ShellExecuteW.restype = c.c_ssize_t
        code = shell.ShellExecuteW(None, "open", exe, rest, None, 1)
        if code <= 32:
            raise OSError(f"Windows could not start it (code {code})")

    def kind(window_id):
        """The window's class name, which says what sort of window it is."""
        name = c.create_unicode_buffer(256)
        c.windll.user32.GetClassNameW(w.HWND(window_id), name, 256)
        return name.value

    def under_mouse(window_id):
        """Where the mouse is, in screen pixels, when it is over this window. Otherwise nothing."""
        p = w.POINT()
        if not u.GetPhysicalCursorPos(c.byref(p)):
            return None
        u.WindowFromPoint.restype, u.GetAncestor.restype = w.HWND, w.HWND
        top = u.GetAncestor(w.HWND(u.WindowFromPoint(p) or 0), 2)
        return (p.x, p.y) if top == window_id else None

    def ahead():
        """This program goes before the heavy work in the background."""
        k.GetCurrentProcess.restype, k.SetPriorityClass.argtypes = w.HANDLE, [w.HANDLE, w.DWORD]
        return bool(k.SetPriorityClass(k.GetCurrentProcess(), 0x8000))

else:
    import Quartz
    from AppKit import NSEvent, NSScreen, NSWorkspace

    u = w = c = PROC = None

    def _window_list(on_screen_only=True):
        opts = Quartz.kCGWindowListExcludeDesktopElements
        if on_screen_only:
            opts |= Quartz.kCGWindowListOptionOnScreenOnly
        return Quartz.CGWindowListCopyWindowInfo(opts, Quartz.kCGNullWindowID) or []

    def _window_info(window_id):
        if not window_id:
            return None
        for info in _window_list(on_screen_only=False):
            if info.get("kCGWindowNumber") == window_id:
                return info
        return None

    def is_window(window_id):
        return _window_info(window_id) is not None

    def foreground_window():
        """CGWindowNumber of the frontmost standard window of the active application."""
        try:
            front = NSWorkspace.sharedWorkspace().frontmostApplication()
            if not front:
                return 0
            pid = int(front.processIdentifier())
            for info in _window_list(on_screen_only=True):
                if info.get("kCGWindowOwnerPID") == pid and info.get("kCGWindowLayer", 0) == 0:
                    bounds = info.get("kCGWindowBounds") or {}
                    if bounds.get("Width", 0) > 60 and bounds.get("Height", 0) > 30:
                        return int(info.get("kCGWindowNumber") or 0)
        except Exception:
            pass
        return 0

    def window_pid(window_id):
        info = _window_info(window_id)
        return int(info.get("kCGWindowOwnerPID") or 0) if info else 0

    def window_title(window_id):
        info = _window_info(window_id)
        if not info:
            return ""
        return str(info.get("kCGWindowName") or info.get("kCGWindowOwnerName") or "")

    def set_foreground(window_id):
        pid = window_pid(window_id)
        if not pid:
            return
        try:
            for app in NSWorkspace.sharedWorkspace().runningApplications():
                if int(app.processIdentifier()) == pid:
                    app.activateWithOptions_(1 << 1)
                    return
        except Exception:
            pass

    def escape_pressed():
        try:
            return bool(Quartz.CGEventSourceKeyState(Quartz.kCGEventSourceStateCombinedSessionState, 53))
        except Exception:
            return False

    def options(hwnd, rows):
        return {}

    def stretch(hwnd):
        return 1.0

    class keep_focus:
        """Restore the previously frontmost window if a menu action stole focus."""

        def __init__(self, target, bring):
            self.target, self.bring, self.ms, self.back = target, bring, 0.0, True

        def __enter__(self):
            self.before = foreground_window()
            self.before_pid = window_pid(self.before) if self.before else 0
            self.start = time.perf_counter()
            return self

        def __exit__(self, *_):
            end = time.perf_counter() + .08
            while foreground_window() == self.before and time.perf_counter() < end:
                time.sleep(.005)
            if self.before and foreground_window() != self.before and is_window(self.before):
                for _ in range(3):
                    try:
                        self.bring(pid=self.before_pid, window_id=self.before)
                    except Exception:
                        set_foreground(self.before)
                    time.sleep(.02)
                    self.back = foreground_window() == self.before
                    if self.back:
                        break
                self.ms = 1000 * (time.perf_counter() - self.start)
            return False

    def launch(command):
        """Open a URL, folder, or macOS application bundle/path."""
        target = str(command).strip()
        if target.lower().startswith(("https://", "http://")):
            cmd = ["open", target]
        elif target.endswith(".app") or Path(target).exists():
            cmd = ["open", target]
        else:
            cmd = ["open", "-a", target]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            raise OSError(f"macOS could not open {target!r}: {(r.stderr or '').strip()[:120]}")

    def kind(window_id):
        """App owner name for this window on macOS."""
        info = _window_info(window_id)
        return str(info.get("kCGWindowOwnerName") or "") if info else ""

    def under_mouse(window_id):
        """Cursor position in screen coordinates if the cursor is over window_id."""
        try:
            screens = NSScreen.screens()
            if not screens:
                return None
            primary_h = float(screens[0].frame().size.height)
            loc = NSEvent.mouseLocation()
            x, y = float(loc.x), primary_h - float(loc.y)
            for info in _window_list(on_screen_only=True):
                if info.get("kCGWindowLayer", 0) != 0:
                    continue
                b = info.get("kCGWindowBounds") or {}
                bx, by, bw, bh = float(b.get("X", 0)), float(b.get("Y", 0)), float(b.get("Width", 0)), float(b.get("Height", 0))
                if bx <= x < bx + bw and by <= y < by + bh:
                    return (int(round(x)), int(round(y))) if info.get("kCGWindowNumber") == window_id else None
        except Exception:
            pass
        return None

    def ahead():
        try:
            os.nice(-5)
            return True
        except OSError:
            return False
