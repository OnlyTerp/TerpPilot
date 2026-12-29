"""Has anything changed in a window since it was read? Windows announces every change an app makes to what it shows, so a page
nobody announced a change on need not be read a second time. That matters: a very long page takes a second and more.

What is not announced: a part that only slides to another place. Fresh.recent allows for that.
"""
import collections
import ctypes as c
import queue
import threading
import time
from ctypes import wintypes as w

import native

u = c.WinDLL("user32", use_last_error=True)         # of its own: other parts give the same functions other types
HEARD = c.WINFUNCTYPE(None, w.HANDLE, w.DWORD, w.HWND, w.LONG, w.LONG, w.DWORD, w.DWORD)
u.SetWinEventHook.argtypes, u.SetWinEventHook.restype = [w.DWORD, w.DWORD, w.HMODULE, HEARD, w.DWORD, w.DWORD, w.DWORD], w.HANDLE
u.UnhookWinEvent.argtypes = [w.HANDLE]
u.GetAncestor.argtypes, u.GetAncestor.restype = [w.HWND, w.UINT], w.HWND
u.GetWindow.argtypes, u.GetWindow.restype = [w.HWND, w.UINT], w.HWND
u.GetWindowThreadProcessId.argtypes, u.GetWindowThreadProcessId.restype = [w.HWND, c.POINTER(w.DWORD)], w.DWORD
u.SendMessageTimeoutW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM, w.UINT, w.UINT, c.POINTER(c.c_size_t)]
u.PeekMessageW.argtypes = [c.POINTER(w.MSG), w.HWND, w.UINT, w.UINT, w.UINT]
IDLE = 60                                           # seconds nobody asked about a program: it is no longer listened to
JUST = .25                                          # seconds for which one reading does for everybody who is asked about the same words


def owner(hwnd):
    pid = w.DWORD()
    u.GetWindowThreadProcessId(hwnd, c.byref(pid))
    return pid.value


