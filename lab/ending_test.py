"""A new name for a file, typed with its ending, in the real File Explorer: with the endings hidden and with the endings shown the file has it once.

    python lab/ending_test.py (switches "File name extensions" and puts it back; for a PC of the lab)
"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
from here import LAB, ROOT
import ctypes as c, os, sys, tempfile, time
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import carry, native, page, system
CASES = [       # what it is, the file, what is typed, over all that stands in the box, what comes of it: with the endings hidden, and shown
    ("the ending as well", "letter.txt", "paper.txt", False, "paper.txt", "paper.txt"), ("over the whole name", "letter.txt", "paper.txt", True, "paper.txt", "paper.txt"), ("in capitals", "letter.txt", "paper.TXT", False, "paper.txt", "paper.txt"),
    ("without the ending", "letter.txt", "paper", False, "paper.txt", "paper.txt"), ("a dot in the name", "letter.v2.txt", "paper.v3.txt", False, "paper.v3.txt", "paper.v3.txt"),
    ("a folder with a dot", "Trip.txt/", "Tour.txt", True, "Tour.txt", "Tour.txt"), ("a file without an ending", "LICENSE", "NOTICE.txt", False, "NOTICE.txt", "NOTICE.txt")]
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:400]}", flush=True)


def endings(hidden):
    """As the tick in File Explorer does it. A number in the registry alone changes nothing until the next sign-in."""
    state, shell = (c.c_uint32 * 16)(), c.windll.shell32; shell.SHGetSetSettings(state, 2, False); had = int(not state[0] & 2)
    state[0] = 0 if hidden else 2; shell.SHGetSetSettings(state, 2, True); shell.SHChangeNotify(0x8000000, 0x1000, None, None); time.sleep(.5); return had


def press(k): c.windll.user32.keybd_event(k, 0, 0, 0); c.windll.user32.keybd_event(k, 0, 2, 0)


def focus(top):
    i = carry.Input(c.sizeof(carry.Input)); native.u.GetGUIThreadInfo(native.u.GetWindowThreadProcessId(top, None), c.byref(i)); return i.focus


def folder(name, typed, whole, hidden):
    from comtypes.gen import UIAutomationClient as U
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        d = os.path.realpath(d); os.mkdir(Path(d, name[:-1])) if name.endswith("/") else Path(d, name).write_text("x"); os.startfile(d)
        here = lambda: next((x for x, p, _ in carry.folders() if os.path.normcase(p) == os.path.normcase(d)), None); system.until(here, 30, .3); top = here(); time.sleep(1.2)
        try:
            native.u.SetForegroundWindow(top); a = page.client(); there = a.ElementFromHandle(top).FindAll(4, a.CreatePropertyCondition(30003, 50007)); stem = name.rstrip("/")
            e = next(e for e in map(there.GetElement, range(there.Length)) if e.CurrentName in (stem, Path(stem).stem))
            if name.endswith(".txt") and (e.CurrentName == stem) == bool(hidden): return f"Windows shows {e.CurrentName}", 0
            e.GetCurrentPattern(10010).QueryInterface(U.IUIAutomationSelectionItemPattern).Select(); e.SetFocus(); time.sleep(.3); press(0x71)
            if not system.until(lambda: carry.renaming(top), 5, .1): return "no box for the name", 0
            began = time.perf_counter(); text = carry.new_name(top, typed, whole)[0] if hasattr(carry, "new_name") else typed; took = time.perf_counter() - began
            native.u.SendMessageW(focus(top), 0xC if whole else 0xC2, 0 if whole else 1, c.c_wchar_p(text)); time.sleep(.2); press(0x0D); time.sleep(.8)
            return " ".join(x.name for x in Path(d).iterdir()), took
        finally:
            press(0x1B); native.u.PostMessageW(top, 0x10, 0, 0); time.sleep(.3)


had, slow = endings(1), 0
try:
    for hidden in (1, 0):
        endings(hidden)
        for what, name, typed, whole, *want in CASES:
            got, took = folder(name, typed, whole, hidden); slow = max(slow, took); check(f"endings {'hidden' if hidden else 'shown'}: {what}", got == want[not hidden], got)
finally:
    endings(had)
print(f"     at most {1000 * slow:.0f} ms\n\n{good} good, {bad} bad", flush=True)
os._exit(int(bool(bad)))
