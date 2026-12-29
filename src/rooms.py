"""Where a mate of the crew works: on this desktop (here), on a second Windows desktop that nobody sees (hidden), or in another machine (cloud).

    with rooms.open("hidden", "crew-2") as room, room.enter():
        x = room.open("notepad.exe")            # its new window
        room.hands().call("get_window_state", pid=x["pid"], window_id=x["window_id"])

A second desktop has windows, a front window and keyboard messages of its own, so what happens there moves nothing of his. It is the same Windows
account with the same files, no sealed box: it keeps mates out of each other's way and out of his, not a bad program away from his things.
He has one clipboard, and it is the same one on every desktop: whoever copies or pastes in a hidden room needs its lease, just as here.
Real keys and a real mouse do not exist in there: Windows refuses them to a desktop that is not on the screen, so none can ever land in his window.
What Windows does not let run there (Store apps, a program that hands its work to the copy he has open) is refused before it starts, see fits().
"""
import contextlib
import ctypes as c
import io
import itertools
import msvcrt
import os
import queue
import re
import shutil
import subprocess
import tempfile
import threading
import time
from ctypes import wintypes as w
from pathlib import Path

import psutil

import chords
import deaf
import fresh
import hands
import native

k, u, g = c.WinDLL("kernel32", use_last_error=True), c.WinDLL("user32", use_last_error=True), c.WinDLL("gdi32")       # of its own: other parts give the same functions other types
P = c.c_void_p
EACH = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
for f, args, back in (
        (k.CreateJobObjectW, [P, w.LPCWSTR], w.HANDLE), (k.SetInformationJobObject, [w.HANDLE, c.c_int, P, w.DWORD], w.BOOL), (k.TerminateJobObject, [w.HANDLE, w.UINT], w.BOOL),
        (k.QueryInformationJobObject, [w.HANDLE, c.c_int, P, w.DWORD, P], w.BOOL), (k.CloseHandle, [w.HANDLE], w.BOOL), (k.IsProcessInJob, [w.HANDLE, w.HANDLE, P], w.BOOL),
        (k.InitializeProcThreadAttributeList, [P, w.DWORD, w.DWORD, P], w.BOOL), (k.UpdateProcThreadAttribute, [P, w.DWORD, c.c_size_t, P, c.c_size_t, P, P], w.BOOL),
        (k.DeleteProcThreadAttributeList, [P], None), (k.CreateProcessW, [w.LPCWSTR, w.LPWSTR, P, P, w.BOOL, w.DWORD, P, w.LPCWSTR, P, P], w.BOOL),
        (k.WaitForSingleObject, [w.HANDLE, w.DWORD], w.DWORD), (k.GetExitCodeProcess, [w.HANDLE, P], w.BOOL), (k.TerminateProcess, [w.HANDLE, w.UINT], w.BOOL),
        (k.OpenProcess, [w.DWORD, w.BOOL, w.DWORD], w.HANDLE), (k.SetHandleInformation, [w.HANDLE, w.DWORD, w.DWORD], w.BOOL),
        (u.CreateDesktopW, [w.LPCWSTR, P, P, w.DWORD, w.DWORD, P], w.HANDLE), (u.CloseDesktop, [w.HANDLE], w.BOOL), (u.SetThreadDesktop, [w.HANDLE], w.BOOL),
        (u.GetThreadDesktop, [w.DWORD], w.HANDLE), (u.EnumDesktopWindows, [w.HANDLE, EACH, w.LPARAM], w.BOOL), (u.GetWindowThreadProcessId, [w.HWND, P], w.DWORD),
        (u.IsWindowVisible, [w.HWND], w.BOOL), (u.GetWindowTextW, [w.HWND, w.LPWSTR, c.c_int], c.c_int), (u.GetWindowRect, [w.HWND, P], w.BOOL), (u.PrintWindow, [w.HWND, w.HDC, w.UINT], w.BOOL),
        (u.GetDC, [w.HWND], w.HDC), (u.ReleaseDC, [w.HWND, w.HDC], c.c_int), (u.GetWindow, [w.HWND, w.UINT], w.HWND), (u.IsIconic, [w.HWND], w.BOOL), (u.SetWindowPos, [w.HWND, w.HWND, c.c_int, c.c_int, c.c_int, c.c_int, w.UINT], w.BOOL),
        (g.CreateCompatibleDC, [w.HDC], w.HDC), (g.CreateCompatibleBitmap, [w.HDC, c.c_int, c.c_int], w.HBITMAP), (g.SelectObject, [w.HDC, w.HANDLE], w.HANDLE),
        (g.DeleteObject, [w.HANDLE], w.BOOL), (g.DeleteDC, [w.HDC], w.BOOL), (g.GetDIBits, [w.HDC, w.HBITMAP, w.UINT, w.UINT, P, P, w.UINT], c.c_int)):
    f.argtypes, f.restype = args, back

