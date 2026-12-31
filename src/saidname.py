"""Names said aloud: which one of those that are there he means, and how it is written there.

"Rename cust I D to customer I D" is about cust_id, because that stands in the file in front of him, and "delete the function flesh queue" about flushQueue. The ears know neither.
likely.py puts right a name that is on the screen and that the speech model was unsure of. This is about names that are put together from words (cart_total, loot_table.json), about
those that cannot be seen (all of the open file, the endings that Windows hides), and about how they are written.

A name is looked for only where he speaks of something that has to be there: "open ...", "rename ... to", "the function ...". What he makes up himself, "a file called ...", "rename it to ...",
stays as it was heard. What does not sound like exactly one of them stays as well: a wrong name is worse than a misspelled one. Two that fit alike are told to him, see Settled.
Nothing leaves this PC here: only the names he said himself get another spelling.
"""
import functools
import itertools
import os
import re
from pathlib import Path

import likely
import words

MOST = 1500             # names of one place
LONGEST = 7             # words that a name can be said with
# How far from it a name may sound: where it has to be there, after "open" with all of the folder known, where it may be something else, and with an underscore in it but nothing that says what it is
MUST, NEARLY, MAY, MARKED = .34, .27, .2, .12
PART = .55              # the same for one word of a name that has to be there
APART = .09             # so much farther away the second one has to be
SIGNS = {"underscore": "_", "underscores": "_", "dash": "-", "hyphen": "-", "dot": ".", "slash": "/"}
DIGITS = dict(zip("zero one two three four five six seven eight nine ten eleven twelve".split(), "0 1 2 3 4 5 6 7 8 9 10 11 12".split()))
ENDINGS = set("""txt md rst csv tsv json yaml yml toml ini cfg xml html htm css scss js mjs ts tsx jsx vue py gd tscn tres cs lua luau rb go rs java kt swift c h cpp hpp php sql sh ps1 bat r tex log lock
docx doc odt rtf pdf xlsx xls ods pptx ppt odp png jpg jpeg gif webp svg bmp wav mp3 ogg flac m4a mp4 mkv mov avi webm srt vtt blend glb gltf fbx obj psd xcf kra zip webmanifest godot kdenlive""".split())
HEARD_AS = {"jason": "json", "jay son": "json", "pie": "py", "pi": "py", "text": "txt", "tomal": "toml", "yamal": "yaml", "mark down": "md", "see sv": "csv", "jazz": "js"}      # an ending behind "dot"

THING = "function|method|procedure|field|column|variable|constant|class|struct|signal|parameter|argument|property|key|enum|type|module|script|file|folder|directory|document|table|sheet|spreadsheet|scene|project|branch|chat|channel|client|customer|contact"
SMALL = r"(?:the|my|our|his|her|that|this|every|all|both)"
# What stands in front of a name that is there already
THERE = re.compile(rf"(?:^|\b)(?P<verb>open(?: up)?|close|rename|delete|remove|drop|copy|duplicate|move|explain|show(?: me)?|go(?: back)? to|jump to|take me to|scroll to|find(?: out)?(?: where)?|change|set|make|call|ring|message|text|e-?mail|tell|ask|write(?: to)?|reply to|answer|chats? with|"
                   rf"play|run|edit|read|check|look (?:at|in|into)|fix|update|(?:above|below|before|after|under|into|inside|in|from|of|to|with|for|and|or)|(?:what|where|how|why)(?: does| is| are|'s|\u2019s)|does|is|send|replace|use[sd]?|i want)(?: {SMALL})?(?: (?P<kind>{THING}))? $", re.I)
