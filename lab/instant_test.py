"""What is done at once, without a model: never on half a sentence, and in loose words as well. No window, no model.

    python lab/instant_test.py
"""
import sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(ROOT / "lab")]; sys.stdout.reconfigure(encoding="utf-8")
import threading
import byname, draw, effects, pilot, reflex, words
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    if not ok: print("FAIL", name, f"| {seen!r}"[:400], flush=True)


def row(i, role, label, value=None): return dict(id=i, role=role, label=label, value=value, web=True, enabled=True, selected=None, at=[0, 0, 9, 9])
def tab(i, label, on=False): return dict(id=i, label=label, selected=on, role="TabItem")


class Page:
    """A video page with a search box, some tabs, and one whose title ends in a very common word."""
    at, url = dict(window_id=1), "https://www.youtube.com/watch?v=abcdefg"
    tabs = [tab(20, "A song - YouTube", True), tab(21, "Tool: talk to your PC, it works with you."), tab(22, "Home / X"), tab(23, "Things to look up")]
    body = [row(1, "Edit", "Search"), row(2, "Button", "Share"), row(3, "Hyperlink", "Row 2", "https://a.example/")]
    def tap(self): pass


class Elsewhere(Page):
    tabs = [tab(20, "A song - YouTube"), tab(22, "Home / X", True)]; url = "https://x.com/home"


class Desktop:
    seen = {}
    def has(self, name): return name in ("discord", "calculator")
    def running(self, name): return None
    def elsewhere(self, pick, here=None): return None


def drawing(*kinds, ago=5, batches=1):
    """The drawing add-on, with something of ours on the screen, drawn a few seconds ago."""
    d = object.__new__(draw.Draw); d.host = Fake(terppilot=None); d.drawn_at = time.time() - ago
    d.made = [dict(id=str(n), k=k, name=k, words="", raw=None, batch=n % batches) for n, k in enumerate(kinds)]; return d


def at_once(text, page=Page, d=None):
    """What the instant path does with these words, asked the same way as in the app: each part on its own, the add-ons first."""
    out = []
    for piece in reflex.parts(text):
        step = d.quick(reflex.plain(piece), None) if d else None
        out.append(("draw", "undo" if step.get("undo") else "clear" if step.get("clear") else step) if step else (r := reflex.find(piece, page(), desktop=Desktop())) and (r.kind, r.value if isinstance(r.value, str) else r.name))
    return out


# ---- never on half a sentence ------------------------------------------------------------
for text in ("Can you search on the search bar for some...", "Search on YouTube.", "Can you search on YouTube?", "Search for some", "Search for something", "Search for something like", "Look up a", "Look up like a", "Search a", "Search up",
             "Search the", "Search YouTube", "Search on here", "Search it", "search that up", "Can you search this song?", "search bar", "search on", "search him up"):
    check("no search for a leftover: " + text, at_once(text) == [None], at_once(text))
check("the other half of the sentence is done", at_once("Get rid of that and then search on YouTube.", d=drawing("ring")) == [("draw", "undo"), None], at_once("Get rid of that and then search on YouTube.", d=drawing("ring")))
for text in ("Search YouTube", "Search on YouTube.", "Can you search on YouTube?"):
    check("the site he named comes up: " + text, at_once(text, Elsewhere) == [("tab", "A song - YouTube")], at_once(text, Elsewhere))
    check("  and there is a little time for the rest", words.trails(text) and not reflex.shaped(text), text)
check("Search by itself is no half sentence", not words.trails("Search.") and not words.trails("Click on search"))
check("a place that begins with Google is no search", at_once("Google Maps") == [("go", reflex.HOMES["google maps"])], at_once("Google Maps"))
for text, what in {"search for lofi hip hop": "lofi hip hop", "search YouTube for lofi": "lofi", "search up lofi": "lofi", "search lofi on YouTube": "lofi", "google best pizza in miami": "best pizza in miami", "look for youtube": "youtube", "search for up the hill": "up the hill", "search for this is america": "this is america"}.items():
    got = at_once(text); check("a real search is still one: " + text, got[0] and got[0][0] in ("search", "site") and got[0][1].endswith("results for " + what), got)
