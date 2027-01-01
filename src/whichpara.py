"""Which one is "the second paragraph"? People count the running text. The title, headings, empty lines, a greeting and the name at the end are no paragraphs to them, and a line that the
window breaks is not two. Counted here and told to the brain with the first words of the one that is meant, because a list with numbers in front of every line gets counted along otherwise.
"""
from lazy import re

NTH = dict(first=1, opening=1, second=2, third=3, fourth=4, fifth=5, sixth=6, seventh=7, eighth=8, ninth=9, tenth=10, last=-1, final=-1, closing=-1)
NUMBER = dict(one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10)
P = r"(?:paragraph|para)"
SAID = re.compile(rf"(?i)\b(?:(?P<back>second|third|2nd|3rd|next)[ -](?:to[ -])?last|(?P<nth>{'|'.join(NTH)})|(?P<n>\d{{1,2}})(?:st|nd|rd|th))(?: (?:full|whole|entire|real|actual|body))? {P}\b(?!s)(?P<end> from the (?:end|bottom|back))?|\b{P} (?:number |no\.? ?)?(?P<number>\d{{1,2}}|{'|'.join(NUMBER)})\b(?! (?:words?|sentences?|lines?|times)\b)")
WITH = re.compile(rf"(?i)\bcount(?:ing)?\b[^.;]*\b(?:title|heading|headline)\b|\b(?:including|with) the (?:title|heading|headline)s?\b[^.;]*\bcount|\bthe (?:title|heading|headline) (?:is|counts as) (?:the |a )?(?:first )?{P}")
ENDS = re.compile(r"[.!?\u2026:;][\"'\u201d\u2019)\]*_]*\s*$|[\u3002\uff01\uff1f]\s*$")
MARK = re.compile(r"\s{0,3}(?:#{1,6}\s|={3,}\s*$|-{3,}\s*$|\*{3,}\s*$)")
POINT = re.compile(r"\s*(?:[-*\u2022\u2013\u25cf]|\d{1,3}[.)])\s+\S")
HELLO = re.compile(r"(?i)\s*(?:hi|hello|hey|dear|good (?:morning|afternoon|evening)|to whom it may concern|hallo|liebe[rs]?|sehr geehrte\w*|bonjour|ch(?:er|ère)|hola|querid[oa]|estimad[oa]|ciao|gentile|car[oa])\b[^.?]{0,60}[,!:]?\s*$")
STYLED = re.compile(r"(?i)title|subtitle|heading|\u00fcberschrift|titre|t\u00edtulo|titolo|titel")
BREAK = re.compile(r"\r\n|\r|\x0b|\n")
GAP = re.compile(r"(?:\r\n|\r(?!\n)|\x0b|\n)[ \t\u00a0]*(?:(?:\r\n|\r(?!\n)|\x0b|\n)[ \t\u00a0]*)+")


def _lines(text, a=0, b=None):
    out, pos, end = [], a, len(text) if b is None else b
    for m in BREAK.finditer(text, a, end):
        out.append((text[pos:m.start()], pos, m.start()))
        pos = m.end()
    out.append((text[pos:end], pos, end))
    return out


def _pieces(text):
    text = str(text or "")
    lo, hi = 0, len(text)
    while lo < hi and text[lo] in "\r\n\x0b":
        lo += 1
    while hi > lo and text[hi - 1] in "\r\n\x0b":
        hi -= 1
    if lo >= hi:
        return []
    blocks, pos = [], lo
    for m in GAP.finditer(text, lo, hi):
        blocks.append((pos, m.start()))
        pos = m.end()
    blocks.append((pos, hi))
    if len(blocks) == 1:                        # no empty line anywhere: every line is one
        return [(s, a, b) for s, a, b in _lines(text, *blocks[0]) if s.strip()]
    out = []
    for ba, bb in blocks:
        lines = [(s, a, b) for s, a, b in _lines(text, ba, bb) if s.strip()]
        if not lines:
            continue
        if len(lines) > 1 and not all(POINT.match(s) for s, _, _ in lines):
            if short(lines[0][0]) and (MARK.match(lines[0][0]) or MARK.match(lines[1][0]) or len(lines[1][0]) > 1.5 * len(lines[0][0])):          # a heading right above its text
                out.append(lines.pop(0))
            whole = max(len(s) for s, _, _ in lines) > 110 or all(ENDS.search(s) for s, _, _ in lines) and (len(lines) > 2 or min(len(s) for s, _, _ in lines) > 40)
            out += lines if whole else [("\n".join(s for s, _, _ in lines), lines[0][1], lines[-1][2])]
        else:
            out.append(("\n".join(s for s, _, _ in lines), lines[0][1], lines[-1][2]))
    return out


def split(text):
    """The pieces between empty lines. Lines that follow each other are one paragraph when somebody broke them by hand, and several when each is a whole one."""
    return [p for p, _, _ in _pieces(text)]


def short(x):
    return "\n" not in x and len(x) <= 90 and len(x.split()) <= 14 and not ENDS.search(x) and not POINT.match(x)


def counted(pieces, styles=None):
    """The pieces that are paragraphs. styles: what the program itself says each piece is, where it knows."""
    pieces, styles = list(pieces), list(styles or ())
    if len(styles) == len(pieces) and any(STYLED.search(s or "") for s in styles):
        return [x for x, s in zip(pieces, styles) if x.strip() and not STYLED.search(s or "")]
    full = [x for x in pieces if x.strip()]
    is_head = [bool(MARK.match(x)) and "\n" not in x or short(x) for x in full]
    bye = lambda x: all(len(line.split()) < 6 and not re.search(r"[.!?]\s*$", line) and not POINT.match(line) for line in x.split("\n"))          # "Best," and the name under it
    last = max((i for i, h in enumerate(is_head) if not h and not HELLO.match(full[i]) and not bye(full[i])), default=-1)
    if last < 0:                                # nothing but short lines: a poem, a list, or notes
        return full
    return [x for i, x in enumerate(full[:last + 1]) if not is_head[i] and not HELLO.match(x)]          # behind the last one there is only "Best, Sam"


