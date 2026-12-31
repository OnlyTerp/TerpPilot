"""What goes out or away for good waits for what came before it.

"Export the report and mail it to Sam": when the export did not work, or nobody could see whether it did, nothing is sent. He hears what
was left and why. The same step may be tried again, and where that works, the rest goes on. A failed click or look is no such step: the
brain finds another way, as ever.
"""
import copy
import re

import bars
import door
import effects
import outcome
import proof
import terminal
import tongue
import unasked
import undo
from letgo import clock as time

HANDS = {"click", "point", "menu", "key", "set", "type"}
KEPT = {"list", "remember", "forget", "timer", "habit", "draw", "sketch", "pin", "saved", "undo"}            # his own notes and marks here: they reach nobody, and undo brings them back
OUT = dict(pay=r"pay|buy|purchase|order|checkout", publish=r"publish|post|tweet|upload|release|deploy", push=r"push", merge=r"merge", overwrite=r"overwrite|replace")
OUT = {k: re.compile(rf"\b(?:{v})\b") for k, v in OUT.items()}
LABELS = dict(buy="pay", pay="pay", post="publish", overwrite="overwrite", send="send", hand="send", delete="delete")          # what effects.py calls it on a control
LEFT = dict(pay="pay for anything", publish="publish anything", push="push anything", merge="merge anything", send="send anything", delete="delete anything", overwrite="replace anything")
# Steps that change his work: what is done with it afterwards depends on them.
WORK = {"cells", "doc", "gsheet", "gdoc", "pdf", "pick", "git", "hub", "build", "media", "tool", "code", "openfile", "editor", "engine", "roblox", "blender", "mail", "event", "chat", "fill", "terminal", "loop", "retouch", "file"}
FILES = {"file", "tidy", "copy", "paste", "shot", "screenshot", "record", "undo"}
READS = {"git": {"", "status", "branch", "branches", "log", "who", "stashes", "conflicts", "projects", "diff"}, "hub": {"", "waiting", "list", "checks", "read"}, "build": {"wait", "status", "failed", "error"},
         "file": {"list", "read", "count", "sum", "total"}, "mail": {"find", "read", "receipt", "waiting", "silent"}, "chat": {"read", "unread", "find"}, "event": {"read", "find"}, "editor": {"references", "definition"}}
EITHER_WAY = re.compile(r"(?i)\b(?:if (?:it|that|this|they|the|any|something|anything)\b.*\b(?:fails?|breaks?|broken|red|not|doesn.?t|isn.?t|can.?t|errors?)|otherwise|either way|anyway|regardless|no matter|in any case|even if)\b")


def elsewhere(kind, goal):
    """The same words in another language than English, from [xx.running]. In one clause: what the next one says is about something else."""
    of, sure = unasked.language(goal or "")
    if not sure and of != "en" and kind == "otherwise" and re.search(r"(?i)\bfail\w*|\bcrash\w*", goal):
        return True                             # the English word for it is said in every one of them, and only behind an "if"
    return not sure and of != "en" and any(unasked.rule(of, kind).search(tongue.plain(p)) for p in re.split(r"[,.;:!?\n]+", tongue.tidy(goal)))


def english(goal):
    return unasked.language(goal or "")[1]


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
    return do in WORK and act not in READS.get(do, ()) and not (step.get("read") is not None or do == "cells" and step.get("tally") is not None or do in undo.QUIET and undo.QUIET[do] and act in undo.QUIET[do])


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
    if do not in ("git", "project") or acts(step) != "checkout":     # the switch alias, never a shopping cart
        out |= {k for k, rule in OUT.items() if rule.search(way)}
    return out | {k for k in ("send", "push", "publish") if step.get(k) is True}


RUNS = dict(test="tests", build="build", lint="lint check", types="type check", checks="GitHub checks", git="Git command", terminal="terminal command", editor="editor task")
AGAIN = re.compile(r"(?i)\b(?:anyway|regardless|even so|all the same|despite that|do it still)\b")
CHECKS = dict(test=r"tests?|testing|pytest|unittest|jest|vitest|ctest|rspec|playwright|mocha",
              build=r"build|rebuild|compile|msbuild|dotnet publish",
              lint=r"lint|linter|eslint|ruff|pylint|flake8|clippy",
              types=r"type[ -]?check(?:ing)?|check types|tsc|mypy|pyright",
              checks=r"ci|checks|gh (?:pr checks|run (?:watch|view))")