for text in ("search my files for the lease", "Search my computer for the lease.", "search all my files for lease", "search through my downloads for the invoice", "search the code for todo", "search our chat for the address", "search downloads for the invoice",
             "look for my tax return", "look for my lease in my documents", "search for the photo from Rome in my pictures", "search for a file called lease", "search for emails from Ana", "search for my favorite band", "search my name"):
    check("his own things are not put into the search box of a website: " + text, at_once(text) == [None], at_once(text))
import tongue
for code, text, want in (("de", "Such nach meinem Mietvertrag", None), ("de", "Suche nach einer Datei namens Mietvertrag", None), ("de", "Suche nach Flügen nach Oslo", "results for flügen nach oslo"), ("es", "Busca en mis archivos el contrato", None),
                         ("es", "Busca en internet un fontanero", "google results for un fontanero"), ("fr", "Cherche des vols pour Oslo", "results for des vols pour oslo"), ("it", "Cerca voli per Oslo", "results for voli per oslo")):
    tongue.use(code); got = reflex.find(tongue.en(text), Page(), desktop=Desktop()); check("and in the other languages: " + text, (got and got.name) == want, got)
tongue.use("en")
class Has(Desktop):
    def has(s, name): return name == "discord"
check("nor is what he wants looked up in a program he has", reflex.find("search discord for the address", Page(), desktop=Has()) is None and reflex.find("search gifts for dad", Page(), desktop=Has()).name == "results for gifts for dad")
for text, what in {"search the web for lease": "lease", "search the internet for lease law": "lease law"}.items():
    got = at_once(text); check("the web is the web, and not this site: " + text, got == [("site", "google results for " + what)], got)
for text in ("search the best recipe for lasagna", "search for jobs in computer science", "search for videos of cats", "search for documents about the moon landing", "search for a way to clean the drive", "search windows for sale", "search table for two", "search my heart will go on"):
    got = at_once(text); check("and all else is searched where he is: " + text, got[0] and got[0][0] == "search", got)
class Wiki(Page):
    tabs = [tab(20, "Cat - Wikipedia", True), tab(22, "Home / X")]; url = "https://en.wikipedia.org/wiki/Cat"
for page_, name in ((Page, "YouTube"), (Wiki, "Wikipedia")):
    got = at_once("Look up Alan Turing.", page_); check("look up searches on " + name, got[0] and got[0] == ("search", "results for alan turing"), got)
for text in ("Look up Alan Turing.", "look up what a tide is"): check("elsewhere it can be a question: " + text, at_once(text, Elsewhere) == [None], at_once(text, Elsewhere))
class Results(Page):
    tabs = [tab(20, "Wikipedia - Google Search", True), tab(22, "YouTube tips")]; url = "https://www.google.com/search?q=wikipedia"
class Fan(Results):
    tabs = [tab(20, "How I left YouTube", True), tab(22, "Home / X")]; url = "https://youtube.com.example.org/a"
for page_ in (Results, Fan): check("a tab that only has the word in its name is not that site: " + page_.tabs[0]["label"], at_once("Look up Alan Turing.", page_) == [None], at_once("Look up Alan Turing.", page_))
class Low(Wiki): body = [row(2, "Hyperlink", "Purring", "https://en.wikipedia.org/wiki/Purr")]
got = reflex.find("Look up Alan Turing.", Low(), desktop=Desktop()); check("far down an article, where its search box is out of sight", got and got.kind == "search" and got.value == (None, "alan turing", "https://en.wikipedia.org/w/index.php?search=alan+turing"), got)
class Boxed(Wiki): body = [row(1, "Edit", "Search Wikipedia"), row(2, "Hyperlink", "Purring", "https://en.wikipedia.org/wiki/Purr")]
for text in ("Look up Alan Turing on Wikipedia.", "search for Alan Turing on Wikipedia", "Search Alan Turing in Wikipedia"):
    for page_ in (Low, Boxed): got = reflex.find(text, page_(), desktop=Desktop()); check("on Wikipedia already, so it is searched there and only for the name: " + text, got and got.kind == "search" and got.value == (None, "alan turing", "https://en.wikipedia.org/w/index.php?search=alan+turing"), got)
    check("anywhere else the model goes there first: " + text, at_once(text, Elsewhere) == [None], at_once(text, Elsewhere))
