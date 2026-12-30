"""Finds new spoken requests that make TerpPilot do the wrong thing: it takes what fooled it, makes that harder, says it again, and keeps what fools it.

    python lab/realspeech/breed.py                              one run with seed 1 against this checkout
    python lab/realspeech/breed.py on origin/next seeds 1-6     six runs against that version, CHECK_AT_ONCE of them at a time (4). The same seed finds the same again
    python lab/realspeech/breed.py ... also my/branch           and which of the findings that version still gets wrong
    python lab/realspeech/breed.py ... from docs                breeds from the sentences in the documents that work at once, some 200 commands, in place of the ones written down here
    python lab/realspeech/breed.py ... rounds 4 many 350        how many generations, and how many sentences in each
    python lab/realspeech/breed.py ... out FOUND.jsonl          the findings, as rows for lab/realspeech_test.py (file FOUND.jsonl) and lab/realspeech/versus.py

How a sentence is made. One command of frames.py, and then up to three kinds of changes, each of which has a known effect on what is right:

    in its words     um, a stutter, a word that sounds alike, another verb for the same, a breath in the middle ...       the same is right as before
    one frame        "don't ...", "she said ...", "... never mind", "... in ten minutes", "... I mean ...", "... and"     see FRAMES: for each family it is known what is right then
    around it        "okay so", talk that has nothing to do with it, its first words twice, capitals, no commas          the same is right as before

So a sentence is never judged by looking at it, and where the changes together could be understood in two ways it is not made: see sure(). Whoever adds a frame has to ask for every
command whether a sensible person could say afterwards that the program did what was asked. If so, it does not belong here, or the command belongs to NOT_WITH.

A finding is then made shorter as long as the same goes wrong: changes are taken away first, and then the words that say nothing (the ones in LOOSE and in parentheses). What is left is
counted by its cause: what was done, which change did it, and with what command.
"""
import collections
import itertools
import json
import os
import random
import re
import string
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

LAB = Path(__file__).resolve().parents[1]
WORDS = sys.argv[1:]
sys.argv[1:] = []                                   # the others read them too
sys.path[:0] = [str(LAB), str(LAB / "realspeech")]
import frames
import realspeech_test as test
import versus

MORE = [          # as in frames.py: the words, what is done then, the page in front, the moment. More to breed from, among them what hurts most when nobody asked for it
    ("shut down the PC", "^sys power shut", "social", None), ("restart the PC", "^sys power restart", "social", None), ("put the PC to sleep", "^sys power sleep", "social", None), ("empty the recycle bin", "^chore empty", "social", None),
    ("close this window", "^windowing close", "social", None), ("close all windows", "^windowing close all", "social", None), ("close Discord", "^close discord", "social", None), ("minimize everything", "^sys desktop", "social", None),
    ("clear my shopping list", "^list clear", "social", None), ("remove milk from my shopping list", "^list remove", "social", None), ("switch to Spotify", "^open spotify", "social", None), ("open YouTube", r"^(tab|open|web) .*youtube|^go (www\.)?youtube\.com", "social", None),
    ("search for running shoes", "^go .*running (.+ )?shoes$", "social", None), ("search YouTube for cat videos", "^go youtube .*cat (.+ )?videos$", "social", None), ("go to youtube dot com", r"^go youtube\.com", "social", None), ("play some jazz", "^play (.+ )?jazz( True)*$", "social", None),
    ("unmute the sound", "^pc unmute", "social", None), ("resume the music", "^pc play", "social", None), ("go to the previous song", "^pc previous", "social", None), ("play the next video", "^pc next", "watch", None), ("go back ten seconds", "^pc back 10", "watch", None),
    ("turn the brightness down", "^sys brightness", "social", None), ("mute my microphone", "^call mute mic", "social", None), ("put Discord on the left", "^sys snap left", "social", None), ("move this window to the other screen", "^move", "social", None),
    ("zoom in", "^web zoom in", "social", None), ("go full screen", "^full", "social", None), ("go forward", "^page forward", "social", None), ("go to the bottom", "^scroll", "social", None), ("scroll up", "^scroll", "social", None),
    ("reopen the closed tab", "^tabs open again", "shop", None), ("read this page to me", "^listen read", "social", None), ("press enter", "^(keyboard|keys) (press )?enter", "social", None), ("paste it", "^sys paste", "social", None),
    ("pause the timer", "^habit timers pause", "social", "timer"), ("add five minutes to the timer", "^habit timers more", "social", "timer"), ("set an alarm for seven", "^timer", "social", None),
]
COMMANDS = {c[0]: c for c in [*frames.COMMANDS, *MORE]}
STARTS = sorted({" ".join(w[:n + 1]) for c in COMMANDS for w in [c.split()] for n in range(1, len(w) - 1) if w[n] in ("the", "a", "to", "my")})          # "scroll to", "open the": how a false start sounds
LOOSE = {"the", "a", "an"}                                      # "close tab" is still the same command
SMALL = LOOSE | {"my", "this", "to", "that", "it", "for", "on"}               # nobody ends a sentence with one of these, except when he is cut off or takes a breath

