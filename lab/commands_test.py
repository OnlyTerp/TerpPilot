"""Which words count as a short command, and what they would press. No window, no model, no sound.

    python lab/commands_test.py

Add your own way of saying something to one of the lists below. If it fails, the rule to change is in reflex.py or words.py.
"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import reflex, tongue, words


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
NO_TIMER = ["set a timer", "set a timer for eight", "set a timer for ten minutes and open YouTube", "remind me to send the video in the morning", "set two timers for five minutes", "cancel the timer",
            "remind me in ten minutes to check the page and tell me what it says", "set a timer for ten minutes for the pasta and five minutes for the eggs", "how long is left on the timer"]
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
# ---- which control a short command presses ---------------------------------------
ROLE = dict(b="Button", l="Hyperlink", t="TabItem", m="MenuItem", r="RadioButton", i="ListItem", c="CheckBox", o="ComboBox", e="Edit", x="Text")


def window(*lines, tabs=(), web=True):
    """A window as it looks: one text for each line of it, from the left to the right. "b:Edit" is a button called Edit, "b-:Edit" one that cannot be pressed now, and "" leaves the place empty."""
    rows = [dict(id=100 * y + x, role=ROLE[kind[0]], label=name, value=f"https://shop.example/{100 * y + x}" if kind[0] == "l" else None, enabled="-" not in kind, selected=None, at=(200 * x, 40 * y, 200 * x + 150, 40 * y + 30), **({"web": True} if web else {}))
            for y, line in enumerate(lines) for x, one in enumerate(line.split(" | ")) if one for kind, _, name in [one.partition(":")]]
    return type("Window", (), dict(at=dict(window_id=1), url="https://shop.example/", body=rows, tabs=[tab(9000 + n, name, not n) for n, name in enumerate(tabs)], **(dict(tap=lambda self: None, lands=lambda self, box, x, y: True) if web else {})))()


# what he says in this window: the name of what is pressed, with #2 behind it for the second one of that name. BRAIN: two things fit, or it is not certain, so nothing may be pressed here
BRAIN = ""
SCREENS = [
    (window("l:Home | l:Orders (3 new) | l:Customers | l:Invoices | l:Settings | b:Log out", "x:Ada Lovelace | b:Edit | b:Archive", "x:Alan Turing | b:Edit | b:Archive", "x:Grace Hopper | b:Edit | b:Archive", "b:Save | b:Save as | b:Export (CSV) | b:New customer",
            tabs=("Orders - Shop", "lofi - YouTube", "Hacker News", "Invoices 2025 - Drive")), {
        "click save": "Save", "Click the save button.": "Save", "press save": "Save", "hit save please": "Save", "save": "Save", "click save as": "Save as", "click the save as button": "Save as", "click on export": "Export (CSV)", "open the customers page": "Customers", "go to orders": "Orders (3 new)",
        "customers": "Customers", "go home": "Home", "open my settings": "Settings", "open preferences": "Settings", "click log out": "Log out", "click new customer": "New customer", "click the settings link": "Settings", "can you click on invoices for me": "Invoices", "settings": "Settings",
        "click the first edit button": "Edit", "click the second edit button": "Edit#2", "Click the third edit button, please.": "Edit#3", "click the second edit": "Edit#2", "press the top edit button": "Edit", "open the second edit link": BRAIN, "click the fourth edit button": BRAIN,
        "click the last edit button": BRAIN, "click the second to last edit button": BRAIN, "click the bottom edit button": BRAIN, "click the edit button below": BRAIN, "click the one below": BRAIN, "click the second one": BRAIN, "click the second button": BRAIN, "click the first button": BRAIN,
        "click the edit button next to Ada": "Edit", "click the edit button next to Alan Turing": "Edit#2", "click edit next to Grace": "Edit#3", "press the archive button next to Alan": "Archive#2", "click the edit button for Ada": "Edit", "click the edit button beside Hopper": "Edit#3",
        "click the edit button next to Bob": BRAIN, "click the button next to Ada": BRAIN, "click save next to Ada": BRAIN, "click edit next to archive": BRAIN,
        "click edit": BRAIN, "edit": BRAIN, "click the edit button": BRAIN, "click archive": BRAIN, "click customer": BRAIN, "click saved": BRAIN, "click safe": BRAIN, "click invoice": BRAIN, "click export as PDF": BRAIN, "click savings": BRAIN, "click new": BRAIN, "click log in": BRAIN, "log in": BRAIN, "click sign out": BRAIN,
        "click custommers": "Customers", "click Setings": "Settings", "go to the YouTube tab": "tab lofi - YouTube", "click the YouTube tab": "tab lofi - YouTube", "click on the hacker news tab": "tab Hacker News", "switch to the second tab": "tab lofi - YouTube", "go to the third tab": "tab Hacker News", "open the first tab": "tab Orders - Shop",
        "go to the ninth tab": BRAIN, "click the second tab": BRAIN, "open the invoices tab": "tab Invoices 2025 - Drive", "click save or save as": BRAIN, "don't click save": BRAIN, "click everything": BRAIN, "click it": BRAIN, "click on that": BRAIN, "click": BRAIN}),
    (window("l:Home | t:All | t:Mentions | b:New folder | b:New | b:More", "i:Report March 2026 | i:Report April 2026 | i:Report 2025 | i:Notes", "b:Select | b:Show more | b:First | b:Prev | b:2 | b:3 | b:Next | b:Last", tabs=("Files",)), {
        "click mentions": "Mentions", "open the mentions tab": "Mentions", "go to all": "All", "click the all tab": "All", "click new folder": "New folder", "click new": "New", "click more": "More", "click show more": "Show more", "show more": "Show more", "next": "Next", "click next": "Next", "click the next button": "Next",
        "go to the next page": "Next", "click report March 2026": "Report March 2026", "open report April 2026": "Report April 2026", "click report 2025": "Report 2025", "click select": "Select", "open notes": "Notes", "click the first page": "First",
        "select all": BRAIN, "select all of them": BRAIN, "check all": BRAIN, "click folder": BRAIN, "click the folder button": BRAIN, "open the first folder": BRAIN, "click the first button": BRAIN, "click the first link": BRAIN, "click the last button": BRAIN, "click the last link": BRAIN, "click the first icon": BRAIN, "open a new tab": BRAIN, "click the new tab": BRAIN, "click the last tab": BRAIN, "click the next tab": BRAIN,
        "click report": BRAIN, "open the March report": BRAIN, "open the report from March": BRAIN, "click report March": "Report March 2026", "click report May 2026": BRAIN, "click report March 2025": BRAIN, "click report 2026": BRAIN, "click the third one": BRAIN, "show me the first report": BRAIN, "show less": BRAIN, "open the folder": BRAIN, "select the last one": BRAIN, "click note": BRAIN}),
    (window("l:Account | l:My account | b:Week | b:This week | b:Start | b:Start now | b:Buy | b:Not now", "l:Orders | l:My orders | b:Open settings | l:Settings | b:Check in | b:In | b:Call me", "b:Try | b:Try it for me | b:Pay | b:Pay later", tabs=("Plan",)), {
        "click my account": "My account", "click account": "Account", "go to my account": "My account", "click this week": "This week", "click week": "Week", "click start now": "Start now", "click start": "Start", "click not now": "Not now", "open my orders": "My orders", "open orders": "Orders", "click open settings": "Open settings",
        "open settings": "Open settings", "check in": "Check in", "click check in": "Check in", "click in": "In", "click try it for me": "Try it for me", "click try": "Try", "click call me": "Call me", "click pay later": "Pay later", "click start please": "Start", "click start right now": "Start", "click last week": BRAIN, "click that week": "Week", "click buy now": "Buy", "click next week": BRAIN, "click a call": BRAIN}),
    (window("l:Order 1002345 | l:Order 1002346 | l:Ticket AB120034", "b:Step 1 | b:Step 2 | b:Step 3 | l:Chapter 12 | l:Version 2.1 | l:Version 2.10", "l:Pull requests 12 | l:Inbox 4 unread | l:1.2k followers | b:Top 10", tabs=("Work",)), {
        "click order 1002345": "Order 1002345", "open order 1002346": "Order 1002346", "click order 1002344": BRAIN, "open order 1002356": BRAIN, "open ticket AB120034": "Ticket AB120034", "open ticket AB120035": BRAIN, "click step 2": "Step 2", "click step two": "Step 2", "click step three": "Step 3", "click step 4": BRAIN, "click step": BRAIN, "click step one": "Step 1",
        "open chapter 12": "Chapter 12", "open chapter twelve": "Chapter 12", "open chapter 2": BRAIN, "open chapter 1": BRAIN, "open version 2.1": "Version 2.1", "open version 2.10": "Version 2.10", "open version 2": BRAIN, "open version 21": BRAIN, "click pull requests": "Pull requests 12", "go to the inbox": "Inbox 4 unread", "open followers": "1.2k followers",
        "click top ten": "Top 10", "click top 10": "Top 10", "click order": BRAIN, "click orders": BRAIN, "click the second step": BRAIN, "click the second order": BRAIN, "click 2": BRAIN, "open order ten": BRAIN}),
    (window("t:Contacts | t:Installed | t:Imported | t:County | t:Archived", "l:Robert Johnson | l:Hansen | l:Marielle Anderson | l:Statistics | l:Organisation | l:Catherine", "b:Subscribe | b:Following | b:Unpublish", tabs=("People",)), {
        "click contacts": "Contacts", "click contracts": BRAIN, "open the contracts": BRAIN, "click installed": "Installed", "click installer": BRAIN, "click importer": BRAIN, "open country": BRAIN, "click archives": BRAIN, "click Robert Johnston": BRAIN, "click Robert Jonson": "Robert Johnson", "open Roberta Johnson": BRAIN, "click Marielle Andersen": "Marielle Anderson",
        "click Mariele Anderson": "Marielle Anderson", "click Hanson": BRAIN, "click organization": "Organisation", "click statistic": BRAIN, "click statistics": "Statistics", "click Katherine": BRAIN, "open Catharine": "Catherine", "click unsubscribe": BRAIN, "click subscribed": BRAIN, "click follow": BRAIN, "click follower": BRAIN, "click publish": BRAIN, "click unfollow": BRAIN, "click Johnson": BRAIN, "click Robert": BRAIN}),
    (window("e:Email | b:Email | o:Language | b:Language | l:Terms", "c:Dark mode | b:Dark mode | c:Remember me | r:Express | r:Standard", "e:Search | b:Search | l:Search", "b-:Submit | b:Submit (draft) | b:Cancel | b-:Next | b:Continue | b:Continue", "b:Copy | x:Name | b:Copy", tabs=("Sign up",)), {
        "click email": BRAIN, "click the email button": "Email#2", "click the email box": BRAIN, "click the email field": BRAIN, "click language": BRAIN, "click dark mode": BRAIN, "tick remember me": BRAIN, "tick the remember me box": BRAIN, "check remember me": BRAIN, "click remember me": BRAIN, "uncheck remember me": BRAIN, "click express": "Express", "select standard": "Standard", "pick express": BRAIN,
        "click search": BRAIN, "click the search box": BRAIN, "click submit": BRAIN, "press the submit button": BRAIN, "click next": BRAIN, "click cancel": "Cancel", "click continue": BRAIN, "check the terms": "Terms", "click the copy button on the right": "Copy#2", "click the left copy button": "Copy", "click the right copy button": "Copy#2", "click the continue button on the left": "Continue",
        "click the cancel button on the right": BRAIN, "click the copy button in the top right": BRAIN, "click the copy button next to name": BRAIN, "click the second continue button": "Continue#2", "click the second cancel button": BRAIN}),
    (window("m:File | m:Edit | m:View | m:Help", "b:Bold | b:Italic | b:Save | b:Save all | b:Undo", "i:general | i:Robin (direct message), Offline | i:music | i:Support", "b:Delete Ada | b:Delete Alan | b:Close", web=False), {
        "click file": "File", "open the file menu": "File", "open that file": BRAIN, "click the edit menu": "Edit", "click view": "View", "open help": "Help", "help": "Help", "click bold": "Bold", "make it bold": BRAIN, "press the italic button": "Italic", "click save all": "Save all", "save all": "Save all", "click Robin": "Robin (direct message), Offline", "click Robyn": BRAIN, "open general": "general", "open the support channel": "Support",
        "open the general chat": "general", "click music": "music", "press delete": BRAIN, "click delete": BRAIN, "click the second delete button": BRAIN, "click delete Alan": "Delete Alan", "click delete Alex": BRAIN, "click close": "Close", "click the save icon": "Save", "click all": BRAIN, "click the file button": "File", "press enter": BRAIN, "click undo": "Undo"}),
    (window("l:Mail | l:Chat | l:Meet | b:New message | b:New chat", "b:Live | b:Premium | b:More actions | b:On | b:Off", tabs=("Mail",)), {
        "open the chat": "Chat", "go to the inbox": BRAIN, "click new message": "New message", "click new chat": "New chat", "click message": BRAIN, "go to my DMs": "Chat", "go live": BRAIN, "go on": BRAIN, "click live": "Live", "go to live": "Live", "click more": BRAIN, "click on": BRAIN, "open mail": "Mail"}),
    (window("t:Invoices | t:Payments | l:Plans", "x:Plan | b:Upgrade | x:Seats | b:Upgrade", "x:Ada | l:Reply | l:Like", "x:Adam | l:Reply | l:Like", "x:Bob Stone | l:Reply | l:Like", tabs=("Billing", "Invoices 2024", "Payments guide")), {
        "go to the invoices tab": BRAIN, "click the invoices tab": "Invoices", "open the payments tab": BRAIN, "click payments": "Payments", "click reply next to Ada": "Reply", "click reply next to Adam": "Reply#2", "click the reply link next to Bob": "Reply#3", "click the first reply": "Reply", "click the second reply link": "Reply#2", "click the third upgrade button": BRAIN,
        "click upgrade": BRAIN, "click the upgrade button next to seats": BRAIN, "click the upgrade button next to plan": BRAIN, "open plans": "Plans", "click plan": BRAIN, "reply to Ada": BRAIN, "reply": BRAIN}),
    (window("b:Edit profile | b:Edit", "x:Work | b:Edit | b:Remove", "x:Home | b:Edit | b:Remove | b:Edit", tabs=("Address book",)), {
        "click the first edit button": BRAIN, "click the second edit button": BRAIN, "click edit profile": "Edit profile", "click the first remove button": "Remove", "click the second remove button": "Remove#2", "click edit next to work": "Edit#2", "click edit next to home": BRAIN, "click remove next to home": "Remove#2"}),
    (window("x:Ada | b:Call | b:Edit | x:Bob | b:Call | b:Edit", "x:Cy | b:Call | b:Edit | x:Dee | b:Call | b:Edit", "b:Left | b:Right | b:Top | l:Next to you | b:Second opinion | l:Top stories (12)", tabs=("Team",)), {
        "click the second edit button": BRAIN, "click the first call button": BRAIN, "click edit next to Ada": BRAIN, "click the call button next to Dee": BRAIN, "click left": "Left", "click the right button": "Right", "click top": "Top", "click the top button": BRAIN, "click next to you": "Next to you", "click second opinion": "Second opinion", "click the top stories": "Top stories (12)", "click the left edit button": BRAIN, "click the edit button on the right": BRAIN}),
    (window("b:Reply | b:Reply | b:Reply all", "l:Read more | l:Read more | l:Read more", "b:Delete | b-:Delete | b:Delete", "b:Play | b:Play | b:Play", tabs=("Mail", "Second thoughts - Blog", "Read me - Drive")), {
        "click the second read more link": "Read more#2", "click the third read more": "Read more#3", "click the second read more button": BRAIN, "click reply": BRAIN, "click the first reply button": BRAIN, "click reply all": "Reply all", "click the reply button on the left": "Reply", "click the second delete button": BRAIN, "click the first play button": "Play", "click the third play button": "Play#3",
        "click the top play button": BRAIN, "click the fourth play button": BRAIN, "click the second play button on the left": BRAIN, "click the left play button": BRAIN, "click read": BRAIN, "click the read me tab": "tab Read me - Drive", "open the second tab": "tab Second thoughts - Blog", "click the fifth read more link": BRAIN}),
    (window("l:Inbox (12) | l:Sent | l:Drafts 3 | l:Spam | b:Compose", "e:Search mail | b:Search mail | b:Advanced search", "i:Priya Nair | b:Star | b:Archive", "i:Priya Shah | b:Star | b:Archive", "i:Tom Reed | b:Star | b:Archive", "b:1 | b:2 | b:Older | b:Newer | b:New label",
            tabs=("Inbox (12) - Gmail", "GitHub", "Calendar - June")), {
        "open drafts": "Drafts 3", "open the draft": BRAIN, "click span": BRAIN, "compose": "Compose", "click search mail": BRAIN, "click the search mail button": "Search mail#2", "click Priya": BRAIN, "click Priya Nair": "Priya Nair", "click Priya Nayar": BRAIN, "click the star next to Tom": "Star#3", "click star next to Priya": BRAIN,
        "click the star button next to Priya Shah": "Star#2", "click the 2nd archive button": "Archive#2", "click the last archive": BRAIN, "click old": BRAIN, "click label": BRAIN, "click one": BRAIN, "click that one": BRAIN, "click 2": "2", "click the one next to Tom": BRAIN, "click the calendar tab": "tab Calendar - June", "switch to the fourth tab": BRAIN,
        "click cent": BRAIN, "click send": BRAIN, "click the star to the right of Tom": BRAIN, "click the star icon for Tom": "Star#3", "open inbox and archive": BRAIN}),
]
SCREENS += [
    (window("l:Shipping | l:Exports | l:Tracking | l:Testing | l:Adoption | l:Loading", "l:Theatre | l:Centre | l:Favourites | l:Weather", "l:Peterson | l:Müller | l:Ian McDonald | l:Advisor | l:Dependents | l:Filling | l:Dinner", tabs=("Words",)), {
        "open shopping": BRAIN, "click experts": BRAIN, "click trucking": BRAIN, "click tasting": BRAIN, "click adaption": BRAIN, "click leading": BRAIN, "click filing": BRAIN, "click diner": BRAIN, "click Miller": BRAIN, "open theater": "Theatre", "click center": "Centre", "open favorites": "Favourites", "click whether": "Weather",
        "open Petersen": "Peterson", "open Muller": "Müller", "open Ian MacDonald": "Ian McDonald", "click adviser": "Advisor", "click dependants": "Dependents"}),
    (window("b:Log out | b:Check out | b:OK | b:Sign up | b:Check | b:Check now | b:Not now | l:About", "b:1 | b:2 | b:9 | b:18", "l:Alerts 5 | l:Alerts settings | i:Notes 3 | i:Notes draft", tabs=("Shop",)), {
        "click logout": "Log out", "click checkout": "Check out", "click signup": "Sign up", "click okay": "OK", "Click. Okay.": BRAIN, "okay": BRAIN, "go okay": BRAIN, "check now": "Check now", "check": "Check", "not now": BRAIN, "about": "About",
        "click two": "2", "click nine": "9", "click eighteen": "18", "click one": BRAIN, "click that one": BRAIN, "click eight": BRAIN, "select nine": BRAIN, "open alerts": "Alerts 5", "open notes": BRAIN})]
COVERED = window("b:Hide", "b:Hide", "b:Hide")          # the first one lies under a bar at the edge, so he counts from the one below it
COVERED.lands = lambda box, x, y: y > 40 or [(0, 0, 900, 40)]
SCREENS.append((COVERED, {"click the second hide button": BRAIN, "click the first hide button": BRAIN}))
OTHERS = [      # the same in the other languages that are known here
    ("de", window("l:Startseite | l:Einstellungen | l:Rechnungen | b:Übersicht", "b:Speichern | b:Speichern unter | b:Abbrechen | b:Bearbeiten | b:Bearbeiten", tabs=("Laden", "lofi - YouTube")), {
        "Klick auf Speichern.": "Speichern", "drück auf den Knopf Speichern unter": "Speichern unter", "öffne die Einstellungen": "Einstellungen", "Rechnungen öffnen": "Rechnungen", "geh zur Übersicht": "Übersicht", "klick auf Bearbeiten": BRAIN, "klick auf den zweiten Bearbeiten": BRAIN, "klick auf Rechnung": BRAIN, "klicke auf Abbrechen": "Abbrechen", "öffne die Rechnung": BRAIN, "klick auf Speicher": BRAIN, "geh zu YouTube": "tab lofi - YouTube"}),
    ("es", window("l:Inicio | l:Configuración | l:Facturas | l:Factura 12", "b:Guardar | b:Guardar como | b:Cancelar | b:Editar | b:Editar", tabs=("Tienda",)), {
        "pulsa Guardar": "Guardar", "haz clic en Guardar como": "Guardar como", "abre la configuración": "Configuración", "ve a Facturas": "Facturas", "pulsa Editar": BRAIN, "abre la factura 12": "Factura 12", "abre la factura 13": BRAIN, "pulsa el segundo Editar": BRAIN, "pulsa Cancelar": "Cancelar", "abre la factura de marzo": BRAIN}),
    ("fr", window("l:Accueil | l:Paramètres | l:Factures", "b:Enregistrer | b:Enregistrer sous | b:Annuler | b:Modifier | b:Modifier", tabs=("Boutique",)), {
        "clique sur Enregistrer": "Enregistrer", "cliquez sur le bouton Enregistrer sous": "Enregistrer sous", "ouvre les paramètres": "Paramètres", "va aux factures": "Factures", "clique sur Modifier": BRAIN, "clique sur le deuxième Modifier": BRAIN, "clique sur Annuler": "Annuler", "clique sur Facture": BRAIN}),
    ("pt", window("l:Início | l:Configurações | l:Faturas", "b:Salvar | b:Salvar como | b:Cancelar | b:Editar | b:Editar", tabs=("Loja",)), {
        "clica em Salvar": "Salvar", "aperta Salvar como": "Salvar como", "abre as configurações": "Configurações", "vai para faturas": "Faturas", "clica em Editar": BRAIN, "clica no segundo Editar": BRAIN, "toca em Cancelar": "Cancelar", "clica em Fatura": BRAIN}),
    ("it", window("l:Home | l:Impostazioni | l:Fatture", "b:Salva | b:Salva con nome | b:Annulla | b:Modifica | b:Modifica", tabs=("Negozio",)), {
        "clicca su Salva": "Salva", "premi Salva con nome": "Salva con nome", "apri le impostazioni": "Impostazioni", "vai alle fatture": "Fatture", "clicca su Modifica": BRAIN, "clicca sul secondo Modifica": BRAIN, "premi Annulla": "Annulla", "clicca su Fattura": BRAIN})]


def pressed(text, page, code="en"):
    """The name of what these words press there, or nothing if the brain gets them. Nothing is installed, and no other window is open."""
    was, tongue.code = tongue.code, code
    try:
        pieces = tongue.parts(text)
        r = reflex.find(pieces[0], page) if len(pieces) == 1 else None
    finally:
        tongue.code = was
    if r is None or r.kind == "list":           # it only looks further for that very name
        return BRAIN
    if r.kind != "click":
        return f"{r.kind} {r.name}"
    twins = [x["id"] for x in page.body if x["label"] == r.value["label"]]
    return r.value["label"] + (f"#{twins.index(r.value['id']) + 1}" if r.value["id"] != twins[0] else "")


PASSED_ON = 9
CHOICES = [(text, page, code, want) for code, page, says in [("en", *x) for x in SCREENS] + OTHERS for text, want in says.items()]
chosen = [(text, code, pressed(text, page, code), want) for text, page, code, want in CHOICES]
wrong = [x for x in chosen if x[2] not in (x[3], BRAIN)]
passed_on = [x for x in chosen if x[2] == BRAIN != x[3]]
# A wrong press is far worse than one second more with the brain, so none is allowed. What is passed on though it is certain may only get less
bad += [(text, code, "pressed", got or "nothing", "should be", want or "left to the brain") for text, code, got, want in wrong]
if len(passed_on) > PASSED_ON: bad += [(text, code, "should press", want) for text, code, _, want in passed_on]
print(f"     which control: {len(chosen) - len(wrong) - len(passed_on)} of {len(chosen)} right, {len(wrong)} wrong, {len(passed_on)} passed on to the brain though certain")
for b in bad:
    print("WRONG", *b)
n = sum(map(len, (CHOICES, AT_ONCE, FOR_THE_BRAIN, UNFINISHED, TIMERS, NO_TIMER, REQUESTS, GOODBYE, NO_GOODBYE, WAITS, ENDED)))
print(f"{n - len(bad)}/{n}"); sys.exit(bool(bad))
