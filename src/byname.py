"""Steps for a control that is not on the screen yet: click "Create", set "New name" "Lisbon".

The brain knows what most dialogs say before they open. With names instead of numbers it writes the steps in one right behind the step that opens it,
and need not be asked again. When such a step is due, this looks for the control and gives the step its number. From there on it is a step like any other:
whether he has to be asked is told by what the control itself says at that moment, never by what the brain called it.

Nothing is pressed unless exactly one control has that name, and that one was not there before: the "Save" behind a dialog is not the "Save" in it.
"""
import re
import time
import unicodedata

import effects
import knobs
import pilot
import small

OPENS = {"click", "menu", "key", "point"}            # after one of these something new can come up
FILLED = {"Edit", "ComboBox", "Spinner", "Slider", "Document"}
SILENT = {"Text", "TitleBar", "Window", "Pane", "Group", "Custom", "Image", "ScrollBar", "Thumb", "Separator", "Edit", "ComboBox", "Spinner", "Document"}      # nobody means one of these with a press by name
WAIT, CALM, WRONG = 2.0, .3, .3         # seconds: for it to come up; that a page has to stand still; after which a dialog is not the one that was expected


def flat(name):
    """A name as it is compared. A dialog writes "File &name:" for what everybody calls File name."""
    return knobs.flat(unicodedata.normalize("NFKC", str(name or "")).replace("\u2019", "'")).rstrip(" :*")


def bare(name):
    """Does it only answer a question, without a word about what happens then? For that one the question has to be read first."""
    return effects.vague(flat(name)) == "no" or bool(effects.PLAIN_YES.fullmatch(flat(name)))


def dialogs(tree, whole=False):
    """The windows inside a normal window: for every control in one, which one that is, as (its title, the how many-th with that title). whole: all that it is in, from the outside in."""
    out, open_, count = {}, [], {}
    for n, line in enumerate(tree.split("\n")):
        deep = len(line) - len(line.lstrip())
        while open_ and open_[-1][0] >= deep:
            open_.pop()
        if n and (m := re.match(r'\s*- (?:\[(\d+)\] )?Window\b(?: "(.*?)"(?= \[|\s*$))?', line)):
            title = m[2] or ""
            count[title] = count.get(title, 0) + 1
            open_.append((deep, (title, count[title])))
        if open_ and (m := re.match(r"\s*- \[(\d+)\] ", line)):
            out[int(m[1])] = [x for _, x in open_] if whole else open_[-1][1]
    return out


def fresh(then, rows, window):
    """The controls of the dialogs that have come since, and which dialog each is in. What stood in one that is gone may be the same one with another title:
    "Plan.txt" turns into "Plan.txt *" with the first letter typed."""
    had, now = dialogs(then), dialogs(window.tree)
    says = lambda r: (r["role"], flat(r.get("label")))
    gone = {says(rows[i]) for i, box in had.items() if i in rows and box not in now.values()}
    return {i: box for i, box in now.items() if box not in had.values() and not (i in window.rows and says(window.rows[i]) in gone)}


def middle(row):
    a, f = row.get("at") or (), row.get("frame")
    return ((a[0] + a[2]) / 2, (a[1] + a[3]) / 2) if len(a) == 4 else (f["x"] + f["w"] / 2, f["y"] + f["h"] / 2) if f else None


