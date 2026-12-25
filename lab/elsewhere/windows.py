"""What stands in for Windows. lab/elsewhere.py says how it is used.

The PC it plays has nobody at it, no screen and no window open. What Windows would say of such a PC is said, with the value it documents for that: no window is in front, no key is down,
that window does not exist. Everything else raises NeedsWindows, and is written down as well, because a program that catches every mistake would go on as if nothing was: a test that came by such a place has not passed.
"""
import collections, ctypes as c, functools, importlib.abc, importlib.machinery, json, os, re, shutil, signal, subprocess, sys, threading, time, types, zlib
import asyncio, getpass, mimetypes          # noqa: F401, E401  they look which PC they are on when they are loaded, and that has to be before the modules below are there
from pathlib import Path

HERE = Path(__file__).resolve().parent
if os.name == "nt": raise ImportError("this is Windows: nothing has to stand in for it")


class NeedsWindows(Exception):
    """Not an OSError: what catches those is there for the things that really go wrong on a PC."""


def where():
    """The line of the project that asked: file:line."""
    f = sys._getframe(2)
    while f and (f.f_code.co_filename.startswith((str(HERE), "<")) or "/lib/python3" in f.f_code.co_filename): f = f.f_back
    return f"{Path(f.f_code.co_filename).name}:{f.f_lineno}" if f else ""


def note(kind, what):
    """For lab/elsewhere.py, which counts. One write to the end of a file, so two programs do not mix their lines."""
    at = os.environ.get("ELSEWHERE_SAID") or LOG
    row = (kind, what, where())
    if at and row not in SEEN:
        SEEN.add(row)
        f = os.open(at, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600); os.write(f, (json.dumps(row) + "\n").encode()); os.close(f)


LOG, SEEN = os.environ.get("ELSEWHERE_SAID", ""), set()


def needs(what):
    note("needs", what); return NeedsWindows(f"needs Windows: {what}")


# ---- ctypes: the types as Windows has them, and its libraries ----------------------------------------------
c.c_long, c.c_ulong = c.c_int, c.c_uint          # four bytes there, eight here: every structure would have the wrong size
import ctypes.wintypes as w          # noqa: E402  after the two above, which it is made of

LAST = threading.local()          # each thread's last error


def number(x):
    """What a function is given, as a number."""
    x = getattr(x, "value", x)
    return x if isinstance(x, int) else 0 if x is None else c.cast(x, c.c_void_p).value or 0


def thing(x):
    """What a pointer points at: byref(x), pointer(x), or the array itself."""
    if hasattr(x, "_obj"): return x._obj
    return x.contents if hasattr(x, "contents") else x


def fails(value=0, error=0):
    def f(*a): LAST.error = error; return value
    return f


def window(value=0, but=()):
    """A question about a window, or an order to one. No window is open, so there is none with this number, and Windows says so. but: numbers that mean something else to this one, as all windows do."""
    def f(*a):
        if not a or number(a[0]) in but: return None
        LAST.error = 1400; return value
    return f


def nothing(*a):
    """Windows would call this back for every window there is."""
    return 1


def tick(*a): return int(time.monotonic() * 1000)


HANDLES, COUNT = {}, iter(range(0x100, 1 << 30, 4))          # what this program holds: number -> what it is


def hold(x): n = next(COUNT); HANDLES[n] = x; return n


def held(x, kind):
    """What is behind a handle. One of another kind is not known here, and one that is closed is no good to Windows either."""
    x = HANDLES.get(number(x)); return x if isinstance(x, kind) else None


def let_go(h):
    if number(h) in HANDLES: del HANDLES[number(h)]; return 1
    return fails(0, 6)()


def process(access, inherit, pid):
    """A program that runs, as it runs here."""
    import psutil
    try: return hold(psutil.Process(number(pid)))
    except (psutil.NoSuchProcess, ValueError): return fails(0, 87)()


def image(h, flags, out, size):
    import psutil
    p = held(h, psutil.Process)
    if not p: return None
    try: at = p.exe()
    except psutil.Error: return fails(0, 5)()
    return text(at, out, thing(size)) and 1


def text(s, out, size):
    """Writes it where Windows is asked to, when there is room."""
    if len(s) >= size.value: return fails(0, 122)()
    b = c.create_unicode_buffer(s); c.memmove(out, b, c.sizeof(b)); size.value = len(s); return len(s)


class Token(collections.namedtuple("Token", "pid")): pass