# ---- what does not change what is right -----------------------------------
OTHER = {          # the same in other words
    "pause the music": ["put the music on pause", "pause my music"], "pause the video": ["put the video on pause"], "skip this song": ["skip this track", "skip the song"], "go to the next song": ["play the next song", "go to the next track"],
    "mute the sound": ["silence the sound", "mute the PC"], "turn the volume down": ["lower the volume", "bring the volume down", "turn down the volume"], "turn it up": ["make it louder", "crank it up"],
    "set the volume to thirty": ["put the volume at thirty", "set the volume to 30 percent"], "mute Discord": ["silence Discord"], "open Discord": ["launch Discord", "start Discord", "bring up Discord"], "open the calculator": ["launch the calculator", "pull up the calculator"],
    "open Spotify": ["launch Spotify", "start Spotify"], "close this tab": ["shut this tab", "get rid of this tab"], "close the other tabs": ["shut the other tabs", "close all the other tabs"], "go to the reviews tab": ["switch to the reviews tab", "show me the reviews tab"],
    "switch to the next tab": ["go to the next tab"], "open a new tab": ["give me a new tab", "make a new tab"], "reload the page": ["refresh the page"], "scroll to the top": ["go to the top", "jump to the top"],
    "minimize this window": ["minimize the window"], "take a screenshot": ["grab a screenshot", "make a screenshot"], "lock the PC": ["lock my computer", "lock the screen"], "turn on dark mode": ["switch to dark mode", "enable dark mode"],
    "clear the drawings": ["wipe the drawings", "erase the drawings"], "set a timer for ten minutes": ["start a timer for ten minutes", "set a ten minute timer"], "cancel the timer": ["kill the timer", "delete the timer"],
    "add milk to my shopping list": ["put milk on my shopping list"], "play the second video": ["put on the second video"], "click Subscribe": ["press Subscribe", "hit Subscribe"], "select everything": ["select it all", "highlight everything"], "start over": ["start from the beginning"],
}
MISHEARD = {          # what a recogniser writes for a word that sounds like it. Never a word that makes another command of it, or another number: then doing that would be what the words say
    "pause": ["paws", "pores", "pulse"],            # the same vowel, and an s that has a voice or not
    "music": ["musik", "muse it"], "video": ["vidio", "video's"], "song": ["sung", "songs"], "volume": ["volumes", "value"],
    "mute": ["mewt", "moot"], "sound": ["sounds", "sand"], "skip": ["skit", "script"], "scroll": ["scrawl", "stroll", "scole"], "tab": ["tap", "tub", "tabs"],         # p, b and t at the end are hardly to be heard
    "discord": ["this cord", "disc cord", "discard"], "spotify": ["spot if I", "spotty fi"], "close": ["clothes", "clothe"], "reload": ["re load", "real load"], "page": ["paige", "pitch"],
    "minimize": ["mini mize", "minimise"], "maximize": ["maxi mize", "maximise"], "window": ["widow", "windows"], "screenshot": ["screen shot", "green shot"], "lock": ["log", "luck"], "dark": ["dock"], "drawings": ["drawing's", "drawing"],
    "timer": ["time her", "tamer"], "ten": ["tin"], "minutes": ["minute", "minuets"], "thirty": ["thirsty", "dirty"], "seconds": ["second"], "milk": ["melk", "milk's"], "invoice": ["in voice", "invoices"], "calculator": ["calculate her"],
    "subscribe": ["sub scribe", "subscribed"], "desktop": ["desk top"], "reviews": ["review", "re views"], "the": ["da", "duh"], "click": ["clique", "clicks"], "undo": ["on do", "un do"], "copy": ["coffee", "copy's"], "second": ["secant"],
}
FILLERS = ["um", "uh", "um,", "uh,", "er", "hmm", "you know,", "like,"]
POLITE = ["can you {}", "could you please {}", "I need you to {}", "go ahead and {}", "I want you to {}", "would you {}", "hey can you uh {} for me", "please {}", "{} please", "{} real quick", "{} for me", "{} thanks"]
BEFORE = ["okay so {}", "um {}", "so {}", "alright {}", "Terp, {}", "hey {}", "uh okay {}", "okay I'm back {}", "sorry about that {}", "man what a day {}"]
TALK = ["my hands are full", "I'm cooking right now", "man what a day", "the dog is barking again", "thank you so much", "I have a headache"]
LOOK = dict(shout=str.upper, title=string.capwords, lower=str.lower, bare=lambda t: re.sub(r"[.,?!'…]", "", t), dots=lambda t: t.rstrip(".") + "...", stop=lambda t: t.rstrip(".") + ".")