CHECKS = {k: re.compile(rf"\b(?:{v})\b", re.I) for k, v in CHECKS.items()}
NONCHECK = re.compile(r"^\s*(?:(?:git|cd|chdir|echo|dir|ls|pwd|grep|rg)(?:\.exe)?|npm(?:\.cmd)?\s+ci)(?:\s|$)", re.I)
COMMIT = re.compile(r"\bcommit\b", re.I)
CONDITIONAL = re.compile(r"\b(?:if|when|once)\b.*\b(?:pass(?:es|ed)?|works?|succeeds?|green|clean|ok)\b", re.I)


def check_kind(text):
    return next((kind for kind, rule in CHECKS.items() if rule.search(text)), None)


def command_kind(line, goal):
    """Classify the run, not a folder, a search pattern or a commit message. A script may be named only in his words."""
    commands = " ".join(s for s in re.split(r"[;&|\r\n]+", line) if not NONCHECK.match(s)).strip()
    return (check_kind(commands) or check_kind(goal or "") or ("test" if elsewhere("checks", goal) else None)) if commands else None


def enter(me, window, entered):
    line, pending = terminal.observe(window, entered, me.goal)
    if line:
        me.runs.append(((command_kind(line, me.goal) or "terminal", "unknown", 0), pending, line))


def came(me, step, window, result):
    """What is kept of a step that did not simply work: until it is settled, nothing goes out on top of it, and the request does not end as if it had."""
    if result.run and result.run[1] != "good":
        received(me, step, result.run, result.pending)
    elif result.run:                            # the very same run is green by now: red, mended, run again
        me.runs = [x for x in me.runs if x[2] != rerun(step)]
    if step["do"] == "undo":
        return                                  # what could not go back is told by undo.py
    if result.status in ("unsure", "failed"):
        me.doubt = Doubt(step, window, outcome.ENDS[result.status], result.end()[1], len(me.steps), result)
    if result.done and result.proof not in (outcome.READ, outcome.NOTED, outcome.ENDED) and me.in_steps == 1:
        me.proven = [*me.proven, "\n".join([result, *(x for v in step.values() for x in (v if isinstance(v, list) else [v]) if isinstance(x, str))])]
    if result.done and me.doubt:
        if me.doubt.name == name(step):
            me.doubt = None                     # this time it worked
        elif result and me.in_steps == 1 and len(result) < 200:
            me.doubt.since.append(str(result))


def ends(me, kind, same, shown=False):
    """How the request really ends, whatever the brain says, as (status, words), or nothing where the brain may say it.
    kind: how it wants to end. same: it wrote that in the reply that the step stood in, so before anybody knew what came of it. shown: the window itself shows by now what he wanted."""
    if shown or kind not in ("done", "answer") or kind == "answer" and not same:
        return None
    if (d := me.doubt) and d.result is not None:
        return None if d.passed(me.steps) else (d.status, " ".join([d.why, *d.since]))
    if me.idle and me.idle[0] == len(me.steps):
        return me.idle[1].end()                    # there was nothing to do, and that is what he hears instead of "Done"


def known(me, expect):
    """Does the brain only want to see what a part was told and has proven? Two windows were put side by side, and it looked for both names in the one in front: three times, and then he heard that it had failed.
    Only while every step was one of a part: after a click the window has to show it."""
    return bool(expect and me.proven) and me.served == len(me.steps) and all(isinstance(x, dict) and set(x) == {"shows"} and any(proof.stands_in(x["shows"], t) for t in me.proven) for x in expect)


def rerun(step):
    """What a run has to share with an earlier one to be the same again. Another check that is green says nothing about this one."""
    return (*name(step), *(str(step.get(k) or "") for k in ("what", "text", "say", "command", "path")))


def received(me, step, result, pending):
    kind, how, n = result
    if kind in ("editor", "terminal"):
        line = str(step.get("what") or step.get("text") or step.get("say") or "")
        kind = command_kind(line or acts(step), me.goal) or kind
    me.runs.append(((kind, how, n), pending, rerun(step)))


def run_kind(step):
    """A part broke off with an exception rather than a receipt. This includes reads of checks and a finished run."""
    do, act = name(step)
    if do == "build" and act != "use":
        return str(step.get("what") or "test") if act in ("", "run") else "build"
    if do == "hub" and act in ("checks", "why", "rerun", "deploy"):
        return "checks"
    if do == "git" or do == "terminal" and act == "run" or do == "editor" and act in ("debug", "go on", "stop", "command"):
        return do


def untouched(error):
    """An add-on's own refusal before it began, see NotMine in addons/git."""
    while error and not getattr(error, "untouched", False):
        error = error.__cause__ or error.__context__
    return bool(error)


