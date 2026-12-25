"""Which words count as a short command, and what they would press. No window, no model, no sound.

    python lab/commands_test.py

Add your own way of saying something to one of the lists below. If it fails, the rule to change is in reflex.py or words.py.
"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import reflex, words


def row(i, role, label, value=None): return dict(id=i, role=role, label=label, value=value, web=True, enabled=True, selected=None)
def tab(i, label, on=False): return dict(id=i, label=label, selected=on, role="TabItem")


class Page:
    """A page like the home page of X, with four tabs open."""
    at, url = dict(window_id=1), "https://x.com/home"
    tabs = [tab(20, "Home / X", True), tab(21, "lofi hip hop - YouTube"), tab(22, "Hacker News"), tab(23, "Inbox (2) - me@example.com - Gmail")]
    body = [row(1, "Hyperlink", "Home", "https://x.com/home"), row(2, "Hyperlink", "Explore"), row(3, "Hyperlink", "Notifications (3 unread)"), row(4, "Hyperlink", "Direct Messages"),
            row(5, "Button", "Post"), row(6, "TabItem", "For you"), row(7, "TabItem", "Following"), row(8, "Button", "Like"), row(9, "Button", "Like"), row(10, "Edit", "Search query"), row(11, "Hyperlink", "Profile")]
    def tap(self): pass


class Desktop:
    """Three apps installed, the calculator is open, and another browser window has a Reddit tab."""
    seen = {}
    def has(self, name): return name in ("discord", "calculator", "spotify")
    def running(self, name): return dict(window_id=77, id=77) if name == "calculator" else None
    def elsewhere(self, pick, here=None): t = pick([tab(90, "r/windows : r/windows")]); return (2, t) if t else None


TUBE = "https://www.youtube.com/results?search_query="
# what he says: what is pressed, by its id, or what is done
AT_ONCE = {"Go to home.": ("click", 1), "Can you go home for me?": ("click", 1), "open my notifications": ("click", 3), "check my DMs": ("click", 4), "Click the For You tab.": ("click", 6), "go to my profile": ("click", 11),
           "Open the YouTube tab.": ("tab", 21), "switch to hacker news": ("tab", 22), "open gmail": ("tab", 23), "next tab": ("tab", 21), "previous tab": ("tab", 23), "go to reddit": ("far tab", 90),
           "open discord": ("app", "discord"), "Open Spotify for me.": ("app", "spotify"), "go to Netflix": ("go", "https://www.netflix.com/"), "Go to wikipedia dot org": ("go", "https://wikipedia.org/"),
           "go back": ("page", "back"), "refresh the page": ("page", "reload"), "close this tab": ("pc", "close tab"), "scroll down a little more": ("scroll", "down"), "scroll to the top": ("scroll", "top"),
           "keep scrolling": ("roll", "down"), "pause the music": ("pc", "pause"), "next song": ("pc", "next"), "turn it down a bit": ("pc", "quieter"), "volume to thirty five": ("pc", 35), "set the volume to 50 percent": ("pc", 50),
           "Close the calculator.": ("close", 77), "search for salt and pepper": ("search", "salt and pepper"),
           "Search in the search box for salt and pepper.": ("search", "salt and pepper"), "Search for rainy piano in the search bar.": ("search", "rainy piano"), "Can you search um rainy piano in the search bar?": ("search", "rainy piano"),
           "search in the search bar rainy piano": ("search", "rainy piano"), "search the search bar for rainy piano": ("search", "rainy piano"),
           'Search "search bar for YouTube"': ("search", "search bar for YouTube"), 'Search for "search and open files".': ("search", "search and open files"), "Can you search for \u201cC++ or not\u201d in the search bar?": ("search", "C++ or not"),
           'search for "rainy" piano': ("search", "rainy piano"), 'Search for cats on "YouTube"': ("site", TUBE + "cats"), 'Search "YouTube" for "cats and open boxes"': ("site", TUBE + "cats+and+open+boxes"), 'search for "cats" on "YouTube"': ("site", TUBE + "cats"), 'Search for "cats on YouTube"': ("search", "cats on YouTube"),
           "Go to the, um, go to the YouTube tab.": ("tab", 21)}
# these need somebody who understands them, or a yes
FOR_THE_BRAIN = ["like", "click like", "open Twitter for me and search for cats", "What's on my home page?", "I'm going home", "show me a joke", "delete the post", "how do I go back in time", "go to bed", "open the sales report",
                 "search in the search box for some...", "search the search bar", "volume", "yes", "no", "close it", "read the first post", "what does the first headline say",
                 "Draw me a diagram of how a rocket gets to orbit.", "Show me how to turn on dark mode here.", "add an order for Ada, two brass gears, high priority, gift wrapped"]          # from the front page
# he is not done yet
UNFINISHED = ["Open the", "Go to", "Go to the", "click on", "Turn the volume to", "open Twitter and"]
TIMERS = {"Set a timer for 8 seconds for the pasta.": (8, "pasta"), "Set a ten minute timer.": (600, None), "set a 10-minute timer for the chicken": (600, "chicken"), "start a pasta timer for ten minutes": (600, "pasta"),
          "timer for half an hour": (1800, None), "set a timer for an hour and a half": (5400, None), "set a timer for 1 minute and 30 seconds": (90, None), "remind me in ten minutes to call mom": (600, "to call mom"),
          "remind me to check the oven in 5 minutes": (300, "to check the oven"), "Can you set a timer for a minute?": (60, None), "5 minute timer": (300, None)}
# How long it really is: a part of an hour, a decimal, and a word he only thinks aloud with
TIMERS_LENGTHS = {"Set a timer for a quarter of an hour.": (900, None), "set a timer for three quarters of an hour": (2700, None), "Set a half-hour timer.": (1800, None), "Set a timer for 1.5 hours.": (5400, None), "Set a timer for .5 hours": (1800, None),
                  "Set a timer for 1\u00bd hours": (5400, None), "set a timer for \u00bd hour": (1800, None), "set a timer for one point five hours": (5400, None), "set a timer for an hour and a quarter": (4500, None), "Set a timer for half a minute": (30, None),
                  "Uh, can you set a timer for, um, about ten minutes?": (600, None), "Timer, 10 minutes.": (600, None), "Set a timer for me for 5 minutes": (300, None), "start a new timer for 15 minutes": (900, None), "set a timer for the pasta for 9 minutes": (540, "pasta"),
                  "in ten minutes, remind me to call Sam": (600, "to call Sam"), "set a reminder in ten minutes to call mom": (600, "to call mom"), "remind me in an hour to call mom at five": (3600, "to call mom at five"), "set a timer for 5 minutes 30 seconds": (330, None)}
NO_TIMER_LENGTHS = ["Set a timer for five minutes, ten minutes", "set a timer for 1 hour 2 hours", "set a timer for 5-10 minutes", "Set a timer for five minutes, no, ten minutes", "Set a timer for 1.30 hours", "Set a timer for 1,5 hours", "set a timer for 1:30",
                    "stop the timer for ten minutes", "cancel timer for ten minutes", "change the timer to ten minutes", "extend timer for ten minutes", "is the timer for ten minutes", "no timer for ten minutes", "set the other timer for ten minutes",
                    "set a timer for ten minutes for the pasta at five", "set a timer for ten minutes for tomorrow", "remind me to call mom at five in ten minutes", "remind me in an hour or two to call"]
TIMERS |= TIMERS_LENGTHS
NO_TIMER = ["set a timer", "set a timer for eight", "set a timer for ten minutes and open YouTube", "remind me to send the video in the morning", "set two timers for five minutes", "cancel the timer",
            "remind me in ten minutes to check the page and tell me what it says", "set a timer for ten minutes for the pasta and five minutes for the eggs", "how long is left on the timer"]
NO_TIMER += NO_TIMER_LENGTHS
REQUESTS = {"Open Hacker News and tell me the top story.": 2, "Open Discord. Click general.": 2, "Refresh the page and then read me the headline": 2, "search for salt and pepper": 1,
            "Write a note that says see you on Friday, but leave it unsent.": 1, "My sister moves on Monday. Write her a card.": 1,
            "Two things. One, go mute the radio. And then open my notes.": 2,
            "Search rainy piano in the search bar and select a song": 2, "Good. Can you search? Rainy piano in the search bar and then choose one.": 2, "search for pick and roll": 1, "search for the, um, search for rainy piano": 1,
            'Search for "compare and select the best plan"': 1, "Search for \u201ccompare and open the best plan\u201d and play the first one": 2}
GOODBYE = ["hang up", "okay goodbye", "thanks, that's all, bye"]
NO_GOODBYE = ["turn it off", "say goodbye to Sam for me", "shut down the PC", "thank you", "that's it"]


def does(text):
    r = reflex.find(text, Page(), desktop=Desktop())
    v = r and r.value
    return r and (r.kind, v.get("id", v.get("to", v.get("act"))) if isinstance(v, dict) else v[1] if r.kind in ("far tab", "search", "site") else v[0] if r.kind == "roll" else v)


bad = [(t, does(t), "should be", w) for t, w in AT_ONCE.items() if does(t) != w]
bad += [(t, does(t), "should be left to the brain") for t in FOR_THE_BRAIN if does(t)]
bad += [(t, "is not finished, so nothing may happen yet") for t in UNFINISHED if reflex.shaped(t)]
# how long it waits before it takes a sentence for finished, when no voice service decides that
WAITS = {"Add an order for Ada Lovelace, two brass gears": .45, "can you open the door": .45, "What's the top story?": .5, "I want five of those": .5, "Do that": .7, "The mats arrived": 1.4,
         "Write a note saying": 1.8, "Tell Bob that": 1.8, "Can you add": 1.8, "Search for": 1.8, "Close it and then": 1.8}
bad += [(t, f"waits {words.settles(t)} s instead of {s}") for t, s in WAITS.items() if words.settles(t) != s]
bad += [(t, r and r.value, "should be a timer for", w) for t, w in TIMERS.items() for r in [reflex.find(t, Page(), desktop=Desktop())] if not r or r.kind != "timer" or (r.value["seconds"], r.value.get("for")) != w]
bad += [(t, "should not be a plain timer") for t in NO_TIMER for r in [reflex.find(t, Page(), desktop=Desktop())] if r and r.kind == "timer"]
bad += [(t, reflex.parts(reflex.gist(t)), "should be", w, "requests") for t, w in REQUESTS.items() if len(reflex.parts(reflex.gist(t))) != w]
bad += [(t, "should end the call") for t in GOODBYE if not words.is_goodbye(t)] + [(t, "should not end the call") for t in NO_GOODBYE if words.is_goodbye(t)]
ENDED = [("No wait. Make that for", "Set the monitor arm to 3.", "No wait. Make that four"), ("Make it to.", "volume to thirty", "Make it two"), ("Change it to for", "I need five lamps", "Change it to four"), ("Make that for", "Write a card", "Make that for"),
         ("Make that for Priya", "Set the monitor arm to 3.", "Make that for Priya"), ("What is that for", "Set it to 3", "What is that for"), ("Set the monitor arm to 3.", "", "Set the monitor arm to 3.")]
bad += [(t, "after", before, words.ended(t, before), "should be", w) for t, before, w in ENDED if words.ended(t, before) != w]
# numbers as they are said and as they are written down: how loud, how far, how long. None is for the brain
HOW_LOUD = {"Set the volume to, uh, 30.": 30, "volume two please": 2, "volume two percent": 2, "volume too fifty": 50, "turn the volume down to like 20": 20, "turn down the volume to fifteen": 15, "set the volume to maximum": 100, "volume up to 60": 60,
            "volume up 10": None, "volume down five": None, "volume up 5 percent": None, "lower the volume by 10": None, "volume 12.5": None, "volume one twenty": None, "volume for": None, "volume too low": None}
HOW_FAR = {"go back twenty-five seconds": dict(by=-25), "skip ahead 120 seconds": dict(by=120), "skip ahead a hundred and five seconds": dict(by=105), "go back 2 minutes and 30 seconds": dict(by=-150), "go back five more seconds": dict(by=-5), "go back a minute and a half": dict(by=-90),
           "go to the five minute mark": dict(to=300), "jump to 2:30": dict(to=150), "go to 2:75": None, "go to the last minute": None, "go to the board minutes": None, "skip forward to minutes": None, "skip ahead 1.5 minutes": None, "I have to go in two minutes": None}
HOW_LONG = {"set a timer for one hundred and twenty seconds": 120, "two hundred and forty second timer": 240, "remind me in a hundred and five minutes to call Sam": 6300, "set a half minute timer": 30, "set a timer for half a minute": 30, "timer for fifteen minutes": 900, "timer for fifty minutes": 3000,
            "set a full minute timer": None, "set a timer for to minutes": None, "set a timer for five to ten minutes": None, "set a timer for one hundred eggs": None}
as_loud = lambda t: (r := reflex.find(t, Page(), desktop=Desktop())) and r.kind == "pc" and r.value.get("to") or None          # "up 10" is ten more, and not to ten
as_long = lambda t: (reflex.clock(reflex.plain(t)) or [None])[0]
bad += [(t, f(t), "should be", w) for f, rows in ((as_loud, HOW_LOUD), (lambda t: reflex.moves(reflex.plain(t)), HOW_FAR), (as_long, HOW_LONG)) for t, w in rows.items() if f(t) != w]
ONE_REQUEST = {("click twenty-five", "Click 25."): True, ("send 1,000 dollars", "send 1000 dollars"): True, ("send 1,200", "send 200"): False, ("set it to fifteen", "set it to fifty"): False, ("set it to 1.5", "set it to 15"): False, ("click twenty-five", "don't click 25"): False}
bad += [(t, words.same_request(*t), "should be", w) for t, w in ONE_REQUEST.items() if words.same_request(*t) != w]
for b in bad:
    print("WRONG", *b)
n = sum(map(len, (AT_ONCE, FOR_THE_BRAIN, UNFINISHED, TIMERS, NO_TIMER, REQUESTS, GOODBYE, NO_GOODBYE, WAITS, ENDED, HOW_LOUD, HOW_FAR, HOW_LONG, ONE_REQUEST)))
print(f"{n - len(bad)}/{n}"); sys.exit(bool(bad))
