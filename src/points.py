"""A new point of a list is a line of its own with the list's own mark. That its words are there somewhere proves nothing: they can stand in the point before it.

  wanted()   did he ask for a point of a list, and for one at its end?
  sign()     the mark a line begins with where a list is made of letters: "- ", "3. ", "- [ ] "
  signed()   new lines with the marks that go on from a line
  amiss()    why a text with a list has no new point after a change, or nothing
  added()    what to write behind a text whose last line is a point, so that it becomes the next one

Lists that a program draws by itself are in office.py (Writer, Word) and page.py (editors in a browser).
"""
from lazy import re

SIGN = re.compile(r"([ \t]*)([-*+\u2022\u25e6\u25aa\u2013]|(?P<n>\d{1,3})[.)])(?P<tick> \[[ xX]\])?[ \t]+(?=\S)")
LIST = r"(?:[\w'-]+ ){0,4}?(?:check ?|to-?do ?)?(?:lists?|bullets|bullet points|points)"
WANTED = re.compile(rf"(?i)\b(?:to|in|into|on|onto|of|under) (?:the |this |that |our )?{LIST}\b|\b(?:add|put|append|insert|write|needs?|give me)\b[^.?!]{{0,60}}?\b(?:bullet|point(?! (?:it|them|him|her|this|that|at|to)\b)|(?:list )?item|step(?! (?:by|through|into|over)\b)|task|entry)\b")
ADDS = re.compile(r"(?i)\b(?:add|put|append|insert|include|write|needs?|another|one more|give me)\b(?!.*\binstead\b)")
# A question how it is done, or a list of people that something goes to.
OTHER = re.compile(r"(?i)^\W*(?:(?:please |can you |could you )?(?:show|tell|teach|explain)(?: to)? me )?how\b|\b(?:forward|send|e?mail|share|invite)\b.*\blist\b")
# Inside a point that is there, or something that is no point.
INSIDE = re.compile(r"(?i)\b(?:to|in|into|of|on) (?:the |that |this )?(?:(?:very )?(?:first|second|third|fourth|fifth|last|other|\w+th) )?(?:bullet |list )?(?:point|bullet|item)\b"
                    r"|\b(?:paragraph|sentence|heading|headline|subtitle|table|comment|picture|page break|column|row)s?\b")
# About the points that are there, a place outside the list, or something that a list gets and that is no point.
KIND = r"(?:bullets?|points?|items?|tasks?|steps?|entr(?:y|ies))"
ABOUT = re.compile(rf"(?i)\b(?:each|every|all)\b(?: (?:of|the|these|those|our))* (?:[\w'-]+ )?(?:{KIND}|lines?|one|them|lists?)\b|\b(?:to|after|before|of|behind) each\b|(?<!\bas )\b(?:the|this|that|these|those|both) (?:[\w'-]+ ){{0,2}}{KIND}\b(?! list)|\b(?:under|underneath|below|beneath|after|behind|beside|next to|before|above|over|in front of|around) (?:the |this |that |our )?(?:[\w'-]+ ){{0,3}}lists?\b"
                   r"|\b(?:alphabetical\w*|in (?:[\w-]+ )?order|the order|sort|renumber|separate list|(?:new|second|another|different) lists?)\b"
                   r"|\b(?:add|put|append|insert|include|write|give|needs?)\b(?: (?:it|them|the list|this list|that list))?(?: (?:an?|the|some|one|more|another|short|small|little|brief|new|nice|bold|blank|empty|horizontal|red|green|blue|closing|quick|of|line))* "
                   r"(?:titles?|names?|captions?|headers?|headings?|intro\w*|conclusion|summary|total|sum|explanations?|descriptions?|prices?|costs?|amounts?|quantit(?:y|ies)|numbers?|numbering|letters|check ?box(?:es)?|tick ?box(?:es)?|ticks?|check ?marks?|emojis?|smileys?|icons?|symbols?|stars?|dash(?:es)?|commas?|periods?|full stops?|colons?|"
                   r"lines?|spac(?:e|es|ing)|indent\w*|borders?|colou?rs?|frame|divider|separator|dates?|due|deadlines?|times?|links?|notes?|labels?|tags?|thank|thanks|greeting|signature)\b(?! (?:the|my|our|his|her|their)\b)")
HIS = re.compile(r"(?i)\b(?:my (?:[\w'-]+ ){0,3}|(?:shopping|grocery|to-?do|to do|wish) )list\b")            # one that TerpPilot keeps for him, see lists.py
END = re.compile(r"(?i)\b(?:end|bottom|last|finally|final)\b")
BEFORE_END = re.compile(r"(?i)\b(?:before|above) (?:the )?(?:very )?(?:last|final|end|bottom)\b")
EARLIER = re.compile(r"(?i)\b(?:top|start|beginning|as (?:the )?first|before|above|between)\b")
ELSEWHERE = re.compile(r"(?i)\b(?:first|top|start|beginning|before|above|between|after|behind|below|under|underneath|second|third|fourth|fifth|sub-?\w*|nested|indented)\b")


