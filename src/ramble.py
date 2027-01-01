"""What he says to a coding agent while he thinks aloud, made into the message he means. The words that go to the model and what is checked behind it; agents.py shows it to him and sends it.

    needs(text)                 is it worth working out? A short clear sentence goes as he said it
    addressed(text)             "tell Claude the button is ... no wait ...": (the app, what stands behind it), for those only
    Repo(folder)                the names in a project: its files, what is defined in them, its branches
    Repo.heard(text)            which of them he may have said: "use cart" is useCart. They are found by sound, here on this PC
    given(...)                  what the model gets
    lost(before, after)         a number, or every "don't", that did not get into the message
    edit(message, said)         "drop the second one", "also say do not touch the tests", without a model. None: only the model can do that
    edits(message, said)        is this a change of the message at all?
"""
import functools
import importlib
import re
import sys
import threading
import time
import types
from pathlib import Path

import words

LONG, SOME = 30, 12             # so many words are a ramble whatever is in them, and so many when he corrects himself in them
MOST = 28                       # names that the model gets to see
WIDE = 6                        # words of one spoken name
SURE = .77                      # a name that fits less well is not told
ENOUGH = .7                     # seconds that looking for names may take in a huge project

# He takes something back while he speaks. "Actually" alone is no correction, and "no" only where a new try follows
TURNS = re.compile(r"(?i)(?:^|[\s,.;:!?-])(?:(?:no|nope|oh|oops),? (?:wait(?! (?:time|list|state)s?\b)|sorry|actually|scratch|not|make that|to the|the|in the|on the|i mean)|(?:wait|sorry|hold on),? (?:no|actually|not|make|i mean)|scratch that|strike that|forget (?:that|it|the)|never ?mind|"
                   r"on second thoughts?|i meant?\b|or rather|make that|you know what|what(?:'s| is) it called|what was the (?:first|second|third|other|last))\b|\b(?:no|not)[,.]? no\b|, no,|\. No,|\w No, ")
POINTS = re.compile(r"(?i)\b(?:this|that|these|those)(?: \w+)? (?:button|thing|here|one|box|field|link|icon|picture|image|menu|row|line|text|part|spot|card|screen|panel|enemy|model|object|function|file|error|message)\b|\b(?:right|over|down|up) here\b|\bthis here\b|\b(?:like|at|on|under|over|next to|around|to|move|delete|remove|fix|change|make) (?:this|these)\b")
LITERALLY = re.compile(r"(?i)\b(?:word for word|verbatim|exactly (?:this|these words|what i say|as i say it)|in (?:exactly )?(?:these|my) (?:own |exact )?words)\b|\b(?:this|these|the following)(?: \w+)?\s*:\s*\S")          # "shorten this: ...": what stands behind it is a text to work on, not his thinking aloud
_APPS = dict(claude=r"claude(?: code| desktop)?|claud|clawed|claw", codex=r"codex|code x|codecs", agy=r"anti ?gravity", omp=r"o ?m ?p", t3=r"t ?(?:3|three) code", hermes=r"hermes(?: agent)?")
_ONE = "|".join(f"(?P<{k}>{how})" for k, how in _APPS.items())
_ANY = "|".join(_APPS.values())
_HEAD = re.compile(rf"(?is)\W*(?:(?:okay|ok|so|um+|uh+|hey|yeah|alright|right|well|now|and|please|terp(?: ?pilot)?|(?:can|could|would|will) you(?: please)?)\W+)*(?:(?:tell|ask|have|get|let|message)\s+(?:{_ONE})|(?P<run>tel ?claw?u?e?d))\b(?!['\u2019]s\b)(?!\s+(?:and|or)\s|\s+in (?:the |my )?(?:t ?3|tern|terminal|(?:\w+ ){{1,4}}(?:chat|thread|session|project|repo)\b))[\s,.:]*(?:(?:okay|um+|uh+|so)[\s,.]+)*(?:to\s+(?=\w))?(?P<what>.+)")
_OTHER = re.compile(rf"(?i)\b(?:tell|ask|message|send (?:it|this|that) to) (?:{_ANY})\b")


def count(text):
    return len(re.findall(r"[^\W_]+(?:['\u2019][^\W_]+)*", text or ""))


