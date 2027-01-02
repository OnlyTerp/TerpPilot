"""A page that scrolls by itself. The window, clock and wheel are stand-ins.    python lab/roll_test.py"""
import sys
from types import SimpleNamespace as Fake
from here import ROOT
sys.path.insert(0, ROOT)
sent, workers, bad = [], [], []
u = Fake(GetAsyncKeyState=lambda key: 0, IsWindow=lambda h: True, IsIconic=lambda h: False, PostMessageW=lambda h, *args: sent.append(h))
sys.modules["native"] = Fake(u=u, w=Fake(HWND=int), free=lambda *_: (1, 1))
sys.modules["page"] = pages = Fake(tabs=lambda h: [], nudge=lambda d: None, turns_at=lambda *_: True, depth=lambda d: 50, comtypes=Fake(COMError=OSError))
import roll
roll.threading = Fake(Thread=lambda target, args, daemon: Fake(start=lambda: workers.append(lambda: target(*args))))
roll.time = Fake(perf_counter=lambda: now, sleep=lambda n: tick(n))


def check(name, ok):
    print("PASS" if ok else "FAIL", name)
    if not ok: bad.append(name)


def tick(n):
    global now
    now += n
    if now > 10: r.stop()


def page(h):
    return Fake(at=dict(window_id=h), doc=Fake(CurrentBoundingRectangle=Fake(left=0, top=0, right=10, bottom=10)), leaving=lambda: lambda: False,
                steady=lambda: Fake(body=[dict(id=1, at=(0, now))]))


now, r, p = 0, roll.Roll(), page(1)
read = p.steady
p.steady = lambda: (r.stop(), read())[1]         # he says stop while it still looks at the page
try: r.start(p)
except RuntimeError: pass
check("a stop during the first reading lets no wheel start", not workers and not r.on)
r.stop()
def lost():
    if r.on: raise RuntimeError("lost the page")
    return read()
p.steady = lost
try: r.start(p)
except RuntimeError as e: check("he hears why", str(e) == "lost the page")
else: check("he hears why", False)
check("a second reading that failed leaves no page scrolling", not r.on)
r.stop()
p.steady = read
r.start(p)
pages.turns_at = lambda *_: r.stop() or True
workers[-1]()
check("a stop while it looks for a free spot wins over the wheel", not sent)
pages.turns_at = lambda *_: True
r.start(p)
r.start(page(2), "up")
p.doc = None
workers[-2]()
check("an old page that went away cannot stop the next one", r.on)
r.stop()
sent.clear()
r.start(page(1))
first = len(workers)
r.start(page(1), "down", "faster")
check("faster on the same page keeps its wheel", len(workers) == first and r.pace > roll.PACE)
r.start(page(2), "down")
for work in workers[first-1:]: work()
check("scroll down in the other window sends every turn there", sent and set(sent) == {2})
now, tab = 0, "first"
pages.tabs = lambda h: [dict(id=tab, selected=True)]
r.start(page(1))
first, tab = len(workers), "second"
r.start(page(1))
check("a new tab in the same window gets its own wheel", len(workers) == first + 1)
sent.clear()
workers[first - 1]()
check("no wheel from the previous tab reaches this one", not sent)
r.stop()
now, tab = 0, "first"
r.start(page(1))
tab = "second"
sent.clear()
workers[-1]()
check("a tab change before the first wheel turn sends nothing", not sent and not r.on)
pages.tabs = lambda h: (r.on and r.stop(), [])[1]
try: r.start(page(1))
except RuntimeError as e: check("stop during the last tab check is heard", str(e) == "scrolling was stopped" and not r.on)
else: check("stop during the last tab check is heard", False)
pages.tabs = lambda h: []
for way in ("up", "down"):
    now, ends = 0, []
    r = roll.Roll(ends.append)
    pages.depth = lambda d: (.4 - now * .02) if way == "up" else (99.6 + now * .02)
    r.start(page(1), way)
    workers[-1]()
    check(f"{way}: the last part of a long page is still moving", not ends)
    ends.clear()
    now = 0
    pages.depth = lambda d: 0 if way == "up" else 100
    r.start(page(1), way)
    workers[-1]()
    check(f"{way}: it says so once when the page really ends", ends == ["that is the end of the page"])
import importlib.util
from pathlib import Path
_cspec = importlib.util.spec_from_file_location("_clips_clipboard", Path(ROOT).parent / "kit" / "examples" / "clips" / "clipboard.py")
_clip = importlib.util.module_from_spec(_cspec)
_cspec.loader.exec_module(_clip)
_orig_u, _orig_data = _clip.u, _clip.data
try:
    _may_bytes, _text_raw = [b""], "secret-pass".encode("utf-16-le") + b"\0\0"
    _clip.u = Fake(OpenClipboard=lambda w: 1, CloseClipboard=lambda: 1, IsClipboardFormatAvailable=lambda fmt: fmt == _clip.MAY)
    _clip.data = lambda kind: _may_bytes[0] if kind == _clip.MAY else _text_raw
    check("clips clipboard: empty CanIncludeInClipboardHistory fails closed", _clip.read() is None)
    _may_bytes[0] = b"\x00"
    check("clips clipboard: 1-byte zero CanIncludeInClipboardHistory fails closed", _clip.read() is None)
    _may_bytes[0] = b"\x00\x00\x00\x00"
    check("clips clipboard: 4-byte zero CanIncludeInClipboardHistory fails closed", _clip.read() is None)
    _may_bytes[0], _text_raw = b"\x01\x00\x00\x00", "public-text".encode("utf-16-le") + b"\0\0"
    check("clips clipboard: nonzero CanIncludeInClipboardHistory reads text", _clip.read() == "public-text")
finally:
    _clip.u, _clip.data = _orig_u, _orig_data
sys.exit(bool(bad))
