"""Text on a page that is more than letters: an editor that draws points and headings itself. Typed anew, all of it would become plain lines.

So only the lines that differ are touched. A changed line is selected and typed over, a line that goes is taken out, and a new one is pasted as what it is:
a point of that list, or a paragraph. No enter is pressed, because in many chats enter sends. Afterwards every line is read again with its kind. If one is not what it
should be, the editor's own ctrl+z puts the text back, and he hears it.

  read()     the lines of a box: what each one is, its words, and where it stands
  plan()     from these lines to the new text: what each line has to be then
  mend()     does it, or says why not. False: there is nothing here but letters, so typing is right
"""
import collections
import difflib
import html
import itertools
import re
import time

from knobs import COMError

import points

Line = collections.namedtuple("Line", "kind words at", defaults=(None,))        # kind: ("point", how deep, numbered), ("heading", level), ("more",) for a second line within a point, ("text",)
MARK = re.compile(r"^\s*(?:[-*+\u2022\u25e6\u25aa\u25cf\u25cb\u25a0]|\d{1,3}[.)]|[a-z][.)])(?:\s+|$)")
RESTED = [0]                                    # when the last change of ours was made
MOST = 400                                      # more lines than this take too long to look at one by one
LEVEL, ROLE = 30173, 30101                      # UI Automation: the level of a heading, and what the page calls a thing
flat = lambda t: " ".join(re.sub("[\u200b\ufeff\ufffc]", "", str(t or "")).split())
bare = lambda t: flat(MARK.sub("", flat(t)))
CHANGE = "nothing was changed: "


def stop(why):
    from pilot import Stop                      # only now: it needs this file first
    return Stop(why)


def drawn(page, box):
    """Is there a point or a heading in it? One question to the browser, so it can be asked before every writing."""
    from page import client
    try:
        a, el = client(), box["el"]
        if el.FindFirst(4, a.CreateOrCondition(a.CreatePropertyCondition(30003, 50007), a.CreatePropertyCondition(ROLE, "heading"))):
            return True
        return bool(el.FindFirst(4, a.CreateNotCondition(a.CreateOrCondition(a.CreatePropertyCondition(LEVEL, 80050), a.CreatePropertyCondition(LEVEL, 0)))))
    except (COMError, ValueError, AttributeError):
        return False


def kind(a, part, box):
    """What this line is, by what it lies in: (kind, the point itself)."""
    e, up, deep, point = part.GetEnclosingElement(), a.RawViewWalker.GetParentElement, 0, None
    for _ in range(60):
        if not e or a.CompareElements(e, box["el"]):
            break
        what = e.CurrentControlType
        if what == 50007:
            deep, point = deep + 1, point or e
        elif not point and 80051 <= (level := e.GetCurrentPropertyValue(LEVEL) or 0) <= 80059:
            return ("heading", level - 80050), None
        elif not point and e.GetCurrentPropertyValue(ROLE) == "heading":
            return ("heading", 0), None             # Firefox does not say which
        e = up(e)
    return (("point", deep) if point else ("text",)), point


def read(page, box):
    """Every line with words in it, or an empty point."""
    from page import U, client
    a, doc = client(), box["el"].GetCurrentPattern(10014).QueryInterface(U.IUIAutomationTextPattern).DocumentRange
    one, out, last = doc.Clone(), [], None
    one.MoveEndpointByRange(1, one, 0)
    one.ExpandToEnclosingUnit(4)
    for _ in range(4 * MOST):
        part = one.Clone()
        if part.CompareEndpoints(0, doc, 0) < 0:
            part.MoveEndpointByRange(0, doc, 0)
        if part.CompareEndpoints(1, doc, 1) > 0:
            part.MoveEndpointByRange(1, doc, 1)
        said = part.GetText(-1) or ""
        if said.endswith("\n"):
            part.MoveEndpointByUnit(1, 0, -1)
        spot = part.Clone()                     # its last letter: the whole line can reach over what it lies in
        if flat(said):
            spot.MoveEndpointByRange(0, spot, 1)
            spot.MoveEndpointByUnit(0, 0, -1)
        what, point = kind(a, spot, box)
        if flat(said) or point:
            mark = MARK.match(flat(said) + " ") if point else None
            if point and last and a.CompareElements(point, last):          # also with a mark: that one is typed, and not a point of its own
                mark = None
                what = ("more",)
            elif point:
                what += (bool(re.match(r"\s*\w", said)) and bool(mark),)
            if mark and bare(said):             # the browser cannot select a mark that it draws, and then all of the selection is lost
                words = re.sub(r"^\s*\S+\s+", "", said).strip()
                part = part.FindText(words, True, False) or part            # from behind: "1. 1" is the second one
            if point and out and out[-1].kind == ("text",) and MARK.fullmatch(out[-1].words + " "):
                out.pop()                       # an editor that keeps the marks in elements of their own: "1." and then the words
            if what == ("more",) and flat(said) and out and not out[-1].words and out[-1].kind[0] == "point":
                what = out.pop().kind           # the mark, and then the words in a paragraph of their own
            if flat(said) or what != ("more",):
                out.append(Line(what, bare(said) if mark else flat(said), part))
            last = point or None
        if len(out) > MOST:
            raise stop(CHANGE + "that text is too long to change it line by line, and written anew it would lose its lists and headings")
        if not one.Move(4, 1) or one.CompareEndpoints(0, doc, 1) >= 0:
            break
    return out


