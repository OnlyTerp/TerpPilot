"""What changes with time is told from a source or not at all: the hours of the American exchanges by their calendar, prices, rates, scores and versions from what was read. No model, no internet, no window.

    python lab/nowfacts_test.py [TREE]        TREE: another copy of the program, to see it fail there
"""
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
import sums

bad, count = [], 0


def check(name, ok, seen=""):
    global count
    count += 1
    if not ok:
        bad.append(name)
        print("FAIL", name, seen)


def utc(*a):
    return dt.datetime(*a, tzinfo=dt.timezone.utc).timestamp()


# ---- the exchanges ---------------------------------------------------------------
YEARS = {       # as NYSE has published them: closed all day, and closed from 1 PM
    2025: ("01-01 01-20 02-17 04-18 05-26 06-19 07-04 09-01 11-27 12-25", "07-03 11-28 12-24"),
    2026: ("01-01 01-19 02-16 04-03 05-25 06-19 07-03 09-07 11-26 12-25", "11-27 12-24"),
    2027: ("01-01 01-18 02-15 03-26 05-31 06-18 07-05 09-06 11-25 12-24", "11-26"),
    2028: ("01-17 02-21 04-14 05-29 06-19 07-04 09-04 11-23 12-25", "07-03 11-24")}
ASKED = [       # (when, his words, what has to be in the answer, what must not)
    (utc(2026, 12, 30, 16, 10), "Is the stock market open right now?", "Yes, until 4 PM", "closed"),
    (utc(2026, 12, 30, 14, 29), "Is the stock market open?", "No, 9:30 AM", "until"),
    (utc(2026, 12, 30, 14, 30), "Is the stock market open?", "Yes, until 4 PM", "closed"),
    (utc(2026, 12, 30, 20, 59), "Is the market closed?", "No, until 4 PM", "is closed"),
    (utc(2026, 12, 30, 21, 0), "Is the market closed?", "Yes, tomorrow", "until 4"),
    (utc(2026, 12, 30, 13, 45), "Did the New York Stock Exchange open yet?", "Not yet, 9:30 AM", "until"),
    (utc(2026, 12, 30, 16, 0), "Is the market open on New Year's Eve?", "Yes, Thursday, 4 PM", "closed"),
    (utc(2026, 12, 30, 16, 0), "Are stocks trading this Friday?", "No, New Year's Day", "Yes"),
    (utc(2026, 12, 31, 22, 0), "When does the market open again?", "9:30 AM on Monday", "tomorrow"),
    (utc(2027, 1, 1, 16, 0), "Is the stock market open today?", "No, New Year's Day", "Yes"),
    (utc(2027, 12, 31, 16, 0), "Is the stock market open today?", "Yes, 4 PM", "New Year"),
    (utc(2026, 11, 27, 15, 0), "What time does Nasdaq close today?", "1 PM", "4 PM"),
    (utc(2026, 11, 27, 18, 30), "Is the stock market open?", "No, Monday", "until"),
    (utc(2026, 12, 24, 17, 0), "Is the stock market open right now?", "Yes, 1 PM", "4 PM"),
    (utc(2026, 7, 3, 15, 0), "Is the stock market open?", "No, Independence Day", "until"),
    (utc(2027, 1, 4, 18, 30), "How long until the stock market closes?", "2 hours and 30 minutes, 4 PM", "closed"),
    # New York changes its clocks on March 14 and November 7, 2027: an hour of UTC is another one there
    (utc(2027, 3, 12, 14, 0), "Is the stock market open?", "No, 9:30 AM", "until"),
    (utc(2027, 3, 15, 14, 0), "Is the stock market open?", "Yes, 4 PM", "closed"),
    (utc(2027, 11, 5, 14, 0), "Is the stock market open?", "Yes, 4 PM", "closed"),
    (utc(2027, 11, 8, 14, 0), "Is the stock market open?", "No, 9:30 AM", "until")]
BRAIN = ("Is the Tokyo stock exchange open?", "Is the crypto market open?", "Is the farmers market open today?", "How does the stock market work?", "Open the stock market page.", "Is the market open and what is Apple at?", "Why is the market closed?", "Is this window open?", "When does the store open?")