def needs(text):
    """Is it long, or does he correct himself in it? What he wants to be sent word for word stays."""
    if not text or "\n" in text.strip() or LITERALLY.search(text):
        return False
    n = count(text)
    return n >= LONG or n >= SOME and bool(TURNS.search(text))


def addressed(text):
    """(app, what he said to it), when a ramble is for one agent and nobody else. The app is named at the very start, so this is sure without a model."""
    if len(text) > 8000 or not (m := _HEAD.fullmatch(text)) or not needs(m["what"]) or _OTHER.search(m["what"]):
        return None
    return next((k for k in _APPS if m[k]), "claude"), m["what"].strip()


def begins(text):
    """The app he has begun to talk to, or "". Then the names of his project are read while he goes on."""
    m = _HEAD.fullmatch(text[:300])
    return next((k for k in _APPS if m[k]), "claude") if m else ""


# ---- the names in his project ----------------------------------------------------
@functools.cache
def _find(part):
    """How the add-on codefind reads a project and compares names with what was said. Only these files of it, whether it is on or not: they look and do nothing else."""
    if "codefind_" not in sys.modules:
        home = types.ModuleType("codefind_")
        home.__path__ = [str(Path(__file__).resolve().parents[1] / "addons" / "codefind")]
        sys.modules["codefind_"] = home
    return importlib.import_module("codefind_." + part)


def where(window, title="", kept=()):
    """The project of the window in front, or None."""
    try:
        return _find("places").of(window, title, kept)
    except (RuntimeError, OSError, ValueError):
        return None                             # on another computer, or two of one name: then without names


def seen(row):
    """A window as the list of windows knows it, for where()."""
    return _find("places").Seen(row)


def home(folder):
    """The project that a folder lies in, or None. Never a place in the network, nor a whole drive."""
    try:
        return _find("places").top(folder) if folder else None
    except (OSError, ValueError):
        return None


def branches(folder):
    """The names of the branches, read from the files of git itself. A worktree keeps them elsewhere, so that is followed."""
    git = Path(folder) / ".git"
    try:
        if git.is_file():
            git = (git.parent / git.read_text("utf-8", "replace").removeprefix("gitdir:").strip()).resolve()
            if (common := git / "commondir").is_file():
                git = (git / common.read_text("utf-8").strip()).resolve()
        if _find("places").far(git):
            return []
        out = [p.relative_to(git / "refs" / "heads").as_posix() for p, _ in zip((p for p in (git / "refs" / "heads").rglob("*") if p.is_file()), range(400))]
        if (packed := git / "packed-refs").is_file():
            out += re.findall(r"(?m)^[0-9a-f]{40,64} refs/heads/(\S+)$", packed.read_text("utf-8", "replace")[:400_000])[:400]
        return list(dict.fromkeys(out))
    except (OSError, ValueError):
        return []


CUES = set("function method class component hook file module script page page's branch table type enum constant variable service worker".split())
PLAIN = CUES | set("button system manager service controller server client model view container wrapper helper handler provider factory window image input error event state value count index table leave".split())       # as the last word of a name they say nothing by themselves
DULL = words.COMMON | set("should must not no yes now then than just only also too very really maybe but so if when where who why how all any some more most less much many same other one two three first second third last new old good bad off out over under into about after before again because think thing things".split())      # a name made of these alone is hardly ever what he means
CUT = re.compile(r"[^\W_]+(?:['\u2019][^\W_]+)*|\.(?=\w)|[^\w\s]")
TESTY = re.compile(r"(?i)(?:^|[/._-])(?:tests?|specs?)(?:[/._-]|$)")


@functools.cache
def _heard():
    match = _find("match")
    return re.compile("(?i)" + "|".join([r"\b[b-hj-z]\b", rf"\b(?:{'|'.join(match.LETTERS)})\b", r"hundred|ty [a-z]+\b", *(f"(?:{p.pattern})" for p, _ in match.HEARD)]))


STRANGE = re.compile(r"[^\w./@+$\[\]()# -]|\w+ \w+ \w+ \w+ \w+")       # whoever wrote the project chose its file names. One that is a sentence tells the model nothing


