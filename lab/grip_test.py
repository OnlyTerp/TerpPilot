"""Controls of a page that move, that a site draws anew, and boxes that write a thing their own way: the real hands on stand-ins for what Windows tells. No window, no model.

    python lab/grip_test.py
"""
import os, sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import page, knobs, pilot
bad = []


def check(name, ok, more=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"   {more!r}"[:500]), flush=True); ok or bad.append(name)


def said(do):
    """What it raised, or nothing."""
    try: do(); return ""
    except (pilot.Stop, ValueError) as e: return str(e)


class Any:
    """Names of interfaces, which mean nothing here."""
    def __getattr__(self, name): return name


page.U = Any(); knobs.uia = lambda: (page.client(), page.U)
page.gecko.ours = lambda _: False
row = lambda i, role, label, value="", **more: dict(dict(id=i, role=role, label=label, value=value, hint="", plain=False, enabled=True, selected=None, is_password=False, focused=False, web=True, at=(0, 0, 200, 20)), **more)


def bare(**more):
    P = page.Page.__new__(page.Page); P.at, P.body, P.options, P.rows, P.did, P.stir = dict(window_id=5, pid=5), [], {}, {}, [], lambda: None
    P.__dict__.update(more); return P


def gliding():
    """scroll-behavior: smooth, as half of all sites have it: what is brought into view is on its way for half a second."""
    class Button:
        begun, top, end, takes, step = None, 1400, 300, .5, 0
        CurrentIsOffscreen = property(lambda s: s.begun is None)
        def GetCurrentPattern(s, n): return Fake(QueryInterface=lambda _: s)
        def ScrollIntoView(s): s.begun = s.begun or time.perf_counter()
        @property
        def CurrentBoundingRectangle(s):
            gone = 0 if s.begun is None else min(1, (time.perf_counter() - s.begun) / s.takes) if s.takes else 1
            y = round(s.top + gone * (s.end - s.top)); return Fake(left=100, top=y, right=200, bottom=y + 20)
    doc = Fake(CurrentBoundingRectangle=Fake(left=0, top=0, right=1000, bottom=800), GetCurrentPattern=lambda _: Fake(QueryInterface=lambda _: Fake(ScrollIntoView=lambda: None)))
    b = Button(); at = bare(doc=doc).point(row(1, "Button", "Next", el=b)); check("a button that glides into view is pressed where it comes to rest", at == (150, 310), at)
    b = Button(); b.takes = 0; t = time.perf_counter(); at = bare(doc=doc).point(row(1, "Button", "Next", el=b)); check("  one that is there at once is not waited for any longer than before", at == (150, 310) and time.perf_counter() - t < .3, (at, time.perf_counter() - t))
    b = Button(); b.takes = 60; t = time.perf_counter(); bare(doc=doc).point(row(1, "Button", "Next", el=b)); check("  and one that never rests holds nobody up", time.perf_counter() - t < 4, time.perf_counter() - t)


def masks():
    """Boxes for phone numbers, sums and post codes write what is typed in their own way."""
    for want, now in (("5551234567", "(555) 123-4567"), ("555-123-4567", "(555) 123-4567"), ("555 123 4567", "5551234567"), ("1250", "1,250"), ("1250", "1.250"), ("1250", "$1,250.00"), ("50", "50.00"), ("50", "50%"), ("12.50", "$12.50"), ("4111111111111111", "4111 1111 1111 1111"),
                      ("1228", "12 / 28"), ("sw1a1aa", "SW1A 1AA"), ("1234567", "1,234,567"), ("12,5", "12.5"), ("+491701234567", "+49 170 1234567")):
        check(f"{want} is still that as {now}", pilot.reshaped(want, now))
    for want, now in (("1250", "12.50"), ("12.50", "1250"), ("12.50", "1,250"), ("-5", "5"), ("5", "-5"), ("5", "(5)"), ("5", "$-5"), ("5", "$(5)"), ("5-10", "510"), ("5 10", "510"), ("60", "70"), ("5551234567", "(555) 123-456"), ("5551234567", "5551234567 5551234567"), ("2020-2025", "20202025"), ("+491701234567", "491701234567"),
                      ("", "5"), ("5", ""), ("50", "500"), ("5", "5.5"), ("1.5", "15"), ("1500", "15.00"), ("Ada", "A-da"), ("ada1@x.com", "ada1@xcom"), ("Room 12", "Room12"), ("50", "50 kg"), ("100000", "1000.00"), ("123456", "1234.56"), ("1250", "1,25,0")):
        check(f"{want!r} is not {now!r}", not pilot.reshaped(want, now))

    def box(shape, first=""):
        at, typed = [first], []
        el = Fake(CurrentHasKeyboardFocus=True, CurrentAriaProperties="", GetCurrentPattern=lambda _: Fake(QueryInterface=lambda _: Fake(DocumentRange=Fake(Select=lambda: at.__setitem__(0, "")))))
        P = bare(value_of=lambda r: at[0], pictures=lambda r: 0, reach=lambda r: (1, 1), point=lambda r: (1, 1), tap=lambda *_: None, chord=lambda keys: at.__setitem__(0, ""), chars=lambda x, sure=False: (typed.append(x), at.__setitem__(0, shape(x))))
        return P, row(1, "Edit", "Phone", first, el=el), typed
    page.knobs.page_put, was = lambda *_: False, page.knobs.page_put
    try:
        P, r, typed = box(lambda x: f"({x[:3]}) {x[3:6]}-{x[6:]}"); got = said(lambda: P.set(r, "5551234567")); check("a phone number that the box puts in brackets is set, and typed once", not got and typed == ["5551234567"], (got, typed))
        P, r, typed = box(lambda x: f"{x[:-2]}.{x[-2:]}"); got = said(lambda: P.set(r, "1250")); check("a box that makes 12.50 of 1250 is not called right", "12.50" in got, got)
    finally: page.knobs.page_put = was
    P = bare(text=""); P.rows = {1: row(1, "Edit", "Phone", "(555) 123-4567"), 2: row(2, "Slider", "Zoom", "1,250")}
    check("and the check afterwards knows it as well", pilot.Window.holds(P, dict(id=1, value="5551234567")) and not pilot.Window.holds(P, dict(id=1, value="5551234568")) and not pilot.Window.holds(P, dict(id=2, value="1250")))


def listed():
    """The choices of a drop-down that are there already."""
    page.client = lambda: Fake(option=1, wanted=2); took = []
    def option(name, on=True): return Fake(CachedName=name, CachedIsEnabled=on, GetCurrentPattern=lambda _: Fake(QueryInterface=lambda _: Fake(Select=lambda: took.append(name))))
    kids = [option("All"), option("\u00a0\u00a0Shoes"), option("Hats", False), option("A  B"), option("A B ")]
    r = row(1, "ComboBox", "Category", el=Fake(FindAllBuildCache=lambda *_: Fake(Length=len(kids), GetElement=kids.__getitem__)))
    choose = lambda v: (took.clear(), said(lambda: bare().choose(r, v)))[1]
    check("an option that the page moved in with blanks is found by its words", not choose("shoes") and took == ["\u00a0\u00a0Shoes"], took)
    got = choose("Hats"); check("one that is greyed out is not said to be chosen", "greyed out" in got and not took, (got, took))
    got = choose("A  B"); check("the exact name goes first", not got and took == ["A  B"], (got, took))
    got = choose("A B"); check("and two that read the same are not guessed at", "not one of" in got and not took, (got, took))


gliding(); masks(); listed()
print(f"{len(bad)} wrong: {bad}" if bad else "grip: all good"); sys.stdout.flush(); os._exit(bool(bad))
