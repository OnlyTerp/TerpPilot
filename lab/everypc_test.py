"""system.py and tidy.py on PCs that are set up differently: a laptop's own screen, no microphone, two sound outputs, folders on another drive or a server, Windows in German, files that are in use.

    python lab/everypc_test.py          stand-ins for the hardware, files only in a folder of its own. Opens nothing, changes nothing on this PC
"""
from here import LAB, ROOT, SCRATCH
import contextlib, errno, os, shutil, stat, sys, tempfile
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import page, pc, system, undo
page.client = lambda: None              # COM is not needed for what is a stand-in here
good = []


def check(name, f):
    try: ok, why = f(), ""
    except Exception as e: ok, why = False, repr(e)[:300]
    good.append(bool(ok)); print("PASS" if ok else "FAIL", name, why, "" if ok or why else repr(ok)[:300], flush=True)


def said(f):
    """What it says when it cannot do it."""
    try: f()
    except pc.Trouble as e: return str(e)
    return "it did not refuse"


@contextlib.contextmanager
def instead(*many):
    """(where, name, stand-in), and everything as it was afterwards."""
    was = [(a, n, a.__dict__.get(n, instead)) for a, n, _ in many]
    for a, n, x in many: setattr(a, n, x)
    try: yield
    finally:
        for a, n, x in was: delattr(a, n) if x is instead else setattr(a, n, x)


class Host:
    said, hands = "", None
    def __init__(s): s.asked, s.terppilot = [], Fake(past=undo.Past())
    def approve(s, what, item=""): s.asked.append(what); return True


HOME = Path(tempfile.mkdtemp(prefix="everypc-")); A, B = HOME / "one", HOME / "two"; A.mkdir(); B.mkdir()
def mine(**more):
    """The part itself, without its threads."""
    s = object.__new__(system.System)
    s.__dict__.update(dict(host=Host(), clip=Fake(image=lambda im: None), sound=system.Sound(), files=Fake(dirty=set(), places=dict(screenshots=[HOME / "shots"])), halt=False, found=[], every=[], fresh=0, layouts=[], kept=dict(layouts={}, done=[]), home=None), **more)
    return s


# ---- the screen of a laptop ----------------------------------------------------
import win32com.client
class Panel:
    """What Windows tells of the built-in screen, and how it is set there."""
    def __init__(s, now=40, levels=range(101)): s.now, s.levels = now, list(levels)
    def ExecQuery(s, sql):
        return [Fake(CurrentBrightness=s.now, Level=tuple(s.levels), Levels=len(s.levels), InstanceName="P1")] if "Methods" not in sql else [Fake(InstanceName="P1", Methods_=Fake(Item=lambda n: Fake(InParameters=Fake(SpawnInstance_=s.blank))), ExecMethod_=s.set)]
    def blank(s):
        them = dict(Timeout=Fake(Value=None), Brightness=Fake(Value=None)); return Fake(Properties_=Fake(Item=them.__getitem__), them=them)
    def set(s, name, given): v = given.them["Brightness"].Value; s.now = v if name == "WmiSetBrightness" and v in s.levels and given.them["Timeout"].Value == 0 else s.now
def bright(panel, to, **more):
    def ask(where):
        if panel is None: raise OSError("not supported")           # as on a PC without such a screen
        return panel
    s = mine(**more)
    with instead((win32com.client, "GetObject", ask), (pc, "screens", lambda: [])): return s.do_brightness(dict(to=to), None)
p = Panel(); check("a laptop's own screen gets the brightness he says", lambda: bright(p, "70") is None and p.now == 70)
check("  and tells how bright it is", lambda: bright(p, "") == "Your screens are at 70 percent.")
p2 = Panel(40, range(0, 101, 10)); check("  one with only eleven steps takes the nearest, and that counts as done", lambda: bright(p2, "57") is None and p2.now == 60)
check("no such screen: he hears why, as before", lambda: "DDC/CI" in said(lambda: bright(None, "50")) and "laptop" in said(lambda: bright(None, "50")))
s = mine(); looks = iter([[(50, 100, lambda v: None)]]); s.lamps = lambda: next(looks, [])
check("a screen that does not answer afterwards has not taken it", lambda: "did not take" in said(lambda: s.do_brightness(dict(to="80"), None)))