def token(h, access, out):
    import psutil
    if number(h) == 0xFFFFFFFFFFFFFFFF or not held(h, psutil.Process): return None
    thing(out).value = hold(Token(held(h, psutil.Process).pid)); return 1


SID = (c.c_uint32 * 3)(0x101, 0x10000000, 8192)          # S-1-16-8192: somebody's ordinary program, and no administrator's


def about(h, what, out, size, need):
    """Only what rights a program has."""
    if number(what) != 25 or not held(h, Token): return None
    c.cast(out, c.POINTER(c.c_void_p))[0] = c.addressof(SID); return 1


def part(sid, n): return c.cast(c.addressof(SID) + 8 + 4 * number(n), c.POINTER(w.DWORD)) if number(sid) == c.addressof(SID) and number(n) == 0 else None
def parts(sid): return c.cast(c.addressof(SID) + 1, c.POINTER(c.c_ubyte)) if number(sid) == c.addressof(SID) else None
def wait(h, ms):
    """For an event of this program's own, or for a program to end."""
    import psutil
    x, ms = HANDLES.get(number(h)), number(ms) & 0xFFFFFFFF; ms = None if ms == 0xFFFFFFFF else ms / 1000
    if isinstance(x, Event): return 0 if x.wait(ms) else 0x102
    if not isinstance(x, psutil.Process): return None
    try: x.wait(ms); return 0
    except psutil.TimeoutExpired: return 0x102


class Event:
    """One that stays set until it is reset, or that lets one through."""
    def __init__(self, stays, on): self.stays, self.on, self.room = stays, on, threading.Condition()
    def set(self, on=True):
        with self.room: self.on = on; self.room.notify_all()
        return 1
    def wait(self, seconds):
        with self.room:
            got = self.room.wait_for(lambda: self.on, seconds)
            if got and not self.stays: self.on = False
            return got


def event(rights, stays, on, name): return None if name else hold(Event(bool(number(stays)), bool(number(on))))
def clip(name): return 0xC000 + zlib.crc32(str(getattr(name, "value", name)).lower().encode()) % 0x3FFF          # the same number for the same name, in every program


def long_name(at, out, size):
    """There are no short names (PROGRA~1) here, so a path is as long as it gets."""
    at = getattr(at, "value", at)
    if not os.path.exists(at): return fails(0, 2)()
    return len(at) if not number(size) else text(at, out, w.DWORD(number(size)))


# What is known: function: what it gives. None from one of them means: not this case, so it needs Windows.
KNOWN = {
    "user32": {**dict.fromkeys("GetForegroundWindow GetFocus GetActiveWindow GetCapture GetClipboardOwner GetAsyncKeyState GetKeyState FindWindowW FindWindowExW GetLastActivePopup".split(), fails()),
               **dict.fromkeys("IsWindow IsWindowVisible IsIconic IsZoomed IsHungAppWindow IsWindowEnabled IsWindowUnicode GetWindowRect GetClientRect GetClassNameW GetWindowTextW GetWindowTextLengthW GetWindowThreadProcessId GetAncestor GetParent GetWindow "
                               "GetWindowLongW GetWindowLongPtrW GetWindowPlacement GetDpiForWindow GetPropW GetDlgItem GetMenu GetWindowDisplayAffinity GetLayeredWindowAttributes HungWindowFromGhostWindow GhostWindowFromHungWindow "
                               "SetForegroundWindow ShowWindow ShowWindowAsync SetWindowPos MoveWindow DestroyWindow BringWindowToTop SetWindowTextW FlashWindow".split(), window()),
               **dict.fromkeys("PostMessageW SendMessageTimeoutW ScreenToClient ClientToScreen".split(), window(0, (0, 0xFFFF, 0xFFFFFFFFFFFFFFFF))),
               "EnumWindows": nothing, "EnumChildWindows": nothing, "GetGUIThreadInfo": fails(0, 87), "GetSystemMetrics": fails(), "GetCursorPos": fails(0, 5), "GetPhysicalCursorPos": fails(0, 5), "GetLastInputInfo": fails(0, 5), "OpenClipboard": fails(0, 5),
               "SetProcessDpiAwarenessContext": fails(0, 5), "SetProcessDPIAware": fails(), "RegisterClipboardFormatW": clip},
    "advapi32": {"OpenProcessToken": token, "GetTokenInformation": about, "GetSidSubAuthority": part, "GetSidSubAuthorityCount": parts}, "shell32": {"IsUserAnAdmin": fails()},
    "kernel32": {"GetTickCount": lambda *a: tick() & 0xFFFFFFFF, "GetTickCount64": tick, "GetCurrentThreadId": lambda *a: threading.get_native_id(), "GetCurrentProcessId": lambda *a: os.getpid(), "GetLastError": lambda *a: getattr(LAST, "error", 0),
                 "SetLastError": lambda n: setattr(LAST, "error", number(n)) or 0, "Sleep": lambda ms: time.sleep(number(ms) / 1000) or 0, "OpenProcess": process, "CloseHandle": let_go, "GetLongPathNameW": long_name, "QueryFullProcessImageNameW": image, "WaitForSingleObject": wait, "CreateEventW": event,
                 "SetEvent": lambda h: held(h, Event) and held(h, Event).set(), "ResetEvent": lambda h: held(h, Event) and held(h, Event).set(False)},
    "dwmapi": {"DwmGetWindowAttribute": window(-2147024890)}, "shcore": {"SetProcessDpiAwareness": fails(-2147024891)}, "ole32": {"CoInitialize": fails(), "CoInitializeEx": fails(), "CoUninitialize": fails()},
}
PLAIN = {"GetTickCount", "GetTickCount64", "GetCurrentThreadId", "GetCurrentProcessId", "GetLastError", "SetLastError", "Sleep", "OpenProcess", "CloseHandle", "QueryFullProcessImageNameW", "WaitForSingleObject", "CreateEventW", "SetEvent", "ResetEvent", "OpenProcessToken", "GetTokenInformation", "GetSidSubAuthority", "GetSidSubAuthorityCount", "RegisterClipboardFormatW"}          # the same everywhere: not worth a line
SYSTEM = set("user32 kernel32 gdi32 dwmapi shell32 advapi32 ole32 oleaut32 oleacc shcore shlwapi version wintrust crypt32 comdlg32 comctl32 iphlpapi userenv wtsapi32 psapi ntdll msftedit winmm uxtheme bcrypt winhttp powrprof propsys".split())