class Names:
    """What the brain was told of a window, and how far it has got there since by names alone."""

    def __init__(self, window, ran):
        self.at, self.rows, self.tree, self.url = window.at["window_id"], window.rows, getattr(window, "tree", ""), getattr(window, "url", "")
        self.body = getattr(window, "body", ())
        self.ran, self.inside = ran, set()                  # how many steps had run by then; the dialogs in which something was filled in by its name

    def opened(self, steps):
        """Has anything run since then that can bring something up?"""
        return any(s["do"] in OPENS for s in steps[self.ran:])

    def mixed(self, window, meant, step):
        """Has a dialog come up that has one more control of this role and name? Then nobody knows which of them the number from before belongs to.
        One found by its name was in that dialog, and still has to be: the window can have been read again since."""
        same = lambda rows: {i for i, r in rows.items() if (r["role"], r.get("label")) == tuple(meant)}
        came = same(window.rows) & set(fresh(self.tree, self.rows, window)) if window.at["window_id"] == self.at and same(self.rows) else ()
        return bool(came) and not ("called" in step and step["id"] in came)

    def find(self, me, step, window):
        """The step with the number of the one control that has its name, and what that control is: role and name."""
        said, page, new = str(step["name"]), hasattr(window, "tap"), self.opened(me.steps)
        if window.at["window_id"] != self.at or window.blind or not flat(said) or any(s["do"] not in pilot.ACTIONS for s in me.steps[self.ran:]):         # another page, or who knows what
            raise pilot.Unseen(f"{said!r} cannot be found by its name here")
        if not (me.steps and "called" in me.steps[-1]):
            self.inside.clear()
        begun, since, last = time.perf_counter(), 0.0, None
        while True:
            me.check()
            (window.steady if page else window.read)()
            box, hits, why = self.on_page(step, window, new, me.steps) if page else self.in_window(step, window, new)
            now, state = time.perf_counter(), (box, hits, getattr(window, "url", ""))
            if state != last or page and window.coming():
                last, since = state, now
            still, one = now - since, len(hits) == 1 and window.rows[hits[0]].get("enabled") is not False       # "Create" may only wake up once there is a name
            if one and (not new or box and box in self.inside or still > CALM * page):
                break
            if not new or now - begun > WAIT or still > WRONG * (1 + page) and (box or len(hits) > 1):
                if one:
                    raise pilot.Unseen(f"the page is still coming up, so {said!r} was not pressed")
                break
            time.sleep(.04)
        if len(hits) != 1:
            raise pilot.Unseen(why or (f"{len(hits)} controls are called {said!r}, so none of them was used" if hits else f"nothing called {said!r} {'came up' if new else 'was here'}"))
        if new and bare(said) and (not box or box not in self.inside):
            raise pilot.Unseen(f"{said!r} answers something that you have not read yet, so it was not pressed")
        row = window.rows[hits[0]]
        if new and step["do"] == "click" and (row["role"] == "CheckBox" or row["role"] == "Button" and row.get("selected") is not None):
            raise pilot.Unseen(f"{said!r} is a switch, and you have not seen yet whether it is on, so it was not pressed. Use set with \"on\" or \"off\"")
        (self.inside.discard if row["role"] == "Button" else self.inside.add)(box)         # after a button the next dialog can have the same title
        return dict({k: v for k, v in step.items() if k != "name"}, id=hits[0], called=said), (row["role"], row.get("label"))

    @staticmethod
    def fits(step, row, above=None):
        """Can this control be the one? above: what it is a part of. The cross of a title bar and the arrow of a drop-down are never meant."""
        sets = step["do"] == "set"
        return flat(row.get("label")) == flat(step["name"]) and not row.get("seen") and (row["role"] in FILLED or row["role"] == "CheckBox" and str(step.get("value")).casefold() in small.ON | small.OFF if sets else row["role"] not in SILENT and (above or {}).get("role") not in ("TitleBar", "ComboBox", "Spinner"))

    def in_window(self, step, window, new):
        """In a normal window: (the dialog it is in, the numbers of all that fit, what to say if there is none)."""
        rows = window.rows
        hits = [i for i, r in rows.items() if self.fits(step, r, rows.get(r.get("parent_index")))]
        outer = {rows[i].get("parent_index") for i in hits} & set(hits)         # the box to type in is a part of its drop-down and has the same name
        hits = [i for i in hits if (rows[i].get("parent_index") not in outer if window.options.get(rows[i].get("parent_index")) else i not in outer or window.options.get(i))]
        came = fresh(self.tree, self.rows, window)
        if new and came:                        # the window behind it cannot be used until it is closed
            hits = [i for i in hits if i in came]
            return came[hits[0]] if hits else next(reversed(came.values())), hits, ""
        known = any(self.fits(step, r) for r in self.rows.values())
        return None, hits if known != new else [], self.old(step) if known and new else ""

    def on_page(self, step, window, new, steps):
        """The same on a page. There a number belongs to one control for good, and a dialog is only another part of the page."""
        tabs = {t["id"] for t in window.tabs}
        hits, had = ([i for i, r in rows.items() if i not in tabs and self.fits(step, r)] for rows in (window.rows, self.rows))
        if not new:
            return None, hits if set(hits) <= set(had) else [], ""
        came = [i for i in hits if i not in self.rows]
        if len(came) != 1:
            return None, came, self.old(step) if had else ""
        text, dialog = window.around(came[0])
        near = lambda a, b: bool(a and b) and abs(a[0] - b[0]) + abs(a[1] - b[1]) < 9
        if had and not dialog:
            return None, [], self.old(step)
        if not dialog and window.url.partition("#")[0] != self.url.partition("#")[0]:
            return None, [], "that led to another page, which you have not seen yet"
        if not dialog and any(not near(middle(self.rows[i]), middle(window.rows[i])) for i in {s.get("id") for s in steps[self.ran:] if s["do"] == "click"} & set(self.rows) & set(window.rows)):
            return None, [], f"the page moved, so {str(step['name'])!r} may only have come into view"
        if any(near(middle(self.rows[i]), middle(window.rows[came[0]])) for i in had):      # the same button, drawn anew
            return None, [], self.old(step)
        return next((x for x in text.split("\n") if x.strip()), "a dialog") if dialog else None, came, ""

    @staticmethod
    def old(step):
        return f"{str(step['name'])!r} was there before and nothing new of that name came up. If that one is meant, use its number"
