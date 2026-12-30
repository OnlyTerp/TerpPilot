"""Marking text wherever it stands: "mark the paragraph about refunds" when that is ten screens further down, longer than one screen, or above what shows.

First the program's own way: a page, a PDF in a browser, Word and Writer let another program mark a piece of their text, and then the page is moved to it.
Else a hand does it in pieces: a press where the text begins, the page moved to where it ends, and a press with shift there.
Either way what is marked is read back. When it is not exactly the text that was meant, the marking is taken away and he is told: something else is never left marked.

  span()    which letters of a text are meant. It knows nothing of Windows
  Paper     a text as Windows tells it: finds those letters again, marks them, looks whether they are marked and whether they show
"""
import re
import time

from pc import Trouble

QUOTES = {"'": "['\u2018\u2019\u201a]", '"': '["\u201c\u201d\u201e]', "-": "[-\u2010\u2011\u2013\u2014]"}
PLAIN = str.maketrans("\u2018\u2019\u201a\u201c\u201d\u201e\u2010\u2011\u2013\u2014", "'''\"\"\"----")
WORD = re.compile(r"[^\W_]+(?:['\u2019][^\W_]+)*")
SMALL = set("a an the of in on at to for from by with about and or but is are was were be been it its this that these those how what when where which who why do does did we you they i he she my our your their his her as if not no can could would should will may".split())
MOST = 6                    # so many paragraphs are told when several could be meant
squeezed = lambda t: "".join(re.sub("[\ufffc\u200b\x07]", "", t).split())


class Missing(Trouble):
    """It is not in this text. Perhaps it is in a page inside of this one."""


# ---- which letters ---------------------------------------------------------------
def blocks(text, code=False):
    """Where each paragraph is, without the blanks around it. A PDF ends each line with one sign and a paragraph with another one; in code only an empty line ends it."""
    if code:
        return [m.span() for m in re.finditer(r"\S(?:.*?\S)??(?=\s*(?:\n[ \t]*\n|\Z))", text, re.S)]
    inner = r"(?:[^\r\n]|\r\n(?![\r\n]))" if "\r\n\n" in text else r"[^\r\n]"
    return [m.span() for m in re.finditer(rf"[^\s\ufffc](?:{inner}*[^\s\ufffc])?", text)]


def places(text, words):
    """Where these words stand, with whatever quotes, dashes and spaces the page has there. In any case only when they stand nowhere just so."""
    parts = ["".join(QUOTES.get(x, re.escape(x)) for x in w.translate(PLAIN)) for w in str(words).split()]
    if not parts:
        return []
    want = r"[\s\ufffc\u200b]+".join(parts)
    return [m.span() for m in re.finditer(want, text)] or [m.span() for m in re.finditer(want, text, re.I)]


def stem(word):
    word = word.casefold().replace("\u2019", "'").removesuffix("'s")
    for end in ("ies", "ing", "ed", "es", "s", "e", "y"):
        if word.endswith(end) and len(word) - len(end) > 2:
            return word[:-len(end)]
    return word


def begins(text, a, b):
    said = " ".join(text[a:b].split())
    return '"' + (said if len(said) < 61 else said[:57].rsplit(" ", 1)[0] + "...") + '"'


def short(text, a, b):
    """One short line without a full stop, as a title is, and many another thing."""
    return len(text[a:b].split()) < 9 and text[b - 1] not in ".!?:;,\u2026\"\u201d"


def about(text, topic, code=False, titled=None):
    """The one paragraph that this is about. Where several could be, or none, that is said with how they begin, so that whoever asked can choose by the exact words.
    titled(a, b): is that a title? The program knows. Below the only title that says it stands the text that is meant."""
    want = {stem(w) for w in WORD.findall(topic) if w.casefold() not in SMALL} or {stem(w) for w in WORD.findall(topic)}
    if not want:
        raise Trouble("what is the paragraph about?")
    every = blocks(text, code)
    found = [n for n, x in enumerate(every) if want <= {stem(w) for w in WORD.findall(text[slice(*x)])}]
    heads = [n for n in found if titled and not code and short(text, *every[n]) and titled(*every[n])]
    under = [n + 1 for n in heads if n + 1 < len(every) and not titled(*every[n + 1])]
    bodies = [n for n in found if n not in heads]
    could = sorted({*under, *bodies})
    if len(could) == 1 and (code or could == under or not short(text, *every[could[0]])):
        return every[could[0]]
    if len(could) == 1:                             # perhaps only a title or the name of a link, and nobody can tell
        could += [n for n in (could[0] + 1,) if n < len(every)]
    if could:
        raise Trouble(f"{topic!r}: that could be several places here. They begin with {', '.join(begins(text, *every[n]) for n in could[:MOST])}{' and more' * (len(could) > MOST)}. Mark one by its exact words")
    raise Missing(f"no paragraph here says {topic!r}. Look for the words that it uses")


