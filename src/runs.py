"""How a routine is run, and everything he can do with one by voice. habits.py keeps them and has the rest; Habits is made of both.

  run      step by step. What became of each is written down (course.py), so that a run that stopped can be picked up at that step, also after a restart
  cues     steps that are no request: wait, wait until it says so, if, ask me first, say something (cues.py)
  long     "first open OBS, then start the recording, then open Twitch" is run the same way, without a name (split.py)
  once     "stream mode without Discord", "only the first two steps of stream mode": other steps than usual, and nothing is changed (once.py)
  edit     "move step three to the end", "add open Slack before the chat step" (amend.py)
  lesson   he says the steps one by one, each is done and noted (tutor.py)

Every request goes through the normal door, host.do, with all its questions. A window's text decides whether an "if" is true, and never what is done then: that is in his words, from when he saved it.
"""
import functools
import json
import re
import secrets
import threading
import time
from collections import namedtuple

import abroad
import amend
import course
import cues
import fields
import once
import pointing
import privacy
import sent
import split
import tongue
import tutor
import words
from pc import Declined, Trouble, news
from pilot import MOVES

LOOK, BLIND = .5, 4             # seconds between two looks at a window he waits for, and how often it may be unreadable in a row
ANSWER = 60                     # seconds "which one?" stays open
ONWARD = re.compile(r"\b(?:go|carry) on\b|\b(?:continue|resume|keep going) (?:from|where|with)\b")       # "resume" alone is the music by then
OURS = re.compile(r"\b(?:routine|lesson|macro|teaching|steps?)\b")
FINE = ("done", "answer", "unproven")
Destination = namedtuple("Destination", "chain known wait_step released_before")
Branch = namedtuple("Branch", "entry current")  # replay the condition at entry, resume its unfinished steps at current
RELEASED = object()  # a successful app change, distinct from never having bound a window


def current_window(saved):
    return saved.current if isinstance(saved, Branch) else saved


def after_condition(target):
    """A replay only borrowed the condition's window. A wait inside it can bind that window for later steps."""
    if isinstance(target, Destination) and target.wait_step is None:
        return RELEASED if target.released_before else None
    return target


def sentence(text):
    text = " ".join(str(text or "").split()).rstrip(".!")
    return text[:1].upper() + text[1:]


def trouble(e):
    """A sentence for him, as the reason why something was not done."""
    text = str(e).rstrip(".")
    return Trouble(text if text.startswith(("I ", "I'")) else text[:1].lower() + text[1:])


english = functools.lru_cache(16)(abroad.english)       # the same words are asked about several times while he talks


def anew(cue):
    """Forgets how far an "if" got, and the ones inside it."""
    if cue and cue.get("kind") == "if":
        cue.pop("did", None)
        for _, inner in [*cue["then"], *cue["other"]]:
            anew(inner)


def renamed(step, old, new, have, will):
    """This step with the routine's new name, if it runs that one, perhaps inside a "repeat" or an "if". One that runs another still has to run that one. Every other step stays as it is."""
    cue = cues.parse(step, have) or {}
    if cue.get("kind") == "run":
        was = cue["name"]
        to, now = (new, re.sub(rf"(?i)(?<!\w){re.escape(old)}(?!\w)", lambda _: new, step, count=1)) if was == old else (was, step)
        for x in (now, f"run {to}", f"run the {to} routine"):           # "run focus" can be the name of another one
            if (cues.parse(x, will) or {}).get("name") == to:
                return x
        raise Trouble(f"another routine runs {was} in the step {step!r}, and with the new name that would be something else")
    for k in ("what", "then", "other") if cue.get("kind") in ("repeat", "if") else ():
        part = cue.get(k)
        if part and (now := renamed(part, old, new, have, will)) != part:
            now = now.replace("\u2019", "'")
            cue = dict(cue, **{k: now})             # only this may change: the text that an "if" looks for can have the same words
            for text, m in ((text, m) for text in dict.fromkeys((step, step.replace("\u2019", "'"))) for m in re.finditer(re.escape(part), text)):        # with straight apostrophes cues.py reads it
                better = text[:m.start()] + now + text[m.end():]
                if cue in (cues.parse(better, {*have, new}), cues.parse(better, will)):         # the other side may still have the old name
                    step = better
                    break
            else:
                raise Trouble(f"another routine runs {old} in the step {step!r}, and I can't put the new name in there")
    return step


def asking(cue):
    """Does this step stand at an "ask me first"? True, or the "if" around it that has it next."""
    if not cue or cue["kind"] == "ask":
        return bool(cue)
    try:
        side, n = cue["did"]
        inner = cue[side][n][1]
        return cue if inner and inner["kind"] == "ask" else asking(inner) if inner else False
    except (IndexError, KeyError, TypeError, ValueError):
        return False


