"""How soon is it seen that a text has arrived in a box, or that a tab is gone? And never before all of it is so. A clock and a page made up here: no window.

    python lab/glimpse_test.py"""
from here import LAB, ROOT, SCRATCH
import sys, types; sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import page
from pilot import Stop
bad, n, clock = 0, 0, [0.0]
page.time = types.SimpleNamespace(perf_counter=lambda: clock[0], sleep=lambda s: clock.__setitem__(0, clock[0] + s))


def check(what, ok, more=""):
    global bad, n
    n += 1; bad += not ok; print("ok   " if ok else "WRONG", what, more)


class Box(page.Page):
    """A box in which a letter shows so many seconds after it was typed, one every two thousandths of a second, up to a certain one."""
    def __init__(self, late, had="", most=999): self.late, self.had, self.most, self.typed, self.options, self.at = late, had, most, None, {}, dict(window_id=1); self.arrived_at = None
    def shown(self):
        if self.typed is None: return self.had
        text, at, before = self.typed; k = min(self.most, len(text), max(0, int((clock[0] - at - self.late) / .002 + 1e-6))); return before + text[:k]
    def value_of(self, r): return self.shown()
    def write(self, text, many, more=False): self.typed = (text, clock[0], self.had if self.adding else ""); self.arrived_at = clock[0] + self.late + .002 * len(text)
    def chord(self, keys): pass
    def tap(self, *a, **k): pass
    def reach(self, r): return 1, 1
    def lines(self, r): return False
    def pictures(self, r): return 0
    def mark(self, r, had, again=False): pass
    def elsewhere(self, r, wait=1): return False
    adding = False


row = dict(id=1, role="Edit", label="Name", web=True, el=None)
page.knobs.page_put = lambda *a: False
for do, had in (("set", ""), ("set", "old words"), ("add", "old words")):
    waits, early = [], 0
    for ms in range(5, 125, 3):
        b = Box(ms / 1000, had); b.adding = do == "add"; getattr(b, do)(row, "Ada Lovelace"); waits.append(clock[0] - b.arrived_at); early += waits[-1] < -1e-6
    mean = 1000 * sum(waits) / len(waits); check(f"{do} after {had!r}: seen soon after the last letter", max(waits) < .0101 and mean < 8, f"mean {mean:.1f} ms, at most {1000 * max(waits):.1f} ms"); check("    and never before it", not early)
for do in ("set", "add"):
    b = Box(.02, "old words", most=5); b.adding = do == "add"
    try: getattr(b, do)(row, "Ada Lovelace"); check(f"{do}: half of the text is not all of it", False)
    except Stop as e: check(f"{do}: half of the text is not all of it", True, str(e)[:60])

waits = []
for ms in range(5, 200, 7):
    b, gone = Box(0), [None]
    rect = types.SimpleNamespace(left=0, right=9, top=0, bottom=9); el = types.SimpleNamespace(FindFirst=lambda *a: types.SimpleNamespace(CurrentBoundingRectangle=rect))
    page.client = lambda: types.SimpleNamespace(CreatePropertyCondition=lambda *a: None)
    b.tap = lambda *a, ms=ms: gone.__setitem__(0, clock[0] + ms / 1000)
    page.tabs = lambda hwnd: [dict(id=1, selected=True, el=el)] * (gone[0] is None or clock[0] < gone[0]) + [dict(id=2, selected=False, el=el)]
    b.close_tab(); waits.append(clock[0] - gone[0])
check("close_tab: seen soon after it is gone, not before", -1e-6 < min(waits) and max(waits) < .0101, f"mean {1000 * sum(waits) / len(waits):.1f} ms")
page.tabs = lambda hwnd: [dict(id=1, selected=True, el=el), dict(id=2, selected=False, el=el)]
try: b.close_tab(); check("a tab that stays is not called closed", False)
except Stop as e: check("a tab that stays is not called closed", "still open" in str(e))
print(f"{n - bad}/{n}"); sys.exit(bool(bad))