MOST = 8                                        # rooms at once. Each one costs a driver and the apps in it, see most()
GB = 1 << 30
OPENS = 25                                      # seconds for an app to show a window
REAL = "this program hears only a real keyboard, and there is none in a hidden room, so nothing was sent. It can be used on his own screen"
COUNT = itertools.count(1)
NOTHING = 0x08000000                            # CREATE_NO_WINDOW


class NoRoom(RuntimeError):
    """This kind of room cannot be had now. The words are for him."""


class Unfit(NoRoom):
    """This app cannot work in a hidden room, or would come up on his screen instead. Nothing was started: open it here."""


# ---- processes: on a desktop of our choice, and tied to the room from their first moment
class Startup(c.Structure):
    _fields_ = [("cb", w.DWORD), ("r1", w.LPWSTR), ("desktop", w.LPWSTR), ("title", w.LPWSTR)] + [(n, w.DWORD) for n in ("x", "y", "cx", "cy", "tx", "ty", "fill", "flags")] + \
               [("show", w.WORD), ("n2", w.WORD), ("r2", P), ("i", w.HANDLE), ("o", w.HANDLE), ("e", w.HANDLE), ("more", P)]


class Made(c.Structure):
    _fields_ = [("process", w.HANDLE), ("thread", w.HANDLE), ("pid", w.DWORD), ("tid", w.DWORD)]


class Limits(c.Structure):
    _fields_ = [("t1", w.LARGE_INTEGER), ("t2", w.LARGE_INTEGER), ("flags", w.DWORD), ("low", c.c_size_t), ("high", c.c_size_t), ("active", w.DWORD), ("affinity", c.c_size_t),
                ("priority", w.DWORD), ("scheduling", w.DWORD), ("io", c.c_uint64 * 6), ("memory", c.c_size_t), ("job_memory", c.c_size_t), ("peak", c.c_size_t), ("job_peak", c.c_size_t)]


class Job:
    """Everything that is started in it, and everything that starts, ends with it: at close(), and also when TerpPilot crashes, because Windows closes its handles then."""

    def __init__(self):
        # Nothing more may be forbidden here, the clipboard for one. Chrome, Firefox, Code and all that shows web pages lock up parts of themselves in a job of their own,
        # and Windows refuses that inside a job with such limits: Chrome then ends at once, and Firefox shows empty pages. An app that may not write to the clipboard also empties it when it copies.
        self.h, self.lock, limits = k.CreateJobObjectW(None, None), threading.Lock(), Limits(flags=0x2000)          # KILL_ON_JOB_CLOSE
        if not self.h or not k.SetInformationJobObject(self.h, 9, c.byref(limits), c.sizeof(limits)):
            raise c.WinError(c.get_last_error())

    def pids(self):
        with self.lock:
            if not self.h:
                return []
            many = (c.c_size_t * 1025)()        # two numbers of 32 bits, then the processes
            k.QueryInformationJobObject(self.h, 3, many, c.sizeof(many), None)
            return [int(x) for x in many[1:1 + (many[0] >> 32)]]

    def end(self, wait=2):
        """True when nothing of it runs any more."""
        with self.lock:
            if not self.h:
                return True
            k.TerminateJobObject(self.h, 1)
        until = time.perf_counter() + wait
        while (left := self.pids()) and time.perf_counter() < until:
            time.sleep(.005)
        with self.lock:
            k.CloseHandle(self.h)
            self.h = None
        return not left


