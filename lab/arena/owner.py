"""The owner of the PC, played by a script: he types into his own pad, copies and pastes a word of his, and moves his mouse, all with real input. What he sends carries a mark, so that every program knows his keys."""
import ctypes, random, threading, time
from ctypes import wintypes as w
u = ctypes.WinDLL("user32", use_last_error=True); MARK = 0x0E44E2
class Key(ctypes.Structure): _fields_ = [("vk", w.WORD), ("scan", w.WORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]
class Mouse(ctypes.Structure): _fields_ = [("x", w.LONG), ("y", w.LONG), ("data", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD), ("extra", ctypes.c_size_t)]
class Both(ctypes.Union): _fields_ = [("key", Key), ("mouse", Mouse)]
class Input(ctypes.Structure): _fields_ = [("kind", w.DWORD), ("both", Both)]
u.GetForegroundWindow.restype = ctypes.c_void_p; WORDS = "today the garden needs water and bread from the corner shop then call the school about friday lunch".split()


def send(*some):
    a = (Input * len(some))(*some); return u.SendInput(len(some), a, ctypes.sizeof(Input))
def key(vk, up=False, scan=0): return Input(1, Both(key=Key(vk, scan, (2 if up else 0) | (4 if scan else 0), 0, MARK)))
def char(c): send(key(0, scan=ord(c)), key(0, True, ord(c)))
def chord(*vks): send(*(key(v) for v in vks), *(key(v, True) for v in reversed(vks)))
def move(x, y): send(Input(0, Both(mouse=Mouse(int(x * 65536 / u.GetSystemMetrics(0)) + 1, int(y * 65536 / u.GetSystemMetrics(1)) + 1, 0, 0x8001, 0, MARK))))
def click(): send(Input(0, Both(mouse=Mouse(0, 0, 0, 2, 0, MARK))), Input(0, Both(mouse=Mouse(0, 0, 0, 4, 0, MARK))))
def place(): p = w.POINT(); u.GetCursorPos(ctypes.byref(p)); return p.x, p.y


class Owner:
    """works: does he type and move, or does he only look on? pad: the window that is his."""
    def __init__(self, pad, works=True, seed=1):
        self.busy = False; self.pad, self.works, self.r = pad, works, random.Random(seed); self.typed, self.on, self.moves, self.pulled, self.away, self.clicks, self.at, self.lost_since = "", True, 0, 0, 0.0, 0, None, None; self.gate = threading.Lock(); self.fronts = []
        self.home(); self.threads = [threading.Thread(target=self.watch, daemon=True)] + [threading.Thread(target=self.work, daemon=True)] * works; [t.start() for t in self.threads]
    def front(self): return (u.GetForegroundWindow() or 0) == self.pad
    def go(self, x, y):
        with self.gate: self.at = (x, y); move(x, y); self.at = place()
        self.moves += 1
    def home(self):
        r = w.RECT(); u.GetWindowRect(ctypes.c_void_p(self.pad), ctypes.byref(r)); x, y = (r.left + r.right) // 2, r.bottom - 60; [u.SetWindowPos(ctypes.c_void_p(self.pad), ctypes.c_void_p(z), 0, 0, 0, 0, 0x13) for z in (-1, -2)]; time.sleep(.05); self.go(x, y); click(); self.clicks += 1; time.sleep(.15); chord(0x11, 0x23)
        if not self.front(): u.SetForegroundWindow(ctypes.c_void_p(self.pad)); time.sleep(.1)
    def visit(self, hwnd, words="mine now "):
        """He goes to another window for a moment, clicks into it and types there."""
        self.busy = True; time.sleep(.2); r = w.RECT(); u.GetWindowRect(ctypes.c_void_p(hwnd), ctypes.byref(r)); [u.SetWindowPos(ctypes.c_void_p(hwnd), ctypes.c_void_p(z), 0, 0, 0, 0, 0x13) for z in (-1, -2)]; self.go((r.left + r.right) // 2, r.top + 12); click(); time.sleep(.2)
        for c in words: char(c); time.sleep(.12)
        self.busy = False
    def watch(self):
        last = time.perf_counter(); name = ctypes.create_unicode_buffer(99)
        while self.on:
            time.sleep(.01); now = time.perf_counter()
            with self.gate:
                if self.at and place() != self.at: self.pulled += 1; self.at = place()          # somebody else moved his mouse
            if not self.front():
                if self.lost_since is None: u.GetWindowTextW(ctypes.c_void_p(u.GetForegroundWindow()), name, 99); self.fronts.append((time.time_ns() / 1e6, name.value))
                self.away += now - last; self.lost_since = self.lost_since or now
            else: self.lost_since = None
            last = now
    def work(self):
        while self.on:
            if self.busy: time.sleep(.1); continue
            word = self.r.choice(WORDS)
            for c in word + " ":
                if not self.on: return
                char(c); self.typed += c; time.sleep(self.r.uniform(.05, .16))
            if self.lost_since and time.perf_counter() - self.lost_since > 1.2: self.home()          # he notices that his window is not in front and clicks into it
            if self.r.random() < .15:          # he copies the word he wrote and pastes it
                chord(0x11, 0x10, 0x25); chord(0x11, 0x43); time.sleep(.25); chord(0x23); time.sleep(self.r.uniform(.1, 1)); chord(0x11, 0x56); self.typed += word + " "; time.sleep(.2)
            if self.r.random() < .3:
                x, y = place()
                for _ in range(20): x = min(1240, max(20, x + self.r.randint(-25, 25))); y = min(760, max(20, y + self.r.randint(-18, 18))); self.go(x, y); time.sleep(.012)
    def stop(self): self.on = False; [t.join(3) for t in self.threads]; time.sleep(.3)
    def lines(self): return dict(typed=len(self.typed), moves=self.moves, pulled=self.pulled, away_ms=round(1000 * self.away), came_up=[t for _, t in self.fronts][:12])
