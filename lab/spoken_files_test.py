"""Files in the folder in front, by the names people say: nobody says a hyphen, and "the oldest one" is no name. python lab/spoken_files_test.py"""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as Fake

ROOT = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(ROOT), str(ROOT / "src")]
import carry
import native
import system

bad = 0


def check(name, ok, more=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, more if not ok else "")


with tempfile.TemporaryDirectory() as d:
    d = os.path.realpath(d)
    for name in ("demo-recording.mp4", "Level_Art_v2.psd", "old build.zip", "save file.dat", "notes.txt", "notes-.txt", "mix-tape.wav", "mix_tape.wav", "setup-new.exe", "backup-old.zip", "lamp.jpg", "Boat.PNG"):
        Path(d, name).write_text("x")
    carry.shows, carry.renaming, native.kind = lambda h, *a, **k: (d, []), lambda h: False, lambda h: "CabinetWClass"
    system.u = Fake(IsWindowEnabled=lambda h: True)
    s = system.System.__new__(system.System)
    window = Fake(app="explorer.exe", at=dict(window_id=7))

    def goes(text):
        """The files that go to the bin after a yes, "asks" if he has to say which, or None: the brain looks at the window."""
        s.host = Fake(hummed=text, order=text)
        step = s.quick(text.lower(), window)
        if not isinstance(step, system.ExplorerFiles):
            return step
        try:
            return [os.path.basename(p) for p in step.resolve()]
        except system.Trouble:
            return "asks"
    for text, want in (("Delete demo recording.", ["demo-recording.mp4"]), ("Delete the demo recording.", ["demo-recording.mp4"]), ("Delete level art v2.", ["Level_Art_v2.psd"]),
                       ("Delete the old build file.", ["old build.zip"]), ("Delete old build.zip", ["old build.zip"]), ("Delete save file.", ["save file.dat"]),
                       ("Delete demo recording and old build.", ["demo-recording.mp4", "old build.zip"]), ("Delete notes.", ["notes.txt"]),
                       ("Delete mix tape.", "asks"), ("Delete the oldest recording.", None), ("Delete demo recording and the oldest one.", "asks"),
                       ("Delete the setup file.", ["setup-new.exe"]), ("Delete the old setup file.", None), ("Delete the new setup file.", ["setup-new.exe"]), ("Delete the new backup.", None), ("Delete the old backup.", ["backup-old.zip"]),
                       ("Delete all the pictures.", ["Boat.PNG", "lamp.jpg"]), ("Delete all the screenshots.", None)):
        got = goes(text)
        check(text, got == want, got)
print("spoken files:", "all good" if not bad else f"{bad} wrong")
sys.exit(bool(bad))
