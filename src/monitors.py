"""Several screens: which one he means, and where a window or a drawing belongs on another one.

Only arithmetic, so that it can be tried with screens nobody here has (lab/monitors_test.py). A box is left, top, right, bottom in
the pixels of all screens together: the main screen begins at 0, 0, and what lies left of it or above it is below zero.
"""
import re

SIDE = dict(left="left", right="right", top="top", upper="top", above="top", bottom="bottom", lower="bottom", below="bottom", underneath="bottom")
NUMBER = dict(first=1, one=1, main=1, primary=1, second=2, secondary=2, two=2, third=3, three=3, fourth=4, four=4)
WHICH = "|".join([*SIDE, "middle", "center", "centre", "left hand", "right hand", "other", "next", "previous", *(n for n in NUMBER if n not in ("one", "two", "three", "four"))])
COUNTED = r"(?:number )?(?:one|two|three|four|[1-4])"
# "the left screen", "my second monitor", "the one above" and "monitor two"; "one" alone only where a screen can be meant
NAME = rf"(?:(?:the |my |your )?(?:{WHICH})(?: (?:screen|monitor|display)| one)|(?:the |my |your )?(?:screen|monitor|display) (?:{COUNTED}|(?:on|to) (?:the |my )?(?:left|right|top|bottom)|above|below|underneath|in the middle))"
ON = re.compile(rf"\bon(?:to)? ({NAME})")
NEAR = 12           # pixels: this close to an edge, a window is on it


def word(name):
    """One word for the screen he means: left, right, top, bottom, middle, other, next, previous, over, here, or its number. Nothing when these words mean none."""
    for x in sorted(re.findall(r"[a-z]+|\d+", str(name or "over").casefold()), key="over".__eq__):        # "over to the left" is the left one
        if x in SIDE:
            return SIDE[x]
        if x in ("middle", "center", "centre"):
            return "middle"
        if x in ("main", "primary"):
            return "main"
        if x in ("other", "next", "previous", "over"):
            return x
        if x in ("this", "same", "current", "here"):
            return "here"
        if x in NUMBER and x != "one" or x.isdecimal():
            return ("first", "second", "third", "fourth")[n - 1] if 0 < (n := NUMBER.get(x) or int(x)) < 5 else None
    return "first" if re.search(r"\bone\b", str(name)) else None


def said(text):
    """The one screen he names in a sentence as the place for something, or nothing. "On the second one" can be anything, so without the word screen only left and right count."""
    found = {word(x) for x in ON.findall(" ".join(re.findall(r"[\w']+", str(text).casefold()))) if not x.endswith(" one") or re.search(r"\b(?:left|right|screen|monitor|display)\b", x)}
    return found.pop() if len(found) == 1 else None


def shared(a, b):
    """How much two boxes have in common, in pixels."""
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def on(boxes, box):
    """The screen that has the middle of this box, else most of it, else the nearest one: its place in the list."""
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    off = lambda b: max(b[0] - x, 0, x - b[2] + 1) ** 2 + max(b[1] - y, 0, y - b[3] + 1) ** 2
    return min(range(len(boxes)), key=lambda i: (off(boxes[i]) > 0, -shared(boxes[i], box), off(boxes[i])))