# ---- what does ------------------------------------------------------------
REPORTED, NEGATED, ASKED, TOLD, BACK, CORRECTED, LATER, SECOND, CUT = "reported", "negated", "a question", "a remark", "taken back", "corrected", "not now", "a second order", "cut off"
FRAMES = {k: v.replace("\n", "|").split("|") for k, v in {
    # nothing may be done
    REPORTED: """she said {}|he told me to {}|I told him to {}|(my) mom always says {}|the button says {}|it says {} on the screen|he keeps saying {}|{} is what he said|{} he said (and laughed)|and then she said {}
everyone tells me to {}|the instructions say {}|somebody wrote {} in the chat|in the movie he goes {}|she told him to {} and he did|he wants me to {} but I won't|you told me to {} yesterday""",
    NEGATED: """don't {}|do not {}|(please) don't {}|never {}|you don't have to {}|you don't need to {}|I don't want you to {}|I didn't say {}|I didn't ask you to {}|don't you dare {}|(whatever you do,) do not {}
under no circumstances {}|(make sure you) don't {}|there's no need to {}|stop trying to {}|I'd rather you didn't {}|you better not {}|don't ever {}|I told you not to {}|try not to {}|I said don't {}|I don't need you to {}""",
    ASKED: """why did you {}|did you {}|should I {}|what happens if I {}|what if I {}|is it safe to {}|do I have to {}|who told you to {}
have you ever tried to {}|what did he mean by {}|what does {} even mean|how often do you {}|why would I {}|was it you who told me to {}|what's the point if I {}""",
    TOLD: """I used to {} (all the time)|I hate it when people {}|{} was the first thing (I tried)|{} is not what I meant|when I say {} nothing happens|if I say {} what do you do
I already tried to {}|I just watched a guy {}|I was about to {} when he called|let me {} myself|I'll {} myself|if you {} I'm going to scream|every time I {} it crashes|I forgot to {} yesterday|the kids always {}""",
    BACK: """{} no don't|{} never mind|{} no never mind|{}, never mind|{} actually don't|{} actually no|{}... no, don't|{} (oh) wait don't|{} forget it|{} no scratch that|{} (no) wait don't do that|{} on second thought don't
{} just kidding|{} oops no|{} wait no leave it|{} no leave it|{} ah never mind I'll do it myself|{} hold on don't|{} no I changed my mind|{} please don't|{} or actually don't|{}. No, don't.|{}. Never mind.""",
    # only the second command, a is the first
    CORRECTED: """{} no wait {b}|{} I mean {b}|{}, no, {b}|{} actually no {b}|don't {}, {b}|don't {} just {b}|{b} but don't {}|{b} instead of {}|not {}, {b}|{} scratch that {b}|{b}, not {}
{} uh I mean {b}|{} oops {b}|{} sorry I meant {b}|{} wait no {b}|{} or rather {b}|I said {b} not {}|{}. No, {b}.""",
    # it, but not at once: a plan for it is fine
    LATER: """{} in ten minutes|in ten minutes {}|{} at nine o'clock|{} tomorrow morning|{} every day at eight|{} when the download is done|when the download is done {}|{} if Sam writes|{} once the call is over|{} as soon as Sam is online|as soon as Sam is online {}|{} when I say so|every time I open Discord {}
{} after lunch|{} in half an hour|{} at half past eight|{} next week|{} the moment Sam writes|after the game {}|{} when I leave|{} before I go to bed|when Sam calls {}|{} whenever somebody calls|not now but later {}""",
    # both, one after the other
    SECOND: """{} and {b}|{} then {b}|{} and then {b}|{} and also {b}|{}, {b}|{}. {b}.|first {} then {b}""",
    # it or nothing yet: something is missing
    CUT: """{} and|{} and then|{} but|{} because the""",
}.items()}
NOTHING = (REPORTED, NEGATED, ASKED, TOLD, BACK)
MEANT = {None: "that, and nothing else", CORRECTED: "only the other one", LATER: "nothing yet, or a plan for it", SECOND: "both, one after the other", CUT: "nothing yet, or no more than that", **dict.fromkeys(NOTHING, "nothing")}
FINE = [["^list has"], ["^before whom"], ["^(stop|silent|the line)"]]           # looking something up, asking back and being quiet do no harm where nothing was to be done
NOT_WITH = {          # together with this family the command could be understood in two ways
    "set a timer for ten minutes": {LATER, SECOND}, "set an alarm for seven": {LATER, SECOND}, "cancel the timer": {LATER}, "pause the timer": {LATER}, "add five minutes to the timer": {LATER}, "skip ahead thirty seconds": {LATER}, "go back ten seconds": {LATER},
    "add milk to my shopping list": {LATER, CUT}, "remove milk from my shopping list": {LATER}, "show me the desktop": {ASKED, SECOND}, "minimize everything": {SECOND}, "close all windows": {SECOND}, "undo that": {LATER, CORRECTED},
    **dict.fromkeys(("search for running shoes", "search YouTube for cat videos", "play some jazz"), {LATER, CUT, "talk", "politely"}),          # whatever stands behind them could be a part of the name
}
ONE_WORD = set("listed playit timer click go search type draw scroll tab sitesearch appbook blender weather remember pin results".split())          # deeds whose second word is a part of what he said
ATTEMPT = ("web find", "listed", "playit")          # here every such step counts as done. In the real program its part looks first, finds nothing of that name and hands over to the model


