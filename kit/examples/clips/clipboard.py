"""The Windows clipboard, only for texts. What a program marks as private, as password managers do, is never read."""
import ctypes as c
import time
from ctypes import wintypes as w

u, k = c.WinDLL("user32"), c.WinDLL("kernel32")
P = c.c_void_p
for f, takes, gives in ((u.OpenClipboard, [P], w.BOOL), (u.GetClipboardData, [w.UINT], P), (u.SetClipboardData, [w.UINT, P], P), (k.GlobalLock, [P], P), (k.GlobalUnlock, [P], w.BOOL), (k.GlobalSize, [P], c.c_size_t),
                        (k.GlobalAlloc, [w.UINT, c.c_size_t], P), (k.GlobalFree, [P], P), (u.DestroyWindow, [P], w.BOOL),
                        (u.CreateWindowExW, [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, c.c_int, c.c_int, c.c_int, c.c_int, P, P, P, P], P)):
    f.argtypes, f.restype = takes, gives
TEXT = 13
SHY = [u.RegisterClipboardFormatW(x) for x in ("ExcludeClipboardContentFromMonitorProcessing", "Clipboard Viewer Ignore")]
MAY = u.RegisterClipboardFormatW("CanIncludeInClipboardHistory")       # holds a 0 when it may not be kept
turn = u.GetClipboardSequenceNumber             # another number after every copy, and asking costs nothing


def held(window=None):
    for _ in range(30):                         # another program may have it open for a moment
        if u.OpenClipboard(window):
            return
        time.sleep(.01)
    raise RuntimeError("another program is holding the clipboard")


def data(kind):
    h = u.GetClipboardData(kind)
    p = h and k.GlobalLock(h)
    if not p:
        return b""
    try:
        return c.string_at(p, k.GlobalSize(h))
    finally:
        k.GlobalUnlock(h)


def read():
    """The text on it. "" when there is none, None when it is private."""
    held()
    try:
        if any(map(u.IsClipboardFormatAvailable, SHY)) or u.IsClipboardFormatAvailable(MAY) and not any(data(MAY)[:4]):
            return None
        return data(TEXT).decode("utf-16-le", "replace").split("\0")[0]
    finally:
        u.CloseClipboard()


def put(text):
    raw = text.encode("utf-16-le", "surrogatepass") + b"\0\0"
    me = u.CreateWindowExW(0, "STATIC", "", 0, 0, 0, 0, 0, -3, None, None, None)       # Windows wants an owner. This one is never seen
    try:
        held(me)
        try:
            u.EmptyClipboard()
            h = k.GlobalAlloc(2, len(raw))
            c.memmove(k.GlobalLock(h), raw, len(raw))
            k.GlobalUnlock(h)
            if not u.SetClipboardData(TEXT, h):
                k.GlobalFree(h)
        finally:
            u.CloseClipboard()
    finally:
        u.DestroyWindow(me)
    if read() != text:
        raise RuntimeError("Windows did not take it onto the clipboard")
