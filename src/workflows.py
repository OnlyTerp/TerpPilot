"""Tasks learned from doing them once: kept only if they were proved, and done again without a model.

  record      the steps of a real task, each noted right before it is done
  save        only a run that ended well and was read back goes in. After three such runs of the same task it is offered
  replay      looks at the window before every step and finds the very control, presses, and reads back. No model is asked

A replay stops before the press when the window is another one, or the control is gone, renamed, greyed out, there twice or set differently. Then it says how far it got, for the planner.

Nothing in here gives leave for anything. That a step was once allowed is not written down, and nothing in the file can say so: what pays, sends, deletes, installs, talks to somebody or
runs in a terminal is asked about each time, by the words on the live control. A password is never kept or typed: he does that himself.
"""
import hashlib
import hmac
import json
import re
import secrets
from pathlib import Path

import effects
import horizon
import ledger
import pc
import pilot
import privacy
import proof
import sent
import words
from letgo import clock as time
from pc import Trouble

ROUTINE = ("read", "click", "set")          # what a replay may do without asking, on a harmless control. "set" fills a box, as in pilot.py
REPEATS = 3                                 # so many clean runs of the same task, and it is offered
SETTLE = 2.0                                # seconds a window gets to show what a press brought
SEEN = 200                                  # tasks that are counted
HIS = ("password", "unsafe", "password_change")     # only he does these. TerpPilot waits until he says that he has
TOGGLES = {"CheckBox", "RadioButton", "ToggleButton", "Switch"}


class Refused(Trouble):
    """It is not kept, or not started. The message says why."""


# ---- what stands in a window ------------------------------------------------------
def mark(salt, *what):
    """A fingerprint, so that an address or a text does not stand in a file."""
    return hmac.new(salt.encode(), json.dumps(what, ensure_ascii=False, default=str).encode("utf-8", "replace"), hashlib.sha256).hexdigest()[:24]


def flat(text):
    return " ".join(str(text or "").split())


def spot(window, salt):
    """Which window and which page: the whole address, or for a program its title without the star and the count of new things."""
    url = getattr(window, "url", "") or ""
    title = flat(re.sub(r"^\W*\(\d+\+?\)|^\*+|\*+$", "", flat(getattr(window, "title", ""))))
    return mark(salt, flat(getattr(window, "app", "")).casefold(), url or title)


def fingerprint(window, salt):
    """The same for as long as nothing in the window changes. A running clock is no change, but the time in a box is."""
    if window is None:
        return ""
    ticks = lambda r, x: flat(x) if r.get("role") in ("Edit", "ComboBox") else horizon.CLOCK.sub("", flat(x))
    rows = sorted(json.dumps([r.get("role"), ticks(r, r.get("label")), "" if r.get("is_password") else ticks(r, r.get("value")), r.get("selected"), r.get("enabled", True)], ensure_ascii=False)
                  for r in window.rows.values())
    return mark(salt, spot(window, salt), rows, horizon.CLOCK.sub("", flat(getattr(window, "text", ""))))


def lines_of(window):
    """All that can be read in it now. A window is read anew in place, so this is what has to be kept of an earlier look."""
    return [flat(getattr(window, "title", "")), *str(getattr(window, "text", "") or "").split("\n"),
            *(str(r.get(k) or "") for r in window.rows.values() if not r.get("is_password") for k in ("label", "value"))] if window is not None else []


def among(lines, text):
    """Does it stand there, as whole words in one line? Not in a line that speaks of a failure, unless that is what is looked for."""
    return bool(proof.plain(text)) and any(proof.within(text, x) and (proof.bad(text) or not proof.bad(x)) for x in lines)


def shows(window, text):
    return among(lines_of(window), text)


def private(window):
    """An app or site that he wants left alone, or a private window."""
    return bool(privacy.names.hides(getattr(window, "app", ""), getattr(window, "title", ""), getattr(window, "url", "") or "") or sent.BOOK.shut((getattr(window, "at", None) or {}).get("window_id")))


