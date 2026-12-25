"""Small numbers on everything that can be pressed or filled in, for whatever has no name or one that is hard to say: "show numbers", "click 14",
"type hello into 7". A window that paints itself has nothing to count, so there a grid goes over it: "grid", "4", "2", "click".

A number belongs to a control, not to a place: Windows gives each control an identity that stays while it moves, and a number is never given out twice
while the numbers are up. What says something else than a moment ago, or is gone, is not pressed. No model is asked for any of it, and everything
is pressed through TerpPilot.act, which asks him about the same things as ever.
"""
import json
import re
import threading
import time
from ctypes import wintypes as w

import native
import page
import reflex
import words
from draw import frame, u
from fresh import changes
from guide import Sight
from pilot import CAPTION, His, No, Stop, Unsure, called
from pc import Trouble

FILL = {"Edit", "ComboBox", "Spinner", "Slider"}
SWITCH = {"CheckBox", "RadioButton", "TabItem"}
ROWS = {"ListItem", "DataItem", "TreeItem"}
COUNT = FILL | SWITCH | ROWS | {"Button", "SplitButton", "Hyperlink", "MenuItem"}
SMALL = 9                # points: a square with less has no room for a number
STALE = "The numbers changed, say show numbers again"
KEEN = 1.5              # seconds: a control that said something else so short ago is not the one he read the number on
AFTER = 30              # seconds in which "click 14" still means the numbers that have just gone

N = r"(?:number |box |button |link |field )*(\d{1,4}|(?<=number )(?:to|too|for)\b|(?:(?:a|and|hundred|oh|o|teen|for(?=[ -]teen)|" + "|".join(words.DIGITS) + r")\b[ -]?)+)"
SHOW = re.compile(r"(?!show me the numbers$)(?:show|put|turn on|display|give me)(?: me)?(?: the)? numbers(?: (?:on|for|over) (?:everything|the (?:screen|page|window|buttons)))?(?: again| here)?|(?:(?:turn|switch|put) (?:the )?)?numbers on|number everything")        # "the numbers" can be those of his business
GRID = re.compile(r"(?:(?:show|put|open|turn on|give me)(?: me)? )?(?:the |a )?(?:mouse )?grid(?: on| again)?|(?:turn|switch|put) (?:the )?(?:mouse )?grid on")
HIDE = re.compile(r"(?:hide|remove|clear|turn off|get rid of|take away|switch off|close)(?: all)?(?: the| these| those)? (?:numbers|grid)|(?:turn|switch|take) (?:the |these |those )?(?:numbers|grid) (?:off|away)|(?:numbers|grid) off|no more numbers")
PRESS = re.compile(r"(click|press|tap|hit|push|open|select|choose|pick|go to|check|tick|untick|uncheck)(?: on)?(?: the)? " + N)
FILLS = re.compile(r"(?:type|write|enter|put|choose|pick|select|set|change|fill)\b")
TYPE = re.compile(r"(?i)\b(?:type|write|enter|put|choose|pick|select)\s+(.+?)\s+(?:in|into|from)\s+(?:the )?" + N + r"\W*(?:please\W*)?$")
LATER = re.compile(rf"(?i)\b(?:is|are|was|be|back|there|here|you|home|ready|done|over|finished|born|starts?|ends?|leav(?:e|ing)|again|call you|meet)\s+in\s+(?!(?:the )?(?:number|box|button|link|field)\b){N}\W*(?:please\W*)?$")       # "type I'll be back in five"
SET = re.compile(r"(?i)\b(?:set|change|fill|fill in)\s+(?:the )?" + N + r"\s*(?:to|with)\s+(.+?)[\s.,;:!?\u2026\u2014\"\u201c\u201d]*$")        # "50%" and "C++" keep what is behind them
IN = re.compile(r"(?:(?:number|square) )?((?:[1-9] ?)+)")
TEEN = re.compile(r"\b(for|four|six|seven|eight|nine)[ -]teen\b")
NAMED = re.compile(r"(?<= number )(for|to|won|ate)$")            # after "number" it can only be one, whatever it was written as
MAYBE = re.compile(r"(?:click|press|tap|hit|push|select|choose|pick)(?: on)? (for|to|too|won|ate)")
HERE = re.compile(r"(?:click|press|tap)(?: (?:it|here|there|that|on it))?(?: (?:(?:number|square) )?((?:[1-9] ?)+))?")
BACK = re.compile(r"back|(?:go )?(?:back )?(?:one|a) step(?: back)?|zoom out|bigger")


