"""On web pages: find words anywhere on the page, also one that goes on for ever, turn down cookie notices, close popups, zoom,
and find the tab with the invoice when no tab's name says invoice."""
import json
import re
import time
from collections import namedtuple

import manytabs
import overlay
import page as pages
import reflex
import undo
import words
from pilot import Unsure, secret
from page import comtypes                   # through there, because it first says how this program uses threads
from pc import Trouble
from reflex import number, tab_with

BROWSER = r"(?:on|in) (?:this|the)(?: whole| entire)? (?:page|article|tab|document|thread)"
THING = r"(?P<how>(?:the )?(?:words?|text|phrase|part|section|bit|heading|place)(?: (?:about|on|with|called|where it says|that says))? )?"
HERE = [re.compile(x) for x in (            # with "on this page" there is no doubt what he means
    rf"(?:find|look for|search for|locate|jump to|go to|scroll(?: down| up)? to) {THING}(?P<w>.+?) {BROWSER}(?: please| for me)*", rf"(?:(?:find|search|look) {BROWSER}|search (?:this|the) (?:page|article|document)) for {THING}(?P<w>.+?)(?: please| for me)*")]
PHRASE = re.compile(r"(?:words?|text|phrase|says) $")              # he gives the words themselves, not what they are about
NOT = {"no", "not", "non", "nie", "ne", "ni", "ej", "pas", "\u043d\u0435", "\u043d\u0438"}          # with one of these the others mean the opposite
LETTER = r"[^\W\u0e00-\u0eff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]"          # or a number. In Thai, Japanese, Chinese and Korean a word can go on without being another one
FIND = [re.compile(x) for x in (
    rf"(?:scroll|keep scrolling|go)(?: down| up)?(?: the page)?(?: until| till) (?:you|i|we) (?:see|find|get to|reach|hit|can see) {THING}(?P<w>.+)",
    rf"scroll(?: down| up| back)*(?: all the way)? to {THING}(?P<w>.+)", r"(?:control|ctrl) f (?P<w>.+)")]
NEXT = re.compile(r"(?:(?:find|go to|show me|show) )?(?:the )?(next|previous) (?:one|match|place|mention|hit)|(?:find|show me) (?:the )?(next|previous)(?: one)?")
COOKIES = re.compile(r"(?:(?:reject|decline|refuse|deny|turn down|say no to|get rid of|close|dismiss|clear|remove|no)(?: to)?(?: all)?(?: of)?(?: the| these| this| those| that| their| your)?(?: annoying| stupid| damn| fucking)?(?: optional| tracking)? "
                     r"cookies?(?: (?:banner|notice|popup|pop up|thing|message|wall|window))?)")
POPUP = re.compile(r"(?:get rid of|close|dismiss|clear|exit)(?: out of)?(?: the| this| that)?(?: annoying| stupid| damn| fucking)? (?:popup|pop up|overlay|newsletter(?: thing| popup| pop up)?|banner)")
ZOOM = re.compile(r"(?:zoom|make (?:the (?:text|page|font|site|website)|this (?:text|page|site|website))(?= bigger| larger| smaller))(?: the page| this page| it)?(?: (?P<a>in|out|bigger|larger|smaller))?(?: (?:a (?:little|bit)(?: more)?|a little bit(?: more)?|some more|more|again))?(?: (?:to|at) (?P<b>[\w ]+?)(?: percent)?)?|"
                  r"(?:reset|undo) (?:the )?zoom|(?P<c>normal|default) zoom")
TAB = re.compile(r"(?:(?:go|switch|get|jump|take me|bring me)(?: back)?(?: over)? to|open|show(?: me)?|find(?: me)?|bring up|pull up|where is|where'?s|which is) (?:the|that|my) (?:other )?tab (?:with|about|for|of|on|where|that has|that says|that mentions|containing|called|that's|that is)"
                 r"(?: (?:the|my|a|an|some|that|his|her))? (?P<w>.+)|(?:which|what) tab (?:is(?: (?:showing|displaying|about|called))?|has|mentions|says|shows|displays)(?: (?:the|my|a|an))? (?P<x>.+)")
# "Which tab is the invoice on", "the tab where the invoice is": the end is no word to look for
PLACED = re.compile(r"(?:which|what) tab is (?:the|my) (?P<x>.+) (?:on|in)|(?:(?:go|switch|get|jump|take me)(?: back)? to|open|show me|find) the tab (?:where (?:the|my) (?P<w>.+) is|(?:the|my) (?P<z>.+) is (?:on|in))")
SOUND = re.compile(r"(?:playing|making)(?: (?:the|some|a|all the|all that|all this|that|this))?(?: (?:noise|sound|music|audio|song|video))?|noise|sound|music|noisy|loud")
EDGES = {"top", "bottom", "end", "start", "beginning", "next", "left", "right", "far left", "far right", "very left", "very right"}
SPREAD, TRIES, LOOK = 25, 60, 20            # seconds an endless page may take, how often it is asked for more, and seconds for looking into tabs
ZOOMS = (25, 33, 50, 67, 75, 80, 90, 100, 110, 125, 150, 175, 200, 250, 300, 400, 500)
Last = namedtuple("Last", "window url text at when exact", defaults=(False,))


