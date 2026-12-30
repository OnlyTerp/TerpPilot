"""A very small model of its own for short wishes in loose words: "ugh, the neighbours, bring it down a notch" is "volume down". Off unless he writes inkling = true under [brain] in his setup file.

It is asked only when the rules in reflex.py and the parts found nothing, and before a large model is. It does nothing itself: it names one of the plain commands in PLAIN, with his own words as the
values, and that command then goes the way it would have gone had he said it so, through the same rules and the same questions. What the rules make nothing of goes to the large model as before,
in the words he really said. So does everything it is not sure of, which is what it was taught to be careful about: a wrong deed is worse than a slow one.

Nothing in PLAIN deletes, sends, buys, installs, switches the PC off, leaves a call or turns a microphone or a camera on. It cannot say yes to anything either.

The model is inkling.npz: about a megabyte, made by lab/inkling_build.py from phrasings in lab/inkling and open data (NOTICE). It needs numpy, no network, no graphics card and no account, and about a
millisecond for a sentence.
"""
import functools
import re
import threading
import zlib
from pathlib import Path

import numpy as np

FILE = Path(__file__).with_name("inkling.npz")
SURE = .9               # how sure it has to be, of the wish and of the values together. lab/inkling_test.py says what comes of it
SURER = .96             # and for what costs him something when it was not meant: a page with a half filled form, a window, his place in it, a note that is wrong
COSTS = {"close_tab", "close_window", "close_app", "reload", "lock", "screen_off", "play", "remember", "note", "shop_remove", "todo_remove"}
LONG = 32               # words. Whoever says more says more than one thing
PIECES = 14             # of a word: itself, and what stands in it three to five letters at a time

# What it can name: (the plain command, the values in it). In [ ] what may be missing.
PLAIN = {
    "mute": "mute it", "unmute": "unmute it", "louder": "volume up", "quieter": "volume down", "volume_set": "volume {n}", "volume_max": "max volume",
    "pause": "pause", "resume": "play", "next_song": "next song", "prev_song": "previous song", "ahead": "skip ahead {dur}", "rewind": "rewind {dur}", "restart_video": "start the video over", "loop": "loop this", "skip_ad": "skip the ad", "play": "play {q}",
    "scroll_down": "scroll down", "scroll_up": "scroll up", "scroll_top": "scroll to the top", "scroll_bottom": "scroll to the bottom", "scroll_down_bit": "scroll down a bit", "scroll_up_bit": "scroll up a bit", "scroll_on": "keep scrolling",
    "back": "go back to the previous page", "forward": "go forward", "reload": "refresh the page", "zoom_in": "zoom in", "zoom_out": "zoom out",
    "next_tab": "next tab", "prev_tab": "previous tab", "close_tab": "close this tab", "new_tab": "open a new tab", "reopen_tab": "reopen the closed tab", "goto_tab": "go to the {q} tab", "noisy_tab": "which tab is making noise", "count_tabs": "how many tabs do i have open",
    "minimize": "minimize this", "maximize": "maximize this", "fullscreen": "full screen", "exit_full": "exit full screen", "snap_left": "put this on the left half", "snap_right": "put this on the right half", "desktop": "show my desktop", "other_monitor": "move this to my other monitor",
    "close_window": "close this window", "close_app": "close {app}", "open_app": "open {app}", "snap_app_left": "put {app} on the left half", "snap_app_right": "put {app} on the right half",
    "timer": "set a timer for {dur}", "timer_for": "set a timer for {dur} for {what}", "alarm": "wake me up {time}", "remind": "remind me {time} to {what}", "timer_left": "how long is left on the timer", "alarms": "what alarms do i have",
    "clock": "what time is it", "date": "what's the date", "weather": "what's the weather[ in {place}][ {day}]", "rain": "will it rain[ {day}]", "umbrella": "do i need an umbrella[ {day}]", "coat": "do i need a coat[ {day}]", "sunset": "when is sunset[ {day}]",
    "shop_add": "add {item} to my shopping list", "todo_add": "add {item} to my to-do list", "list_add": "add {item} to my {list} list", "shop_read": "what's on my shopping list", "todo_read": "what's on my to-do list", "shop_remove": "take {item} off my shopping list", "todo_remove": "take {item} off my to-do list",
    "note": "make a note that {what}", "notes_read": "read my notes", "remember": "remember that {what}", "recall": "what do you know about {q}", "search": "google {q}", "search_youtube": "search youtube for {q}",
    "my_day": "what does my day look like[ {day}]", "next_meeting": "when is my next meeting", "screenshot": "take a screenshot", "open_folder": "open my {q} folder", "newest_download": "find the newest file in my downloads", "copy": "copy that", "paste": "paste",
    "dark": "dark mode", "light": "light mode", "lock": "lock my pc", "screen_off": "turn off the screen", "settings": "open the {q} settings", "bright_up": "brightness up", "bright_down": "brightness down", "bright_set": "brightness {n}", "slow": "why is my pc slow", "disk": "how much space is left", "battery": "how much battery do i have",
    "no_sound": "no sound", "internet_down": "my internet is down", "read_page": "read this page to me", "summarize": "summarize this page", "screen_say": "what's on my screen", "say_again": "say that again", "mic_mute": "mute me", "camera_off": "camera off",
    "undo": "undo that", "agents": "what are my agents doing", "clear_drawing": "clear the drawing", "help": "what can you do", "numbers_show": "show numbers", "numbers_hide": "hide numbers", "score": "what's the score", "health": "how much health do i have", "did": "what did you just do", "missed": "what did i miss",
}
# These go out to a site, so it takes a word of his that says so, and not only the look of the sentence
CUES = {"search": re.compile(r"\b(?:google|googling|search\w*|web|internet|online|browse|find|look\w*(?: \w+){0,3} up|look\w* (?:up|for|on|into))\b"), "search_youtube": re.compile(r"\byou ?tube\b")}
NEEDS = {name: re.findall(r"\{(\w+)\}", said) for name, said in PLAIN.items()}
MAY = {name for name, said in PLAIN.items() if "[" in said}

