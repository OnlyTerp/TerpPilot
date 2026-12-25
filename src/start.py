"""Starts TerpPilot. It has no console, so what goes wrong before the app itself is up has to be said in a box."""
import ctypes
import os
import runpy
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPAIRED = os.environ.pop("TERPPILOT_REPAIRED", "")         # start.cmd says so. What is started from here does not need to know


def box(text, sign, ask=0):
    """Without a sound for somebody who has switched to silent, see silent.py. That file may be the broken one, so this looks by itself. The question mark is the sign Windows has no sound for."""
    try:
        sign = 0x20 if '"silent": true' in (Path(os.environ.get("TERPPILOT_DATA") or HERE.parent / "data") / "settings.json").read_text("utf-8-sig") else sign
    except (OSError, ValueError):
        pass
    return ctypes.windll.user32.MessageBoxW(None, text, "TerpPilot", sign | ask)


def sorry(text, repair=True):
    """Says why it did not start, and repairs it right there if he says yes: in a window of its own, where he sees what is done and is asked before anything new comes."""
    if repair and REPAIRED:                     # just now. The same once more would bring him here again
        text, repair = text + f"\n\nThe repair did not help. To see what is wrong and what to do, open a terminal in {HERE.parent} and run: .venv\\Scripts\\python src\\doctor.py", False
    if repair:
        text += f"\n\nRepair it now? That runs install.cmd in {HERE.parent}. It puts back what is missing, keeps your settings and starts TerpPilot again."
    if box(text, 0x10, 4 if repair else 0) == 6 and repair:
        # by its bare name: a folder can have an & or a % in its own, and cmd reads those its own way
        subprocess.Popen([os.environ.get("COMSPEC") or "cmd.exe", "/d", "/c", r".\start.cmd", "-Repair"], cwd=HERE.parent, creationflags=0x10)
        os._exit(1)                             # at once: the repair does not begin while this one still runs


if __name__ == "__main__":
    for name in "PYTHONHOME", "PYTHONPATH":      # another Python's. The icon starts this one with -E, which makes it blind to them; the helpers it starts are not
        os.environ.pop(name, None)
    sys.modules["start"] = sys.modules[__name__]        # app.py takes sorry() from there, and it has to be this one, which knows about the repair
    os.chdir(HERE.parent)                       # as the icon does. start.cmd may be called from a folder full of downloads, and Python looks there first for claude, codex or winget
    plan = HERE.parent / ".update/plan.json"    # a new version was being put in place. If that was cut off, all files go back first, see swap.py
    try:
        if not plan.exists() or runpy.run_path(str(plan.with_name("swap.py")))["settle"](plan.parent):
            runpy.run_path(str(HERE / "app.py"), run_name="__main__")
    except Exception as e:                      # a part is missing or broken. Later trouble the app shows by itself
        if os.environ.get("TERPPILOT_TRYING"):  # and a new version that does not start is taken back
            sys.exit(1)
        if type(e).__name__ == "Held":
            box(f"An update of TerpPilot was cut off, and {e}. Close that program, or restart the PC, and start TerpPilot again. Then all is as it was before the update.", 0x30)
            sys.exit(1)
        sorry(f"TerpPilot could not start: {str(e)[:300]}")