class Changes:
    """Counts what each window announces, on a thread of its own."""

    def __init__(self):
        self.count, self.last, self.hooks = {}, {}, {}      # by window; by window; by program: its hook, since when, last asked for
        self.asks, self.start, self.id = queue.SimpleQueue(), threading.Lock(), None
        self.serial, self.log = 0, collections.deque(maxlen=4096)
        self.vault = threading.Lock()
        self.woken = threading.Condition(self.vault)

    def heard(self, hook, event, hwnd, thing, child, thread, ms):
        if thing == -9:
            return                                  # only the mouse pointer
        top = hwnd and u.GetAncestor(hwnd, 2) or 0  # 0: a part that is gone already, so it can have been in any window
        now, targets = time.perf_counter(), []
        with self.vault:
            for _ in range(6):                      # and the windows it belongs to: a dialog or a browser's question is read together with the one behind it
                self.count[top] = self.count.get(top, 0) + 1
                self.last[top] = now
                targets.append((top, self.count[top]))
                top = top and u.GetWindow(top, 4)
                if not top:
                    break
            self.serial += 1
            self.log.append((self.serial, int(hwnd or 0), int(event), int(thing or 0), int(child or 0), tuple(targets), now))
            self.woken.notify_all()

    def listen(self, up):
        call, m = HEARD(self.heard), w.MSG()
        u.PeekMessageW(c.byref(m), None, 0, 0, 0)
        self.id = c.windll.kernel32.GetCurrentThreadId()
        up.set()
        while True:
            if self.asks.empty():                   # one that came while the queue was being emptied: its message is gone with the rest, so nothing would wake this up
                u.MsgWaitForMultipleObjectsEx(0, None, 10000, 0x4FF, 4)
            asked = []
            while not self.asks.empty():            # before the queue is emptied: what was announced before the question has to count
                asked.append(self.asks.get())
            while u.PeekMessageW(c.byref(m), None, 0, 0, 1):
                pass
            now = time.perf_counter()
            for pid, answer in asked:
                if pid not in self.hooks:
                    self.hooks[pid] = [u.SetWinEventHook(1, 0x7FFFFFFF, None, call, pid, 0, 0), now, now]
                self.hooks[pid][2] = now
                answer.set()
            for pid in [p for p, x in self.hooks.items() if now - x[2] > IDLE]:
                u.UnhookWinEvent(self.hooks.pop(pid)[0])

    def mark(self, hwnd):
        """Something that stays equal for as long as this window announces nothing. Nothing if that cannot be told."""
        with self.start:
            if self.id is None:
                up = threading.Event()
                threading.Thread(target=self.listen, args=(up,), daemon=True).start()
                up.wait(2)
        pid, out, answer = owner(hwnd), c.c_size_t(), threading.Event()
        # an answer from the window first: then whatever it was in the middle of is announced
        if not pid or not u.SendMessageTimeoutW(hwnd, 0, 0, 0, 2, 1500, c.byref(out)):
            return None
        self.asks.put((pid, answer))
        u.PostThreadMessageW(self.id, 0x8000, 0, 0)
        hook = answer.wait(.5) and self.hooks.get(pid)
        if not hook or not hook[0]:
            return None
        with self.vault:
            return hook[0], hook[1], self.count.get(hwnd, 0), self.count.get(0, 0)

    def since(self, hwnd, mark):
        """The announcements for this window after that mark, oldest first. None when that cannot be told."""
        if not mark or len(mark) < 3:
            return None
        want = mark[2]
        with self.vault:
            found = [e for e in self.log if any(t == hwnd and n > want for t, n in e[5])]
            first = min((n for e in self.log for t, n in e[5] if t == hwnd and n > want), default=None)
            if self.count.get(hwnd, 0) > want and (first != want + 1):
                return None                     # some announcements were dropped: read the whole window
            return found

    def wait(self, hwnd, mark, timeout):
        """Wait up to timeout for a new announcement for this window. True as soon as one came."""
        if not mark or len(mark) < 3 or timeout <= 0:
            return False
        want, gone, end = mark[2], mark[3] if len(mark) > 3 else None, time.perf_counter() + timeout
        with self.woken:
            while True:
                if self.count.get(hwnd, 0) > want or (gone is not None and self.count.get(0, 0) > gone):
                    return True
                left = end - time.perf_counter()
                if left <= 0:
                    return False
                self.woken.wait(left)

    def settled(self, hwnd, since, timeout=.06, quiet=.002):
        """Wait until the announcements after since have been quiet for quiet seconds, or timeout."""
        end = time.perf_counter() + timeout
        with self.woken:
            while True:
                last, now = max(self.last.get(hwnd, 0), self.last.get(0, 0)), time.perf_counter()
                if last >= since:
                    if now - last >= quiet:
                        return True
                    left = min(quiet - (now - last), end - now)
                else:
                    left = end - now
                if left <= 0:
                    return last >= since
                self.woken.wait(left)

    def quiet(self, hwnd):
        """For how many seconds it has announced nothing, as far as that is known."""
        hook = self.hooks.get(owner(hwnd))
        return time.perf_counter() - max(hook[1], self.last.get(hwnd, 0), self.last.get(0, 0)) if hook else 0


changes = Changes()


def frame_of(hwnd):
    box = w.RECT()
    u.GetWindowRect(w.HWND(hwnd), c.byref(box))
    return box.left, box.top, box.right, box.bottom


class Kept:
    """The last whole reading of one window, for whoever wants to know next."""
    windows = {}

    def __init__(self):
        self.last, self.before, self.stirred, self.fast, self.busy = None, None, 0.0, False, threading.RLock()       # the reading, what was read before the action now under way; when something was last done; one reader at a time

    @classmethod
    def of(cls, window_id):
        return cls.windows.get(window_id) or cls.windows.setdefault(window_id, cls())

    @staticmethod
    def forget():
        """The windows that are closed. Their last text would stay for as long as the app runs, and over days they add up."""
        for known in (*(x.windows for x in (Kept, *Kept.__subclasses__())), changes.count, changes.last):
            for hwnd in [x for x in list(known) if x and not u.IsWindow(w.HWND(x))]:
                known.pop(hwnd, None)