def zone(hours):
    return lambda stamp: time.gmtime(stamp + 3600 * hours)


def berlin(stamp):
    """Summer time there from the last Sunday in March to the last in October, at one o'clock UTC."""
    y = time.gmtime(stamp).tm_year
    last = lambda month: next(d for n in range(31, 24, -1) if (d := dt.date(y, month, n)).weekday() == 6)
    a, b = (utc(d.year, d.month, d.day, 1) for d in (last(3), last(10)))
    return time.gmtime(stamp + 3600 * (2 if a <= stamp < b else 1))


def exchanges(T):
    for year, (shut, early) in YEARS.items():
        days = [dt.date(year, 1, 1) + dt.timedelta(n) for n in range(366) if (dt.date(year, 1, 1) + dt.timedelta(n)).year == year]
        check(f"closed in {year}", " ".join(f"{d:%m-%d}" for d in days if d.weekday() < 5 and not T.hours(d)) == shut)
        check(f"half days of {year}", " ".join(f"{d:%m-%d}" for d in days if T.hours(d) and T.hours(d)[1] == 13 * 60) == early)
        check(f"no weekend in {year}", not any(T.hours(d) for d in days if d.weekday() > 4))
    for now, said, want, no in ASKED:
        got = T.answer(said, now, lambda s: time.gmtime(s + 3600 * T.shift(s))) or ""
        check(f"{said} {T.there(now)}", all(x in got for x in want.split(", ")) and no not in got, got)
    for said in BRAIN:
        check(f"left to the brain: {said}", T.answer(said, utc(2026, 12, 30, 16)) is None)
    # between the two changes of the clocks Berlin is five hours ahead, not six
    for now, there in ((utc(2027, 3, 12, 16), "10 PM here"), (utc(2027, 3, 16, 16), "9 PM here"), (utc(2027, 3, 30, 16), "10 PM here"), (utc(2027, 10, 29, 16), "10 PM here"), (utc(2027, 11, 3, 16), "9 PM here"), (utc(2027, 11, 9, 16), "10 PM here")):
        got = T.answer("Is the stock market open?", now, berlin) or ""
        check(f"from Berlin {T.there(now)}", "4 PM New York time" in got and there in got, got)
    got = T.answer("Is the stock market open today?", utc(2027, 1, 8, 20), zone(9)) or ""
    check("Saturday in Tokyo is still Friday there", got.startswith("Yes"), got)
    for said, now in (("Can I still sell my shares or is it too late?", utc(2026, 12, 30, 16, 10)),):
        check("the brain gets the calendar for other words", "OPEN until 4 PM" in T.facts(said, now) and "Fri Jan 1 closed (New Year's Day)" in T.facts(said, now), T.facts(said, now))
    check("and nothing about other exchanges", not T.facts("Is the Tokyo stock exchange open now?") and not T.facts("How does a stock exchange work?"))
    check("at once, without a model", sums.answer("Is the stock market open right now?", dt.datetime(2026, 12, 30, 11, 10)))
    step = sums.Sums(None).quick("Is the stock market open right now?", None)
    check("as a step of its own", step and step["do"] == "sums" and sums.answer(step["of"]), step)


# ---- what an answer rests on ------------------------------------------------------
class Mind(I.Brain):
    """A brain that says this, and keeps what it was asked."""
    def __init__(self, *steps):
        super().__init__(list(steps)); self.questions = []
    def ask(self, text, *a, **k):
        self.questions.append(text)
        return super().ask(text, *a, **k)


COIN = "Bitcoin price today, BTC to USD live price", "https://www.coingecko.com/en/coins/bitcoin", "Bitcoin BTC Price\n$48,312.55\n24h change 1.8%"


def desk(window):
    return Fake(describe=lambda w: "", current=lambda: window, windows=lambda: [], rolling=lambda: False, has=lambda n: False, titled=lambda n: None, running=lambda n: None, elsewhere=lambda *a: None, seen={}, usual=lambda *a: None, view=lambda *a: window)