class Repo:
    """One project. The names stay in memory, and none of the code is kept."""

    def __init__(self, folder):
        self.folder, self.project = Path(folder), _find("scan").Project(folder)
        self.of, self.stems, self.trees = None, None, None

    def warm(self):
        self.project.fresh(0)

    def ready(self, wait):
        """What is known now. A project that is not read after so long is left out: his words matter more than its names."""
        try:
            now = self.project.fresh(wait)
        except RuntimeError:
            return None
        if now and now is not self.of:
            Names, names, stems = _find("match").Names, _find("scan"), {}
            for rel in now.files:
                name = rel.rpartition("/")[2]
                stem = name.rsplit(".", 1)[0] if "." in name[1:] else name
                for x in {stem, stem.partition(".")[0] or stem, name.replace(".", " ") if names.ext(rel) in ("json", "toml", "yml", "yaml", "css", "md") else stem}:       # "ShopGui.client.luau" is said "shop GUI", and theme.css "theme CSS"
                    stems.setdefault(x, []).append(rel)
            self.stems, self.files = stems, Names(sorted(stems))
            self.trees = {}
            for b in branches(self.folder):
                for x in {b, b.rpartition("/")[2]}:
                    self.trees.setdefault(x, []).append(b)
            self.tails = {}
            for name, spots in now.places.items():
                if name[:1].isupper() and any(what in ("class", "function", "struct") for _, what, _ in spots) and len(cut := _find("match").cut(name)) > 1:
                    self.tails.setdefault(cut[-1], []).append(name)
            self.of, self.twigs = now, Names(sorted(self.trees))
        return now

    def heard(self, text, wait=None):
        """[(what he said, the name, what it is, where)], in the order he said them. Many only sound alike: which he means, the sense of the sentence says."""
        if not (now := self.ready(wait or (.5 if self.project.now else 3))):          # what it knew a moment ago is good enough. The first look at a project was begun while he spoke
            return []
        odd = _heard()
        until, match, found = time.perf_counter() + ENOUGH, _find("match"), {}
        ends = importlib.import_module("codefind_.scan").TEXTS
        said = [(m[0], m.start(), m.end()) for m in CUT.finditer(text[:6000])]
        runs, run = [], []
        for i, x in enumerate(said):
            dot = x[0] == "."
            if x[0] == "-" and 0 < i < len(said) - 1 and said[i - 1][2] == x[1] and said[i + 1][1] == x[2]:
                continue                        # "slime-boss"
            if not dot and not x[0][0].isalnum():
                run = []                        # no name goes on behind a comma
                continue
            run.append((x, "dot" if dot else x[0]))
            runs += [run[-n:] for n in range(1, min(WIDE + dot, len(run)) + 1) if not dot and run[-n][1] != "dot"]
        kinds = (("name", now.names), ("file", self.files), ("branch", self.twigs))
        taken = [False] * (len(text) + 1)

        def told(piece, names, sure):
            a, b = piece[0][0][1], piece[-1][0][2]
            if all(taken[a:b]):
                return                          # a part of a longer name that fits
            for kind, name, fits in names:
                key = (kind, name)
                if key not in found or found[key][0] < fits - .001 or found[key][0] < fits + .001 and found[key][2] - found[key][1] < b - a:
                    found[key] = fits, a, b, text[a:b]
            if sure >= .95:
                taken[a:b] = [True] * (b - a)
        later = []
        for piece in sorted(runs, key=lambda r: -len(r)):
            if time.perf_counter() > until:
                break
            line = " ".join(w for _, w in piece)
            bare = [w for _, w in piece if w != "dot"]
            low = [w.casefold() for w in bare]
            if len(low) > 1 and (low[0] in ("the", "a", "an", "my", "our", "that", "this", "to", "and", "it", "in", "is" * (len(low) > 4)) or low[-1] in ("the", "a", "an", "and", "is", "to", "it", "in", "of", "that")) and not (low[0] == "is" or low[-1] in ("to", "in")):
                continue
            end = ""
            if len(piece) > 2 and piece[-2][1] == "dot" and (end := ENDS.get(low[-1], low[-1])) in ends:
                line = " ".join(w for _, w in piece[:-2])
            else:
                end = ""
            exact = []
            forms = [match.Name([x.lstrip("0") or "0" if x.isdigit() else x for w in line.split() for x in match.cut(w)] or [line.casefold()])]
            if odd.search(line):                # spelled letters, and what the ears make of words that only programmers say
                forms += [q for q, _ in match.spoken(line)[:4]]
            for q in () if len(low) > 1 and all(w in DULL for w in low) else forms:
                for kind, of in kinds:
                    for i in of.flat.get(q.flat, ())[:6]:
                        name = of.names[i]
                        if end and (kind != "file" or not any(rel.endswith("." + end) for rel in self.stems[name])):
                            continue
                        if len(low) == 1 and re.fullmatch(_ANY, low[0]):
                            continue
                        if len(low) == 1 and not end and len(match.cut(name)) < 2 and not self.cued(text, piece):
                            continue
                        exact.append((kind, name, match.close(q, of.forms[i])))
            if exact:
                told(piece, exact, .97)
            elif len(low) in (2, 3, 4) and not all(w in DULL or w.isdigit() for w in low):
                later.append((piece, line))
            elif len(low) == 1 and not end and (len(low[0]) > 8 and low[0] not in words.COMMON or any(c.isupper() for c in bare[0][1:])):
                later.append((piece, line))
        for piece, line in later:               # what the ears wrote a little differently
            if time.perf_counter() > until:
                break
            if any(taken[piece[0][0][1]:piece[-1][0][2]]):
                continue
            whole, number = len(line.replace(" ", "")), bool(re.search(r"\d", line))
            fair = lambda bits: (len(bits) > 1 or len("".join(bits)) > .8 * whole) and (not number or any(x.isdigit() for x in bits)) and not all(x in DULL for x in bits)        # "dash feels" is not FEEL, and "5 seconds" is a time
            near = [(kind, name, fits) for kind, of in kinds for fits, name in of.ask(line)[:3] if fits >= SURE and fair(match.cut(name))]
            if near:
                top = max(f for *_, f in near)
                told(piece, [x for x in near if x[2] > top - .04], top)
        for x in said:                          # "the drawer", when there is one such thing in the project
            low, was = x[0].casefold(), text[:x[1]].casefold().split()[-1:]
            if len(low) > 4 and low not in PLAIN and was not in (["this"], ["that"], ["these"]) and low not in words.COMMON and not any(taken[x[1]:x[2]]) and len(some := self.tails.get(low, ())) == 1:
                found.setdefault(("name", some[0]), (.6, x[1], x[2], x[0]))
        out = []
        for (kind, name), (fits, a, b, was) in found.items():
            if kind == "name":
                spots = sorted(now.places[name], key=lambda p: (bool(TESTY.search(p[0])), p[0].count("/")))
                what, at = spots[0][1], spots[0][0]
            elif kind == "file":
                spots = sorted(self.stems[name], key=lambda rel: (bool(TESTY.search(rel)) and "test" not in was.casefold(), rel.count("/")))
                what, at, name = "file", spots[0], spots[0].rpartition("/")[2]
            else:
                what, at, name = "branch", "", self.trees[name][0]
            out.append((fits, a, was, name, what, at))
        some, out = {}, sorted(out, key=lambda x: (-x[0], bool(TESTY.search(x[5])), x[5].count("/")))
        for x in out:                           # one word can be the name of many things
            some.setdefault(x[1], []).append(x)
        out = sorted((x for xs in some.values() for x in xs[:4] if len(x[3]) < 100 and len(x[5]) < 200 and not STRANGE.search(x[3] + x[5])), key=lambda x: -x[0])[:MOST]
        return [x[2:] for x in sorted(dict(((x[3], x[4]), x) for x in reversed(out)).values(), key=lambda x: x[1])]

    @staticmethod
    def cued(text, piece):
        """Is one single word called a function, a file or a class? "The Parcel class" is a name, and "the parcel" is a parcel."""
        after = re.match(r"\s+(\w+)", text[piece[-1][0][2]:])
        return bool(after and after[1].casefold() in CUES) or piece[0][1][:1].isupper() and piece[0][0][1] > 0 and text[piece[0][0][1] - 2:piece[0][0][1] - 1].isalnum()


