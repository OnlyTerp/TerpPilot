"""system.py and tidy.py on PCs that are set up differently: a laptop's own screen, no microphone, two sound outputs, folders on another drive or a server, Windows in German, files that are in use.

    python lab/everypc_test.py          stand-ins for the hardware, files only in a folder of its own. Opens nothing, changes nothing on this PC
"""
from here import LAB, ROOT, SCRATCH
import contextlib, errno, os, shutil, stat, sys, tempfile, threading, time, zipfile
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import page, pc, system, tidy, undo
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

print(f"{sum(good)}/{len(good)}"); shutil.rmtree(HOME, True); sys.stdout.flush(); os._exit(0 if all(good) else 1)
