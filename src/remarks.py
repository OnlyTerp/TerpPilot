"""He wants a comment in his code. That its words are somewhere in the file proves nothing: they can be code by mistake, stand at the wrong function, or have come with a change of the code.

  wanted()   does he want a comment, and nothing else with it?
  amiss()    why the new file is not the old one with a comment where he said, or nothing. What it cannot tell it lets through
"""
import collections

from lazy import re

WANTED = re.compile(r"(?i)\b(?:add|put|write|insert|leave|place|give)\b[^.?!]{0,40}?\b(?:comments?|docstrings?|to-?do)\b(?! (?:block|box|section|field|form|on (?:the |this |that )?(?:pr|pull|post|issue|page|video))\b)")
MORE = re.compile(r"(?i)\bcomment(?:s|ed|ing)? (?:out|in)\b|\b(?:and|then|also) (?:then |also )?(?:fix|rename|change|remove|delete|make|move|rewrite|refactor|format|clean|run|set|replace|sort|return|call|use|turn|update|implement|create|commit|import)\b|\bto-?do (?:list|app|item)\b")
QUOTE = r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\''
HASH, SLASH, DASH, PAGE, STYLE = (rf"(?P<remark>{x})|(?P<code>{y}|[^\W\d]\w*|\d[\w.]*|\S)" for x, y in (
    (r'#[^\n]*|"""[\s\S]*?(?:"""|\Z)|' + r"'''[\s\S]*?(?:'''|\Z)", QUOTE), (r"//[^\n]*|/\*[\s\S]*?(?:\*/|\Z)", QUOTE + r"|`(?:\\.|[^`\\])*`"),
    (r"--\[\[[\s\S]*?(?:\]\]|\Z)|--[^\n]*", QUOTE + r"|\[\[[\s\S]*?(?:\]\]|\Z)"), (r"<!--[\s\S]*?(?:-->|\Z)", QUOTE), (r"/\*[\s\S]*?(?:\*/|\Z)", QUOTE)))
HOW = {ext: (re.compile(rule), sign) for rule, sign, exts in (
    (HASH, "# ", "py pyw pyi rb sh bash zsh yaml yml toml conf cfg r pl ex exs nim jl ps1 psm1 gd tf nix cmake dockerfile makefile env properties"), (SLASH, "// ", "js jsx ts tsx mjs cjs java kt kts cs c h cc cpp cxx hpp go rs swift dart php scala scss less proto groovy gradle zig sol glsl hlsl wgsl gdshader shader jsonc json5"),
    (DASH, "-- ", "lua luau sql hs"), (PAGE, "<!-- -->", "html htm xml svg vue svelte"), (STYLE, "/* */", "css")) for ext in exts.split()}
DEFINES = re.compile(r"(?m)^[ \t]*(?:(?:export|default|public|private|protected|internal|static|async|final|abstract|override|pub|inline|local|virtual|unsafe|sealed|partial|const|readonly)[ \t]+)*"
                     r"(?:(?:def|class|function|func|fn|fun|interface|struct|enum|trait|type|let|var|const|val|sub|module|object|record|signal|local)[ \t]+(?:\([^)\n]*\)[ \t]*)?(?:[\w.]+[.:])?(?P<a>[^\W\d]\w*)|(?P<b>[^\W\d]\w*)[ \t]*(?::[^=\n]{0,60})?=(?!=)"
                     r"|(?:[\w<>\[\],?]+[ \t]+)(?P<c>[^\W\d]\w*)[ \t]*\()")
plain = lambda t: re.sub(r"[\W_]+", "", t).casefold()


def wanted(goal):
    return bool(WANTED.search(goal or "") and not MORE.search(goal))


def parts(text, rule):
    """(the comments with their places, the rest as words)"""
    remarks, code = [], []
    for m in rule.finditer(text):
        (remarks if m.lastgroup == "remark" else code).append(m)
    return remarks, code


def named(goal, text):
    """Where in this text the one thing begins that he named, and what it is called. Nothing when he named none, or it is there twice."""
    goal = re.split(r"(?i)\b(?:that|which|to) (?:says?|reads?|explains?|tells?)\b|\bsaying\b|[:\"\u201c]", goal[WANTED.search(goal).end():])[0]          # not the order itself, and not the words of the comment
    said, hits = plain(goal), collections.defaultdict(list)
    for m in DEFINES.finditer(text):
        name = m["a"] or m["b"] or m["c"]
        if len(plain(name)) > 2 and plain(name) in said and re.search(r"(?i)(?<![^\W_])" + r"[\W_]*".join(map(re.escape, plain(name))) + r"(?![^\W_])", goal):
            hits[name].append(m)
    best = max(hits, key=len, default=None)
    if best is None or len(hits[best]) != 1 or any(plain(x) not in plain(best) for x in hits):
        return None
    m = hits[best][0]
    return best, m.start(m.lastgroup) if m.lastgroup else m.start()


def amiss(before, now, goal, ext):
    if not wanted(goal) or ext not in HOW or not before.strip():
        return ""
    rule, sign = HOW[ext]
    before, now = (t.replace("\r\n", "\n") for t in (before, now))
    (old, was), (new, code) = parts(before, rule), parts(now, rule)
    a, b = [m[0] for m in was], [m[0] for m in code]
    if a != b:
        first = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        more = len(b) - len(a)
        if more > 0 and b[:first] + b[first + more:] == a:
            return f"the new words would be code and no comment. A comment begins with {sign.split()[0]!r} here"
        line = before.count("\n", 0, was[min(first, len(was) - 1)].start()) + 1 if was else 1
        return f"that changes the code as well, from line {line} on, and he only wants a comment"
    left = collections.Counter(m[0] for m in old)
    fresh = [m for m in new if not left[m[0]] or left.subtract([m[0]])]
    if not fresh:
        return "" if before == now else "there is no new comment in it"
    line = lambda at: now.count("\n", 0, at) + 1
    if re.search(r"(?i)\b(?:top|start|beginning|head) of (?:the |this |my )?(?:file|script|code|module)\b|\bfirst line\b", goal):
        return "" if not code or fresh[0].start() < code[0].start() else "the comment would not stand at the top of the file"
    if re.search(r"(?i)\b(?:end|bottom) of (?:the |this |my )?(?:file|script|code|module)\b", goal):
        return "" if not code or fresh[-1].start() > code[-1].start() else "the comment would not stand at the end of the file"
    if not (what := named(goal, now)):
        return ""
    name, at = what
    top, end = now.rfind("\n", 0, at) + 1, (now + "\n").index("\n", at)
    for m in fresh:
        if top <= m.start() <= end:
            return ""                               # on the same line
        between = now[m.end():top] if m.start() < top else now[end:m.start()]
        words = [x for x in parts(between, rule)[1]]
        if m.start() < top and (not words or all(l.strip()[:1] in ("@", "[", "#", "") for l in between.split("\n"))):
            return ""                               # right above it, with nothing but its decorators in between
        if m.start() > end and not [x for x in words if x[0] not in "{(:"]:
            return ""                               # the first thing in it
    return f"the comment would stand in line {line(fresh[0].start())}, and {name} is in line {line(at)}"
