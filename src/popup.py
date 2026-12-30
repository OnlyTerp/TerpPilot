"""Menus of programs that paint everything themselves, such as Blender and Godot.

Windows knows nothing of such a menu, and it closes as soon as the mouse leaves it or another window is in front. So a whole path is chosen in one go, while the program is in front for
a moment (deaf.py lends his mouse for that): press the first word, read from the picture what came up, press the next word in there. A name that is not in there presses nothing.
A menu that a single press opened is read before it closes, so that the brain can name the rest.
"""
import difflib
import re
import time

import cv2
import numpy as np

import chords
import knobs
import native
import sight
import strokes
from native import c, u, w

SPARE = re.compile(r"[^\w]+", re.U)
FEW = 60                        # so many entries of a menu are told


def flat(text):
    return SPARE.sub("", str(text or "").casefold().replace("&", "and"))


# ---- looking -------------------------------------------------------------------
def family(hwnd):
    """The menus and dialogs of this window that are windows of their own, the lowest first. Godot makes one for each menu."""
    pid = w.DWORD()
    u.GetWindowThreadProcessId(w.HWND(hwnd), c.byref(pid))
    return [h for h in reversed(knobs.tops(pid.value)) if h != hwnd and native.part_of(h, hwnd) and not u.IsIconic(h)]


def whole(hwnd):
    """The window with its open menus over it: (picture, where its corner is on the screen, its menus as {window: box})."""
    parts = []
    for h in [hwnd, *family(hwnd)]:
        try:
            image, (x, y) = strokes.picture(h)
        except (strokes.Trouble, ValueError, OSError):
            if h == hwnd:
                raise
            continue                            # it has just closed
        if image.size:
            parts.append((h, image, x, y))
    left, top = min(p[2] for p in parts), min(p[3] for p in parts)
    right, bottom = max(p[2] + p[1].shape[1] for p in parts), max(p[3] + p[1].shape[0] for p in parts)
    page = np.zeros((bottom - top, right - left, 3), np.uint8)
    for _, image, x, y in parts:
        page[y - top:y - top + image.shape[0], x - left:x - left + image.shape[1]] = image
    return page, (left, top), {h: (x, y, x + i.shape[1], y + i.shape[0]) for h, i, x, y in parts[1:]}


def differs(a, b, least=8):
    """Where two looks differ, on the screen: (mask, its corner). A menu can hang out over the window, so they need not have the same size."""
    (one, at, _), (two, to, _) = a, b
    x, y = min(at[0], to[0]), min(at[1], to[1])
    right, bottom = max(at[0] + one.shape[1], to[0] + two.shape[1]), max(at[1] + one.shape[0], to[1] + two.shape[0])

    def on(image, corner):
        if corner == (x, y) and image.shape[:2] == (bottom - y, right - x):
            return image
        page = np.zeros((bottom - y, right - x, 3), np.uint8)
        page[corner[1] - y:corner[1] - y + image.shape[0], corner[0] - x:corner[0] - x + image.shape[1]] = image
        return page
    return cv2.absdiff(on(one, at), on(two, to)).max(axis=2) > least, (x, y)


def came(before, now, beside=None):
    """The menu that is there now and was not before, as a box on the screen: a window of its own, or the largest patch that looks different and has room for lines.
    beside: the menu it came out of, where an entry lights up as well."""
    if new := [box for h, box in now[2].items() if h not in before[2]]:
        return new[-1]
    mask, (x, y) = differs(before, now)
    if mask.mean() > .8:                        # another picture altogether
        return None
    if beside:
        l, t, r, b = beside
        mask[max(0, t - y):max(0, b - y), max(0, l - x):max(0, r - x - 4)] = False
    _, _, stats, _ = cv2.connectedComponentsWithStats(cv2.dilate(mask.astype(np.uint8), np.ones((13, 13), np.uint8)))
    big = [s for s in stats[1:] if s[2] >= 50 and s[3] >= 40]
    if not big:
        return None
    a, b, wide, high = (int(v) for v in max(big, key=lambda s: s[2] * s[3])[:4])
    return x + a, y + b, x + a + wide, y + b + high