class Unread(Wiki):                             # which page it is, is only known once it has been read
    def __init__(s): s.url = "https://x.com/home"
    def look(s): s.url = Wiki.url; return s.body
p = Unread(); got = reflex.find("search for Alan Turing on Wikipedia", p, p.look, Desktop()); check("the page is read before its address is believed", got and got.value and got.value[2] == "https://en.wikipedia.org/w/index.php?search=alan+turing", got)
for text in ("Scroll to the comments.", "scroll down so I can see the comments", "Show me the comments", "go down to the comment section"): check("the comments of a video: " + text, at_once(text) == [("down to", "Comments")], at_once(text))
check("elsewhere the model looks for them", at_once("Scroll to the comments.", Elsewhere) == [None], at_once("Scroll to the comments.", Elsewhere))
class Hub(Wiki): url, tabs, body = "https://fr.wikipedia.org/wiki/GitHub", [tab(1, "GitHub \u2014 Wikip\u00e9dia", True)], [row(2, "Hyperlink", "Git", "https://fr.wikipedia.org/wiki/Git")]
for text in ("Look up Alan Turing.", "search for Alan Turing"): got = reflex.find(text, Hub(), desktop=Desktop()); check("an article about GitHub is not GitHub: " + text, got and got.kind == "search" and got.value == (None, "alan turing", "https://fr.wikipedia.org/w/index.php?search=alan+turing"), got)
for name, part in (("1,204 Comments", True), ("Comments", True), ("22,284 comments ", True), ("1.2K Comments", True), ("Comments are turned off. Learn more", True), ("Reading Your Comments", False), ("Comments that made us laugh", False), ("7 comments that changed chess", False)): check(f"is that the heading of the comments? {name}", bool(reflex.SECTION.fullmatch(name)) == part)
class Tags(Page):
    body = [row(1, "Hyperlink", "C++", "https://a.example/cpp"), row(2, "Hyperlink", "C", "https://a.example/c"), row(3, "Hyperlink", "C#", "https://a.example/cs"), row(4, "Button", "Notepad++ (free)")]
for text, name in (("Click C++.", "C++"), ("click on C plus plus", "C++"), ("click Notepad++", "Notepad++ (free)")): check("names with a plus on a page: " + text, at_once(text, Tags) == [("click", name)], at_once(text, Tags))
for text in ("look up what a tide is", "look it up"): check("no search on YouTube: " + text, at_once(text) == [None], at_once(text))
for text in ("Skip.", "skip it", "Skip this", "skip that one"): check("on a video an advert goes first: " + text, at_once(text) == [("pc", "skipped")], at_once(text))
check("skip the ad", at_once("Skip the ad.") == [("pc", "skipped the ad")], at_once("Skip the ad."))
for text in ("skip this video", "next video"): check("the next video, advert or not: " + text, at_once(text) == [("pc", "next")], at_once(text))
for text in ("Skip.", "skip this"): check("anywhere else the next song: " + text, at_once(text, Elsewhere) == [("pc", "next")], at_once(text, Elsewhere))
for text in ("go to you", "Thanks. Can you go to You", "go to up", "open it", "switch to that", "go to look"):
    check("no tab for a common word: " + text, at_once(text, d=None)[0] is None, at_once(text))
check("a tab by its real name", at_once("go to the Things to look up tab") == [("tab", "Things to look up")], at_once("go to the Things to look up tab"))
for text in ("go to You", "go to Red", "open Git", "open Disc", "click on Notif", "get rid of that", "close this"): check("may go on: " + text, reflex.half(text))
for text in ("go to YouTube", "go home", "scroll down", "pause the video", "open Discord", "mute", "go back", "refresh the page", "click on settings", "do that for me"): check("is all of it: " + text, not reflex.half(text))
for text in ("scroll", "scroll down to the", "scroll the", "scroll down just", "pause the", "put it on", "refresh the", "give it a", "go down a", "stop the", "scroll a"):
    check("half of it is not taken for more: " + text, text == "scroll" or not reflex.shaped(text), reflex.plain(text))