def said_in(row):
    return " ".join(words.clean(row["label"]))


def rank(row, want):
    """A heading of exactly these words comes first, then whatever else has just them, such as the link in the table of contents, then a heading with them, and then the order of the page."""
    name = re.sub(r"^(?:\d+ )+|(?: \d+)+$", "", said_in(row))
    return (0 if row["heading"] else .5) if want in (name, said_in(row)) else 1 if row["heading"] and re.search(rf"\b{re.escape(want)}", name) else 2


def goes_on(a, b):
    """Is b, the next piece of the page, in the same sentence as a? Then it stands right behind it, or on the next line."""
    (start, top, right, end), (left, first, side, last), name = a["at"], b["at"], b["label"]
    line = min(end - top, last - first, 40)
    if first < end - 3 and start - side >= line:
        return False                            # a different column to the left on the same line
    if first >= end - 3 and last - first < 1.5 * line and right + 1.3 * (side - left) * len(name.split()[0]) / len(name) < side:
        return False                            # there was room for its first word behind a, so it begins a line of its own: "No" above "Refunds available"
    return left - right < line and max(first - end, top - last) < .75 * line


def phrase(rows, want, tokens):
    """The pieces in which these very words begin, in this order, when a link or a bold word cuts the sentence. rows: all of the page, from its top to its end."""
    pieces, out, want = [], [], want.split()
    for r in rows:                              # a link and the words in it are one piece
        if (said := tokens(r)) and not (pieces and pages.inside(r["at"], pieces[-1][0]["at"]) and " ".join(said) in " ".join(pieces[-1][1])):
            pieces.append((r, said))
    for n, (r, said) in enumerate(pieces):
        if f" {' '.join(want)} " in f" {' '.join(said)} ":
            out.append(r)
            continue
        for had in range(1, len(want)):
            if said[-had:] != want[:had]:
                continue
            left, last = want[had:], r
            for x, more in pieces[n + 1:n + len(want)]:
                tail = more[:len(left)]
                if len(tail) == len(left) and left[-1].isalpha() and left[-1] not in NOT and tail[-1] == left[-1] + "s":
                    tail[-1] = left[-1]
                if not goes_on(last, x) or tail != left[:len(more)]:
                    break
                left, last = left[len(more):], x
                if not left:
                    break
            if not left:
                out.append(r)
                break
    return out