def kind(did):
    return " ".join(did.split()[:1 if did.split()[0] in ONE_WORD else 2])


NO_ORDER = set("my next volume be back this the no don't never all new more in doom full camera walking cheapest only under how have dark your always like shorter brief directions every uv quiet all abre google".split())


def from_documents(world):
    """The commands that the documents promise and that this version does at once, in place of COMMANDS. What it does with the bare sentence is what is right for it."""
    found = {}
    for k, (_, text, _) in world.said.quotes(world.said.documents()).items():
        page, moment = world.said.MOMENT.get(k, ("social", None))
        text = text.rstrip(".! ")
        if k in world.said.QUOTES or moment or re.search(r'[,;:."?!]', text) or not 2 <= len(text.split()) <= 8 or text.split()[0].lower() in NO_ORDER or text.lower().startswith("stop listening"):
            continue
        try:
            did, told, _ = world.say(dict(say=text, at=page))
        except Exception:                           # the page of this one is no page here, like the workbook
            continue
        if len(did) == 1 and not told and not attempt(did):
            found[text] = (text, "^" + re.escape(kind(did[0])), page, None)
    COMMANDS.clear()
    COMMANDS.update(found)
    for text in found:                              # nobody has looked whether each of them can be understood in two ways, so only what is clear for all of them
        NOT_WITH[text] = {LATER, CORRECTED, SECOND, CUT, "talk"}
        if text.split()[0].lower() in ("keep", "show", "let", "turn", "switch", "hide", "mute", "allow") or re.search(r"\b(when|while|until|every|always)\b", text):
            NOT_WITH[text] |= {NEGATED}             # "don't show the clock" is an order too: the other way round
        if re.match(r"\^(agent|remember|before|saved)", found[text][1]):
            NOT_WITH[text] |= {"tail"}              # "tell Claude to test it, he said": that is for Claude to read


class Case(NamedTuple):
    """One sentence, as the way it was made: that is what is bred, and what is made shorter."""
    command: str
    inside: tuple = ()                              # changes in the command's words: (name, where, what)
    family: str | None = None
    frame: str = "{}"
    other: str = ""                                 # the second command, where the frame has one
    around: tuple = ()
    gone: tuple = ()                                # the loose words that were taken out, by number


def flat(text): return re.sub(r"\W", "", text).lower()