TOKEN = re.compile(r"\d+(?::\d\d)?|[^\W\d_]+(?:['\u2019][^\W\d_]+)*|[.,?!;:%]")
MARKS = {"!": ".", ";": ",", ":": ","}


def cut(text):
    """[(a word or a mark, where it begins, where it ends)]. Between two clauses stands one mark, and none at either end."""
    out = []
    for m in TOKEN.finditer(text.lower()):
        t = MARKS.get(m[0], m[0].replace("\u2019", "'"))
        if t not in ".,?" or out and out[-1][0] not in ".,?":
            out.append((t, m.start(), m.end()))
    while out and out[-1][0] in ".,?":
        out.pop()
    return out


@functools.lru_cache(4096)
def pieces(word, size):
    """The pieces of a word as numbers, so that one it has never met still looks like something."""
    w = f"<{word}>"
    return [1 + zlib.crc32(x.encode()) % (size - 1) for x in [w, *(w[k:k + n] for n in (3, 4, 5) for k in range(len(w) - n + 1))][:PIECES]]


def by(x, w):
    """x @ w.T on one core. For sums as small as these, numpy's own @ wakes a thread on every core and waits for all of them: on a PC that is busy with a game that took 12 ms instead of 0.2, six times a sentence."""
    return np.einsum("tk,dk->td", x, w)


def soft(x, axis=-1):
    x = np.exp(x - x.max(axis, keepdims=True))
    return x / x.sum(axis, keepdims=True)


