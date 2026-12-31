"""Right before a step is done: does what it was chosen for still stand there?

An ordinary step asks only about its own control. A page's own element is asked what it says now. In any other window Windows is asked what stands at that place.
That takes a few milliseconds and needs no announcements, which some programs make late or never. Only when the answer is not plainly the same is the window read again.
A step that cannot be taken back always has the window read again, and the words beside the control have to be the same as well.
"""
import copy
import ctypes as c
from ctypes import wintypes as w
from collections import Counter
import re
import time

import disguise
import effects
import native

PLACES = ("ListItem", "DataItem", "TreeItem")        # a line of a list
BOXES = ("Edit", "ComboBox", "Document")
TICKS = ("CheckBox", "RadioButton")                 # a press on one of these does the opposite when it was ticked meanwhile
ACTIVATES = re.compile(r"(?i)(?:(?:ctrl|control|shift)\+)*(?:enter|space)")


class Stale(RuntimeError):
    """The step belongs to a reading that no longer describes its target."""


def box(row):
    if row.get("at"):
        return tuple(row["at"])
    if f := row.get("frame"):
        return f["x"], f["y"], f["x"] + f["w"], f["y"] + f["h"]


def flat(text):
    return " ".join(str(text or "").split())


SOON = .006                                         # as long as that takes
COUNTS = re.compile(r"(?i)\W*\d[\d.,]* (?:items?|objects?|files?|folders?|results?|messages?|rows?)\W*|\W*\d{0,2}(?::\d\d)+(?:\.\d+)?\W*")       # a line that says no more than how many there are, or how far a video is
STATUS = re.compile(r"(?i)\W*(?:auto-?sav(?:ed|ing)|likes?\s*\(\d[\d.,]*[kmb]?\+?\))\W*")
QUOTE = re.compile(r"[+\-\u2212]\d[\d,]*\.\d+")
MANY = 12                                           # so many pieces of text are no line of a list any more, but half a page, and somewhere on that something always changes


def lines(text):
    return [x for x in effects.lines(text) if not COUNTS.fullmatch(x)]


def same_words(was, now, strict):
    """A count may go on, "Invoice 1001" may not become "Invoice 1002"."""
    import pilot
    if flat(was) == flat(now):
        return True
    quote = not strict and QUOTE.search(was or "") and QUOTE.search(now or "")       # a share and its price: that never stands still
    count = not strict and not re.search(r"[^\W\d_]", f"{was}{now}")           # nothing but a number on it: pilot.act has looked already whether another one says that now
    return pilot.wording(dict(role="", label=was)) == pilot.wording(dict(role="", label=now)) and (bool(quote) or count or not pilot.renumbered(was, now, strict))


MARK = re.compile(r"\s*(?:[(\[][^()\[\]]{1,20}[)\]]|[\u2022\u25cf\u25cb\u2709*])\s*")


def same_chosen(was, now, there):
    """Are the same rows selected? A mail that was opened loses its "(unread)" a moment later, and Reply was not pressed because of that. there: all that the rows say now. If the old name still stands in
    the list, it is another row."""
    return len(was) == len(now) and all(a == b or a and b and a.endswith(b) and a not in there and MARK.fullmatch(a[:-len(b)]) for a, b in zip(was, now))


TEXT = re.compile(r'^\s*- Text "(.*?)" \[id=(\d+)\b', re.M)


def texts(window):
    """The words of a normal window with their places. The driver tells no place for the labels of older programs, but each of those is a small window itself, with its number for an id."""
    out = []
    for label, id in TEXT.findall(window.tree):
        if native.u.IsChild(w.HWND(window.at["window_id"]), w.HWND(int(id))):
            r = w.RECT()
            native.u.GetWindowRect(w.HWND(int(id)), c.byref(r))
            out.append(dict(role="Text", label=label, at=(r.left, r.top, r.right, r.bottom), hwnd=int(id)))
    return out + [r for r in window.rows.values() if r["role"] == "Text" and r.get("label")]