class Started:
    """A program that was started, with as much of subprocess.Popen as hands.py uses."""

    def __init__(self, command, desktop=None, job=None, pipes=False, env=None, cwd=None, show=None):
        s, made, size, handles = Startup(cb=c.sizeof(Startup), desktop=desktop), Made(), c.c_size_t(), []
        self.stdin = self.stdout = self.returncode = None
        if show is not None:
            s.flags, s.show = 1, show
        if pipes:
            r, self_w = os.pipe()
            self_r, wr = os.pipe()
            nul = os.open(os.devnull, os.O_RDWR)
            s.i, s.o, s.e = handles = [msvcrt.get_osfhandle(x) for x in (r, wr, nul)]
            s.flags |= 0x100
            for h in handles:
                k.SetHandleInformation(h, 1, 1)
        extra = [(0x20002, (w.HANDLE * len(handles))(*handles))] * bool(handles) + [(0x2000D, (w.HANDLE * 1)(job.h))] * bool(job)      # only these handles go along; in the job before its first step
        k.InitializeProcThreadAttributeList(None, 2, 0, c.byref(size))
        s.more = c.cast(room := c.create_string_buffer(size.value), P)
        k.InitializeProcThreadAttributeList(room, len(extra), 0, c.byref(size)) if extra else None
        for what, value in extra:
            k.UpdateProcThreadAttribute(room, 0, what, value, c.sizeof(value), None, None)
        if not extra:
            s.more = None
        words = c.create_unicode_buffer(command if isinstance(command, str) else subprocess.list2cmdline(command))
        block = c.create_unicode_buffer("".join(f"{a}={b}\0" for a, b in sorted(env.items(), key=lambda x: x[0].upper())) + "\0") if env else None
        ok = k.CreateProcessW(None, words, None, None, bool(handles), 0x80000 | 0x400 | (NOTHING if pipes else 0x10), block, cwd, c.byref(s), c.byref(made))
        why = c.get_last_error()
        if extra:
            k.DeleteProcThreadAttributeList(room)
        if pipes:
            for x in (r, wr, nul):
                os.close(x)
            if not ok:
                os.close(self_w), os.close(self_r)
            else:
                self.stdin, self.stdout = os.fdopen(self_w, "wb"), os.fdopen(self_r, "rb")
        if not ok:
            raise c.WinError(why)
        k.CloseHandle(made.thread)
        self.h, self.pid = made.process, made.pid

    def poll(self):
        if self.returncode is None and k.WaitForSingleObject(self.h, 0) == 0:
            code = w.DWORD()
            k.GetExitCodeProcess(self.h, c.byref(code))
            self.returncode = code.value
        return self.returncode

    def wait(self, timeout=None):
        k.WaitForSingleObject(self.h, 0xFFFFFFFF if timeout is None else round(1000 * timeout))
        if self.poll() is None:
            raise subprocess.TimeoutExpired("", timeout)
        return self.returncode

    def kill(self):
        k.TerminateProcess(self.h, 1)

    def __del__(self):
        if getattr(self, "h", None):
            k.CloseHandle(self.h)
            self.h = None


# ---- which apps can work in a hidden room, and how each gets a copy of its own there
CHROMES = {"chrome.exe", "msedge.exe", "brave.exe", "chromium.exe", "vivaldi.exe", "opera.exe"}
ALONE = {**{exe: ['--user-data-dir={home}', "--no-first-run", "--no-default-browser-check", "--mute-audio", "--hide-crash-restore-bubble"] for exe in CHROMES},
         "firefox.exe": ["-no-remote", "-profile", "{home}"], "soffice.exe": ["-env:UserInstallation={uri}", "--norestore", "--nofirststartwizard"], "notepad++.exe": ["-multiInst", "-nosession"], "vlc.exe": ["--no-one-instance"],
         "excel.exe": ["/x"], "winword.exe": ["/w"]}         # what each needs, so that it does not hand its work to the copy he has open. Browsers and Electron: without his logins, see Room.open