# ---- loose words ---------------------------------------------------------------------------
UP = drawing("ring")
LOOSE = {
    ("scroll", "down"): ["You can scroll down a bit more now", "scroll it down for me a tiny bit", "just scroll a little bit further down please", "Could you maybe scroll the page down some more?", "scroll down one more time", "go down a tad", "move the page down a little",
                         "would you mind scrolling down a bit", "scroll me down a page", "a little further down please", "yo scroll down some more real quick"],
    ("scroll", "up"): ["scroll it back up a bit", "you can go back up a little", "bring me back up a bit", "Can you scroll this page up just a little?", "scroll up again for me would you"],
    ("scroll", "top"): ["scroll all the way back up", "just scroll all the way up to the top please"], ("scroll", "bottom"): ["scroll all the way down", "Okay, scroll down to the very end of the page"],
    ("draw", "undo"): ["you can take that off my screen now", "just get rid of that please", "alright take it down", "you can hide that now thanks", "make that go away", "get that off my screen", "could you wipe that off the screen", "take this off for me"],
    ("draw", "clear"): ["you can get rid of the drawing now", "take all of that off my screen", "please make those drawings disappear", "get rid of the circle you drew", "I'm done with the drawing", "clear all of that away", "you can remove everything you drew"],
    ("pc", "pause"): ["pause that for a second", "can you put the video on pause", "stop the music for me", "hit pause real quick", "just pause whatever's playing", "stop playing that please", "kill the music", "would you mind pausing it for a sec"],
    ("page", "reload"): ["give the page a quick refresh", "can you refresh this thing one more time", "just refresh my page real fast", "hit refresh for me", "reload the whole page again please", "you can reload it now"]}
# ---- and what only sounds like it --------------------------------------------------------------
ALIKE = ["get rid of the second row", "scroll through the reasons why", "scroll down to the reviews", "scroll until you see a cat", "scroll the list on the left", "scroll down and up", "scroll down two pages", "don't scroll down", "why did you scroll down",
         "what happens when I scroll down", "scroll back", "scroll way down", "get rid of the second drawing", "get rid of the ads", "take that down in my notes", "take the trash out", "clear my schedule", "clear the table", "close the account",
         "remove the picture", "remove my drawing", "hide the taskbar", "make that bigger", "take it easy", "take it home", "get that done", "wipe the slate clean", "make it up", "make it out", "clean this up", "take it up", "I'm done with the report", "erase the second paragraph",
         "pause the download", "pause my subscription", "put it on my calendar", "stop the recording", "stop the timer", "cut the video in half", "kill the process", "turn off the video", "stop sharing my screen", "pause and think about it", "keep playing with the numbers",
         "refresh my memory", "give it a try", "give the page a title", "reload the ammo", "press the button", "refresh the data in the table", "move that down", "go up to the third one", "take me up on that", "bring me a coffee", "hit the gym"]
done = [(text, want, at_once(text, d=UP)) for want, texts in LOOSE.items() for text in texts]
for text, want, got in done: check("at once: " + text, got == [want], got)
for text in ALIKE:
    got = at_once(text, d=UP); check("left to the brain: " + text, not any(got), got)
for want, texts in LOOSE.items():
    if want[0] != "draw":
        for text in texts: check("known as finished: " + text, reflex.shaped(text), reflex.plain(text))
print(f"     {sum(got == [want] for _, want, got in done)} of {len(done)} loose ones at once, {sum(any(at_once(x, d=UP)) for x in ALIKE)} of {len(ALIKE)} lookalikes")

# ---- talk that ends in the name of a button ----------------------------------------------------
class Buttons(Page): body = [row(n, "Button", x) for n, x in enumerate("Like Follow Share Subscribe Save Post Reply Delete Home".split(), 1)]
for text in ("Do you like it?", "do you like", "do you follow", "maybe like", "you should follow", "you can share", "can we post", "you could subscribe", "maybe delete", "like or whatever", "why don't you reply", "feel free to share", "do you close Discord", "do you pause"):
    check("no button for talk: " + text, not any(at_once(text, Buttons)), at_once(text, Buttons))