def beside(row, body, most=3):
    """The words that say what a control is about: those in its own line, or else the nearest above it."""
    if not (me := box(row)):
        return []
    mid, texts = (me[1] + me[3]) / 2, [r for r in body if r["role"] == "Text" and r.get("label") and box(r)]
    line = [r for r in texts if box(r)[1] <= mid <= box(r)[3]]
    if line:
        return sorted(line, key=lambda r: max(box(r)[0] - me[2], me[0] - box(r)[2]))[:most]
    over = [r for r in texts if box(r)[3] <= mid and box(r)[0] < me[2] and box(r)[2] > me[0]]
    return sorted(over, key=lambda r: me[1] - box(r)[3])[:1]


class Step:
    def __init__(self, window, step, activity=None, *, full=False, filled=None):
        """filled: the box that the step before this one wrote into or clicked, if it was one. The cursor stands there since, also when the window was not read again after it."""
        self.window, self.activity, self.full, self.filled = window, activity, full, filled
        self.decided = getattr(window, "seen_from", 0)       # an approval read must not renew the model's picture
        self.begin(window, step)

    def begin(self, window, step):
        """What the step is measured by: the window as it was read, and its control in it."""
        page, painted = hasattr(window, "tap"), step["do"] == "point" or bool(window.blind or window.canvas)
        if self.key_id is not None:
            now = self.at(window, step.get("id"))
            if not (self.activates(step, page=page, painted=painted or bool(now and now.get("seen")), window=window)
                    and now and self.agrees(now)):
                self.refuse()
        self.step, self.page, self.painted = step, page, painted
        self.scope, self.then = native.button_scope(window.at["window_id"]), copy.copy(window)       # as it was read, for whatever reads it again
        self.then.rows = dict(window.rows)
        # Something was done here since it was read, so what it would show now is not known. Then only the control itself has to be the same.
        self.mine = window.keeps.of(window.at["window_id"]).stirred > getattr(window, "seen_from", 0)
        row = self.at(window, step.get("id"))
        self.row = dict(row) if row else None
        self.painted = self.painted or bool(row and row.get("seen"))
        if self.key_id is None and self.activates() and self.row and self.row.get("web") and self.row.get("id") is not None:
            self.key_id = self.row["id"]
        self.words = self.group(window, self.row) if self.full and self.page and self.row and not self.painted else []

    def activates(self, step=None, *, page=None, painted=None, window=None):
        """An untargeted Enter or Space on a web page activates whatever currently holds focus."""
        step = self.step if step is None else step
        window = self.window if window is None else window
        page = self.page if page is None else page
        painted = self.painted if painted is None else painted
        return (page and not painted and not getattr(window, "term", None)
                and step["do"] == "key" and step.get("id") is None
                and bool(ACTIVATES.fullmatch(disguise.key(step.get("keys")))))

    def keep(self, window=None):
        """A retained web key target must still be the unique focused control before any baseline reset."""
        if self.key_id is None:
            return
        window = self.window if window is None else window
        now = self.at(window, None)
        if not now or not self.agrees(now):
            self.refuse()

    def stay(self):
        """Recheck a bound web key target after a browser wait, right before dispatch."""
        if self.key_id is None:
            return
        window = self.window
        if native.button_scope(window.at["window_id"]) != self.scope:
            self.refuse("the window or its dialog changed since it was read; look again")
        if getattr(window, "url", "") != getattr(self.then, "url", ""):
            self.refuse()
        now = self.at(window, None)
        if not now or not self.agrees(now):
            self.refuse()
        self.roused()
        if self.live(now) is not True or native.button_scope(window.at["window_id"]) != self.scope:
            self.refuse()

    def at(self, window, id):
        """The control that a step is for: the one it names, or for a key the one with the cursor."""
        if id is not None or self.step["do"] not in ("key", "type"):
            return window.rows.get(id)
        focused = [r for r in window.rows.values() if r.get("focused")]
        return focused[0] if len(focused) == 1 else None

    @staticmethod
    def about(window, id):
        """What a normal window has selected, and the words that belong to this control."""
        return [flat(r.get("label")) for r in window.rows.values() if r.get("selected") and r["role"] in PLACES], window.around(id)[0] if id in window.rows else ""

    @staticmethod
    def near(window, id):
        """The words beside a control of a normal window. If nothing tells where its words stand: those before and after it."""
        row = window.rows.get(id)
        if not row or row["role"] in PLACES:
            return []
        if window.stood:
            return lines("\n".join(r["label"] for r in beside(row, window.stood)))
        tree, deep = window.tree.split("\n"), lambda x: len(x) - len(x.lstrip())
        at = next((n for n, x in enumerate(tree) if x.lstrip().startswith(f"- [{id}] ")), None)
        out = []
        for way in (range(at - 1, -1, -1), range(at + 1, len(tree))) if at is not None else ():
            for n in way:
                if deep(tree[n]) < deep(tree[at]):
                    break
                if deep(tree[n]) == deep(tree[at]) and (hit := re.match(r'\s*- Text "(.*?)"(?: \[|$)', tree[n])):
                    out.append(hit[1])
                    break
        return lines("\n".join(out))

    def refuse(self, why="the target changed since it was read, so nothing was pressed; look again"):
        raise Stale(why)

    def follows(self, first):
        """He is asked a second time, because the window changed. In a normal window: do the same words stand beside the control as at first?"""
        if first.key_id is not None and self.key_id != first.key_id:
            return False
        return self.page or self.painted or self.window is not first.window or self.near(self.then, self.step.get("id")) == self.near(first.then, first.step.get("id"))

    reading = landed = since_tab = key_id = None

    def landing(self):
        """After Tab, remember only the next field in the old reading, and only if it really got the cursor."""
        import knobs
        import page
        if self.painted or self.full:
            return
        self.reading = self.window.rows
        self.roused()
        after = self.row is None
        try:
            for r in self.then.body:
                if not after:
                    after = bool(r.get("focused"))
                elif r.get("enabled") and r["el"].GetCachedPropertyValue(page.CANFOCUS):
                    if r["role"] == "Edit" and not r.get("is_password") and (parts := knobs.parts_of(self.then, r)):
                        r = parts[0][1]             # the first part of a date or time box gets the cursor
                    if r["role"] in ("Edit", "ComboBox", "Spinner") and r.get("enabled") and not r.get("is_password") and r["el"].CurrentHasKeyboardFocus:
                        self.landed = dict(r)
                    return
        except (page.comtypes.COMError, KeyError, ValueError, OSError, AttributeError):
            return

    def after_tab(self, previous):
        """Only a following line of text can use that new focus. Enter still needs its own reading."""
        text = self.step.get("text")
        if (self.page and self.mine and not self.full and self.step["do"] == "type" and "id" not in self.step
                and isinstance(text, str) and text.isprintable() and previous.reading is self.window.rows and previous.window is self.window):
            # If the page swallowed Tab, the old field still agrees with itself. Never type there by default.
            self.row = previous.landed if previous.scope == self.scope and previous.then.url == self.then.url else None
            self.since_tab = previous.then.seen_from

    def arrived(self, now):
        """"Set the message, press Enter" in one reply: when it was read the cursor stood nowhere yet, and it came to this box with the first of the two.
        A page may call the same box "Message, draft" once there is something in it. What he said yes to is measured anew, see begin()."""
        was = self.then.rows.get(self.filled)
        if now and self.row is None and self.mine and was and self.window.rows.get(self.filled) is now and was["role"] in BOXES:
            self.row = dict(was, label=now.get("label")) if self.page else dict(was)
            if self.key_id is None and self.activates() and now.get("web") and now.get("id") is not None:
                self.key_id = now["id"]

    def early(self, id):
        """The window was just read again to ask him about this step. Is it still about the same thing?"""
        now = self.at(self.window, id)
        self.arrived(now)
        if self.painted or getattr(self.window, "term", None):
            return
        if not now:
            if self.key_id is not None:
                self.refuse()
            return
        if not self.row or not (self.agrees(now) and self.meant(now, id)):       # no row: a cursor stands somewhere now, and nobody knows why
            self.refuse()

    def verify(self, id=None):
        """Right before it is done. Gives the number its control has now. id: the number it had until now."""
        window, id = self.window, self.step.get("id") if id is None else id
        if native.button_scope(window.at["window_id"]) != self.scope:       # nothing both times: it is minimized, and it can be pressed there as well
            self.refuse("the window or its dialog changed since it was read; look again")
        if self.painted and self.activity and self.activity.mark(window.at["window_id"])[1] > self.decided:
            self.refuse("you used this window since the picture was taken; look again")
        if self.painted or getattr(window, "term", None):
            return id                               # sight.py compares the picture, and a terminal its line
        now, beside_too = self.at(window, id), self.full
        if self.since_tab is not None:
            if self.full or not self.row or window.url != self.then.url or not now or now["id"] != self.row["id"]:
                self.refuse()
            self.roused()
            if (self.activity and self.activity.mark(window.at["window_id"])[1] > self.since_tab
                    or not self.agrees(now) or self.live(now) is not True):
                self.refuse()
            return id
        touched = self.activity and self.activity.mark(window.at["window_id"])[1] > getattr(window, "seen_from", 0)
        if not self.full and not touched:
            if now is None and self.row is None and self.titled(False):
                return id
            if self.page and now:
                self.roused()
            if now and self.agrees(now) and (self.page or now["role"] not in PLACES or self.titled(False)):
                if fine := self.live(now) if self.page else self.stands(now):
                    return id
                beside_too = self.page and fine is None
            if self.mine and (getattr(window, "pending_press", None) or getattr(window, "pending_choices", None)):
                return id                           # what was ticked or chosen a moment ago is still to be compared with this reading, see pilot.checkbox_form
        before, tree, url, body = dict(window.rows), getattr(window, "tree", ""), getattr(window, "url", ""), getattr(window, "body", ())
        window.read()
        if id is not None and id in before:
            id = self.found(id, before, tree, url, body)
        now = self.at(window, id)
        self.arrived(now)
        if not self.page and now and now["role"] in PLACES and not self.titled():      # "report.txt" is in another folder, too
            self.refuse()
        if (now is None) != (self.row is None) or now and not self.agrees(now) or now is None and not self.titled():
            self.refuse()
        if self.page and now:                       # reading took a moment, and an advert can have moved everything since
            self.roused()
            if self.live(now) is not True if self.key_id is not None else self.live(now) is False:
                self.refuse()
        if beside_too and not self.meant(now, id) or native.button_scope(window.at["window_id"]) != self.scope:
            self.refuse()
        return id

    def titled(self, read=True):
        """Keys without a control go to the window: is it still about the same thing? read: it was read again just now."""
        now = self.window.title if read or self.page else native.title(self.window.at["window_id"])
        return self.mine or same_words(self.then.title.replace("*", ""), now.replace("*", ""), self.full)

    def found(self, id, before, tree, url, body):
        """The number that this control has after the window was read again."""
        window = self.window
        import pilot
        if self.page:
            if id in window.rows:
                return id
            if self.row and self.row.get("web") and not (self.mine or self.full):
                # Page numbers follow UIA runtime IDs. A lookalike is not the
                # button in the answer, even if a framework reused its words.
                self.refuse()
            # After our own step or an approval look, rebind by the whole line.
            words = lambda r, body: lines("\n".join(x["label"] for x in beside(r, body)))
            had = words(self.row, self.then.body)
            hits = [i for i, r in window.rows.items() if had and (r["role"], r["label"]) == (self.row["role"], self.row["label"]) and words(r, window.body) == had]
            new = hits[0] if len(hits) == 1 else pilot.redrawn(window, before[id], (url, body, before))
            if new is None:
                self.refuse("that control is gone; look again")
            return new
        if words := [] if self.mine else self.near(self.then, self.step.get("id")):     # "Open" stands in every line. The one with the same words beside it
            hits = [i for i, r in window.rows.items() if (r["role"], r.get("label")) == (before[id]["role"], before[id].get("label")) and self.near(window, i) == words]
            if len(hits) == 1 or id in hits and len(window.rows) == len(before):
                return hits[0] if len(hits) == 1 else id
            if len(hits) > 1 or self.full or sum((r["role"], r.get("label")) == (self.row["role"], self.row.get("label")) for r in self.then.rows.values()) > 1:
                self.refuse()
        same = lambda r: r and [r.get(k) for k in ("role", "label", "value", "automation_id", "parent_index", "frame")]
        if same(window.rows.get(id)) == same(before[id]) and len(window.rows) == len(before):
            return id
        try:
            return pilot.TerpPilot.moved(before, window, id, tree)
        except pilot.Stop as e:
            raise Stale(str(e)) from e

    def agrees(self, now):
        """Is this row the one the step was chosen for? Where it stands does not matter: it is pressed itself, not its place."""
        was = self.row
        if not was or was["role"] != now["role"] or bool(was.get("is_password")) != bool(now.get("is_password")) or now.get("enabled") is False and was.get("enabled") is not False:
            return False
        if (key_id := getattr(self, "key_id", None)) is not None and (not now.get("web") or now.get("id") != key_id):
            return False
        if "letters" in was and any(now.get(k) != was[k] for k in ("id", "letters", "at", "label")):
            return False
        if not same_words(was.get("label"), now.get("label"), self.full or was["role"] in PLACES):
            return False
        if was["role"] == "Hyperlink" and was.get("value") != now.get("value"):
            return False
        if self.mine:
            return True
        return (was["role"] not in TICKS or was.get("selected") == now.get("selected")) and (self.step["do"] != "set" or flat(was.get("value")) == flat(now.get("value")))

    def roused(self):
        """A page tells what has changed on it only 100 ms later and more. Asked this way it does so at once."""
        if getattr(self.window, "doc", None):
            import page
            page.nudge(self.window.doc)
            time.sleep(SOON)

    def live(self, row):
        """A part of a page: what does it say at this very moment, and the words beside it? True, False, or nothing if the page does not tell."""
        import page
        try:
            for r in [row, *beside(self.row, self.then.body)] if not self.mine else [row]:
                now, own = r["el"].BuildUpdatedCache(page.client().wanted), r is row
                if own and r.get("web") and not (self.mine or self.full):
                    # Compare against the model's view, not a later proof read.
                    rect = now.CachedBoundingRectangle
                    rect = rect.left, rect.top, rect.right, rect.bottom
                    if rect != box(self.row) and getattr(self.window, "brought", None) != (tuple(r["el"].GetRuntimeId() or ()), rect):       # moved, and not by us bringing it into view
                        self.refuse()
                if now.CachedControlType != r["el"].CachedControlType or not same_words(r["el"].CachedName, now.CachedName, self.full):
                    if own:
                        return False
                    if lines(r["el"].CachedName) != lines(now.CachedName):
                        return None
                if own:
                    get, had = now.GetCachedPropertyValue, r["el"].GetCachedPropertyValue
                    if (self.since_tab is not None or self.key_id is not None) and not get(page.FOCUS):
                        return False
                    if r.get("enabled") and not now.CachedIsEnabled or bool(get(page.PASSWORD)) != bool(r.get("is_password")):
                        return False
                    if r["role"] in TICKS and not self.mine and (get(page.TOGGLE) != had(page.TOGGLE) or get(page.PICKED) != had(page.PICKED)):
                        return False
                    if (r["role"] == "Hyperlink" or self.step["do"] == "set" and not self.mine) and get(page.VALUE) != had(page.VALUE):
                        return False
            return True
        except KeyError:                            # one that was found in the picture
            return None
        except (page.comtypes.COMError, ValueError, OSError, AttributeError):
            return None

    def stands(self, row):
        """In a normal window: does the same thing stand at that place, and what says which one it is? Anything else than a plain yes means reading the window."""
        import page
        rows, up = self.window.rows, self.window.rows.get(row.get("parent_index"))
        key, others = (row["role"], row.get("label")), []
        if up and up["role"] in PLACES and row["role"] not in PLACES:       # "Open" stands in every line, so its line has to be the same
            others = [up]
        elif row["role"] not in PLACES:
            others = beside(self.row, self.then.stood) if not self.mine and self.step["do"] == "click" else []
            if not others and sum((r["role"], r.get("label")) == key for r in rows.values()) > 1:
                return False
        try:
            return all(self.shows(page, r, r is row) for r in [row, *others])
        except (page.comtypes.COMError, ValueError, OSError, AttributeError):
            return False

    def shows(self, page, row, own):
        """Is this row at its place, as far as Windows knows? If another window lies over it, its own window is asked, the way that programs were asked before UI Automation."""
        place = box(row)
        if row.get("hwnd"):
            r = w.RECT()
            native.u.GetWindowRect(w.HWND(row["hwnd"]), c.byref(r))
            return bool(native.u.IsWindowVisible(row["hwnd"])) and (r.left, r.top, r.right, r.bottom) == place and lines(native.words(row["hwnd"]).replace("&", "")) == lines(row["label"].replace("&", ""))
        if not place or place[2] <= place[0] or place[3] <= place[1] or not row.get("label"):
            return False
        def same(name, at, enabled, hidden, ticked, value):
            return (at == place and flat(name) == flat(row["label"]) and (not own or enabled == (row.get("enabled") is not False) and hidden == bool(row.get("is_password"))
                    and (row["role"] not in TICKS or self.mine or ticked == row.get("selected")) and (self.step["do"] != "set" or self.mine or flat(value()) == flat(row.get("value")))))
        def told(e):
            b, get = e.CachedBoundingRectangle, e.GetCachedPropertyValue
            ticked = bool(get(page.PICKED)) if row["role"] == "RadioButton" else {0: False, 1: True}.get(get(page.TOGGLE))
            return same(e.CachedName, (b.left, b.top, b.right, b.bottom), bool(e.CachedIsEnabled), bool(get(page.PASSWORD)), ticked, lambda: get(page.VALUE))
        def once(part, n):
            left, top, wide, high = part.accLocation(n)
            state = part.accState(n)
            return same(part.accName(n), (left, top, left + wide, top + high), not state & 1, bool(state & 0x20000000), None if state & 0x20 else bool(state & 0x10), lambda: part.accValue(n))
        a, hwnd, x, y = page.client(), self.window.at["window_id"], (place[0] + place[2]) // 2, (place[1] + place[3]) // 2
        if native.at(x, y) == hwnd:
            e = a.ElementFromPointBuildCache(page.U.tagPOINT(x, y), a.wanted)
            for _ in range(3):                          # the middle of a line is one of its cells
                if e and told(e):
                    return True
                e = e and a.ControlViewWalker.GetParentElementBuildCache(e, a.wanted)
        else:
            try:
                part, n = page.old_way(native.inmost(hwnd, x, y)), 0
                for _ in range(12):
                    hit = part.accHitTest(x, y)
                    if not hit or isinstance(hit, int):
                        n = hit or 0
                        break
                    part = hit.QueryInterface(page.U.IAccessible)
                for _ in range(3):
                    if once(part, n):
                        return True
                    part, n = (part if n else part.accParent.QueryInterface(page.U.IAccessible)), 0
            except (page.comtypes.COMError, OSError, ValueError, AttributeError, TypeError):
                pass                                    # it does not say
        e = a.ElementFromHandle(hwnd).FindFirstBuildCache(4, a.CreatePropertyCondition(page.NAME, row["label"]), a.wanted)
        return bool(e) and told(e)

    def meant(self, now, id):
        """Something that cannot be taken back: is it still about the same thing? The words beside it, what is selected, and what was written here."""
        window = self.window
        if self.mine:
            return True
        if not self.page:
            (chosen, words), (still, now) = self.about(self.then, self.step.get("id")), self.about(window, id)
            return same_chosen(chosen, still, {flat(r.get("label")) for r in window.rows.values()}) and self.titled() and self.near(self.then, self.step.get("id")) == self.near(window, id) and not Counter(lines(words)) - Counter(lines(now))
        edits = lambda body: [(r.get("label"), r.get("value")) for r in body if r["role"] == "Edit"]
        if self.full and (self.then.url != window.url or edits(self.then.body) != edits(window.body)):
            return False
        if not now:
            return True
        here = self.group(window, now)
        if not here and not self.words:
            # No small group to identify the target. Compare its line instead:
            # the same Submit button may now stand beside another recipient.
            def nearby(row, body):
                return Counter(word for r in beside(row, body) for word in lines(r["label"]) if not STATUS.fullmatch(word))
            return nearby(self.row, self.then.body) == nearby(now, window.body)
        known, still = ({r["id"]: lines(r["label"]) for r in body if r["role"] == "Text"} for body in (self.then.body, window.body))
        near = beside(self.row, self.then.body)
        lost = any(still.get(r["id"], ()) != lines(r["label"]) for r in near)
        def seen(id, label):
            """Was it there when the page was read? A reading leaves out words that a line or a link has as its own name, so an unknown one only counts if something beside the control is gone for it."""
            said = lines(label)
            return not said or (known[id] == said if id in known else not lost or said in [lines(r["label"]) for r in near])
        # words: as they were when this step began, which can have been a while after the page was read
        had, has = (Counter(y for _, label in x for y in lines(label)) for x in (self.words or here, here))
        alone = sum((r["role"], r["label"]) == (now["role"], now["label"]) for r in window.body) == 1
        return all(seen(*x) for x in self.words or here) and not had - has and (alone or had == has)          # beside the only one of its name something may have come

    @staticmethod
    def group(window, row):
        """The words in the smallest part of the page around this control that says anything besides it, as (number, words)."""
        import page
        if "el" not in row:
            return []
        a, el = page.client(), row["el"]
        try:
            for _ in range(25):
                el = a.ControlViewWalker.GetParentElement(el)
                if not el or el.CurrentControlType == 50030:
                    break
                found = el.FindAllBuildCache(4, a.CreateAndCondition(a.CreatePropertyCondition(page.KIND, 50020), a.CreatePropertyCondition(page.OFF, False)), a.raw)
                texts = [(window.known_page.number(tuple(e.GetCachedPropertyValue(page.RUNTIME) or ())), (e.CachedName or "").strip()) for e in map(found.GetElement, range(min(found.Length, 60)))]
                if out := [x for x in texts if x[1] != row["label"] and lines(x[1])]:
                    return out if len(out) <= MANY else []
        except (page.comtypes.COMError, ValueError, AttributeError):
            pass
        return []


def stays(window, step, seen):
    """Something in this window changed since it was read. Does the control still stand there with the words beside it? Then the window need not be read again for this step. seen: its row as the brain saw it."""
    row = window.rows.get(step["id"])
    if not row or (row["role"], row.get("label"), box(row)) != (seen["role"], seen.get("label"), box(seen)):
        return False
    return Step(window, step).stands(row)