ALONE.update({x: ALONE["soffice.exe"] for x in ("swriter.exe", "scalc.exe", "simpress.exe", "sdraw.exe", "smath.exe", "sbase.exe")})
SEVERAL = {"notepad.exe", "mspaint.exe", "wordpad.exe", "calc.exe", "win32calc.exe", "charmap.exe", "cmd.exe", "powershell.exe", "pwsh.exe", "write.exe", "regedit.exe", "mmc.exe", "python.exe", "pythonw.exe", "java.exe", "javaw.exe"}        # each start is a copy of its own


def browser():
    """The browser program that Windows opens links with, if it is one that can have a profile of its own. Otherwise one that is there."""
    import winreg
    with contextlib.suppress(OSError):
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice") as key:
            kind = winreg.QueryValueEx(key, "ProgId")[0]
        exe, _ = split(winreg.QueryValue(winreg.HKEY_CLASSES_ROOT, rf"{kind}\shell\open\command"))
        if os.path.basename(exe).casefold() in CHROMES | {"firefox.exe"}:
            return exe
    found = next((at for at in map(registered, ("chrome.exe", "msedge.exe", "brave.exe", "firefox.exe")) if at), None)
    if not found:
        raise NoRoom("there is no browser here that can open a window of its own")
    return found


def console(exe):
    """Is it a program for a text window? Windows 11 opens those in Terminal, on his screen, unless they are told where to go."""
    with contextlib.suppress(OSError), Path(exe).open("rb") as f:
        head = f.read(4096)
        at = int.from_bytes(head[60:64], "little")
        return head[at:at + 4] == b"PE\0\0" and head[at + 92:at + 94] == b"\3\0"
    return False


def welcome(name, home):
    """A new profile greets with a window that waits for an answer. This one has been greeted."""
    if ALONE.get(name) is ALONE["soffice.exe"]:
        (home / "user").mkdir()
        (home / "user/registrymodifications.xcu").write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema">'
            '<item oor:path="/org.openoffice.Setup/Product"><prop oor:name="ooSetupLastVersion" oor:op="fuse"><value>99.9</value></prop></item>'
            '<item oor:path="/org.openoffice.Office.Common/Misc"><prop oor:name="ShowTipOfTheDay" oor:op="fuse"><value>false</value></prop></item></oor:items>', "utf-8")
    elif name == "firefox.exe":
        (home / "user.js").write_text('user_pref("browser.aboutwelcome.enabled", false);\nuser_pref("browser.shell.checkDefaultBrowser", false);\nuser_pref("datareporting.policy.dataSubmissionPolicyBypassNotification", true);\n'
                                      'user_pref("media.volume_scale", "0.0");\nuser_pref("browser.sessionstore.resume_from_crash", false);\n', "utf-8")


def electron(exe):
    """Is it built like Code, Slack or Discord? Those take a folder of their own the way Chrome does."""
    at = Path(exe).parent
    return any((x / "resources").is_dir() and any((x / "resources" / n).exists() for n in ("app.asar", "app")) for x in (at, *(y for y in at.iterdir() if y.is_dir())))


def split(command):
    """(program with its full path, the rest) of a command as the Start menu has it."""
    command = command.strip()
    if command.startswith('"'):
        exe, _, rest = command[1:].partition('"')
    elif os.path.isabs(command):
        exe = native.program(command)
        if not exe:
            raise Unfit("that program is not on this PC any more")
        rest = command[len(exe):]
    else:
        exe, _, rest = command.partition(" ")
    if not os.path.isabs(exe):
        found = shutil.which(exe) or next((p for p in map(registered, (exe, exe + ".exe")) if p), None)
        if not found:
            raise NoRoom(f"there is no program called {exe} on this PC")
        exe = found
    return exe, rest.strip()


def registered(name):
    """Where a program says it is, for those that are not in the PATH: "chrome.exe"."""
    import winreg
    for root in winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE:
        with contextlib.suppress(OSError):
            at = winreg.QueryValue(root, rf"Software\Microsoft\Windows\CurrentVersion\App Paths\{name}").strip('"')
            if os.path.isfile(at):
                return at
    return None