def span(text, what, to=None, shows=None, code=False, titled=None):
    """(from, to) in this text. what: its exact words, or {"about": topic} for the paragraph about that. to: the words where it ends.
    shows(a, b): is that in sight? Of the same words in several places the only one that he sees is meant."""
    if isinstance(what, dict):
        if not str(what.get("about") or "").strip():
            raise Trouble("what is to be marked: its exact words, or what the paragraph is about")
        return about(text, str(what["about"]), code, titled)

    hits = places(text, what)
    if len(hits) > 1:
        seen = [x for x in hits[:12] if shows and shows(*x)]
        hits = seen if len(seen) == 1 and len(hits) < 13 else hits
    if not hits:
        raise Missing(f"I do not see {str(what)[:60]!r} on this page")
    if len(hits) > 1:
        raise Trouble(f"{str(what)[:60]!r} is there {len(hits)} times. Give more of the words around the right one")
    a, b = hits[0]
    if to and not squeezed(text[a:b]).rstrip(".!?,;:").casefold().endswith(squeezed(str(to)).rstrip(".!?,;:").casefold()):          # else all of it was given already
        # The first place behind the beginning: it ends there, and the same words may come again far below.
        ends = [x for x in places(text, to) if x[0] >= a and x[1] >= b]
        if not ends:
            raise Trouble(f"I do not see {str(to)[:60]!r} after {str(what)[:60]!r}")
        b = ends[0][1]
    return a, b


# ---- as Windows tells it ------------------------------------------------------------
class Paper:
    """The text of a page or a PDF. check() raises when he said stop."""

    def __init__(self, el, check=lambda: None, view=None):
        """view: the page that this one lies in. A PDF is as high as all of its pages, and only a part of it shows."""
        import page
        self.page, self.el, self.check, self.view = page, el, check, view or el
        self.uia = el.GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern)
        self.all = self.uia.DocumentRange
        self.text = self.all.GetText(-1) or ""

    def span(self, what, to=None):
        text = self.page.paragraphs(self.all, raw=self.text)
        if text == self.text or not isinstance(what, dict):
            return span(self.text, what, to, lambda a, b: self.edge(self.part(a, b)), titled=self.titled)
        a, b = span(text, what)                         # Firefox runs its paragraphs together. Which one it is shows with a line for each, and where it is without
        return span(self.text, text[a:b])

    def index(self, part, end):
        to = self.all.Clone()
        to.MoveEndpointByRange(1, part, end)
        return len(to.GetText(-1) or "")

    def part(self, a, b):
        """These letters, for Windows. The words are looked for, because to count from the top takes long on a long page. Chrome gives a place some letters off, so it is measured and put right."""
        text, out = self.text, None
        near = re.match(r"[^\r\n\ufffc]{1,60}", text[a:b])
        if near and near[0].strip():
            nth, left = text.count(near[0], 0, a), self.all.Clone()
            for n in range(nth + 1):
                if n % 20 == 19:
                    self.check()
                out = left.FindText(near[0], False, False)
                if not out:
                    break
                left.MoveEndpointByRange(0, out, 1)
        out = out or self.all.Clone()
        out.MoveEndpointByRange(1, out, 0)
        for end, want in ((0, a), (1, b)):
            for _ in range(16):
                off = want - self.index(out, end)
                if not off or not out.MoveEndpointByUnit(end, 0, off):
                    break
        if (out.GetText(-1) or "") != text[a:b]:
            raise Trouble("I could not find that place in the text again")
        return out

    def titled(self, a, b):
        """Does the page call this a title?"""
        e, way = self.part(a, b).GetEnclosingElement(), self.page.client().ControlViewWalker
        for _ in range(4):
            if not e or e.CurrentControlType == 50030:
                return False
            if e.GetCurrentPropertyValue(self.page.LEVEL) in self.page.HEADINGS:
                return True
            e = way.GetParentElement(e)
        return False

    def marked(self):
        got = self.uia.GetSelection()
        return got.GetElement(0) if got.Length == 1 else None

    def is_marked(self, a, b):
        """Exactly these letters, and here, not the same words somewhere else."""
        got = self.marked()
        if not got or squeezed(got.GetText(-1) or "") != squeezed(self.text[a:b]):
            return False
        head = self.all.Clone()
        head.MoveEndpointByRange(1, got, 0)
        return squeezed(head.GetText(-1) or "")[-80:] == squeezed(self.text[:a])[-80:]

    def frame(self):
        a, b = self.el.CurrentBoundingRectangle, self.view.CurrentBoundingRectangle
        return max(a.left, b.left), max(a.top, b.top), min(a.right, b.right), min(a.bottom, b.bottom)

    def edge(self, part, last=False):
        """The first or the last letter of it, as (left, top, right, bottom) on the screen, or nothing while it is out of sight."""
        v = list(self.letter(part, last).GetBoundingRectangles() or ())
        if len(v) < 4 or v[2] < 1.5 or v[3] < 1.5:
            return None
        x, y, wide, high = v[:4]
        left, top, right, bottom = self.frame()
        return (x, y, x + wide, y + high) if left <= x + wide / 2 <= right and top <= y + high / 2 <= bottom else None

    def letter(self, part, last=False):
        """Its first or its last letter."""
        one = part.Clone()
        one.MoveEndpointByRange(0 if last else 1, part, 1 if last else 0)
        one.MoveEndpointByUnit(0 if last else 1, 0, -1 if last else 1)
        return one

    def bring(self, part, last=False, beside=True):
        """Moves the page until this end shows. Chrome does nothing when the words ask for it, and does it when their paragraph asks."""
        if at := self.edge(part, last):
            return at
        one = self.letter(part, last)
        scroll = self.page.U.IUIAutomationScrollItemPattern
        for way in (lambda: one.GetEnclosingElement().GetCurrentPattern(10017).QueryInterface(scroll).ScrollIntoView(), lambda: one.ScrollIntoView(not last)):
            try:
                way()
            except (self.page.comtypes.COMError, ValueError, AttributeError):
                continue
            if at := self.still(part, last, one):
                return at
        if beside:                                      # a paragraph higher than the window: the page goes to the middle of it. So the one before it is asked, or the one behind
            here = self.index(part, int(last))
            near = [x for x in blocks(self.text) if (x[0] >= here if last else x[1] <= here)]
            if near and self.bring(self.part(*near[0 if last else -1]), not last, False):
                return self.edge(part, last)
        return None

    def still(self, part, last, one, wait=1.2):
        """Where this end is, once it is the same twice: some pages glide there. Nothing once the page has come to rest without it."""
        end, was, rest = time.perf_counter() + wait, None, 0
        while time.perf_counter() < end:
            self.check()
            r = one.GetEnclosingElement().CurrentBoundingRectangle
            now = (r.left, r.top, r.right, r.bottom), self.edge(part, last)
            rest = rest + 1 if now == was else 0
            if rest and now[1] or rest > 8:
                return now[1]
            was = now
            time.sleep(.03)
        return None

    def pressable(self, part, last=False):
        """Does this end of it stand in a link or a button?"""
        e, way = self.letter(part, last).GetEnclosingElement(), self.page.client().ControlViewWalker
        for _ in range(6):
            if not e or e.CurrentControlType == 50030:
                return False
            if e.CurrentControlType not in (50020, 50026, 50025, 50033):            # words, a group, a paragraph of its own kind, an area
                return True
            e = way.GetParentElement(e)
        return False

    def mark(self, a, b, hand=None):
        """Marks these letters and sees that it is so. hand(start, end): presses at the first place and, with shift, at the second; each is a function that says where it is."""
        part = self.part(a, b)
        own = False
        try:
            part.Select()
            own = self.until(a, b)
        except (self.page.comtypes.COMError, ValueError, AttributeError):
            pass
        if not own and hand:
            hand(lambda: self.bring(part), lambda: self.bring(part, True))
            own = self.until(a, b)
        if not own:
            self.clear()
            raise Trouble("I could not mark that text here, so nothing is marked")
        self.bring(part)
        return part

    def until(self, a, b, wait=.6):
        end = time.perf_counter() + wait
        while True:
            self.check()
            if self.is_marked(a, b):
                return True
            if time.perf_counter() > end:
                return False
            time.sleep(.03)

    def clear(self):
        """Nothing stays marked that nobody asked for."""
        got = self.marked()
        if got and got.GetText(1):
            got.MoveEndpointByRange(1, got, 0)
            got.Select()


