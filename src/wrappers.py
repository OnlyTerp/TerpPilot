"""What Python needs to speak to Windows' accessibility: comtypes writes it into its folder comtypes/gen the first time, a few hundred KB of Python.

It writes straight into the final file. Where two programs start at once, one of them reads half of it and does not start ("unmatched ']'").
So here one makes it and the others wait, and a file appears there only when it is whole. One that is missing, cut off or older than this Windows is made anew.

    python wrappers.py          setup calls this once, before anything else of TerpPilot starts

page.py asks for it at every start, because an update of Windows makes the old ones useless and so all of it is written again.
"""
import contextlib
import ctypes as c
import importlib
import importlib.util
import os
import shutil
import sys
import time
import zlib
from pathlib import Path

NEEDED = {"UIAutomationClient": "UIAutomationCore.dll", "Accessibility": "oleacc.dll"}
WAIT = 60_000           # ms. Making both takes about a second

k = c.WinDLL("kernel32", use_last_error=True)
k.CreateMutexW.argtypes, k.CreateMutexW.restype = [c.c_void_p, c.c_int, c.c_wchar_p], c.c_void_p
k.WaitForSingleObject.argtypes, k.ReleaseMutex.argtypes, k.CloseHandle.argtypes = [c.c_void_p, c.c_ulong], [c.c_void_p], [c.c_void_p]


@contextlib.contextmanager
def alone():
    """Only one program at a time works on this Python's comtypes. Windows lets go of it when a program ends, however it ends. Says whether it is really alone."""
    where = os.path.normcase(importlib.util.find_spec("comtypes").origin)
    h = k.CreateMutexW(None, False, f"Local\\TerpPilot wrappers {zlib.crc32(where.encode()):08x}")
    mine = bool(h) and k.WaitForSingleObject(h, WAIT) in (0, 0x80)          # 0x80: the one before was ended in the middle of it
    try:
        yield mine          # if not, it goes on all the same: a file still only appears whole
    finally:
        if mine:
            k.ReleaseMutex(h)
        if h:
            k.CloseHandle(h)


def whole(name):
    """The wrapper as it lies there, or None if it is missing, broken or made for another state of Windows."""
    try:
        return importlib.import_module("comtypes.gen." + name)
    except Exception:           # half a file can fail in any way
        return None


def cut():
    """Files that ended between two lines can be read, also the ones the others need. What is missing then are the last lines, with __all__. Forgets them all, and says which."""
    loaded = {name: module for name, module in sys.modules.items() if name.startswith("comtypes.gen.") and module}
    bad = [module.__file__ for module in loaded.values() if not hasattr(module, "__all__")]
    if bad:
        for name in loaded:             # a good one may have taken something from a cut one
            del sys.modules[name]
    return bad


def moved(new, to):
    """What was made goes where it belongs, each file at once. The friendly one last, because it needs the others."""
    for file in sorted(new.glob("*.py"), key=lambda p: not p.name.startswith("_")):
        for again in range(20):
            try:
                os.replace(file, to / file.name)
                break
            except OSError:                 # somebody reads the old one right now. If it stays that way, this program has it in memory and the next one tries again
                time.sleep(.05)


def make(dll, tidy):
    import comtypes.client
    import comtypes.gen
    to, path = Path(comtypes.client.gen_dir), comtypes.gen.__path__
    if tidy:
        for old in to.glob("new-*"):            # from one that was ended in the middle of it
            shutil.rmtree(old, ignore_errors=True)
    new = to / f"new-{os.getpid()}"
    comtypes.gen.__path__, comtypes.client.gen_dir = [str(new), *path], str(new)
    try:
        new.mkdir(exist_ok=True)
        module = comtypes.client.GetModule(dll)
        moved(new, to)
        return module
    except OSError:                 # a full disk, or a folder where he may not write: then this program keeps them in memory
        comtypes.client.gen_dir = None
        return comtypes.client.GetModule(dll)
    finally:
        comtypes.gen.__path__, comtypes.client.gen_dir = path, str(to)
        shutil.rmtree(new, ignore_errors=True)
        importlib.invalidate_caches()


def there(alone=False):
    """All of them as they lie there, or None. Cut off files go away if nobody else works on them."""
    import comtypes.client
    if not getattr(comtypes.client, "gen_dir", None):           # nothing is written then, only kept in memory
        return {name: comtypes.client.GetModule(dll) for name, dll in NEEDED.items()}
    importlib.invalidate_caches()
    found = {name: whole(name) for name in NEEDED}
    for file in (bad := cut()):
        if alone:
            with contextlib.suppress(OSError):
                os.remove(file)
    return found if all(found.values()) and not bad else None


def ready():
    """All of them, made if need be. Where they lie there whole, as at nearly every start, nobody waits for anybody."""
    first = Path(importlib.util.find_spec("comtypes").origin).parent / "gen" / "__init__.py"           # importing comtypes.client makes it, and that is for one program alone as well
    if first.exists() and (found := there()):
        return found
    with alone() as mine:
        return there(True) or {name: whole(name) or make(dll, mine) for name, dll in NEEDED.items()}


if __name__ == "__main__":
    ready()