def fits(command, home, running=None):
    """The command that starts this app as a copy of its own for a hidden room. Raises Unfit where Windows or the app would put it on his screen."""
    if re.match(r"(?i)(?:shell:|[a-z][a-z0-9+.-]+://)", command):
        raise Unfit("Windows opens this on your own screen, so it cannot run in a hidden room")
    exe, rest = split(command)
    name = os.path.basename(exe).casefold()
    if re.search(r"(?i)[\\/]WindowsApps[\\/]", exe) or name in ("explorer.exe", "wt.exe", "applicationframehost.exe"):
        raise Unfit(f"Windows opens {Path(exe).stem} on your own screen, so it cannot run in a hidden room")
    more = ALONE.get(name) or (["--user-data-dir={home}"] if electron(exe) else [])
    if not more and name not in SEVERAL:
        if running is None:
            running = {p.info["name"].casefold() for p in psutil.process_iter(["name"]) if p.info["name"]}
        if name in running:                     # it may be one that only runs once, and then his own copy would take this
            raise Unfit(f"{Path(exe).stem} is open already, and a second start could come up in your window")
    fill = dict(home=str(home), uri=Path(home).as_uri())
    before = ["conhost.exe"] if console(exe) else []
    return subprocess.list2cmdline([*before, exe, *(x.format(**fill) for x in more)]) + (" " + rest if rest else "")


# ---- the rooms
class Driver(hands.Hands):
    """A driver of its own for one room. It ends with the room, whatever happens to TerpPilot."""

    def __init__(self, room, session):
        self.room = room
        super().__init__(session)

    def spawn(self, argv, env=None, **_):
        return self.room.program(argv, env)

    def call(self, tool, **args):
        if tool == "bring_to_front" and self.room.kind == "hidden":          # Windows has no front there, but each program knows which of its windows is active
            t = time.perf_counter()
            ok = self.room.do(lambda: wake(args["window_id"]))
            return dict(ok=ok, text="" if ok else "that window is not there any more, or waits for a dialog", data={}, ms=round(1000 * (time.perf_counter() - t), 1), image=None)
        return super().call(tool, **args)


