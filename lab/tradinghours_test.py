"""When the American stock exchanges are open, by their calendar, and that the brain is told so when he asks, and only then. No model, no internet, no window.

    python lab/tradinghours_test.py [TREE]        TREE: another copy of the program, to see it fail there
"""
import contextlib
import datetime as dt
import sys
import time
from pathlib import Path
from types import SimpleNamespace as Fake

LAB = Path(__file__).resolve().parent
SRC = (Path(sys.argv[1]) if len(sys.argv) > 1 else LAB.parent) / "src"
sys.path[:0] = [str(SRC), str(LAB)]
sys.stdout.reconfigure(encoding="utf-8")
import app
import injection_test as I
import pilot
try:
    import tradinghours as T
except ImportError:
    T = None
bad, count = [], 0


def check(name, ok, seen=""):
    global count
    count += 1
    if not ok:
        bad.append(name)
        print("FAIL", name, str(seen)[:300])


def utc(*a):
    return dt.datetime(*a, tzinfo=dt.timezone.utc).timestamp()


YEARS = {       # as NYSE has published them: closed all day, and closed from 1 PM
    2025: ("01-01 01-20 02-17 04-18 05-26 06-19 07-04 09-01 11-27 12-25", "07-03 11-28 12-24"),
    2026: ("01-01 01-19 02-16 04-03 05-25 06-19 07-03 09-07 11-26 12-25", "11-27 12-24"),
    2027: ("01-01 01-18 02-15 03-26 05-31 06-18 07-05 09-06 11-25 12-24", "11-26"),
    2028: ("01-17 02-21 04-14 05-29 06-19 07-04 09-04 11-23 12-25", "07-03 11-24")}
MOMENTS = [     # UTC, and what it is there
    ((2026, 12, 30, 14, 29), "CLOSED until Wednesday 9:30 AM"), ((2026, 12, 30, 14, 30), "OPEN until 4 PM"), ((2026, 12, 30, 20, 59), "OPEN until 4 PM"), ((2026, 12, 30, 21, 0), "CLOSED until Thursday 9:30 AM"),
    ((2026, 12, 31, 20, 0), "OPEN until 4 PM"), ((2026, 12, 31, 22, 0), "CLOSED until Monday 9:30 AM"), ((2027, 1, 1, 16, 0), "CLOSED until Monday 9:30 AM"), ((2027, 1, 4, 15, 0), "OPEN until 4 PM"),
    ((2027, 12, 31, 16, 0), "OPEN until 4 PM"),            # New Year's Day 2028 is a Saturday, and that is not kept on Friday
    ((2026, 11, 26, 16, 0), "CLOSED until Friday 9:30 AM"), ((2026, 11, 27, 17, 59), "OPEN until 1 PM"), ((2026, 11, 27, 18, 0), "CLOSED until Monday 9:30 AM"), ((2026, 12, 24, 17, 0), "OPEN until 1 PM"),
    ((2026, 7, 3, 15, 0), "CLOSED until Monday 9:30 AM"),
    # New York goes to summer time on March 14, 2027, and back on November 7
    ((2027, 3, 12, 14, 0), "CLOSED until Friday 9:30 AM"), ((2027, 3, 15, 14, 0), "OPEN until 4 PM"), ((2027, 3, 15, 20, 0), "CLOSED until Tuesday 9:30 AM"),
    ((2027, 11, 5, 14, 0), "OPEN until 4 PM"), ((2027, 11, 8, 14, 0), "CLOSED until Monday 9:30 AM"), ((2027, 11, 8, 20, 30), "OPEN until 4 PM")]
ASKS = ("Is the stock market open right now?", "Did the New York Stock Exchange open yet?", "Are stocks trading this Friday?", "What time does Nasdaq close today?", "Can I still sell my shares or is it too late?", "Is Wall Street closed on Monday?", "Hat die B\u00f6rse offen?")
NOT = ("Is the Tokyo stock exchange open?", "Is the crypto market open?", "Is the farmers market open today?", "How does a stock exchange work?", "What's a stock split?", "Open the settings.", "Share this with Dana when the shop closes.", "What's Apple stock at?", "Open the market page.", "")