class Function:
    """One function of one of Windows' libraries. Its types can be set, as with a real one."""
    def __init__(self, library, name): self._library, self.__name__, self.argtypes, self.restype, self.errcheck = library, name, None, library._kind, None
    def __repr__(self): return f"<{self._library._name}.{self.__name__}, which needs Windows>"

    def __call__(self, *a):
        full = f"{self._library._name}.{self.__name__}"
        if self.argtypes is not None:
            if len(a) < len(self.argtypes): raise TypeError(f"this function takes at least {len(self.argtypes)} arguments ({len(a)} given)")
            for n, (t, x) in enumerate(zip(self.argtypes, a), 1):
                try: t.from_param(x)
                except (TypeError, ValueError) as e: raise c.ArgumentError(f"argument {n}: {type(e).__name__}: {e}") from None
        known = KNOWN.get(self._library._name, {}).get(self.__name__); out = known(*a) if known else None
        if out is None: raise needs(full)
        if self.__name__ not in PLAIN: note("told", full)
        r = self.restype
        if r is None: return None
        if r is HRESULT:
            if out < 0: raise c.WinError(out)
            return out
        if isinstance(out, c._Pointer): return out
        out = r(out).value if isinstance(r, type) and issubclass(r, c._SimpleCData) else r(out)
        return self.errcheck(out, self, a) if self.errcheck else out


class HRESULT(c.c_int): _type_ = "i"


class Library:
    _kind = c.c_int

    def __init__(self, name, *a, **k):
        name = re.sub(r"\.(dll|drv)$", "", re.split(r"[\\/]", str(name))[-1].lower())
        if name not in SYSTEM: raise needs(f"the library {name}.dll")
        self._name, self._handle = name, 0

    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        f = Function(self, name); setattr(self, name, f); return f
    __getitem__ = __getattr__


class OleLibrary(Library): _kind = HRESULT


class Loader:
    def __init__(self, kind): self._kind = kind
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        x = self._kind(name); setattr(self, name, x); return x
    LoadLibrary = lambda self, name: self._kind(name)


class COMError(Exception):
    def __init__(self, hresult=0, text=None, details=None): super().__init__(hresult, text, details); self.hresult, self.text, self.details = hresult, text, details


MESSAGES = {0: "The operation completed successfully.", 2: "The system cannot find the file specified.", 5: "Access is denied.", 6: "The handle is invalid.", 1400: "Invalid window handle."}


def said(code=None): code = getattr(LAST, "error", 0) if code is None else code; return MESSAGES.get(code, f"Windows error {code}")