KIND_FIRST = re.compile(rf"\b(?:{THING}) $", re.I)
KIND_NEXT = re.compile(rf"^ (?P<kind>{THING})\b", re.I)
# ... and in front of one that he gives. "Rename x to", "a file called", "save it as"
NEW = re.compile(r"\b(?:called|named|titled|labell?ed)(?: it)? (?:(?!and |then )\w+ ){0,4}$|\brename\b[^.;?!]*\bto (?:(?!and |then )[\w-]+ ){0,4}$|\b(?:renam\w*|chang\w*|turn\w*|convert\w*|set)\b[^.;?!]*\b(?:to|into)(?: be)?(?: the| a| an)? $|\b(?:save|store|export|write|keep|copy)\b[^.;?!]*\b(?:as|to)(?: a| the)?(?: new)?(?: file)? $|\b(?:call|name) (?:it|this|that|them|the \w+) $|"
                 r"\b(?:add|create|make|write|start|give me)\b[^.;?!]*\b(?:a|an|another|new)\b(?![^.;?!]*\b(?:above|below|before|after|to|in|into|for|of|inside|under) $)[^.;?!]*$|\bnew (?:\w+ ){0,2}$|\bsay(?:s|ing)? $|\bwith (?:the )?(?:message|text|words)\b[^.;?!]*$|\bmessage,? $|\bsearch(?: the \w+)? for $|\bgoogle $", re.I)
FOLDERS = re.compile(r"\b(?:move|copy|put|drag|save|send|export)\b[^.;?!]*\b(?:to|into|in)(?: (?:the|my))?(?: folder| directory)? $", re.I)      # "move it into quotes": that folder is there
PEOPLE = re.compile(r"\b(?:message|text|call|ring|e-?mail|tell|ask|write to|reply to|answer|chats? with|send(?: \w+){0,4}(?: to)?|to|with)(?: the)?(?: (?:chat|client|customer|contact))? $", re.I)
OPENING = re.compile(r"\b(?:open(?: up)?|go to|show(?: me)?|close)(?: the)?(?: (?:chat|client|customer|contact)(?: (?:with|of))?)? $", re.I)
# Not names, whatever they sound like
PLAIN = set("""it that this them those these him her me us you something anything everything nothing one ones thing things file files folder folders document documents page pages tab tabs window windows app apps program browser
terminal settings setting desktop downloads documents pictures music videos calendar calculator editor game project scene code tests test line lines word words text name names function functions class classes field fields
row rows column columns table sheet sound volume microphone camera screen screenshot weather timer alarm trash error errors logs log list everything here there again now back next previous last first new old other others
end start top bottom left right middle side bit bigger smaller notes note chat chats message messages mail email inbox link links button menu video song photo picture image serial monitor work job change changes sure""".split())
KEYWORDS = set("""def class return import from as if elif else for while in not and or is none true false self this let const var function export default new async await try except finally catch throw raise pass break continue with
yield lambda global nonlocal static void int float double char bool string str long short unsigned struct enum define include public private protected final extends extend signal func local end then do nil null undefined switch case
print println printf console log len range open list dict set tuple type object super init main sum map filter reduce math json csv os sys re time""".split())
DEFINED = re.compile(r"(?m)(?:\b(?:def|class|function|func|fn|struct|enum|interface|type|const|let|var|signal|local function|local|static \w+|void|int|float|double|long|bool|char)\s+\**([A-Za-z_]\w*)|#define\s+(\w+)|^\s*\.([\w-]+)|--([\w-]+)\s*:|"
                     r"(?:self|this)\.(\w+)|\b\w+[.:](\w+)\s*(?:=|\()|[\"']([A-Za-z_][\w-]*)[\"']\s*[:\]]|^\s*(?:export\s+)?([A-Za-z_]\w*)\s*(?::[^=\n]*)?=|[{,(]\s*([A-Za-z_]\w*)\s*[:=,)])")
QUOTED = re.compile(r"\"[^\"\n]*\"|'[^'\n]*'")
CODE = set("js mjs ts tsx jsx vue py gd cs lua luau rb go rs java kt swift c h cpp hpp php sql css scss sh ps1 bat r json toml yaml yml ini cfg html htm xml tscn tres".split())