class Room:
    """This desktop, with a driver of its own. The apps that are opened here are his and stay."""
    kind = "here"

    def __init__(self, name):
        self.name, self.closed, self.lock = name, False, threading.RLock()
        self.drivers, self.apps, self.driver = Job(), Job(), None
        self.gone = threading.Event()           # set when also its folder and its desktop are away
        self.home = Path(tempfile.mkdtemp(prefix="terppilot-room-"))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    @contextlib.contextmanager
    def enter(self):
        """What a mate's thread does as long as it works here. Before its first window or COM call."""
        yield self

    def program(self, argv, env=None):
        return Started(argv, job=self.drivers, pipes=True, env=env)

    def hands(self):
        """The one driver of this room."""
        with self.lock:
            if self.closed:
                raise NoRoom("this room is closed")
            if self.driver is None:
                self.driver = Driver(self, self.name)
            return self.driver

    def bare(self):
        """The driver's own windows, which are no app's."""
        return self.driver.p.pid if self.driver and self.driver.p else 0

    def each(self, see):
        native.u.EnumWindows(native.PROC(see), 0)

    def windows(self):
        """Every window with a title, in front first: the same rows as the driver's list_windows, within a few milliseconds."""
        rows, title, bare = [], c.create_unicode_buffer(300), self.bare()

        def see(h, _):
            if u.IsWindowVisible(h) and u.GetWindowTextW(h, title, 300):
                pid = w.DWORD()
                u.GetWindowThreadProcessId(h, c.byref(pid))
                if pid.value == bare:
                    return True
                left, top, right, bottom, small, hidden = native.shape(h)
                rows.append(dict(window_id=h, pid=pid.value, title=title.value, app_name=hands.program(pid.value), minimized=small, is_on_screen=not small and not hidden,
                                 bounds=dict(x=left, y=top, width=right - left, height=bottom - top)))
            return True
        self.each(see)
        for n, row in enumerate(rows):
            row["z_index"] = len(rows) - n
        return rows

    def start(self, command):
        """Hand a program to Windows, as Desktop.opener does."""
        native.launch(command)

    def open(self, command, wait=OPENS, quit=lambda: False):
        """Starts an app and gives the row of its new window. A splash screen is not it."""
        return self.coming(lambda: self.start(command), lambda x: True, wait, quit)

    def browser(self, url="about:blank", his=False, wait=OPENS, quit=lambda: False):
        """A new browser window, never one that was there. His own browser program with an empty profile: no sign-ins of his, and nothing in common with another mate.
        his: a new window of the browser he uses, signed in as he is. That one can only be here."""
        if not re.match(r"(?i)(?:https?://|about:blank$)", url):
            raise NoRoom("that is not a web address")
        exe = browser()
        name = os.path.basename(exe).casefold()
        if his:
            return self.coming(lambda: self.own(f'"{exe}" ' + subprocess.list2cmdline(["-new-window" if name == "firefox.exe" else "--new-window", url])), lambda x: x["app_name"].casefold() == name, wait, quit)
        return self.coming(lambda: self.apart(f'"{exe}" ' + subprocess.list2cmdline([url])), lambda x: x["pid"] in self.apps.pids(), wait, quit)

    def own(self, command):
        Started(command, show=4)

    def apart(self, command, desktop=None):
        """Start it as a copy of its own that ends with the room."""
        with self.lock:
            if self.closed:
                raise NoRoom("this room is closed")
            home = self.home / f"app{next(COUNT)}"
            home.mkdir()
            line = fits(command, home)
            welcome(os.path.basename(split(command)[0]).casefold(), home)
            try:
                Started(line, desktop, self.apps, cwd=os.path.expanduser("~"), show=None if desktop else 4)          # 4: shown, but the keyboard stays where it is
            except OSError as e:
                if e.winerror == 740:
                    raise Unfit("this app wants administrator rights, and Windows asks for those on your own screen") from e
                raise NoRoom(f"Windows could not start {Path(split(command)[0]).stem}: {e.strerror}") from e

    def coming(self, start, ours, wait, quit):
        """The new window after this. Here it goes behind the one he is in, and he gets the keyboard back at once if it took that."""
        before, end, found, away = {x["window_id"] for x in self.windows()}, time.perf_counter() + wait, None, 0.0
        front = self.front()
        start()
        while time.perf_counter() < end and not self.closed and not quit():
            for x in [found] if found else self.windows():
                if found or x["window_id"] not in before and x["bounds"]["width"] > 60 and not x["minimized"] and x["title"] != "Program Manager" and ours(x) and not native.passing(x["window_id"], x["title"]):
                    if not front:
                        return x
                    if not found:
                        found, end = x, min(end, time.perf_counter() + 1.5)         # it may still come forward a moment after it is there
                        u.SetWindowPos(x["window_id"], front, 0, 0, 0, 0, 0x13)
                    away += self.back(front, x)
            time.sleep(.005 if found else .02)
        if not found:
            raise NoRoom("it was started, but no window came up")
        return dict(next((x for x in self.windows() if x["window_id"] == found["window_id"]), found), away_ms=round(1000 * away))

    def front(self):
        return native.u.GetForegroundWindow()

    def back(self, front, x):
        """Seconds that he was without the keyboard. Only taken back from the window we opened: where he went himself he stays."""
        now = native.u.GetForegroundWindow()
        if now == front or not now or now != x["window_id"] or not native.u.IsWindow(front):
            return 0
        t, pid = time.perf_counter(), w.DWORD()
        u.GetWindowThreadProcessId(front, c.byref(pid))
        self.hands().call("bring_to_front", pid=pid.value, window_id=front)
        u.SetWindowPos(x["window_id"], front, 0, 0, 0, 0, 0x13)
        return time.perf_counter() - t

    def do(self, work):
        """Something short that asks about windows, where they are."""
        return work()

    def picture(self, window_id=None):
        """This window as PNG bytes, or nothing. Without one: the room as he would see it, its windows one over the other. Also what others cover."""
        return self.do(lambda: paint(window_id) if window_id else together(self.windows()))

    def close(self):
        """Ends the driver and all that belongs to this room. Can be called twice, and from any thread. True when nothing of it is left."""
        with self.lock:
            if self.closed:
                return True
            self.closed = True
        if self.driver:
            self.driver.closed = True           # then nothing starts it again
        good = [job.end() for job in (self.drivers, self.apps)]
        threading.Thread(target=self.over, daemon=True, name="room closes").start()
        return all(good)

    def over(self):
        """What has time: Windows lets go of the files of an ended program a moment later."""
        for _ in range(100):
            shutil.rmtree(self.home, ignore_errors=True)
            if not self.home.exists():
                break
            time.sleep(.1)
        self.gone.set()