ENDS = dict(pie="py", pi="py", python="py", ts="ts", tsx="tsx", js="js", jsx="jsx", css="css", json="json", jason="json", cs="cs", rs="rs", go="go", lua="lua", luau="luau", md="md", yaml="yaml", yml="yml", toml="toml", html="html", sql="sql")
_REPOS, _LOCK = {}, threading.Lock()


def repo(folder):
    """The same project is read once, and after that only what changed in it."""
    key = str(folder)
    with _LOCK:
        got = _REPOS.pop(key, None) or Repo(folder)
        _REPOS[key] = got
        while len(_REPOS) > 3:
            _REPOS.pop(next(iter(_REPOS))).project.stop()
        return got


def clear():
    with _LOCK:
        _REPOS.clear()


# ---- the message -------------------------------------------------------------------
SHAPE = """The user talks to a coding agent by voice. Below is what he said, as speech recognition wrote it down. Write the message that the agent gets: what he means, in his words, as if he had typed it himself with a moment to think.
- Keep everything he wants the agent to know: what is wrong, what he saw and tried, his reasons, limits, numbers, what is not to be touched, what matters most, what he only guesses ("I think", "maybe", "like 0.12" is about 0.12) and what he leaves open. Do not shorten the matter, only the talking.
- Leave out who he is talking to ("tell Claude"), um and like, false starts, and what he said twice.
- Where he corrects himself, only the last version counts, and nothing in the message shows that there was another. "Five, no, three" is three. If he drops an idea ("forget the boss"), leave it out. "Ignore what I said yesterday" is for the agent and stays. An afterthought goes where it belongs, and a limit that holds for everything stands in a last line of its own.
- Add nothing: no extra wish, step, test, reason, politeness or way of doing it that he did not name. Do not solve the problem and do not decide what he left open. A question stays a question.
- Keep his tone: his plain words, short sentences, "I" for him and "you" for the agent. Not the language of a specification. Keep the language that he spoke.
- One matter, or steps of one matter: a few plain sentences, no list, no heading. Only when he gave two or more separate things: one short opening line ("Three things:"), then a numbered list, "1. ", one line each, in his order.
- Names: speech recognition writes names of the project as ordinary words. Under "Names" stands what may be which one. Where he means that thing, write its name exactly as it stands there in `backticks`, a file with its path the first time. Many of them only sound alike: where he just uses ordinary words, leave them. Never make up a name, a file or a path. A name that is not in the list stays as he said it, without backticks.
- The name goes into the sentence, in place of his words for it: "the `useCart` hook". Never a line beside it that says what a name means or where he pointed.
- What he pointed at: put its name where he said "this" or "here", and nothing about the mouse.
- Put right what was plainly misheard, when the sentence leaves no doubt. If you are not sure what he said, keep it as it stands.
Write only the message: plain text, no bold words, no greeting, nothing about these rules.

An example. What he said: "okay so um the login form, no wait, the sign up form, when you hit enter nothing happens, like at all, I think submit form isn't called or something. And please don't touch the css, and oh, the submit button should be green, no, blue."
Names: "sign up form" may be `SignUpForm`, a function in src/forms/SignUpForm.tsx. "submit form" may be `submitForm`, a function in src/forms/SignUpForm.tsx.
The message:
When you hit enter in `SignUpForm` (`src/forms/SignUpForm.tsx`), nothing happens at all. I think `submitForm` isn't called or something. The submit button should also be blue.
Please don't touch the CSS.

Now his words.

"""
CHANGE = """
Change the message only as the user now asks. Keep the rest word for word. "The second one" is the second point of the list; number the points anew."""