def bits(text):
    """A name in its parts, without the signs, as somebody says it: cartTotal, cart_total and "cart total" are one."""
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Za-z])(?=\d)|(?<=\d)(?=[A-Za-z])", " ", text).replace("&", " and ")
    out, letters = [], ""
    for w in [*re.findall(r"[^\W_]+(?:['\u2019](?=s?\b)\w*)?", text), ""]:
        if len(w) == 1 and w.isalpha():         # "I D" and "I.D." are id
            letters += w
            continue
        if letters:
            out.append("queue" if letters in ("Q", "q") else letters.casefold())
            letters = ""
        if w:
            out.append(DIGITS.get(w.casefold(), re.sub(r"['\u2019]s?$", "s" if w[-1:] == "s" else "", w.casefold())))
    return out


class Name:
    """One name that is there. text: as it is written. kind: code, file, folder or person. sure: is it a name of its own and in front of him, and not only a word in the file or a file somewhere in his folders?"""
    __slots__ = ("text", "kind", "sure", "stem", "end", "bits", "flat")

    def __init__(self, text, kind, sure=True):
        self.text, self.kind, self.sure = text, kind, sure
        stem, dot, end = text.rpartition(".") if kind in ("file", "folder") else ("", "", "")
        self.stem, self.end = (stem, end) if stem and end.casefold() in ENDINGS else (text, "")
        self.bits = bits(self.stem)
        self.flat = "".join(self.bits)


def in_file(text, end=""):
    """The names in a file of code or in the heading of a table, those that are made there first."""
    if end in ("csv", "tsv"):
        return [Name(x.strip().strip('"'), "code") for x in re.split(r"[,;\t]", text.partition("\n")[0]) if re.search(r"[^\W\d_]{2}", x)][:200]
    if end not in CODE:
        return [Name(x, "code", False) for x in dict.fromkeys(re.findall(r"\b[A-Za-z]\w*_\w+\b|\b[a-z]+[A-Z]\w+\b", text))][:MOST]
    made = dict.fromkeys(x for m in DEFINED.finditer(text) for x in m.groups() if x)
    rest = dict.fromkeys(re.findall(r"[A-Za-z_][\w]*", QUOTED.sub(" ", re.sub(r"(?m)(?://|#(?!define)|--(?= )).*$", " ", text))))
    fits = lambda x: len(x.strip("_-")) > 1 and x.casefold() not in KEYWORDS and not x.startswith("__")
    return ([Name(x, "code") for x in made if fits(x)] + [Name(x, "code", False) for x in rest if x not in made and fits(x)])[:MOST]


def people(labels):
    """The whole name, and each word of it that is a name by itself."""
    out = {}
    for x in labels:
        parts = str(x).split()
        if 0 < len(parts) < 5 and parts[0][:1].isupper():
            out.setdefault(x, Name(x, "person"))
            for y in parts:
                if len(y) > 2 and y[:1].isupper() and y.casefold() not in PLAIN:
                    out.setdefault(y, Name(y, "person", len(parts) < 2 or y == parts[0]))
    return list(out.values())


class Place:
    """What is there. whole: is that surely all of its kind that he can mean?"""

    def __init__(self, names=(), file="", whole=False):
        seen, self.names = set(), []
        for n in names:
            if n.flat and (n.text, n.kind) not in seen and len(self.names) < MOST:
                seen.add((n.text, n.kind))
                self.names.append(n)
        self.file, self.whole = file, whole
        self.flats = {}
        for n in self.names:
            self.flats.setdefault(n.flat, []).append(n)
            if n.end:
                self.flats.setdefault(n.flat + n.end.casefold(), []).append(n)
        self.sounds = likely.Sounds([" ".join(n.bits) for n in self.names])

    def __bool__(self):
        return bool(self.names)


class Settled:
    """text: his words with the names as they are written there. changed: [(what was heard, the name)]. doubts: [(what was heard, the name taken, the other one that fits as well)]."""

    def __init__(self, text):
        self.text, self.changed, self.doubts = text, [], []


LOOSE = set("in from of to with for and or does is use used uses set make send".split()) | {"i want"}       # these stand in front of anything: only a name put together from words is one behind them