class Hidden(Room):
    """A second desktop of the same sign-in. All that was started in it ends with it."""
    kind = "hidden"

    def __init__(self, name):
        super().__init__(name)
        self.desk = f"TerpPilot-{name}-{os.getpid()}-{next(COUNT)}"
        self.h = u.CreateDesktopW(self.desk, None, None, 0, 0x10000000, None)
        if not self.h:
            why = c.get_last_error()
            super().close()
            raise NoRoom(f"Windows gave no second desktop (error {why})")
        self.calls, INSIDE[self.h] = queue.SimpleQueue(), self
        self.worker = threading.Thread(target=self.work, daemon=True, name=f"room {name}")
        self.worker.start()

    # ---- windows can only be drawn and asked by a thread that is on their desktop
    def work(self):
        u.SetThreadDesktop(self.h)
        while call := self.calls.get():
            work, done, out = call
            try:
                out.append((work(), None))
            except Exception as e:
                out.append((None, e))
            done.set()

    def do(self, work, wait=10):
        if threading.current_thread() is self.worker:
            return work()
        if self.closed:
            raise NoRoom("this room is closed")
        done, out = threading.Event(), []
        self.calls.put((work, done, out))
        if not done.wait(wait):
            raise NoRoom("the hidden room does not answer")
        value, e = out[0]
        if e:
            raise e
        return value

    @contextlib.contextmanager
    def enter(self):
        was = native.desk()
        if not u.SetThreadDesktop(self.h):
            raise NoRoom("this thread has a window already, so it cannot go into the hidden room")
        try:
            yield self
        finally:
            u.SetThreadDesktop(was)

    def program(self, argv, env=None):
        return Started(argv, "WinSta0\\" + self.desk, self.drivers, True, env)

    def each(self, see):
        if not self.closed:
            u.EnumDesktopWindows(self.h, EACH(see), 0)

    def front(self):
        return None                             # nothing of his is in here

    def own(self, command):
        raise Unfit("your own signed-in browser cannot be in a hidden room")

    def apart(self, command, desktop=None):
        super().apart(command, "WinSta0\\" + self.desk)

    def start(self, command):
        self.apart(command)

    def left(self):
        """Processes that are still on this desktop."""
        found = set(self.apps.pids() + self.drivers.pids())

        def see(h, _):
            pid = w.DWORD()
            u.GetWindowThreadProcessId(h, c.byref(pid))
            found.add(pid.value)
            return True
        self.each(see)
        return found - {os.getpid()}

    def over(self):
        fresh.changes.forget(self.h)
        self.calls.put(None)
        # Windows gives a desktop back only when no thread of ours is on it any more, and a mate that was stopped can take a moment to come out
        for wait in itertools.chain([.01] * 100, itertools.repeat(.25)):
            if u.CloseDesktop(self.h):
                break
            time.sleep(wait)
        INSIDE.pop(self.h, None)
        super().over()


INSIDE = {}                                     # the hidden rooms that are open, by their desktop


def inside():
    """The hidden room that this thread works in, or nothing."""
    return INSIDE.get(native.desk())


def wake(hwnd):
    """Make it the active window of its program, with the cursor in it, as a click on its title would. On the desktop of the calling thread."""
    if not native.u.IsWindowEnabled(hwnd):
        return False
    me, them = k.GetCurrentThreadId(), u.GetWindowThreadProcessId(hwnd, None)
    if not them or not native.u.AttachThreadInput(me, them, True):
        return False
    try:
        if native.u.IsIconic(w.HWND(hwnd)):
            native.u.ShowWindowAsync(w.HWND(hwnd), 9)
        u.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x13)
        native.u.SetActiveWindow(w.HWND(hwnd))
        if not chords.focus(hwnd):
            native.u.SetFocus(w.HWND(hwnd))
        return True
    finally:
        native.u.AttachThreadInput(me, them, False)