def oserror(code=None, descr=None):
    code = getattr(LAST, "error", 0) if code is None else code; e = OSError({2: 2, 3: 2, 5: 13, 32: 13, 33: 13, 183: 17}.get(code, 22), descr or said(code)); e.winerror = code; return e


def last(code=None):
    was = getattr(LAST, "error", 0)
    if code is not None: LAST.error = code
    return was


import _ctypes          # noqa: E402
c.WinDLL, c.OleDLL, c.windll, c.oledll = Library, OleLibrary, Loader(Library), Loader(OleLibrary)
c.HRESULT, c.WinError, c.FormatError, c.GetLastError, c.get_last_error, c.set_last_error = HRESULT, oserror, said, last, last, last
c.COMError = _ctypes.COMError = COMError


@functools.cache
def WINFUNCTYPE(back, *takes, use_last_error=False, use_errno=False):
    """The kind of a function: for one of ours that Windows would call, and KIND(("Name", library)) for one of its own."""
    class Kind(c.CFUNCTYPE(back, *takes)):
        _flags_, _restype_, _argtypes_ = 1, back, takes

        def __new__(cls, *a):
            if not a or not isinstance(a[0], tuple): return super().__new__(cls, *a)
            f = Function(a[0][1], a[0][0]); f.restype, f.argtypes = back, takes; return f
    return Kind


c.WINFUNCTYPE = WINFUNCTYPE


# ---- the parts of Python that only Windows has -------------------------------------------------------------
def only(what):
    def f(*a, **k): raise needs(what)
    f.__name__ = what.split(".")[-1]; return f


os.startfile, os.add_dll_directory = only("os.startfile"), only("os.add_dll_directory")
sys.getwindowsversion = only("sys.getwindowsversion")
os.O_BINARY = os.O_NOINHERIT = 0
signal.CTRL_C_EVENT, signal.CTRL_BREAK_EVENT, signal.SIGBREAK = 0, 1, 21
HOME = Path(os.environ.get("ELSEWHERE_HOME") or os.environ.get("TEMP") or "/tmp")
for name, at in dict(USERPROFILE="", APPDATA="AppData/Roaming", LOCALAPPDATA="AppData/Local", ProgramData="ProgramData", ProgramFiles="Program Files", SystemRoot="Windows", windir="Windows", PUBLIC="Public").items(): os.environ.setdefault(name, str(HOME / at))
os.environ.setdefault("ProgramFiles(x86)", str(HOME / "Program Files (x86)")); os.environ.setdefault("SystemDrive", "C:"); os.environ.setdefault("USERNAME", "somebody"); os.environ.setdefault("COMPUTERNAME", "ELSEWHERE"); os.environ.setdefault("PATHEXT", ".COM;.EXE;.BAT;.CMD")


class STARTUPINFO:
    def __init__(self, *, dwFlags=0, hStdInput=None, hStdOutput=None, hStdError=None, wShowWindow=0, lpAttributeList=None): self.dwFlags, self.hStdInput, self.hStdOutput, self.hStdError, self.wShowWindow, self.lpAttributeList = dwFlags, hStdInput, hStdOutput, hStdError, wShowWindow, lpAttributeList or {}


subprocess.STARTUPINFO = STARTUPINFO
for name, n in dict(CREATE_NEW_CONSOLE=0x10, CREATE_NEW_PROCESS_GROUP=0x200, CREATE_NO_WINDOW=0x08000000, DETACHED_PROCESS=8, CREATE_BREAKAWAY_FROM_JOB=0x01000000, STARTF_USESHOWWINDOW=1, STARTF_USESTDHANDLES=0x100, SW_HIDE=0,
                    BELOW_NORMAL_PRIORITY_CLASS=0x4000, IDLE_PRIORITY_CLASS=0x40, ABOVE_NORMAL_PRIORITY_CLASS=0x8000, HIGH_PRIORITY_CLASS=0x80, NORMAL_PRIORITY_CLASS=0x20).items(): setattr(subprocess, name, n)
SUSPENDED = 4 | 0x00080000 | 3          # not started yet, or with more than is known here, or as a debugger: leaving that out would be something else
PROGRAMS = set("powershell pwsh cmd reg schtasks tasklist explorer winget wsl where icacls attrib sc net netsh rundll32 regsvr32 msiexec wmic notepad calc mspaint conhost cscript wscript start robocopy taskkill curl.exe clip whoami.exe shutdown.exe ipconfig".split())
own = lambda x: re.sub(r"\.exe$", "", re.split(r"[\\/]", str(x))[-1].lower())