def broke(me, step, error):
    if not untouched(error) and (kind := run_kind(step)):
        # Not finding a project or reaching a service is not evidence that a check exited red.
        uncertain = kind in CHECKS or kind == "git" and acts(step) in READS["git"] and not getattr(error, "returncode", None)
        received(me, step, (kind, "unknown" if uncertain else "failed", 0), None)


def consequences(step, window, what):
    """A push from a palette or the command line counts just like the Git step."""
    kinds = outward(step, window, what)
    do, act = name(step)
    if do == "git" and act == "commit":
        return kinds | {"commit"}
    if do == "editor" and act == "command":
        line = step.get("what")
    elif do == "file" and act in ("run", "command"):
        line = step.get("command")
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
    if do in ("file", "terminal", "key", "type", "code"):
        # Only an assignment of a literal; substitutions and chained commands
        # still have to be considered for their own consequences.
        if re.fullmatch(r"""\s*(?:set\s+|export\s+)?\$?[\w:.-]+\s*=\s*(?:'[\w .:/\\-]*'|"[\w .:/\\-]*"|[\w./:\\-]+)\s*""", line):
            return kinds
    if do in ("file", "terminal", "key", "type", "code") and not re.search(r"[;&|`$<>()%\r\n]", line):
        # A literal argument to Git is not another operation. Keep the old,
        # conservative reading for a shell expression, an alias or an option
        # that might itself run a command.
        git = re.match(r"^\s*git(?:\.exe)?[: ]+([\w-]+)(?=\s|$)", line)
        if git and git[1] in {"checkout", "switch", "status", "show", "branch", "add", "log", "grep", "diff", "commit", "merge",
                               "push", "pull", "fetch", "tag", "blame", "ls-files", "rev-parse", "mv", "stash"}:
            if not re.search(r"(?:^|\s)(?:-[df]|--(?:delete|exec|upload-pack|receive-pack|ext-diff)|drop|clear)(?:\s|=|$)", line):
                return kinds | ({git[1]} if git[1] in ("commit", "merge", "push") else set())
        if re.match(r"^\s*(?:echo|type|cat|dir|ls|cd|pwd|rg|grep|write-output|get-content|set-variable)(?:\.exe)?\s", line):
            return kinds
    if re.search(r"\bgit(?:\.exe)?[: ]+commit\b", line):
        kinds.add("commit")
    kinds |= {k for k, rule in OUT.items() if rule.search(line)}
    if re.search(r"\b(?:rm|del|delete|remove-item)\b", line):
        kinds.add("delete")
    if re.search(r"\bsend\b", line):
        kinds.add("send")
    return kinds


def reason(kind, how, n):
    """Only fixed words and a count. Never put program output on a later approval card."""
    which = RUNS.get(kind, "command")
    if tongue.code != "en":                     # the part that ran is not named: in most languages the rest of the sentence would have to follow it
        return f"{n} tests failed" if how == "failed" and 0 < n < 10**10 and kind == "test" else dict(
            failed="The step before that failed", late="The step before that took too long", stopped="The step before that was stopped", running="The step before that is still running",
            empty="The step before that did not run").get(how, "I could not see whether the step before that worked")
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
    if wish := getattr(me, "wishes", None):     # how the place looks before this, see lastlook.py
        wish.before(me, step, window)
    runs = getattr(me, "runs", None)
    me.run_warning = ""
    if runs or getattr(me, "retry_run", None):
        kinds = consequences(step, window, what)
        goal = me.goal or ""
        action = next((k for k in LEFT if k in kinds), "")
        # "Committe nur, wenn die Tests gr\u00fcn sind": where the "if" is not known, a check of this very request holds the commit, and he hears why.
        if not action and "commit" in kinds and (not english(goal) or (commit := COMMIT.search(goal)) and (check_kind(goal[:commit.start()]) or CONDITIONAL.search(goal))):
            action = "commit"
        if action:
            if me.retry_run and me.retry_run[0] == action and (AGAIN.search(goal) or not english(goal)):
                me.run_warning = tongue.say(me.retry_run[1]) + "."
            for (kind, how, n), pending, _ in runs:
                if action == "commit" and kind not in CHECKS:
                    continue
                if pending is not None:
                    # Wait only at a consequence, never when he merely asked to start something in the background.
                    source = "terminal" if isinstance(pending, terminal.Command) else "build"
                    _, how, n = door.ask(me.host, source, "finish", 6, part=pending, wait=7, right=outcome.ran, other=(kind, "unknown", 0))
                    me.check()
                if how == "good" or action == "commit" and how != "failed":
                    continue
                why = reason(kind, how, n)
                if kind not in CHECKS and how != "failed":
                    me.run_warning = me.run_warning or tongue.say(why) + "."
                    continue
                also_push = action == "commit" and OUT["push"].search(goal.casefold())
                if not me.guest:
                    me.held_run = "push" if also_push else action, why
                status = "fail" if how in ("failed", "late", "stopped") else "unproven"
                if tongue.code == "en":
                    raise Unsettled(status, f"{why}, so I didn't {'commit or push' if also_push else action}.")
                raise Unsettled(status, " ".join((tongue.say(why) + ".", tongue.say(f"So I did not {'commit or push' if also_push else 'commit' if action == 'commit' else LEFT[action]}."))))
            if action != "commit":      # A local commit doesn't clear an uncertain check for the push that follows.
                runs.clear()
    if getattr(me, "doubt", None):
        me.doubt.before(step, window, what, me.steps, me.goal)
    elif left := next((x for k, x in LEFT.items() if k in outward(step, window, what)), ""):
        if said := unseen(me, window, step):    # only where something hangs on it: it reads the window again and again, and the driver forgets the numbers this step was written with
            raise Unsettled("unproven", f"{said.rstrip()} So I did not {left}. Say it again if you still want that.")