def front(me, window, tool, args):
    """What deaf.front does with real keys on his screen, for a program that listens only while it is in front. In here it can be, and stays so, without anybody noticing."""
    hwnd = window.at["window_id"]
    if deaf.itself(hwnd) or tool in ("fill", "whole"):          # it has shown that it wants a real keyboard and mouse
        return dict(ok=False, text=REAL, back=None, ms=0)

    def go():
        me.check()
        if not wake(hwnd):
            raise ValueError("a dialog of this program is open and has to be answered first")
        if tool == "click":
            left, top = deaf.corner(hwnd)
            deaf.click(hwnd, left + round(args["x"]), top + round(args["y"]))
        elif tool == "type_text":
            deaf.text(hwnd, args["text"], me.check)
        else:
            keys = chords.read(args.get("key") or "+".join(args["keys"]))
            if not keys:
                raise ValueError("that key is not supported, so nothing was sent")
            deaf.strike(hwnd, *chords.number(*keys, hwnd))
        chords.settled(hwnd)
    return dict(me.knob(go), back=None)


def paint(window_id):
    """One window, drawn by itself, also when it is covered or on a desktop that nobody sees."""
    image = shot(window_id)
    if image is None:
        return None
    out = io.BytesIO()
    image.save(out, "PNG", compress_level=1)
    return out.getvalue()


def shot(window_id):
    from PIL import Image
    r = w.RECT()
    if not u.GetWindowRect(window_id, c.byref(r)) or u.IsIconic(window_id):
        return None
    box = w.RECT()                              # without the edge that Windows keeps for the shadow: it would be a black frame
    if c.windll.dwmapi.DwmGetWindowAttribute(w.HWND(window_id), 9, c.byref(box), c.sizeof(box)) or box.right <= box.left:
        box = r
    wide, high = r.right - r.left, r.bottom - r.top
    if not 0 < wide <= 16000 or not 0 < high <= 16000:
        return None
    screen = u.GetDC(None)
    dc, bits = g.CreateCompatibleDC(screen), g.CreateCompatibleBitmap(screen, wide, high)
    old = g.SelectObject(dc, bits)
    try:
        if not u.PrintWindow(window_id, dc, 2):         # 2: also what the graphics card draws
            return None
        g.SelectObject(dc, old)
        head, data = (c.c_uint32 * 10)(40, wide, 0x100000000 - high, 1 | 32 << 16), c.create_string_buffer(4 * wide * high)
        g.GetDIBits(dc, bits, 0, high, data, head, 0)
        image = Image.frombuffer("RGB", (wide, high), data, "raw", "BGRX", 0, 1)
        return image.crop((max(0, box.left - r.left), max(0, box.top - r.top), min(wide, box.right - r.left), min(high, box.bottom - r.top)))
    finally:
        g.SelectObject(dc, old)
        g.DeleteObject(bits)
        g.DeleteDC(dc)
        u.ReleaseDC(None, screen)


def together(rows):
    from PIL import Image
    page = Image.new("RGB", (u.GetSystemMetrics(0), u.GetSystemMetrics(1)), (32, 34, 40))
    for x in reversed([x for x in rows if x["is_on_screen"]]):
        if image := shot(x["window_id"]):
            edge = max(0, (x["bounds"]["width"] - image.width) // 2)
            page.paste(image, (x["bounds"]["x"] + edge, x["bounds"]["y"]))
    out = io.BytesIO()
    page.save(out, "PNG", compress_level=1)
    return out.getvalue()


def open(kind="here", name="crew-1", yes=None):
    """A room for one mate. Raises NoRoom, in words for him, when it cannot be had: then work here."""
    if kind == "here":
        return Room(name)
    if kind == "hidden":
        return Hidden(name)
    raise NoRoom(f"there is no room called {kind}")