for text, name in {"follow": "Follow", "can you subscribe": "Subscribe", "please click on follow": "Follow", "go home": "Home"}.items():
    check("an order presses it: " + text, at_once(text, Buttons) == [("click", name)], at_once(text, Buttons))

for text in ("You can look at Chase again", "you should run my morning routine", "maybe remind me", "we can write that down"):
    check("the add-ons get every word: " + text, reflex.plain(text) == " ".join(words.clean(text)), reflex.plain(text))

# ---- a drawing of ours, and something of his -----------------------------------------------------
q = lambda text, d: (d.quick(reflex.plain(text), None) or {})
check("nothing of ours is up: these words are about something else", not any(q(x, drawing()) for x in ("get rid of that", "take it off my screen", "hide that", "close it", "get rid of the arrow", "make it go away", "delete everything")))
check("much later, \"that\" is about something else", not q("hide that", drawing("ring", ago=200)) and q("get rid of the drawing", drawing("ring", ago=200)).get("clear"))
late = drawing("ring", ago=20); late.host.terppilot = Fake(past=Fake(done=[Fake(at=time.time() - 5)]))
check("and so it is when something else was done since", not q("close it", late) and not q("hide that", late) and q("get rid of the drawing", late).get("clear"))
check("the kind of shape has to be one that is up", q("get rid of the arrow", drawing("point")).get("clear") and not q("get rid of the arrow", drawing("ring")) and not q("get rid of the chart", drawing("ring")))
check("a part of a bigger drawing is not all of it", not q("get rid of the arrow", drawing("box", "arrow", "text")) and q("get rid of the writing", drawing("board", "text", "arrow")).get("clear"))
check("a circle goes and the diagram stays: not decided here", not q("hide the arrow", drawing("ring", "arrow", batches=2)))
d = UP; d.host.terppilot = None; t = time.perf_counter(); [at_once(x, d=d) for x in ALIKE]; ms = 1000 * (time.perf_counter() - t) / len(ALIKE)
check("deciding takes next to nothing", ms < 5, ms); print(f"     {ms:.2f} ms for one sentence")

# ---- what a yes was for ----------------------------------------------------------------------
me = pilot.TerpPilot(None, None, lambda *a: False)
for called, says in {"the blue one at the bottom right": "Send", "the big round one": "Delete account", "the first of the three": "Buy now", "the green box": "Place order", "the one under the text": "Post", "the left one": "Publish", "the last one": "Remove all",
                     "the small one with the arrow": "Send to all", "the middle one": "Pay $40", "the grey one": "Uninstall"}.items():
    row = dict(id=3, role="Text", label=says, value=None, seen=True, box=(0, 0, 9, 9)); view = Fake(at=dict(window_id=0), app="x.exe", rows={3: row}, painted={3: row}, labels=[], title="")
    check(f"asked about {says}, whatever the brain calls it", me.risk(dict(do="point", target=called, id=3), view), called)
for before, now, alone, same in [("Theo", "Theo", False, True), ("Theo", "Priya", False, False), ("Theo", "Theo\nMaya", False, False), ("Theo\n5 min ago\n12 likes", "Theo\n6 min ago\n13 likes", False, True), ("Bill\n$12", "Bill\n$1,200", True, False), ("To Ada", "To Ada\nDraft saved", True, True),
                                 ("To Ada", "To everyone", True, False), ("", "Theo", False, False), ("Lamp x3", "Lamp x30", False, False), ("Room at 9:00", "Room at 10:00", False, False), ("Mail\n9:59", "Mail\n10:00", False, True), ("Clip\n1:02 / 3:45", "Clip\n1:03 / 3:45", False, True), ("Delete it?\nCloses in 9 seconds", "Delete it?\nCloses in 8 seconds", True, True),
                                 ("Home\nLive viewers\n19823", "Home\nLive viewers\n19870", True, True), ("Watching now: 9", "Watching now: 10", False, True), ("Views: 1,000", "Views: 10,000", True, False), ("Unread\n5", "Unread\n12", True, False), ("Theo online\n3", "Theo online\n4", True, False), ("Live viewers\n12\nTheo", "Live viewers\n13\nPriya", True, False), ("Quantity\n3", "Quantity\n4", True, False), ("Viewers\n$12", "Viewers\n$1,200", True, False)]:
    check(f"beside it was {before!r}, now {now!r}: {'the same' if same else 'something else'}", effects.same_place(before, now, alone) == same)