def wanted(goal):
    """Nothing, or where in the list the new point belongs: "end", or "there" when he named another place."""
    goal = goal or ""
    if not WANTED.search(goal) or not ADDS.search(goal) or INSIDE.search(goal) or HIS.search(goal) or OTHER.search(goal) or ABOUT.search(goal):
        return ""
    if BEFORE_END.search(goal):
        return "there"
    return "there" if ELSEWHERE.search(goal) and not END.search(goal) else "end"


SURE = re.compile(r"(?i)\b(?:bullet|point|item|step|task|entry)\b|\b(?:end|bottom) of\b")


def sure(goal):
    """Did he say himself that it is a point, or where in the list it goes? "Add milk to the list" is only likely to be one."""
    return bool(wanted(goal) and SURE.search(goal))


CARD = re.compile(r"(?i)\b(?:add|put|create|make)\b[^.?!:]{0,30}?\b(?:card|ticket|to-?do)\b")


def entry(goal):
    """Does he want something put on a list, on whichever, also one on a page of tasks?"""
    return bool(ADDS.search(goal or "") and (WANTED.search(goal) or HIS.search(goal) or CARD.search(goal)) and not INSIDE.search(goal) and not OTHER.search(goal))


ROW = re.compile(r"(?i)\b(?:add|put|append|insert|write|needs?)\b[^.?!]{0,30}?\b(row|column)\b(?! (?:\d|[a-z]\b|numbers?|heights?|of|colou?rs?|widths?|labels?|headings?|names?|titles?))(?!.*\b(?:each|every|all|totals?|sums?|averages?)\b)")


def row(goal):
    """Does he want a new row or column in a table? "row", "column" or nothing. "Put a total in row 7" is none."""
    m = ROW.search(goal or "")
    return m[1].lower() if m else ""


ORDER = re.compile(r"(?i)\b(?:sort\w*|alphabetical\w*|alphabet|a(?: to |-)z|z(?: to |-)a|re-?order\w*|re-?arrang\w*|reverse\w*|swap\w*|shuffle\w*|chronological\w*|switch|move|(?:in|into|by|the|another|different|right|new) (?:[\w'-]+ )?order|order (?:the|this|these|them|my|by)|(?:first|last)(?= (?:and|then|to)\b)|upside down)\b")


def ordered(goal):
    """Does he want lines that are there in another order?"""
    return bool(ORDER.search(goal or ""))


def moved(old, new):
    """The same lines in another order, or nothing if one is missing, new or there more often. Each place keeps its number or dash; a box that is ticked goes with its words."""
    from collections import Counter
    words = lambda x: " ".join(bare(x).split())
    if Counter(map(words, old)) != Counter(map(words, new)):
        return None
    has = {}
    for x in old:
        has.setdefault(words(x), []).append(x)
    out = []
    for place, x in zip(old, new):
        mine = has[words(x)].pop(0)
        here, own = sign(place), sign(mine)
        if bool(here) != bool(own) or here and here[1] != own[1]:
            return None                         # a point and a line that is none, or a point under a point: that is no matter of the order alone
        out.append(here[1] + here[2] + (own["tick"] or "") + place[here.end("tick") if here["tick"] else here.end(2):here.end()] + mine[own.end():] if here else mine)
    return out


PROSE = {"md", "markdown", "txt", "text"}
CODE = set("""py pyw pyi ipynb js jsx ts tsx mjs cjs vue svelte astro html htm css scss sass less json jsonc json5 toml yaml yml ini cfg conf env properties xml svg csv tsv sql graphql proto rs go java kt kts scala groovy gradle dart swift
    c h cc cpp cxx hpp hh m mm cs fs vb fsx csproj sln lua luau gd gdshader tscn tres shader hlsl glsl wgsl rb php pl r jl ex exs erl hs clj ml nim zig sol sh bash zsh fish ps1 psm1 bat cmd tf hcl nix cmake mk lock diff patch""".split())
FILE = re.compile(r"(?i)(?:(?<=[\w)\]-])|(?<![\w.])(?=\.\w))\.([a-z][a-z0-9]{0,9})\b(?![\w./\\-])|\b(dockerfile|makefile|cmakelists\.txt)\b")
EDITOR = re.compile(r"(?i)^(?:code(?: ?- ?insiders)?|cursor|windsurf|vscodium|codium|antigravity|kiro|trae|zed|sublime_text|devenv|rider64|idea64|pycharm64|webstorm64|clion64|goland64|rustrover64|studio64|robloxstudiobeta)(?:\.exe)?$")