# ---- sleep ---------------------------------------------------------------------
def sleeps(s3=0, s1=0, connected=0, tells=1):
    """What happens on a PC that can do this much: (the answer, what was done)."""
    did, real = [], system.c.WinDLL
    def able(at):
        if tells: at = system.c.cast(at, system.c.POINTER(system.c.c_ubyte)); at[3], at[5], at[20] = s1, s3, connected
        return tells
    lib = Fake(GetPwrCapabilities=able, SetSuspendState=lambda *a: did.append("suspend"))
    timer = lambda wait, f, args=(): Fake(start=lambda: f(*args))
    power = system.Power(); power.dark = lambda: did.append("screen off") or True
    with instead((system.c, "WinDLL", lambda n, *a, **k: lib if n == "powrprof" else real(n, *a, **k)), (system.threading, "Timer", timer)): return bool(power.sleep()), did
check("a PC with the old kind of sleep is put to sleep", lambda: sleeps(s3=1) == (True, ["suspend"]))
check("a newer laptop only knows standby, which begins when its screen goes off", lambda: sleeps(connected=1) == (True, ["screen off"]))
check("one that cannot sleep at all: that is said, and not that it goes to sleep", lambda: "cannot sleep" in said(sleeps))
check("Windows does not tell what it can: tried all the same", lambda: sleeps(tells=0) == (True, ["suspend"]))

# ---- files between drives, and files in use --------------------------------------
def other_drive(a, b): raise OSError(errno.EXDEV, "The system cannot move the file to a different disk drive")
def carried(a, b, **more):
    did = []; s = mine(**more); a.write_bytes(b"x" * 500)
    with instead((system.os, "rename", other_drive), (system, "poured", lambda x, y, stopped: shutil.copyfile(x, y))): s.carry(str(a), str(b), True, did)
    return did
check("Documents is a link to another drive: a file is moved there all the same", lambda: carried(A / "lease.pdf", B / "lease.pdf") == [["move", str(A / "lease.pdf"), str(B / "lease.pdf")]] and (B / "lease.pdf").stat().st_size == 500 and not (A / "lease.pdf").exists())
def held():
    """It could be copied and not taken away: another program has it open."""
    a, b, real = A / "held.pdf", B / "held.pdf", os.remove
    def remove(p, *k):
        if str(p) == str(a): raise PermissionError(13, "in use")
        return real(p, *k)
    with instead((system.os, "remove", remove)): return said(lambda: carried(a, b)), a.exists(), b.exists()
check("the old one is open in another program: he hears that there are two now", lambda: (lambda t, a, b: "still" in t and "copied" in t and a and b)(*held()))
def shielded():
    """Write-protected, as files from a CD or a camera are: Windows refuses to delete them, and renames them without a word."""
    a, b, real = A / "shield.jpg", B / "shield.jpg", os.remove
    def remove(p, *k):
        if not os.stat(p).st_mode & stat.S_IWRITE: raise PermissionError(13, "access denied")
        return real(p, *k)
    a.write_bytes(b"x" * 500)
    def copy(x, y, stopped): os.chmod(x, stat.S_IREAD); shutil.copy(x, y)
    with instead((system.os, "remove", remove), (system.os, "rename", other_drive), (system, "poured", copy)): mine().carry(str(a), str(b), True, [])
    return b.exists() and not a.exists() and not os.stat(b).st_mode & stat.S_IWRITE
check("a write-protected file moves to another drive too, and stays write-protected", shielded)

print(f"{sum(good)}/{len(good)}"); shutil.rmtree(HOME, True); sys.stdout.flush(); os._exit(0 if all(good) else 1)