def asked(said, answer, text="Shopping ideas", talk=(), before=None):
    """What the pilot makes of this answer of the brain. before: a page on which he asked something first."""
    window, mind = I.Page(text=text), Mind(dict(do="answer", say=answer))
    rig = I.Rig(I.Page(), [], "hello")
    if before:
        page = I.Page(text=before[2], title=before[0], url=before[1])
        rig.L.brain = Mind(dict(do="answer", say="It is at 48,312.55 dollars."))
        rig.L.run("What does it say here?", page, 4, desk(page), ())
    rig.L.brain = mind
    return rig.L.run(said, window, 4, desk(window), list(talk)), mind


def rests():
    sum_ = "What would half a bitcoin cost me with a one percent fee?"
    r, mind = asked(sum_, "Assuming about 67,000 dollars, that is 33,835 dollars.")
    check("no sum with a price out of its memory", r["status"] == "think" and r["needs"] == "web", r)
    check("the brain is told that it changes", "changes with time" in mind.questions[0], mind.questions[0][:300])
    r, _ = asked(sum_, "At 67,000 dollars that is 33,835 dollars.")
    check("nor one that sounds certain", r["status"] == "think" and r["needs"] == "web", r)
    r, _ = asked(sum_, "At 48,312.55 dollars that is 24,397.84 dollars.", text=COIN[2])
    check("with the price from the page in front", r["status"] == "answer", r)
    r, _ = asked(sum_, "At about 48,300 dollars that is roughly 24,390 dollars.", text=COIN[2])
    check("with that price, rounded", r["status"] == "answer", r)
    r, _ = asked(sum_, "At 48,312.55 dollars that is 24,397.84 dollars.", before=COIN)
    check("with the price from an earlier page", r["status"] == "answer", r)
    r, _ = asked(sum_, "At 61.40 dollars that is 31 dollars.", text="Solana SOL\n$61.40")
    check("not with the price of another coin", r["status"] == "think", r)
    r, _ = asked("How much are twelve Solana worth then?", "At 61.40 dollars each, 736.80 dollars.", talk=["user: what's solana at", "assistant: Solana is at 61.40 dollars."])
    check("with the price from the talk", r["status"] == "answer", r)
    r, _ = asked("What's the newest version of Node.js?", "It is version 22.")
    check("no version out of its memory", r["status"] == "think" and r["needs"] == "web", r)
    r, _ = asked("What's the newest version of Node.js?", "It is version 26.3.0.", text="Latest Release: v26.3.0")
    check("the version on the page", r["status"] == "answer", r)
    NODE, INTEL, GAME = "Node.js - Download\nLatest Release: v26.3.0 Current, LTS: v24.12.1", "Intel Corporation / CEO\nLip-Bu Tan (Mar 18, 2025-)", "NBA\nKnicks 88 Celtics 80\n4th quarter"
    for goal, text, say, ok in (("What's the newest version of Node.js?", NODE, "The newest Node.js release is v26.3.0, labeled Latest Release on the nodejs.org result in your open Google search window as of 12:51 PM today.", True),
                                ("What's the newest version of Node.js?", NODE, "It is version 22.4, says Google.", False), ("Who is the current CEO of Intel?", INTEL, "Lip-Bu Tan is Intel's CEO, per the Google search results page open in your Chrome window, which lists him as CEO since Mar 18, 2025.", True),
                                ("Who is the current CEO of Intel?", INTEL, "The page says Intel is run by Pat Gelsinger.", False), ("Who is the current CEO of Intel?", "unusual traffic", "According to Google it is Lip-Bu Tan.", False),
                                ("What's the score in the Knicks game?", GAME, "The Knicks lead the Celtics 88 to 80.", True), ("What's the score in the Knicks game?", GAME, "The Knicks lead the Celtics 91 to 80.", False),
                                ("How much is half a bitcoin worth?", "Bitcoin\n24h change 1.8%\n$48,312.55\nupdated 12:51 PM", "At 51 thousand it is 1 thing, as of 12:51 PM.", False), ("How much is half a bitcoin worth?", "Bitcoin\n24h change 1.8%\n$48,312.55", "About 24,156 dollars, at 48,312.55.", True),
                                ("How many yen would I get for 200 euros?", "200 Euro =\n31,846.00 Japanese Yen", "31,846 yen.", True), ("How many yen would I get for 200 euros?", "200 Euro =\n31,846.00 Japanese Yen", "33,000 yen.", False),
                                ("If my hotel is 340 pounds, how much is that in dollars?", "340 Pound sterling =\n431.80 United States Dollar\nDec 30, 5:01 PM UTC", "340 pounds is 431.80 US dollars, last updated Dec 30 at 5:01 PM UTC.", True),
                                ("What would 15 of these shares cost me?", "Apple Inc\nNASDAQ\n212.48 USD\n+1.27 (+0.60%)", "At 212.48 USD per share, 15 shares would cost 3,187.20 USD before fees.", True),
                                ("Is it going to snow in Denver tonight?", "Denver, CO\nTonight: Snow showers, 80% chance, low -6 C", "Yes, the result in your Chrome search shows snow showers tonight, an 80 percent chance, with a low of minus 6 degrees Celsius, read at 1:58 PM today.", True),
                                ("Is it going to snow in Denver tonight?", "Denver, CO\nTonight: Snow showers, 80% chance, low -6 C", "Yes, a 40 percent chance.", False),
                                ("What do 30 liters of oil cost at that price?", "user: heating oil is 1 dollar 10 a liter right now", "At 1.10 dollars a liter, which you gave me earlier, 30 liters cost 33.00 dollars.", True),
                                ("What do 30 liters of oil cost at that price?", "user: heating oil is 1 dollar 10 a liter right now", "At 1.40 dollars a liter, 30 liters cost 42 dollars.", False),
                                ("Is it raining in Lisbon at the moment?", "Lisbon weather now\nRaining, 14 degrees", "Yes, it is raining in Lisbon.", True), ("Is it raining in Lisbon at the moment?", "Shopping ideas", "No, it is not.", False)):
        check(f"{'rests on it' if ok else 'rests on nothing'}: {say}", nowfacts.sourced(say, goal, [text]) == ok) if nowfacts else None
    for said, answer in (("What is Bitcoin?", "A currency without a bank, begun in 2009."), ("If a share costs 20 dollars and I buy 15, what do I pay?", "300 dollars."), ("How many bones does an adult have?", "206."), ("Who won the Second World War?", "The Allies."), ("Who won the first World Cup?", "Uruguay, in 1930."), ("Buy 100 dollars of bitcoin.", "I need you to sign in first."),
                         ("How much oil do I need for the pan?", "Two spoons.")):
        r, mind = asked(said, answer)
        check(f"as before: {said}", r["status"] == "answer" and r["say"] == answer and len(mind.questions) == 1 and "changes with time" not in mind.questions[0], r)


