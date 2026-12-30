"""Values and comments that stand in a Godot script and not in the Inspector: which line he means, and that line as it has to be afterwards.

Only a plain number, a word in quotes, on or off changes here, or a line of comment comes in. What a script does stays as it is: that is work for his coding agent.
Words and text only. engine.py reads and writes the files, and the helper inside Godot looks at each line once more.
"""
import json
import re

import enginewords as say
from pc import Trouble, Unmatched

VALUE = r'-?\d[\d_]*(?:\.\d+)?|true|false|"(?:[^"\\]|\\.)*"'
LINE = re.compile(rf'(?P<head>(?P<marks>(?:@\w+(?:\([^)]*\))?\s+)*)(?:static\s+)?(?P<sort>const|var)\s+(?P<name>\w+)\s*(?::\s*(?P<type>\w+)\s*=|:=|=)\s*)(?:(?P<value>{VALUE})(?P<rest>\s*(?:#.*)?)|(?P<more>\S.*))')
PLACE = re.compile(r"(?:static\s+)?func\s+(?P<func>\w+)|(?:@\w+(?:\([^)]*\))?\s+)*(?:static\s+)?(?:const|var|signal|enum|class)\s+(?P<name>\w+)")
SAME = dict(velocity="speed", jumping="jump", walking="walk", running="run", moving="move", hp="health", life="health", hitpoints="health", dmg="damage", colour="color", cooldown="delay", wait="delay")
FILLER = {"value", "variable", "constant", "setting", "current", "base", "default", "start", "starting", "initial", "max", "maximum", "movement", "move", "amount"}


def outside(text):
    """(number, line) of the lines that begin at the edge and in no text over several lines: what stands inside a function counts only there."""
    shut = ""
    for i, line in enumerate(text.split("\n"), 1):
        if not shut and line[:1].strip() and not line.startswith("#"):
            yield i, line.rstrip("\r")
        for mark in re.findall(r'"""|' + "'''", line):
            shut = "" if shut == mark else shut or mark


def declared(text):
    """Every value with a name of its own: name, line, now (nothing when it is worked out), raw, kind as in Godot, shown (in the Inspector too)."""
    out = []
    for i, line in outside(text):
        if m := LINE.fullmatch(line):
            raw = m["value"]
            now = None if raw is None else json.loads(raw.replace("_", "") if raw[0] != '"' else raw) if raw[0] != '"' or valid(raw) else None
            kind = 1 if isinstance(now, bool) else 4 if isinstance(now, str) else 2 if m["type"] == "int" else 3 if isinstance(now, (int, float)) else 0
            out.append(dict(name=m["name"], line=i, code=line, now=now, raw=raw or m["more"], type=kind, hint=0, about="", own=True, shown="@export" in m["marks"], fixed=m["sort"] == "const", head=m["head"], rest=m["rest"] or ""))
    return out


def valid(raw):
    try:
        return isinstance(json.loads(raw), str)
    except ValueError:                          # an escape that only Godot knows
        return False


def meant(words):
    return {SAME.get(w, w) for w in words}


def named(asked, some, flat, loose=False):
    """The one that he calls so. loose: also "speed" for WALK_SPEED, good enough to read it aloud and not to change it."""
    t = flat(asked).split()
    if not t:
        return None
    ways = [lambda x: x == t, lambda x: meant(x) == meant(t), lambda x: meant(x) - FILLER == meant(t) - FILLER and meant(t) - FILLER]
    if loose:
        ways.append(lambda x: set(t) <= set(x))
    for way in ways:
        hits = [d for d in some if way(flat(d["name"]).split())]
        if len(hits) == 1:
            return hits[0]
        if hits:
            raise Unmatched(f"{' and '.join(d['name'] for d in hits[:3])} both fit. Which one?" if len(hits) == 2 else f"{len(hits)} fit: {', '.join(d['name'] for d in hits[:5])}. Which one?")
    return None


def written(d, to):
    """The line with the new value in it, in the way the old one was written."""
    if d["type"] == 1:
        new = "true" if to else "false"
    elif d["type"] == 4:
        new = json.dumps(str(to), ensure_ascii=False)
    else:
        new = str(to) if isinstance(to, int) else f"{to:.10g}"
        if "e" in new:
            raise Trouble("that number is too large to write into a script")
        if "." in d["raw"] and "." not in new:
            new += ".0"
    return d["head"] + new + d["rest"]


def comment(text, note, above=""):
    """(the line it goes to, the comment). At the top, or above a line, a function or a value."""
    note = " ".join(str(note).split()).lstrip("# ")
    if not note:
        raise Trouble("I need the words of the comment")
    note = "# " + note[:1].upper() + note[1:300]
    if not str(above).strip():
        return 1, note
    lines, t = text.split("\n"), say.named(re.sub(r"(?i)\b(?:the|line|function|func|method|variable|constant)\b", " ", str(above).replace("_", " ")))
    if t.isdigit() or say.number(t):
        n = int(say.number(t))
        if not 0 < n <= len(lines):
            raise Trouble(f"it has only {len(lines)} lines")
        if any("\n".join(lines[:n - 1]).count(mark) % 2 for mark in ('"""', "'''")):
            raise Trouble("that line is in the middle of a text")
        return n, re.match(r"[ \t]*", lines[n - 1])[0] + note
    hits = [i for i, line in outside(text) if (m := PLACE.match(line)) and " ".join(say.named((m["func"] or m["name"]).replace("_", " ")).split()) == t]
    if len(hits) != 1:
        raise Unmatched(f"I find no {above} in that script")
    n = hits[0]
    while n > 1 and re.match(r"@\w+(?:\([^)]*\))?\s*(?:#.*)?$", lines[n - 2]):          # what is written above it belongs to it
        n -= 1
    return n, note