def given(said, names=(), points=(), before="", wants=""):
    """What stands under SHAPE. names: from Repo.heard(). points: what his mouse was on, in words."""
    rows = [f'"{was}" may be `{name}`, {f"the {what} {at}" if what == "file" else f"a {what}" + (f" in {at}" if at else "")}' for was, name, what, at in names]
    parts = [("What he said", said), ("Names", "\n".join(rows)), ("What he pointed at", "\n".join(points))]
    if wants:
        parts += [("The message so far", before), ("What he wants changed in it", wants + CHANGE)]
    return "\n\n".join(f"=== {head} ===\n{x}" for head, x in parts if x)


ASIDE = re.compile(r"(?i)\s*(?:(?:a )?(?:notes?|remarks?|mapping)(?: on| about)?(?: the)?(?: names?)?|names|hmm+\b.*|(?:here|this) is the message.*)\s*(?::|$)")       # what a small model says to itself
RUNS = re.compile(r"(?i)\s+(?:(?:should|must|has to|does(?:n['\u2019]t| not)?|can) )?(?:return|throw|give back|run|fire|crash|get called|be called)(?:s|es)?\b|\s+is (?:never |always )?called\b")


def settle(message, names):
    """A name that the model left in ordinary words, where they can hardly be anything else: "the decode access token function", or three words that are together one name."""
    message = "\n".join(x for x in message.split("\n") if not ASIDE.match(x)) or message
    message = re.sub(r"`([\w.-]+\.\w+)`,? \(?(?:in |at )?`?((?:[\w.@-]+/)+\1)\b`?\)?", r"`\2`", message)        # a file and right behind it the same with its path
    for was, name, what, at in names:
        if name in message or count(was) < 2:
            continue
        spot = re.search(rf"(?i)(?<![\w`/.-]){re.escape(was)}(?![\w`/-])", message)
        if spot and (what == "function" and RUNS.match(message, spot.end()) or count(was) > 2 and len(_find("match").cut(name)) > 2 and what != "branch" or (cue := re.match(r"\s+(\w+)", message[spot.end():])) and cue[1].casefold() in CUES - {"page", "table"} and (cue[1].casefold() == "branch") == (what == "branch")):
            message = f"{message[:spot.start()]}`{name}`{message[spot.end():]}"
    return message