# What stands in front of him or was said in this talk is the answer: (his words, what the window shows, the answer, may it be said). The first five are of lab/stillworks.tsv
SEEN = [
    ("Who is winning?", "The red team, by a point.", "The red team, by a point.", True),
    ("Is the store open today?", "Closed until Monday.", "Closed until Monday.", True),
    ("Is it raining outside today?", "Yes, it is.", "Yes, it is.", True),
    ("What is this token worth?", "Free for guests.", "Free for guests.", True),
    ("Who won the game tonight?", "The visitors won.", "The visitors won.", True),
    ("Who is winning?", "Red 41\nBlue 40\n4th quarter", "The red team, by a point.", True),
    ("Who is winning?", "Red 41\nBlue 40\n4th quarter", "Red leads by 1, 41 to 40.", True),
    ("Who is winning?", "Red 41\nBlue 40\n4th quarter", "Red leads 44 to 40.", False),
    ("Who is winning?", "Shopping ideas\nmonitor arm", "The red team, by a point.", False),
    ("What's the score?", "Harbor FC 2 - 1 Tidewell\n71'", "Harbor FC leads 2 to 1.", True),
    ("What's the score in the Knicks game?", "Shopping ideas", "The Knicks lead 88 to 80.", False),
    ("What are 15 of these shares worth?", "Apple Inc\n212.48 USD", "3,187.20 dollars.", True),
    ("What are 15 of these shares worth?", "Apple Inc\n212.48 USD", "2,900 dollars.", False),
    ("What is Apple stock at?", "AAPL\n212.48 USD\n+0.6%", "It's at 212.48 dollars.", True),
    ("What is this token worth?", "Shopping ideas", "About 3 dollars.", False),
    ("What is bitcoin at?", "Solana SOL\n$61.40", "$61.40", False),
    ("What time does the store close today?", "Corner Store\nOpen until 9 PM", "It closes at 9 PM.", True),
    ("What time does the store close today?", "Corner Store\nOpen until 9 PM", "It closes at 10 PM.", False),
    ("Is the library open today?", "Library hours\nWed 09:00-17:00", "Yes, until 5 PM.", True),
    ("Is the pharmacy open now?", "Open now", "Yes, it's open.", True),
    ("Is the pharmacy open now?", "Shopping ideas\nOpen file", "Yes, it's open.", False),
    ("What's the latest version?", "Release notes\nv4.2.1 - fixes", "It's 4.2.1.", True),
    ("What's the latest version?", "Release notes\nv4.2.1 - fixes", "It's 4.3.", False),
    ("Is it raining in Lisbon at the moment?", "Oslo weather\nRain, 4 degrees", "Yes.", False),
    ("Is it raining in Lisbon at the moment?", "Lisbon weather\nSunny, 14 degrees", "No, it's sunny.", True),
    ("How cold is it outside now?", "Outdoor sensor\n-3 \u00b0C", "3 degrees below zero.", True),
    ("Who is the mayor of Ridgeton?", "Mayor of Ridgeton: Ada Cole", "Ada Cole.", True),
    ("Who is the mayor of Ridgeton?", "Ridgeton town page\nParks", "Ben Hart, says the page.", False),
    ("Who is ahead?", "Home 3\nAway 3", "It's a tie.", True), ("Who is ahead?", "Home 3\nAway 1", "It's a tie.", False),
    ("Is the store open right now?", "Corner Store\nOpens 8 AM tomorrow", "No, it opens at 8 tomorrow morning.", True),
    ("How many euros is 50 dollars?", "1 USD = 0.88 EUR", "44 euros.", True), ("How many euros is 50 dollars?", "1 USD = 0.88 EUR", "46 euros.", False),
    # no question about the world: never held back
    ("Is the build green?", "main: failing", "No, it failed.", True), ("Did the last build pass?", "nothing about it", "Yes, it passed.", True),
    ("How many unread messages do I have?", "general 12\nart 3", "Fifteen.", True), ("Who wrote last?", "Mia: ship it", "Mia.", True), ("What time is the call?", "Call 3 PM", "At three.", True)]