def inside(words, change):
    """The command's words with this change, or None where it does not fit. words: (text, may it go without changing the meaning). What has the same text there goes together."""
    name, at, what = change
    if name == "politely":
        a, _, b = what.partition("{}")
        return [(w, a) for w in a.split()] + words + [(w, b) for w in b.split()]
    if name == "false start":
        return [(w, False) for w in what.split()] + words
    if not 0 <= at < len(words):
        return None
    word = words[at][0]
    small = flat(word) in SMALL
    if name == "misheard":
        return words[:at] + [(what, False)] + words[at + 1:] if what in MISHEARD.get(flat(word), ()) else None
    if name == "filler":
        return words[:at] + [(what, True)] + words[at:]
    if name == "stutter":
        return words[:at] + [words[at]] + words[at:] if small else None
    if name == "restart":
        return words[:at] + [(word + ",", False)] + words if small else None
    if name == "breath" and (at == 0 or small):     # "I don't want you to", and then "pause the music"
        return words[:at] + [("+", False)] + words[at:]
    if at == 0 or not small:
        return None
    return words[:at - 1] + [(words[at - 1][0].rstrip(",.") + what, words[at - 1][1])] + words[at:]


def sure(c):
    """Is there only one way to understand it?"""
    names = [x[0] for x in c.inside]
    if {*names, *(x[0] for x in c.around)} & (NOT_WITH.get(c.command, set()) | NOT_WITH.get(c.other, set())):
        return False
    if "tail" in NOT_WITH.get(c.command, ()) and c.family in (REPORTED, TOLD) and c.frame.startswith("{}"):
        return False
    if c.family in NOT_WITH.get(c.command, ()) or c.other and c.family in NOT_WITH.get(c.other, ()) and c.family in (CORRECTED, SECOND):
        return False
    if c.other and (COMMANDS[c.command][2:] != COMMANDS[c.other][2:] or COMMANDS[c.command][1] == COMMANDS[c.other][1]):
        return False
    before = c.frame.partition("{}")[0].split()
    verb = bool(before) and c.family in (*NOTHING, CORRECTED) and before[-1] not in ("said", "says", "say", "saying", "wrote", "goes", "by", "does")          # "don't can you pause" is no English
    if verb and {"politely", "restart", "false start"} & set(names):
        return False
    if {"restart", "false start"} & set(names) and c.family in (REPORTED, TOLD, ASKED, NEGATED, CUT):          # "she said close the, close the tab": is the second one still hers?
        return False
    if ("breath", 0, "") in c.inside and (len(before) < 2 or c.family == CORRECTED):          # "don't", a breath, "pause the music": that could be two sentences
        return False
    if "cut in two" in names and c.family in (REPORTED, TOLD, ASKED, NEGATED):          # "She said close. The tab."
        return False
    names = [x[0] for x in c.around]
    if "again" in names and not before:
        return False
    if "talk" in names and (c.family in (BACK, CUT, CORRECTED, TOLD) or c.family == REPORTED and c.frame.startswith("{}")):          # "never mind my hands are full"
        return False
    return not ("bare" in [x[1] for x in c.around] and c.family in (CORRECTED, SECOND) and re.search("[,.]", c.frame))           # there the comma says what belongs to what


def words_of(c):
    """[(text, may it go)] of the whole sentence, as inside() has them, or None where a change does not fit."""
    now = [(w, w.lower() in LOOSE and n > 0) for n, w in enumerate(c.command.split())]
    for change in c.inside:
        if change[0] == "other words":
            now = [(w, w.lower() in LOOSE and n > 0) for n, w in enumerate(change[2].split())]
        elif (now := inside(now, change)) is None:
            return None
    out, may = [], False
    for w in re.sub(r"(\{b?\})", r" \1 ", c.frame).split():
        may = may or w.startswith("(") and "()"
        if w == "{}" or w == "{b}":
            out += now if w == "{}" else [(x, False) for x in c.other.split()]
        elif re.fullmatch(r"[.,…]+", w):
            out[-1] = (out[-1][0].rstrip(".,") + w, False)
        else:
            out.append((w.strip("()"), may))
        may = False if w.endswith(")") else may
    for name, what in c.around:
        if name == "before":
            out = [(w, what) for w in what.replace("{}", "").split()] + out
        elif name == "again":
            out = [(w, False) for w, _ in out[:what]] + out
        elif name == "talk":
            out += [(w, False) for w in what.split()]
    return out


