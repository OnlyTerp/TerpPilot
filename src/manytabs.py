"""Closing several tabs of the browser in front: "close the duplicate tabs", "close all the YouTube tabs".

All of them stand on one card, and the yes is for exactly these. A browser tells only the names of the tabs behind, so for their addresses each one is shown for a moment.
What is not as it was on the card stays open, and so does whatever may still be in use: a tab too many does no harm, a lost one may.
"""
import re
import time
from types import SimpleNamespace as Tab
from urllib.parse import unquote_plus, urlsplit

import page as pages
import pilot
import privacy
import reflex
import sent
import tongue
import undo
from page import comtypes
from pc import Trouble

VERB = r"(?:close|shut|get rid of|kill|clear)(?: down| up| out)?"
TWICE = re.compile(rf"{VERB}(?: all)?(?: of)?(?: (?:the|my|these|those|any))?(?: open)? (?:(?:duplicate|duplicated|double|doubled) (?:browser )?tabs|tab duplicates|tabs (?:that are|that i have|i have)(?: open)? (?:twice|double|duplicates|more than once))|(?:close|shut)(?: all)?(?: the| my)? duplicates")
OF_SITE = re.compile(rf"{VERB} (?:(?:all|every one|each one)(?: of)?(?: (?:the|my|these|those))?|the|my|these|those)(?: open)? (?:(?P<a>.+?) tabs|tabs (?:from|on|of|with) (?P<b>.+))|{VERB} every(?: single)? (?P<c>.+?) tab")
MOST, LOOK = 30, 40                         # tabs on one card, and seconds for looking into them
IDLE = re.compile(r"(?: [-\u2013] (?:(?:High m|M)emory usage(?: - .*)?|Part of (?:unnamed )?(?:group|tab group).*))+$")      # what a browser writes behind a tab's name that says nothing about its use
TELLS = {"chrome.exe", "msedge.exe", "brave.exe", "chromium.exe"}       # these write there that a tab is pinned or plays
ANCHOR = re.compile(r"[\w.-]*|:~:text=.*")


def meant(text):
    """Which tabs these words are about: "duplicates", the name of a site, or nothing."""
    if TWICE.fullmatch(text):
        return "duplicates"
    m = OF_SITE.fullmatch(text)
    name = m and (m["a"] or m["b"] or m["c"])
    return name if name in reflex.SITES and name in reflex.HOMES else None


def busy(tab):
    """Why this tab stays, by what the browser itself says about it, or nothing."""
    more = IDLE.sub("", (tab["el"].CachedName or "").strip()[len(tab["label"]):])
    return "" if not more else "it is pinned" if "Pinned" in more else "it plays sound" if "Audio" in more else "it is in use"


def of_site(url, name):
    """Is this address one of that site? Google's mail and documents are not "Google"."""
    host, home = ((urlsplit(x).hostname or "").casefold().removeprefix("www.") for x in (url, reflex.HOMES[name]))
    host = host.replace("twitter.com", "x.com")
    return host == home or name != "google" and host.endswith("." + home)


def twins(a, b):
    """The same page? Everything before the # has to be the same. Many sites keep there which page it is, so where that differs both have to be plain places on one page, and show the same words."""
    (one, x), (two, y) = (t.url.partition("#")[::2] for t in (a, b))
    if one != two or x == y:
        return one == two
    return bool(ANCHOR.fullmatch(x) and ANCHOR.fullmatch(y) and a.says and len(a.says & b.says) >= .9 * len(a.says | b.says))


def typed(rows, url):
    """Is there something in a box that may be his? A search the address has as well is not lost with the tab."""
    there = unquote_plus(url).casefold()
    for r in rows:
        if r["role"] == "Edit" and not r["plain"] and r["el"].GetCachedPropertyValue(pages.READONLY) is True:
            continue
        text = r["value"] if r["role"] == "Edit" else pages.written(r["el"]) if r["role"] == "ComboBox" else ""       # a list to choose from has a value too, but no text
        if r.get("filled") or text and " ".join(text.split()).casefold() not in there:
            return True
    return False


