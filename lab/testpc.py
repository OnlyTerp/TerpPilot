"""Which PC may a test open windows on, and use the mouse and the keyboard? Not the one that somebody works at: his next letters would go into a practice window.

A test machine is GitHub's, a guest that carries the mark below, or a PC whose owner said so himself for this once with TERPPILOT_LAB_DESKTOP=1.
Everything that opens windows comes past here: lab/aside.py, lab/hidden.py, the test browsers and practice windows. For what goes another way, here.py has every program looked at that a test starts.
Tests without a window run everywhere."""
import os
import re
import sys
from pathlib import Path

MARK = Path(os.environ.get("ProgramData") or r"C:\ProgramData") / "TerpPilotLab" / "test-machine"          # whoever makes a guest puts it there. Never on a PC that somebody uses
WHY = "This opens windows and uses the mouse and the keyboard, so it runs only on a test machine and this PC is not marked as one. If nobody is working here, set TERPPILOT_LAB_DESKTOP=1 yourself."
WINDOWS = re.compile(r"CreateWindowEx|Windows\.Forms|PresentationFramework|\btkinter\b|PySide|PyQt")
PROGRAMS = {"chrome.exe", "msedge.exe", "brave.exe", "firefox.exe", "electron.exe", "notepad.exe", "mspaint.exe", "calc.exe", "explorer.exe", "write.exe", "wt.exe", "soffice.exe", "soffice.bin", "cua-driver.exe"}
QUIET = {"--headless", "--headless=new", "-headless", "--version"}


def marked():
    return os.name != "nt" or bool(os.environ.get("GITHUB_ACTIONS")) or os.environ.get("TERPPILOT_LAB_DESKTOP") == "1" or MARK.is_file()


def only():
    """Goes on only on a test machine."""
    if not marked():
        sys.exit(WHY)


def opens(program, words):
    """Would this program show a window, or press something?"""
    names = [str(x) for x in ([program] if program else []) + ([words] if isinstance(words, (str, os.PathLike)) else list(words or ()))]
    if len(names) == 1 or isinstance(words, str):           # one line, as Windows itself takes it
        names += re.findall(r'"([^"]+)"|(\S+)', names[-1]) and [a or b for a, b in re.findall(r'"([^"]+)"|(\S+)', names[-1])]
    if QUIET & set(names):
        return False
    first = {Path(x).name.casefold() for x in names[:3] if x.casefold().endswith((".exe", ".bin")) or x in names[:1]}
    lab = Path(__file__).resolve().parent
    if (first | {x + ".exe" for x in first}) & PROGRAMS or any((lab / Path(x).with_suffix(".cs").name).is_file() for x in first):
        return True
    if any(WINDOWS.search(x) for x in names):   # a whole program after -c
        return True
    for x in names:                             # a practice window of ours. A test is no such thing: it comes past here itself
        if x.casefold().endswith((".ps1", ".py")) and not x.casefold().endswith("_test.py") and Path(x).is_file() and WINDOWS.search(Path(x).read_text("utf-8", "replace")):
            return True
    return False


def looked(event, args):
    if event == "os.startfile" or event == "subprocess.Popen" and opens(*args[:2]):
        print(WHY, file=sys.stderr, flush=True)
        os._exit(2)                             # not an exception: a test that catches everything would go on and press


def guard():
    """From now on nothing that this test starts can open a window here."""
    if not marked():
        sys.addaudithook(looked)
