"""Puts a new version in the place of this one, and takes it back by itself if the new one does not come up. renew.py gets the new version, checks it and tries it; this is only the switch.

All of it is in .update, beside src: new/ holds the files that change, old/ what stood there before, plan.json what is to be done and how far it is, and a copy of this file does it.
One file after the other is replaced, each in one step, so there is never a moment without something to start. Whatever was cut off (the power, a crash) is settled at the next start,
before anything of the program is loaded: start.py asks settle(). Then either all of the old version is there or all of the new one.

    ready -> switching -> trying -> done        the new one said in time that it is up
                      \\--------\\-> back        and here all files are as before

The next version reads the plan that this one wrote, so its words stay as they are. Only what comes with Python is used here: the program's own packages may be what is broken.
"""
import contextlib
import ctypes
import hashlib
import json
import msvcrt
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HIDE = 0x08000000               # no console window
k = ctypes.WinDLL("kernel32", use_last_error=True)
k.CreateFileW.restype = k.OpenProcess.restype = ctypes.c_void_p
k.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
k.CloseHandle.argtypes, k.WaitForSingleObject.argtypes = [ctypes.c_void_p], [ctypes.c_void_p, ctypes.c_uint32]
k.GetProcessTimes.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(ctypes.c_ulonglong)] * 4


class Held(Exception):
    """Another program holds a file open."""


def full(e):
    return isinstance(e, OSError) and (e.errno == 28 or getattr(e, "winerror", 0) in (39, 112))


# ---- the plan --------------------------------------------------------------
def write(path, text):
    """Whole or not at all, also when the power goes. On a full disk the room that was put aside for this is used."""
    part, room = Path(f"{path}.part"), path.with_name("room")
    for last in not room.exists(), True:
        try:
            with open(part, "w", encoding="utf-8") as f:
                f.write(text)
                f.flush()
                os.fsync(f.fileno())
            return os.replace(part, path)
        except OSError:
            if last:
                raise
            room.unlink()


def read(home):
    for name in ("plan.json", "spare.json"):
        try:
            plan = json.loads((home / name).read_text("utf-8"))
            if isinstance(plan, dict) and plan.get("state") in ("ready", "switching", "trying", "done", "back"):
                return plan
        except FileNotFoundError:
            return None                          # after the report, plan.json goes first
        except (OSError, ValueError):
            pass
    return None


def mark(home, plan, **new):
    plan.update(new)
    text = json.dumps(plan, indent=1)
    write(home / "plan.json", text)
    write(home / "spare.json", text)             # before the first file moves, two copies say how to put it back


@contextlib.contextmanager
def lock(home, wait=0):
    """True for the one who may touch the files now. Windows lets go of it when that program ends, however it ends."""
    f, mine, end = open(home / "lock", "a+b"), False, time.time() + wait
    try:
        while True:
            try:
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                mine = True
            except OSError:
                if time.time() < end:
                    time.sleep(.1)
                    continue
            break
        yield mine
    finally:
        f.close()


def busy(home):
    with lock(home) as mine:
        return not mine


