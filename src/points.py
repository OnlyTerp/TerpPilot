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
WANTED = re.compile(rf"(?i)\b(?:to|in|into|on|onto|of|under) (?:the |this |that |our )?{LIST}\b|\b(?:add|put|append|insert|write|needs?|give me)\b[^.?!]{{0,40}}?\b(?:bullet|point(?! (?:it|them|him|her|this|that|at|to)\b)|(?:list )?item|step(?! (?:by|through|into|over)\b)|task|entry)\b")
ADDS = re.compile(r"(?i)\b(?:add|put|append|insert|include|write|needs?|another|one more|give me)\b(?!.*\binstead\b)")
# A question how it is done, or a list of people that something goes to.
OTHER = re.compile(r"(?i)^\W*(?:(?:please |can you |could you )?(?:show|tell|teach|explain)(?: to)? me )?how\b|\b(?:forward|send|e?mail|share|invite)\b.*\blist\b")
# Inside a point that is there, or something that is no point.
INSIDE = re.compile(r"(?i)\b(?:to|in|into|of|on) (?:the |that |this )?(?:(?:very )?(?:first|second|third|fourth|fifth|last|other|\w+th) )?(?:bullet |list )?(?:point|bullet|item)\b"
                    r"|\b(?:paragraph|sentence|heading|headline|subtitle|table|comment|picture|page break|column|row)s?\b")
HIS = re.compile(r"(?i)\b(?:my (?:[\w'-]+ ){0,3}|(?:shopping|grocery|to-?do|to do|wish) )list\b")            # one that TerpPilot keeps for him, see lists.py
END = re.compile(r"(?i)\b(?:end|bottom|last|finally|final)\b")
ELSEWHERE = re.compile(r"(?i)\b(?:first|top|start|beginning|before|above|between|after|behind|below|under|underneath|second|third|fourth|fifth|sub-?\w*|nested|indented)\b")


def wanted(goal):
    """Nothing, or where in the list the new point belongs: "end", or "there" when he named another place."""
    goal = goal or ""
    if not WANTED.search(goal) or not ADDS.search(goal) or INSIDE.search(goal) or HIS.search(goal) or OTHER.search(goal):
        return ""
    return "there" if ELSEWHERE.search(goal) and not END.search(goal) else "end"


CARD = re.compile(r"(?i)\b(?:add|put|create|make)\b[^.?!:]{0,30}?\b(?:card|ticket|to-?do)\b")


def entry(goal):
    """Does he want something put on a list, on whichever, also one on a page of tasks?"""
    return bool(ADDS.search(goal or "") and (WANTED.search(goal) or HIS.search(goal) or CARD.search(goal)) and not INSIDE.search(goal) and not OTHER.search(goal))


ROW = re.compile(r"(?i)\b(?:add|put|append|insert|write|needs?)\b[^.?!]{0,30}?\b(row|column)\b(?! (?:\d|[a-z]\b))")


def row(goal):
    """Does he want a new row or column in a table? "row", "column" or nothing. "Put a total in row 7" is none."""
    m = ROW.search(goal or "")
    return m[1].lower() if m else ""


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


def amiss(before, now, goal):
    """before, now: the whole text. Only where the list is made of letters: of one that is drawn the text says nothing."""
    old, new = [[x for x in lines(t) if sign(x)] for t in (before, now)]
    if not old or not wanted(goal):
        return ""
    if len(new) <= len(old):
        return f"the new words would not be a point of their own. The new line has to begin like the others, as in {old[-1].strip()[:60]!r}"
    every, told = lines(now), {x.strip() for x in lines(before)}
    fresh = [i for i, x in enumerate(every) if sign(x) and x.strip() not in told]
    if len(fresh) == len(new) - len(old):
        of = lambda i: 0 <= i < len(every) and i not in fresh and (sign(every[i]) or every[i][:1] in " \t")          # a line that is set in goes on with the point above it
        up = lambda i: next((j for j in range(i - 1, -1, -1) if j not in fresh), -1)
        down = lambda i: next((j for j in range(i + 1, len(every)) if j not in fresh), -1)
        if not all(of(up(i)) or of(down(i)) for i in fresh):
            return f"the new line would not stand in the list, but behind other words. The last point is {old[-1].strip()[:60]!r}, and the new one belongs right behind it"
        if wanted(goal) == "end" and any(of(down(i)) for i in fresh):
            return "the new point would not be the last one of its list"
    return ""


def added(had, value, goal):
    """What to write behind had. Nothing is changed where he wants no point, or where the text has no list."""
    old = lines(had)
    if not wanted(goal) or not lines(value) or not any(map(sign, old)):
        return value
    if not sign(old[-1]):
        last = [x for x in old if sign(x)][-1].strip()
        raise ValueError(f"the list does not stand at the end of this text, so words added there would be no point of it. Its last point is {last[:60]!r}. Set the whole text instead, with the new line right behind that one")
    end = "\r\n" if "\r\n" in had else "\n"
    return ("" if had.endswith(("\n", "\r")) else end) + end.join(signed(lines(value), old[-1]))