def prompt(said):
    """What the brain is asked, by the real pilot, with an empty page in front."""
    heard, window = [], I.Page(text="Shopping ideas")
    class Mind(I.Brain):
        def ask(self, text, *a, **k):
            heard.append(text)
            return super().ask(text, *a, **k)
    rig = I.Rig(I.Page(), [], "hello")
    rig.L.brain = Mind([dict(do="answer", say="Fine.")])
    desk = Fake(describe=lambda w: "", current=lambda: window, windows=lambda: [], rolling=lambda: False, has=lambda n: False, titled=lambda n: None, running=lambda n: None, elsewhere=lambda *a: None, seen={}, usual=lambda *a: None, view=lambda *a: window)
    r = rig.L.run(said, window, 4, desk, [])
    check(f"one question: {said}", len(heard) == 1, r)
    return heard[0]


if T:
    for year, (shut, early) in YEARS.items():
        days = [d for n in range(366) if (d := dt.date(year, 1, 1) + dt.timedelta(n)).year == year]
        check(f"closed in {year}", " ".join(f"{d:%m-%d}" for d in days if d.weekday() < 5 and not T.hours(d)) == shut)
        check(f"half days of {year}", " ".join(f"{d:%m-%d}" for d in days if T.hours(d) and T.hours(d)[1] == 13 * 60) == early)
        check(f"no weekend in {year}", not any(T.hours(d) for d in days if d.weekday() > 4))
    for at, want in MOMENTS:
        check(f"{at} is {want}", f"they are {want}." in T.facts(ASKS[0], utc(*at)), T.facts(ASKS[0], utc(*at)))
    told = T.facts(ASKS[0], utc(2026, 12, 30, 16, 10))
    for want in ("Wednesday, December 30, 11:10 AM", "Thu Dec 31 9:30 AM-4 PM", "Fri Jan 1 closed (New Year's Day)", "Mon Jan 18, 2027 closed (Martin Luther King Day)", "Fri Nov 26, 2027 until 1 PM"):
        check(f"the days to come: {want}", want in told, told)
    for said in NOT:
        check(f"nothing for: {said}", not T.facts(said))
for said in ASKS:
    check(f"the brain is told: {said}", "US stock exchanges, worked out from their calendar" in prompt(said))
for said in ("What would half a bitcoin cost me with a one percent fee?", "How many yen would I get for 200 euros?", "What's the score in the Knicks game?", "What are 25 Nvidia shares worth right now?", "What's the price of gold?"):
    check(f"no figure from memory: {said}", "from memory" in prompt(said))
for said in ("How many bones does an adult have?", "What is Bitcoin?", "What's a stock split?", "Who painted the Night Watch?", "How far away is the moon?", "Open the settings."):
    check(f"not a word more: {said}", "exchange" not in (text := prompt(said)) and "from memory" not in text)


def thinker(question):
    """What whoever thinks is asked about it."""
    heard, window = [], Fake(at=dict(window_id=7), describe=lambda: "Shopping ideas")
    s = app.Session.__new__(app.Session)
    s.__dict__.update(terppilot=pilot.TerpPilot(None, None, lambda *a, **k: False), desktop=None, host=Fake(), memory=Fake(general=lambda *a: []), voice=Fake(flow=lambda: str), mode="", pictures=0, draws=lambda q: False)
    s.terppilot.window = window
    with contextlib.suppress(app.NoSearch):     # there is nothing to answer from
        s.thought(Fake(ask=lambda text, *a, **k: heard.append(text) or dict(final="Fine."), drop=lambda: None, sees=True), question, [], "window")
    return heard[0]


check("whoever thinks is told as well", "from memory" in thinker("What would half a bitcoin cost me?") and "from memory" not in thinker("Who painted the Night Watch?"))
print(f"{count} checks, {len(bad)} failed")
sys.exit(bool(bad))