class Runs:
    paused_window = None        # for going on in this session only: a window number does not belong in the file
    step_windows = None         # a completed step can also be repeated, even after a dialog or app change
    leading, led = False, False      # is the selected model request running; did this request write one down
    order_began = 0             # when he began to say the order that runs now
    sign, which = "", None      # until begun: then none of this is on

    def begun(self):
        """From Habits.__init__, before the file is read."""
        self.state["course"] = {}
        self.waiting, self.selected_job = [], ""
        self.run_windows = {}                  # window bindings stay in this session, never in the file
        self.target = threading.local()         # each run stays with the window it waited for, even while another runs
        self.lesson, self.which, self.lately, self.sign = tutor.Lesson(), None, ("", 0), secrets.token_hex(8)
        self.errands = []               # what a schedule or a watcher has handed in and is not through yet
        self.pausing, self.since_run, self.own, self.at_step = False, False, False, ""        # at_step: the step of a run that is being done. since_run: he asked for something else after the run. own: this request was about a routine

    # ---- his words ---------------------------------------------------------
    def sure(self, act, **more):
        """A step that this file made of his words itself. A model cannot make one, because it never sees the sign."""
        return dict(do="habit", act=act, sign=self.sign, **more)

    def certain(self, step):
        return step.pop("sign", None) == self.sign and bool(self.host.said) and not self.remote()

    def remote(self):
        """Is this asked for from his phone (phones.py)? Then no word counts as his own: a run is gone on with, and a routine is changed, only after a yes at the PC."""
        return bool(getattr(self.host, "by_phone", False))

    def plain(self):
        """The routines that are only words. One he showed by hand has its own way of being changed and run."""
        return {n: r["steps"] for n, r in self.state["routines"].items() if not r.get("taught")}

    def elsewhere(self):
        """A guide or a video that he follows step by step waits for him. Then "go on" and "done" are said to that, and habits.py is asked before it."""
        return any(a and a.going() for a in map(self.host.addons.get, ("guide", "follow")))

    def heard(self, raw):
        """His words about a routine in English, if he speaks another language and it is one of the few sentences that abroad.py is certain of."""
        led = course.TASKS if any(x.get("led") for x in self.all_runs()) else ()
        return tongue.code != "en" and english(raw, tongue.code, (*self.state["routines"], *led)) or raw

    def taking(self, raw):
        """What comes before everything else: an answer to a question of ours, and what he says to a lesson."""
        if not self.sign or self.remote() or not self.which and not self.lesson.open():
            return None
        raw = self.heard(raw)
        said = " ".join(words.clean(raw))
        if self.which and time.time() - self.which[1] < ANSWER and (edit := amend.pick(self.which[0], said)):
            return self.sure("edit", edit=edit, aloud=True)
        if self.lesson.open() and said != self.at_step and not self.showing(raw) and (edit := self.lesson.take(said, raw)) and not (edit["act"] == "done" and not edit.get("name") and self.elsewhere() and not OURS.search(said)):
            return self.sure("lesson", edit=edit, aloud=True)

    def showing(self, raw=None):
        """Is he showing something by hand at the same time (teach.py)? With his words: are they about that? "Done" ends what began last."""
        teach = self.host.addons.get("teach")
        if raw is None:
            return bool(teach and teach.watch)
        return bool(teach and (teach.watch or teach.draft) and (teach.quick(raw) or {}).get("do") == "teach")

    def all_runs(self):
        return [x for x in (self.state["course"], *self.waiting) if x]

    def unfinished(self):
        return sorted((x for x in self.all_runs() if course.open(x)),
                      key=lambda x: x.get("created", x["when"]))

    def select(self, run, starting=False):
        """Select without losing either the progress or the live window binding of the previous run."""
        now = self.state["course"]
        if now is run:
            return
        if not starting and (self.running or self.leading):
            raise Trouble("another job is still running; stop it first")
        if now:
            self.run_windows[course.identity(now)] = self.paused_window, self.step_windows
        self.waiting = [x for x in self.all_runs() if x is not run and course.open(x)]
        self.state["course"] = run
        self.paused_window, self.step_windows = self.run_windows.get(course.identity(run), (None, None))

    def numbered(self, number):
        shown = pointing.current(self.host)
        ids = [key[4:] if key.startswith("run/") else "" for key in shown.keys] if shown and shown.kind == "jobs" else []
        if not hasattr(self.host, "_pointing"):
            ids = [course.identity(x) for x in self.unfinished()]
        if not 1 <= number <= len(ids):
            raise Trouble("there is no unfinished job with that number; ask what is unfinished")
        if not ids[number - 1]:
            raise Trouble("that one is no request of yours; ask what you were doing")
        run = next((x for x in self.unfinished() if course.identity(x) == ids[number - 1]), None)
        if run is None:
            raise Trouble("that job is finished, forgotten or expired; ask what is unfinished")
        return run

    def elsewheres(self, choice):
        """Is this number a row of the whole list that another part has? See jobs.py."""
        n = choice.get("number", 0)
        if not n or not hasattr(self.host, "_pointing"):
            return False
        shown = pointing.current(self.host)
        return not (shown and shown.kind == "jobs" and not shown.asking and pointing.local(self.host)
                    and 0 < n <= len(shown.keys) and shown.keys[n-1].startswith("run/"))

    def chosen_job(self, choice):
        if "number" in choice:
            return self.numbered(choice["number"])
        run = next((x for x in self.unfinished() if course.identity(x) == choice["job"]), None)
        if run is None:
            raise Trouble("that job is finished, forgotten or expired")
        return run

    def list_unfinished(self):
        import jobs
        self.expired()
        runs = self.unfinished()
        out, shown = [], []
        for i, run in enumerate(runs, 1):
            private = jobs.hidden(run)
            goal = jobs.run_name(run, private)
            shown.append(("run/" + course.identity(run), goal))
            if private:
                out.append(f"{i}. {goal}.")
                continue
            done = [x for x, state in zip(run["steps"], run["state"]) if state == "done"]
            why = run.get("why") or {"paused": "Paused", "stopped": "You stopped it", "late": "Ran out of time"}.get(run.get("how"), "TerpPilot closed before it finished")
            out.append(f"{i}. {course.short(goal, 180)}. Checked: {'; '.join(done) or 'none'}. {why}. {int(course.age(run) // 60)} minutes ago.")
        pointing.show(self.host, "jobs", shown, seconds=course.SOON)
        if not out:
            return "Nothing is unfinished. Tell me what you want to do next."
        return "Unfinished work: " + " ".join(out)

    def lead(self, run, going=False):
        """Update one model job by its stable identity; every other unfinished job keeps its own record."""
        with self.lock:
            now = self.state["course"]
            if self.running or not run and not now.get("led"):
                return
            if run.get("brief") and course.open(now) and not now.get("brief"):
                return
            if run:
                key = course.identity(run)
                if now and course.identity(now) != key:
                    self.run_windows[course.identity(now)] = self.paused_window, self.step_windows
                    self.paused_window, self.step_windows = self.run_windows.get(key, (None, None))
                others = [x for x in self.all_runs() if course.identity(x) != key and course.open(x)]
                self.state["course"], self.waiting = run, others
            else:
                self.state["course"] = self.waiting.pop(0) if self.waiting else {}
                self.paused_window, self.step_windows = self.run_windows.get(course.identity(self.state["course"]), (None, None)) if self.state["course"] else (None, None)
            self.leading, self.led = going, True
            self.jot()
        if not going:
            self.followed()

    def named(self, said, run):
        """Does he say which one he means, and not only "go on"?"""
        return course.quick(said, dict(run, when=run.get("when", 0) - course.SOON))

    def bring(self, said):
        """Only an unambiguous name changes which job is selected."""
        with self.lock:
            if self.running or self.leading or course.quick(said, self.state["course"]):
                return
            matches = [x for x in self.unfinished() if self.named(said, x)]
            if len(matches) == 1:
                self.select(matches[0])

    def onward(self, raw, other=False, ours=False):
        """Does he want to go on with that long request? other: somebody else has just asked him something. ours: we have."""
        if not self.sign or self.remote() or self.running or course.tentative(raw):
            return False
        said = " ".join(words.clean(self.heard(raw)))
        choice = course.unfinished(said)
        if choice and (other and choice.get("number") or self.elsewheres(choice)):
            return False
        if choice and choice["act"] == "resume":
            run = self.chosen_job(choice)
            if not run.get("led"):
                return False
            self.select(run)
            self.selected_job = course.identity(run)
            return True
        self.bring(said)
        run = self.state["course"]
        if not run.get("led") or (other or self.elsewhere() or self.since_run) and not self.named(said, run):
            return False                        # he asked for something else since then, and "go on" may be about that
        return course.resumes(said, run, ours)

    def expired(self, began=False):
        """Each job expires independently; an active job is not discarded mid-step."""
        with self.lock:
            before = self.all_runs()
            keep = [x for x in before if course.fresh(x) or not began and x is self.state["course"] and (self.leading or self.running)]
            if len(keep) != len(before):
                self.state["course"] = keep[0] if keep else {}
                self.waiting = keep[1:]
                live = {course.identity(x) for x in keep}
                self.run_windows = {k: v for k, v in self.run_windows.items() if k in live}
                self.jot()

    def about(self, raw):
        """What he wants with a run or a routine, where no model is needed."""
        if not self.sign or self.remote():
            return None
        original, raw = raw, self.heard(raw)
        said = " ".join(words.clean(raw))
        choice = course.unfinished(said)
        if choice and self.elsewheres(choice):
            return None
        if choice and (choice["act"] == "unfinished" or not course.tentative(original)):
            if choice["act"] == "unfinished":
                return self.sure("course", how="unfinished")
            run = self.chosen_job(choice)
            if choice["act"] == "resume" and run.get("led"):
                return None
            return self.sure("course", how=choice["act"], job=course.identity(run))
        if said == "forget that one" and self.selected_job and not hasattr(self.host, "_pointing") and not course.tentative(original):
            return self.sure("course", how="forget", job=self.selected_job)
        self.bring(said)
        run = self.state["course"]
        going = bool(self.running)
        got = course.quick(said, run, going)
        if got and got["act"] not in ("where", "pause") and course.tentative(original):
            return None
        if got and not going and (self.elsewhere() or self.since_run and not (got["act"] == "resume" and ONWARD.search(said))) and not course.quick(said, dict(run, when=run.get("when", 0) - course.SOON), False):
            got = None                          # "try again" is about what he asked for last, and that was something else
        if got and run.get("led") and got["act"] not in ("where", "forget"):
            got = None                          # pilot.py goes on with it, see onward
        if got:
            return self.sure("course", how=got["act"], aloud=True, **({"step": got["step"]} if "step" in got else {}))
        if part := once.quick(said, {n: r["steps"] for n, r in self.state["routines"].items()}, raw):
            return self.sure("once", name=part["name"], steps=part["steps"], says=part["says"], aloud=True)
        recent = self.lately[0] if time.time() - self.lately[1] < 300 else ""
        everything = {n: r["steps"] for n, r in self.state["routines"].items()}
        if edit := amend.quick(said, everything, raw, recent if recent in everything else ""):
            return self.sure("edit", edit=edit, aloud=True)
        if (new := tutor.start(said, raw)) is not None and not going and not self.showing() and not (self.lesson.open() and self.lesson.noted):
            return self.sure("lesson", start=new["name"], aloud=True)
        for name, steps in sorted(self.plain().items(), key=lambda x: -len(x[0])):       # "find recipe book" before "find recipe"
            if amend.name_key(name) + " " in said and fields.names(steps) and (values := fields.heard(said, name, steps, raw)) and not fields.missing(steps, values):
                return dict(do="habit", act="run", name=name, **{"with": values})
        return None

    def long(self, raw):
        """One request with at least three parts, done as a run. "more": he may not be done talking."""
        if self.sign and not self.remote() and not self.running and not self.lesson.open() and (steps := split.steps(raw)) and not tutor.secret(raw):
            return self.sure("long", steps=steps, more=True)
        return None

    def whole(self, raw):
        """Is this for us in one piece? Asked before a request is cut in two at an "and"."""
        return self.rehearsal(raw) or self.taking(raw) or self.about(raw) or self.long(raw)

    # ---- starting ----------------------------------------------------------
    def prepare(self, steps, values, routines, shown=()):
        """[(words, cue)]. What a step is gets decided before his words go into its blanks: a title with "then" in it changes nothing."""
        put = lambda text: fields.fill([text], values)[0] if fields.names([text]) else text

        def filled(pairs, inner=False):
            out = []
            for step, cue in pairs:
                text = put(step)
                if inner and cues.ENDS.fullmatch(" ".join(words.clean(step))):       # "if it says Offline, stop" is about the routine
                    cue = dict(kind="end")
                elif cue:
                    cue = {k: filled(v, True) if k in ("then", "other") else put(v) if isinstance(v, str) and k != "kind" else v for k, v in cue.items()}
                elif text != step and (cues.parse(text) or {}).get("kind") == "wait":        # "wait {time}"
                    cue = cues.parse(text)
                out.append((text, cue))
            return out
        known = lambda x: y if (y := self.heard(x)) != x and cues.parse(y, routines) and not cues.parse(x, routines) else x         # any other step stays in his own words
        return filled(cues.tree([known(x) for x in steps], {n: [known(x) for x in some] for n, some in routines.items()}, shown=shown))

    def begin(self, name, what="", only=None):
        """only: the steps to do this time, counted from 0 as they stand in the routine. The others count as left out."""
        r = self.state["routines"][name]
        if name in self.running:
            raise Trouble(f"{name} is already running")
        if only is not None and r.get("taught"):
            raise Trouble(f"{name} was shown by hand, and each of its steps counts on the one before it, so I can only do all of it")
        if r.get("taught"):
            if self.blank(name) and not what:
                raise Trouble(f"{name} needs to know what for")
            if "teach" not in self.host.addons:
                raise Trouble(f"{name} was shown by hand, and that part is switched off in the setup")
            what = what if isinstance(what, dict) else what and str(what)
            asks = [(ask, seen, None) for ask, seen in self.host.teach.ready(name, r, what)]
        else:
            blanks, plain = fields.names(r["steps"]), self.plain()
            if isinstance(what, dict) and (wrong := [k for k in what if k not in blanks]):
                raise Trouble(f"{name} has no blank called {wrong[0]!r}")
            if question := fields.missing(r["steps"], what):
                raise Trouble(f"{name} needs to know what for" if blanks == ["it"] else f"{name} needs to know more. Ask him: {question}")
            shown = [n for n in self.state["routines"] if n not in plain]
            try:
                asks = [(ask, None, cue) for ask, cue in self.prepare(r["steps"], what, plain, shown)]
                if only is not None:            # a routine or a "repeat" in it is several steps by now
                    each = [i for i, x in enumerate(r["steps"]) for _ in self.prepare([x], what, plain, shown)]
                    if len(each) != len(asks) or not set(only) & set(each):
                        raise ValueError(f"I can't tell the steps of {name} apart, so I did not start it.")
                    only = [n for n, i in enumerate(each) if i in only]
            except ValueError as e:
                raise trouble(e)
        self.start(name, asks, what, only)

    def start(self, name, asks, what="", only=None):
        run = course.new(name, [ask for ask, _, _ in asks], what)
        run.update(cues=[cue for _, _, cue in asks], taught=any(seen for _, seen, _ in asks))
        if name:                                # to see later whether it is still the same routine, and how he wrote what is in its blanks
            run.update(was=list(self.steps(name)), said=(self.host.said or "")[:2000] if run["taught"] and what else "")
        todo = list(range(len(asks))) if only is None else only
        if len(todo) < len(asks):
            run["out"] = [i for i in range(len(asks)) if i not in todo]        # "start over" leaves them out again
            for i in run["out"]:
                course.mark(run, i, "skipped")
        with self.lock:
            self.select(run, starting=True)
            self.leading = False
            self.paused_window = None
            self.step_windows = None
            self.off(name, asks, todo, run)

    def bars(self):
        """What he said not to do since the order began, see bars.py."""
        return getattr(getattr(self.host, "terppilot", None), "bars", None)

    def part_of(self, goal):
        """When the order began whose part this request is, or 0. His "don't save it", said while it was being split up or between two parts, is as good as one said to the part itself."""
        return self.order_began if self.running and self.at_step and self.at_step == " ".join(words.clean(goal)) else 0

    def at_work(self):
        """The parts of the order that runs: [(his words, is it done)]."""
        run = self.state["course"] if self.running else None
        s = run and course.look(run)
        return [(x, state in ("done", "skipped")) for x, state in zip(s["steps"], s["state"])] if s else []

    def off(self, name, asks, todo, run, target=None, windows=None):
        self.order_began = getattr(self.bars(), "since", 0)
        self.running.add(name)
        self.runs += 1
        self.pausing = self.since_run = False
        if name:
            self.lately = name, time.time()
        threading.Thread(target=self.go, args=(name, asks, self.turn, todo, run, self.remote(), target, windows), daemon=True).start()

    # ---- running -----------------------------------------------------------
    def written(self, run):
        """After every step: this is what is left of it when the PC goes off."""
        if any(x is run for x in self.all_runs()):
            if sent.BOOK.here():
                run["private"] = True           # it stands in no file from now on, see save
            with self.lock:
                self.jot()
            self.followed()

    def on_way(self):
        """Is it the last run that goes on now, and not another one?"""
        return self.state["course"].get("name") in self.running and self.state["course"].get("how") == ""

    def followed(self):
        """Where the run stands, for the panel."""
        run = self.state["course"]
        s, going = course.look(run), self.on_way()
        if not s:
            return self.host.push(t="habit", do="course", steps=[])
        self.host.push(t="habit", do="course", name=s["name"], steps=[dict(text=x, state=y or "todo") for x, y in zip(s["steps"], s["state"])], at=s["at"], how=s["how"], why=s["why"], going=going, can=course.can(run, going), job="run/" + course.identity(run))

    def go(self, name, asks, turn, todo, run, phone=False, target=None, windows=None):
        """Every step is a request of its own, so each one is read back, and asked about if it sends or deletes something. phone: it was started there, so no step of it counts as his own word."""
        self.target.bound = target
        windows = dict(windows or {})
        bad, start, shown, late, ask, n, ended = [], time.perf_counter(), any(seen for _, seen, _ in asks), False, "", 0, False
        kept = self.bars()
        title, on = sentence(name) or "Your request", lambda: self.turn == turn and not self.closed
        try:
            if len(todo) >= 3 and on() and not self.pausing and (plan := course.preview([asks[i][0] for i in todo])):
                news(self.host, plan, still=on)
            for at in todo:
                self.target.step = at
                self.target.replay = at in windows
                saved = windows.pop(at, self.target.bound)
                self.target.bound = current_window(saved)
                ask, seen, cue = asks[at]
                n, r = at + 1, {}
                if kept and not cue and on() and kept.off(ask):     # he took it back before its turn came
                    course.mark(run, at, "skipped")
                    self.written(run)
                    continue
                if on() and self.pausing:
                    course.stop(run, at, "paused")
                    self.host.push(t="habit", do="ran", name=name, ok=False, text=f"{title} is paused before step {n} of {len(asks)}.")
                    return
                if on():
                    course.mark(run, at, "")
                    self.written(run)
                    if on():
                        self.host.push(t="habit", do="run", name=name, step=n, of=len(asks), text=ask)
                    if seen and on() and not self.pausing:       # one he showed by hand: teach.py does exactly that
                        self.host.teach.armed, self.host.teach.rest = (ask, seen), [x for _, x, _ in asks[n:]]
                    self.target.root = cue
                    self.target.entry = saved.entry if isinstance(saved, Branch) else self.target.bound
                    r = self.dispatch(ask, cue, on, phone)
                    if r.get("status") in FINE or r.get("status") == "ended":
                        windows[at] = self.target.entry
                        self.target.bound = after_condition(self.target.bound)
                    elif cue and cue.get("did"):
                        windows[at] = Branch(self.target.entry, self.target.bound)
                if kept and not cue and on() and r.get("status") != "stopped" and not r.get("lost_target") and (ask in kept.skipped or r.get("left_out")):         # he took it back while it was at work, and the act itself was held
                    course.mark(run, at, "skipped")
                    continue
                if not on() and r.get("status") in FINE:        # it was through before he said stop, so it is not done again
                    course.mark(run, at, "done")
                if not on() or r.get("status") == "stopped":
                    course.stop(run, at, "closed" if self.closed else "stopped")
                    return self.host.push(t="habit", do="ran", name=name, ok=False, text=f"{'I' if shown else title} stopped at step {n} of {len(asks)}.")
                if r.get("status") == "paused":
                    course.stop(run, at, "paused")
                    self.host.push(t="habit", do="ran", name=name, ok=False, text=f"{title} is paused at step {n} of {len(asks)}.")
                    return news(self.host, course.tell(run))
                if r.get("status") == "ended":  # as he had planned it: what comes after is left out
                    course.mark(run, at, "done")
                    for i in range(at + 1, len(asks)):
                        if run["state"][i] in course.OPEN:
                            course.mark(run, i, "skipped")
                    course.stop(run, at, "finished")
                    ended = True
                    break
                if r.get("status") in FINE:
                    course.mark(run, at, "done")
                    if not name and not sent.BOOK.here():       # "save what I just did as ..." can keep it
                        self.recent = self.recent[-20:] + [(time.time(), ask, False)]
                else:
                    why = course.short(r.get("say") or "it did not work", 120)
                    bad.append((ask, why))
                    why = "it did not work" if sent.BOOK.here() else privacy.scrub(why)         # this one is written down
                    course.mark(run, at, "failed", why)
                    # A failed request repeats at its entry, even if it closed a dialog.
                    windows.setdefault(at, self.target.entry)
                    late = r.get("late")
                    if shown or late or cue or not name or r.get("lost_target"):  # never continue in a different tab after his turn
                        course.stop(run, at, "late" if late else "failed", why)
                        break
            else:
                course.stop(run, len(asks) - 1, "finished")
        except Exception as e:
            self.host.log("habit", trouble=repr(e)[:200])
            bad.append((ask, "something broke on my side"))
            course.stop(run, max(n - 1, 0), "failed", "something broke on my side")
        finally:
            how = run.get("how")
            if shown:
                self.host.teach.armed = None    # a step that never got its turn must not wait for his next words
            if self.state["course"] and self.state["course"] is not run and course.open(run) and not self.on_way():       # another one ran meanwhile. "Try again" is about the one that stopped last
                self.waiting = [x for x in self.all_runs() if x is not run and course.open(x)]
                self.state["course"] = run
            binding = current_window(windows.get(run["at"], self.target.bound)) if course.open(run) else None
            replay = {i: w for i, w in windows.items() if run["state"][i] != "skipped"}
            self.run_windows[course.identity(run)] = binding, replay
            if self.state["course"] is run:
                self.paused_window, self.step_windows = binding, replay
            if len(self.running) < 2:           # else the other one has yet to see it
                self.pausing = False
            self.running.discard(name)          # last: from here on he can have it go on, and that is another thread
            self.written(run)
        text = f"{title} is ready{', without what you left out' * bool(run.get('out'))}." if not bad else f"{title}: {sum(run['state'][i] == 'done' for i in todo)} of {len(todo)} done. " + " ".join(f'"{course.short(a, 50)}" did not work: {s.rstrip(".")}.' for a, s in bad[:2])
        gone = run["state"].count("skipped")
        every = f"Done, {len(asks) - gone} of {len(asks)} steps, {gone} left out." if gone else f"Done, all {len(asks)} steps."
        if not name and not bad:
            text = every if len(todo) > 1 else "Done."
        if ended and not bad:
            text = f"{title} ended at step {n} of {len(asks)}, as you planned it."
        broke = bool(bad) and how in ("failed", "late")
        if shown or late or broke:
            text = (f"{title + ': ' if not shown else ''}I stopped at step {n} of {len(asks)}, {course.short(ask, 60)}: {bad[-1][1].removeprefix('That did not work: ')}" if bad else
                    (every if len(asks) > 1 else "Done.") + " I saw nothing change after the last one, so have a look." * self.host.teach.still)
        if course.open(run) and not bad and not ended:      # he had one step done again, and others still wait or did not work
            text = course.tell(run)
        if bad:
            text = text.rstrip(".") + (". Say try again, or skip it." if broke else ". Say try again for what did not work.")
        self.host.push(t="habit", do="ran", name=name, ok=not bad, text=text, ms=round(1000 * (time.perf_counter() - start)))
        self.host.log("habit", ran=name, steps=len(todo), failed=len(bad))
        news(self.host, text)

    def dispatch(self, text, cue, on, phone):
        """A stop or pause can arrive during the save or the progress notice."""
        if not on():
            return dict(status="stopped")
        if self.pausing:
            return dict(status="paused")
        return (self.cue(cue, on, phone) if cue else self.ask(text, on, phone)) or {}

    def ask(self, text, on, phone=False):
        """One step, as a request of its own."""
        try:
            hwnd = self.follow()
        except Trouble as e:
            return dict(status="failed", lost_target=True, say=str(e))
        if not on():
            return dict(status="stopped")
        if self.pausing:
            return dict(status="paused")
        self.at_step = " ".join(words.clean(text))
        try:                                    # even the window now in front can change while the request is in line
            bound = self.target.bound if hwnd else None   # still runs on the other thread
            def still():
                try:
                    return on() and (not bound or self.destination(bound).chain == bound.chain)
                except Trouble:
                    return False
            r = self.host.do(text, still=still, **(dict(window=hwnd) if hwnd else {}), **(dict(phone=True) if phone else {}))
        finally:
            self.at_step = ""
        # Even a launch before the first wait changes where the next step goes.
        if (r or {}).get("status") == "done" and any(
            isinstance(x, dict) and (x.get("do") in MOVES - {"answer", "think"} or x.get("do") == "pc" and x.get("app"))
            for x in r.get("steps") or ()
        ):
            self.target.bound = RELEASED
        elif hwnd:
            try:
                self.follow(after=r or {})
            except Trouble as e:
                if (r or {}).get("status") not in FINE:
                    return dict(r or dict(status="failed", say=str(e)), lost_target=True)
                # Don't retry a successful step. The next one must check this same missing target.
        return r

    def intact(self, chain):
        return (all(self.window_identity(w) == identity for w, identity in chain)
                and all(self.kin(child, owner) for (owner, _), (child, _) in zip(chain, chain[1:])))

    def identified(self, hwnd):
        identity = self.window_identity(hwnd)
        if not identity:
            raise Trouble("I cannot find the window the routine waited for")
        return hwnd, identity

    def capture_window(self, hwnd, wait_step=None):
        now = self.standing()
        if hwnd not in now:
            raise Trouble("I cannot find the window the routine waited for")
        return Destination((self.identified(hwnd),), now, wait_step, wait_step is None and self.target.bound is RELEASED)

    def destination(self, bound, *, opened=False, exact=False):
        """Only a step just performed can introduce a dialog. The user may
        have opened one while the routine was paused or waiting in line."""
        chain, known = bound.chain, bound.known
        front, now = self.front() if opened else None, self.standing()
        if len(chain) > 1 and chain[-1][0] not in now:
            child, owner = chain[-1][0], chain[-2][0]
            if exact or not self.can_return(child, owner):
                raise Trouble("I cannot find the window the routine waited for")
            chain = chain[:-1]
            opened = False
        if not all(w in now for w, _ in chain) or not self.intact(chain):
            raise Trouble("I cannot find the window the routine waited for")
        others = now.difference(w for w, _ in chain)
        dialogs = {w for w in others if any(self.kin(w, owner) for owner, _ in chain)}
        if dialogs:
            if not (opened and dialogs == {front} and front not in known and self.kin(front, chain[-1][0])):
                raise Trouble("Another dialog is open in the window the routine waited for")
            chain += (self.identified(front),)
        return bound._replace(chain=chain, known=known | now)

    def follow(self, *, after=None):
        """The window the routine waited for, or None before a window was chosen."""
        if isinstance(bound := getattr(self.target, "bound", None), Destination):
            opened = after is not None and after.get("status") in FINE
            self.target.bound = self.destination(bound, opened=opened, exact=self.target.replay and after is None)
            if after is not None:
                self.target.replay = False
            elif self.target.entry is bound:
                self.target.entry = self.target.bound
            return self.target.bound.chain[-1][0]

    def cue(self, cue, on, phone=False):
        """A step that is no request. Gives what host.do gives."""
        kind = cue["kind"]
        if kind == "wait":
            end = time.monotonic() + cue["seconds"]
            while on() and not self.pausing and (left := end - time.monotonic()) > 0:
                time.sleep(min(left, .1))
            return dict(status="done" if time.monotonic() >= end else "paused" if self.pausing else "stopped")
        if kind == "say":
            self.host.say(cue["text"])
            return dict(status="done")
        if kind == "ask":
            yes = self.host.approve("Go on with the routine", cue["text"])
            self.state["course"]["asked"] = not yes     # then he has heard this question, and "go on" is the answer. A yes was only for this one, not for the next
            return dict(status="done" if yes else "paused")
        if kind == "end":
            return dict(status="ended")
        if kind == "until":
            return self.until(cue, on)
        if kind == "if":
            try:                                # did: which side, and how much of it is done. What was sent there is not sent again when he says "try again"
                if not (did := cue.get("did")):
                    text = ""
                    if not cue.get("open"):
                        hwnd = self.follow()
                        if not hwnd and self.target.root is cue:
                            # The branch may open another app. Record the
                            # window we actually read, before running it.
                            hwnd = self.front()
                            if hwnd:
                                self.target.entry = self.capture_window(hwnd)
                            elif self.host.desktop:
                                raise Trouble("there is no window in front")
                        text = self.shown(hwnd)
                    if not cue.get("open") and not text.strip():
                        raise Trouble("I can't read anything in that window")
                    did = "then" if cues.holds(cue, text, self.programs() if cue.get("open") else ()) else "other", 0
                    # A slow read can finish after Stop or Pause. No action
                    # committed this choice yet, so re-read it on resume.
                    if not on() or self.pausing:
                        return dict(status="paused" if self.pausing else "stopped")
                side, n = cue["did"] = list(did)
            except Trouble as e:
                return dict(status="failed", say=str(e))
            for ask, inner in cue[side][n:]:
                if not on():
                    return dict(status="stopped")
                r = self.dispatch(ask, inner, on, phone)
                if r.get("status") == "ended":
                    cue.pop("did", None)
                if r.get("status") not in FINE:
                    if not n and r.get("status") != "paused" and not (inner and inner.get("did")):
                        cue.pop("did", None)    # nothing is done yet, so "try again" looks anew
                    return r
                n += 1
                cue["did"] = [side, n]
                with self.lock:                 # also when the PC goes off now
                    self.jot()
            cue.pop("did", None)
            return dict(status="done")
        return dict(status="failed", say=f"I do not know the step {kind!r}")

    def until(self, cue, on):
        end, blind = time.monotonic() + cue["most"], 0
        try:
            hwnd = self.follow() or self.front()
            if hwnd and not isinstance(getattr(self.target, "bound", None), Destination):
                self.target.bound = self.capture_window(hwnd, self.target.step)
                if self.target.root is cue:
                    self.target.entry = self.target.bound
            elif hwnd and self.target.bound.wait_step is None:
                self.target.bound = self.target.bound._replace(wait_step=self.target.step, released_before=False)
        except Trouble as e:
            return dict(status="failed", lost_target=True, say=str(e))
        if not hwnd and self.host.desktop:
            return dict(status="failed", say="There is no window in front")
        while on():
            if self.pausing:
                return dict(status="paused")
            if hwnd and not self.intact(self.target.bound.chain):
                return dict(status="failed", lost_target=True, say="I cannot find the window the routine waited for")
            began = time.monotonic()
            try:
                if began <= end and cues.holds(cue, self.shown(hwnd)):
                    if not on() or self.pausing:
                        return dict(status="paused" if self.pausing else "stopped")
                    # A slow read can return Ready after the document closed.
                    # Even a local next step like "say" must not run then.
                    if hwnd and not self.intact(self.target.bound.chain):
                        return dict(status="failed", lost_target=True, say="I cannot find the window the routine waited for")
                    if time.monotonic() <= end:
                        return dict(status="done")
                blind = 0
            except Trouble as e:
                blind += 1
                if blind >= BLIND:
                    return dict(status="failed", say=str(e))
            if time.monotonic() >= end:
                what = f"it did not say {cue['shows']}" if cue.get("shows") else f"it still says {cue['gone']}"
                return dict(status="failed", say=f"I waited {max(1, round(cue['most'] / 60))} minutes and {what}" if cue["most"] >= 90 else f"I waited {round(cue['most'])} seconds and {what}")
            rest = min(end, time.monotonic() + max(LOOK, 10 * (time.monotonic() - began)))        # a window that is slow to read is read less often
            while on() and not self.pausing and (left := rest - time.monotonic()) > 0:       # but a stop does not wait for that
                time.sleep(min(left, .1))
        return dict(status="stopped")

    # ---- asked for by voice or in the panel ----------------------------------
    def picked(self, step, _=None):
        """The last run: go on, skip, again, over, from, where, pause, forget."""
        self.own = True
        if step.get("how") == "unfinished":
            return self.list_unfinished()
        if key := step.get("job"):
            run = next((x for x in self.unfinished() if course.identity(x) == key), None)
            if run is None:
                raise Trouble("that job is finished, forgotten or expired")
            self.select(run)
            self.selected_job = key
        run, how, at = self.state["course"], step.get("how"), step.get("step")
        s, sure = course.look(run), self.certain(step)
        if not s:
            raise Trouble("there is no run of a routine to go on with")
        if how == "where":
            return course.tell(run, self.on_way())
        if not sure:
            try:
                todo = course.plan(run, how, at) if how not in ("pause", "forget") else []
            except ValueError as e:
                raise trouble(e)
            what = dict(pause="Pause the routine", forget="Forget the last run", over="Start the last run over", skip="Leave out a step and go on with the last run").get(how, "Go on with the last run")
            will, was = [s["steps"][i] for i in todo], json.dumps(self.state["routines"])
            if how == "over" and (r := self.state["routines"].get(s["name"])) and not self.same(r, s):       # it does what the routine is now, so that is what he has to see
                plain = self.plain()
                try:
                    will = list(r["steps"]) if r.get("taught") else [ask for ask, _ in self.prepare(r["steps"], s["what"], plain, [n for n in self.state["routines"] if n not in plain])]
                except ValueError as e:
                    raise trouble(e)
            out = [x for i, (x, how_) in enumerate(zip(s["steps"], s["state"])) if how_ in course.OPEN and i not in todo] if how not in ("over", "pause", "forget") else []
            will = "; ".join(will) + (". " * bool(will) + "Left out: " + "; ".join(out) if out else "")
            if not self.host.approve(what, will or course.tell(run, self.on_way())):
                raise Declined("he said no")
            if self.state["course"] is not run:
                raise Trouble("another routine ran meanwhile, so I left it")
            if json.dumps(self.state["routines"]) != was:
                raise Trouble("a routine was changed meanwhile, so I left it")
        if how == "forget":
            self.forget_run(run)
            return "I forgot that run"
        return self.pick_up(how, at, ask_again=not sure)

    def same(self, r, s):
        """Would this routine do now what that run of it was to do? One that is run inside it can have been changed as well."""
        if r["steps"] != s.get("was", r["steps"]):
            return False
        if s.get("taught") or r.get("taught"):
            return True                         # pick_up sees to those
        plain = self.plain()
        try:
            now = self.prepare(r["steps"], s["what"], plain, [n for n in self.state["routines"] if n not in plain])
        except (ValueError, TypeError):
            return False
        had = json.loads(json.dumps(s.get("cues")))         # a copy, and as it comes out of the file
        try:
            for cue in had if isinstance(had, list) else ():
                anew(cue)
        except (AttributeError, KeyError, TypeError, ValueError):       # damaged
            return False
        return [ask for ask, _ in now] == s["steps"] and (not isinstance(had, list) or len(had) != len(now) or had == json.loads(json.dumps([cue for _, cue in now])))

    def forget_run(self, run):
        """Forget only this identity; on a failed save keep the full collection for a retry."""
        with self.lock:
            if self.running or self.leading:
                raise Trouble("it is still running")
            before, waiting = self.state["course"], self.waiting
            if not any(x is run for x in self.all_runs()):
                raise Trouble("another routine ran meanwhile, so I left it")
            left = [x for x in self.all_runs() if x is not run]
            self.waiting = left[1:]
            try:
                self.swap("course", left[0] if left else {})
            except (OSError, Trouble) as e:
                self.state["course"], self.waiting = before, waiting
                raise Trouble("I could not forget that run. I couldn't change habits.json. Try again") from e
            self.run_windows.pop(course.identity(run), None)
        self.followed()

    def pick_up(self, how, at=None, *, ask_again=False):
        run = self.state["course"]
        if how == "pause":
            if not self.running:
                raise Trouble("no routine is running")
            self.pausing = True
            return None
        if self.running and how != "skip":
            raise Trouble("it is still running")
        if how == "forget":
            return self.forget_run(run)
        if self.running:
            raise Trouble("I can only leave out a step while the routine is paused. Say pause the routine first")
        s = course.look(run)
        if not s:
            raise Trouble("there is no run of a routine to go on with")
        if s.get("led"):
            raise Trouble("say go on with the task, or name its number in unfinished work")
        name = s["name"]
        r = self.state["routines"].get(name)
        if name and not r:
            raise Trouble(f"{name} is not there any more")
        same = not name or self.same(r, s)
        if how == "over" and not same and s.get("out"):
            raise Trouble(f"{name} was changed since, so tell me again which steps to leave out")
        if how == "over" and not same:
            return self.begin(name, s["what"])
        if not same:
            raise Trouble(f"{name} was changed since, so it has to start from the beginning. Say start over")
        if s.get("taught"):
            if not r.get("taught") or "teach" not in self.host.addons:
                raise Trouble(f"{name} is not there any more")
            asks = [(ask, seen, None) for ask, seen in self.host.teach.ready(name, r, s["what"], s["said"] if isinstance(s.get("said"), str) else None)]
            if [ask for ask, _, _ in asks] != s["steps"]:
                raise Trouble(f"{name} was changed since, so it has to start from the beginning")
        else:
            had = s.get("cues") if isinstance(s.get("cues"), list) and len(s["cues"]) == len(s["steps"]) else [cue if (cue := cues.parse(x)) and cue["kind"] in ("wait", "until", "ask", "say") else None for x in s["steps"]]
            asks = [(ask, None, cue) for ask, cue in zip(s["steps"], had)]
        target = self.paused_window if how in ("resume", "skip", "again", "from") else None
        windows = dict(self.step_windows or {})
        verified = False
        if how == "again" and s["how"] == "paused":
            windows.setdefault(s["at"], target)  # redoing an earlier step must not move the paused one
        if how == "over":
            windows.clear()
        elif windows or how == "from":
            try:
                planned = course.plan(run, how, at)
            except ValueError as e:
                raise trouble(e)
            if how == "from":
                # Only the named step is a replay. Subsequent steps follow
                # the dialogs and app changes made during this pass.
                windows = {i: w for i, w in windows.items() if i <= at}
                if isinstance(windows.get(at), Branch):
                    windows[at] = windows[at].entry
                target = windows.get(at, target)
                if isinstance(target, Destination) and target.wait_step is not None and at <= target.wait_step:
                    windows.pop(at, None)
                    target = None  # the wait itself chooses a fresh window
            for i in planned:
                current = current_window(windows.get(i))
                if isinstance(current, Destination):
                    checked = self.destination(current, exact=s["state"][i] in ("done", "failed"))
                    windows[i] = windows[i]._replace(current=checked) if isinstance(windows[i], Branch) else checked
                elif current is RELEASED and not asks[i][2]:
                    # An explicit app change released the old window. Without
                    # another wait there is no verified destination to restore.
                    raise Trouble("I cannot tell which window that step was for. Start from the step that opens it")
            if planned and planned[0] in windows:
                target = current_window(windows[planned[0]])
                verified = True
            elif planned:
                target = after_condition(target)  # he may have skipped a paused condition
        if isinstance(target, Destination) and not verified:
            target = self.destination(target)    # before marking an answer or skipping anything
        if run.pop("asked", None) and not ask_again and how == "resume" and s["how"] == "paused" and (at_ask := asking(asks[s["at"]][2])):       # "go on" is what that step waits for
            if at_ask is True:
                course.mark(run, s["at"], "done")
            else:                               # it stands inside an "if"
                at_ask["did"][1] += 1
            if not course.open(run):
                course.stop(run, len(asks) - 1, "finished")
                with self.lock:
                    self.jot()
                self.followed()
                return f"That was the last step, so {name or 'it'} is done"
        try:
            todo = course.take(run, how, at)
        except ValueError as e:
            raise trouble(e)
        if how in ("over", "from") and isinstance(s.get("out"), list):         # he did not want these, unless he names one now
            for i in [i for i in todo if i in s["out"] and i != at]:
                todo.remove(i)
                course.mark(run, i, "skipped")
            course.mark(run, todo[0], "")
        if s.get("taught"):                     # what stands in the boxes already: before "Send" he hears that as well
            for i, (_, seen, _) in enumerate(asks):
                if seen and seen["do"] == "set" and s["state"][i] == "done" and i not in todo:
                    self.host.teach.filled[course.short(seen["name"], 30) or seen["as"]], self.host.teach.typed = seen["text"], (seen["name"], seen["text"])
        for i in todo if how in ("over", "from") else ():
            anew(asks[i][2])
        if not todo:
            with self.lock:
                self.jot()
            self.followed()
            return f"That was the last step, so {name or 'it'} is done"
        self.off(name, asks, todo, run, target, windows)

    def partly(self, step, _=None):
        """A routine with other steps than usual, this once."""
        if not self.certain(step):
            raise Trouble("he did not ask for this himself, so it was not done")
        if self.at_step:                          # as a step of another one it would run beside it
            raise Trouble("a part of a routine cannot be a step of another one yet")
        self.own = True
        self.run(dict(name=step["name"]), None, step["steps"])
        if self.lesson.open():
            self.host.say("I did not note that, because a part of a routine cannot be a step of another one yet.")
        return step["says"]

    def longer(self, step, _=None):
        """One long request of his, as a run without a name."""
        if not self.certain(step):
            raise Trouble("he did not ask for this himself, so it was not done")
        if "" in self.running:
            raise Trouble("the request before this one is still running")
        self.start("", [(ask, None, cues.parse(ask)) if (cues.parse(ask) or {}).get("kind") in ("wait", "until") else (ask, None, None) for ask in step["steps"]])

    def callers(self, old, new):
        """The other routines that change with a new name: those that run this one, and those with a step that would now start it instead. old: None for a new routine."""
        have = list(self.state["routines"])
        will, out = [n for n in have if n != old] + [new], {}
        for name, r in self.state["routines"].items():
            if name != old and not r.get("taught") and (steps := [renamed(x, old, new, have, will) for x in r["steps"]]) != r["steps"]:
                out[name] = dict(r, steps=steps)
        return out

    def edited(self, step, _=None):
        self.own, edit = True, step.get("edit")
        if not self.certain(step):
            raise Trouble("he did not ask for this himself, so it was not done")
        self.which = None
        if edit["act"] == "which":
            self.which = edit, time.time()
            return edit["say"]
        name = edit["name"]
        if name not in self.state["routines"]:
            raise Trouble(f"there is no routine called {name}")
        steps, self.lately = self.steps(name), (name, time.time())
        if edit["act"] == "tell":
            return amend.told(name, steps)
        try:
            new = amend.apply(steps, edit, self.state["routines"])
        except ValueError as e:
            raise trouble(e)
        shown = {k: v for k, v in self.state["routines"][name].items() if k != "steps"}
        if getattr(self.host, "by_phone", False) and not self.host.approve(f"Change {name}", "; ".join([*([edit["new"]] if edit["act"] in ("rename", "copy") else []), *new])):       # what runs later runs as his own word
            raise Declined("he said no, so it stays as it is")
        if edit["act"] in ("rename", "copy"):
            self.store(edit["new"], new, shown=shown, instead=name if edit["act"] == "rename" else None, also=self.callers(name, edit["new"]) if edit["act"] == "rename" else {})
            if edit["act"] == "rename" and name not in self.running:
                with self.lock:
                    for run in self.all_runs():
                        if run.get("name") == name:
                            run["name"] = edit["new"]
                    self.jot()
                self.followed()
            self.lately = edit["new"], time.time()
            return f"Okay, it is called {edit['new']} now" if edit["act"] == "rename" else f"Okay, {edit['new']} has the same steps"
        self.store(name, new)
        return amend.told(name, new)

    def taught(self, step, _=None):
        """A lesson: begun, told something, or ended with a new routine."""
        self.own = True
        if not self.certain(step):
            raise Trouble("he did not ask for this himself, so it was not done")
        if getattr(self.host, "by_phone", False):              # what he teaches runs later as his own word
            raise Trouble("a routine is taught at the PC, not from the phone")
        if "start" in step:
            return self.lesson.begin(step["start"])
        text = self.lesson.do(step["edit"])
        if self.lesson.state == "ready":
            name, steps = self.lesson.name, self.lesson.steps()
            try:
                self.replaces(name, steps)
                self.store(name, steps)
            except Declined:
                text = self.lesson.ask("The old one stays.")
            except Trouble as e:
                text = self.lesson.ask(sentence(e) + ".")
            else:
                self.lesson.end()
                self.lately, text = (name, time.time()), f"Saved. {amend.told(name, steps)}"
        return text

    def lesson_noted(self, request, result, private):
        """A request is finished: is it a step of the lesson that is going on?"""
        own, self.own, led, self.led = self.own, False, self.led, False
        steps = [x for x in (result or {}).get("steps") or [] if isinstance(x, dict)]
        started = next((x.get("name") for x in steps if x.get("do") == "habit" and x.get("act") == "run"), None)
        if own or self.running and not started or " ".join(words.clean(request)) == self.at_step:
            return
        self.which = None                       # "the second one" and "remove step two" are about something else by now
        if not started:
            self.since_run, self.lately = not led, ("", 0)
        if not self.lesson.open() or self.showing():
            return
        if private:
            if (result or {}).get("status") == "done":
                self.host.say("I did not note that, because that window is private.")
            return
        if self.state["routines"].get(started, {}).get("taught"):
            return self.host.say(f"I did not note that, because {started} was shown by hand, and such a routine cannot be a step of another one yet.")
        self.lesson.add(request, result)
        if self.lesson.why:
            self.host.say(self.lesson.why)
