"""What Windows knows about ports, open files and programs. Everything that touches the PC is in here, so the test can put a pretend one in its place."""
import ctypes as c
import os
import re
import winreg
from ctypes import wintypes as w

import psutil

k, u = c.WinDLL("kernel32", use_last_error=True), c.WinDLL("user32", use_last_error=True)
k.CreateFileW.argtypes, k.CreateFileW.restype = [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p, w.DWORD, w.DWORD, w.HANDLE], c.c_void_p
k.CloseHandle.argtypes = [w.HANDLE]
k.ProcessIdToSessionId.argtypes = [w.DWORD, c.POINTER(w.DWORD)]
EACH = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
u.EnumWindows.argtypes = [EACH, w.LPARAM]
u.GetWindow.argtypes, u.GetWindow.restype = [w.HWND, w.UINT], w.HWND
u.IsWindowVisible.argtypes = [w.HWND]
u.GetWindowThreadProcessId.argtypes = [w.HWND, c.POINTER(w.DWORD)]
u.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, c.c_int]
u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
MORE, SERVICE, CRITICAL = 234, 3, 1000          # Restart Manager: there are more than fit; and two kinds of program
RUNS = re.compile(r"(?i)(?:.*[\\/])?([\w.-]{1,60}\.(?:js|mjs|cjs|ts|py|jar|rb|php))")          # only a script's name is taken from a command line: the rest can hold a password


class One(c.Structure):                         # RM_PROCESS_INFO
    _fields_ = [("pid", c.c_uint32), ("began", c.c_uint32 * 2), ("app", w.WCHAR * 256), ("service", w.WCHAR * 64), ("kind", c.c_int32), ("status", c.c_uint32), ("session", c.c_uint32), ("restartable", c.c_int32)]


class PC:
    def __init__(self):
        self.rm = c.WinDLL("rstrtmgr")
        self.rm.RmStartSession.argtypes = [c.POINTER(w.DWORD), w.DWORD, w.LPWSTR]
        self.rm.RmRegisterResources.argtypes = [w.DWORD, w.UINT, c.POINTER(w.LPCWSTR), w.UINT, c.c_void_p, w.UINT, c.c_void_p]
        self.rm.RmGetList.argtypes = [w.DWORD, c.POINTER(w.UINT), c.POINTER(w.UINT), c.POINTER(One), c.POINTER(w.DWORD)]
        self.rm.RmEndSession.argtypes = [w.DWORD]

    @staticmethod
    def on_port(port):
        """The processes that listen there: {pid}. 0 is one that Windows does not name."""
        try:
            return {x.pid or 0 for x in psutil.net_connections("inet") if x.laddr and x.laddr.port == port and x.status in (psutil.CONN_LISTEN, psutil.CONN_NONE)}       # NONE: UDP has no state
        except (psutil.Error, OSError):
            raise RuntimeError("Windows did not say which ports are in use")

    def on_file(self, path):
        """The processes that have it open: {pid: is it a part of Windows or a service}. Windows' Restart Manager knows, which installers ask as well. It is only asked here, never told to close something."""
        handle, key = w.DWORD(), c.create_unicode_buffer(33)
        if self.rm.RmStartSession(c.byref(handle), 0, key):
            raise RuntimeError("Windows did not say who has the file open")
        try:
            code, room = self.rm.RmRegisterResources(handle, 1, (w.LPCWSTR * 1)(path), 0, None, 0, None), 8
            for _ in range(5):                  # others can open it between two questions
                if code:
                    break
                need, have, rows, why = w.UINT(), w.UINT(room), (One * room)(), w.DWORD()
                code = self.rm.RmGetList(handle, c.byref(need), c.byref(have), rows, c.byref(why))
                if not code:
                    return {x.pid: x.kind in (SERVICE, CRITICAL) for x in rows[:have.value]}
                if code == MORE:
                    code, room = 0, need.value + 8
            raise RuntimeError("Windows did not say who has the file open")
        finally:
            self.rm.RmEndSession(handle)

    @staticmethod
    def deletable(path):
        """Opens it with the right to delete it, and deletes nothing. 0: that works, 32: somebody has it open, 5: not allowed, 2 or 3: it is not there."""
        h = k.CreateFileW(path, 0x10000, 7, None, 3, 0, None)
        if h in (None, c.c_void_p(-1).value):
            return c.get_last_error()
        k.CloseHandle(h)
        return 0

    @staticmethod
    def who(pid):
        """(its file, when it began, the script it runs), or None when it is gone. No file: Windows does not tell."""
        try:
            p = psutil.Process(pid)
            began = p.create_time()
        except psutil.NoSuchProcess:
            return None
        except (psutil.Error, OSError):
            return "", 0, ""
        try:
            exe = p.exe() or ""
        except (psutil.Error, OSError):
            return "", began, ""
        try:
            script = next((m[1] for x in p.cmdline()[1:] if (m := RUNS.fullmatch(x))), "")
        except (psutil.Error, OSError):
            script = ""
        return exe, began, script

    @staticmethod
    def service(pid):
        """Does it run where Windows has its services, away from the user's own programs? Also when Windows does not tell."""
        n = w.DWORD()
        return not k.ProcessIdToSessionId(pid, c.byref(n)) or n.value == 0

    @staticmethod
    def ours():
        """TerpPilot, what started it, and all it started."""
        me = psutil.Process(os.getpid())
        return {me.pid, *(p.pid for p in me.parents()), *(p.pid for p in me.children(recursive=True))}

    @staticmethod
    def windows(pid):
        """[(window, title)] of a process: those the user sees, without the dialogs that belong to them."""
        out = []

        def see(h, _):
            n, title = w.DWORD(), c.create_unicode_buffer(300)
            u.GetWindowThreadProcessId(h, c.byref(n))
            if n.value == pid and u.IsWindowVisible(h) and not u.GetWindow(h, 4):
                u.GetWindowTextW(h, title, 300)
                out.append((h, title.value))
            return True
        u.EnumWindows(EACH(see), 0)
        return out

    @staticmethod
    def close(h):
        """What the X at its corner does. The program can still ask about unsaved work."""
        return bool(u.PostMessageW(h, 0x10, 0, 0))

    @staticmethod
    def end(pid, began):
        """By force. Not another program that has its number by now."""
        try:
            p = psutil.Process(pid)
            if p.create_time() == began:
                p.kill()
        except psutil.NoSuchProcess:
            pass
        except (psutil.Error, OSError):
            raise RuntimeError("Windows does not let me end it. It may run as administrator")

    @staticmethod
    def places():
        """Desktop, Documents and Downloads, wherever they were moved to."""
        out = []
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            for name in ("Desktop", "Personal", "{374DE290-123F-4565-9164-39C4925E467B}"):
                try:
                    out.append(os.path.expandvars(winreg.QueryValueEx(key, name)[0]))
                except OSError:
                    pass
        return out or [os.path.join(os.path.expanduser("~"), x) for x in ("Desktop", "Documents", "Downloads")]
