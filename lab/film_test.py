"""Does stage.film tell a full screen app from everything else? Its own plain windows on the hidden desktop.
    TERPPILOT_LAB=bar python lab/aside.py lab/film_test.py"""
if __name__ == "__main__": import testpc; testpc.only()          # it opens windows
from here import LAB, ROOT, SCRATCH
import ctypes, sys, time
sys.path[:0] = [ROOT, LAB]
from ctypes import wintypes as w
import stage
u = ctypes.windll.user32; u.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)); u.CreateWindowExW.restype = ctypes.c_void_p; failed = []


def window(style, x, y, wide, high, kind="STATIC"):         # a hidden desktop has no window in front, so the test says which one it is
    return u.CreateWindowExW(0, kind, "film", style | 0x10000000, x, y, wide, high, None, None, None, None)


def check(name, ok, more=""): print(("ok    " if ok else "FAIL  ") + name, more, flush=True); ok or failed.append(name)


W, H = u.GetSystemMetrics(0), u.GetSystemMetrics(1); POPUP, FRAME = 0x80000000, 0x00CF0000
check("nothing open: no film", stage.film() is None, stage.film())
a = window(POPUP, 0, 0, W, H); f = stage.film(None, a); check("a window without edges over the whole screen is one", f and f[0] == a and f[1] == dict(x=0, y=0, w=W, h=H), f)
t = time.perf_counter(); [stage.film(f, a) for _ in range(500)]; print(f"      one look takes {(time.perf_counter() - t) * 2:.3f} ms")
b = window(POPUP, 100, 100, W // 2, H // 2); check("another window in front on that screen: no film", stage.film(f, b) is None)
u.DestroyWindow(w.HWND(b)); check("and again when it is gone", stage.film(None, a) == f)
if u.GetSystemMetrics(80) > 1:
    x = -200 if u.GetSystemMetrics(76) < 0 else W + 50; c = window(POPUP, x, 200, 100, 100); check("he works on the other screen: the film goes on", stage.film(f, c) == f); u.DestroyWindow(w.HWND(c))
u.DestroyWindow(w.HWND(a)); P = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
class Kind(ctypes.Structure): _fields_ = [("style", w.UINT), ("proc", P), ("a", ctypes.c_int), ("b", ctypes.c_int), ("inst", w.HINSTANCE), ("icon", w.HANDLE), ("cursor", w.HANDLE), ("brush", w.HANDLE), ("menu", w.LPCWSTR), ("name", w.LPCWSTR)]
u.DefWindowProcW.argtypes = (w.HWND, w.UINT, w.WPARAM, w.LPARAM); u.DefWindowProcW.restype = ctypes.c_ssize_t; proc = P(lambda *m: u.DefWindowProcW(*m))
k = Kind(proc=proc, name="XamlExplorerHostIslandWindow"); u.RegisterClassW(ctypes.byref(k)); s = window(POPUP, 0, 0, W, H, k.name); check("Alt+Tab covers the whole screen and is no film", s and stage.film(None, s) is None, s); u.DestroyWindow(w.HWND(s))
d = window(FRAME, 0, 0, W, H); check("a window with a frame, as big: only maximised", stage.film(f, d) is None); u.DestroyWindow(w.HWND(d))
print("FAILED: " + ", ".join(failed) if failed else "film: all good"); sys.exit(bool(failed))