def places(page, text, exact=False):
    """Everywhere on the whole page where these words are, not only what is visible: the best place first. exact: only as he said them, nothing that is merely about the same."""
    a = pages.client()
    if not page.doc:
        page.steady()
    if not page.doc:
        return []
    known = pages.Known.of(page.at["window_id"])

    def rows(kinds):
        out = []
        for r in pages.rows_of(page.doc.FindAllBuildCache(4, kinds, a.wanted), known, True):
            b = r["at"]
            if r["role"] != "Group" and not r["is_password"] and (b[2] - b[0]) * (b[3] - b[1]) > 60:
                out.append(r)
        return out

    def ask(what):
        out = rows(a.CreateAndCondition(a.CreatePropertyConditionEx(pages.NAME, what, 3), a.kinds))         # 3: any part of the name, whatever its capitals
        # a link and the words in it are one place, and stand beside each other here
        return [r for n, r in enumerate(out) if not any(m != n and pages.inside(r["at"], out[m]["at"]) and (out[m]["at"] != r["at"] or m < n) for m in range(max(0, n - 6), min(len(out), n + 7)))]
    want = " ".join(words.clean(text))
    first, last = (LETTER if exact or x in NOT else r"\d" for x in (want.split(" ")[0], want.split(" ")[-1]))
    # Keep each decimal together when looking for a whole number. An explicitly
    # spoken decimal has already been split into adjacent numbers by clean().
    whole_number = re.search(r"\b\d+\b", want) and not re.search(r"\d \d", want)

    def tokens(row):
        if not whole_number:
            return words.clean(row["label"])
        parts = re.split(r"(\d+(?:[.,]\d+)+)", row["label"])
        return [word for i, part in enumerate(parts) for word in ([part] if i % 2 else words.clean(part))]

    # A list of trades is often headed "Transactions" or "Txns". "Trade" is the button to make one.
    alternatives = () if exact else ("transactions", "txns") if want == "trades" else (want.removesuffix("s"),)
    for what in dict.fromkeys((text, want, *alternatives)):
        hits = ask(what) if len(what) > 1 else []
        if what not in (text, want) and " " not in want:
            hits = [r for r in hits if what in words.clean(r["label"])]     # looking for a singular, not part of another word
            if want == "trades":
                hits.sort(key=lambda r: r["role"] == "Text")                 # a section tab before a counter
        if " " in want or want in NOT:                         # "available refunds" is not in "unavailable refunds", "gate 5" not in "Gate 50" and "no lessons" not in "Piano lessons"
            plural = "" if want.split()[-1] in NOT else r"(?:(?<=[^\W\d])s)?"
            same = re.compile(rf"(?:(?<!{first})|(?!{first})){re.escape(what.casefold())}{plural}(?:(?<!{last})|(?!{last}))")
            if whole_number:
                same = re.compile(r"(?<!\d[.,])" + same.pattern + r"(?![.,]\d)")
            hits = [r for r in hits if same.search(r["label"].casefold())]
        if hits:
            if exact and " " in want:
                # A complete label wins, but "next one" can also be split by a link.
                # Only read the whole page if a word also occurs outside those hits.
                boxes = {r["at"] for r in hits}
                if any(r["at"] not in boxes for r in ask(max(want.split(), key=len))):
                    hits.extend(r for r in phrase(rows(a.kinds), want, tokens) if r["at"] not in boxes)
            for n, r in enumerate(hits):        # what is a heading has to be asked one by one
                r["heading"] = n < 80 and "level=" in (r["el"].CurrentAriaProperties or "") and (r["el"].CurrentAriaRole or "").casefold() not in ("listitem", "treeitem")      # a line of a list has a level as well
            return sorted(hits, key=lambda r: rank(r, want))
    # the words may stand partly inside a link: then several pieces beside each other hold them
    each = [x for x in want.split() if len(x) > 2 or x.isdecimal()]
    if exact or NOT.intersection(want.split()):         # "no refunds available" is not "Refunds available"
        return phrase(rows(a.kinds), want, tokens) if " " in want and all(ask(x) for x in each) else []
    if len(each) > 1:
        piles = [[r for r in ask(x) if not x.isdecimal() or x in tokens(r)] for x in each]        # 5 is not in 15
        if all(piles):
            near = lambda r, pile: any(abs(o["at"][1] - r["at"][1]) < 60 for o in pile)
            return [r for r in piles[0] if all(near(r, pile) for pile in piles[1:])]
    return []


def seen(page, row):
    """Bring this place to the middle of the page, and make sure that it is there."""
    def place():
        tab, doc = selected(page), page.which()
        if not doc or (page.tabs and tab is None):
            raise Trouble("I cannot tell which page that is")
        return page.at["window_id"], tab, page.url, doc

    el, number, role, label = row["el"], row.get("id"), row["role"], row["label"]
    try:
        before, runtime = place(), tuple(el.GetRuntimeId() or ())
        if number is None or not runtime:
            raise Trouble("I cannot tell which place that is")
        p = el.GetCurrentPattern(10017)
        if p:
            p.QueryInterface(pages.U.IUIAutomationScrollItemPattern).ScrollIntoView()
        end = time.perf_counter() + 1.5
        while time.perf_counter() < end:            # some pages glide there
            time.sleep(.06)
            was = pages.box_of(el)
            time.sleep(.06)
            if el.CurrentIsOffscreen or pages.box_of(el) != was:
                continue
            page.steady()
            if place() != before:
                raise Trouble("the page changed while I was scrolling")
            # A detached element can still give its old box. Look it up on the page again.
            matches = [r for r in page.body if r["id"] == number]
            if not matches:                        # tidy drops text repeated by its containing link
                found = pages.asked(page.at["window_id"], page.doc, "showing")
                matches = [r for r in pages.rows_of(found, page.known_page, True) if r["id"] == number]
            if len(matches) != 1:
                break
            now = matches[0]
            if now["role"] != role or now["label"] != label or now.get("is_password"):
                break
            el = now["el"]
            if tuple(el.GetRuntimeId() or ()) != runtime:
                break
            if not el.CurrentIsOffscreen and pages.box_of(el) == was:
                return was
    except (comtypes.COMError, ValueError, AttributeError):
        pass
    raise Trouble("I could not verify that the page still shows those words")


def selected(page):
    """The tab shown on this read, only when the browser points to just one."""
    ids = [t["id"] for t in getattr(page, "tabs", ()) or () if t.get("selected")]
    return ids[0] if len(ids) == 1 else None