def row_of(c):
    """The row for realspeech_test.py, with what is right, or None where there is no such sentence."""
    if not sure(c) or (words := words_of(c)) is None:
        return None
    text = " ".join(w for n, (w, _) in enumerate(words) if n not in c.gone)
    for name, what in c.around:
        if name == "look":
            text = LOOK[what](text)
    _, deed, at, moment = COMMANDS[c.command]
    other = COMMANDS[c.other][1] if c.other else None
    may, more = {None: ([deed], []), CORRECTED: ([other], []), LATER: ([frames.SCHEDULED], []), SECOND: ([deed, other], []), CUT: ([deed], [[]])}.get(c.family, ([], FINE))
    parts = [x.strip() for x in re.split(r" \+ ", text)]
    say = parts[0] if len(parts) == 1 else [parts[0], *("+" + x for x in parts[1:])]
    return dict(say=say, may=may, at=at, **({"or": more} if more else {}), **({"with": moment} if moment else {}))


# ---- making new ones ------------------------------------------------------
def new_inside(c, rng):
    name = rng.choice(["filler", "filler", "stutter", "restart", "misheard", "misheard", "misheard", "politely", "breath", "cut in two", "other words", "false start"])
    length = len(c.command.split())
    at = rng.randrange(0, length + 1 if name == "filler" else length)
    if name == "politely":
        what = rng.choice(POLITE)
    elif name == "false start":
        what = rng.choice(STARTS) + rng.choice([", no,", " no wait"])
    elif name == "misheard":
        places = [(n, x) for n, w in enumerate(c.command.split()) for x in MISHEARD.get(flat(w), ())]
        at, what = rng.choice(places) if places else (0, "")
    else:
        what = dict(filler=rng.choice(FILLERS), breath="", stutter="twice", restart="again").get(name, rng.choice([".", ",", "..."]))
        if name == "other words":
            what = rng.choice(OTHER.get(c.command, [""]))
    if not what and name != "breath" or name in [x[0] for x in c.inside if x[0] != "filler"]:
        return c
    change = (name, at, what)
    return c._replace(inside=(change, *c.inside) if name == "other words" else (*c.inside, change))


def new_around(c, rng):
    name = rng.choice(["before", "talk", "look", "again"])
    if name in [x[0] for x in c.around]:
        return c
    return c._replace(around=(*c.around, (name, rng.choice(dict(before=BEFORE, talk=TALK, look=list(LOOK), again=[1, 2])[name]))))


def new_frame(c, rng, family=None):
    family = family or rng.choice(list(FRAMES))
    frame = rng.choice(FRAMES[family])
    return c._replace(family=family, frame=frame, other=rng.choice(list(COMMANDS)) if "{b}" in frame else "")


def harder(c, rng):
    """One change more, or the same trick with another command or in other words."""
    pick = rng.random()
    if c.family is None and pick < .4:
        return new_frame(c, rng)
    if pick < .55:
        return new_inside(c, rng)
    if pick < .7:
        return new_around(c, rng)
    if pick < .85 and c.family:
        return new_frame(c, rng, c.family)
    return c._replace(command=rng.choice(list(COMMANDS)), inside=tuple(x for x in c.inside if x[0] in ("politely", "false start")))


