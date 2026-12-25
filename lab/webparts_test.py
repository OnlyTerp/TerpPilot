"""Do the parts for web pages fit together, with the older parts and with the host? Who gets which sentence, in the order of host.py. No window, no model.

    python lab/webparts_test.py
"""
import importlib, sys, tempfile, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import door, host, reflex, undo
NEW = "trail sitesearch results sift checkout formcheck webstate tabkeeper".split()
OLD = "lists draw surf reader redpen weather mailweb react media tunes".split()         # those that start nothing when they are made
bad = []


def check(name, ok, seen=""):
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:300], flush=True)
    ok or bad.append(name)


def window(app, **more):
    return Fake(at=dict(window_id=1), app=app, title="Shoes", url="https://shop.example/list?q=shoes", tabs=[], body=[], rows={}, hasty=False, **more)
web, notepad = window("chrome.exe", tap=lambda: None), window("notepad.exe")
h = object.__new__(host.Host)
h.__dict__.update(s=Fake(terppilot=Fake(past=undo.Past(), check=lambda: None, window=None)), addons={}, failed={}, log=lambda *a, **k: None, push=lambda **k: None, hands=None, desktop=None, data=Path(tempfile.mkdtemp(prefix="webparts-")))
broke = []; h.broken = lambda name, how: broke.append((name, how))
CLASS = {n: getattr(importlib.import_module(n), host.ADDONS[n]) for n in host.ADDONS if n in NEW + OLD}       # in the real order
h.addons.update({n: c(h) for n, c in CLASS.items()})


def who(text, at=web):
    step = h.quick(text, at)
    return (next((n for n, a in h.addons.items() if step["do"] in a.DO), step["do"]) if isinstance(step, dict) else step and "reflex"), step


# ---- what the host asks of each of them ------------------------------------------------
for n in NEW:
    check(f"{n}: the host can call all that it calls", not door.misfits(CLASS[n]) and not door.misfits(h.addons[n], False), door.misfits(CLASS[n]))
door.each(h, "noted", "next page", dict(status="done")); check("a request that is over breaks none of them", not broke, broke)
own = [d for n in host.ADDONS for d in getattr(importlib.import_module(n), host.ADDONS[n]).DO]
check("no two parts have a step of the same name", len(own) == len(set(own)), sorted({d for d in own if own.count(d) > 1}))

# ---- who gets it -----------------------------------------------------------------------
GETS = dict(
    trail="next page|go to page 3|load more|show me more results|open the first three results in new tabs",
    sitesearch="search this site for red shoes|search here for floor lamps|look for a job on this site|search for shoes on this website",
    results="what's the cheapest one with free delivery|which of these is the cheapest|compare the first three|open the best rated under 100|how many of these are under 50 dollars",
    sift="cheapest first|sort by date|only show size 42|under 50 dollars|just the blue ones|clear all filters|only show the open box ones|only like new ones",
    checkout="check this order before I buy|what's in my cart|are there any hidden fees",
    formcheck="what's still missing in this form|scroll to the first missing field|show me the next error|why won't it submit",
    webstate="is this site down|why won't this page load|the page is blank",
    tabkeeper="close the YouTube tabs|how many tabs do I have open|close the other tabs|close everything except my mail and this one|close the tabs to the right",
    surf="find refund policy on this page|zoom in|scroll to the refund policy", react="only press the green ones|press the green ones, not the red ones")
for part, some in GETS.items():
    wrong = [(t, got) for t in some.split("|") for got in [who(t)] if got[0] != part]
    check(f"for {part}", not wrong, wrong)
    if part in NEW:
        far = [(t, w and w.app, got) for t in some.split("|") for w in (notepad, None) for got in [who(t, w)] if got[0] in NEW]
        check(f"and {part} is quiet outside of a browser", not far, far)

# These sound close, and belong to the planner, to a short command or to another program
NOT = ("only open the new ones|only delete the red ones|only buy the cheap ones|only click on the big ones|narrow it down to three|only show unread mails|sort my downloads|order the first one|order more coffee|cheapest flight to Rome|what's the cheapest way to ship this|open the first three|"
       "open the top two|open the first two mails|next|next one|next video|next slide|next tab|next chapter|back|go back|back to the video|show more|show me more|load more comments|page down|page up|search for shoes|search this page for shoes|find the search box|find the contact page on this site|"
       "search the web for shoes|is YouTube down|is my internet down|is it done|what's wrong|what's wrong with my code|check this|check my spelling|check out|go to checkout|buy it|submit the form|fill in this form|fix the first error|how many errors are there|how many files are here|"
       "close this|close this tab|close the YouTube tab|close the browser tabs|close all windows|close everything|replace tabs with spaces|open a new tab|compare these two files|which one should I buy|read the first post|clear everything|remove the first one|turn off the lights|4 stars|make it blue|under construction")
wrong = [(t, got) for t in NOT.split("|") for got in [who(t)] if got[0] in NEW]
check("left alone", not wrong, wrong)
HALF = ("sort by|sort by price and then|only show|only show the|close the|close all the|close everything except|search this site for|search this site for a|search this site for red shoes and open the first one|next page and then read it|load more and then tell me the top one|close the other tabs and open YouTube|"
        "what's the cheapest one with|what's the cheapest one and is it in stock|check this order and buy it|go to page|open the first three in|back to the|is this site|why won't this|how many tabs do|between 20 and|at least|open the cheapest one under")
wrong = [(t, got) for t in HALF.split("|") for got in [who(t)] if got[0] in NEW]
check("never on half a sentence, nor on two in one", not wrong, wrong)
# He may only be taking a breath. What such a step would change is not done before his usual pause
GOES_ON = "open the cheapest one under twenty|open the best rated one under 100|compare the first two|clear all filters|remove the filter|only the blue ones|sort by price|go to page two|close the other tabs|close the YouTube tabs|search this site for red shoes|open the first three results"
wrong = [(t, step) for t in GOES_ON.split("|") for _, step in [who(t)] if not (step and step.get("more"))]
check("the rest of the sentence is waited for", not wrong, wrong)

# ---- and it costs nothing --------------------------------------------------------------
took = []
for t in (NOT + "|" + "|".join(GETS.values()) + "|" + "show me the first one " * 5).split("|"):
    said = reflex.smooth(t); given = [(h.addons[n].quick, said if getattr(h.addons[n], "WHOLE", False) else reflex.plain(said)) for n in NEW]; best = 9
    for _ in range(5):
        at = time.perf_counter(); [f(x, web) for f, x in given]; best = min(best, time.perf_counter() - at)
    took.append(1000 * best)
check("all of them together answer in less than 1 ms", sorted(took)[len(took) // 2] < 1 and max(took) < 3, f"median {sorted(took)[len(took) // 2]:.2f} ms, most {max(took):.2f}")
check("none of them broke", not broke, broke)
print(f"{len(bad)} wrong: {bad}" if bad else "all good"); sys.exit(bool(bad))