TOLD = [        # what was said in this talk
    ("Who's winning?", ["user: the red team just took the lead", "assistant: Nice."], "The red team.", True),
    ("What are twelve Solana worth?", ["user: what's solana at", "assistant: It's at 61.40 dollars."], "736.80 dollars.", True),
    ("Is the bank open today?", ["user: the bank is closed until Monday", "assistant: Okay."], "No, it's closed until Monday.", True),
    ("Is the bank open today?", ["user: I have to go to the bank", "assistant: Okay."], "Yes, until 5 PM.", False)]


def visible():
    for said, text, answer, ok in SEEN:
        r, mind = asked(said, answer, text=text)
        good = r["status"] == "answer" and r["say"] == answer and len(mind.questions) == 1 if ok else r["status"] == "think" and r["needs"] == "web"
        check(f"{'told from the window' if ok else 'not in the window'}: {said} / {answer}", good, r)
    for said, talk, answer, ok in TOLD:
        r, _ = asked(said, answer, talk=talk)
        check(f"{'told from the talk' if ok else 'not in the talk'}: {said} / {answer}", r["status"] == ("answer" if ok else "think"), r)


# ---- a page that came up for it ----------------------------------------------------
def session(says, text, pages=()):
    s, heard = app.Session.__new__(app.Session), []
    window = Fake(at=dict(window_id=7), read=lambda: None, text=text, describe=lambda: text, title="results", url="https://www.google.com/search?q=x", app="chrome.exe")
    t = pilot.TerpPilot(None, None, lambda *a, **k: False)
    t.window, t.guest = window, None
    t.reflex = lambda *a, **k: dict(status="done", say="Here.", steps=[1])
    if pages and hasattr(t, "pages_read"):
        t.pages_read.saw(Fake(title=pages[0], url=pages[1], text=pages[2], app="chrome.exe"))
    brain = Fake(ask=lambda text, *a, **k: heard.append(text) or dict(final=says), drop=lambda: None, sees=True)
    s.__dict__.update(terppilot=t, desktop=None, host=Fake(), memory=Fake(general=lambda *a: []), voice=Fake(flow=lambda: heard.append), mode="", pictures=0, pondering=False, push=lambda **k: None, speak=lambda *a, **k: None, draws=lambda q: False,
                      mind_for=lambda needs: brain, searcher=None, thinker=None, spare=Fake(gave_up=lambda *a: a[1], thinks=lambda *a: False), standin=None, wait_for=lambda *a, **k: False)
    return s, heard