# ---- what needs his yes -----------------------------------------------------------
def consequence(step, row=None, window=None):
    """What kind of thing this step does that he has to allow, or "". Told from the live control as well as from what was noted; the more careful of the two counts."""
    do, live = step.get("do"), row or {}
    names = [x for name in dict.fromkeys((flat(live.get("label")), flat(step.get("label")))) if name for x in words.readings(name)]
    if step.get("his") or live.get("is_password") or any(privacy.BOX.search(x) for x in names):
        return "password"
    if window is not None and pilot.runs(window, live) or any(pilot.SHELL_BOX.search(x) for x in names):
        return "terminal"
    if do not in ROUTINE:
        return "unknown"
    around, dialog = window.around(live["id"]) if do == "click" and window is not None and live.get("id") and hasattr(window, "around") else ("", False)
    for x in names:
        kind = effects.sensitive(x, around, dialog, window)
        if kind in HIS:
            return kind
        if kind := kind or effects.effect(x) or effects.deed(x) or effects.ends(x) or effects.icon(x):
            return kind
        if pilot.acts(x) or effects.talks(x):
            return "commits"
        if do == "click" and effects.vague(x):              # "OK" and "No" mean what the question above them says
            if hit := effects.question(around, x, dialog):
                return hit[0]
            if effects.PLAIN_YES.match(x) and (dialog or not around):
                return "sure"
        if do == "click" and effects.GIVES.search(x):
            return "security"
    chosen = str(step.get("value") or "")
    if do == "set" and live.get("role") == "ComboBox" and (pilot.acts(chosen) or effects.talks(chosen)):
        return "commits"                        # "Delete", chosen beside an Apply
    if do == "click":
        code = live.get("hint"), live.get("automation_id")
        if kind := effects.coded(*code) or (effects.means(*code) and "commits"):
            return kind
        if live.get("role") == "Hyperlink" and effects.LEAVES.search(str(live.get("value") or "")):
            return "out"
        if live and effects.signal(live, window):
            return "post"                       # a like, a follow: others see it
    return ""


# ---- while a task is done ---------------------------------------------------------
class Recording:
    """One run of a task. Whoever does it notes each step here before doing it."""

    def __init__(self, goal, salt):
        self.goal, self.salt = flat(goal), salt
        self.steps, self.shows, self.over = [], "", False
        self.why = "a secret stands in the request" if privacy.secret(self.goal) else "" if self.goal else "nobody said what the task is"
        self.began, self.last = [], ""          # what stood in the first window, and how the one before this step looked

    def turn_down(self, why):
        self.why = self.why or why

    def moved(self, window):
        now = fingerprint(window, self.salt)
        if self.steps:
            self.steps[-1]["moves"] = now != self.last
        self.last = now

    def note(self, step, row, window):
        """step: as pilot.py has it. What it says of an approval is not taken over."""
        do, row = step["do"], row or {}
        if private(window):
            self.turn_down("it went through a private window")
            return
        self.moved(window)
        self.began = self.began or lines_of(window)
        name, role = flat(row.get("label")), row.get("role") or ""
        if do not in ROUTINE:
            self.turn_down(f"it has a step that cannot be repeated by itself: {do}")
        elif not name or not role:
            self.turn_down("it used a control without a name")
        elif len(alike(window, role, name)) != 1:
            self.turn_down(f"there were several controls called {json.dumps(name[:60], ensure_ascii=False)}")
        value = str(step.get("value") or "") if do == "set" else ""
        his = ledger.hidden(step, row, value) if do != "click" else bool(row.get("is_password"))
        if value and not his and privacy.secret(value):
            self.turn_down("a secret was typed in it")
        kept = dict(id=f"s{len(self.steps) + 1}", do=do, role=role, label=privacy.scrub(name), at=spot(window, self.salt), title=privacy.scrub(flat(getattr(window, "title", "")))[:120], moves=False)
        if kept["label"] != name:
            self.turn_down("a secret stands on one of its controls")
        if his:
            kept["his"] = True
        elif do == "set":
            kept.update(value="" if self.why else value, empty=not flat(row.get("value")))
        if role in TOGGLES and isinstance(row.get("selected"), bool):
            kept["selected"] = row["selected"]
        self.steps.append(kept)

    def finish(self, window, shows_, verified, errors=()):
        """shows_: the words in this window that prove it. They are looked up here, so nobody's word is taken for it. errors: what went wrong and was not put right.
        True if the run can be learned from."""
        if self.over:
            return not self.why
        self.over, self.shows = True, flat(shows_)
        if not self.steps:
            self.turn_down("nothing was done")
        if errors:
            self.turn_down(f"something went wrong in it: {privacy.scrub(flat(next(iter(errors))))[:120]}")
        if verified is not True:
            self.turn_down("nothing was read back that proves it")
        elif not self.shows or not shows(window, self.shows):
            self.turn_down("the window does not show what was to prove it")
        elif among(self.began, self.shows):
            self.turn_down("what was to prove it stood there before the first step")
        elif privacy.secret(self.shows) or private(window):
            self.turn_down("what proves it is private")
        self.moved(window)
        return not self.why

    def refusal(self):
        return self.why or ("" if self.over else "it is not finished")

    def signature(self):
        """The same for the same task, whatever words he asked with."""
        return mark(self.salt, self.shows, [[s["do"], s["role"], s["label"], s["at"], s.get("value")] for s in self.steps])


