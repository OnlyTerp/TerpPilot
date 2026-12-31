"""The first minute, and finding out what it can do.

Whoever is new gets one spoken line in the first call and three things to try, one at a time, taken from what is open in front of them.
"What can you do?" is answered for the window in front, without a model. A short command is only ever suggested when it would work there right
now: the same code that carries it out is asked first. Words of a page are never repeated, only well-known names that are on it.
"""
import ctypes
import functools
import json
import re
import threading
import time
from urllib.parse import urlsplit

import accounts
import ownpage
import parts
import rehearsal
import reflex
import silent
import tongue
import words

LESSONS = 3
QUIET = 600                 # seconds between two hints
# What to try in a place. Short commands are checked against the window, everything else goes to the brain.
IDEAS = {
    "youtube": ["play the second video", "search for lofi beats", "go to subscriptions", "what am I looking at?"],
    "a video": ["what is this video about?", "turn it down a bit", "make it full screen"],
    "x": ["go to notifications", "search for space news", "sum up what people say here"],
    "gmail": ["which ones need an answer?", "search for receipts", "go to starred"],
    "reddit": ["open the first post", "search for home office ideas", "sum up what people say here"],
    "github": ["go to issues", "go to pull requests", "what is this project for?"],
    "hacker news": ["tell me the top story", "go to comments", "which of these are about AI?"],
    "twitch": ["search for chess", "go to following", "what am I looking at?"],
    "amazon": ["search for desk lamps", "which of these is best?"],
    "excalidraw": ["draw how a website loads", "draw a birthday mind map"],
    "discord": ["what did I miss here?", "write hi, but don't send it"],
    "excel": ["what stands out here?", "explain the formula in this cell"],
    "word": ["sum this up in two sentences", "type everything I say"],
    "notepad": ["sum this up in two sentences", "type everything I say"],
    "visual studio code": ["explain what this code does", "what does this error mean?"],
    "spotify": ["turn it down a bit", "next song"],
    "files": ["find my last download", "find my newest screenshot"],
}
APPS = {"discord.exe": "discord", "excel.exe": "excel", "winword.exe": "word", "notepad.exe": "notepad", "code.exe": "visual studio code", "spotify.exe": "spotify", "explorer.exe": "files"}
CALLED = {"youtube": "On YouTube", "a video": "With this video", "x": "On X", "github": "On GitHub", "files": "In this folder"}
# Places that many pages and apps have. Only these names are ever offered from a page, so nothing somebody wrote there can end up in its mouth.
NAV = ("notifications", "explore", "trending", "subscriptions", "issues", "projects", "docs", "documentation", "pricing", "blog", "news", "gallery", "shop", "products", "contact", "about", "messages", "settings")
# Works anywhere. Each needs the add-on in front of it.
ANYWHERE = [("draw", "draw me how a rocket flies"), ("workers", "have an agent compare laptops"), ("system", "put this window on the left"), ("", "set a timer for ten minutes"),
            ("guide", "show me how to turn on dark mode"), ("agents", "what are my agents doing"), ("habits", "when I say tunes, open YouTube")]
# These work on every PC, with every brain, without a model and without the internet, so they are what he hears of when the rest did not work.
SURE = [("", "set a timer for ten minutes"), ("system", "take a screenshot"), ("", "turn it down a bit")]
BROWSER = "open YouTube"
FIRST = "open Notepad"      # what somebody new tries first: every Windows has it, he sees at once that it worked, and it needs no model, no account and no internet
GAME = "make me a small game"         # the first whole job: ready-made, see ownpage.py, so it works at once on every PC, with a model and without
FASTER = "make the stars faster"        # and the next step in that game, while it is in front: his model changes it
GODOT = "make me a small Godot game"  # the same in his own engine, where that is on this PC
LATER = {"what are my agents doing"}           # nothing to see for somebody who has just begun
SAFE_APPS = [("spotify", "Spotify"), ("notepad", "Notepad"), ("calculator", "Calculator"), ("paint", "Paint")]          # to open one of these is no harm, and everybody sees at once that it worked

