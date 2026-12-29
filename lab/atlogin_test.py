"""Starting with Windows: off until he chooses it, only for this copy, and what he switches off in Windows stays off. The registry is the real one, in a key of the test's own.

    python lab/atlogin_test.py
"""
from here import LAB, ROOT, SCRATCH
import json, os, re, subprocess, sys, tempfile, winreg
from pathlib import Path
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import atlogin
good = bad = 0
OWN = rf"Software\TerpPilot-lab-{os.getpid()}"
REAL = atlogin.RUN, atlogin.SWITCH


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


def put(key, value, kind):
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_SET_VALUE) as at: winreg.SetValueEx(at, atlogin.NAME, 0, kind, value)


def state(): return atlogin._value(atlogin.RUN), atlogin._value(atlogin.SWITCH)


def main():
    line, OFF, ON = atlogin.line(), b"\3" + bytes(11), b"\2" + bytes(11)
    check("the line starts what the icon starts, and nothing else", re.fullmatch(r'"[^"]+\\\.venv\\Scripts\\pythonw\.exe" -E "[^"]+\\src\\start\.py"', line), line)
    check("nothing there: it is off", not atlogin.on())
    atlogin.use(False); check("off once more is no trouble", state() == (None, None))
    atlogin.use(True); check("chosen: Windows starts this copy", atlogin.on() and state() == (line, None), state())
    put(atlogin.SWITCH, OFF, winreg.REG_BINARY); check("switched off in Windows' own list: then it says off", not atlogin.on())
    atlogin.use(True); check("chosen again here: that counts", atlogin.on() and state() == (line, None), state())
    put(atlogin.SWITCH, ON, winreg.REG_BINARY); check("  and Windows' own yes is one", atlogin.on())
    atlogin.use(False); check("switched off: nothing of it is left", state() == (None, None), state())
    other = line.replace("\\src\\", "\\elsewhere\\src\\"); put(atlogin.RUN, other, winreg.REG_SZ)
    check("another copy starts: this one says off", not atlogin.on()); atlogin.use(False); check("  and leaves that alone", state()[0] == other, state())
    atlogin.use(True); check("  chosen here, only this one starts", state()[0] == line, state())
    was, atlogin.LONG = atlogin.LONG, 40; atlogin.use(False)
    try: atlogin.use(True); check("a line that Windows would cut is refused", False)
    except atlogin.No as e: check("a line that Windows would cut is refused, in words", "too long" in str(e) and state() == (None, None), str(e))
    atlogin.LONG = was

    home = Path(tempfile.mkdtemp(dir=SCRATCH)); kept = home / "settings.json"
    for text, name in ((None, "no settings"), ("{", "broken ones"), ("[]", "odd ones"), ("{}", "he was not asked"), ('{"startup": false}', "he said no"), ('{"startup": "true"}', "a word is no yes"), ('{"wake": true}', "he only wants the phrase")):
        text is not None and kept.write_text(text, "utf-8")
        check(f"setup ends, {name}: nothing is written", atlogin.settle(home) is False and state() == (None, None), state())
    kept.write_text('{"startup": true}', "utf-8"); check("he said yes: it is there", atlogin.settle(home) is True and state() == (line, None), state())
    put(atlogin.SWITCH, OFF, winreg.REG_BINARY); check("a repair does not undo what he switched off in Windows", atlogin.settle(home) is False and state() == (line, OFF), state())
    put(atlogin.RUN, other, winreg.REG_SZ); atlogin.settle(home); check("  nor when the folder has moved, and the line with it", state() == (line, OFF), state())
    atlogin.use(False)

    # the switch in the settings, through the real server
    import app
    kept.unlink()
    s = app.Server(port=47797, logs=home / "calls"); notes = []; push = s.push; s.push = lambda **m: (notes.append(m), push(**m))[1]
    check("in the settings it is off for somebody new", s.current_settings()["startup"] is False and s.settings["startup"] is False and state() == (None, None))
    s.asks(dict(t="set", startup=True)); check("the switch does it, and shows what Windows has", atlogin.on() and s.current_settings()["startup"] is True and json.loads(kept.read_text("utf-8"))["startup"] is True)
    put(atlogin.SWITCH, OFF, winreg.REG_BINARY); check("  off in Windows: the switch is off here too", s.current_settings()["startup"] is False)
    s.asks(dict(t="set", startup=False)); check("  and off again", not atlogin.on() and state() == (None, None) and json.loads(kept.read_text("utf-8"))["startup"] is False, state())
    atlogin.LONG = 40; s.asks(dict(t="set", startup=True)); atlogin.LONG = was
    check("where it cannot be, the switch goes back and says why", s.current_settings()["startup"] is False and s.settings["startup"] is False and any("too long" in m.get("text", "") for m in notes if m["t"] == "note"), notes[-3:])

    # remove.ps1: the lines about it, run on the same key
    text = (Path(ROOT) / "remove.ps1").read_text("utf-8-sig"); part = text[(i := text.index("$run = 'HKCU:")):text.index("\n}\n", i) + 3]
    for key, own in zip(REAL, (atlogin.RUN, atlogin.SWITCH)): part = part.replace("HKCU:\\" + key + "'", "HKCU:\\" + own + "'")
    check("the test does not touch the real list", "CurrentVersion" not in part, part)
    def remove(): return subprocess.run(["powershell", "-NoProfile", "-Command", f"function Note($t) {{ $t }}\n$Root = '{Path(ROOT).parent}'\n{part}"], capture_output=True, text=True, creationflags=0x08000000)
    put(atlogin.RUN, other, winreg.REG_SZ); elsewhere = '"C:\\another\\.venv\\Scripts\\pythonw.exe"'; put(atlogin.RUN, elsewhere, winreg.REG_SZ); put(atlogin.SWITCH, ON, winreg.REG_BINARY)
    got = remove(); check("removing this copy leaves another one's line", state() == (elsewhere, ON) and not got.stderr, (state(), got))
    atlogin.use(True); put(atlogin.SWITCH, ON, winreg.REG_BINARY); got = remove(); check("removing takes its own away, and Windows' note on it", state() == (None, None) and "any more" in got.stdout and not got.stderr, (state(), got))
    got = remove(); check("  nothing there: no word about it", not got.stdout.strip() and not got.stderr, got)


if __name__ == "__main__":
    real = [atlogin._value(k) for k in REAL]
    atlogin.RUN, atlogin.SWITCH = OWN + r"\Run", OWN + r"\Approved"
    try: main()
    finally:
        for key in OWN + r"\Run", OWN + r"\Approved", OWN:
            try: winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
            except OSError: pass
    check("this PC's own list is as it was", real == [atlogin._value(k) for k in REAL])
    print(f"{good}/{good + bad}", flush=True); os._exit(bool(bad))
