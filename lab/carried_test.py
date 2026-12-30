"""A long text arrives whole and once, with its line breaks where they belong.
    python lab/carried_test.py           Windows' own box is played"""
import contextlib, sys, types
from pathlib import Path
from unittest.mock import patch
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import deaf, pilot
good = []


def check(name, saw, want):
    good.append(saw == want); print("PASS" if good[-1] else "FAIL", name, "" if good[-1] else f"| saw {str(saw)[:400]!r}, wanted {str(want)[:400]!r}", flush=True)


class Box:
    """Windows' own text box, as far as typing goes. The driver hands it letters as letters, and the line break as a key: what Windows makes of that comes in behind the letters that still wait."""
    def __init__(self, takes=True): self.text, self.takes, self.cursor, self.calls, self.at = "", takes, 7, 0, None
    def SendMessageTimeoutW(self, h, message, x, *_): self.text += chr(x) if self.takes else ""; return 1
    IsWindowEnabled = staticmethod(lambda h: True)
    def driver(self, window, tool, text, **_):
        late, out = "", ""
        for i, ch in enumerate(text):
            if ch in "\r\n\t": late += ch
            else:
                out += ch
                if late and (len(out) % 6 == 0): out, late = out + late, ""
        self.calls += 1; self.text += out + late; return dict(ok=True, ms=1, text="", back=None)


TEXT = "[1] night ship Köln, “it's” 🙂.\n\t[2] wood and a lamp.\n\n[3] " + "sea harbor letters " * 30 + "\n- the end"


def typed(box, text, halt=None, known=True):
    """What pilot.type_out() makes of it."""
    p = types.SimpleNamespace(send=box.driver, check=halt or (lambda: None), knob=pilot.TerpPilot.knob); real = getattr(deaf, "gaming")
    more = dict(box=lambda h: 7 if known else None) if hasattr(deaf, "box") else {}
    with patch.multiple(deaf, u=box, knobs=types.SimpleNamespace(send=lambda h, m, **k: len(box.text), children=lambda h: [], COMError=OSError), way=lambda h, w: None, **more), \
            patch.multiple(deaf.chords, focus=lambda h: box.cursor, awake=lambda h: True), patch.object(pilot.native, "kind", lambda h: "Notepad"), patch.object(real, "closed", lambda h: ""):
        return pilot.TerpPilot.type_out(p, types.SimpleNamespace(at=dict(window_id=5)), text)


def notepad():
    b = Box(); r = typed(b, TEXT); units = b.text.encode("utf-16-le", "surrogatepass").decode("utf-16-le").replace("\r", "\n")
    check("every line break is where it belongs, and nothing comes twice", (r["ok"], units), (True, TEXT))
    b = Box(takes=False); r = typed(b, "Hello there."); check("a box that takes nothing that way gets it from the driver, once", (r["ok"], b.calls, b.text), (True, 1, "Hello there."))
    b = Box(); r = typed(b, "Hello there.", known=False); check("so does a window without such a box", (r["ok"], b.calls), (True, 1))
    b = Box(); asked = []
    def halt():
        asked.append(1)
        if len(b.text) > 100: raise ZeroDivisionError
    with contextlib.suppress(ZeroDivisionError): typed(b, TEXT, halt)
    check("a stop holds within sixteen letters", 100 < len(b.text) <= 118, True)
    b = Box()
    def leaves():
        if len(b.text) > 40: b.cursor = 8
    r = typed(b, TEXT, leaves); check("he clicks into another box of that window: it stops there and says so", (r["ok"], "another box" in r["text"], len(b.text) < 80), (False, True, True))


notepad()
print(f"{sum(good)}/{len(good)}"); sys.exit(not all(good))