def settle(hwnd, before, wait=.9, pause=time.sleep):
    """Look until something is different and holds still. The last look, whatever it shows."""
    end, last, new = time.perf_counter() + wait, None, False
    while True:
        now = whole(hwnd)
        if last is not None and new and not differs(last, now)[0].any():
            return now
        new = new or int(differs(before, now)[0].sum()) >= 14
        last = now
        if time.perf_counter() > end:
            return now
        pause(.04)


def gone(before, open_, later, box):
    """Did it close again? Then the place looks as it did before, and not as it did while the menu was open."""
    def part(a, b):
        mask, (x, y) = differs(a, b)
        l, t, r, b_ = box
        return float(mask[max(0, t - y):b_ - y, max(0, l - x):r - x].mean() or 0)
    return part(before, open_) > .02 and part(before, later) < .3 * part(open_, later)


def shut(open_, now, box):
    """Is this menu closed? One that led to another stays where it is."""
    mask, (x, y) = differs(open_, now)
    l, t, r, b = box
    return float(mask[max(0, t - y):b - y, max(0, l - x):r - x].mean() or 0) > .2


def lines(look, box, reader):
    """What stands in the menu, from the top: [(name, middle of it on the screen)]. A shortcut at its right end is not part of the name."""
    page, (x, y), _ = look
    l, t, r, b = max(0, box[0] - x), max(0, box[1] - y), box[2] - x, box[3] - y
    part = np.ascontiguousarray(page[t:b, l:r])
    if min(part.shape[:2]) < 8:
        return []
    words = sorted((word for line in sight.lines_in(part, reader, 1.0) for word in line), key=lambda q: q[2] + q[4] / 2)
    rows = []
    for q in words:
        middle = q[2] + q[4] / 2
        if rows and abs(middle - rows[-1][0]) < .5 * max(8, q[4]):
            rows[-1][1].append(q)
        else:
            rows.append((middle, [q]))
    out = []
    for _, row in rows:
        row.sort(key=lambda q: q[1])
        runs = [[row[0]]]
        for q in row[1:]:
            last = runs[-1][-1]
            if q[1] - last[1] - last[3] > 1.6 * max(q[4], last[4]):
                runs.append([q])
            else:
                runs[-1].append(q)
        runs = [run for run in runs if len(flat("".join(q[0] for q in run))) > 1]
        if runs:
            run = runs[0]
            name = " ".join(q[0] for q in run).strip(" .\u2026>\u25b8\u25ba|")
            out.append((name, (round(x + l + (run[0][1] + run[-1][1] + run[-1][3]) / 2), round(y + t + np.mean([q[2] + q[4] / 2 for q in run])))))
    return out


def shorn(name):
    """Without the picture in front of it, which is often read as one or two letters."""
    first, _, rest = name.partition(" ")
    return rest if rest and len(flat(first)) < 3 else name


def pick(want, names):
    """Which of them is meant: the same words first, then words that begin the same, then a word that was read a little wrong. Two that fit alike are none."""
    goal = flat(want)
    if not goal:
        return None
    all_ = [(flat(n), flat(shorn(n))) for n in names]
    for test in (lambda n: n[0] == goal, lambda n: n[1] == goal, lambda n: len(goal) > 2 and (n[0].startswith(goal) or n[1].startswith(goal))):
        if hits := [i for i, n in enumerate(all_) if test(n)]:
            return hits[0] if len(hits) == 1 else None
    near = sorted(((max(difflib.SequenceMatcher(None, goal, x).ratio() for x in n), i) for i, n in enumerate(all_)), reverse=True)
    return near[0][1] if near and near[0][0] >= .8 and (len(near) < 2 or near[0][0] - near[1][0] > .06) and len(goal) > 3 else None