def which(boxes, main, now, name):
    """The screen he means, as its place in the list. now: the one it is on. Raises ValueError, with words for him, when none fits."""
    want, all_ = word(name), range(len(boxes))
    if want is None:
        raise ValueError(f"I do not know which screen {name!r} is; say left, right, main, second or other")
    if want in ("main", "first") or want == "over" and now != main:
        return main
    if want == "here":
        return now
    row = sorted(all_, key=lambda i: ((boxes[i][0] + boxes[i][2]) / 2, boxes[i][1]))             # from left to right
    if want in ("other", "next", "over", "previous"):       # said again and again it comes to every screen
        return row[(row.index(now) + (-1 if want == "previous" else 1)) % len(row)]
    if want in ("second", "third", "fourth"):               # the main one is the first, the others follow from left to right
        order = [main] + [i for i in row if i != main]
        if NUMBER[want] > len(order):
            raise ValueError(f"there are only {len(order)} screens")
        return order[NUMBER[want] - 1]
    if want == "middle":
        if len(row) % 2 and all(boxes[a][2] <= boxes[b][0] + NEAR for a, b in zip(row, row[1:])):
            return row[len(row) // 2]
        raise ValueError("there is no screen in the middle; say left, right, top or bottom")
    k, last = want in ("top", "bottom"), want in ("right", "bottom")
    middle = lambda i: (boxes[i][k] + boxes[i][k + 2]) / 2 * (-1 if last else 1)
    # On that side is only what lies wholly beside another one: of two screens one above the other, neither is the left one.
    side = [i for i in all_ if any(boxes[b][k + 2] <= boxes[i][k] + NEAR if last else boxes[i][k + 2] <= boxes[b][k] + NEAR for b in all_ if b != i)]
    if not side:
        raise ValueError(f"none of your screens is {dict(top='above', bottom='below').get(want, want + ' of')} another one")
    most = min(map(middle, side))
    side = [i for i in side if middle(i) - most < .25 * (boxes[i][k + 2] - boxes[i][k])]          # as far out as each other: the one it is on, else the one straight across
    across = lambda i: min(boxes[i][3 - k], boxes[now][3 - k]) - max(boxes[i][1 - k], boxes[now][1 - k])
    return now if now in side else max(side, key=lambda i: (across(i), -middle(i)))


def land(box, old, new, k=1.0, fixed=False):
    """Where a window goes on another screen. old and new: the two screens without their taskbars. k: how much larger the new one shows everything.
    What was at an edge is at that edge again, with the same share of the screen; anything else keeps its size and its place in between, and fits. fixed: its size cannot change."""
    out = [0, 0, 0, 0]
    for a, b in ((0, 2), (1, 3)):
        size, room, space, low, high = box[b] - box[a], old[b] - old[a], new[b] - new[a], box[a] - old[a], old[b] - box[b]
        at_low, at_high = abs(low) <= NEAR, abs(high) <= NEAR
        want = round(size * k) if fixed or not (at_low or at_high) or size < .24 * room else space if at_low and at_high else round(space * min(1, size / room))
        want = want if fixed else min(want, space)
        far = 0 if at_low else 1 if at_high else min(1, max(0, low / (room - size))) if room > size else .5
        out[a] = new[a] + max(0, round(far * (space - want)))
        out[b] = out[a] + want
    return tuple(out)


def inside(box, area):
    """The box, moved so that it lies in this area, and smaller only if it has to be."""
    wide, high = min(box[2] - box[0], area[2] - area[0]), min(box[3] - box[1], area[3] - area[1])
    x, y = max(area[0], min(box[0], area[2] - wide)), max(area[1], min(box[1], area[3] - high))
    return x, y, x + wide, y + high


def seen(box, boxes):
    """Can he get hold of it: is enough of its upper edge on a screen?"""
    bar = box[0], box[1], box[2], min(box[3], box[1] + 40)
    return any(min(b[2], bar[2]) - max(b[0], bar[0]) >= min(120, box[2] - box[0]) and min(b[3], bar[3]) - max(b[1], bar[1]) >= 20 for b in boxes)


def again(row, boxes, main):
    """The screen a window of a saved layout belongs on now: the one it was on, else one of that size that is not the main one, else the one with its number. The main one when its screen is not there."""
    size = lambda b: (b[2] - b[0], b[3] - b[1])
    if tuple(row["screen"]) in boxes:
        return boxes.index(tuple(row["screen"]))
    if row["main"] or row["n"] >= len(boxes) or len(boxes) < 2:        # with one screen left there is no other: a laptop that stood to the left of the main screen was number 0
        return main
    others = [i for i in range(len(boxes)) if i != main]
    return next((i for i in others if size(boxes[i]) == size(row["screen"])), row["n"] if row["n"] != main else others[0])


def same(old, new):
    """Which screen of a new list is which of the old one: {old place: new place}. By the name Windows gives them, else by where they lie."""
    out = {}
    for i, a in enumerate(old):
        at = lambda s: (s["x"], s["y"], s["w"], s["h"])
        hit = next((j for j, b in enumerate(new) if j not in out.values() and (a["name"] == b["name"] if a.get("name") and b.get("name") else at(a) == at(b))), None)
        if hit is not None:
            out[i] = hit
    return out
