"""Where a window of ours opens so that it and the bar leave each other alone, and whether he is playing in it.

The bar stays above everything. A game under it would lose the part where the basket is, so the game gets the largest place that the bar leaves free, also when its answer makes the bar tall.
"""
import ctypes as c
import time
from ctypes import wintypes as w

from native import u

BEST = 900, 680         # as large as a small game wants to be, in Windows' units at 100 percent
GAP = 8
KEYS = 0x20, 0x0D, 0x25, 0x26, 0x27, 0x28, 0x41, 0x44           # Space, Enter, the arrows, A and D. No other key is looked at
IDLE = 5                # seconds without any of it, and he is not playing any more


def place(work, bar, scale=1.0):
    """The box (x, y, wide, high) for a window. work: the screen without the taskbar; bar: the most that the bar takes up there. All in real pixels, both as (x, y, wide, high)."""
    x, y, wide, high = work
    bx, by, bw, bh = bar
    gap = round(GAP * scale)
    free = [(x, y, wide, by - gap - y), (x, by + bh + gap, wide, y + high - by - bh - gap), (x, y, bx - gap - x, high), (bx + bw + gap, y, x + wide - bx - bw - gap, high)]        # above it, below, left, right
    def box(place):
        a, b, most, tall = place
        fw, fh = min(most, round(BEST[0] * scale)), min(tall, round(BEST[1] * scale))
        return a + (most - fw) // 2, b + (tall - fh) // 2, fw, fh
    return max(map(box, free), key=lambda q: min(q[2] / BEST[0], q[3] / BEST[1]))


def hits(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def where(window):
    r = w.RECT()
    return (r.left, r.top, r.right - r.left, r.bottom - r.top) if u.GetWindowRect(w.HWND(window), c.byref(r)) and not u.IsIconic(w.HWND(window)) else None


def put(window, box):
    """Without the keyboard and without changing which window lies on top. Twice, because Windows changes the size once more on a screen of another scale."""
    for _ in range(2):
        u.SetWindowPos(w.HWND(window), None, *box, 0x14)


def touched(window, mouse):
    """(does he play in this window right now, where the mouse is). A key that is down counts, a click in it, and the mouse that moves in it."""
    p = w.POINT()
    u.GetCursorPos(c.byref(p))
    if u.GetForegroundWindow() != window:
        return False, (p.x, p.y)
    box = where(window)
    over = box and box[0] <= p.x < box[0] + box[2] and box[1] <= p.y < box[1] + box[3]
    return any(u.GetAsyncKeyState(k) & 0x8001 for k in KEYS) or bool(over) and (bool(u.GetAsyncKeyState(1) & 0x8001) or mouse is not None and (p.x, p.y) != mouse), (p.x, p.y)


def follow(window, there, tell, look=touched, clock=time.monotonic, wait=time.sleep):
    """Tells (True) when he begins to play and (False) when he stops, for as long as there() says that the window is his game."""
    on, last, mouse = False, -99.0, None
    while there():
        does, at = look(window, mouse if on else None)          # moving the mouse goes on with a game, it does not begin one
        mouse = at
        if does:
            last = clock()
        if (clock() - last < IDLE) != on:
            on = not on
            tell(on)
        wait(.1)
    if on:
        tell(False)