class Net:
    """One small net: words and their pieces, three layers that look at the words around each, what is wanted, and which words are the values."""
    def __init__(self, d, n):
        real = lambda k: d[f"{n}.{k}"].astype(np.float32) * d[f"{n}.{k}.x"] if f"{n}.{k}.x" in d else d[f"{n}.{k}"].astype(np.float32)
        self.words = {w: k + 2 for k, w in enumerate(bytes(d[f"{n}.vocab"]).decode("utf-8").split("\n"))}
        self.word, self.gram, self.into, self.look, self.intent, self.means, self.tag = (real(k) for k in ("word", "gram", "into", "look", "intent", "means", "tag"))
        self.at = {k: real(k + ".b") for k in ("into", "look", "intent", "tag")}
        self.layers = [(real(f"conv{k}"), real(f"conv{k}.b"), int(step)) for k, step in enumerate(d[f"{n}.steps"])]

    def __call__(self, said):
        x = by(np.stack([self.word[self.words.get(w, 1)] + self.gram[pieces(w, len(self.gram))].mean(0) for w in said]), self.into) + self.at["into"]
        for w, b, step in self.layers:
            edge = np.zeros((step, x.shape[1]), np.float32)
            wide = np.concatenate([edge, x, edge]); y = by(np.concatenate([wide[:-2 * step], x, wide[2 * step:]], 1), w) + b
            half = y.shape[1] // 2
            x = x + np.tanh(y[:, :half]) / (1 + np.exp(-y[:, half:]))
        seen = by(soft(by(x, self.look) + self.at["look"], 0).T, x.T)
        return soft(by(np.concatenate([seen.ravel(), x.max(0)])[None], self.intent)[0] + self.at["intent"]), lambda want: soft(by(np.maximum(x * self.means[want], 0), self.tag) + self.at["tag"])


class Model:
    def __init__(self, path=None):
        with np.load(path or FILE, allow_pickle=False) as d:
            d = dict(d)
        self.names, self.tags = str(d["names"]).split(), str(d["tags"]).split()
        self.nets = [Net(d, n) for n in range(int(d["nets"]))]

    def guess(self, said):
        """(what is wanted, how sure, {value: (first word, the word behind the last)}) for the words of a sentence. More than one net: all of them have to name the same."""
        out = [net(said) for net in self.nets]
        wish = sum(p for p, _ in out) / len(out); n = int(wish.argmax())
        if not n or any(int(p.argmax()) != n for p, _ in out):
            return "none", 0., {}
        at, sure = spans(said, sum(tags(n) for _, tags in out) / len(out), self.names[n], self.tags)
        return self.names[n], float(wish[n]) * sure ** .5, at


def spans(said, t, name, tags):
    """For each value the one stretch of words that fits best, and how sure all of that is. A stretch has no mark at its ends."""
    at, sure, used = {}, 1., np.zeros(len(said), bool)
    for slot in NEEDS[name]:
        k = tags.index(slot); rest = np.log(1 - t[:, k] + 1e-9); total = rest.sum(); run = np.concatenate([[0], np.cumsum(np.log(t[:, k] + 1e-9) - rest)]); best = None
        for a in range(len(said)):
            for b in range(a + 1, len(said) + 1):
                if used[b - 1]:
                    break
                v = total + run[b] - run[a]
                if (best is None or v > best[0]) and said[a] not in ".,?" and said[b - 1] not in ".,?":
                    best = v, a, b
        if best is None or name in MAY and total > best[0]:
            sure *= float(np.exp(total)) if name in MAY else 0.
            continue
        at[slot] = best[1:]; used[best[1]:best[2]] = True; sure *= float(np.exp(best[0]))
    return at, sure


_lock, _model = threading.Lock(), None


def model():
    """Read once, when it is first needed. False where the file is not there or not whole: then all is as if there were none."""
    global _model
    with _lock:
        if _model is None:
            try:
                _model = Model()
            except (OSError, ValueError, KeyError, zlib.error):
                _model = False
        return _model