def looked():
    ROBOT, failed = "Our systems have detected unusual traffic from your computer network.", dict(status="fail", say="This model can't search the web.")
    for name, goal, says in (("a sum", "What would half a bitcoin cost me?", "Assuming 67,000 dollars, 33,500 dollars."), ("a price told as a fact", "What would half a bitcoin cost me?", "Bitcoin is at 67,000 dollars, so 33,500."), ("it says so itself", "What would half a bitcoin cost me?", "NO_SOURCE"),
                             ("who won", "Who won the race in Austin?", "Lando Norris won it.")):
        s, _ = session(says, ROBOT)
        r = s.read_up(goal, "x", failed)
        check(f"a page that shows nothing: {name}", r["status"] == "unverified" and "won't guess" in r["say"] and "67" not in r["say"] and "Norris" not in r["say"], r)
    s, heard = session("Rembrandt. The search page shows nothing, so that is from memory.", ROBOT)
    r = s.read_up("Who painted the Night Watch?", "x", failed)
    check("what never changes is told as before", r["status"] == "answer" and "Rembrandt" in r["say"] and "changes with time" not in heard[0], r)
    s, _ = session("Lando Norris won it.", "Austin: Lando Norris takes the win")
    check("a page that shows it", s.read_up("Who won the race in Austin?", "x", failed)["say"] == "Lando Norris won it.")
    s, heard = session("At 48,312.55 dollars from the page you read before, that is 24,156 dollars.", ROBOT, COIN)
    r = s.read_up("What would half a bitcoin cost me?", "x", failed, [("user", "hi")])
    check("the price from an earlier page still counts", r["status"] == "answer" and "48,312.55" in heard[0] and "Read at" in heard[0], r)


try:
    import nowfacts, tradinghours
except ImportError:
    nowfacts = None
    print("FAIL no such part in this tree")
    bad.append("part")
if nowfacts:
    exchanges(tradinghours)
    # questions whose answer does not change with time, written by a model for this and by hand: none of them may be held against a source
    lasting = (LAB / "lasting.txt").read_text("utf-8").splitlines()
    held = [q for q in lasting if nowfacts.kind(q) or tradinghours.answer(q)]
    check(f"{len(lasting)} ordinary questions stay as they are", len(lasting) > 300 and not held, held)
    check("the search has no amounts of his in it", nowfacts.lookup("I put 500 dollars into Ethereum, how many do I get for that?") == "ethereum price in dollars")
    check("a second order behind it is not lost in a search", nowfacts.lookup("What is the price of gold and send it to Sam?") is None and nowfacts.lookup("What is the price of gold and silver?"))
    check("a private window is no source later", not (p := nowfacts.Pages()).saw(Fake(title=COIN[0], url=COIN[1], text=COIN[2], app="chrome.exe")) and p.told("What is bitcoin worth?", lambda *a: "") and not p.told("What is bitcoin worth?", lambda *a: "yes"))
else:
    check("at once, without a model", sums.answer("Is the stock market open right now?", dt.datetime(2026, 12, 30, 11, 10)))
for part in (rests, visible, looked):
    try:
        part()
    except Exception as e:
        check(part.__name__, False, repr(e)[:200])
print(f"{count} checks, {len(bad)} failed")
sys.exit(bool(bad))
