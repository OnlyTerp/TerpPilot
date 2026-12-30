"""pickers.py: which of Windows' own windows are for choosing a file, and which are not. Find, Replace, Font, Print and Run are opened for real, on the hidden desktop.

    TERPPILOT_LAB=boxes python lab/aside.py lab/boxes_test.py
"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
import ctypes as c, os, sys, threading, time
from ctypes import wintypes as w
from pathlib import Path
TOP = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(TOP / "src"), str(TOP)]; sys.stdout.reconfigure(encoding="utf-8")
import native, pickers
if not os.environ.get("TERPPILOT_LAB"): sys.exit("run this through lab/aside.py")
u, dlg, sh, keep, bad = c.windll.user32, c.windll.comdlg32, c.windll.shell32, [], []
class FR(c.Structure): _fields_ = [("size", w.DWORD), ("owner", w.HWND), ("inst", w.HINSTANCE), ("flags", w.DWORD), ("find", w.LPWSTR), ("put", w.LPWSTR), ("a", w.WORD), ("b", w.WORD), ("data", w.LPARAM), ("hook", c.c_void_p), ("name", w.LPCWSTR)]
class CF(c.Structure): _fields_ = [("size", w.DWORD), ("owner", w.HWND), ("dc", w.HDC), ("font", c.c_void_p), ("points", c.c_int), ("flags", w.DWORD), ("rgb", w.DWORD), ("data", w.LPARAM), ("hook", c.c_void_p), ("name", w.LPCWSTR), ("inst", w.HINSTANCE), ("style", w.LPWSTR), ("type", w.WORD), ("gap", w.WORD), ("least", c.c_int), ("most", c.c_int)]
class PG(c.Structure): _fields_ = [("a", w.DWORD), ("b", w.DWORD)]
class PX(c.Structure): _fields_ = [("size", w.DWORD), ("owner", w.HWND), ("mode", w.HGLOBAL), ("names", w.HGLOBAL), ("dc", w.HDC), ("flags", w.DWORD), ("flags2", w.DWORD), ("out", w.DWORD), ("n", w.DWORD), ("most_n", w.DWORD), ("pages", c.POINTER(PG)), ("least", w.DWORD), ("most", w.DWORD), ("copies", w.DWORD),
                                   ("inst", w.HINSTANCE), ("name", w.LPCWSTR), ("back", c.c_void_p), ("n_sheets", w.DWORD), ("sheets", c.c_void_p), ("first", w.DWORD), ("result", w.DWORD)]


def owner():
    return u.CreateWindowExW(0, "STATIC", "owner", 0x10CF0000, 50, 50, 500, 400, None, None, None, None)


def find(call):
    b, r = c.create_unicode_buffer("oats", 80), c.create_unicode_buffer("", 80); f = FR(c.sizeof(FR), owner(), None, 0, c.cast(b, w.LPWSTR), c.cast(r, w.LPWSTR), 80, 80, 0, None, None); keep.append((b, r, f))
    call.restype = w.HWND; call(c.byref(f)); m = w.MSG()
    while u.GetMessageW(c.byref(m), None, 0, 0) > 0: u.DispatchMessageW(c.byref(m))


def font():
    lf = (c.c_byte * 92)(); f = CF(c.sizeof(CF), owner(), None, c.cast(lf, c.c_void_p), 0, 1); dlg.ChooseFontW(c.byref(f))


def printer():              # it is closed again, so nothing is printed
    c.windll.ole32.CoInitialize(None); r = (PG * 4)(); p = PX(c.sizeof(PX), owner()); p.most_n, p.pages, p.least, p.most, p.copies, p.first = 4, r, 1, 9, 1, 0xFFFFFFFF; dlg.PrintDlgExW(c.byref(p))


def there():
    for h in pickers.tops():
        pid = w.DWORD(); u.GetWindowThreadProcessId(h, c.byref(pid))
        if pid.value == os.getpid(): return h


for name, make in dict(Find=lambda: find(dlg.FindTextW), Replace=lambda: find(dlg.ReplaceTextW), Font=font, Print=printer, Run=lambda: sh[61](owner(), None, None, None, None, 0)).items():
    threading.Thread(target=make, daemon=True).start(); end = time.time() + 12
    while not (h := there()) and time.time() < end: time.sleep(.05)
    got = [pickers.file_window(h) for _ in range(20) if not time.sleep(.05)] if h else []         # also while it is still coming up
    boxes = []; h and u.EnumChildWindows(h, native.PROC(lambda x, _: boxes.append(u.GetDlgCtrlID(x)) or True), 0)
    ok = h and not any(got) and (name == "Font" or {pickers.SAVE_NAME, pickers.FOLDER} & set(boxes))
    print("PASS" if ok else "FAIL" if h else "LEFT OUT", f"the window {name} is none for choosing a file", "" if ok else (h, [x.kind for x in got if x][:1], boxes[:20]), flush=True); ok or not h and name == "Print" or bad.append(name)          # a PC without a printer has no such window
    h and (u.PostMessageW(h, 0x111, 2, 0), time.sleep(.5))
print("all good" if not bad else f"not so: {bad}", flush=True); os._exit(bool(bad))