CLOCK = re.compile(r"\d|\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|noon|midnight|midday)\b")
LASTS = re.compile(r"(?:an?|half|\d|[a-z]+(?:[- ][a-z]+)?) ?.*\b(?:seconds?|secs?|minutes?|mins?|hours?|hrs?)\b.*")
DAY = re.compile(r"(?:today|tonight|tomorrow(?: (?:morning|afternoon|evening|night))?|later today|(?:(?:on|this|next|over|at|for) )?(?:the )?(?:week(?:end|day)?|(?:mon|tues|wednes|thurs|fri|satur|sun)day)(?: (?:morning|afternoon|evening|night))?|this (?:morning|afternoon|evening))")
# He takes it back, or puts it right, behind the first words: which of the two, and what then counts, is for the large model
TURNS = re.compile(r"\b(?:no(?! (?:sounds?|audio|noise|idea|clue|need|volume|music|internet|wi ?fi|connection|signal|network|more|space|room|longer|matter|rush|hurry|problem|worries|one|light)\b)|nah|nope|wait|never ?mind|forget (?:it|that)|scratch|actually|i mean|i meant|sorry|kidding|(?:hold|hang) on|changed my mind|make (?:that|it) (?=\d|[a-z]+(?:[ -][a-z]+)? ?(?:percent|minutes|seconds|hours|o'clock)))\b")
NUMBER = re.compile(r"\d.*|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|(?:thir|four|fif|six|seven|eigh|nine)teen|(?:twen|thir|for|fif|six|seven|eigh|nine)ty|hundred")
JOINS = re.compile(r"\b(?:and|then|but|or|because|so|if|when)\b|[.?!;]")
FEW = dict(app=4, place=4, list=3, n=5, dur=8, time=10, day=4, q=14, item=16, what=24)         # words that such a value has at most


def value(name, slot, text):
    """The words of a value as they go into the plain command, or nothing where it cannot be one."""
    text = " ".join(text.split()); low = text.casefold()
    if not text or len(text.split()) > FEW[slot]:
        return ""
    if slot in ("app", "place", "list", "n", "dur", "time", "day") and JOINS.search(re.sub(r"\b(?:and a (?:half|quarter)|and [a-z]+(?:[ -][a-z]+)? (?:seconds?|minutes?|mins?))\b", "", low)):
        return ""
    if slot == "dur":
        return text if LASTS.fullmatch(low) else ""
    if slot == "day":
        return text if DAY.fullmatch(low) else ""
    if slot == "time":
        if m := re.fullmatch(r"(?:in )?(.+) from now", low):
            low = "in " + m[1]
        low = re.sub(r"^(?:for|by|around|about) (?=(?:about )?\S)", "", low)
        if not CLOCK.search(low) and not LASTS.search(low):
            return ""
        return low if re.match(r"(?:at|in|on|tomorrow|tonight|today|this|next|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\b", low) else "in " + low if LASTS.fullmatch(low) else "at " + low
    if slot == "what" and name in ("remind", "timer_for"):
        return re.sub(r"(?i)^(?:to|for|that) ", "", text)
    if slot == "what":
        return re.sub(r"(?i)^that ", "", text)
    return text


def plain(text, sure=None):
    """What he said as a plain command, or "" where it is not sure. text: as it was heard, with its capitals and marks, since a name goes into the command as it stands."""
    said = cut(text)
    if not 1 <= len(said) <= LONG or TURNS.search(" ".join(w for w, _, _ in said[2:])) or not (m := model()):
        return ""
    name, much, at = m.guess([w for w, _, _ in said])
    if much < (sure or (SURER if name in COSTS else SURE)) or name not in PLAIN:
        return ""
    if name in CUES and not CUES[name].search(" ".join(w for w, _, _ in said)):
        return ""
    kept = {k for a, b in at.values() for k in range(a, b)}
    if any(NUMBER.fullmatch(w) for k, (w, _, _) in enumerate(said) if k not in kept):
        return ""                           # "bring it down to twenty" is more than "bring it down"
    said = {slot: text[said[a][1]:said[b - 1][2]] for slot, (a, b) in at.items()}
    got = {slot: value(name, slot, words) for slot, words in said.items() if slot != "day" or words.casefold() not in ("now", "right now")}
    if not all(got.values()) or name not in MAY and len(got) < len(NEEDS[name]):
        return ""
    if name == "note" and re.match(r"(?i)to ", got["what"]):
        return "make a note " + got["what"]
    out = re.sub(r"\[([^\]]*)\{(\w+)\}([^\]]*)\]", lambda p: f"{p[1]}{got[p[2]]}{p[3]}" if got.get(p[2]) else "", PLAIN[name])
    return re.sub(r"\{(\w+)\}", lambda p: got[p[1]], out)