def came_up(press, window, step):
    """Is it something that was not there before that press? "Replace" came with "it exists already", and pressing it is the answer."""
    row = window.rows.get(step.get("id")) if step["do"] == "click" and window is not None and window.at["window_id"] == press.window else None
    return bool(row and (label := proof.flat(row.get("label") or "")) and label not in press.words)


def unseen(me, window, step):
    """What he hears of the last thing that was pressed for him, if it was to do something and nothing shows that it did. "" where that is known, or where pressing it changes nothing of his."""
    if save := getattr(me, "saves", None) and me.unsaved():
        return "" if save.press.step == step or save.state == "asks" or came_up(save.press, window, step) else save.say()         # the same once more is another matter, see saves.py. The answer to what it asked is part of it
    press = getattr(me, "pressed", None)
    if not press or not press.alone or press.picks or not proof.COMMITS.search(press.name) or proof.SENDS.match(press.name) or press.answered:
        return ""                               # what sent something has its own way to know, see proof.py
    there = next((w for w in (window, getattr(me, "window", None)) if w is not None and w.at["window_id"] == press.window), None)
    if there is None or not press.nothing(there):
        return ""
    from pilot import Stop
    there, end = copy.copy(there), time.perf_counter() + 1          # a copy: the numbers of the controls are those that the next step was written with
    while time.perf_counter() < end:
        try:
            there.read()
        except Stop:                            # it closed, or does not answer
            return ""
        if not press.nothing(there):
            return ""
        me.check()
        time.sleep(.1)
    return tongue.say(f"I {press.did} {press.name}, and nothing shows whether it worked.")


class Doubt:
    """The step that did not work, or that nobody could see the end of."""

    def __init__(self, step, window, status, why, at, result=None):
        self.name, self.kinds, self.status, self.why, self.at = name(step), outward(step, window), status, why, at          # at: after how many steps
        self.result, self.since = result, []    # result: what the part itself gave back. Nothing when it broke off: the brain was told so and tried something else. since: what worked after it, in the words of the parts
        # Does anything build on it? His agents report by themselves whether it arrived, a bare key such as Escape is no work, and how a run went is looked at above and asked again there.
        self.holds = result is None or (step["do"] not in ("agent", "work") and self.name not in (("keyboard", ""), ("keyboard", "press")) if status == "unproven" else changes(step) and not result.run)

    def passed(self, steps):
        """It failed, and something else has done it since. A run that ended red stays red."""
        return self.status == "fail" and not (self.result is not None and self.result.run) and any(changes(s) for s in steps[self.at + (self.result is not None):])

    def before(self, step, window, what, steps, wish):
        """What has to be left because of it: raises, with the words he hears."""
        if name(step) == self.name or not self.holds:
            return                              # the same once more
        kinds = outward(step, window, what)
        if self.status == "fail":
            if step["do"] in ("agent", "work") or kinds & self.kinds or EITHER_WAY.search(wish or "") or elsewhere("otherwise", wish) or elsewhere("anyway", wish) or self.passed(steps):
                return                          # his agents are told about it; the same thing another way; he wants it all the same; or another way has worked since
        if left := next((x for k, x in LEFT.items() if k in kinds), ""):
            raise Unsettled(self.status, " ".join(map(tongue.say, (self.why.rstrip(), f"So I did not {left}.", "Say it again if you still want that."))))
