"""Keeps a page scrolling by itself until he says stop. Many tiny turns of the wheel, sent to that window only, so his own mouse stays free."""
import sys
import threading
import time

if sys.platform == "win32":
    from native import u, w

PACE, STEP = 150, 1.6                   # points a second on the page, and how much "faster" is
SLOWEST, FASTEST, LONGEST = 40, 1600, 20 * 60


class Roll:
    def __init__(self, over=lambda why: None):
        self.over, self.on, self.starts, self.pace, self.way = over, False, 0, PACE, "down"

    def start(self, page, way="down", how=None):
        """Begins, and makes sure the page moves. While it is already moving, only the direction or the speed changes."""
        if sys.platform != "win32":
            raise RuntimeError("continuous scrolling is not supported on macOS yet")
        self.pace = self.pace if self.on else PACE
        if how:
            self.change(how)
        if self.on and way == self.way:
            return
        self.stop()
        if not page.doc:
            page.steady()
        box = page.doc.CurrentBoundingRectangle if page.doc else None
        if not box or box.right <= box.left:
            raise RuntimeError("there is no page here to scroll")
        spot = ((box.top + int(.6 * (box.bottom - box.top))) & 0xFFFF) << 16 | ((box.left + box.right) // 2) & 0xFFFF
        mark = lambda: [(r["id"], r["at"][1]) for r in page.steady().body[:80]]
        before = mark()
        self.on, self.way, self.starts = True, way, self.starts + 1
        threading.Thread(target=self.run, args=(page, spot, -1 if way == "down" else 1, self.starts), daemon=True).start()
        end = time.perf_counter() + 1.5
        while time.perf_counter() < end and self.on:
            time.sleep(.05)
            if mark() != before:
                return
        self.stop()
        raise RuntimeError("it does not scroll any further that way")

    def change(self, how):
        self.pace = max(SLOWEST, min(FASTEST, self.pace * STEP if how == "faster" else self.pace / STEP))

    def stop(self):
        was, self.on = self.on, False
        return was

    def run(self, page, spot, sign, mine):
        import page as pages
        hwnd = page.at["window_id"]
        shown = lambda: next((t["id"] for t in pages.tabs(hwnd) if t["selected"]), None)
        tab, begun = shown(), time.perf_counter()
        last, owed, looked, ended = begun, 0.0, begun, None

        def why_not(now):                       # he went to another tab, or the page is over: then this is done
            nonlocal ended
            if not u.IsWindow(w.HWND(hwnd)) or u.IsIconic(w.HWND(hwnd)) or shown() != tab:
                return "the page is no longer showing"
            if now - begun > LONGEST:
                return "it has been going for twenty minutes"
            at = pages.depth(page.doc)
            ended = (ended or now) if at is not None and (at > 99.5 if sign < 0 else at < .5) else None
            return "that is the end of the page" if ended and now - ended > 6 else None         # some pages load more when the end comes near
        while self.on and self.starts == mine:
            time.sleep(.012)
            now = time.perf_counter()
            passed, last = min(now - last, .05), now
            if now - looked > .5:
                looked, why = now, why_not(now)
                if why and self.starts == mine:
                    self.on = False
                    return self.over(why)
            if (u.GetAsyncKeyState(0x11) | u.GetAsyncKeyState(0x10)) & 0x8000:
                continue                        # with ctrl the wheel zooms, with shift it goes sideways; he is pressing one of them
            owed += self.pace * 1.2 * passed            # 120 on the wheel are 100 points on the page
            if owed >= 2 and self.on and self.starts == mine:
                u.PostMessageW(w.HWND(hwnd), 0x20A, (int(sign * int(owed)) & 0xFFFF) << 16, spot)
                owed -= int(owed)
