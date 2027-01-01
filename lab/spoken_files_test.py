"""Files in the folder in front, by the names people say: nobody says a hyphen, and "the oldest one" is no name. python lab/spoken_files_test.py"""
import ctypes
import os
import sys
import tempfile
from ctypes import wintypes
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
        """The files that go to the bin after a yes, or None: the brain looks at the window and asks."""
        s.host = Fake(hummed=text, order=text)
        step = s.quick(text.lower(), window)
        if not isinstance(step, system.ExplorerFiles):
            return step
        return [os.path.basename(p) for p in step.resolve()]
    for text, want in (("Delete demo recording.", ["demo-recording.mp4"]), ("Delete the demo recording.", ["demo-recording.mp4"]), ("Delete level art v2.", ["Level_Art_v2.psd"]),
                       ("Delete the old build file.", ["old build.zip"]), ("Delete old build.zip", ["old build.zip"]), ("Delete save file.", ["save file.dat"]),
                       ("Delete demo recording and old build.", ["demo-recording.mp4", "old build.zip"]), ("Delete notes.", ["notes.txt"]),
                       ("Delete mix tape.", None), ("Delete the oldest recording.", None), ("Delete demo recording and the oldest one.", None),
                       ("Delete the setup file.", ["setup-new.exe"]), ("Delete the old setup file.", None), ("Delete the new setup file.", ["setup-new.exe"]), ("Delete the new backup.", None), ("Delete the old backup.", ["backup-old.zip"]),
                       ("Delete all the pictures.", ["Boat.PNG", "lamp.jpg"]), ("Delete all the screenshots.", None)):
        got = goes(text)
        check(text, got == want, got)

# ---- an ending that stands in the box already is not typed again, in a real box of Windows that nobody sees
user = ctypes.WinDLL("user32")
user.CreateWindowExW.restype, user.CreateWindowExW.argtypes = wintypes.HWND, [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, *[ctypes.c_int] * 4, wintypes.HWND, wintypes.HANDLE, wintypes.HANDLE, ctypes.c_void_p]
user.SendMessageW.argtypes, user.DestroyWindow.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t], [wintypes.HWND]


class Focused:
    """user32, where this box has the keyboard."""
    def __init__(self, box): self.box = box
    def __getattr__(self, name): return getattr(was, name)
    def GetGUIThreadInfo(self, thread, info): info._obj.focus = self.box; return 1


was, carry.folders = carry.u, lambda quick=False: []
for old, text, want in (("letter.txt", "notes.txt", "notes"), ("\U0001f389 party.txt", "notes.txt", "notes"), ("\U0001f389\U0001f382 party.txt", "\U0001f388 cake.txt", "\U0001f388 cake"), ("\U0001f389 party.txt", "notes", "notes"), ("\U0001f389 party.txt", "notes.md", "notes.md")):
    box = user.CreateWindowExW(0, "EDIT", old, 0x80000000, 0, 0, 200, 20, None, None, None, None)
    user.SendMessageW(box, 0xB1, 0, len(old[:-4].encode("utf-16-le")) // 2)          # marked as File Explorer does it: all but the ending
    carry.u, carry.renaming = Focused(box), lambda h: (old, old)
    try:
        got = carry.new_name(7, text, False)[0]
    finally:
        carry.u = was; user.DestroyWindow(box)
    check(f"rename {ascii(old)} to {ascii(text)}", got == want, ascii(got))
print("spoken files:", "all good" if not bad else f"{bad} wrong")
sys.exit(bool(bad))