check("other words in the place of some are a swap, and what only came or was saved is not", effects.swapped("To: Priya\nNew mail", "To: Theo\nNew mail") and not effects.swapped("New mail", "Draft saved") and not effects.swapped("To: Priya", "To: Priya\n3 files"))


def native(rows, title="Orders", labels=("Total 3",)): return Fake(rows={i: dict(dict(enabled=True, selected=False, value=None), **r) for i, r in enumerate(rows)}, title=title, labels=list(labels))
base = [dict(role="Edit", label="To"), dict(role="List", label="Orders"), dict(role="ListItem", label="Ada", parent_index=1), dict(role="Button", label="Delete")]
more = lambda rows, **k: pilot.only_more(pilot.as_it_was(native(base)), pilot.as_it_was(native(rows, **k)))
check("a normal window: a new line in the list is no reason to forget his yes", more(base[:3] + [dict(role="ListItem", label="Theo", parent_index=1)] + base[3:]))
check("a list that fills up is another list", not more(base[:3] + [dict(role="ListItem", label=x, parent_index=1) for x in ("Theo", "Maya", "Ana", "Zoe")] + base[3:]) and not pilot.only_more(pilot.as_it_was(native(base[:2])), pilot.as_it_was(native(base[:3]))))
check("but a line that is gone, other words, another title, one that is selected or a filled box are", not any((more(base[:2] + base[3:]), more(base, labels=["Total 4"]), more(base, title="Mail"), more(base[:3] + [dict(role="Button", label="OK")] + base[3:]),
      pilot.only_more(pilot.as_it_was(native(base)), pilot.as_it_was(Fake(rows={**native(base).rows, 9: dict(role="ListItem", label="Theo", parent_index=1, selected=True, enabled=True, value=None)}, title="Orders", labels=["Total 3"]))),
      pilot.only_more(pilot.as_it_was(native(base)), pilot.as_it_was(Fake(rows={**native(base).rows, 0: dict(role="Edit", label="To", value="Bob", selected=False, enabled=True)}, title="Orders", labels=["Total 3"]))))))
def table(*lines, extra=(), labels=("Total 3",)):
    """Lines that all say the same, "Invoice", and are told apart by what stands in their cells. Each has a button of the same name."""
    rows = [*extra, dict(role="List", label="Orders")]; top = len(rows) - 1
    for who, much, on in lines:
        n = len(rows); rows += [dict(role="DataItem", label="Invoice", selected=on, parent_index=top), dict(role="Button", label="Open", parent_index=n), dict(role="Edit", label="Name", value=who, parent_index=n), dict(role="Edit", label="Amount", value=much, parent_index=n)]
    return native(rows + [dict(role="Button", label="Delete")], labels=labels)
ana, bob, zoe = ("Ana", "10", True), ("Bob", "20", False), ("Zoe", "5", False); held = lambda now, was=table(ana, bob): pilot.only_more(pilot.as_it_was(was), pilot.as_it_was(now))
off, on = lambda x: (*x[:2], False), lambda x: (*x[:2], True)
check("nothing changed, or a line with nothing but its name came: his yes holds", held(table(ana, bob)) and more([*base[:2], dict(role="ListItem", label="Theo", parent_index=1), *base[2:]]))
check("another line of the same name is selected: his yes was for the first", not held(table(off(ana), on(bob))))
check("the same, and a clock went on or a line came", not held(table(off(ana), on(bob), labels=["Total 3", "10:41"])) and not held(native([dict(role="List", label="Mail"), *(dict(role="ListItem", label=x, selected=s, parent_index=0) for x, s in (("Theo", False), ("Ana", False), ("Theo", True)))]),
      native([dict(role="List", label="Mail"), *(dict(role="ListItem", label=x, selected=s, parent_index=0) for x, s in (("Theo", True), ("Theo", False)))])))