class Popen(subprocess.Popen):
    """Starts programs as before. What only Windows takes is left out, and a Python that it starts gets this file too."""
    def __init__(self, args, *a, creationflags=0, startupinfo=None, env=None, **k):
        if creationflags & SUSPENDED or getattr(startupinfo, "lpAttributeList", None): raise needs(f"subprocess.Popen with creationflags {creationflags:#x}")
        if isinstance(args, (str, bytes, os.PathLike)) and (k.get("shell") or " " in str(args)): raise needs(f"a command line for Windows to take apart: {str(args)[:60]}")
        args = [args] if isinstance(args, (str, bytes, os.PathLike)) else [os.fspath(x) for x in args]; program = own(args[0]); there = Path(args[0]).is_file()
        if program == "taskkill": args = [sys.executable, str(HERE / "taskkill.py"), *args[1:]]
        elif (program in PROGRAMS and not (there and "\\" not in args[0] and os.access(args[0], os.X_OK))) or str(args[0]).lower().endswith((".cmd", ".bat", ".ps1")): raise needs(f"the program {program}")
        if re.fullmatch(r"python[\d.]*w?", program):
            if env is not None: env = {**env, "PYTHONPATH": os.pathsep.join(dict.fromkeys([str(HERE), *filter(None, env.get("PYTHONPATH", "").split(os.pathsep))])), "ELSEWHERE_SAID": LOG, "ELSEWHERE_HOME": str(HOME)}
            args = alone(args)
        super().__init__(args, *a, env=env, **k)


def alone(args):
    """A Python that is told not to look around (-I, -S, -E) does not find this file by itself, so it is given to it."""
    n, out = 1, False
    while n < len(args) and re.fullmatch(r"-[A-Za-z]+", args[n]) and args[n] not in ("-c", "-m"):
        out |= bool(set("ISE") & set(args[n])); n += 2 if args[n] in ("-X", "-W") else 1
    if not out or n >= len(args): return args
    if args[n] == "-c": return [*args[:n], "-c", f"import sys; sys.path.insert(0, {str(HERE)!r}); import windows; sys.path.remove({str(HERE)!r}); sys.path.append({str(HERE)!r})\n{args[n + 1]}", *args[n + 2:]]
    return [*args[:n], str(HERE / "child.py"), *args[n:]]


subprocess.Popen = Popen
_which = shutil.which


@functools.wraps(_which)
def which(cmd, *a, **k):
    got = _which(cmd, *a, **k)
    if own(cmd) in PROGRAMS: raise needs(f"the program {own(cmd)}")
    return got


shutil.which = which


# ---- its modules -------------------------------------------------------------------------------------------
class Absent:
    """Something from a package that is only for Windows. It may be imported and handed around, and not used."""
    def __init__(self, name): self.__dict__["_name"] = name
    def __call__(self, *a, **k): raise needs(self._name)
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        return Absent(f"{self._name}.{name}")
    def __repr__(self): return f"<{self._name}, which needs Windows>"
    def _no(self, *a): raise needs(self._name)
    __int__ = __index__ = __bool__ = __iter__ = __len__ = __eq__ = __or__ = __ror__ = __and__ = __rand__ = __getitem__ = _no
    __hash__ = object.__hash__


class Module(types.ModuleType):
    def __getattr__(self, name):
        if name.startswith("__"): raise AttributeError(name)
        x = Absent(f"{self.__name__}.{name}"); setattr(self, name, x); return x


ONLY = {"win32api", "win32con", "win32gui", "win32file", "win32job", "win32security", "win32print", "win32process", "win32service", "win32evtlog", "win32event", "win32pipe", "win32clipboard", "win32com", "winerror", "pythoncom", "pycaw", "winrt", "winsound", "uiautomation"}


class Finder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """The packages for Windows that have no file of their own beside this one."""
    def find_spec(self, name, path=None, target=None): return importlib.machinery.ModuleSpec(name, self, is_package=True) if name.split(".")[0] in ONLY else None
    def create_module(self, spec): return Module(spec.name)
    def exec_module(self, module):
        if module.__name__ == "pythoncom": import pywintypes; module.com_error, module.CoInitialize, module.CoInitializeEx, module.CoUninitialize = pywintypes.com_error, fails(None), fails(None), fails(None)
        if module.__name__ in ("win32file", "win32job", "win32gui", "win32api", "win32service", "win32print", "win32security"): import pywintypes; module.error = pywintypes.error


sys.path.append(str(HERE / "modules")); sys.meta_path.append(Finder())