def number(text):
    """"14", "fourteen", "one hundred and twelve", "one twelve", "one oh four", and "for teen"."""
    text = {"to": "two", "too": "two", "for": "four"}.get(text, text)          # only heard behind "number"
    text = TEEN.sub(lambda m: words.SOUNDS.get(m[1], m[1]).removesuffix("t") + "teen", text)
    x = [t for t in words.numbers(text.replace("-", " ")) if t != "and"]
    x = ["1"] + x[1:] if x[:2] == ["a", "hundred"] else ["1"] + x if x[:1] == ["hundred"] and len(x) > 1 else x
    if len(x) == 3 and x[1] in ("oh", "o", "0") and re.fullmatch("[1-9]", x[0]) and re.fullmatch("[1-9]", x[2]):
        return int(x[0] + "0" + x[2])
    if len(x) in (2, 3) and x[1] == "hundred" and x[0].isdigit():
        x = [str(int(x[0]) * 100 + int(x[2] if len(x) == 3 and x[2].isdigit() else 0))] if len(x) == 2 or x[2].isdigit() else x
    elif len(x) == 2 and all(t.isdigit() for t in x) and len(x[0]) == 1 and len(x[1]) == 2:
        x = [x[0] + x[1]]
    elif len(x) == 3 and x[1] in ("0", "oh", "o") and all(re.fullmatch("[1-9]", t) for t in x[::2]):
        x = [x[0] + "0" + x[2]]
    return int(x[0]) if len(x) == 1 and x[0].isdigit() else None


class Seen(Sight):
    """The window with a browser's own buttons in it. What others keep of a page lacks those, so they are read on their own."""
    since, at_ = None, 0.0       # since: which changes the window had announced when it was read

    def once(self):
        self.since, self.at_ = changes.mark(self.at["window_id"]), time.perf_counter()
        return super().once()

    def first(self):
        """The page has often been read while he was still talking."""
        if page.modern(self.at["window_id"]):
            since, at = changes.mark(self.at["window_id"]), time.perf_counter()       # before it is taken over: what changes from here on counts
            if self.still(4) and self.rows:
                self.since, self.at_ = since, at
                return self.frame()
        return self.steady()

    def recent(self, old=2):
        """The same, while the window announces no change. What only slides is announced by nobody, so ask Shown.spots about that."""
        return self if self.since and time.perf_counter() - self.at_ < old and changes.mark(self.at["window_id"]) == self.since else self.steady()


