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
FOR_THE_BRAIN = ["like", "what did I say yes to today", "what did I say no to yesterday", "Send this to my phone: buy milk.", "Tell my phone when the render is done.", "tell my phone the render is done", "find my phone", "click like", "open Twitter for me and search for cats", "What's on my home page?", "I'm going home", "show me a joke", "delete the post", "how do I go back in time", "go to bed", "open the sales report",
                 "search in the search box for some...", "search the search bar", "volume", "yes", "no", "close it", "read the first post", "what does the first headline say",
                 "Draw me a diagram of how a rocket gets to orbit.", "Show me how to turn on dark mode here.", "Show me how to do this with the keyboard.", "with the keyboard", "add an order for Ada, two brass gears, high priority, gift wrapped"]          # from the front page
FOR_THE_BRAIN += ["What's on port 3000?", "Free port 3000", "Why can't I delete report.docx?", "force report.docx free"]          # what the add-on ports is asked
FOR_THE_BRAIN += ["bring back what I just dictated", "type that again here"]          # dictated.py takes these
# he is not done yet
UNFINISHED = ["Open the", "Go to", "Go to the", "click on", "Turn the volume to", "open Twitter and"]
TIMERS = {"Set a timer for 8 seconds for the pasta.": (8, "pasta"), "Set a ten minute timer.": (600, None), "set a 10-minute timer for the chicken": (600, "chicken"), "start a pasta timer for ten minutes": (600, "pasta"),
          "timer for half an hour": (1800, None), "set a timer for an hour and a half": (5400, None), "set a timer for 1 minute and 30 seconds": (90, None), "remind me in ten minutes to call mom": (600, "to call mom"),
          "remind me to check the oven in 5 minutes": (300, "to check the oven"), "Can you set a timer for a minute?": (60, None), "5 minute timer": (300, None)}
NO_TIMER = ["set a timer", "set a timer for eight", "set a timer for ten minutes and open YouTube", "remind me to send the video in the morning", "set two timers for five minutes", "cancel the timer",
            "remind me in ten minutes to check the page and tell me what it says", "set a timer for ten minutes for the pasta and five minutes for the eggs", "how long is left on the timer",
            "five more minutes on the pasta", "add five minutes to the timer", "take two minutes off", "pause the timer", "carry on with the timer", "pause"]
REQUESTS = {"Open Hacker News and tell me the top story.": 2, "Open Discord. Click general.": 2, "Refresh the page and then read me the headline": 2, "search for salt and pepper": 1,
            "Write a note that says see you on Friday, but leave it unsent.": 1, "My sister moves on Monday. Write her a card.": 1,
            "Two things. One, go mute the radio. And then open my notes.": 2,
            "Search rainy piano in the search bar and select a song": 2, "Good. Can you search? Rainy piano in the search bar and then choose one.": 2, "search for pick and roll": 1, "search for the, um, search for rainy piano": 1,
            'Search for "compare and select the best plan"': 1, "Search for \u201ccompare and open the best plan\u201d and play the first one": 2}
FOR_THE_BRAIN += ["mark that: great fight", "mark that as read"]           # a chapter only while OBS records, see obs_test.py
GOODBYE = ["hang up", "okay goodbye", "thanks, that's all, bye"]
NO_GOODBYE = ["turn it off", "say goodbye to Sam for me", "shut down the PC", "thank you", "that's it"]


FOR_THE_BRAIN += ["close the duplicate tabs", "close all the YouTube tabs", "close all tabs but this one"]          # manytabs.py takes the first two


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
for b in bad:
    print("WRONG", *b)
n = sum(map(len, (AT_ONCE, FOR_THE_BRAIN, UNFINISHED, TIMERS, NO_TIMER, REQUESTS, GOODBYE, NO_GOODBYE, WAITS, ENDED)))
print(f"{n - len(bad)}/{n}"); sys.exit(bool(bad))