NOTS = re.compile(r"(?i)\b(?:don['\u2019]?t|do not|not|never|without|shouldn['\u2019]?t|mustn['\u2019]?t|can['\u2019]?t|no need|leave|except|instead)\b|n['\u2019]t\b")
KEEPS = re.compile(r"(?i)\b(?:don['\u2019]?t|do not|never|without|shouldn['\u2019]?t|must not) (?:\w+ )?(?:touch|change|push|merge|commit|delete|write|make|break|hard ?code|run|kick|remove|deploy|install|add|edit|use)\b")


def lost(said, message, points=()):
    """What he said that is not in the message: numbers that he did not correct, a "don't" when none is left, and the name of the one thing that he pointed at."""
    out, there = [], set(map(str, words.numbers(message)))
    for x in points:
        if (on := re.search(r'mouse was on (?:\w+ )?"([^"]{2,80})"', x)) and " or just as well on " not in x and on[1].casefold() not in message.casefold():
            out.append(f'"this" is "{on[1]}"')
    there |= set(re.findall(r"\d+(?:\.\d+)?", message.replace(",", "")))
    for m in re.finditer(r"(?<![\w.])\d+(?:[.,]\d+)*(?![\w])", said):
        n = m[0].replace(",", "")
        if n in there or TURNS.search(said[m.end():m.end() + 45]) or re.search(r"(?i)\bno\b", said[m.end():m.end() + 25]) or re.search(rf"(?<!\d)0*{re.escape(n)}(?!\d)", message):
            continue
        out.append(m[0])
    if (kept := KEEPS.search(said)) and not NOTS.search(message):
        out.append(said[kept.start():kept.end() + 40].split(".")[0].split(",")[0])
    return out