# ---- where the first word is -------------------------------------------------------
def openers(window, name):
    """The words in the window that can open this menu: such as stand in a row with others, as a menu bar does. Elsewhere only the one that nothing else is called like."""
    rows = [(i, r) for i, r in (window.painted or {}).items() if r.get("label") and r.get("at") and r["role"] != "Edit"]
    hits, at = [], {}
    for i, r in rows:
        if flat(r["label"]) == flat(name) and not any(abs(r["at"][0] - x) < 12 and abs(r["at"][1] - y) < 12 for x, y in at.values()):
            hits.append(i)
            at[i] = tuple(r["at"][:2])
    if len(hits) < 2:
        return hits
    # A neighbouring logo may have been assigned the first word of the bar.
    words = [i for i in hits if window.painted[i]["role"] != "Icon"]
    return [i for i in words or hits if strip(window, i)]


def strip(window, id):
    """Does it stand in a row with other words, as in a menu bar?"""
    x, y = window.painted[id]["at"][:2]
    return sum(bool(r.get("label")) and r["role"] != "Icon" and abs(r["at"][1] - y) < 5 and 0 < abs(r["at"][0] - x) < 420 for r in window.painted.values() if r.get("at")) > 1


def place(window, id):
    """The middle of a painted row, on the screen."""
    s = window.sight
    x, y = sight.middle(s.outer(window.painted[id]["box"]))
    return round(x), round(y)


# ---- choosing ------------------------------------------------------------------------
def way(path):
    return " > ".join(map(str, path))


def native_opener(window, label):
    items = [row for row in window.rows.values() if row.get("role") == "MenuItem" and knobs.frame(row)
             and knobs.flat(row.get("label")) == knobs.flat(label)]
    return items[0] if len(items) == 1 else None


def can_open(window, path):
    return bool(native_opener(window, path[0]) or len(openers(window, path[0])) == 1 or shortcut(window, path))


def shortcut(window, path):
    """Only known, non-destructive bindings. Never execute a chord read out of a picture."""
    if len(path) != 2:
        return None
    names = tuple(map(knobs.flat, path))
    key = {("file", "new"): "ctrl+n", ("file", "open"): "ctrl+o", ("edit", "find"): "ctrl+f",
           ("edit", "replace"): "ctrl+h", ("edit", "preferences"): "ctrl+p"}.get(names)
    if not key:
        return None
    hwnd = window.at["window_id"]
    if hit := chords.meant(hwnd, key):
        return key if tuple(map(knobs.flat, hit[0])) == names and not u.GetMenuState(hit[3], hit[4], 0x400) & 3 else None
    import deaf
    app = deaf.name(hwnd).partition("|")[0]
    if key in ("ctrl+n", "ctrl+o") and re.fullmatch(r"krita\.exe|gimp(?:-\d+\.\d+)?\.exe", app):
        return key
    if key == "ctrl+p" and app == "audacity.exe":
        return key
    return None