class Shown:
    """What is up now: numbers, or a grid."""

    def __init__(self, window, front):
        self.hwnd, self.app, self.front, self.grid = window.at["window_id"], getattr(window, "app", "") or "", front, None         # grid: the squares he went into, the whole window first
        self.frame = frame(self.hwnd)
        self.numbers, self.marks, self.place = {}, {}, None         # control -> number; number -> what it is on, as last seen; the page
        self.last = {}                      # number -> what it was on whenever it was last seen, also if it was away in between
        self.sight, self.at, self.laid, self.busy = None, [], None, False       # the last reading; where some of them were; what the numbers were put by; something is being pressed
        self.pressed, self.read = (0, 0.0), 0.0        # what was pressed last, and when; when it was read

    def his(self, n):
        """He had it pressed just now, and that is why Play says Pause."""
        return self.pressed[0] == n and time.time() - self.pressed[1] < 3

    def spots(self):
        """Where a few of them are right now. That something slides is announced by nobody."""
        out, some = [], list(self.marks.values())
        for m in some[::max(1, len(some) // 5)]:
            try:
                b = m["el"].CurrentBoundingRectangle
                out.append((b.left, b.top, b.right, b.bottom))
            except page.comtypes.COMError:
                out.append(None)
        return out


def says(row):
    return row["role"], row["label"]


def beside(row, line):
    """The words in its line, with how much higher or lower each stands: of ten buttons that all say Edit, they tell which is which. Without clocks and counters."""
    top = row["at"][1]
    return {(r["label"], round((r["at"][1] - top) / 3)) for r in line if r["label"] != row["label"] and r["at"][1] < row["at"][3] and r["at"][3] > top}


def swapped(was, now):
    """Is it in another line of the list now? Then most words beside it are others. What slides past at its side stands at another height, and does not count."""
    now = {x for x in now if any(abs(x[1] - y[1]) < 2 for y in was)}
    return bool(now) and 2 * sum(any(a == b and abs(h - k) < 2 for b, k in now) for a, h in was) < len(was)


def title(row):
    """Its name, or what the page's own code calls it, if that is a word: "trash-button" is one, "i7" is none."""
    return called(row) if row["label"] or re.search(r"[A-Za-z]{3}", row.get("hint") or "") else ""


def middle(b):
    return (b[0] + b[2]) / 2, (b[1] + b[3]) / 2


def cell(b, k):
    """One of the nine squares, counted like a phone's keys."""
    x, y = (k - 1) % 3, (k - 1) // 3
    wide, high = (b[2] - b[0]) / 3, (b[3] - b[1]) / 3
    return b[0] + x * wide, b[1] + y * high, b[0] + (x + 1) * wide, b[1] + (y + 1) * high


def lay(marks, texts, box, k):
    """Where each number stands: in front of its control if that is free, else over it, else under a row of small icons, else on its corner. [(number, x, baseline)]"""
    step, taken, out, high, put = 4 * k, {}, [], 12 * k, {}

    def lines(a, b, x, y):                      # which squares of a fine raster it covers: a row of bits for each line
        if a > box[2]:
            return []
        left, x = max(0, int((a - box[0]) / step)), min(x, box[2])         # some pages have a line of text millions of pixels wide
        bits = (1 << max(1, int((x - box[0]) / step) + 1 - left)) - 1 << left
        return [(j, bits) for j in range(int(b / step), int(y / step) + 1)]

    def take(*rect):
        for j, bits in lines(*rect):
            taken[j] = taken.get(j, 0) | bits

    def within(x, y, wide):
        return min(max(x, box[0] + k), box[2] - wide - k), min(max(y, box[1] + k), box[3] - high - k)

    def held(x, y, wide):                       # put: the numbers that stand already, by where. How much of them it would cover: the digits are 9 high
        i, j = int(x // (40 * k)), int(y // high)
        return sum(max(0, min(x + wide, a + z) - max(x, a)) * max(0, 9 * k - abs(y - b)) for p in (i - 1, i, i + 1) for q in (j - 1, j, j + 1) for a, b, z in put.get((p, q), ()))

    def free(x, y, wide):
        return box[0] <= x and x + wide <= box[2] and box[1] <= y and not any(taken.get(j, 0) & bits for j, bits in lines(x, y, x + wide, y + high))
    for b in texts + [m["at"] for m in marks.values()]:
        if b[3] - b[1] < 70 * k:
            take(b[0] + 1, b[1] + 1, b[2] - 1, b[3] - 1)
    under = below(marks, free, box[3], high, k)
    for n, m in marks.items():
        l, t, r, b = m["at"]
        wide, large = 7.6 * k * len(str(n)), b - t >= 70 * k
        corner = (l + 3 * k, t + 2 * k) if large else (l - 3 * k, t - 5 * k)
        spots = [corner] if large else [] if m.get("tight") else [(l - wide - 3 * k, (t + b - high) / 2), (l, t - high - k)]
        place = next((q for q in spots if free(*q, wide)), None) or (under[n] if n in under and free(under[n][0], under[n][1] + 2 * k, wide) else None)
        if place:
            x, y = place
        else:                                   # nothing is free: the next corner. Always on its own control, and never on its lower edge, where it would look like the next line's
            low, end = b - 11 * k, r - wide - 3 * k if large else r - wide + 3 * k
            spots = [corner, *([(corner[0], corner[1] + high)] if large else []), (corner[0], low), (end, corner[1]), (end, low), ((l + r - wide) / 2, (t + b - high) / 2)]
            spots = [within(*q, wide) for q in spots]
            x, y = next((q for q in spots if not held(*q, wide)), None) or min(spots, key=lambda q: held(*q, wide))
        x, y = within(x, y, wide)
        put.setdefault((int(x // (40 * k)), int(y // high)), []).append((x, y, wide))
        take(x, y, x + wide, y + high)
        out.append((n, x, y + .84 * high))
    return out


def below(marks, free, floor, high, k):
    """The places under a toolbar's small icons, which a number on the corner would cover. The whole row or none of it, and only where nobody could take
    the numbers for those of something underneath: not in a table or a list, and with nothing else to press close below."""
    rows, out, small = {}, {}, [m["at"] for m in marks.values() if m["at"][3] - m["at"][1] < 70 * k]
    for n, m in marks.items():
        if m["at"][3] - m["at"][1] <= 26 * k:
            rows.setdefault((m["at"][1], m["at"][3]), []).append(n)
    for (t, b), row in rows.items():
        at = {n: marks[n]["at"] for n in row}
        left, right, sides = min(q[0] for q in at.values()), max(q[2] for q in at.values()), {(q[0], q[2]) for q in at.values()}
        if len(row) < 3 or b + 3 * k + high > floor or any(b <= q[1] < b + 3 * high and q[0] < right and left < q[2] or q[3] <= t and (q[0], q[2]) in sides for q in small):
            continue
        spots = sorted(((q[0] + q[2] - 7.6 * k * len(str(n))) / 2, 7.6 * k * len(str(n)), n) for n, q in at.items())
        if all(free(x, b + 4 * k, wide) for x, wide, _ in spots) and all(p[0] + p[1] + 2 * k <= q[0] for p, q in zip(spots, spots[1:])):
            out.update({n: (x, b + 2 * k) for x, _, n in spots})
    return out


class Digits:
    DO, PAGE = {"numbers"}, ("draw ready", "digits done")
    PROMPT = ""             # said in a few fixed ways, and none of them needs a model
    WHOLE = True            # what is typed is typed as he said it

    def __init__(self, host):
        self.host, self.lock, self.shown, self.gone = host, threading.RLock(), None, 0.0
        self.sent, self.seq, self.acks, self.outcome = {}, 0, {}, ""        # sent: what is on each monitor

    # ---- his words --------------------------------------------------------
    def quick(self, text, window):
        t, s = reflex.plain(text), self.shown
        for act, rule in (("show", SHOW), ("grid", GRID), ("hide", HIDE)):
            if rule.fullmatch(t):
                return dict(do="numbers", act=act)
        if not s and time.time() - self.gone > AFTER:
            return None
        if s and s.grid:
            if m := IN.fullmatch(" ".join(words.numbers(" ".join(words.SOUNDS.get(x, x) for x in t.split())))):      # into a square and back costs nothing, so "for" is four
                return dict(do="numbers", act="in", way=m[1].replace(" ", ""), more=True)
            if m := HERE.fullmatch(" ".join(words.numbers(t))):
                return dict(do="numbers", act="press", way=(m[1] or "").replace(" ", ""), more=True)
            return dict(do="numbers", act="back") if BACK.fullmatch(t) else None
        if re.fullmatch(r"(?:pick|choose) one", t):
            return None                             # "pick one for me" is no number
        far = lambda n: n is None or n > 999 and not (s and n in s.marks)       # "open 2024" is a folder, unless there is such a number
        loose = NAMED.search(t)
        if (m := PRESS.fullmatch(NAMED.sub(lambda m: words.SOUNDS[m[1]], t))) and not far(n := number(m[2])):
            return dict(do="numbers", act="press", n=n, verb=m[1], **(dict(more=True) if loose else self.more(n)))
        if not FILLS.match(t):
            return None
        if LATER.search(text):
            return None                             # is it a box, or are these his words?
        if (m := TYPE.search(text)) and not far(n := number(m[2])):
            return dict(do="numbers", act="fill", n=n, value=m[1].strip(' "\u201c\u201d'), **self.more(n))
        if (m := SET.search(text)) and not far(n := number(m[1])):
            return dict(do="numbers", act="fill", n=n, value=m[2].strip(' "\u201c\u201d'), more=True)
        return None

    def more(self, n):
        """"Click twenty" may go on as "twenty three", if there is a 23: then he gets the time to say it."""
        s = self.shown
        far = 100 if n and n % 100 == 0 else 10 if n >= 20 and n % 10 == 0 else 0
        return dict(more=True) if s and any(m != n and (str(m).startswith(str(n)) or 0 < m - n < far) for m in s.marks) else {}

    def around(self):
        s, text = self.shown, getattr(self.host, "said", "") or ""
        said = words.numbers(text)
        if not s or s.grid:
            return ""
        if m := MAYBE.fullmatch(" ".join(words.clean(text))):         # it may also be the beginning of a sentence, so this is nothing to press at once
            said.append(words.DIGITS[words.SOUNDS[m[1]]])
        lines = [f'{n} is {m["role"].lower()} {json.dumps(title(m)[:60], ensure_ascii=False)}' for n, m in list(s.marks.items()) if str(n) in said]
        return "Small numbers lie over the controls of this window, and he goes by them. They are not your ids: " + "; ".join(lines) if lines else ""

    # ---- what he asked for ------------------------------------------------
    def serve(self, step, window):
        self.outcome, act = "", step.get("act") or "press"
        if act == "hide":
            if not self.shown:
                raise Trouble("no numbers are showing")
            return self.hide()
        if window is None:
            raise Trouble("no window is open in front")
        if act in ("show", "grid"):
            return self.show(window, act == "grid")
        s = self.shown
        if not s or window.at["window_id"] != s.hwnd or frame(s.hwnd) != s.frame and s.grid:
            self.hide(True)
            raise Trouble(STALE)
        try:
            return self.on_grid(s, act, str(step.get("way") or ""), window) if s.grid else self.on_number(s, int(step["n"]), step, window)
        except PermissionError as e:
            raise No(str(e))
        except His as e:                        # the long way tells him what to do, and waits for him
            raise Unsure(str(e))

    def told(self, step):
        return dict(show="Numbers are on", grid="Grid is on", hide="Took the numbers away").get(step.get("act"), "Done")

    def show(self, window, grid=False):
        with self.lock:
            self.hide()
            s = Shown(window, getattr(self.host.desktop, "front", None))
            sight = self.sight(s, True)
            if grid or not self.take(s, sight) or sight.canvas and not any(m["web"] for m in s.marks.values()):     # a page that paints itself: the browser's own buttons are not what he wants
                s.grid, s.marks = [sight.canvas or native.inside(s.hwnd)], {}
            self.shown = s
            try:
                self.host.terppilot.check()        # "stop" while the window was being read: then nothing comes up any more
                there = self.paint(s, sight, wait=True)
            except BaseException:
                self.hide()
                raise
            if not there:
                self.hide()
                raise Trouble("the drawing window did not answer")
        threading.Thread(target=self.watch, args=(s,), daemon=True).start()
        self.outcome = "Grid is on." if s.grid else f"{len(s.marks)} numbers are on."

    def hide(self, late=False):
        """late: not because he said so, so "click 14" is still answered for a while."""
        with self.lock:
            self.gone = time.time() if late and (self.shown or time.time() - self.gone < AFTER) else 0.0
            self.shown = None
            self.push({}, [])

    # ---- numbers ----------------------------------------------------------
    def sight(self, s, first=False):
        s.frame, sight = frame(s.hwnd), Seen(self.host.hands, s.hwnd, s.app)
        sight = sight.first() if first else sight.steady()
        s.sight = sight.read() if page.modern(s.hwnd) and not sight.rows else sight         # a page that is just coming up
        return s.sight

    def scale(self, s):
        x, y = middle(s.frame)
        return next((z["scale"] for z in self.host.screens() if z["x"] <= x < z["x"] + z["w"] and z["y"] <= y < z["y"] + z["h"]), 1.0)

    def take(self, s, sight):
        """The controls as they are now. Each keeps its number, a new one gets a new number. Nothing if there are none."""
        now, box, k, combos = time.time(), s.frame, self.scale(s), [r["at"] for r in sight.rows.values() if r["role"] in ("ComboBox", "Spinner")]

        def counts(r):
            x, y = middle(r["at"])              # a window's own Close stands at its top, that of a dialog further down
            if r["role"] not in COUNT or not r["enabled"] or sight.his(r) or not r["web"] and r["label"] in CAPTION and y < box[1] + 48 * k or r["web"] and r["role"] in ROWS and r["selected"] is None:
                return False
            if r["at"][2] - r["at"][0] < 5 or r["at"][3] - r["at"][1] < 5 or not (box[0] <= x < box[2] and box[1] <= y < box[3]):
                return False
            if r["role"] in ("Edit", "Button") and any(page.inside(r["at"], b) for b in combos):
                return False                    # the parts of a drop-down
            top = u.WindowFromPoint(w.POINT(int(x), int(y)))        # another window may lie over it
            return not top or u.GetAncestor(top, 2) == s.hwnd or u.GetWindow(w.HWND(u.GetAncestor(top, 2)), 4) == s.hwnd
        rows = sorted((r for r in sight.rows.values() if "at" in r and counts(r)), key=lambda r: (bool(sight.doc) and not r["web"], round(middle(r["at"])[1] / (14 * k)), r["at"][0]))
        same, lines = {}, {}
        for r in rows:
            same.setdefault(r["label"], []).append(r)
        # A link that holds a button, or a tab that holds a link, with one name for both is one thing. The inner one stays: pressing it presses both
        order = {r["id"]: i for i, r in enumerate(sight.body)}         # a page lists what holds something before what is in it
        double = {o["id"] for group in same.values() if len(group) > 1 for o in group if o["label"] and o["web"] and o["role"] in ("Hyperlink", "Button", "TabItem", "MenuItem")
                  and any(r["role"] in ("Hyperlink", "Button") and r["role"] != o["role"] and order.get(o["id"], 0) < order.get(r["id"], 0) and (page.inside(r["at"], o["at"]) or page.inside(o["at"], r["at"])) for r in group)}
        rows, high = [r for r in rows if r["id"] not in double], 40 * k
        for r in sight.body:
            if "at" in r and re.search(r"[^\W\d_]{3}", r["label"]) and r["at"][3] - r["at"][1] < high:
                for j in range(int(r["at"][1] // high), int(r["at"][3] // high) + 1):
                    lines.setdefault(j, []).append(r)
        marks = {}
        for r in rows:                          # what the page says first, then the browser's own
            n = s.numbers.setdefault(r["id"], len(s.numbers) + 1)
            was = s.last.get(n)
            near = beside(r, [t for j in range(int(r["at"][1] // high), int(r["at"][3] // high) + 1) for t in lines.get(j, ())]) if len(same[r["label"]]) > 1 and r["at"][3] - r["at"][1] < high else set()
            changed = was["changed"] if was else 0.0
            if was and (says(was) != says(r) and not s.his(n) or says(was) == says(r) and swapped(was["near"], near)):       # lists hand their buttons on to the next row
                changed = now
            s.last[n] = marks[n] = dict(r, near=near, changed=changed, tight=bool(sight.doc) and not r["web"])         # in a browser's own bar "in front" is on top of the next button
        s.marks, s.place = dict(sorted(marks.items())), (sight.url.split("#")[0], next((t["id"] for t in sight.tabs if t["selected"]), None))
        s.at, s.read = s.spots(), sight.at_
        return s.marks

    def look(self, s):
        """Reads the window again. Nothing if it is another page by now."""
        place, sight = s.place, self.sight(s)
        if not self.take(s, sight) or s.place != place:
            return None
        self.paint(s, sight)
        return sight

    def on_number(self, s, n, step, window):
        with self.lock:
            was, sight = s.marks.get(n), None
            if n in s.numbers.values():
                old = s.sight
                sight = old if old.recent() is old and old.at_ == s.read and s.spots() == s.at else self.look(s)
                if not sight:
                    self.hide(True)
            elif n:
                raise Trouble(f"there is no number {n} here")
            now = s.marks.get(n)
            if not was or not sight or not now or says(was) != says(now) and not s.his(n) or time.time() - now["changed"] < KEEN:
                raise Trouble(STALE)
            s.busy = True                       # nobody else reads the window meanwhile
        try:
            return self.do(s, now, sight, step, window, n)
        except Stop as e:                       # the hands look at it once more, and it says something else
            raise Trouble(STALE) if str(e).startswith("that control ") else e
        finally:
            s.busy, s.read = False, 0.0         # what came of it is on the glass soon

    def do(self, s, row, sight, step, window, n=0):
        """The control is found and is the one he meant. The hands do the rest, and ask what they always ask."""
        verb, on, L, name = step.get("verb"), row["selected"], self.host.terppilot, f"number {n}" if n else "that spot"
        sight.quit = lambda: L.halted           # a page that waits for something hears "stop", too
        window, id = (sight, row["id"]) if hasattr(window, "tap") else (window, self.classic(row, window))
        said = title(row)[:60] or name
        if step.get("act") == "fill":
            old = str(row["value"] or "")
            L.act(dict(do="set", id=id, value=step["value"], **(dict(add=True) if row["role"] == "Edit" and len(old) > 60 else {})), window)     # more than a few words are his, and stay
            s.pressed, self.outcome = (n, time.time()), f"Filled in {said}."
            return None
        if row["role"] == "ComboBox":
            names = sight.options.get(row["id"]) or []
            return f"That is a list{': ' + ', '.join(names[:8]) + (' and more' if len(names) > 8 else '') if names else ''}. Say: set {n} to one of them." if n else "That is a list. Say what to choose in it."
        if on is not None and verb in ("check", "tick", "untick", "uncheck") and bool(on) == (verb in ("check", "tick")):
            self.outcome = f"{said} was {'on' if on else 'off'} already."
            return None
        go = dict(do="click", id=id)
        if not title(row) and row["role"] not in FILL | SWITCH:        # nobody has told what this does, not he and not the window
            go["careful"] = f"Press {name}, a {row['role'].lower()} without a name"
        state = lambda: (sight.url, sight.title, [(r["id"], r["label"], r["value"], r["selected"], r["focused"]) for r in sight.body[:300]], len(sight.rows))
        before, had, s.pressed = state(), L.pressed, (n, time.time())
        L.act(go, window)
        s.pressed, end, self.outcome = (n, time.time()), time.perf_counter() + 1.5, f"Pressed {said}."
        while time.perf_counter() < end:
            L.check()
            try:
                sight.steady()
                if state() != before:
                    break
            except Exception:                   # it closed, or another page is coming
                return None
            time.sleep(.05)
        else:
            return f"I pressed {said}, but nothing in the window changed."
        try:
            return L.honest() if L.pressed and L.pressed is not had and L.pressed.complaint(window if window is sight else window.read(), "few") else None
        except Stop:                            # it closed meanwhile
            return None

    @staticmethod
    def classic(row, window):
        """The number the hands know this control by. They count the controls of a classic app in their own way."""
        near = lambda f: all(abs(a - b) < 5 for a, b in zip(middle(row["at"]), (f["x"] + f["w"] / 2, f["y"] + f["h"] / 2)))
        same = [i for i, r in window.read().rows.items() if r.get("frame") and near(r["frame"]) and (r["role"], (r.get("label") or "").strip()) == (row["role"], row["label"])]
        if len(same) != 1:
            raise Trouble(f"I cannot get hold of {row['label'][:60] or 'that one'} in this window")
        return same[0]

    # ---- the grid ---------------------------------------------------------
    def on_grid(self, s, act, way, window):
        if act == "back":
            s.grid = s.grid[:-1] or s.grid
            self.outcome = "One step back."
            return self.paint(s) and None
        at = s.grid[-1]
        for k in way:
            at = cell(at, int(k))
        if act == "in":
            if min(at[2] - at[0], at[3] - at[1]) < SMALL * self.scale(s):
                return "It does not get any smaller. Say click."
            s.grid, self.outcome = s.grid + [at], "Went into that square."
            return self.paint(s) and None
        x, y = middle(at)
        sight = self.sight(s)
        hits = [r for r in sight.rows.values() if "at" in r and r["role"] in COUNT and r["enabled"] and r["at"][0] <= x < r["at"][2] and r["at"][1] <= y < r["at"][3]]
        row = min(hits, key=lambda r: (r["at"][2] - r["at"][0]) * (r["at"][3] - r["at"][1]), default=None)
        if row:
            back = self.do(s, row, sight, dict(verb="click"), window)
        else:
            back = self.painted(window, x, y)
        self.hide()                             # it has done its work, and what came of it lies under it
        return back

    def painted(self, window, x, y):
        """A spot in a picture. With words on it these are weighed like a button's, without any he is asked."""
        window.look()
        look = window.sight if window.painted else None
        if not look:
            raise Trouble("there is nothing there that I can press")
        look.given, look.sent = look.read, 1.0
        step = dict(do="point", target="that spot", at=[(x - look.corner[0]) / look.k, (y - look.corner[1]) / look.k])
        try:
            row = look.spot(step, window.painted)
        except ValueError as e:
            raise Trouble(str(e))
        said = row["label"] or row["value"]
        step.update(target=said[:80]) if said else step.update(careful="Press that spot, which has no words on it")
        self.host.terppilot.act(step, window)
        self.outcome = f"Pressed {step['target']}."

    # ---- on the glass -----------------------------------------------------
    def paint(self, s, sight=None, wait=False):
        """One small number for each control, or the lines of the grid, on the monitors they are on."""
        marks, lines, size, screens = {}, [], 12, self.host.screens()
        at = lambda x, y: next((z for z in screens if z["x"] <= x < z["x"] + z["w"] and z["y"] <= y < z["y"] + z["h"]), None)
        if s.grid:
            l, t, r, b = s.grid[-1]
            n = 3 if min(r - l, b - t) / 3 >= SMALL * self.scale(s) else 1        # the last square has only its middle marked, where the press goes
            lines = [[l + i * (r - l) / n, t, l + i * (r - l) / n, b] for i in range(n + 1)] + [[l, t + i * (b - t) / n, r, t + i * (b - t) / n] for i in range(n + 1)]
            size = min(17, .85 * min(r - l, b - t) / n / self.scale(s))
            for k in range(1, 10) if n == 3 else "+":
                x, y = middle(cell(s.grid[-1], k) if n == 3 else s.grid[-1])
                if z := at(x, y):
                    marks.setdefault(z["id"], []).append((k, x - .3 * size * z["scale"], y + .36 * size * z["scale"]))
        else:
            by = {n: m["at"] for n, m in s.marks.items()}, [r["at"] for r in sight.body if r["role"] == "Text"], s.frame
            if by == s.laid and self.sent and not wait:
                return True                     # nothing has moved
            s.laid = by
            for n, x, y in lay(s.marks, by[1], s.frame, self.scale(s)):
                if z := at(x, y):
                    marks.setdefault(z["id"], []).append((n, x, y))
        return self.push(marks, lines, screens, wait, size)

    def push(self, marks, lines, screens=(), wait=False, size=12):
        """Each monitor gets all of its own at once, in its own pixels. wait: until the numbers are really there."""
        now = {}
        for z in screens:
            if mine := marks.get(z["id"]):
                now[z["id"]] = dict(size=round(size, 1), marks=[[n, round(x - z["x"], 1), round(y - z["y"], 1)] for n, x, y in mine],
                                    lines=[[round(v - z["xy"[i % 2]], 1) for i, v in enumerate(q)] for q in lines])
        self.acks, waits = {}, []
        for id in {*now, *self.sent}:
            m = now.get(id)
            if m == self.sent.get(id) and not wait:
                continue
            self.seq += 1
            if m:
                self.host.shell("show-overlay", screen=id)
                waits.append(self.acks.setdefault(self.seq, threading.Event()))
            self.host.push(t="draw", op="digits", screen=id, seq=self.seq, **(m or dict(marks=[], lines=[])))
        self.sent = now
        return not wait or bool(waits) and all(x.wait(2) for x in waits)

    def clicked(self, d):
        """Word from a drawing page."""
        if d["t"] == "digits done":
            if d.get("seq") in self.acks:
                self.acks[d["seq"]].set()
        elif self.sent.get(d.get("screen")):    # it was opened again
            self.host.push(t="draw", op="digits", screen=d["screen"], seq=0, **self.sent[d["screen"]])

    # ---- as long as they are up -------------------------------------------
    def watch(self, s):
        """The numbers go with their controls, and go away with the window. While something slides they are off."""
        page.client()
        due, took, hwnd = 0.0, 0.0, w.HWND(s.hwnd)
        while self.shown is s:
            time.sleep(.1)
            there = u.IsWindow(hwnd) and u.IsWindowVisible(hwnd) and not u.IsIconic(hwnd) and getattr(self.host.desktop, "front", None) == s.front
            mark = changes.mark(s.hwnd) if there else None          # not under the lock: a window that hangs answers late
            with self.lock:
                if self.shown is not s:
                    return
                if not there or s.grid and frame(s.hwnd) != s.frame:
                    return self.hide(True)
                if s.grid or s.busy:
                    continue
                if (spots := s.spots()) != s.at:
                    s.at, due = spots, 0.0
                    self.push({}, [])
                    continue
                now = time.perf_counter()
                if now < due or self.sent and mark and mark == s.sight.since and now - s.read < max(2, 20 * took):
                    continue
                try:
                    if not self.look(s):
                        return self.hide(True)
                except Exception as e:              # it is closing, or in the middle of something: look again
                    self.host.log("numbers", trouble=repr(e)[:200])
                took = time.perf_counter() - now
                due = now + max(.4, 6 * took)       # a page that never rests is read a sixth of the time at most

    # ---- the end ----------------------------------------------------------
    def busy(self):
        return bool(self.shown)

    def stop(self):
        """At once: somebody may be reading a slow window under the lock, and everything else that has to stop comes after this."""
        if self.shown:
            self.shown, self.gone = None, 0.0
            threading.Thread(target=self.wipe, daemon=True).start()

    def wipe(self):
        with self.lock:
            if not self.shown:                  # he may have asked for new ones meanwhile
                self.push({}, [])

    def close(self):
        self.shown = None