# ---- changing it by voice ------------------------------------------------------------
_NTH = {w: n for n, pair in enumerate((("first", "one", "1", "1st"), ("second", "two", "2", "2nd"), ("third", "three", "3", "3rd"), ("fourth", "four", "4", "4th"), ("fifth", "five", "5", "5th"), ("sixth", "six", "6", "6th"), ("seventh", "seven", "7", "7th"), ("eighth", "eight", "8", "8th"))) for w in pair} | {"last": -1}
_N = "|".join(sorted(_NTH, key=len, reverse=True))
_THING = r"(?: (?:one|1|point|thing|item|part|line|bullet))?"
_SPOT = rf"(?:the (?P<{{0}}>{_N}){_THING}|(?:number|point|item) (?P<{{0}}2>{_N}))"
_AT = lambda name: _SPOT.replace("{0}", name)
_FRONT = re.compile(r"(?i)^\W*(?:(?:no|nope|wait|okay|ok|um+|uh+|hm+|oh|yeah|yes but|but|and|please|actually|sorry|hey|terp(?: ?pilot)?|(?:can|could) you|just)\b\W*)+(?=\w)")
_DROP = r"(?:drop|remove|delete|skip|take out|leave out|leave off|forget|scratch|lose|kill|cut|cut out|never ?mind|get rid of|without)"
_DROPS = re.compile(rf"(?i){_DROP} {_AT('n')}(?: (?:and|,) {_AT('m')})?(?: (?:again|please|out|for now|completely))*")
_ABOUT = re.compile(rf"(?i){_DROP} (?:the )?(?:one|part|point|pot|bit|thing|line|sentence|stuff) (?:about|with|where|that says) (?:the )?(?P<what>[^,.;]+)")
_ADDS = re.compile(r"(?i)(?:(?:also|and|then|plus)\W+)*(?:(?<=also )(?=(?:don['\u2019]?t|do not|make sure|never|keep|leave|use|run|it|please)\b)|(?<=also, )(?=(?:don['\u2019]?t|do not|make sure|never|keep|leave|use|run|it|please)\b)|(?:say|mention|put in|add)[\s,:]+(?:also )?(?!.*\b(?:to|on|in) (?:my|the) (?:\w+ )?(?:lists?|notes?|calendar|cart|basket|diary|agenda|to-?dos?)\b)(?:that[\s,]+)?|(?:(?:tell|remind) (?:it|him|her|them)|(?<=also )tell (?:claude|codex|omp|hermes))[\s,:]+(?:also )?(?:that[\s,]+)?)(?P<what>.+)", re.S)
_FIRST = re.compile(rf"(?i)(?:(?:put|move|make|do) )?{_AT('n')} (?:first|at the (?:top|start|beginning)|on top|to the (?:top|start|front)|up front)")
_LAST = re.compile(rf"(?i)(?:(?:put|move|make|do) )?{_AT('n')} (?:last|at the (?:end|bottom)|to the (?:end|bottom))")
_SWAP = re.compile(rf"(?i)(?:swap|switch) {_AT('n')} (?:and|with) {_AT('m')}(?: around)?")
_TO = re.compile(r"(?i)(?:change|replace|turn) (?P<was>[^,.;]{1,60}?) (?:to|with|into|by) (?P<new>[^,.;]{1,80})|(?:it(?:'s| is|\u2019s) |i (?:said|meant) |make (?:it|that) )?(?P<new2>[\w.%-]+(?: \w+)?)[, ]+not (?P<was2>[\w.%-]+)")
_AS_SAID = re.compile(r"(?i)(?:(?:just )?(?:send|use|take|give it|pass on|leave) )?(?:it )?(?:(?:just |exactly )?(?:what|as|how|the way) i said(?: it)?|my (?:own |exact )?words(?: as they (?:are|were))?|it word for word)(?: instead| please)*")
_OTHERWISE = re.compile(rf"(?i)(?:make (?:it|that|this|them)|(?:a (?:bit|little) |much |even )?(?:shorter|longer|simpler|friendlier|nicer|clearer|less \w+|more \w+)\b|change |replace |rephrase|reword|rewrite|say it|say (?:instead|rather)|don['\u2019]?t (?:say|mention|tell)|do not (?:say|mention)|"
                        rf"(?:the|number|point) (?:{_N}){_THING} (?:is|should|has|needs|must|only|was|goes|can|isn['\u2019]?t|with)\b|{_DROP} |swap |in (?:english|german|spanish|french|portuguese|italian)\b)")
_ITEM = re.compile(r"^(\d+)[.)]\s+(.*)$")


def _tidy(said):
    said = " ".join(str(said).split()).strip()
    return (_FRONT.sub("", said + " ").strip() or said).rstrip(" .!?,").strip()


def _items(message):
    """The lines, and which of them are points of the list."""
    lines = message.split("\n")
    return lines, [i for i, x in enumerate(lines) if _ITEM.match(x)]


def _numbered(lines):
    n, out = 0, []
    many = sum(bool(_ITEM.match(x)) for x in lines) > 1
    for x in lines:
        if m := _ITEM.match(x):
            n += 1
            x = f"{n}. {m[2]}" if many else m[2]        # one single thing is no list
        out.append(x)
    return "\n".join(out)


def _which(m, name, at):
    """The line of the point that is meant, or None."""
    n = _NTH.get((m[name] or m[name + "2"] or "").casefold())
    return at[n] if n is not None and at and n < len(at) else None


def _sentence(what):
    """What he wants said as well, as a sentence to the agent."""
    what = what.strip(" ,")
    if m := re.match(r"(?i)(?:not to|to not) (.+)", what):
        what = "do not " + m[1]
    elif m := re.match(r"(?i)to (?!the\b|a\b)(.+)", what):
        what = m[1]
    return what[:1].upper() + what[1:] + ("" if what[-1:] in ".!?" else ".") if what else ""