def code(app, title, label="", monaco=False):
    """Is this a file of code? There "- x", "1." and " * x" are no list for him, and an item can be one of an enum. The name of the file decides, and without one the program."""
    for name in (label or "", title or ""):
        for m in FILE.finditer(name):
            if m[2] or m[1].lower() in CODE:
                return True
            if m[1].lower() in PROSE:
                return False
    return monaco or bool(EDITOR.match(app or ""))


def sign(line):
    return SIGN.match(line or "")


def bare(line):
    m = sign(line)
    return line[m.end():] if m else line


def signed(lines, last):
    """These lines as the points behind this one."""
    m = sign(last)
    out, n = [], int(m["n"] or 0)
    for line in lines:
        n += 1
        mark = re.sub(r"\d+", str(n), m[2]) if m["n"] else m[2]
        out.append(m[1] + mark + (" [ ]" if m["tick"] else "") + " " + bare(line).strip())
    return out


def lines(text):
    return [x for x in str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n") if x.strip()]


TITLE = re.compile(r"(?i)\b(?:titles?|captions?|headers?|headings?|intro\w*|heading)\b")
OUTSIDE = re.compile(r"(?i)\b(?:under|underneath|below|beneath|after|behind) (?:the |this |that |our )?(?:[\w'-]+ ){0,3}lists?\b")


def outside(goal):
    """Does he want it behind the list, and not in it?"""
    return bool(OUTSIDE.search(goal or "")) and not SURE.search(goal)


def meant(point, goal):
    """Does he name this point himself? Then he wants something done to it."""
    known = re.findall(r"\w{3,}", bare(point).casefold())
    return bool(known) and set(known) <= set(re.findall(r"\w{3,}", goal.casefold()))


def longer(old, new, goal):
    """Is this the point that was there, with more words in it, though he did not speak of that one?"""
    a, b = (" ".join(bare(x).split()).casefold() for x in (old, new))
    return len(b.split()) > len(a.split()) and a in b and not meant(old, goal)


def amiss(before, now, goal):
    """before, now: the whole text. Why the change is just the one that he did not mean, or nothing. All other lines have to be as they were: whoever changes more of the text knows what he does.
    Only where the list is made of letters: of one that is drawn the text says nothing."""
    old, new = ([x.rstrip() for x in str(t or "").replace("\r\n", "\n").replace("\r", "\n").rstrip().split("\n")] for t in (before, now))
    place = wanted(goal)
    if not place or not any(map(sign, old)):
        return ""
    last = [x for x in old if sign(x)][-1].strip()[:60]
    if len(new) == len(old):
        other = [(a, b) for a, b in zip(old, new) if a != b]
        return f"the new words would not be a point of their own, but only make {other[0][0].strip()[:60]!r} longer" if len(other) == 1 and sign(other[0][0]) and longer(*other[0], goal) else ""
    full = [x for x in new if x]
    at = next((i for i, x in enumerate(full) if i >= len(lines(before)) or x != lines(before)[i].rstrip()), None)
    if at is None or full[:at] + full[at + 1:] != [x.rstrip() for x in lines(before)] or not at:
        return ""                                   # not just one line more, or it stands in front of all
    close = new[new.index(full[at], len(full[:at])) - 1] == full[at - 1]          # no empty line in between
    in_list = lambda i: 0 <= i < len(full) and bool(sign(full[i]) or full[i][:1] in " \t")
    if not sign(full[at]):
        return f"the new words would not be a point of their own. The new line has to begin like the others, as in {last!r}" if close and sign(full[at - 1]) and not in_list(at + 1) and full[at][:1] not in " \t" else ""
    if place == "there" and EARLIER.search(goal) and not any(map(sign, full[at + 1:])):
        return "the new point would stand after the last point. Set the whole text instead, with the new line in the requested position"
    if place == "end" and sure(goal) and not in_list(at - 1) and not in_list(at + 1):
        return f"the new line would not stand in the list, but behind other words. The last point is {last!r}, and the new one belongs right behind it"
    return ""


def added(had, value, goal):
    """What to write behind had. Nothing is changed where he wants no point, or where the text has no list."""
    old = lines(had)
    place = wanted(goal)
    if not place or not lines(value) or not any(map(sign, old)):
        return value
    if place == "there":
        raise ValueError("adding words at the end cannot choose a position in the list. Set the whole text instead, with the new line in the requested position")
    if not sign(old[-1]):
        if not sure(goal):
            return value
        last = [x for x in old if sign(x)][-1].strip()
        raise ValueError(f"the list does not stand at the end of this text, so words added there would be no point of it. Its last point is {last[:60]!r}. Set the whole text instead, with the new line right behind that one")
    end = "\r\n" if "\r\n" in had else "\n"
    return ("" if had.endswith(("\n", "\r")) else end) + end.join(signed(lines(value), old[-1]))
