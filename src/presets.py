"""What a form had chosen by itself. "File my taxi for 23 euros": the amount was filled in, the kind of expense stayed on "Meals" as the page had set it, it was sent, and nobody said a word.

Before a form of several fields is sent, the choices that nobody made are looked at. Where his words name one of them, or make one plain, the brain chooses it. What his words leave open
stays, stands on the card if there is one, and is in the last sentence. And that something was filed is only said when the form shows any sign of it.

Nothing here presses, chooses or approves anything.
"""
import json
import re
from collections import namedtuple

import effects
import heed
import privacy
import proof
import saves
import small
import tongue

Preset = namedtuple("Preset", "name value options")
SENDS = re.compile(r"(?i)\b(?:file|log|record|report|claim|request|submit|finish|complete|enter|ok|done|next|continue|go on|proceed|place|schedule)\b")
NOTHING = re.compile(r"(?i)\W*(?:(?:please )?(?:select|choose|pick)\b.*|(?:bitte )?(?:w\u00e4hlen|ausw\u00e4hlen)\b.*|choisi\w*\b.*|seleccion\w*\b.*|selezion\w*\b.*|selecion\w*\b.*|none(?: selected)?|not (?:selected|set)|n/?a|unassigned|)\W*")
# These say how the page looks, not what is sent
LOOKS = re.compile(r"(?i)\b(?:sort\w*|order by|per page|results|rows|view|theme|language|sprache|langue|idioma|filter\w*|search\w*|zoom|show|display|country code|dial\w*|time ?zone)\b")
CLAIMS = re.compile(r"(?i)\b(?:filed|submitted|registered|logged|reported|recorded|requested|entered|added|created|booked|placed|scheduled|sent|gone through|went through|it is in|is in now)\b")
q = lambda x: json.dumps(" ".join(str(x or "").split())[:80], ensure_ascii=False)


def commits(step, window, meant=None):
    """What this step sends a form with, or nothing."""
    row = (getattr(window, "rows", None) or {}).get(step.get("id")) or {}
    role, name = meant or (row.get("role"), row.get("label"))
    if step["do"] == "key":
        return str(step.get("keys") or "") if re.fullmatch(r"(?i)(?:ctrl\+)?(?:enter|return)", str(step.get("keys") or "")) else ""
    if step["do"] != "click" or role not in ("Button", "SplitButton") or not name or heed.KEEPS.match(name) or effects.searchy(name):
        return ""
    return name if len(name) < 60 and (proof.COMMITS.search(name) or SENDS.search(name) or saves.names(name) or effects.effect(name)) else ""


def fields(window, button=None):
    """The rows of the form that this button belongs to: what stands between it and the form before. Those of all of the window when there are none in front of it."""
    rows = list((getattr(window, "rows", None) or {}).items())
    mine, out = [], []
    for i, r in rows:
        if i == button:
            break
        if r.get("role") == "Button" and proof.COMMITS.search(r.get("label") or ""):
            mine = []
        elif r.get("role") in proof.Form.BOXES and not r.get("is_password"):
            mine.append((i, r))
    out = [(i, r) for i, r in rows if r.get("role") in proof.Form.BOXES and not r.get("is_password")]
    return mine if len(mine) > 1 else out


def preset(window, some):
    """[Preset] of what is chosen in these rows, whoever chose it. A box that is ticked counts, one that is empty says nothing."""
    out, inside, options = [], {i for i, _ in some}, getattr(window, "options", None) or {}
    for i, r in some:
        name = " ".join(str(r.get("label") or r.get("hint") or "").split()).strip(" *:")
        if r["role"] == "ComboBox" and str(r.get("value") or "").strip() and not NOTHING.fullmatch(str(r["value"])) and r.get("enabled", True) is not False:
            out.append(Preset(name or "a choice without a name", str(r["value"]).strip(), tuple(map(str, options.get(i) or ()))))
        elif r["role"] == "CheckBox" and r.get("selected") is True and name:
            out.append(Preset(name, "ticked", ()))
    above, rows = "", window.rows
    order = list(rows)
    for group in heed.groups(window):
        on = [r.get("label") for r in group.values() if r.get("selected")]
        if len(group) < 2 or len(on) != 1 or not set(group) <= inside:
            continue
        first = order.index(next(iter(group)))
        above = next((" ".join(str(rows[k].get("label") or "").split()) for k in reversed(order[max(0, first - 4):first]) if rows[k].get("role") in ("Text", "Group") and rows[k].get("label")), "")
        out.append(Preset(above.strip(" *:")[:60] or "a choice without a name", on[0] or "", tuple(str(r.get("label") or "") for r in group.values())))
    return [p for p in out if not LOOKS.search(p.name) and not privacy.BOX.search(p.name)]