def choose(me, window, path, id=None, drops=False, verify=None, confirm=None):
    """The whole path in one go. id: the word that opens it, or the thing whose right-click menu is meant. drops: it is a list that opens at a press. Gives what knobs.menu gives: [] when it was chosen, and the names when the path only led to a menu. A ValueError says what was in the menu instead."""
    import deaf
    import physical
    hwnd, keys = window.at["window_id"], None
    path = [str(x) for x in path]
    opener = native_opener(window, path[0]) if verify else None
    binding = shortcut(window, path) if verify and not opener and not openers(window, path[0]) else None
    if binding and not me.risk(dict(do="key", keys=binding), window):
        def chord(hand):
            verify()
            if confirm:
                confirm(path)
            if shortcut(window, path) != binding:
                raise ValueError("The menu shortcut changed.")
            modifiers, code = chords.number(*chords.read(binding), hwnd)
            hand.chord([chords.HELD[key][0] for key in modifiers] + [code])
        r = deaf.lend(me, window, "keys", chord, keys=True)
        if not r["ok"]:
            raise ValueError(r["text"])
        return []
    if not verify and id is None and path and getattr(me, "popped", None) == (hwnd, path[0]) and (it := chords.read(path[0])):
        if me.risk(dict(do="key", keys=path[0]), window):
            raise ValueError("That shortcut needs to be approved separately.")
        keys = it
    if id is not None:
        if id not in (window.painted or {}):
            raise ValueError("that word is not there any more")
        first = [id]
        if path and flat(path[0]) == flat(window.painted[id].get("label")):
            path = path[1:]
        path = [window.painted[id].get("label") or "?"] + path
        rights = not drops and not strip(window, id)
        if rights:                              # the right-click menu first. In there is not what a list at that place has, and nothing was pressed then
            first = [(id, "right")] + [id] * (window.painted[id]["role"] != "Button")
    elif not keys:
        first = [None] if opener else openers(window, path[0])
        if len(first) != 1:
            raise ValueError(f"there is no menu called {path[0]!r} to be seen, or several things are. Give the number of the word that opens it as id, with the path from there")
    result, reader, first = [], window.eyes, [None] if keys else first

    def escape(hand, times):
        for _ in range(times):
            hand.chord([27])
            hand.pause(.05)

    final = None

    def through(hand, start):
        """From one opener to the end. False: this one opened something else."""
        nonlocal final
        entry = start
        if keys:
            before = whole(hwnd)
            modifiers, code = chords.number(*keys, hwnd)
            hand.chord([chords.HELD[key][0] for key in ("ctrl", "alt", "shift", "win") if key in modifiers] + [code])
        else:
            start, button = start if isinstance(start, tuple) else (start, "left")
            if verify:
                verify()
            if opener:
                el = knobs.element(window, opener)
                if not el or not el.CurrentIsEnabled or el.CurrentIsOffscreen or el.CurrentName != opener["label"]:
                    raise ValueError("The menu bar changed.")
                at = tuple(map(round, sight.middle(knobs.frame(opener))))
            else:
                if not window.sight.same_target(window, window.painted[start]):
                    raise ValueError("That menu moved.")
                at = place(window, start)
            if why := native.unsafe_point(hwnd, *at):
                raise ValueError(why)
            hand.move(*at, target=True)
            hand.pause(.09)                     # it lights up under the mouse, and that is not the menu
            before = whole(hwnd)
            hand.click(*at, button=button)
        box = None
        for n in range(1, len(path) + 1):
            parent, end = box, time.perf_counter() + (1.8 if n == 1 or n < len(path) else .5)
            while True:                         # the word lights up first, and a slow program shows the menu much later
                now = settle(hwnd, before, pause=hand.pause)
                box = came(before, now, parent)
                if n == 1 and box and box[3] - box[1] < 74 and not keys and box[0] <= at[0] <= box[2] and box[1] <= at[1] <= box[3]:
                    box = None
                if box or time.perf_counter() > end or parent and shut(before, now, parent):
                    break
                hand.pause(.05)
            if n > 1 and n == len(path) and shut(before, now, parent):
                return True                     # that was no menu any more but the command itself
            if not box:
                if n > 1:
                    escape(hand, n)
                    raise ValueError(f"{way(path[:n])} is no menu, so nothing was chosen from it. It may have been carried out: look")
                if len(first) > 1:
                    return False
                raise ValueError(f"no menu came up for {path[0]!r}")
            there = lines(now, box, reader)
            if n == len(path):
                escape(hand, n)
                result.extend(path + [name] for name, _ in there[:FEW])
                return True
            i = pick(path[n], [name for name, _ in there])
            if i is None:
                escape(hand, n)
                if n == 1 and len(first) > 1 and entry != first[-1]:
                    return False
                raise ValueError(f"there is no single {path[n]!r} in {way(path[:n])}, so nothing was chosen. There is: " + ", ".join(name for name, _ in there[:FEW]))
            if confirm:
                actual = there[i][0]
                if knobs.bare(knobs.flat(actual)) != knobs.bare(knobs.flat(path[n])):
                    escape(hand, n)
                    raise ValueError("The menu entry didn't match exactly, so I didn't press it.")
                confirm(path[:n] + [actual])
            if flat(shorn(there[i][0])) != flat(path[n]) and flat(there[i][0]) != flat(path[n]):
                if verify:
                    escape(hand, n)
                    raise ValueError("The menu entry didn't match exactly, so I didn't press it.")
                wrote, path[n] = path[n], shorn(there[i][0])
                if me.risk(dict(do="menu", path=path[:n + 1]), window) and not me.risk(dict(do="menu", path=path[:n] + [wrote]), window):       # nobody said yes to that
                    escape(hand, n)
                    raise ValueError(f"the entry there is called {path[n]!r}, so nothing was chosen. Take it by that name if it is the one")
            me.check()
            before = now
            hand.move(*there[i][1], target=True)
            hand.pause(.05)
            if n + 1 < len(path):
                lit = settle(hwnd, before, .5, hand.pause)      # some open what is behind an entry under the mouse, others want a press
                if came(before, lit, box):
                    continue
                if confirm:
                    escape(hand, n)
                    raise ValueError("I couldn't confirm that entry opens a submenu.")
            if verify:
                verify()
            me.check()
            if n + 1 != len(path):
                hand.click(*there[i][1])
                continue
            final = set(knobs.tops(window.at["pid"])), hand.downs
            hand.click(*there[i][1])
            if deaf.menu_window(window, final[0]):
                return True
        return True

    def act(hand):
        for start in first:
            try:
                if through(hand, start):
                    return
            except physical.DeliveryError as e:
                # A picker can take focus on button down or while looking
                # for a submenu. No further input, even in the new window.
                if (not final or str(e) != "the front window changed" or hand.downs == final[1]
                        or hand.backend.interrupted or not knobs.until(lambda: deaf.menu_window(window, final[0]), .55)):
                    raise
                return
        raise ValueError(f"none of the words {path[0]!r} opens a menu with {path[1]!r} in it, so nothing was chosen" if len(path) > 1 else f"no menu came up for {path[0]!r}")
    r = deaf.lend(me, window, "mouse", act, keys=bool(keys), menu=True)
    if not r["ok"]:
        raise ValueError(r["text"])
    if not result and r["back"]:                # chosen, and nothing looks different
        me.told.append(f"{way(path)} was chosen, but nothing in the picture changed. Look whether it did anything before you say so")
    return result