def papers(doc, check=lambda: None):
    """The page, and the pages that lie in it: frames, and the PDF in a browser's own viewer. The deepest come first."""
    import page
    main, out = Paper(doc, check), []
    found = doc.FindAll(4, page.client().CreatePropertyCondition(page.KIND, 50030))
    for i in range(min(found.Length, 40)):
        check()
        try:
            r = (e := found.GetElement(i)).CurrentBoundingRectangle
            if r.right - r.left > 40 and r.bottom - r.top > 20:
                out.append(Paper(e, check, doc))
        except (page.comtypes.COMError, ValueError, AttributeError):
            continue
    return main, out[::-1]


def find(doc, what, to=None, check=lambda: None):
    """(paper, from, to): in which page it is, and where."""
    main, inner = papers(doc, check)
    try:
        a, b = main.span(what, to)
    except Missing:
        a = None
        inner = [x for x in inner if squeezed(x.text) != squeezed(main.text)]
        hits, texts = [], set()
        for x in inner:
            try:
                got = x.span(what, to)
            except Missing:
                continue
            if x.text[got[0]:got[1]] and not any(squeezed(x.text) in t for t in texts):          # a page around the deepest one tells its words once more
                hits.append((x, *got))
            texts.add(squeezed(x.text))
        inside = [h for h in hits if not any(h is not o and squeezed(o[0].text) in squeezed(h[0].text) for o in hits)]
        if len(inside) == 1:
            return inside[0]
        if inside:
            raise Trouble(f"that is there {len(inside)} times. Give more of the words around the right one") from None
        raise
    for x in inner:                                     # the page tells the words of a frame as its own, but only the frame can mark them
        try:
            return x, *span(x.text, main.text[a:b])
        except Trouble:
            continue
    return main, a, b