def alike(window, role, name):
    return [r for r in window.rows.values() if r.get("role") == role and flat(r.get("label")) == name]


# ---- the file ---------------------------------------------------------------------
def sound(flow):
    """Can this be replayed at all? The file may be damaged or old. What it says is never leave for anything, so more is not needed."""
    text = lambda x: isinstance(x, str) and bool(x.strip())
    return (isinstance(flow, dict) and text(flow.get("goal")) and text(flow.get("shows")) and isinstance(flow.get("steps"), list) and bool(flow["steps"]) and
            all(isinstance(s, dict) and all(text(s.get(k)) for k in ("id", "do", "role", "label", "at")) and s["do"] in ROUTINE and (s["do"] != "set" or s.get("his") or isinstance(s.get("value"), str)) for s in flow["steps"]))


class Workflows:
    def __init__(self, path):
        self.path = Path(path)
        try:
            data = json.loads(self.path.read_text("utf-8"))
            self.salt, flows, seen = data["salt"], data["flows"], data["seen"]
            if not isinstance(self.salt, str) or len(self.salt) < 16:
                raise ValueError("no salt")
            self.flows = {k: v for k, v in flows.items() if sound(v)}
            self.seen = {k: n for k, n in seen.items() if type(n) is int and n > 0}
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            if not isinstance(e, FileNotFoundError) and self.path.is_file():
                self.path.replace(self.path.with_name(self.path.stem + ".unreadable.json"))     # he may still get something out of it
            self.salt, self.flows, self.seen = secrets.token_hex(16), {}, {}

    def write(self):
        pc.keep(self.path, json.dumps(dict(salt=self.salt, flows=self.flows, seen=self.seen), ensure_ascii=False, indent=1))

    def record(self, goal):
        return Recording(goal, self.salt)

    @staticmethod
    def key(name):
        return " ".join(words.clean(str(name or "")))

    def saw(self, run):
        """A run is over. What to offer him, once, when it is the third clean one of the same task. Else None: a failed run is not counted."""
        if run.refusal():
            return None
        sign = run.signature()
        if any(f.get("sign") == sign for f in self.flows.values()):
            return None
        self.seen[sign] = n = self.seen.pop(sign, 0) + 1            # the newest at the end
        self.seen = dict(list(self.seen.items())[-SEEN:])
        self.write()
        return dict(goal=run.goal, runs=n, say=f"That was the third time. Should I learn it, so that I can do \"{run.goal[:80]}\" at once?") if n == REPEATS else None

    def save(self, name, run):
        """Because he said so, or said yes to the offer. Raises Refused if the run proves nothing."""
        if why := run.refusal():
            raise Refused(f"I did not learn that, because {why}")
        if not self.key(name):
            raise Refused("it needs a name")
        flow = dict(goal=run.goal, shows=run.shows, sign=run.signature(), steps=[dict(s) for s in run.steps])
        self.flows[self.key(name)] = flow
        self.seen.pop(flow["sign"], None)
        self.write()
        return flow

    def forget(self, name=None):
        """One of them, or with no name everything."""
        if name is None:
            self.flows, self.seen = {}, {}
        elif self.flows.pop(self.key(name), None) is None:
            return False
        self.write()
        return True

    def replay(self, name, look, act, approve=None, stopped=lambda: False, settle=SETTLE):
        """Does it again. look(): the window as it is now, or None. act(step, row, window): the hands; False or Trouble says that it did not go.
        approve(question): his answer at this moment, and only True is a yes. See Replay.run for what comes back."""
        flow = self.flows.get(self.key(name))
        if not flow:
            raise Refused("I have not learned anything by that name")
        return Replay(self.key(name), flow, self.salt, look, act, approve, stopped, settle).run()


