"""What goes out or away for good waits for what came before it.

"Export the report and mail it to Sam": when the export did not work, or nobody could see whether it did, nothing is sent. He hears what
was left and why. The same step may be tried again, and where that works, the rest goes on. A failed click or look is no such step: the
brain finds another way, as ever.
"""
import re

import bars
import effects
import undo

HANDS = {"click", "point", "menu", "key", "set", "type"}
KEPT = {"list", "remember", "forget", "timer", "habit", "draw", "sketch", "pin", "saved", "undo"}            # his own notes and marks here: they reach nobody, and undo brings them back
OUT = dict(pay=r"pay|buy|purchase|order|checkout", publish=r"publish|post|tweet|upload|release|deploy", push=r"push", merge=r"merge", overwrite=r"overwrite|replace")
OUT = {k: re.compile(rf"\b(?:{v})\b") for k, v in OUT.items()}
LABELS = dict(buy="pay", pay="pay", post="publish", overwrite="overwrite", send="send", hand="send", delete="delete")          # what effects.py calls it on a control
LEFT = dict(pay="pay for anything", publish="publish anything", push="push anything", merge="merge anything", send="send anything", delete="delete anything", overwrite="replace anything")
# Steps that change his work: what is done with it afterwards depends on them.
WORK = {"cells", "doc", "gsheet", "gdoc", "pdf", "pick", "git", "hub", "build", "media", "tool", "code", "editor", "engine", "roblox", "blender", "mail", "event", "chat", "fill", "terminal", "loop", "retouch"}
FILES = {"file", "tidy", "copy", "paste", "shot", "screenshot", "record", "undo"}
READS = {"git": {"", "status", "branch", "branches", "log", "who", "stashes", "conflicts", "projects", "diff"}, "hub": {"", "waiting", "list", "checks", "read"}, "build": {"wait", "status", "failed", "error"},
         "mail": {"find", "read"}, "chat": {"read", "unread", "find"}, "event": {"read", "find"}, "editor": {"references", "definition"}}
EITHER_WAY = re.compile(r"(?i)\b(?:if (?:it|that|this|they|the|any|something|anything)\b.*\b(?:fails?|breaks?|broken|red|not|doesn.?t|isn.?t|can.?t|errors?)|otherwise|either way|anyway|regardless|no matter|in any case|even if)\b")


class Unsettled(PermissionError):
    """A step was left because the one before it is not settled. The words are for him, and end the request."""

    def __init__(self, status, said):
        super().__init__(said)
        self.status = status


def acts(step):
    return " ".join(str(step.get("act") or "").replace("_", " ").casefold().split())


def name(step):
    return step.get("do"), acts(step)


def changes(step):
    """Is this one of the steps that the rest of a request builds on?"""
    do, act = name(step)
    if do == "sys":
        return act in FILES
    return do in WORK and act not in READS.get(do, ()) and not (step.get("read") is not None or do in undo.QUIET and undo.QUIET[do] and act in undo.QUIET[do])


def outward(step, window, what=""):
    """What of this kind the step does: send, publish, push, merge, pay, delete, overwrite. what: what he would be asked about it."""
    do = step["do"]
    if do in KEPT:
        return set()
    out = bars.kinds(step, window, what=what) & {"send", "delete"}
    if do in HANDS:
        rows = getattr(window, "rows", None) or {}
        path = step.get("path")
        labels = [(rows.get(step.get("id")) or {}).get("label") if do in ("click", "point") else "", step.get("target"), path if isinstance(path, str) else path[-1] if path else ""]
        return out | {LABELS[k] for x in filter(None, labels) if (k := effects.effect(x) or effects.settles(x)) in LABELS}
    way = " ".join(str(step.get(k) or "") for k in ("do", "act", "how")).replace("_", " ").casefold()
    out |= {k for k, rule in OUT.items() if rule.search(way)}
    return out | {k for k in ("send", "push", "publish") if step.get(k) is True}


class Doubt:
    """The step that did not work, or that nobody could see the end of."""

    def __init__(self, step, window, status, why, at):
        self.name, self.kinds, self.status, self.why, self.at = name(step), outward(step, window), status, why, at          # at: after how many steps

    def before(self, step, window, what, steps, wish):
        """What has to be left because of it: raises, with the words he hears."""
        if name(step) == self.name:
            return                              # the same once more
        kinds = outward(step, window, what)
        if self.status == "fail":
            if step["do"] in ("agent", "work") or kinds & self.kinds or EITHER_WAY.search(wish or "") or any(changes(s) for s in steps[self.at:]):
                return                          # his agents are told about it; the same thing another way; he wants it all the same; or another way has worked since
        if left := next((x for k, x in LEFT.items() if k in kinds), ""):
            raise Unsettled(self.status, f"{self.why.rstrip()} So I did not {left}. Say it again if you still want that.")