YOU = r"(?: (?:terp|terppilot|terp ?pilot|terp))?"
HERE = r"(?: (?:for me|here|in here|with (?:this|it)|on this (?:page|site)|in this (?:app|window|program)|right now))"
CAN = re.compile(rf"what (?:all |kind of things |sort of things |things )?(?:can|could) (?:you do{HERE}*|you help me with|i (?:do|say|ask) (?:to |with )?you{HERE}*|i (?:say|ask){HERE}+){YOU}|"
                 rf"what are you able to do{HERE}*|(?:show|tell) me what you can do{HERE}*|i (?:don't|do not) know what to (?:say|ask) (?:to )?you|how do i (?:use|talk to) you|help(?:(?: me)? out)?{YOU}")          # "help me" alone is how "help me write an email" begins
ELSE = re.compile(rf"what else (?:can|could) (?:you do|i (?:say|ask)(?: (?:to )?you)?){HERE}*|(?:is there )?anything else you can do{HERE}*")
HOW = r"(?:how (?:do|can|could) i|can i|(?:tell me )?how to) "
NUMBERS = re.compile(rf"{HOW}(?:(?:click|press)(?: (?:a |the )?buttons?)? (?:by|with|using) (?:the )?(?:numbers?|number labels)|"
                     r"(?:use|show|turn on) (?:the )?(?:numbers|number labels)(?: on (?:the )?buttons| to click(?: on)?(?: buttons)?)?)|how do (?:the )?number labels work")
TYPING = re.compile(rf"{HOW}(?:(?:type|use the keyboard) (?:instead(?: of (?:speaking|talking|using my voice))?|to you|without (?:speaking|talking))|"
                    r"use (?:you|terp ?pilot) without (?:speaking|talking|a microphone))|what(?:'s| is) the (?:keyboard )?shortcut (?:to type|for typing)(?: instead| to you)?")
MORE = re.compile(r"what else|(?:give me |show me |any )?(?:some )?(?:more|other)(?: (?:ideas|examples))?|(?:and )?anything else")      # only right after an answer: in a chat about a birthday they mean something else
SKIP = re.compile(r"(?:(?:skip|stop|no|no more|hide|drop|turn off|enough) (?:the |with the |these |those )?(?:tips?|hints?|intro|introduction|tour|examples?|suggestions)|i (?:already )?know how (?:this|you|it) works?)")
# While he is new these mean it as well. Later "what can I do" is about what is in front of him. They may go on: "help me write an email"
NEW = re.compile(rf"(?:ok(?:ay)? |so |and )?(?:help me|(?:and )?(?:what now|now what)|what (?:can|should|do) i (?:say|do|ask|try)(?: (?:now|next|first|here|with (?:this|it)))?|how (?:does this(?: thing)?|do you) work{HERE}?|how do i (?:start|begin|use (?:this|it))|where do i (?:start|begin)|"
                 r"(?:give me )?(?:a|an|some) (?:hint|examples?|ideas?)|i(?:'m| am) (?:lost|stuck|new(?: here)?)|i (?:don't|do not) know what to (?:do|say|ask|try))")
AROUND = re.compile(r"(?:show me (?:around|the ropes)|(?:give me|start|do|restart|repeat|replay|show me|bring back|go through|turn on) (?:the |your |a |those )?(?:tour|intro|introduction|tutorial|first steps|tips))(?: (?:again|over|once more|one more time|back on|from the (?:start|beginning)))*|introduce yourself(?: again)?")
# Of these a page or a film can have its own, and right after an answer these are about that answer
OWN = re.compile(r"\b(?:tour|intro|introduction|tutorial|first steps|tips|hints|suggestions|examples)\b")
BACK = re.compile(r"\b(?:again|over|once more|one more time|back|repeat|replay|restart|yourself|around|ropes)\b")
ON = re.compile(r"(?:.* )?(?:help me|what now|now what|what (?:should|do) i .*|how does this .*|(?:hint|examples?|ideas?)|lost|stuck|know what to do)")
# How the planner says that it has no idea what was meant. A real question ("Which marketplace?") is not one of these.
# "I couldn't get that page" or "What would you like me to do with it?" is none either.
LOST = re.compile(r"(?i)\b(?:(?:didn't|did not|couldn't|could not|don't|do not) (?:quite |really )?(?:(?:catch|understand|make out|make sense of)\b|(?:get|follow) (?:that|it|what you \w+)(?=\W*(?:$|[.,;?!]))|know what (?:you|that) mean)|(?:what would you like(?: me)? to do|what do you want me to do)(?=\W*$)|not sure what (?:you|that)|"
                  r"(?:doesn't|does not|didn't) make sense)\b")
EDITS = {"drawing", "text", "files", "clipboard"}