# ---- doing it again ---------------------------------------------------------------
class Replay:
    def __init__(self, name, flow, salt, look, act, approve, stopped, settle):
        self.name, self.flow, self.salt, self.look, self.act, self.approve, self.stopped, self.settle = name, flow, salt, look, act, approve, stopped, settle
        self.done, self.asked, self.read, self.times = [], [], {}, []
        self.left = ""                          # how the window looked before the last press, if that one has to change it

    def check(self, step, window):
        """(the control, what speaks against using it now, what is there instead)."""
        if window is None:
            return None, "the window is gone", []
        if private(window):
            return None, "the window is private", []
        if spot(window, self.salt) != step["at"]:
            return None, f"it is another window or page than {json.dumps(step.get('title', ''), ensure_ascii=False)}", [privacy.scrub(flat(getattr(window, "title", "")))[:120]]
        if self.left and fingerprint(window, self.salt) == self.left:
            return None, "the press before it changed nothing", []
        rows = alike(window, step["role"], step["label"])
        if len(rows) != 1:
            near = [r for r in window.rows.values() if flat(r.get("label")) == step["label"]] or [r for r in window.rows.values() if r.get("role") == step["role"]]
            return None, "the control is there more than once" if rows else "the control is gone or has another name", [privacy.scrub(f"{r.get('role')} {flat(r.get('label'))}")[:80] for r in near[:6]]
        row = rows[0]
        if row.get("enabled", True) is not True:
            return None, "the control is greyed out", []
        if "selected" in step and row.get("selected") is not step["selected"]:
            return None, "it is switched the other way already", []
        if step["do"] == "set" and step.get("empty") and flat(row.get("value")) and proof.flat(row.get("value")) != proof.flat(step.get("value")):
            return None, "something else stands in the box already", []
        return row, "", []

    def until(self, test, window=None):
        """Looks until test(window) has nothing against it, or the time is up. Only looks, so it costs no model and presses nothing."""
        end = time.perf_counter() + self.settle
        window = window or self.look()
        while (why := test(window)) and not self.stopped() and time.perf_counter() < end:
            time.sleep(.05)
            window = self.look()
        return window, why

    def ask(self, step, kind, window, his):
        self.asked.append(step["id"])
        q = dict(workflow=self.name, step=step["id"], kind=kind, do=step["do"], label=step["label"], where=privacy.scrub(flat(getattr(window, "title", "")))[:120], his=his)
        if step.get("value") and not his:
            q["value"] = step["value"]
        return self.approve is not None and self.approve(q) is True

    def one(self, step, window):
        """Does one step: (how it ended, why, what is there instead, was the control touched) or None if it went, the window if it was read since, and the seconds that his answer took."""
        seen = {}

        def test(w):
            seen["row"], seen["why"], seen["found"] = self.check(step, w)
            return seen["why"]
        window, why = self.until(test, window)
        if self.stopped():
            return ("stopped", "he said stop", [], False), None, 0
        if why:
            return ("fallback", why, seen["found"], False), None, 0
        row, waited = seen["row"], 0
        kind = consequence(step, row, window)
        his = kind in HIS and not (kind == "password" and step["do"] == "click")
        if kind:
            before, since = fingerprint(window, self.salt), time.perf_counter()
            yes = self.ask(step, kind, window, his)
            waited = time.perf_counter() - since
            if not yes:
                return ("declined", "he did not say yes", [], False), None, waited
            if self.stopped():
                return ("stopped", "he said stop", [], False), None, waited
            if his:                             # he has done it himself, so nothing is pressed, typed or read here
                self.left = ""
                return None, None, waited
            window = self.look()                # his answer took time, and it was about what he saw then
            row, why, found = self.check(step, window)
            if why or fingerprint(window, self.salt) != before:
                return ("fallback", why or "the window changed while he was asked", found, False), None, waited
        self.left = ""
        if step["do"] == "read":
            self.read[step["id"]] = str(row.get("value") or row.get("label") or "")
            return None, window, waited
        if step["do"] == "click" and step.get("moves"):
            self.left = fingerprint(window, self.salt)
        try:
            if self.act(dict(step), row, window) is False:
                return ("fallback", "the press did not go through", [], True), None, waited
        except Trouble as e:
            return ("fallback", privacy.scrub(flat(e))[:200] or "the press did not go through", [], True), None, waited
        if step["do"] != "set":
            return None, None, waited
        want = proof.flat(step["value"])
        window, why = self.until(lambda w: "" if w is not None and any(proof.flat(r.get("value")) == want for r in alike(w, step["role"], step["label"])) else "the box does not show what was written")
        return (("fallback", why, [], True) if why else None), window, waited

    def run(self):
        """status: done (the proof stands there), fallback (the planner takes over, see request), declined (he said no: nobody goes on by himself) or stopped.
        model_calls is 0 because nothing in this file can ask a model: it has no way to one."""
        window = self.look()
        if shows(window, self.flow["shows"]):   # it is done already, or it is left over from last time: then nothing could show that it worked now
            return self.end("fallback", None, "what is to prove it stands there before the first step")
        for step in self.flow["steps"]:
            since = time.perf_counter()
            wrong, window, waited = self.one(step, window)
            if wrong:
                return self.end(wrong[0], step, *wrong[1:])
            self.done.append(step["id"])
            self.times.append(dict(id=step["id"], ms=round((time.perf_counter() - since - waited) * 1000, 3)))
        _, why = self.until(lambda w: "" if shows(w, self.flow["shows"]) else "what is to prove it does not show", window)
        return self.end("fallback" if why else "done", None, why)

    def end(self, status, step, why, found=(), touched=False):
        out = dict(status=status, workflow=self.name, done=list(self.done), asked=list(self.asked), read=dict(self.read), times=list(self.times), model_calls=0, why=why)
        if status == "fallback":
            rest = [s for s in self.flow["steps"] if s["id"] not in self.done]
            out["request"] = dict(kind="replan", goal=self.flow["goal"], shows=self.flow["shows"], why=why, step=step and dict(id=step["id"], do=step["do"], role=step["role"], label=step["label"]), found=list(found),
                                  done=[f"{s['do']} {s['label']}" for s in self.flow["steps"] if s["id"] in self.done], left=[f"{s['do']} {s['label']}" for s in rest],
                                  unsure=step["id"] if step and touched else "")          # this one may have gone through: look before doing it again
        return out