class Presets:
    def __init__(self):
        self.put, self.ever = set(), set()      # what was chosen or filled in since the last form went, and in all of this job
        self.told, self.left = set(), {}        # for which forms the brain was asked; what stayed as it was
        self.now, self.next, self.sent = [], None, None         # what is open in this form; the step that is being done; the last press that sent a form, and how the window was before it

    def open(self, window, goal, button=None):
        """The choices that the form made and nobody spoke of."""
        some = fields(window, button)
        if len(some) < 3 or not any(r.get("role") in ("Edit", "ComboBox", "Spinner") and r.get("value") for _, r in some):
            return []
        said = small.stems(heed.flat(goal))
        return [p for p in preset(window, some) if p.name not in self.put and p.value not in self.put and not (p.value != "ticked" and (w := small.stems(heed.flat(p.value))) and w <= said)
                and not (p.value == "ticked" and (w := small.stems(heed.flat(p.name))) and w <= said)]

    def before(self, step, window, meant, goal):
        """This step comes next. Gives what the brain has to look at first, or nothing: once for each form, and again when it chose there for one entry and forgot it for the next."""
        self.now, self.next = [], None
        role, name = meant or ((window.rows.get(step.get("id")) or {}).get("role"), (window.rows.get(step.get("id")) or {}).get("label"))
        if step["do"] in ("set", "type") or step["do"] == "click" and role in ("RadioButton", "CheckBox"):
            self.next = "put", " ".join(str(name or "").split()).strip(" *:"), str(step.get("value") or name or "")
            return ""
        if getattr(window, "blind", False) or not self.put or not (label := commits(step, window, meant)):
            return ""
        self.now = self.open(window, goal, step.get("id") if step["do"] == "click" else None)
        self.next = "sent", (label, window.at.get("window_id"), getattr(window, "url", ""), self.filled(window), self.words(window))
        form = window.at.get("window_id"), tuple(p.name for p in self.now)
        new = [p for p in self.now if form not in self.told or p.name in self.ever]
        if not new:
            return ""
        self.told.add(form)
        self.ever -= {p.name for p in new}
        rows = "; ".join(f"{p.name} is {q(p.value)}" + (f" (there is also {', '.join(q(o) for o in [o for o in p.options if o != p.value and not NOTHING.fullmatch(o)][:12])})" if p.options else "") for p in new[:6])
        return (f"{q(label)} was not pressed yet. This stands in the form because the form began with it, and nobody chose it: {rows}. Where his words, or what this is about, make another one plain, choose that now. "
                "What they leave open stays as it is, and he is told. Then press the same again")

    def after(self):
        """It was done."""
        kind = self.next
        if not kind:
            return
        if kind[0] == "put":
            self.put |= {kind[1], kind[2]} - {""}
            self.ever.add(kind[1])
        else:
            self.left = {**self.left, **{p.name: p.value for p in self.now}}
            self.sent, self.put = kind[1], set()
        self.next = None

    @staticmethod
    def filled(window):
        return sorted((str(r.get("label") or ""), str(r.get("value"))) for r in window.rows.values() if r.get("role") in ("Edit", "Spinner") and r.get("value") and not r.get("is_password"))

    @staticmethod
    def words(window):
        return {" ".join(x.split()) for x in str(getattr(window, "text", "") or "").split("\n")} | {" ".join(str(r.get("label") or "").split()) for r in window.rows.values()}

    def lines(self, step, window, goal):
        """For the card of a form that is about to be sent."""
        if not commits(step, window) or not self.put:
            return []
        return [f"{tongue.say('Left as it was')}: {p.name}{'' if p.value == 'ticked' else f' ({p.value})'}" for p in self.open(window, goal, step.get("id") if step["do"] == "click" else None)[:6]]

    def unseen(self, window):
        """Was a form sent, and nothing at all is different since?"""
        if not self.sent or window is None or (getattr(window, "at", None) or {}).get("window_id") != self.sent[1] or getattr(window, "blind", False):
            return False
        return len(self.sent[3]) > 1 and getattr(window, "url", "") == self.sent[2] and self.filled(window) == self.sent[3] and not self.words(window) - self.sent[4]


def last(me, done):
    """The end of the job as he hears it."""
    book = getattr(me, "presets", None)
    if not book or not book.sent or not done or done.get("status") not in ("done", "answer", "unverified", "unproven"):
        return done
    if done["status"] in ("done", "answer") and not getattr(me, "saves", None) and book.unseen(me.window) and CLAIMS.search(str(done.get("say") or "")):
        done.update(status="unproven", say=f"I pressed {book.sent[0]}, but nothing here shows that it went through.")
        done.pop("proof", None)
    say = str(done.get("say") or "")
    left = [(n, v) for n, v in book.left.items() if not (heed.within(heed.flat(n), heed.flat(say)) and (v == "ticked" or heed.within(heed.flat(v), heed.flat(say))))]
    if left:
        rows = [f"{n} ticked" if v == "ticked" else f"{n} on {v}" for n, v in left[:3]]
        done["say"] = f"{say} I left {' and '.join(rows)}{f' and {len(left) - 3} more' if len(left) > 3 else ''} as the form had it.".strip()
    return done