check("two amounts in a list changed places", not held(table(("Ana", "20", True), ("Bob", "10", False))))
check("two words changed places", not held(table(ana, labels=["From", "Checking", "To", "Savings"]), table(ana, labels=["From", "Savings", "To", "Checking"])))
check("a line that was there has one more cell", not more([*base[:3], dict(role="Text", label="Paid", parent_index=2), *base[3:]]))

class Mails(pilot.Window):
    """A window full of lines, more than the brain is told. The key is only noted."""
    def __init__(self, count, on): super().__init__(self, 1, 1); self.did, self.on, self.count = [], on, count
    def read(self):
        self.rows = {i: dict(role="ListItem", label=f"Mail {i}", value="x" * 290, enabled=True, selected=i == self.on, parent_index=1000 + i // 50) for i in range(self.count)}
        self.title, self.app, self.labels, self.options, self.snapshot, self.tree, self.old = "Mail", "mail.exe", [], {}, "s", "", False
        self.text = "\n".join(r["label"] for r in self.rows.values()); return self
    def call(self, tool, **a): self.did.append(tool); return dict(ok=True, ms=1, text="", data={})
def deleted(count, on, then):
    """He is asked about the line that is selected, and by the time of his yes another one is. Is the key pressed?"""
    w = Mails(count, on).read(); L = pilot.TerpPilot(w, None, lambda what, about: setattr(w, "on", then) or True); L.steps, L.served, L.typed, L.prior, L.first, L.began, L.waited = [], 0, None, {}, None, 0, 0
    try: L.act(dict(do="key", keys="delete", careful="Delete the mail"), w)
    except pilot.Stop: pass
    return bool(w.did)
check("a key that he was asked about, and nothing else happened: it is pressed", deleted(9, 3, 3) and deleted(400, 300, 300))
check("another line is selected by then: it is not", not deleted(9, 3, 4))
check("nor when both stand so far down that the brain is not told of them", "Mail 300" not in Mails(400, 300).read().describe() and not deleted(400, 300, 301))

class Scrolled(pilot.Window):
    """A list of 150 with two buttons of one name beside it, scrolled by so much."""
    def __init__(self): super().__init__(self, 1, 1); self.did, self.top, self.on, self.last = [], 0, 3, "x"
    def read(self):
        at = lambda x, y, w=300: dict(frame=dict(x=x, y=y, w=w, h=20), enabled=True)
        rows = [dict(role="List", label="Mail", frame=dict(x=0, y=0, w=300, h=400)), dict(role="ScrollBar", label="Vertical", value=str(self.top), parent_index=0), *(dict(role="ListItem", label=f"Mail {i}", parent_index=0, selected=i == self.on, **at(0, 20 * i - self.top)) for i in range(149)),
                dict(role="ListItem", label="Mail 149", value=self.last, parent_index=0, **at(0, 2980 - self.top)), dict(role="Button", label="Delete", **at(400, 0, 50)), dict(role="Button", label="Delete", **at(400, 50, 50))]
        self.rows, self.title, self.app, self.labels, self.options, self.snapshot, self.tree, self.old = dict(enumerate(rows)), "Mail", "mail.exe", [], {}, "s", "", False
        self.text = "\n".join(r["label"] for r in rows); return self
    def call(self, tool, **a): self.did.append(tool); return dict(ok=True, ms=1, text="", data={})
def meanwhile(step, **then):
    """He is asked, and before his yes this happens. Is it done?"""
    w = Scrolled().read(); L = pilot.TerpPilot(w, None, lambda *_: w.__dict__.update(then) or True); L.steps, L.served, L.typed, L.prior, L.first, L.began, L.waited = [], 0, None, {}, None, 0, 0
    try: L.act(step, w)
    except pilot.Stop: pass
    return bool(w.did)
for step in (dict(do="click", id=152), dict(do="key", keys="delete", careful="Delete the mail")):
    check(f"he scrolls the list while he is asked, to look: his yes to the {step['do']} holds", meanwhile(step) and meanwhile(step, top=1000))
    check("  but not if another line was selected as well, or one says something else", not meanwhile(step, top=1000, on=60) and not meanwhile(step, top=2700, last="y") and not meanwhile(step, last="y", top=400))

# ---- a number the brain gave before the window was read again, and several controls have that name -----------------------------
def aimed(was, now, id, name="Open"):
    """Which number is pressed, or nothing."""
    L = pilot.TerpPilot(None, None, lambda *a: False); w = Fake(rows=was.rows, at=dict(window_id=1), blind=False, old=False, tree="", url=""); L.names = byname.Names(w, 0); w.rows = now.rows
    try: return L.still(dict(do="click", id=id), w, ("Button", name))["id"]
    except pilot.Stop as e: return None
three = table(ana, bob, zoe)                    # their buttons are 2, 6 and 10
check("the window is as it was: the same number", aimed(three, table(ana, bob, zoe), 6) == 6)
check("a line came above: the number moves along", aimed(table(ana, bob), three := table(zoe, ana, bob), 6) == 10 and aimed(table(ana, bob), three, 2) == 6, aimed(table(ana, bob), three, 6))
check("a line above is gone", aimed(table(ana, bob, zoe), table(bob, zoe), 6) == 2)
check("one went and one came, so there are as many as before", aimed(table(ana, bob, zoe), table(bob, zoe, ("Kim", "7", False)), 6) == 2)
check("its own line is gone, and the next one stands in its place: not pressed", aimed(table(ana, bob, zoe), table(ana, zoe), 6) is None and aimed(table(ana, bob, zoe), table(ana, zoe, ("Kim", "7", False)), 6) is None)
check("only the number beside it changed: still that one", aimed(table(ana, bob), table(ana, ("Bob", "21", False)), 6) == 6 and aimed(table(ana, bob), table(("Ana", "11", True), ("Bob", "20", False)), 6) == 6)
kim = "Kim", "7", False
check("its own line became another one, and all the others stayed: not pressed", aimed(table(ana, bob, zoe), table(ana, kim, zoe), 6) is None, aimed(table(ana, bob, zoe), table(ana, kim, zoe), 6))
check("one line is left of several: only pressed if it is that one", aimed(table(ana, bob), table(ana), 6) is None and aimed(table(ana, bob), table(bob), 6) == 2 and aimed(table(ana, bob), table(bob), 2) is None, [aimed(table(ana, bob), table(x), n) for x, n in ((ana, 6), (bob, 6), (bob, 2))])
check("the last line moved up, so its old number is none at all: still found", aimed(table(ana, bob, zoe), table(bob, zoe), 10) == 6)
check("there was one line, and now there are two", aimed(table(bob), table(bob, kim), 2) == 2 and aimed(table(bob), table(kim, bob), 2) == 6 and aimed(table(bob), table(ana, kim), 2) is None, [aimed(table(bob), table(*x), 2) for x in ((bob, kim), (kim, bob), (ana, kim))])
flat = lambda n, *more: native([*more, *[dict(role="Button", label="Open")] * n]); check("nothing tells them apart: the number holds as long as nothing came or went", aimed(flat(3), flat(3), 1) == 1 and aimed(flat(3), flat(2), 1) is None and aimed(flat(3), flat(3, dict(role="Button", label="New")), 1) is None)
big = lambda n: table(*[(f"Name {i}", str(i), False) for i in range(n)]); one, two = big(100), big(101); t = time.perf_counter(); got = aimed(one, two, 6); ms = 1000 * (time.perf_counter() - t); check("a hundred of them take no time", got == 6 and ms < 200, (got, ms)); print(f"     {ms:.0f} ms to tell which of 100 it is")
one, two = big(1200), big(1201); t = time.perf_counter(); got = aimed(one, two, 4798); ms = 1000 * (time.perf_counter() - t); check("nor do as many as a window can have", got == 4798 and ms < 500, (got, ms))
round_ = native([dict(role="Group", label="A", parent_index=1), dict(role="Group", label="B", parent_index=0), dict(role="ListItem", label="C", parent_index=0)]); round_.sought, round_.cut = "", (0, 0, False); done = []
threading.Thread(target=lambda: done.append((pilot.as_it_was(round_), pilot.knobs.crowd(round_))), daemon=True).start(); time.sleep(.3); check("two controls that say they stand in each other do not hold it up", done)
print(f"{good}/{good + bad}", flush=True); sys.exit(bool(bad))