# ---- is a text box open -----------------------------------------------------------------
BUSY = re.compile(r"(?:\b|_)(?:Confirm|Cancel|All|Paste)\b")


def writes(hwnd, reader, pause=time.sleep):
    """Is there an open text box, or something that waits for a number? In such programs a letter is a command otherwise, X deletes in Blender.
    Blender says at the bottom what the keys do now; elsewhere the cursor blinks."""
    import deaf
    look = whole(hwnd)
    page = look[0]
    if deaf.name(hwnd).startswith("blender"):
        size = native.zoom(hwnd)
        foot = page[-round(48 * size):, :round(660 * size)]
        for k in (3, 2):                        # small grey letters between pictures of keys: no one size reads them all
            big = cv2.copyMakeBorder(cv2.resize(foot, None, fx=k / size, fy=k / size, interpolation=cv2.INTER_CUBIC), 40, 40, 40, 40, cv2.BORDER_REPLICATE)
            if BUSY.search(" ".join(q[0] for line in reader.words(cv2.imencode(".bmp", big)[1].tobytes()) for q in line)):
                return True
        return False
    end, seen = time.perf_counter() + 1.3, np.zeros(page.shape[:2], bool)
    while time.perf_counter() < end:
        pause(.06)
        now = whole(hwnd)
        if now[0].shape != page.shape:
            return False
        seen |= differs(look, now, 24)[0]
        ys, xs = np.nonzero(seen)
        if len(xs):
            wide, high = xs.max() - xs.min() + 1, ys.max() - ys.min() + 1
            if wide <= 4 and 8 <= high <= 70:
                return True
    return False


def spot(me, hwnd, his, there):
    """Where the pointer has to be for a key. Blender gives a key to the part under the mouse: where TerpPilot pointed on purpose, where he points when he works in there himself (there), and else
    the middle, which is the part that he works in."""
    l, t, r, b = native.inside(hwnd)
    middle = [(round(l + (r - l) * x), round(t + (b - t) * y)) for y in (.5, .35, .65) for x in (.5, .35, .65)]        # something that always lies on top can cover the first
    hover = (getattr(me, "hover", None) or {}).get(hwnd)
    return next((p for p in ([hover] if hover else []) + [his] * there + middle if u.GetAncestor(u.WindowFromPoint(w.POINT(*p)), 2) == hwnd), None)
