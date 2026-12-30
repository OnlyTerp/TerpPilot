"""What goes out or away for good waits for what came before it.

"Export the report and mail it to Sam": when the export did not work, or nobody could see whether it did, nothing is sent. He hears what
was left and why. The same step may be tried again, and where that works, the rest goes on. A failed click or look is no such step: the
brain finds another way, as ever.
"""
import re

import bars
import door
import effects
import undo

HANDS = {"click", "point", "menu", "key", "set", "type"}
KEPT = {"list", "remember", "forget", "timer", "habit", "draw", "sketch", "pin", "saved", "undo"}            # his own notes and marks here: they reach nobody, and undo brings them back
OUT = dict(pay=r"pay|buy|purchase|order|checkout", publish=r"publish|post|tweet|upload|release|deploy", push=r"push", merge=r"merge", overwrite=r"overwrite|replace")
OUT = {k: re.compile(rf"\b(?:{v})\b") for k, v in OUT.items()}
LABELS = dict(buy="pay", post="publish", overwrite="overwrite", send="send", hand="send", delete="delete")          # what effects.py calls it on a control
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
        return out | {LABELS[k] for x in filter(None, labels) if (k := effects.effect(x)) in LABELS}
    way = " ".join(str(step.get(k) or "") for k in ("do", "act", "how")).replace("_", " ").casefold()
    out |= {k for k, rule in OUT.items() if rule.search(way)}
    return out | {k for k in ("send", "push", "publish") if step.get(k) is True}


RUNS = dict(test="tests", build="build", lint="lint check", types="type check", checks="GitHub checks", git="Git command", terminal="terminal command", editor="editor task")
AGAIN = re.compile(r"(?i)\b(?:anyway|regardless|even so|all the same|despite that|do it still)\b")


def run_kind(step):
    """A part broke off with an exception rather than a receipt. This includes reads of checks and a finished run."""
    do, act = name(step)
    if do == "build" and act != "use":
        return str(step.get("what") or "test") if act in ("", "run") else "build"
    if do == "hub" and act in ("checks", "why", "rerun", "deploy"):
        return "checks"
    if do == "git" or do == "terminal" and act == "run" or do == "editor" and act in ("debug", "go on", "stop", "command"):
        return do


def consequences(step, window, what):
    """A push from a palette or the command line counts just like the Git step."""
    kinds = outward(step, window, what)
    do, act = name(step)
    if do == "editor" and act == "command":
        line = step.get("what")
    elif do in ("click", "point"):
        row = (getattr(window, "rows", None) or {}).get(step.get("id")) or {}
        line = row.get("label") or step.get("target")
    elif do == "hub" and act == "deploy":
        return set()                        # looks at the deployment, does not deploy
    elif (do == "terminal" and act == "run" or do in ("key", "type", "code") and
          (getattr(window, "term", None) or getattr(window, "integrated", None) or any(
              r.get("focused") and re.search(r"(?i)\b(?:terminal|powershell|pwsh|command prompt)\b", str(r.get("label") or ""))
              for r in (getattr(window, "rows", None) or {}).values()))):
        line = step.get("text") or step.get("say") or getattr(getattr(window, "term", None), "before", "")
    else:
        return kinds
    line = str(line or "").casefold()
    kinds |= {k for k, rule in OUT.items() if rule.search(line)}
    if re.search(r"\b(?:rm|del|delete|remove-item)\b", line):
        kinds.add("delete")
    if re.search(r"\bsend\b", line):
        kinds.add("send")
    return kinds


def reason(kind, how, n):
    """Only fixed words and a count. Never put program output on a later approval card."""
    which = RUNS.get(kind, "command")
    if how == "failed":
        if 0 < n < 10**10 and kind == "test":
            return f"{n} test{'s' if n != 1 else ''} failed"
        return f"The {which} failed"
    if how == "late":
        return f"The {which} timed out"
    if how == "stopped":
        return f"The {which} {'were' if which.endswith('s') else 'was'} stopped"
    if how == "running":
        return f"The {which} {'are' if which.endswith('s') else 'is'} still running"
    if how == "empty":
        return f"The {which} did not run"
    return f"I couldn't verify the result of the {which}"


def before(me, step, window, what=""):
    """A run is not a failed click. A later edit or commit cannot turn it green, and 'anyway' needs a new order."""
    runs = getattr(me, "runs", None)
    if runs or getattr(me, "retry_run", None):
        me.run_warning = ""
        kinds = consequences(step, window, what)
        action = next((k for k in LEFT if k in kinds), "")
        if action:
            if me.retry_run and me.retry_run[0] == action and AGAIN.search(me.goal or ""):
                me.run_warning = me.retry_run[1] + "."
            for result, pending in runs:
                if pending is not None:
                    # Wait only at a consequence, never when he merely asked to start something in the background.
                    result = door.ask(me.host, "terminal" if result[0] == "terminal" else "build", "finish", 6, part=pending, wait=7, right=door.verdict, other=(result[0], "unknown", 0))
                    me.check()
                kind, how, n = result
                if how == "good":
                    continue
                why = reason(kind, how, n)
                if not me.guest:
                    me.held_run = action, why
                status = "fail" if how in ("failed", "late", "stopped") else "unproven"
                raise Unsettled(status, f"{why}, so I didn't {action}.")
            runs.clear()
    if getattr(me, "doubt", None):
        me.doubt.before(step, window, what, me.steps, me.goal)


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