def plan(old, value):
    """The lines as they have to be. A line that is there already stays what it is; a new one with a mark is a point, one without is a paragraph."""
    known = collections.Counter(x.words.casefold() for x in old if x.kind[0] in ("point", "heading"))
    marked = any(points.sign(x) for x in points.lines(value))
    want = []
    for raw in points.lines(value):
        words = bare(raw) if bare(raw).casefold() in known or points.sign(raw) or MARK.match(flat(raw)) and flat(raw)[:1] in "\u2022\u25e6\u25aa\u25cf\u25cb\u25a0" else flat(re.sub(r"^#{1,6} (?=\S)", "", raw))
        want.append((words, bool(points.sign(raw)), raw))
    same = difflib.SequenceMatcher(None, [x.words.casefold() for x in old], [w[0].casefold() for w in want], autojunk=False)
    steps, out = [], [None] * len(want)
    for tag, i, j, m, n in same.get_opcodes():
        both = min(j - i, n - m) if tag == "replace" else j - i if tag == "equal" else 0
        for k in range(both):
            if tag == "replace" and marked and (old[i + k].kind[0] == "point") != want[m + k][1] and old[i + k].kind[0] in ("point", "text"):
                steps += [("drop", i + k, None), ("new", i + k, [m + k])]       # a point does not become a paragraph by other words
                continue
            out[m + k] = Line(old[i + k].kind, want[m + k][0])
            if old[i + k].words != want[m + k][0]:
                steps.append(("change", i + k, m + k))
        for k in range(i + both, j):
            steps.append(("drop", k, None))
        if n - m > both:
            steps.append(("new", i + both, list(range(m + both, n))))
    for m, (words, sign, raw) in enumerate(want):
        if out[m] is None:
            near = [x for x in (*reversed([x for x in out[:m] if x]), *[x for x in out[m + 1:] if x]) if x.kind[0] == "point"]
            before = out[m - 1] if m else None
            inside = before and before.kind[0] == "point" and not marked and m + 1 < len(want) and out[m + 1] and out[m + 1].kind[0] == "point"
            if sign or inside:
                deep = near[0].kind[1] if near else 1               # as deep as the point before it
                out[m] = Line(("point", deep, near[0].kind[2] if near else bool(points.sign(raw) and points.sign(raw)["n"])), words)
            else:
                out[m] = Line(("text",), words)
    parts = []
    for step, at, to in steps:
        if step == "new":                       # what is of one kind goes in together, the last of them first
            runs = [list(g) for _, g in itertools.groupby(to, lambda m: out[m].kind[0])]
            parts += [("new", at, run) for run in reversed(runs)]
        else:
            parts.append((step, at, to))
    return parts, out


def alike(now, want):
    """Are these the same lines, each of the same kind?"""
    return len(now) == len(want) and all(a.words == b.words and a.kind[:2] == b.kind[:2] for a, b in zip(now, want))


def written(lines):
    """New lines as a page writes them."""
    out, was = "", ""
    for x in lines:
        tag = ("ol" if x.kind[2] else "ul") if x.kind[0] == "point" else ""
        out += (f"</{was}>" if was and tag != was else "") + (f"<{tag}>" if tag and tag != was else "") + (f"<li>{html.escape(x.words)}</li>" if tag else f"<p>{html.escape(x.words)}</p>")
        was = tag
    return out + (f"</{was}>" if was else "")


def ways(lines, last, then):
    """What can be pasted for them: (the text, the same as a piece of a page, before the next line instead of behind the last), the likeliest first.
    A browser's own editor goes on with what the cursor is in, line by line. Others want it as a piece of a page."""
    plain, page, same = "\r\n".join(x.words for x in lines), written(lines), lambda x: x and all(y.kind[0] == x.kind[0] for y in lines)
    if same(last):
        yield "\r\n" + plain, None, False
    if same(then):
        yield plain + "\r\n", None, True
    if last:
        point = last.kind[0] == "point"
        tag = ("ol" if last.kind[2] else "ul") if point else ""
        if same(last):
            yield plain, page, False
        yield "\r\n" + plain, (f"<{tag}><li></li></{tag}>" if point else "<p></p>") + page, False
    if then:
        yield plain + "\r\n", page, True