def kinds_of(before, after):
    """(which kinds of names fit in this gap of his sentence, does it have to be there?), or nothing: it is a new name, or no name at all. None as the second: it may be any word."""
    if FOLDERS.search(before) and not re.search(r"(?i)\brename\b|\bas $", before):
        return ("folder",), False
    if NEW.search(before):
        return None
    if m := KIND_NEXT.match(after):
        if not re.search(r"(?i)\b(?:the|my|our|that|this|open|rename|delete|remove|explain|in|of) $", before):
            m = None
    kind = m["kind"].casefold() if m else ""
    here = THERE.search(before)
    if not kind and here:
        kind = (here["kind"] or "").casefold()
    if not (here or kind and (m or KIND_FIRST.search(before))):
        return None
    if kind in ("folder", "directory", "project"):
        return ("folder",), kind == "folder"
    if kind in ("file", "document", "sheet", "spreadsheet", "scene", "script"):
        return ("file",), True
    if kind in ("chat", "channel", "client", "customer", "contact"):
        return ("person",), True
    if kind:
        return ("code",), True
    verb = here["verb"].casefold()
    if verb in ("rename", "delete", "remove", "duplicate", "copy", "move", "find where", "explain", "drop"):
        return ("code", "file", "folder"), True
    if PEOPLE.search(before):
        return ("person", "code", "file"), False
    if verb in LOOSE:
        return ("code", "file"), None
    if OPENING.search(before) or verb in ("play", "run", "edit", "read", "check", "look at", "look in", "look into"):
        return ("file", "folder", "person", "code"), False
    return ("code", "file"), False


def settle(text, place, judge=None):
    """The names in one sentence of his. judge: the speech model that has just heard it, see likely.Judge."""
    out = Settled(text)
    if not place or not text or likely.short(text):
        return out
    at, turns = 0, 0
    while turns < 6:                            # one name after the other, from the left
        turns += 1
        hit = best_run(out.text, place, judge, at)
        if not hit:
            break
        i, j, name, new, other = hit
        heard = out.text[i:j]
        if new != heard:
            out.changed.append((heard, new))
            out.text = out.text[:i] + new + out.text[j:]
        if other and other.text != name.text:
            out.doubts.append((heard, name.text, other.text))
        at = i + len(new)
    return out


def ending(run):
    """(the words without the ending, the ending) of "loot table dot jason"."""
    if m := re.search(r"(?i)^(.*\S)(?: dot |\. ?)([a-z0-9]+(?:[ .][a-z0-9]{1,3}){0,3})$", run):
        said = " ".join(m[2].casefold().replace(".", " ").split())
        end = HEARD_AS.get(said) or "".join(DIGITS.get(w, w) for w in said.split())
        if end in ENDINGS:
            return m[1], end
    return run, ""


def best_run(text, place, judge, at):
    """The first name in it from there on: (from, to, the name, how to write it, another one that fits as well)."""
    spans = [(m.start(), m.end()) for m in re.finditer(r"\S+", text)]
    trim = [(a + len(re.match(r"[\"'(\u201c\u2018]*", text[a:b])[0]), a + len(re.sub(r"(?:'s|\u2019s)?[\"')\u201d\u2019,;:.?!]*$", "", text[a:b]))) for a, b in spans]
    stops = [bool(re.search(r"[,;:.?!]$", text[a:b])) for a, b in spans]
    for k in range(len(spans)):
        if trim[k][0] < at or trim[k][1] <= trim[k][0]:
            continue
        tries, before = [], re.sub(r"[,]", "", " ".join(text[:trim[k][0]].split()) + " ") if k else ""
        for n in range(k, min(len(spans), k + LONGEST)):
            i, j = trim[k][0], trim[n][1]
            if n + 1 < len(spans) and re.search(r"(?:^|\W)[A-Za-z]\.[A-Za-z]$", text[i:j]) and text[j:j + 1] == ".":
                j += 1                          # "cust I.D. to": that full stop belongs to the letters
            run = text[i:j]
            last = run.rsplit(" ", 1)[-1].casefold()
            if last not in SIGNS and run.split()[0].casefold() not in SIGNS:
                if hit := fits(run, before, text[j:], place):
                    tries.append((hit[0], -(n - k), i, j, *hit))
            if stops[n] and not (n + 1 < len(spans) and text[trim[n + 1][0]:trim[n + 1][1]].casefold() in SIGNS):
                break
        for _, _, i, j, far, name, other, limit in sorted(tries, key=lambda t: t[:2]):
            run = text[i:j]
            new = written(run, name)
            if far > (.08 if len(name.bits) > 1 else .02 if limit == MUST else 0) and judge and not sounds_right(judge, text, i, j, run, name, limit):
                continue
            return i, j, name, new, other
    return None


