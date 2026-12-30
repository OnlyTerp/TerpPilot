"""Which PC may a test open windows on, and use the mouse and the keyboard? Not the one that somebody works at: his next letters would go into a practice window.

The mark belongs to a disposable guest, not to a shell or an application.
Listing the tests does not require one. Running even a quiet test does: a
mistake in a fake adapter can otherwise start the real program."""
import os
import re
import sys
from pathlib import Path

MARK = Path(os.environ.get("ProgramData") or r"C:\ProgramData") / "TerpPilotLab" / "test-machine"          # whoever makes a guest puts it there. Never on a PC that somebody uses
WHY = "Run this on a disposable test machine, not on a PC with personal files or signed-in apps. GitHub runs the Windows tests on your pull request. For Linux tests use a disposable Docker container."
WINDOWS = re.compile(r"CreateWindowEx|Windows\.Forms|PresentationFramework|\btkinter\b|PySide|PyQt")
PROGRAMS = {"chrome.exe", "msedge.exe", "brave.exe", "firefox.exe", "electron.exe", "notepad.exe", "mspaint.exe", "calc.exe", "explorer.exe", "write.exe", "wt.exe", "soffice.exe", "soffice.bin", "cua-driver.exe"}
QUIET = {"--headless", "--headless=new", "-headless", "--version"}


def marked():
    return (os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
            or (MARK.is_file() if os.name == "nt" else Path("/.dockerenv").is_file()))


def only():
    """Goes on only on a test machine."""
    if not marked():
        sys.exit(f"{Path(sys.argv[0]).name}: {WHY}")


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


if sys.argv and (sys.argv[0].endswith("_test.py") or Path(sys.argv[0]).name in ("check.py", "rules.py")):
    only()
    import testfence
    testfence.standalone()