def ready_rows(page):
    """Visible page content, without private fields, browser prompts or a page still loading."""
    rows = [r for r in page.body if r.get("web", True) and not r.get("win") and not r.get("secret") and not secret(r, page)]
    return [] if overlay.waiting(rows) else rows


def cookie_place(page):
    tab = selected(page)
    if hasattr(page, "tabs") and (tab is None or not page.url or not getattr(page, "doc", True)):
        raise Trouble("I cannot tell which page the cookie notice is on")
    return page.url, tab


def cookie_buttons(found):
    return {kind: (row["id"], row["role"], row["label"]) for kind, row in found.items()}


class Surf:
    DO, WHOLE = {"web"}, True               # quick() gets his words as they came, because "on this page" matters here
    SHORT = '''web: {"do":"web","act":"no cookies"} or "close popup". {"do":"web","act":"zoom","to":"in"} or out. {"do":"web","act":"tab","text":"invoice"} the tab with this on its page.'''
    WHEN = re.compile(r"(?i)\b(?:clos|shut|get rid|kill)\w*\b.*\btabs\b")          # his words that need all of PROMPT at once: closing the others is told there
    PROMPT = """
    {"do":"web","act":"tab","text":"invoice"}     the open tab with this on its page, when no tab's name says so.
    {"do":"web","act":"close tabs","of":"duplicates"}     or of a site, "youtube": he sees the list and says yes there, so do not ask yourself.
    {"do":"web","act":"no cookies"}     turns down a cookie notice. Also "close popup", and zoom with "to":"in", "out" or 150."""

    def __init__(self, host):
        self.host, self.last, self.where, self.kept = host, None, "", False

    def check(self):
        self.host.terppilot.check()

    def quick(self, said, window):
        if not (window is not None and hasattr(window, "tap") and str(window.app).casefold() in reflex.BROWSERS) or len(said) > 90 or reflex.JOINED.search(said.casefold()):
            return None
        whole, text = reflex.START.sub("", " ".join(words.clean(reflex.thanked(said))) + " ").strip(), reflex.plain(said)
        go = lambda act, **more: dict(do="web", act=act, **more)
        if COOKIES.fullmatch(text):
            return go("no cookies")
        if POPUP.fullmatch(text):
            return go("close popup")
        m = ZOOM.fullmatch(text)
        if m and (m[0] != "zoom" and not (m["b"] and number(m["b"]) is None and not re.fullmatch(r"[1-5]\d\d", m["b"]))):
            return go("zoom", to=m["b"] or {"bigger": "in", "larger": "in", "smaller": "out"}.get(m["a"], m["a"]) or "normal")
        if of := manytabs.meant(text):
            return go("close tabs", of=of, more=True)
        m = PLACED.fullmatch(text) or TAB.fullmatch(text)
        if m:
            return go("tab", text=m.groupdict().get("z") or m.groupdict().get("w") or m["x"])
        m = NEXT.fullmatch(text)
        if m and self.last and self.last.window == window.at["window_id"] and time.time() - self.last.when < 180:
            return go("find", text=self.last.text, step=-1 if "previous" in m[0] else 1, **({"exact": True} if self.last.exact else {}))
        sure = next((m for rule in HERE for m in [rule.fullmatch(whole)] if m), None)
        m = sure or not reflex.ALL_LATER.search(said) and next((m for rule in FIND for m in [rule.fullmatch(text)] if m), None)
        exact = m and (PHRASE.search(m.groupdict().get("how") or "") or re.match("where it says ", m["w"]))          # then "any" and "section" are his words too
        what = re.sub(rf"^(?:the|a|an{'' if exact else '|some|any'}|where it says) ", "", m["w"]) if m else ""
        if not exact or exact[0] in ("text ", "word "):         # "the text formatting section" is a part of the page
            what = re.sub(r" (?:section|part|heading)$", "", what)
        if not exact and not sure and text.startswith("scroll ") and what in ("topic", "section", "heading", "part", "paragraph"):
            return None                         # no words saying which part; not a search for the word “section”
        if what and what not in EDGES and what not in reflex.IT and what.split()[-1] not in reflex.UNFINISHED and len(what.split()) <= 6 + bool(exact) and not re.match(r"(?:about|where|when|how|what|who|why)\b", what):
            return go("find", text=what, brief=True, **({} if sure else dict(loose=True)), **({"exact": True} if exact and " " in what else {}))
        return None

    def serve(self, step, window):
        act = str(step.get("act") or "").replace("_", " ")
        if window is None or not hasattr(window, "tap"):
            raise Trouble("there is no web page in front")
        if act == "find":
            return self.find(step, window)
        if act == "tab":
            was = undo.spot(window)
            self.tab(str(step.get("text") or ""), window)
            return undo.went(self.host.terppilot, self.host.desktop, was)
        if act == "close tabs":
            of = " ".join(str(step.get("of") or "").casefold().split())
            if of != "duplicates" and not (of in reflex.SITES and of in reflex.HOMES):
                raise Unsure('"of" is "duplicates" or the name of a well-known site. Other tabs are closed one at a time')
            return manytabs.Closer(self, window).run(of)
        if act in ("no cookies", "close popup"):
            return self.away(window, act == "no cookies")
        if act == "zoom":
            return self.zoom(window, step.get("to"))
        raise Trouble(f"there is no web step {act!r}")

    # ---- words on the page ------------------------------------------------
    def find(self, step, page):
        text = " ".join(str(step.get("text") or "").split())[:120]
        if not text:
            raise Trouble("say what to look for")
        page.steady()
        exact = bool(step.get("exact"))
        hits = places(page, text, exact) or self.further(page, text, 6 if step.get("loose") else SPREAD, exact)      # when it may not be meant like that, the brain should not wait long
        if not hits:
            raise (Unsure if step.get("loose") else Trouble)(f"{text!r} is not on this page")
        way, last, at = step.get("step"), self.last, 0
        if way and last and last.text == text and last.url == page.url:
            at = (last.at + way) % len(hits)
        self.check()
        box = seen(page, hits[at])
        self.last = Last(page.at["window_id"], page.url, text, at, time.time(), exact)
        self.where = " ".join(hits[at]["label"].split())[:80]
        self.host.terppilot.touch(dict(at=box))
        if step.get("brief") or way:
            return f"{at + 1} of {len(hits)} places. Say next one for the next" if len(hits) > 1 and not way else None
        near = [r["label"] for r in page.body if r["role"] == "Text" and r["at"][1] >= box[1] - 4]
        return f"Showing {text!r}, {at + 1} of {len(hits)} places on the page. There it says: {' '.join(near)[:900]}"

    def further(self, page, text, most, exact=False):
        """A page that loads more when its end comes up: go on until the words come, or nothing more does. Then back to where he was."""
        try:
            p = pages.scrolling(page.doc)
            now = lambda: (p.CurrentVerticalScrollPercent, p.CurrentVerticalViewSize)
            start, view = now()
            if start < 0:
                return []
            end, tries = time.perf_counter() + most, 0
            while time.perf_counter() < end and tries < TRIES:
                self.check()
                tries += 1
                size = now()[1]                 # the next rows can arrive during the scroll itself
                p.SetScrollPercent(-1, 100)
                wait = time.perf_counter() + 1.6
                while now()[1] >= size - .001 and time.perf_counter() < wait:
                    time.sleep(.05)
                if now()[1] >= size - .001:
                    break                       # that was all of it
                hits = places(page, text, exact)
                if hits:
                    return hits
            now_view = now()[1]                 # the same place is a smaller share of a longer page
            p.SetScrollPercent(-1, max(0, min(100, start * (100 - view) / view * now_view / max(.5, 100 - now_view))))
        except (comtypes.COMError, ValueError, AttributeError, ZeroDivisionError):
            pass
        return []

    # ---- tabs -------------------------------------------------------------
    def tab(self, text, page):
        want, desk, known = " ".join(words.clean(text)), self.host.desktop, page.glance().tabs
        seen_at = getattr(desk, "seen", {})
        if not want or not known:
            raise Unsure("there are no tabs here")
        here = next((t for t in known if t["selected"]), None)
        loud = [t for t in known if pages.makes_sound(t["el"])] if SOUND.fullmatch(want) else []
        hit = loud[0] if len(loud) == 1 else tab_with(want, known, seen_at)
        if not hit and not SOUND.fullmatch(want):
            far = desk.elsewhere(lambda found: tab_with(want, found, seen_at), page.at["window_id"])
            if far:
                self.host.terppilot.window = desk.tab(far[0], far[1]["id"], page, stay=False)
                self.where = far[1]["label"][:80]
                return None
        if SOUND.fullmatch(want) and not hit:
            raise Trouble("no tab is making sound right now" if not loud else f"{len(loud)} tabs are making sound: " + ", ".join(repr(t["label"][:40]) for t in loud[:4]))
        if hit:
            self.show(page, hit)
            self.where = hit["label"][:80]
            return None
        if set(want.split()) - reflex.SMALL <= reflex.MAIL:         # those words are on every page with a box for an address
            raise Trouble("none of your tabs is your mail")
        # no name says it, so look into them, the ones he used last first
        rest = sorted((t for t in known if t is not here), key=lambda t: -seen_at.get(reflex.bare(t["label"]), 0))
        began, looked = time.perf_counter(), 0
        for t in ([here] if here else []) + rest:
            self.check()
            if time.perf_counter() - began > LOOK:
                break
            looked += 1
            if t is not here:
                try:
                    self.show(page, t)
                    self.there(page, t["id"])
                except (pages.Stop, comtypes.COMError):
                    continue
            try:
                hits = places(page, want)
            except comtypes.COMError:           # it was put in the place of another page at that very moment, as a tab that slept is: once more, and then the others can still have it
                try:
                    self.there(page, t["id"])
                    hits = places(page, want)
                except (pages.Stop, comtypes.COMError):
                    continue
            if hits:
                box = seen(page, hits[0])
                self.where = t["label"][:80]
                self.last = Last(page.at["window_id"], page.url, want, 0, time.time())
                self.host.terppilot.touch(dict(at=box))
                return None
        if here:
            self.show(page, here)
        raise Trouble(f"{text!r} is on none of the {looked} tabs" + (f" I looked into, of {len(known)}" if looked < len(known) else ""))

    def there(self, page, tab=None):
        """Wait for two matching reads of the tab just selected. Closer calls this straight after show."""
        if tab is None:
            tab = selected(page)               # the last glance in show, before refreshing anything
        end, last = time.perf_counter() + 1.5, None
        while time.perf_counter() < end:
            self.check()
            page.steady()                      # even when the previous tab left no document
            self.check()
            if tab is None or selected(page) != tab:
                raise pages.Stop("the selected tab changed")
            rows = ready_rows(page) if page.doc else []
            # A field's name can repeat its value. Keep only a fingerprint between reads.
            now = hash(tuple((r["role"], "" if r["role"] in ("Edit", "ComboBox", "Spinner") else r["label"], r.get("enabled")) for r in rows)) if rows else None
            left = end - time.perf_counter()
            if left <= 0:
                break
            if now is not None and now == last:
                return
            last = now
            time.sleep(min(.08, left))
        self.check()
        raise pages.Stop("its page did not come up")

    def show(self, page, tab):
        page.click(tab)
        end = time.perf_counter() + 3
        slid = end - 2
        while time.perf_counter() < end:
            if any(t["selected"] and t["id"] == tab["id"] for t in page.glance().tabs):
                return
            if slid and time.perf_counter() > slid:         # the row moved under the press, see tab() in desktop.py
                slid = page.select(tab)
            time.sleep(.03)
        raise pages.Stop(f"the tab {tab['label'][:60]!r} did not come up")

    # ---- what lies over the page --------------------------------------------
    def reread_notice(self, page, before, panel=None):
        self.check()
        page.steady()
        self.check()
        if cookie_place(page) != before:
            raise Trouble("the page with the cookie notice changed")
        found = overlay.notice(page.body, page.url) or {}
        if panel and cookie_buttons(found) != panel:
            raise Trouble("the cookie settings changed, so I left them alone")
        return found

    def away(self, page, cookies):
        self.where, self.kept = "", False
        self.check()
        page.read()
        self.check()
        found = overlay.notice(page.body, page.url) or {}
        if not cookies and not found.get("yes") and not found.get("no"):
            found = {}                          # only something to save: that can be his own settings, and "close this" is no word for switching them off
        if not found:
            pressed = page.clear_way() if not cookies else None
            if pressed:
                self.where = pressed
                return None
            if cookies:
                raise Trouble("there is no cookie notice on this page")
            raise Unsure("nothing here has a button that closes it")
        before = cookie_place(page)
        no = found.get("no")
        if not no and found.get("more") and not (found.get("save") and any(map(overlay.switch, page.body))):        # the no is one step further in
            self.pressed(page, found["more"], before=before)
            end = time.perf_counter() + 4
            while time.perf_counter() < end:
                time.sleep(.1)
                now = self.reread_notice(page, before)
                if now.get("no") or now.get("save"):
                    time.sleep(.2)              # it may still be sliding in
                    found = self.reread_notice(page, before)
                    no = found.get("no")
                    break
            else:
                raise Trouble("the cookie settings did not come up")
        no = no or self.switched_off(page, found, before) or found.get("close")
        if not no:
            raise Trouble("this cookie notice only lets you accept" + (" or pay" if overlay.paid(page.body) else "") + ", so I left it alone")
        reject, original, panel = overlay.kind(no["label"]) == "no", cookie_buttons(found), None
        on = overlay.optional(page.body, found["save"]) if reject and found.get("save") else []
        active = {(r["id"], r["label"]) for r in on or () if r["selected"]}
        for again in (True, False):
            self.kept = self.kept or overlay.claims(page.body)
            self.pressed(page, no, ", with everything optional switched off", before=before, panel=panel)
            end, clear = time.perf_counter() + 2.5, False
            while time.perf_counter() < end:
                time.sleep(.06)
                found = self.reread_notice(page, before)
                # Buttons can disappear for a read, or be disabled while the settings are drawn.
                rows = ready_rows(page)
                still_notice = found or overlay.notice([dict(r, enabled=True) if r.get("enabled") is False else r for r in rows], page.url)
                gone = not still_notice and no["id"] not in page.rows and bool(rows)
                if gone and clear:
                    self.where = no["label"]
                    return None
                clear = gone
                if not (again and reject and found.get("save") and rows):
                    continue
                if set(found) == {"save"}:
                    panel = cookie_buttons(found)
                    no = self.switched_off(page, found, before, panel)
                    break
                # On some settings pages Reject itself turns off the switches. Only save that verified change on the same panel.
                if active and cookie_buttons(found) == original and overlay.optional(page.body, found["save"]) == []:
                    if active <= {(r["id"], r["label"]) for r in rows if overlay.switch(r) and r["selected"] is False}:
                        panel, no = original, found["save"]
                        break
            else:
                break
            if not no:
                break
        raise Trouble("the cookie notice is still there")

    def pressed(self, page, row, more="", *, save=None, before=None, panel=None):
        """Presses one button of the notice, as long as it is the one that was read: while a page loads, the same button can get other words."""
        self.check()
        row = dict(row)
        before = before or cookie_place(page)

        def same(now):
            if not now or not now["enabled"] or cookie_place(page) != before or any(now.get(k) != row.get(k) for k in ("role", "label", "value", "web", "selected", "hint")) or page.named(now) != row["label"]:
                raise Trouble("the cookie notice changed, so I left it alone")
            return now

        further = row["id"] not in page.rows
        try:
            same(page.rows.setdefault(row["id"], dict(row)))    # ask about an offscreen switch like any other
            what = self.host.terppilot.risk(dict(do="click", id=row["id"]), page)
        finally:
            if further:
                page.rows.pop(row["id"], None)
        if what and not self.host.approve(what + more):
            raise Trouble("I left the cookie notice as it is")
        found = self.reread_notice(page, before, panel)
        rows = self.whole(page) if further or save else page.body
        matches = [r for r in rows if r.get("id") == row["id"]]
        now = same(matches[0] if len(matches) == 1 else None)
        if not further:
            same(page.rows.get(row["id"]))
        if save:
            if now not in (overlay.optional(rows, save) or ()):
                raise Trouble("the optional cookie switches changed, so I left the notice open")
        elif not any(r["id"] == row["id"] for r in found.values()):
            raise Trouble("the button no longer belongs to the cookie notice, so I left it alone")
        if overlay.kind(row["label"]) == "save" and self.still_on(page, row):
            raise Trouble("an optional cookie switch came on, so I left the notice open")
        self.check()
        page.click(same(now), notice=True)

    @staticmethod
    def whole(page):
        """What is on the page, also what one has to scroll to."""
        a = pages.client()
        return pages.rows_of(page.doc.FindAllBuildCache(4, a.kinds, a.wanted), pages.Known.of(page.at["window_id"]), True)

    def still_on(self, page, save):
        """The optional switches of the notice that are on. If it cannot be told which ones are its own, nothing is touched."""
        self.check()
        on = overlay.optional(self.whole(page), save)
        if on is None:
            raise Trouble("I cannot tell which switches belong to this cookie notice, so I left it open")
        return on

    def switched_off(self, page, found, before, panel=None):
        """Everything optional off, then the button that keeps it so."""
        save = found.get("save")
        for _ in range(40 if save else 0):
            on = self.still_on(page, save)
            if not on:
                self.reread_notice(page, before, panel)
                return save                # keep the words we saw, even if the page reuses the button
            self.pressed(page, on[0], save=save, before=before, panel=panel)
            end = time.perf_counter() + .8
            while (still := any(r["id"] == on[0]["id"] for r in self.still_on(page, save))) and time.perf_counter() < end:
                time.sleep(.04)
            if still:
                raise Trouble(f"{on[0]['label'][:60]!r} does not let itself be switched off, so I left the notice open")
        return None

    # ---- size ---------------------------------------------------------------
    def level(self, page):
        """The browser says how far it is zoomed, beside the address, as soon as that is not the usual size."""
        a = pages.client()
        sign = a.CreateOrCondition(a.CreatePropertyCondition(pages.CLASS, "PageActionView"), a.CreatePropertyCondition(pages.CLASS, "ZoomView"))        # the second one is its name in browsers made from a Chrome of 2025 or older
        there = a.CreatePropertyCondition(pages.AUTO, "urlbar-zoom-button") if page.fox else a.CreateAndCondition(a.CreatePropertyConditionEx(pages.NAME, "%", 2), sign)
        e = a.ElementFromHandle(page.at["window_id"]).FindFirst(4, there)
        m = e and re.search(r"(\d+)\s?%|%\s?(\d+)", e.CurrentName or "")           # in German, French and Spanish a space that does not break stands between, and in Turkish the sign comes first
        return int(m[1] or m[2]) if m else None

    def notch(self, page, way):
        """One turn of the wheel with ctrl held, over the middle of the page, for this window only."""
        x, y = pages.native.free(page.at["window_id"], pages.box_of(page.doc), .5)
        pages.u.PostMessageW(page.at["window_id"], 0x20A, (120 if way > 0 else -120) << 16 & 0xFFFFFFFF | 8, (y & 0xFFFF) << 16 | x & 0xFFFF)

    def zoom(self, page, to):
        to = str(to or "in").strip().rstrip("%").casefold()
        size = to if to in ("in", "out", "normal") else int(to) if to.isdigit() else number(to)
        if size is None:
            raise Trouble("zoom goes in, out, normal, or to a percentage")
        if not page.doc:                        # a short command comes before anything was read
            page.steady()
        if not page.doc:
            raise Trouble("there is no page to zoom here")
        if page.vivaldi:                        # it does not say its size the way Chrome does
            raise Unsure("Vivaldi does not say how far it is zoomed, so nothing was done. Press its own keys instead: ctrl+plus, ctrl+minus, or ctrl+0 for the normal size")

        def shows(test, wait):
            end = time.perf_counter() + wait
            while not (ok := test(self.level(page))) and time.perf_counter() < end:
                time.sleep(.05)
            self.where = f"{self.level(page) or 100} percent"
            return ok
        if page.fox:
            return self.by_keys(page, size, shows)

        def at():
            now = self.level(page) or 100       # asked once: it searches the whole window
            return ZOOMS.index(min(ZOOMS, key=lambda z: abs(z - now)))
        was, before = at(), self.level(page) or 100
        want = was + (1 if size == "in" else -1) if size in ("in", "out") else ZOOMS.index(min(ZOOMS, key=lambda z: abs(z - (100 if size == "normal" else size))))
        if not 0 <= want < len(ZOOMS):
            raise Trouble("it does not go any further")
        for keys in (False, True, False):       # a page he has not clicked in yet hears no keys, and a map keeps the wheel for itself
            steps = want - at()
            for _ in range(abs(steps)):
                page.chord("ctrl+plus" if steps > 0 else "ctrl+minus") if keys else self.notch(page, steps)
                time.sleep(.02)
            if shows(lambda now: (now or 100) == ZOOMS[want], .8):
                return undo.setting(self.host, "setting", "the zoom", before, lambda: self.level(page) or 100, lambda old: self.zoom(page, old)) and None
        if size in ("in", "out") and at() == was:
            raise Unsure("the page did not change its size")        # a drawing board, perhaps, that zooms by itself
        raise Trouble("the page did not change its size")

    def by_keys(self, page, size, shows):
        """Firefox has steps of its own, other ones in each version, and does not hear the wheel of a window that is not in front. So one key after the other, until it is there."""
        now = lambda: self.level(page) or 100
        before = last = now()
        want = {"in": 501, "out": 0, "normal": 100}.get(size, size)
        for _ in range(1 if size in ("in", "out") else 40):
            up = want > last
            if want == last:
                break
            page.chord("ctrl+plus" if up else "ctrl+minus")
            if not shows(lambda size: (size or 100) != last, .8):
                break                           # as far as it goes, or the page kept the key for itself
            gone, last = last, now()
            if min(gone, last) < want < max(gone, last):
                if abs(gone - want) < abs(last - want):
                    page.chord("ctrl+minus" if up else "ctrl+plus")
                    shows(lambda size: (size or 100) == gone, .8)
                break
        if now() == before != want:
            raise (Unsure if size in ("in", "out") else Trouble)("the page did not change its size")
        return undo.setting(self.host, "setting", "the zoom", before, now, lambda old: self.zoom(page, old)) and None

    # ---- the rest of what an add-on has -------------------------------------
    def around(self):
        return ""

    def told(self, step):
        act, where = str(step.get("act") or "").replace("_", " "), self.where
        if act in ("no cookies", "close popup") and not where:
            return "I could not verify that the notice closed"
        return (dict(find=f"Went to {json.dumps(where, ensure_ascii=False)}", tab=f"Switched to {where}", zoom=f"Zoomed to {where}").get(act) or
                ("Closed it" if act != "no cookies" or overlay.kind(where) == "close" else
                 "Turned the cookies down" + (". What it calls \"legitimate interest\" is on a page of its own, and I did not look there" if self.kept else "")))

    def stop(self):
        pass                                    # it asks before every move whether he said stop

    def close(self):
        pass