def title(hwnd):
    text = ctypes.create_unicode_buffer(300)
    ctypes.windll.user32.GetWindowTextW(ctypes.c_void_p(hwnd), text, 300)
    return words.site(text.value)


def online():
    """False only when Windows is sure that there is no connection at all. Nothing is sent for it."""
    try:
        return bool(ctypes.windll.wininet.InternetGetConnectedState(ctypes.byref(ctypes.c_ulong()), 0))
    except (OSError, AttributeError):
        return True


def slow():
    """Does a model on this PC do the thinking? That can take a minute the first time, and a small one cannot draw."""
    try:
        m = parts.now()["brain"]
        return m["use"] == "local" and not parts.cloud(m)
    except (parts.Wrong, KeyError, TypeError):
        return False


def agents():
    """Is Claude Code on this PC? Agents of its own run on nothing else."""
    return bool(accounts.program("claude"))


def short(text):
    """Is this done without a model? The same rules that carry it out are asked."""
    return any(text == x for _, x in SURE) or reflex.shaped(text) or bool(reflex.HUNT.fullmatch(reflex.plain(text)))


# ---- in his language ------------------------------------------------------
def own(kind):
    """What languages.toml has for this, in the language in force: ways to ask, lines, or things to try. Nothing for English."""
    return tongue.ALL.get(tongue.code, {}).get("hello", {}).get(kind)


@functools.lru_cache(None)
def ways(code, kind):
    section = "shortcuts" if kind in ("numbers", "typing") else "hello"
    return {tongue.plain(p) for x in tongue.ALL[code].get(section, {}).get(kind, ()) for p in tongue.spread(tongue.tidy(x))}


def asks(kind, text):
    """Did he ask that in the language in force?"""
    if tongue.code not in tongue.ALL or not (phrases := ways(tongue.code, kind)):
        return False
    w, said = tongue.known(tongue.code), tongue.plain(text)
    return not phrases.isdisjoint((said, w.hail.sub("", said), w.bare(said)))           # "was kannst du" ends with what is only polite elsewhere


def line(kind, english, *with_):
    return ((own("lines") or {}).get(kind) or english).format(*with_)


def some_of(kind, things):
    """Such a line about up to three things to try. With fewer, what stands between the others goes: "a", "b" or "c" becomes "a" or "b"."""
    if len(things) > 2:
        return line(kind, "", *things)
    begin, _, last, end = own("lines")[kind].split("{}")
    return begin + last.join(things) + end


def bare(text):
    """Without the question marks, for the middle of a sentence."""
    return text.strip("\u00bf? \u00a0")


def his(some):
    """Things to try, in words that he can say. In another language only those that it has words for: an English one would be heard as something else."""
    have = own("try")
    return some if have is None else [have[x] for x in some if x in have]