def edit(message, said, raw=""):
    """The message after a change that is plain, or None. raw: what he said at first."""
    said = _tidy(said)
    lines, at = _items(message)
    if raw and _AS_SAID.fullmatch(said):
        return raw
    if m := _DROPS.fullmatch(said):
        gone = [i for name in "nm" if m[name] or m[name + "2"] for i in [_which(m, name, at)]]
        if None in gone:
            return None
        gone = set(gone)
        return _numbered([x for i, x in enumerate(lines) if i not in gone]) if len(gone) < len(at) else None
    if (m := _ABOUT.fullmatch(said)) and at:
        want = {w for w in re.findall(r"\w{3,}", m["what"].casefold()) if w not in words.COMMON}
        plain = lambda x: x.casefold().replace("colour", "color")
        fits = [i for i in at if want and all(plain(w).rstrip("s") in plain(lines[i]) for w in want)]
        return _numbered([x for i, x in enumerate(lines) if i != fits[0]]) if len(fits) == 1 and len(at) > 1 else None
    if m := _FIRST.fullmatch(said) or _LAST.fullmatch(said):
        if (i := _which(m, "n", at)) is None or len(at) < 2:
            return None
        x, spot = lines.pop(i), at[0] if _FIRST.fullmatch(said) else at[-1]
        lines.insert(spot, x)
        return _numbered(lines)
    if m := _SWAP.fullmatch(said):
        i, j = _which(m, "n", at), _which(m, "m", at)
        if i is None or j is None:
            return None
        lines[i], lines[j] = lines[j], lines[i]
        return _numbered(lines)
    if m := _TO.fullmatch(said):
        was, new = (m["was"] or m["was2"]).strip(), (m["new"] or m["new2"]).strip()
        if m["new2"] and count(new) > 1 and not any(str(x).isdigit() for x in words.numbers(new)):
            return None                         # "make that button green, not red": which of these words is the new one, only the model sees
        was = re.sub(r"(?i)^the (?=\S)", "", was)
        for a in dict.fromkeys(x for x in (was, " ".join(map(str, words.numbers(was)))) if x) if was.casefold() not in ("it", "that", "this", "them") and not re.fullmatch(rf"(?i)(?:the )?(?:{_N}){_THING}", was) else ():
            if len(hits := list(re.finditer(rf"(?i)(?<![\w.]){re.escape(a)}(?![\w])", message))) == 1:
                into = words.numbers(new)
                if a.isdigit() and len(into) == 1 and count(new) < 3:
                    new = str(into[0])
                elif (a != was or re.search(r"\b\d+\b", a)) and any(str(x).isdigit() for x in into) and new == new.lower() and not re.search(r"[^\w\s]", new):
                    new = " ".join(map(str, into))
                return message[:hits[0].start()] + new + message[hits[0].end():]
        return None
    if (m := _ADDS.fullmatch(said)) and count(m["what"]) > 1 and not TURNS.search(m["what"]):
        what = m["what"]
        if re.match(r"(?i)(?:(?:also|and|then|plus)\W+)*add (?!that\b)", said):
            what = "add " + re.sub(r"(?i)^add ", "", what)      # "add a test for it" is for the agent to do
        return message.rstrip() + "\n" + _sentence(what)
    return None


_AFTER = re.compile(rf"(?i)(?:make (?:it|that|this|the message) )?(?:a (?:bit|little) |much |even |way )?(?:shorter|longer|simpler|friendlier|nicer|clearer|politer|(?:less|more) (?:formal|casual|polite|bossy|rude|harsh|wordy|technical|friendly|detailed|precise))(?: please)?|(?:rephrase|reword|rewrite)\b.*|(?:the|number|point) (?:{_N}){_THING} (?:is|should|has|needs|must|only|was|goes|can|isn['\u2019]?t|with)\b.*")


def edits(message, said, gone=False):
    """Is this about the message he is looking at? Only what can hardly be anything else. gone: he has just put it away.
    Then "make it louder" and "say hi to Lena" are no longer about it, and only what names a part of it or its tone is."""
    text = _tidy(said)
    if gone:
        return bool(0 < count(text) < 60 and (_AFTER.fullmatch(text) or edit(message, said, "x") is not None and (not _ADDS.fullmatch(text) or re.match(r"(?i)\W*(?:(?:oh|and|no|please)\W+)*(?:also|tell (?:it|claude|codex|omp|hermes))\b", str(said)))))
    return bool(0 < count(text) < 60 and (edit(message, said, "x") is not None or _OTHERWISE.match(text) or _ADDS.fullmatch(text)))