def spans(text, hard=False):
    """Where the paragraphs of a text stand. hard: each line is one, as in Word."""
    text = str(text or "")
    items = [(s, a, b) for s, a, b in _lines(text) if s.strip()] if hard else _pieces(text)
    real, out, k = counted([p for p, _, _ in items]), [], 0
    for p, a, b in items:
        if k < len(real) and p is real[k]:
            k += 1
            raw = text[a:b]
            out.append((a + len(raw) - len(raw.lstrip()), a + len(raw.rstrip())))
    return out


def places(goal):
    """What he counts: [(his words, the number, from the end when it is below zero)]."""
    out = []
    for m in SAID.finditer(goal or ""):
        if m["back"]:
            n = -3 if m["back"].lower() in ("third", "3rd") else -2
        else:
            n = NTH[m["nth"].lower()] if m["nth"] else int(m["n"] or 0) or NUMBER.get(m["number"].lower()) or int(m["number"])
        n = -n if m["end"] and n > 0 else n
        if n:
            out.append((m[0], n))
    return out


def meant(goal, pieces, styles=None):
    """[(his words, the paragraph or None when there are not so many, would it be another one if the title counted too)]."""
    if not (said := places(goal)) or WITH.search(goal):
        return []
    body, full = counted(pieces, styles), [x for x in pieces if x.strip()]
    pick = lambda some, n: some[n - 1 if n > 0 else n] if (n if n > 0 else -n) <= len(some) else None
    return [(words, pick(body, n), n > 0 and pick(full, n) != pick(body, n)) for words, n in said]


def begins(x, most=9):
    words = " ".join(x.split()).split(" ")
    return " ".join(words[:most]) + ("\u2026" if len(words) > most else "")


def hint(goal, pieces, styles=None, whole=False):
    """The line for the brain, or nothing. whole: with all its words, because the brain has only seen the beginning of a long text."""
    import json
    out = []
    for words, x, other in meant(goal, pieces, styles):
        if x is None:
            out.append(f'There is no "{words}": the text has {len(counted(pieces, styles))}, without its title and headings. Tell him so and change nothing.')
        else:
            out.append(f'"{words}" is the one that {"reads" if whole and len(x) <= 3000 else "begins"} {json.dumps(x if whole and len(x) <= 3000 else begins(x), ensure_ascii=False)}' + (" (its title and headings are no paragraphs, so do not count them)" if other else "") + ".")
    if not out:
        return ""
    if FREE.search(SAID.sub(" ", goal)) or any(x is None for _, x, _ in meant(goal, pieces, styles)):          # it may be the one that stays
        return "\nParagraphs, counted for you: " + " ".join(out)
    return "\nParagraphs, counted for you: " + " ".join(out) + ' Change that one alone, and say in the end how it begins. If it cannot be taken back with "undo that", ask first and name its first words.'


def boxed(window):
    """The one big text of this window: a note, a mail, a document in an editor. Nothing for a form or a page without one."""
    some = [r for r in window.rows.values() if r.get("role") in ("Edit", "Document") and "\n" in str(r.get("value") or "").strip()]
    return next((r for r in some if r.get("focused")), None) or (some[0] if len(some) == 1 else None)


def at(goal, window):
    """The line for the brain about the window in front."""
    return hint(goal, split(row["value"]), whole=True) if places(goal) and (row := boxed(window)) else ""


def slip(goal, old, new):
    """What he wants done to one paragraph would go to another: why, or nothing. old and new: the whole text before and after. Only when one paragraph alone is changed, and his stays as it was."""
    if not (his := alone(goal, pieces := split(old))):
        return ""
    after = flat(new)
    left = [x for x in pieces if flat(x) not in after]
    return missed(his) if len(left) == 1 and flat(his) in after and any(left[0] is x for x in counted(pieces)) else ""


def flat(x):
    return " ".join(str(x).split())


# With any of these the paragraph he names may be what stays, a place or a measure: "delete everything but the second paragraph"
FREE = re.compile(r"(?i)\b(?:but|except|apart|aside|besides|without|unless|only|keep|leave|stays?|whole|entire|everything|anything|all|rest|every|each|any|others?|both|with|than|from|into|onto|to the|in(?:to)? the (?:place|middle)|after|before|above|below|under|over|"
                  r"behind|between|next|until|till|like|as|so that|then|and|or|instead|swap|switch|move|merge|join|combine|copy|quote|titles?|headings?|headlines?|text|note|document|not|don'?t|never|no)\b")


def alone(goal, pieces, styles=None):
    """The one paragraph that he wants changed and nothing else, or nothing where that is not certain."""
    some = [x for _, x, _ in meant(goal, pieces, styles)]
    return some[0] if len(some) == 1 and some[0] and not FREE.search(SAID.sub(" ", goal)) else ""


def missed(his):
    return f"that is not the paragraph he means. His begins {begins(his)!r}"


def wrong(goal, pieces, old, styles=None):
    """He wants one paragraph changed, and these words stand in one other alone: which one he means. Nothing when that is not certain."""
    if not (his := alone(goal, pieces, styles)) or flat(old) in flat(his) or flat(his) in flat(old):
        return ""
    return missed(his) if sum(flat(old) in flat(x) for x in counted(pieces, styles)) == 1 else ""