THINGS = re.compile(THING)


def figures(bits):
    """2023 is never nearly 2024, and "take 1" no "take 2"."""
    return [b for b in bits if b.isdigit()]


@functools.lru_cache(2048)
def part(heard, there):
    return float(likely.Sounds([there]).near(likely.sound(heard))[0])


def fits(run, before, after, place):
    """The name that this run of words can only mean: (how far it sounds, the name, another one that fits as well, how far it may be)."""
    stem, end = ending(run)
    said = [b for b in bits(re.sub(r"(?i)\b(?:" + "|".join(SIGNS) + r")\b", " ", stem)) if b]
    flat = "".join(said)
    if len(flat) < 2 or re.search(r"(?i)\bslash\b|/", stem):       # "build slash config dot json" is a file in a folder, and not build-config
        return None
    marked = bool(re.search(r"(?i)\w[ _](?:underscore|dash|hyphen) \w|\w_\w", stem) or end)
    slot = kinds_of(before, after)
    new = slot is None and NEW.search(before)
    exact = [n for n in place.flats.get(flat + end, ()) if not end or n.end.casefold() == end or not n.end]
    if exact:
        if new or slot is None and not marked:
            return None
        if len(said) == 1 and (flat in PLAIN and not (slot and slot[1]) or slot and slot[1] is None and not marked):
            return None
        same = [n for n in exact if slot is None or n.kind in slot[0]]
        if not same or len(said) == 1 and not marked and same[0].kind != "code" and not any(n.sure for n in same):
            return None
        names = sorted(same, key=lambda n: (slot[0].index(n.kind) if slot else 0, not n.sure))
        other = next((n for n in names[1:] if n.text != names[0].text and n.kind == names[0].kind and n.sure), None)
        return 0.0 if names[0].sure or len(said) > 1 else .15, names[0], other, 0
    if new or any(slot is None or n.kind in slot[0] for n in place.flats.get(flat, ())) or all(b in PLAIN or b in words.SMALL or b in likely.FIXED for b in said):
        return None
    small = said[0] in words.SMALL or said[-1] in words.SMALL
    limit = MARKED if slot is None else MUST if slot[1] and place.whole else NEARLY if place.whole and slot[1] is not None and (end or "folder" in slot[0]) else MAY
    if (slot is None or slot[1] is None) and not marked and len(said) < 2:
        return None
    if slot is None and not marked:
        return None
    far, rows = place.sounds.near(likely.sound(" ".join(said))), []
    for n, d in zip(place.names, far):
        if slot and n.kind not in slot[0] or end and n.end.casefold() != end or len(n.flat) < 3 or figures(n.bits) != figures(said):
            continue
        rows.append((float(d) + (0 if n.sure else .08), n))
    rows.sort(key=lambda r: r[0])
    if not rows or rows[0][0] > limit:
        return None
    first, name = rows[0]
    if small and (first > .08 or len(name.bits) < 2) or any(THINGS.fullmatch(said[k]) and name.bits[k] != said[k] for k in (0, -1)):
        return None                             # "the file tax 2024" is about tax 2024
    if len(said) == len(name.bits) > 1 and any(a != b and part(a, b) > (PART if slot and slot[1] else MUST) for a, b in zip(said, name.bits)):
        return None                             # "price tools" is not price_rules, however much of it is the same
    other = next((n for d, n in rows[1:] if n.flat != name.flat and d < first + APART), None)
    if not (name.sure or name.kind == "code" or end) and len(name.bits) < 2:
        return None                             # one everyday word, and nothing of that name is in front of him
    if other and not (name.sure and other.sure):
        if not name.sure:
            return None                         # two that lie somewhere on this PC: whoever looks for it finds out
        other = None
    return max(first, .001), name, other, limit


