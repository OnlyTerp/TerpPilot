"""Starts TerpPilot when he signs in to Windows, once he has chosen that. It is one line in his own part of the registry, the same list that Settings > Apps > Startup shows: no administrator, nobody
else on this PC, and remove.cmd takes it away. Nothing but Python's own is used here, because the setup asks before any package is there.

    python src/atlogin.py settle      what install.ps1 does at the end: writes the line if he chose it, and puts it right if the folder has moved
"""
import json
import os
import sys
import winreg
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
SWITCH = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"         # where Windows keeps that he switched it off in its own list
NAME, LONG = "TerpPilot", 260        # longer lines Windows does not start


class No(RuntimeError):
    """Why it cannot be. The text is for him."""


def line(here=HERE):
    """What the icon in the Start menu starts, see Set-Icon in install.ps1."""
    return f'"{here.parent / ".venv/Scripts/pythonw.exe"}" -E "{here / "start.py"}"'


def _value(key):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as at:
            return winreg.QueryValueEx(at, NAME)[0]
    except OSError:
        return None


def _forget(key):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as at:
            winreg.DeleteValue(at, NAME)
    except FileNotFoundError:
        pass


def on():
    """Will Windows start this copy? Not if he has switched it off in Windows' own list, nor if the line starts another copy."""
    off = _value(SWITCH)
    return str(_value(RUN) or "").casefold() == line().casefold() and not (isinstance(off, bytes) and off[:1] and off[0] & 1)


def use(yes):
    """His choice, just made: so a switch that Windows remembers from before gives way to it. A line of another copy stays when this one is switched off."""
    try:
        if not yes:
            if str(_value(RUN) or "").casefold() == line().casefold():
                _forget(RUN)
                _forget(SWITCH)
            return
        if len(line()) > LONG:
            raise No("The name of TerpPilot's folder is too long for Windows to start it from there")
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as at:
            winreg.SetValueEx(at, NAME, 0, winreg.REG_SZ, line())
        _forget(SWITCH)
    except OSError as e:
        raise No(f"Windows did not let me change what starts with it: {e.strerror or e}") from None


def settle(data):
    """He chose it in the setup, or before the folder was moved. What he switched off in Windows since then stays off."""
    try:
        chosen = json.loads((Path(data) / "settings.json").read_text("utf-8-sig")).get("startup") is True
    except (OSError, ValueError, AttributeError):
        return False
    was = _value(SWITCH)
    if chosen and str(_value(RUN) or "").casefold() != line().casefold():
        use(True)
        if was is not None:
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, SWITCH, 0, winreg.KEY_SET_VALUE) as at:
                winreg.SetValueEx(at, NAME, 0, winreg.REG_BINARY, was)
    return chosen and on()


if __name__ == "__main__" and sys.argv[1:] == ["settle"]:
    try:
        if settle(os.environ.get("TERPPILOT_DATA") or HERE.parent / "data"):
            print("    TerpPilot starts when you sign in to Windows. Settings, Keys changes that, and remove.cmd takes it away")
    except No as e:
        print(f"    {e}")
