"""Starts TerpPilot. It has no console, so what goes wrong before the app itself is up has to be said in a box."""
import ctypes
import os
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def box(text, sign):
    """Without a sound for somebody who has switched to silent, see silent.py. That file may be the broken one, so this looks by itself. The question mark is the sign Windows has no sound for."""
    try:
        sign = 0x20 if '"silent": true' in (Path(os.environ.get("TERPPILOT_DATA") or HERE.parent / "data") / "settings.json").read_text("utf-8-sig") else sign
    except (OSError, ValueError):
        pass
    ctypes.windll.user32.MessageBoxW(None, text, "TerpPilot", sign)


if __name__ == "__main__":
    for name in "PYTHONHOME", "PYTHONPATH":      # another Python's. The icon starts this one with -E, which makes it blind to them; the helpers it starts are not
        os.environ.pop(name, None)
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
        try:
            import stage                        # nothing but Python's own in it. It can be the very part that is missing
            ruled = stage.refusal(e)
        except Exception:
            ruled = ""
        if ruled:
            box(f"TerpPilot could not start. {ruled}", 0x10)
            sys.exit(1)
        box(f"TerpPilot could not start: {str(e)[:300]}\n\nRun install.cmd in {HERE.parent} again and leave the settings as they are. It puts back what is missing and says what is wrong.", 0x10)