def written(run, name):
    """How it is written there. The ending only if he said one."""
    return name.text if ending(run)[1] or not name.end else name.stem


def sounds_right(judge, text, i, j, run, name, limit):
    """Does the speech model find that the sound fits this name about as well as what it wrote down? It has never seen the name written like that, so it is asked with its parts as words."""
    try:
        said = " ".join(name.bits)
        if m := re.search(r"(?i)\s(?:dot\s+|\.)\S.*$|\.\w+$", run):
            said += m[0]
        heard = [w for w in bits(ending(run)[0]) if w not in SIGNS and w not in name.bits]
        room = (ROOM if len(name.bits) > 1 or limit == MUST else WORD_ROOM) + (PIECE * judge.pieces(said) if any(judge.rare(w) == 2 for w in heard) else 0)         # "Havercam" is no word either, so that Haverkamp costs the model more says nothing
        old = judge.weigh(text.split())[0]
        return judge.weigh((text[:i] + said + text[j:]).split())[0] > old - room
    except Exception:                           # another kind of model, which cannot say
        return limit < MUST


ROOM, WORD_ROOM, PIECE = 9.0, 5.0, 2.0          # as a logarithm: how much less likely than what was written down a name may be, one everyday word for another, and so much more for each piece of one that the model never learned


# ---- what is there ---------------------------------------------------------
READS = 400_000         # letters of an open file that are looked through
TITLED = re.compile(r"^[\s*\u25cf\u2022]*(?P<path>(?:[A-Za-z]:[\\/])?[^:*?\"<>|\n]*?\.(?P<end>\w{1,11}))[\s*\u25cf\u2022]*(?=$| [-\u2013\u2014|(\[])")
NAMED = re.compile(r"(?<![\w/\\.-])[\w-]+\.(?:" + "|".join(sorted(ENDINGS, key=len, reverse=True)) + r")\b(?!\.\w)|\b[A-Za-z]\w*_\w+\b|\b[a-z]+[A-Z]\w+\b")


def listed(folder, hides, most=600):
    """The files and folders in a folder of this PC."""
    out = []
    with os.scandir(folder) as there:
        for x, _ in zip(there, range(5000)):
            if not x.name.startswith(".") and not hides(x.name):
                out.append(Name(x.name, "folder" if x.is_dir(follow_symlinks=False) else "file"))
    return out[:most]


def opened(title, index):
    """The path of the file that a window title speaks of: "models.py - shop - Visual Studio Code". Only if it is one for certain: a project has many files called helpers.py. index: {folder: [(name, ...)]}."""
    m = TITLED.match(title or "")
    if not m or m["end"].casefold() not in ENDINGS:
        return ""
    path = m["path"].strip()
    if os.path.isabs(path):
        return path if not path.startswith(("\\\\", "//")) else ""
    name, beside = path.casefold(), {x.casefold() for x in re.split(r" [-\u2013\u2014|] ", title[m.end():].strip(" -|\u2013\u2014")) if x}
    found = [d for d, rows in index.items() if any(r[0].casefold() == name for r in rows)]
    near = [d for d in found if beside & set(re.split(r"[\\/]", d.casefold()))]
    one = near if len(near) == 1 else found if len(found) == 1 else []
    return os.path.join(one[0], path) if one else ""