def shown(lines):
    """These lines as text, each point with a mark, so that plan() knows them again."""
    return "\n".join(("\u2022 " if x.kind[0] == "point" else "") + x.words for x in lines)


def behind(page, box, value):
    """Goes on behind all that is in it: with a mark a line is a point, without one a paragraph."""
    return mend(page, box, shown(read(page, box)) + "\n" + value.lstrip("\n"))


def next_points(page, box, words, ends):
    """These words as the last points of the one list in it. ends: they belong at its end; else nobody said here where."""
    old = read(page, box)
    last = [i for i, x in enumerate(old) if x.kind[0] == "point" and (i + 1 == len(old) or old[i + 1].kind[0] not in ("point", "more"))]
    if not last:
        raise stop(CHANGE + "there is no list in that text")
    if len(last) > 1 or not ends:
        raise stop(CHANGE + f"say where it goes. Set the whole text, with the new line where it belongs and all else as it is: only that line is put in. The points before it could be: {'; '.join(repr(old[i].words[:60]) for i in last[:6])}")
    at = last[0] + 1
    top = min((x.kind[1] for x in old if x.kind[0] == "point"))
    like = next(x for x in reversed(old[:at]) if x.kind[0] == "point" and x.kind[1] == top)
    lines = old[:at] + [Line(like.kind, bare(w)) for w in words] + old[at:]
    return mend(page, box, shown(lines))


def mend(page, box, value):
    """The new text, line by line. False: this box has no points and no headings, or none of them stays and it takes the text only as a whole."""
    if not value.strip() or not drawn(page, box):
        return False
    value = re.sub(r"(?m)^([ \t]*(?:[-*+\u2022\u25e6\u25aa]|\d{1,3}[.)]))[ \t]*\n(?=[^\W_])", r"\1 ", value)          # Quill's marks are lines of their own, and so they come back
    try:
        return each(page, box, value)
    except Anew:
        return False


class Anew(Exception):
    """All of it is another text, and that editor did not take it line by line."""


