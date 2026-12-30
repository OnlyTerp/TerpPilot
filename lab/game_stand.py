"""A stand-in for a game, and a plain window beside it. Every key, press and question that reaches the window goes into a file, one line each.
    pythonw lab/game_stand.py game LOG       fills the screen and plays silence, so that Windows' volume mixer knows it
    python lab/game_stand.py notes LOG       a small window with a box and a button"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
import ctypes, io, sys, wave
from ctypes import wintypes as w
KIND, LOG = sys.argv[1:3]; u = ctypes.windll.user32; u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)); u.CreateWindowExW.restype = ctypes.c_void_p
P = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM); u.DefWindowProcW.argtypes, u.DefWindowProcW.restype = (w.HWND, w.UINT, w.WPARAM, w.LPARAM), ctypes.c_ssize_t
SEEN = {*range(0x100, 0x10A), *range(0x201, 0x20F), 0x3D, 0x111, 0x319, 0x10}


def heard(h, m, a, b):
    if m in SEEN: open(LOG, "a").write(f"{m:#x} {a}\n")
    if m == 2: u.PostQuitMessage(0)
    return u.DefWindowProcW(h, m, a, b)


class Kind(ctypes.Structure): _fields_ = [("style", w.UINT), ("proc", P), ("a", ctypes.c_int), ("b", ctypes.c_int), ("inst", w.HINSTANCE), ("icon", w.HANDLE), ("cursor", w.HANDLE), ("brush", w.HANDLE), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]
proc = P(heard); k = Kind(proc=proc, name="Stand", brush=6); u.RegisterClassW(ctypes.byref(k))
if KIND == "game":
    top = u.CreateWindowExW(0, "Stand", "Stand-in Quest", 0x90000000, 0, 0, u.GetSystemMetrics(0), u.GetSystemMetrics(1), None, None, None, None)
    import winsound
    b = io.BytesIO(); f = wave.open(b, "wb"); f.setnchannels(2); f.setsampwidth(2); f.setframerate(48000); f.writeframes(bytes(48000 * 4)); f.close()
    open(LOG + ".wav", "wb").write(b.getvalue()); winsound.PlaySound(LOG + ".wav", winsound.SND_FILENAME | winsound.SND_LOOP | winsound.SND_ASYNC)
else:
    top = u.CreateWindowExW(0, "Stand", "Practice notes", 0x10CF0000, 60, 60, 420, 220, None, None, None, None)
    u.CreateWindowExW(0, "EDIT", "", 0x50810000, 20, 20, 300, 28, ctypes.c_void_p(top), ctypes.c_void_p(7), None, None); u.CreateWindowExW(0, "BUTTON", "Keep", 0x50010000, 20, 70, 100, 30, ctypes.c_void_p(top), ctypes.c_void_p(8), None, None)
m = w.MSG()
while u.GetMessageW(ctypes.byref(m), None, 0, 0) > 0: u.TranslateMessage(ctypes.byref(m)); u.DispatchMessageW(ctypes.byref(m))