def around(front, index, recent=(), hides=None):
    """What he can mean without having to say where it is: the names in the file that is open in front and what lies beside it, or in the folder in front, the files that other windows show, and those that were just spoken of.
    Only for himself: nothing of it leaves this PC, and what holds keys or passwords is not opened."""
    import carry
    import native
    import playtest
    hides = hides or (lambda name: False)
    rows = native.titles()
    title, pid = next(((t, p) for h, p, t in rows if h == front), ("", 0))
    names, file, whole = [], "", False
    if native.kind(front) in ("CabinetWClass", "ExploreWClass"):
        path = carry.shows(front, "")[0]
        if path and os.path.isdir(path) and not path.startswith("\\\\"):
            names, whole = listed(path, hides), True
    elif (path := opened(title, index)) and not playtest.SECRET.search(path) and not hides(os.path.basename(path)):
        file = path
        try:
            if os.path.getsize(path) <= READS:
                text = Path(path).read_text("utf-8-sig")
                names, whole = in_file(text, path.rpartition(".")[2].casefold()), True
            names += listed(os.path.dirname(path), hides, 200)
        except (OSError, UnicodeError, ValueError):
            pass
    for t in [t for h, _, t in rows if h != front and not hides(t)][:30]:
        if (m := TITLED.match(t)) and m["end"].casefold() in ENDINGS:
            names.append(Name(re.split(r"[\\/]", m["path"].strip())[-1], "file"))
    if not whole:                               # nothing of his is in front: then it is one of the files in his folders, and has to sound just like it
        near = (r for _, rows in sorted(index.items(), key=lambda d: d[0].count(os.sep)) for r in rows[:300] if not hides(r[0]))
        names += [Name(r[0], "folder" if r[1] == "folder" else "file", False) for r in itertools.islice(near, MOST)]
    for t in recent:
        names += [Name(x, "file" if "." in x else "code") for x in NAMED.findall(str(t)[:2000])]
    return Place(names, file, whole)


# ---- a longer job: the names come with what its steps read ------------------
WORD = re.compile(r"\b[A-Z][^\W\d_]{3,}\b")


def hints(goal, came, told):
    """What he may have meant with words that stand nowhere in what was read, though something there sounds just like them: "Kust underscore id" and cust_id, "brand" and Brandt.
    came: what the steps brought back. told: the pairs that were said before. Lines for the brain, which decides: it is no more than how it sounds."""
    text = "\n".join(map(str, came))[-120_000:]
    if not text or not goal:
        return ""
    names = [Name(x, "file" if "." in x else "code") for x in dict.fromkeys(NAMED.findall(text))] + [Name(x, "person") for x in dict.fromkeys(WORD.findall(text))]
    place, known, out = Place(names), {b for w in re.findall(r"\S+", text) for b in bits(w)}, []
    if not place:
        return ""
    said, k = goal.split(), 0
    while k < len(said):
        best = None
        for n in range(k + 1, min(len(said), k + LONGEST) + 1):
            run = re.sub(r"^\W+|\W+$", "", " ".join(said[k:n]))
            stem, end = ending(run)
            parts = bits(re.sub(r"(?i)\b(?:" + "|".join(SIGNS) + r")\b", " ", stem))
            flat, marked = "".join(parts), bool(re.search(r"(?i)\w (?:underscore|dash|hyphen) \w", stem) or end)
            if run and said[n - 1].casefold() not in SIGNS and said[k].casefold() not in SIGNS and len(flat) > 3 and flat not in place.flats and parts[0] not in words.SMALL and parts[-1] not in words.SMALL and not all(b in known or b in PLAIN for b in parts) and (n - k == 1 or marked):
                heard = likely.sound(" ".join(parts))
                far = place.sounds.near(heard)
                for at in far.argsort()[:3]:
                    name = place.names[at]
                    if len(heard) > 3 and far[at] <= (.2 if marked or name.kind == "person" else .12) and not (end and name.end.casefold() != end) and likely.root(name.flat) != likely.root(flat) and (best is None or far[at] < best[0]):
                        best = float(far[at]), run, name.text, n
            if re.search(r"[.!?,;:]$", said[n - 1]):
                break
        if best and best[1:3] not in told:
            told.add(best[1:3])
            out.append(f'"{best[1]}" sounds like {best[2]}')
        k = best[3] if best else k + 1
    return ("He said this aloud, and these words of his may have been heard wrong: " + "; ".join(out[:6]) + ". If that is what he meant, take the name as it is there, also where you wrote the other one already.") if out else ""