class Hello:
    DO, PROMPT, PAGE = {"hello"}, "", {"open"}      # no words for the planner: what is not understood here, it answers itself as before
    PROOF = "it only told him"

    def __init__(self, host):
        self.host, self.file, self.closed = host, host.data / "hints.json", threading.Event()
        self.level, self.skip = lambda: LESSONS, lambda: None       # until begin(): nobody is taught anything
        self.shown, self.counts, self.given = "", False, []
        self.engine = None                          # is Godot on this PC? Looked up once
        self.missed = 0                             # how many failed before anything worked
        self.did = False                            # has something worked in this call
        self.room = None                            # the practice window, see rehearsal.py
        self.talked = 0.0                           # when a question of his was last answered
        self.quiet, self.scrolls, self.typed, self.greeted, self.asked = 0.0, [], 0, 0.0, 0.0
        try:
            self.told_ = [str(x) for x in json.loads(self.file.read_text("utf-8"))]
        except (OSError, ValueError, TypeError):
            self.told_ = None                       # he was here before there were hints, and needs none

    def begin(self, level, skip):
        """The window's server knows how many of the first things have worked, and keeps that."""
        self.level, self.skip = level, skip
        if level() < LESSONS:
            if self.told_ is None:                  # something worked already: he knows who this is
                self.keep(*["welcome"] * (level() > 0))
            threading.Thread(target=self.watch, daemon=True).start()

    def keep(self, *what):
        self.told_ = (self.told_ or []) + list(what)
        try:
            self.host.data.mkdir(parents=True, exist_ok=True)
            self.file.write_text(json.dumps(self.told_), "utf-8")
        except OSError as e:                        # a full disk must not keep the rest from starting
            self.host.log("note", text=f"hints.json: {e}"[:200])

    teaching = property(lambda self: self.level() < LESSONS)
    due = property(lambda self: self.teaching and "welcome" not in (self.told_ or []))          # the voice waits for him to speak first, except this once

    # ---- what fits here ---------------------------------------------------
    def place(self, window):
        """Which of the known places this is, or nothing."""
        if window is None:
            return ""
        address, app = urlsplit(getattr(window, "url", "") or ""), (window.app or "").casefold()
        host = lambda url: (urlsplit(url).hostname or "").removeprefix("www.")
        if app in APPS:
            return APPS[app]
        if address.hostname:
            site = next((name for name in IDEAS if host(reflex.HOMES.get(name, "")) == host(address.geturl())), "")
            return "a video" if site == "youtube" and address.path == "/watch" else site
        name = title(window.at["window_id"]) if app in reflex.BROWSERS else ""         # not read yet
        return next((site for site in IDEAS if name and site in reflex.SITES and re.search(reflex.SITES[site], name)), "")

    def works(self, text, window):
        """Would this short command be carried out in this window as it is now? Longer requests are the brain's, and it takes them anywhere."""
        if text == "type everything I say":             # that is dictation, and without a voice nobody hears it
            return getattr(getattr(self.host.s, "voice", None), "kind", "") != "none"
        if not short(text) or any(text == x for _, x in SURE):
            return True
        if not getattr(window, "snapshot", None):       # not read yet: a search works on every site it knows, and "next song" everywhere
            hunt = reflex.HUNT.fullmatch(reflex.plain(text))
            return self.place(window) in reflex.ENGINES if hunt else getattr(reflex.find(text, window, lambda: []), "kind", "") == "pc"
        rows = lambda: list(window.body) if hasattr(window, "tap") else [dict(r, id=i, label=r.get("label") or "") for i, r in window.rows.items()]
        hit = reflex.find(text, window, rows)
        return bool(hit) and not (hit.kind == "click" and self.host.terppilot.risk(dict(do="click", id=hit.value["id"]), window))

    def ideas(self, window):
        """Everything worth trying here, the best first."""
        there = online()
        if window is None:
            return [BROWSER if there else SURE[0][1]]
        if not there and (window.app or "").casefold() in reflex.BROWSERS:
            return []                               # the page cannot go anywhere now
        out = [x for x in IDEAS.get(self.place(window), ()) if self.works(x, window)]
        if getattr(window, "snapshot", None) and not window.blind:
            goes = [f"go to {name}" for name in NAV if self.goes(name, window)]
            out += [x for x in goes[:2] if x not in out]
        if "draw" in self.host.addons:
            out.append("what am I looking at?")
        return [x for x in dict.fromkeys(out) if short(x) or not self.alone() and (there or slow())]       # without the internet only a brain on this PC can answer

    def goes(self, name, window):
        """A link or a tab with exactly that name. Never a button: that could do anything."""
        rows = window.body if hasattr(window, "tap") else window.rows.values()
        row = reflex.on_page(name, [r for r in rows if r.get("label") and r["role"] in ("Hyperlink", "TabItem") and r.get("web", True)], True) if name in window.text.casefold() else None
        return bool(row) and self.works("go to " + name, window)

    def sure(self):
        return [text for need, text in SURE if not need or need in self.host.addons]

    def anywhere(self):
        out, sure = [text for need, text in ANYWHERE if (not need or need in self.host.addons) and not (self.teaching and text in LATER) and (need != "workers" or agents())], self.sure()
        if self.alone():
            return sure + [FIRST, *[BROWSER] * online()]
        if not online():
            return sure + [x for x in out if x not in sure and slow() and "YouTube" not in x]
        return sure + [x for x in out if x not in sure] if slow() else out

    def alone(self):
        """Is there no model at the moment? It starts all the same, see offline.py, and then only what needs none may be suggested."""
        return bool(getattr(self.host.s, "limited", None))

    def three(self, window):
        """The first three things to try: one that happens at once, one that shows that it sees the screen, and one it makes for him.
        With a brain that is slow or cannot be reached two of them need none, so nobody's first request is a minute of waiting."""
        have, easy = self.ideas(window), slow() or not online() or self.alone()
        quick = [x for x in have if short(x)]
        long = [x for x in have if x not in quick]
        first = (quick + [BROWSER if online() else SURE[0][1]])[0]
        if easy:
            rest = [x for x in self.sure() if x != first]
            return [first, rest[0], (long + rest[1:] + [first])[0]]
        return [first, (long + ["set a timer for ten minutes"])[0], next(x for x in self.anywhere() if x not in long[:1])]

    def tip(self, window):
        """The one that is his now, in his language if it has words for it."""
        if self.level() == 0 and his([FIRST]):
            return his([FIRST if self.place(window) != "notepad" else SURE[0][1]])[0]
        if self.level() == 1 and "game" not in (self.told_ or []) and "agents" in self.host.addons and his([self.game()]):
            return his([self.game()])[0]
        if tongue.code == "en" and self.playing(window):
            return FASTER                       # this change needs no model, so everybody can have it
        if tongue.code == "en" and self.level() and "practice" not in (self.told_ or []):
            return "let me practise"
        three, n = self.three(window), min(self.level(), LESSONS - 1)
        return (his(three[n:n + 1]) or his([x for x in [BROWSER] * online() + self.sure() if x not in three[:n]]) or three[n:n + 1])[0]

    def playing(self, window):
        """Is the ready-made game in front, as he got it?"""
        made = getattr(self.host.addons.get("agents"), "projects", None)
        return bool(window is not None and made and made.mine(window) and made.untouched())

    def game(self):
        if self.engine is None:
            import projectrun                   # it needs what only a desktop has
            self.engine = bool(projectrun.godot())
        return GODOT if self.engine and tongue.code == "en" else GAME

    def look(self, read=True):
        """The window in front, or nothing. Before the first call it is not read: which one it is has to do. Nor is an ordinary program ever:
        the driver does one thing at a time, and one that hangs would keep his first request waiting."""
        try:
            window = self.host.desktop.current()
            return self.read(window) if read and hasattr(window, "tap") else window
        except Exception as e:
            self.host.log("note", text=f"hello: {e!r}"[:200])
            return None

    def read(self, window):
        """Only what Windows says about it. A game has no controls, and loading the eyes for a suggestion is not worth it."""
        window.eyes, eyes = None, window.eyes
        try:
            return window.read()
        finally:
            window.eyes = eyes

    # ---- the first call ---------------------------------------------------
    def watch(self):
        """Keeps the thing to try fitting to the window in front, until he has done three."""
        last, due = None, []
        while self.teaching and not self.closed.wait(.4):
            s, now = self.host.s, time.time()
            if s.active or s.pending or not s.jobs.empty() or self.room and self.room.on:
                continue                            # never in the way of real work, nor of practice
            front = self.host.desktop.front
            here = front, re.sub(r"[\W\d_]+", "", title(front)) if front else "", self.host.live, self.level(), online(), tongue.code       # a clock or a counter in the title is no other page
            if here != last:
                last, due = here, [now + .4, now + 3]       # a page that is still coming up is looked at once more
            if due and now >= due[0]:
                due.pop(0)
                try:
                    self.offer(self.look(self.host.live))
                except Exception as e:              # one odd page must not end the tips
                    self.host.log("note", text=f"hello: {e!r}"[:200])

    def offer(self, window):
        text = self.tip(window)
        if text != self.shown and self.teaching:
            self.shown = text
            self.host.push(t="tip", text=text, **(dict(first=True) if text == FASTER else {}))

    def clicked(self, d):
        """The line is open. Once ever, and only if he does not talk first, it says who it is and one thing that works right here."""
        if not self.due:
            return
        s = self.host.s
        call = s.epoch
        time.sleep(.3)
        window = self.look()
        self.offer(window)
        if not self.host.live or s.epoch != call:
            return                                  # he hung up again, so the next call gets it
        self.keep("welcome")
        if s.turn or s.piece[0] or s.active or s.heard_from and s.ear is None:
            return
        self.greeted = time.time()
        text = line("hi", f"Hi, I'm Terp. {'Try' if self.shown == FIRST else self.at(window)}: {{}}. I do the rest.", bare(self.shown))
        self.host.push(t="saying", text=text)
        s.tell("[read] " + text)                    # word for word, and once more if the voice stays silent

    # ---- "what can you do?" -----------------------------------------------
    def quick(self, text, window):
        said = getattr(self.host, "asked", text)       # as he said it: "what now" without its "now" is nothing, and other languages need their accents
        does = lambda act, **more: dict(do="hello", act=act, **more)
        if rehearsal.command(text):
            return does("practice")
        if AROUND.fullmatch(text) and not self.theirs(text, window) or asks("around", said):
            return does("around")
        whole = " ".join(words.clean(said))         # "no more tips" is "more tips" without its "no"
        if (SKIP.fullmatch(text) or SKIP.fullmatch(whole)) and not self.theirs(text, window) or text == "skip" and time.time() - self.greeted < 25 or asks("skip", said):
            return does("skip") if self.teaching else None
        if ELSE.fullmatch(text) or (MORE.fullmatch(text) or asks("more", said)) and time.time() - self.asked < 40:
            return does("more")
        if CAN.fullmatch(text) or asks("help", said):
            if said in reflex.parts(reflex.gist(reflex.smooth(getattr(self.host, "goal", "") or "")))[:-1]:
                return None                     # an answer here would leave the rest of his request out
            return does("ideas")
        if NUMBERS.fullmatch(text) or asks("numbers", said):
            return does("numbers")
        if TYPING.fullmatch(text) or asks("typing", said):
            return does("typing")
        if not self.teaching or self.busy():
            return None
        just = time.time() - self.talked < 60
        if just and (ON.fullmatch(text) or ON.fullmatch(whole)):
            return None                             # "give me an example", right after something was explained
        return does("ideas", more=True) if NEW.fullmatch(text) or NEW.fullmatch(whole) or not just and asks("new", said) else None

    def busy(self):
        """While it shows him something step by step, "what now" is about the next step."""
        return any(a and getattr(a, "going", bool)() for a in map(self.host.addons.get, ("guide", "follow")))

    def theirs(self, text, window):
        """"Start the tour" or "skip the intro", where the page or the film in front has one: then that is meant. Not read yet, it is ours only for somebody new."""
        word = OWN.search(text)
        if window is None or not word or re.search(r"\byour(?:self)?\b", text):
            return False
        return bool(re.search(rf"\b{word[0]}\b", window.text.casefold())) if getattr(window, "snapshot", None) else not self.teaching and not BACK.search(text)

    def at(self, window):
        """How a sentence about this window begins: "On YouTube, try", "In Word, try", or just "Try"."""
        place = self.place(window)
        if window is None:
            return "Try"
        where = CALLED.get(place) or place and ("On " if place in reflex.HOMES and hasattr(window, "tap") else "In ") + place.title()
        return (where or ("On this page" if getattr(window, "url", "") else "In this window")) + ", try"

    def serve(self, step, window):
        # These are questions about TerpPilot itself. No need to inspect the window.
        tips = tongue.ALL.get(tongue.code, {}).get("shortcuts", {})
        if step["act"] == "practice":
            self.practise()
            return "Practice is open. Nothing in it is real."
        if step["act"] == "numbers":
            if "digits" not in self.host.addons:
                return tips.get("missing", "Check \u201cNumbers on buttons\u201d under Add-ons in Settings. It isn't running.")
            return tips.get("labels", "In the window you want, say or type \u201cshow numbers\u201d. If your button shows 14, use \u201cclick 14\u201d. Use \u201chide numbers\u201d to clear the labels.")
        if step["act"] == "typing":
            import access
            key = access.beside.write
            button = tips.get("button", "Click the keyboard button on the bar.")
            start = tips.get("key", "Press {} or click the keyboard button on the bar.").format(key) if key else button
            return start + tips.get("box", " Type your request and press Enter to send it. Escape closes the box.")
        if step["act"] == "skip":
            return self.skip()
        if step["act"] == "around":
            return self.around_again(window)
        if window is not None and not getattr(window, "snapshot", None):
            try:
                self.read(window)
            except Exception as e:                  # closed meanwhile, or it does not answer: then what works anywhere
                self.host.log("note", text=f"hello: {e!r}"[:200])
                window = None
        if step["act"] == "ideas":
            import turnon
            if here := turnon.ideas(window):
                name, self.given = here
                self.asked = time.time()
                return name + ": " + line("ideas", 'Try “{}”, “{}” or “{}”.', *self.given)
        have, self.asked = self.ideas(window), time.time()
        if step["act"] == "ideas":
            self.given, pool = [], have + self.anywhere()
        else:
            pool = [x for x in have if x not in self.given][:1] + [x for x in dict.fromkeys(self.anywhere() + self.sure()) if x not in self.given]
            if len(his(pool)) < 3:
                self.given, pool = [], self.anywhere()          # once round
        some = [x for x in dict.fromkeys(pool + self.sure()) if his([x])][:3]
        self.given += some
        if own("try") and own("lines"):
            return some_of("ideas" if step["act"] == "ideas" else "more", [bare(x) for x in his(some)])
        return f"{self.at(window) if step['act'] == 'ideas' else 'Also try'} {listed(some)} Or say it your way."

    def around_again(self, window):
        """"Show me around again": the first three things come back, one at a time. Who skipped them, or never had them, gets them now."""
        watched = self.teaching                     # then somebody keeps the tip fitting already
        self.keep(*["welcome"] * ("welcome" not in (self.told_ or [])))         # this answer is the hello
        self.host.push(t="tour")
        self.shown = self.tip(window)
        self.host.push(t="tip", text=self.shown)
        if not watched and self.teaching and not self.closed.is_set():
            threading.Thread(target=self.watch, daemon=True).start()
        return line("around", "Sure, three things to try, one after the other. First: \u201c{}\u201d.", bare(self.shown))

    def told(self, step):
        return {"skip": "No more tips", "around": "The first three things to try are back", "numbers": "Explained number labels",
                "typing": "Explained how to type a request", "practice": "Practice window"}.get(step["act"], "Told you what fits here")

    # ---- after each request -----------------------------------------------
    QUIET_VOICE = .035          # how loud a sentence is, see ears.py. A laptop's own microphone across the table stays below it, and then whole words are lost

    def misheard(self, r):
        """Somebody new says "open Notepad", and "open notes" is understood. Without a model he would only hear that he needs one, which is not what is wrong. So he hears what was understood, and with a quiet voice what helps against that."""
        s = self.host.s
        said = " ".join((s.active or "").split())
        if tongue.code != "en" or not self.host.live or not self.teaching or not self.alone() or r.get("status") not in ("error", "fail") or r.get("steps") or not said or len(said.split()) > 6:
            return r
        heard = f"I heard \u201c{said.rstrip('.')}\u201d."
        if getattr(getattr(s, "ears", None), "level", 1) >= self.QUIET_VOICE:
            return dict(r, say=f"{heard} {r['say']}")
        import access
        key = access.beside.write
        return dict(r, say=f"{heard} Not what you said? You are very quiet here: come closer to the microphone, or {f'press {key} and type' if key else 'click the keyboard on the bar and type'}.")

    def helped(self, r):
        """It had no idea what he meant. Then the question back comes with something that works here."""
        was, r = r, self.misheard(r)
        if r is not was:
            return r
        if r.get("status") not in ("ask", "fail") or r.get("steps") or not LOST.search(r.get("say") or ""):
            return self.easier(r)
        window = self.host.terppilot.window
        have = his(self.ideas(window)) if window is None or getattr(window, "snapshot", None) else []
        return dict(r, say=f"{r['say'].rstrip()} {line('example', 'For example: {}. Or ask what I can do.', bare(have[0]))}") if have else self.easier(r)

    def easier(self, r):
        """Nothing has worked yet, and this did not either. Then he hears of one thing that needs neither a model nor the internet, another one each time."""
        if r.get("status") not in ("fail", "error") or not self.teaching or self.level() or not r.get("say"):
            return r
        was = words.clean(self.host.s.active or "")
        easy = [x for x in self.sure() if words.clean(x) != was and his([x])]
        if not easy:
            return r
        easy, self.missed = easy[self.missed % len(easy)], self.missed + 1
        self.shown = his([easy])[0]                 # and it stands on the bar as well, until the window changes
        self.host.push(t="tip", text=self.shown)
        easy = line("easy", "An easy one to begin with: \u201c{}\u201d.", self.shown)
        return dict(r, say=f"{tongue.say(r['say'].rstrip())} {easy}")

    def noted(self, goal, r):
        steps = r.get("steps") or []
        about = any(s.get("do") == "hello" for s in steps)
        # talk alone is no lesson, but the answer to something it offered itself is
        self.counts = not about and (r["status"] == "done" or r["status"] == "answer" and bool(self.shown) and words.same_start(words.clean(self.shown), words.clean(goal)))
        self.talked = time.time() if r["status"] == "answer" and not about else 0.0
        if r["status"] == "done" and ownpage.small(tongue.en(goal)) and "game" not in (self.told_ or []):
            self.keep("game")
        self.did = self.did or self.host.live and r["status"] in ("done", "answer")
        if self.told_ is None or self.teaching or about or r["status"] not in ("done", "answer"):
            return
        self.scrolls = [t for t in self.scrolls if time.time() - t < 60] + [time.time()] * any(s.get("do") == "scroll" for s in steps)
        self.typed += not self.host.live
        hint = self.hint(steps, r)
        if hint and hint[0] not in self.told_ and time.time() - self.quiet > QUIET:
            t = threading.Timer(3.5, self.whisper, hint)        # what came of it is read first
            t.daemon = True
            t.start()

    def hung_up(self):
        """After the first call in which something worked, once ever: he can begin the next one without a key. Only a line with a button to that switch. The bar has room for two short lines, so what it does
        to the microphone stands beside that switch, and nothing listens before he has switched it on himself. The other languages have no words for it, and the phrases are English."""
        did, self.did = self.did, False
        wake, model = getattr(self.host.s, "wake", None), getattr(getattr(self.host.s, "ears", None), "model", None)
        if not did or self.told_ is None or "phrase" in self.told_ or not wake or not model or getattr(model, "lacks", False) or silent.on or tongue.code != "en":
            return
        self.keep("phrase")
        if not wake.phrase:
            self.host.push(t="note", page="settings/phrase", text=f"No key? Settings can listen for \u201c{wake.own_phrase}\u201d all the time")

    def lesson(self):
        """Was the request that just ended one of the first three things? Asked once per request; another program's never is."""
        was, self.counts = self.counts, False
        return was

    def hint(self, steps, r):
        """The one thing worth knowing at this moment: (its name, the line), or nothing."""
        s = self.host.s
        if len(self.scrolls) > 2:
            return "scroll", "Say \u201ckeep scrolling\u201d and it moves until you say stop"
        if self.typed > 2 and s.voice.kind != "none" and not silent.on:
            return "talk", "You can say that too: click Talk"
        last = self.host.terppilot.past.done[-1:]
        if last and time.time() - last[0].at < 15 and last[0].kind in EDITS and last[0].back:
            return "undo", "Not right? Say \u201cundo that\u201d"
        if (r.get("total_ms") or 0) > 20000 and "workers" in self.host.addons:
            return "agent", "Say \u201chave an agent do it\u201d and keep working"

    def whisper(self, name, text):
        s = self.host.s
        if name in self.told_ or s.active or s.pending or s.speaking or s.mode or not s.jobs.empty():
            return                                  # not now; there will be another moment
        self.quiet = time.time()
        self.keep(name)
        self.host.push(t="note", text=text)

    def around(self):
        return ""

    # ---- practice ---------------------------------------------------------
    def practise(self):
        """app.py asks for this before anything else: his next words are for practice, and may not wait in line behind this request."""
        self.room = self.room or rehearsal.Room(self.host, self.for_real, self.practised)
        if "practice" not in (self.told_ or []):
            self.keep("practice")
        self.room.open()
        return True

    def practised(self):
        """It is over: the bar goes back to the thing to try that fits the window in front."""
        self.shown = ""
        self.offer(None)

    def for_real(self):
        """Three things to say once practice is over: what fits the window that he had in front, and an app that is on this PC."""
        window = self.look()
        three = self.three(window)
        try:
            have = self.host.desktop.installed()
        except Exception as e:                      # no driver: then what works everywhere
            self.host.log("note", text=f"hello: {e!r}"[:200])
            have = {}
        app = next((f"open {name}" for key, name in SAFE_APPS if key in have and not have[key].get("ambiguous") and (window is None or key not in (window.app or "").casefold())), "")
        if app and not self.place(window):          # nothing it knows is open, so the second one would only be a timer
            three[1] = app
        return list(dict.fromkeys(three + self.sure()))[:3]

    def stop(self):
        """Stop on the bar and Escape twice end what goes on in practice as well."""
        if self.room is not None:
            self.room.stop()

    def close(self):
        self.closed.set()
        if self.room is not None:
            self.room.close()


def listed(some):
    """Out loud and on the bar: "go home", "play the second video", or "what is this about?"."""
    some = [f"\u201c{bare(x)}\u201d" for x in some]
    return ", ".join(some[:-1]) + f", or {some[-1]}."