class Closer:
    """One such request, in one browser window."""
    def __init__(self, surf, page):
        self.surf, self.host, self.page, self.hwnd, self.at = surf, surf.host, page, page.at["window_id"], None         # at: the tab that is showing because of us

    def now(self):
        return self.page.glance().tabs

    front = staticmethod(lambda tabs: next((t["id"] for t in tabs if t["selected"]), None))

    def show(self, tab):
        """Bring it up. If he went to another tab meanwhile he is using this window, and nothing more is done in it."""
        self.surf.check()
        if self.front(self.now()) != self.at:
            raise Trouble("you went to another tab")
        if tab["id"] != self.at:
            self.surf.show(self.page, tab)
            self.at = tab["id"]
            self.surf.there(self.page)

    def look(self, tab):
        """What is on this tab: its address, its words, and whether something is typed there. Why it stays, if it does."""
        out = Tab(id=tab["id"], label=tab["label"], url="", says=frozenset(), why=busy(tab))
        try:
            self.show(tab)
            page = self.page.read()
            if page.asks:
                out.url, out.why = page.url, "it asks something"
                return out
            a = pages.client()
            rows = pages.rows_of(page.doc.FindAllBuildCache(4, a.kinds, a.wanted), page.known_page, True) if page.doc else []
            out.url, out.says = page.url, frozenset(r["label"] for r in rows if r["role"] in ("Text", "Hyperlink") and r["label"])
            out.why = out.why or (typed(rows, out.url) and "something is typed there") or ""
        except pages.Private:
            out.label, out.url, out.why = "a private tab", "", "it is private"
        except (pages.Stop, comtypes.COMError):
            out.url, out.why = "", "I could not read it"
        if not out.why and not re.match(r"https?://", out.url):
            out.why = "I could not open it again"
        return out

    def back(self, id):
        """To the tab he had, unless he has gone to another one himself."""
        try:
            tabs = self.now()
            hit = next((t for t in tabs if t["id"] == id), None)
            if hit and not hit["selected"] and self.front(tabs) == self.at:
                self.surf.show(self.page, hit)
        except (pages.Stop, comtypes.COMError):
            pass

    # ---- which ones -----------------------------------------------------------
    def doubles(self, tabs, here):
        """Those that are open once more, and those that stay although they are. The one in front is always the one to keep, then one that has to stay, then the first."""
        named, out, stay, end = {}, [], [], time.perf_counter() + LOOK
        for t in tabs:
            if t["label"] and t["label"] != "(private)":
                named.setdefault(reflex.bare(t["label"]), []).append(t)
        some, cut = [t for group in named.values() if len(group) > 1 for t in group], False
        seen = []
        for n, t in enumerate(some):
            if n >= 2 * MOST or time.perf_counter() > end:
                cut = True
                break
            seen.append(self.look(t))
        self.back(here)
        left = [t for t in seen if t.url]
        while left:
            same = [t for t in left if twins(left[0], t)]
            left = [t for t in left if t not in same]
            keep = next((t for t in same if t.id == here), None) or next((t for t in same if t.why), same[0])
            stay += [t for t in same if t.why and t is not keep]
            for t in same:
                if not t.why and t is not keep and twins(keep, t):
                    t.keep = keep
                    out.append(t)
        return out, stay, cut

    def on_site(self, tabs, name, here):
        """By their names alone: a video that is only looked at would begin to play. Each address is read before its tab goes."""
        hits = [Tab(id=t["id"], label=t["label"], url="", says=None, why="it is the one in front" if t["id"] == here else busy(t)) for t in tabs if re.search(reflex.SITES[name], t["label"])]
        return [t for t in hits if not t.why], [t for t in hits if t.why], False

    # ---- all of it --------------------------------------------------------------
    def run(self, of):
        if privacy.names.shut(self.hwnd) or sent.BOOK.shut(self.hwnd):
            raise Trouble("this is a private window. Its tabs could not be opened again, so I leave them alone")
        tabs = self.now()
        here = self.at = self.front(tabs)
        if here is None:
            raise Trouble("I cannot see which tabs are open here")
        twice, L = of == "duplicates", self.host.terppilot
        try:
            out, stay, cut = self.doubles(tabs, here) if twice else self.on_site(tabs, of, here)
        except BaseException:
            self.back(here)                 # he said stop while tabs were being looked at
            raise
        out, more = out[:MOST], len(out[MOST:])
        if not out:
            return ("I found no tab that is open twice" if twice else f"I found no tab of {of} to close") + " in this window." + self.told(stay)
        site = lambda t: f" ({urlsplit(t.url).hostname})" if t.url else ""
        lines = [f"{n}. {pilot.whole(' '.join(t.label.split()), 120)}{site(t)}" for n, t in enumerate(out, 1)]
        lines += [tongue.say(x) for x in (["One of each stays open."] if twice else []) + [f"Stays open: {t.label[:60]}, {t.why}." for t in stay[:10]] + self.unsure(twice)]
        what, since = "Close this tab" if len(out) == 1 else f"Close these {len(out)} tabs", time.perf_counter()
        yes = self.host.approve(what, "", many=lines)
        L.waited += time.perf_counter() - since
        self.surf.check()
        if not yes:
            raise pilot.No(what)
        self.done, left, self.at = [], [], self.front(self.now())
        front, stopped = self.at, ""        # he may have gone to another tab while the card was up
        try:
            for t in out:
                try:
                    t.why = self.close(t, front, of)
                except (Trouble, pages.Stop, comtypes.COMError) as e:
                    stopped = f" I stopped there: {str(e) or 'the window changed'}."
                    break
                if t.why:
                    left.append(t)
        finally:
            self.back(front)
            if self.done:
                undo.note(self.host, "tab", "the tab I closed" if len(self.done) == 1 else f"the {len(self.done)} tabs I closed", self.reopen(front))
            n = len(self.done)
            L.report = (f"Closed {n} tab{'s' * (n != 1)}." if n else "I closed no tab.") + stopped + self.told(left) + (f" {more} more are left." if more else "") + (" There were more tabs than I looked into." if cut else "")
        return L.report

    def unsure(self, twice):
        """What cannot be known, for the card."""
        app = str(self.page.app).casefold()
        return ([] if twice else ["Each is looked at before it is closed: one that is another site after all stays open."]) + ([] if app in TELLS else ["This browser does not tell me for sure which tabs are pinned or play sound."]) + \
            ["I leave a tab open if I see text typed in it. I cannot see that on every page."]

    @staticmethod
    def told(left):
        why = {}
        for t in left:
            why.setdefault(t.why, []).append(t.label[:40])
        return "".join(f" Left open: {names[0] if len(names) == 1 else len(names)}, {reason}." for reason, names in why.items())

    def close(self, t, front, of):
        """Close this one if it still is what stood on the card. Gives why not."""
        tab = next((x for x in self.now() if x["id"] == t.id), None)
        if tab is None:
            return "it is gone already"
        if tab["id"] == front:
            return "it is the one in front"
        if reflex.bare(tab["label"]) != reflex.bare(t.label):
            return "it changed"
        if t.url and not any(x["id"] == t.keep.id and reflex.bare(x["label"]) == reflex.bare(t.keep.label) for x in self.now()):
            return "the other one is not there any more"
        if why := busy(tab):
            return why
        now = self.look(tab)
        if now.why:
            return now.why
        if t.url and now.url != t.url or not t.url and not of_site(now.url, of):
            return "it changed" if t.url else "it is another site"
        name = " ".join(pages.tab_name(self.page.doc and self.page.doc.CurrentName or "").split())
        if reflex.bare(name) != reflex.bare(" ".join(t.label.split())):          # a new name, or the browser said something behind the old one that is not in English
            return "it changed, or it is in use"
        self.surf.check()
        tabs = self.now()
        if self.front(tabs) != t.id or len(tabs) < 2:
            raise Trouble("you went to another tab")
        self.page.close_tab()
        self.done.append(now.url)
        undo.until(lambda: self.front(self.now()), 1)       # the browser says a moment later which one it shows instead
        self.at = self.front(self.now())
        return ""

    # ---- and back ---------------------------------------------------------------
    def reopen(self, front):
        """The way back: the browser itself brings them back, the last one first, each in its place. If he closed one himself since, it would bring that one; then they are opened by their addresses."""
        left, page, todo = {t["id"] for t in self.now()}, self.page, self.done

        def back():
            if not undo.there(self.hwnd):
                raise undo.Left("That browser window is closed, so I did not open its tabs again.")
            his, total = bool(left - {t["id"] for t in self.now()}), len(todo)
            self.at = was = self.front(self.now())
            while todo and not his:
                self.surf.check()
                before = {t["id"] for t in self.now()}
                page.chord("ctrl+shift+t")
                if not undo.until(lambda: {t["id"] for t in self.now()} - before, 3):
                    break
                self.at = self.front(self.now())
                undo.until(lambda: pages.address(self.hwnd).startswith("http"), 4, .1)
                if (came := pages.address(self.hwnd)) and urlsplit(came).hostname != urlsplit(todo[-1]).hostname:
                    break                   # not one of these
                todo.pop()
            while todo:                     # what is opened is off the list, so "undo that" once more goes on from there
                self.surf.check()
                self.host.desktop.go(todo[-1], stay=False)
                todo.pop()
                self.at = self.front(self.now())
            self.back(was)
        return back