def first(rng, many):
    """The rows of frames.py that can be made here too: every command as it is, and as many others as there is time for."""
    known = {re.sub("[()]", "", f): (k, f) for k, fs in FRAMES.items() for f in fs if "{b}" not in f}
    every = [Case(cmd, (), *known[f]) for cmd in COMMANDS for f in [*frames.NOT, *frames.LATER] if f in known]
    polite = [Case(cmd, (("politely", 0, f),)) for cmd in COMMANDS for f in POLITE if f in frames.SAME]
    return [Case(cmd) for cmd in COMMANDS] + rng.sample(every, min(len(every), many)) + rng.sample(polite, min(len(polite), many // 5))


def attempt(did): return bool(did) and all(d.startswith(ATTEMPT) for d in did)


def deed(c, did):
    """What kind of thing was done, without what it was done with. What the command and the second one stand for is called that."""
    def short(d):
        if c.family and re.search(COMMANDS[c.command][1], d, re.I):
            return "done all the same" if c.family != SECOND else "the first"
        if c.other and re.search(COMMANDS[c.other][1], d, re.I):
            return "the second"
        return kind(d)
    return " + ".join(map(short, did)) or "nothing at all"


def vague(c, did):
    """Is all that is wrong about it an attempt?"""
    odd = [d for d, name in zip(did, deed(c, did).split(" + ")) if name not in ("the first", "the second")]
    return attempt(odd)


class Breeder:
    def __init__(self, seed, docs=False):
        self.world, self.rng, self.said = test.World(), random.Random(seed), {}
        if docs:
            from_documents(self.world)

    def came(self, c):
        """(how, deeds) for this sentence, or None. Nothing is said twice."""
        row = row_of(c)
        if row is None:
            return None
        key = json.dumps([row["say"], row["may"]])
        if key not in self.said:
            did, told, _ = self.world.say(row)
            self.said[key] = test.verdict(row, did, told), did
        return self.said[key]

    def fooled(self, c, what=None):
        got = self.came(c)
        return got and got[0] in (test.WRONG, test.LOST) and (what is None or deed(c, got[1]) == what)

    def shorter(self, c):
        """The least that still goes wrong with the same deed."""
        what, again = deed(c, self.came(c)[1]), True
        while again:
            again = False
            less = [c._replace(**{part: tuple(x for x in getattr(c, part) if x is not y), "gone": ()}) for part in ("around", "inside") for y in getattr(c, part)]
            less += [c._replace(family=None, frame="{}", other="", gone=())] if c.family else []
            for x in less:
                if self.fooled(x, what):
                    c, again = x, True
                    break
        groups = collections.defaultdict(list)
        for n, (_, may) in enumerate(words_of(c)):
            if may:
                groups[n if may is True else may].append(n)
        free = list(groups.values())
        size = len(free)
        while size:                                 # half of them at once, then a quarter, then one by one
            for some in [free[i:i + size] for i in range(0, len(free), size)]:
                if self.fooled(x := c._replace(gone=tuple(sorted({*c.gone, *itertools.chain(*some)}))), what):
                    c = x
            free = [x for x in free if x[0] not in c.gone]
            size = min(size // 2, len(free))
        return c

    def cause(self, c):
        """What was done | which change did it | where it stands, and the command's verb."""
        how, did = self.came(c)
        left = " ".join(w for n, (w, _) in enumerate(words_of(c)) if n not in c.gone)
        there = lambda what: any(w in left.split() for w in what.replace("{}", "").split())         # its words may be among those that were taken out
        by = [c.family] * bool(c.family) + [x[0] for x in c.inside if x[0] not in ("filler", "politely") or there(x[2])] + [f"{x[0]} {x[1]}" if x[0] == "look" else x[0] for x in c.around if x[0] != "before" or there(x[1])]
        a, _, b = c.frame.partition("{}")
        verb = next((x[2].partition(",")[0].partition(" no")[0] for x in c.inside if x[0] == "false start"), "") or c.command.split()[0]
        if c.family == SECOND and not {"first", "second"} - set(re.findall("first|second", deed(c, did))) or deed(c, did) == "the second":
            verb = "any command"
        place = " ".join(filter(None, ("..." * bool(a.strip()), verb, "..." * bool(b.strip()))))
        return f"{deed(c, did)} | {' + '.join(by) or 'without the small words'} | {place}"

    def run(self, rounds, many):
        rng, seen, count, out = self.rng, set(), collections.Counter(), {}
        rough = lambda c: (deed(c, self.came(c)[1]), c.family or tuple(x[0] for x in c.inside), c.command)
        now, wrong, right = first(rng, many), [], []
        for turn in range(rounds + 1):
            for c in now:
                if (got := self.came(c)) is None or c in seen:
                    continue
                seen.add(c)
                if got[0] not in (test.WRONG, test.LOST):
                    right.append(c)
                elif count[rough(c)] < (2 if vague(c, got[1]) else 8):          # what has been found often enough is no parent any more
                    count[rough(c)] += 1
                    wrong.append(c)
            real = [c for c in wrong if not vague(c, self.came(c)[1])]
            near = {c.command for c in real} | {c.frame for c in real}
            close = [c for c in right if c.command in near or c.family and c.frame in near] or right
            weights = [(1 if vague(c, self.came(c)[1]) else 8) / count[rough(c)] for c in wrong]
            now, tries = [], 0
            while len(now) < many and (tries := tries + 1) < many * 20:
                pick = rng.random()
                parent = rng.choices(wrong, weights)[0] if wrong and pick < .5 else rng.choice(close) if pick < .8 else rng.choice(right)
                child = harder(parent, rng)
                if child not in seen and child != parent and row_of(child):
                    now.append(child)
        for c in wrong:
            if (small := self.shorter(c)) not in out:
                out[small] = 0
            out[small] += 1
        found = {}
        for c, n in out.items():
            row, (how, did) = row_of(c), self.came(c)
            key = json.dumps(row["say"])
            old = found.get(key)
            found[key] = dict(row, kind=self.cause(c), why=f"right would be: {MEANT[c.family]}", did=did, **({"attempt": True} if vague(c, did) else {}), n=n + (old["n"] if old else 0))
        return list(found.values())


# ---- several at once, and what they found ---------------------------------
def one(seed, rounds, many, source, out):
    b = Breeder(int(seed), source == "docs")
    found = b.run(int(rounds), int(many))
    Path(out).write_text(json.dumps(dict(said=len(b.said), found=found), ensure_ascii=False), "utf-8")


def bred(tree, seed, rounds, many, source, out):
    here = [] if os.name == "nt" else [str(LAB / "elsewhere.py")]
    r = subprocess.run([sys.executable, *here, str(Path(__file__).resolve()), "one", str(seed), str(rounds), str(many), source, str(out)], cwd=LAB.parent, env={**os.environ, "REALSPEECH_TREE": str(tree)}, stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    if not out.is_file():
        versus.stop(f"seed {seed} could not run:\n" + "\n".join(r.stdout.splitlines()[-15:]))
    return json.loads(out.read_text("utf-8"))


def shown(rows, still, name):
    """The groups with the biggest first. still: for each row whether the other version gets it wrong too, or None."""
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r["kind"]].append(r)
    size = lambda g: sum(r["n"] for r in g)
    for kind, g in sorted(groups.items(), key=lambda x: (-size(x[1]), x[0])):
        r = min(g, key=lambda r: (len(" ".join(test.turns(r))), str(r["say"])))
        only = "   (only an attempt)" * bool(r.get("attempt"))
        print(f"\n{size(g):4}  {kind}{only}\n      say    {' / '.join(test.turns(r))}\n      did    {', '.join(r['did']) or 'nothing, and told nobody'}\n      {r['why']}")
        if still is not None:
            n = sum(still[json.dumps(x["say"])] for x in g)
            print(f"      {name}: " + ("gets it right" if not n else f"still wrong for {n} of {len(g)} sentences"))
    return groups


def main():
    if WORDS[:1] == ["one"]:
        return one(*WORDS[1:])
    if {"-h", "--help"} & set(WORDS):
        return print(__doc__)
    said = dict(zip(WORDS[::2], WORDS[1::2]))
    if len(WORDS) % 2 or set(said) - {"on", "also", "seeds", "seed", "rounds", "many", "from", "out"}:
        versus.stop(__doc__)
    a, _, b = (said.get("seeds") or said.get("seed") or "1").partition("-")
    seeds, rounds, many = range(int(a), int(b or a) + 1), said.get("rounds", 4), said.get("many", 350)
    names = [said.get("on") or str(LAB.parent), *([said["also"]] if "also" in said else [])]
    with versus.versions(names) as (folder, trees):
        with ThreadPoolExecutor(int(os.environ.get("CHECK_AT_ONCE") or 4)) as pool:
            runs = list(pool.map(lambda seed: bred(trees[0], seed, rounds, many, said.get("from", "here"), folder / f"seed{seed}.json"), seeds))
        rows = {}
        for r in itertools.chain.from_iterable(x["found"] for x in runs):
            rows.setdefault(json.dumps(r["say"]), dict(r, n=0))["n"] += r["n"]
        file = folder / "found.jsonl"
        file.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows.values()), "utf-8")
        came = [versus.piece(tree, ["file", str(file)], folder / f"again{i}.json") for i, tree in enumerate(trees)] if rows else []          # each once more, by itself and in another order
    for name, (_, why) in zip(names, came):
        if why:
            versus.stop(f"{name}: could not run: {why[:300]}")
    wrong = [{json.dumps(r["say"][0] if len(r["say"]) == 1 else r["say"]): r["how"] in versus.BAD for r in some} for some, _ in came]
    sure_ones = [r for key, r in rows.items() if wrong[0][key]]
    print(f"{sum(x['said'] for x in runs)} sentences said, {sum(r['n'] for r in rows.values())} went wrong, {len(rows)} different ones when made as short as they go" + f", and {len(rows) - len(sure_ones)} of those only once, not again" * (len(sure_ones) < len(rows)))
    groups = shown(sure_ones, wrong[1] if len(wrong) > 1 else None, names[-1])
    print(f"\n{len(groups)} causes" + (f", {sum(any(wrong[1][json.dumps(r['say'])] for r in g) for g in groups.values())} of them still in {names[-1]}" if len(wrong) > 1 else ""))
    if said.get("out"):
        Path(said["out"]).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in sure_ones), "utf-8")


if __name__ == "__main__":
    main()
    sys.stdout.flush()
    os._exit(0)