def each(page, box, value):
    try:
        old = read(page, box)
    except (COMError, ValueError, AttributeError):
        raise stop(CHANGE + "that text has a list or a heading, and I cannot read it well enough to keep them")
    if any(x.kind == ("more",) and points.sign(x.words) for x in old):
        return False                            # its editor made a list of the first mark only, and the others are letters in that point
    steps, want = plan(old, value)
    if not steps:
        return True
    if not old or len(steps) > 80:
        raise stop(CHANGE + "too much of that text would change to keep its lists and headings")
    import borrow
    import page as page_

    def here():
        if not page.cursor_in(box, mine) if page.fox else page.gone_from(box):
            raise page_.Astray("the cursor went to another box, so I stopped")

    def now(since=()):
        """As it is once it rests. since: how it was before, so that a page which is late is waited for."""
        was, start = None, time.perf_counter()
        while (took := time.perf_counter() - start) < 2:
            try:
                lines = read(page, box)
            except (COMError, ValueError):
                lines = None
            if lines is not None and was is not None and alike(lines, was) and (took > .8 or not alike(lines, since)):
                return lines
            was = lines
            time.sleep(.05)
        return was or []

    def far(a, b):
        return 1 - difflib.SequenceMatcher(None, "\n".join(f"{x.kind[:2]}{x.words}" for x in a), "\n".join(f"{x.kind[:2]}{x.words}" for x in b), autojunk=False).ratio()

    def back(to, most=60):
        """Ctrl+Z until it is as it was, and never further: what he wrote before that is his."""
        lines, idle = now(), 0
        for _ in range(most):
            if alike(lines, to):
                RESTED[0] = 0                   # after an undo an editor begins a new step by itself
                return True
            here()
            page.chord("ctrl+z")
            time.sleep(.06)
            before, lines = lines, now(lines)
            worse = far(lines, to) > far(before, to) + .02
            idle = idle + 1 if alike(lines, before) else 0
            if worse or idle > 2:               # a step can be one that nobody sees, but not three
                for _ in range(idle or 1):
                    page.chord("ctrl+y")
                now(lines)
                return False
        return False

    def rest():
        """Quill takes all that happens within a second as one step, and Ctrl+Z would take back more than the last."""
        time.sleep(max(0, 1.1 - (time.perf_counter() - RESTED[0])))

    def select(part, line=None):
        """Only when the browser says itself that this is marked, or that the cursor is there, is anything typed. line: the cursor goes behind this one.
        Firefox takes the end of a line for the beginning of the next one, so there the last letter is taken with a key."""
        said, end, short = flat(part.GetText(-1)), time.perf_counter() + .8, None
        if page.fox and (line or said):
            short = (line or part).Clone()
            short.MoveEndpointByUnit(1, 0, -1)
            if line:
                short.MoveEndpointByRange(0, short, 1)
        while time.perf_counter() < end:
            (short or part).Select()
            time.sleep(.04)
            if short:
                here()
                page.chord("right" if line else "shift+right")
                time.sleep(.04)
            its = box["el"].GetCurrentPattern(10014).QueryInterface(page_.U.IUIAutomationTextPattern).GetSelection()
            if its.Length == 1 and bare((it := its.GetElement(0)).GetText(-1)) == bare(said) and (said or (near(it, short) and last(it) if line and short else it.CompareEndpoints(0, part, 0) == 0 or near(it, part))):
                return here()
        raise undone("the browser did not mark the line that has to change")

    def last(it):
        """Is there no letter behind the cursor in its line?"""
        more = it.Clone()
        more.MoveEndpointByUnit(1, 0, 1)
        return not flat(more.GetText(-1))

    def near(it, part):
        """The end of one line and the beginning of the next can be told by two places that are one."""
        a, b = it.Clone(), part.Clone()
        a.ExpandToEnclosingUnit(4)
        b.ExpandToEnclosingUnit(4)
        return flat(a.GetText(-1)) == flat(b.GetText(-1))

    if not (mine := page.aim(box, page.point(box)) if page.fox else page.aim(box)):
        raise stop(CHANGE + "the text did not take the cursor")
    rest()
    lines = old
    goal = list(old)                            # what it has to be after each step
    def undone(why):
        """Nothing half done stays: his text is put back, and he hears why."""
        try:
            whole = back(old)
        except page_.Stop:                      # he went to another box
            whole = False
        if whole and not any(x.words == y.words for x in old for y in want):
            return Anew()
        return stop(CHANGE + why if whole else f"{why}, and not all of the text could be put back. Look at it")
    with borrow.Clip(page) as clip:
        for step, at, to in sorted(steps, key=lambda s: -s[1]):          # from the end, so the places before it stay right
            stood = lines
            if step != "new":
                RESTED[0] = time.perf_counter()
            if step == "change":
                goal[at] = want[to]
                select(lines[at].at)
                page.write(want[to].words, False, **(dict(still=lambda: page.cursor_in(box, mine)) if page.fox else {}))
                lines = now(stood)
                if alike(lines, stood):         # an editor that does not let what is marked be typed over
                    select(lines[at].at)
                    page.key("backspace")
                    now(stood)
                    here()
                    page.write(want[to].words, False, **(dict(still=lambda: page.cursor_in(box, mine)) if page.fox else {}))
                    lines = now(stood)
            elif step == "drop":
                part = lines[at].at.Clone()
                if page.fox:
                    select(part)                # its words, and then what is left of it
                    page.key("backspace")
                    now(stood)
                elif at:
                    part.MoveEndpointByRange(0, lines[at - 1].at, 1)
                elif at + 1 < len(lines):
                    part.MoveEndpointByRange(1, lines[at + 1].at, 0)
                del goal[at]
                if page.fox:
                    here()
                else:
                    select(part)
                page.key("backspace")
                lines = now(stood)
                if not alike(lines, goal) and at < len(lines) and not lines[at].words and alike(lines[:at] + lines[at + 1:], goal):
                    here()
                    page.key("backspace")       # its mark went, and an empty line is left in the point before it
                    lines = now(lines)
            else:
                new = [want[m] for m in to]
                goal[at:at] = new
                tries = list(ways(new, stood[at - 1] if at else None, stood[at] if at < len(stood) else None))
                if page.fox:                    # there plain lines are mostly one line with breaks in it
                    tries.sort(key=lambda w: not w[1])
                for text, rich, before in tries:
                    part = lines[at if before else at - 1].at.Clone()
                    part.MoveEndpointByRange(1 if before else 0, part, 0 if before else 1)
                    clip.put(text, rich)
                    select(part, lines[at - 1].at if not before and lines[at - 1].words else None)
                    if not clip.ours():
                        raise undone("the clipboard changed at that moment")
                    rest()
                    page.chord("ctrl+v")
                    RESTED[0] = time.perf_counter()
                    lines = now(stood)
                    if alike(lines, goal):
                        break
                    if not back(stood):
                        break
                    lines = now()
            if not alike(lines, goal):
                raise undone("that editor did not take the new line as what it has to be, a point of the list or a paragraph")
    return True
