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
import re
import time

from knobs import COMError

import points

Line = collections.namedtuple("Line", "kind words at", defaults=(None,))        # kind: ("point", how deep, numbered), ("heading", level), ("more",) for a second line within a point, ("text",)
MARK = re.compile(r"^\s*(?:[-*+\u2022\u25e6\u25aa\u25cf\u25cb\u25a0]|\d{1,3}[.)]|[a-z][.)])(?:\s+|$)")
MOST = 400                                      # more lines than this take too long to look at one by one
LEVEL = 30173                                   # UI Automation: the level of a heading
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
        if el.FindFirst(4, a.CreatePropertyCondition(30003, 50007)):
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
            if point and last and a.CompareElements(point, last) and not mark:
                what = ("more",)
            elif point:
                what += (bool(re.match(r"\s*\w", said)) and bool(mark),)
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
    return steps, out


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


def ways(lines, before, first):
    """What can be pasted for them, the likeliest first. Editors differ in what they make of it: a browser's own goes on with what the cursor is in, line by line, and others want it as a piece of a page."""
    plain, page = "\r\n".join(x.words for x in lines), written(lines)
    if first:
        yield plain + "\r\n", page
        yield plain + "\r\n", None
        return
    if all(x.kind[0] == before.kind[0] for x in lines):
        yield "\r\n" + plain, None              # a browser's own editor makes one more of what the cursor is in
    tag = "ol" if before.kind[0] == "point" and before.kind[2] else "ul"
    yield "\r\n" + plain, (f"<{tag}><li></li></{tag}>" if before.kind[0] == "point" else "<p></p>") + page
    yield plain, page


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
    """The new text, line by line. False: this box has no points and no headings."""
    if not value.strip() or not drawn(page, box):
        return False
    try:
        old = read(page, box)
    except (COMError, ValueError, AttributeError):
        raise stop(CHANGE + "that text has a list or a heading, and I cannot read it well enough to keep them")
    steps, want = plan(old, value)
    if not steps:
        return True
    if not old or len(steps) > 80:
        raise stop(CHANGE + "too much of that text would change to keep its lists and headings")
    import borrow
    from page import Astray

    def here():
        if page.gone_from(box):
            raise Astray("the cursor went to another box, so I stopped")

    def now():
        """As it is once it rests."""
        was, end = None, time.perf_counter() + 1.5
        while time.perf_counter() < end:
            try:
                lines = read(page, box)
            except COMError:
                lines = None
            if lines is not None and was is not None and alike(lines, was):
                return lines
            was = lines
            time.sleep(.05)
        return was or []

    def back(to, most=12):
        """Ctrl+Z until it is as it was."""
        for _ in range(most):
            if alike(now(), to):
                return True
            here()
            page.chord("ctrl+z")
            time.sleep(.08)
        return alike(now(), to)

    def select(part):
        part.Select()
        time.sleep(.05)
        here()

    if not page.aim(box):
        raise stop(CHANGE + "the text did not take the cursor")
    lines = old
    goal = list(old)                            # what it has to be after each step
    with borrow.Clip(page) as clip:
        for step, at, to in sorted(steps, key=lambda s: -s[1]):          # from the end, so the places before it stay right
            stood = lines
            if step == "change":
                goal[at] = want[to]
                select(lines[at].at)
                page.write(want[to].words, False)
                lines = now()
            elif step == "drop":
                part = lines[at].at.Clone()
                if at:
                    part.MoveEndpointByRange(0, lines[at - 1].at, 1)
                elif at + 1 < len(lines):
                    part.MoveEndpointByRange(1, lines[at + 1].at, 0)
                del goal[at]
                select(part)
                page.key("backspace")
                lines = now()
            else:
                new = [want[m] for m in to]
                goal[at:at] = new
                for text, rich in ways(new, stood[at - 1] if at else None, not at):
                    part = lines[at - 1 if at else 0].at.Clone()
                    part.MoveEndpointByRange(0 if at else 1, part, 1 if at else 0)
                    clip.put(text, rich)
                    select(part)
                    if not clip.ours():
                        raise stop("the clipboard changed at that moment, so I stopped")
                    page.chord("ctrl+v")
                    lines = now()
                    if alike(lines, goal):
                        break
                    if not back(stood):
                        raise stop("the text did not take the change, and ctrl+z did not put all of it back. Look at the text")
                    lines = now()
            if not alike(lines, goal):
                if back(old, 40):
                    raise stop(CHANGE + "that editor did not take the new line as what it has to be, a point of the list or a paragraph, so I put the text back")
                raise stop("the text did not take the change, and ctrl+z did not put all of it back. Look at the text")
    return True