class Fresh:
    """What a page and any other window have in common here. The class that uses it says in "kept" what one reading consists of."""
    keeps = Kept
    TELL = {"CabinetWClass", "#32770"}          # Explorer and the usual dialogs, which announce everything as a page does. Others are read every time

    def sleeping(self, hwnd):
        return hasattr(self, "tap") and native.kind(hwnd) == "Chrome_WidgetWin_1" and not native.u.IsIconic(w.HWND(hwnd)) and native.covered(hwnd) and native.buried(hwnd)

    def now(self):
        if self.sleeping(self.at["window_id"]):
            with native.lit():                  # covered Chrome can report the old button even on a new reading, until it draws again
                time.sleep(.2)
        return time.perf_counter(), changes.mark(self.at["window_id"]), frame_of(self.at["window_id"])

    def keep(self, begun):
        """This reading, begun at that moment, is the one to go by. One made from the picture is not kept, nor one that something was done to meanwhile."""
        known = self.keeps.of(self.at["window_id"])
        known.fast = False
        known.last = None if self.blind or self.canvas or known.stirred > begun[0] else (*begun, time.perf_counter(), {k: getattr(self, k) for k in self.kept} | dict(rows=dict(self.rows)))

    def recent(self, old=4):
        """The same as read(), but a window that announced no change since it was last read is not read again.
        A part that only slides somewhere else is not announced. So not soon after something was done here, and never for long."""
        if not self.still(old):
            with self.keeps.of(self.at["window_id"]).busy:      # perhaps somebody is just reading it
                if not self.still(old):
                    return self.read()
        return self

    def still(self, old):
        """Takes over the last reading, if it holds for what the window shows now."""
        hwnd = self.at["window_id"]
        known = self.keeps.of(hwnd)
        last = known.last
        if not last:
            return False
        begun, mark, place, done, was = last
        now, calm = time.perf_counter(), begun - known.stirred > 1.2
        if known.stirred > begun or (now - begun > old if calm else now - done > .3) or not mark or place != frame_of(hwnd) or changes.mark(hwnd) != mark or self.sleeping(hwnd):
            return False
        if not self.holds_still(was) or known.stirred > begun:      # the second: something was done to it while it was asked, which can take a moment
            return False
        self.__dict__.update(was, rows=dict(was["rows"]))
        return True

    def lately(self):
        """Did this very object read its window just now, and was nothing done there since? The rules for short commands look first, and when they find nothing the brain is told of the same window:
        reading all of it a second time took 0.13 s in an ordinary program, and showed the same. A window that announces its changes is asked whether there were any, see recent(), unless they never end."""
        hwnd = self.at["window_id"]
        known = self.keeps.of(hwnd)
        last = known.last
        return bool(last and last[4]["labels"] is getattr(self, "labels", None) and last[0] > known.stirred and time.perf_counter() - last[3] < JUST and not getattr(self, "old", False) and self.read_out
                    and last[2] == frame_of(hwnd) and (not hasattr(self, "tap") or last[1] is None or self.up()) and not self.sleeping(hwnd) and self.holds_still(last[4]))

    def up(self):
        """Is it certain that what changes here changes by itself?"""
        return False

    def holds_still(self, was):
        return True

    def stir(self):
        """Something is being done to this window, so what was read before does not count any more."""
        known = self.keeps.of(self.at["window_id"])
        if known.last is not None:
            known.before = known.last
        known.fast, known.last, known.stirred = False, None, time.perf_counter()

    def settle_events(self, wait=.06, quiet=.002):
        """Wait for the window's announcements after the last action to quiet down, up to wait."""
        return changes.settled(self.at["window_id"], time.perf_counter() - max(0, wait), wait, quiet)