# ---- files -----------------------------------------------------------------
def same(data):
    """What two copies of a file have to agree in. Git may have changed how lines end."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def held(path):
    """Would Windows refuse to replace this file right now?"""
    h = k.CreateFileW(str(path), 0x00010000, 7, None, 3, 0x02000000, None)          # asks for the right to delete it, and shares everything
    if h in (None, ctypes.c_void_p(-1).value):
        return ctypes.get_last_error() in (32, 33)
    k.CloseHandle(h)
    return False


def twin(old, new):
    """The same file under a second name, which takes no room. Where the disk cannot do that, a copy."""
    new.parent.mkdir(parents=True, exist_ok=True)
    new.unlink(missing_ok=True)
    try:
        os.link(old, new)
    except OSError:
        shutil.copyfile(old, new)


def patient(do, path, wait=10):
    """A virus scanner or an editor holds a file for a moment. After that it is said which one it is."""
    end = time.time() + wait
    while True:
        try:
            return do()
        except PermissionError:
            if time.time() > end:
                raise Held(f"{path.name} is open in another program")
            with contextlib.suppress(OSError):
                os.chmod(path, 0o666)           # or it is only marked read-only
            time.sleep(.25)


def put(new, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    for old in (path.parent / "__pycache__").glob(path.stem + ".*.pyc") if path.suffix == ".py" else ():          # Python tells by size and second whether what it compiled still fits, and that can be wrong here
        with contextlib.suppress(OSError):
            old.unlink()
    patient(lambda: os.replace(new, path), path)


def forth(home, plan):
    """Every file of the new version into its place. What stood there is in old/ before the first one moves."""
    root = home.parent
    for f in plan["files"] + plan["gone"]:
        if f not in plan["fresh"]:
            twin(root / f, home / "old" / f)
    if h := next((f for f in plan["files"] + plan["gone"] if f not in plan["fresh"] and held(root / f)), None):
        raise Held(f"{Path(h).name} is open in another program")
    for f, before in plan.get("before", {}).items():         # he could still save a file while it was waiting to close
        at = root / f
        if (same(at.read_bytes()) if at.exists() else None) != before:
            raise Held(f"{Path(f).name} changed while I was waiting")
    mark(home, plan, state="switching")
    for f in plan["files"]:
        put(home / "new" / f, root / f)
    for f in plan["gone"]:
        patient(lambda: (root / f).unlink(missing_ok=True), root / f)


def back(home, plan, why):
    """Every file as it was, without taking any room. It can be cut off as well and done again: what is not in old/ any more is back already."""
    root = home.parent
    if plan["state"] != "ready":
        for f in plan["files"] + plan["gone"]:
            was, at = home / "old" / f, root / f
            if f in plan["fresh"]:
                patient(lambda: at.unlink(missing_ok=True), at)
            elif was.exists():
                put(was, at)
    mark(home, plan, state="back", why=why)


def finish(home, plan):
    """The new one is up. Nothing in here may bring the old one back, and what did not get done is done at the next start."""
    note, told = plan.get("note") or "", not plan.get("commit")
    with contextlib.suppress(OSError, subprocess.SubprocessError):          # git is gone or hangs: that is not tried twice
        for again in range(20 * (not told)):        # a git clone: git is told that this is the release now. Its files are that already. Another git program can be at work there for a moment
            told = not subprocess.run([plan["git"], "-C", str(home.parent), "reset", "--quiet", plan["commit"]], capture_output=True, stdin=subprocess.DEVNULL, creationflags=HIDE, timeout=60).returncode
            if told:
                break
            time.sleep(.25)
    if not told:
        note += f" Git could not be told and takes the new files for changes of your own. Before the next update, run this in my folder: git reset {plan['commit'][:10]}."
    with contextlib.suppress(OSError):
        mark(home, plan, state="done", note=note)


# ---- who asks --------------------------------------------------------------
def up(home, version):
    """The program says that it is up, and which one it is. Nothing happens if nobody waits for that."""
    if (home / "plan.json").exists() and (read(home) or {}).get("state") == "trying":
        write(home / "up", version)


def came(home, plan):
    with contextlib.suppress(OSError):
        return (home / "up").read_text("utf-8").strip() == plan["to"]
    return False


def settle(home):
    """Before anything of the program is loaded. True: start it. False: a switch is going on this minute, and that one starts it."""
    plan = read(home)
    if not home.is_dir() or plan and plan["state"] in ("done", "back"):
        return True
    with lock(home) as mine:
        plan = read(home)
        if not mine:
            return bool(plan) and plan["state"] not in ("ready", "switching")         # trying: it is being started to see whether it comes up
        if not plan:
            if (home / "old").exists() and not (home / "up").exists() and (home / "plan.json").exists():
                raise OSError("The update was interrupted and its plan is damaged.")
            return True
        if plan["state"] == "trying" and came(home, plan):
            finish(home, plan)
        elif plan["state"] not in ("done", "back"):
            back(home, plan, "it was cut off")
    return True


def begin(plan, root, **env):
    return subprocess.Popen(plan["start"], cwd=root, env=dict(os.environ, **env), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, creationflags=0x00000200)


def born(pid):
    """When this program was started, in Windows' own count. 0 if it is gone."""
    h, at = k.OpenProcess(0x1000, False, pid), [ctypes.c_ulonglong() for _ in range(4)]
    if not h:
        return 0
    try:
        return at[0].value if k.GetProcessTimes(h, *map(ctypes.byref, at)) else 0
    finally:
        k.CloseHandle(h)


def ended(pid, wait):
    h = k.OpenProcess(0x00100000, False, pid)
    if not h:
        return True
    try:
        return k.WaitForSingleObject(h, int(wait * 1000)) == 0
    finally:
        k.CloseHandle(h)


def run(home):
    """The switch itself, in a program of its own. The one that is to be replaced ends once this one is there and it has finished what he is at."""
    root, why = home.parent, ""
    with lock(home, 10) as mine:
        plan = read(home)
        if not mine or not plan or plan["state"] != "ready":
            return
        # Windows gives the number of a program that has ended to the next one, and that may run for hours
        if plan.get("born", 0) in (0, born(plan["pid"])) and not ended(plan["pid"], 700):         # longer than leave() in renew.py takes. It goes on running, so nothing is changed and nothing started
            return back(home, plan, "I did not close in time")
        try:
            forth(home, plan)
            (home / "up").unlink(missing_ok=True)
            mark(home, plan, state="trying")
            p, end = begin(plan, root, TERPPILOT_TRYING="1"), time.time() + plan["wait"]
            while not came(home, plan) and p.poll() is None and time.time() < end:
                time.sleep(.1)
            if came(home, plan):
                return finish(home, plan)
            why = f"it did not come up within {plan['wait']} seconds" if p.poll() is None else "it ended right after its start"
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, creationflags=HIDE)
        except Exception as e:                  # whatever it is: the old one is what works
            why = str(e) if isinstance(e, Held) else "the disk is full" if full(e) else f"the files could not be replaced ({type(e).__name__})"
        with contextlib.suppress(Exception):    # what does not work now is tried again by the start below, and that one can say so
            back(home, plan, why)
    begin(plan, root)


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    if sys.argv[1:] == ["settle"]:              # update.cmd, before it does the same in its own way
        with contextlib.suppress(Exception):
            sys.exit(0 if settle(here) else 1)
        sys.exit(1)
    run(here)
