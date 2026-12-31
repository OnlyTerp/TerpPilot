"""A long job that goes on while he sleeps, with an end to its time and its money, and handing it to another agent halfway.

  OvernightJob     begins only after he saw how success will be checked, and what it may cost. Waits for its trigger, does the steps, checks the result in the window or on the disk
  TriggerSpec      a file, words in a window, a time, or a test. This program looks, never a model, so waiting costs nothing
  export_handoff   what is done, what is left and what he said no to, sealed, without secrets
  resume_handoff   the other agent goes on with it: once, with what is left only

Every step that pays, sends, deletes, installs or talks to somebody is asked about right before it is done. There is no list of allowed steps to carry over, so no yes outlives a sleep, a
restart or a handoff. What he said no to stays no. A step that was cut off in the middle may have gone through, so that one is asked about whatever it is.
The job can be picked up for as long as a run of a routine, see course.py.
"""
import hashlib
import hmac
import json
import math
import re
import secrets
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import course
import effects
import ledger
import pc
import pilot
import privacy
import workflows
from workflows import Refused, fingerprint, flat, mark, shows

EVERY = 5.0                     # seconds between two looks at a trigger that nobody rings the bell for
MOST = course.LONG / 60         # minutes: longer than that nothing can be picked up again
DOES = (*workflows.ROUTINE, "work")         # "work" is a piece that needs a brain. Its own presses go through pilot.py and are asked about there as well
FORMAT = 1


class Capped(Exception):
    """The time or the money is used up. Raised where the next question to a model would be, so that it is not asked."""


class Tampered(Refused):
    """This pack is not as it was sealed."""


# ---- what it waits for, and how it is checked -------------------------------------
@dataclass(frozen=True)
class TriggerSpec:
    """kind and value: file_exists (a whole path), window_shows (words), time_at (seconds since 1970), predicate (a function that says True)."""
    kind: str
    value: object

    def __post_init__(self):
        v = self.value
        good = dict(file_exists=lambda: isinstance(v, (str, Path)) and Path(v).is_absolute(), window_shows=lambda: isinstance(v, str) and bool(re.search(r"\w", v)),
                    time_at=lambda: type(v) in (int, float) and 0 < v < 3e10, predicate=lambda: callable(v)).get(self.kind)
        if good is None or not good():
            raise Refused(f"I cannot wait for {self.kind} {v!r}"[:200])

    def met(self, look, now):
        if self.kind == "time_at":
            return now >= self.value
        if self.kind == "file_exists":
            return Path(self.value).exists()
        return shows(look(), self.value) if self.kind == "window_shows" else self.value() is True

    def due(self, now):
        """Seconds until it is worth looking again."""
        return self.value - now if self.kind == "time_at" else EVERY

    def say(self):
        if self.kind == "time_at":
            return "it is " + time.strftime("%Y-%m-%d %H:%M", time.localtime(self.value))
        return {"file_exists": f"the file {self.value} is there", "window_shows": f'the window shows "{self.value}"', "predicate": "its test says so"}[self.kind]

    def plain(self):
        return dict(kind=self.kind, value=str(self.value) if self.kind == "file_exists" else self.value)


def check_of(x):
    """An acceptance check: words that the window has to show, or a file that has to be there. What only a function knows cannot be shown to him beforehand."""
    spec = x if isinstance(x, TriggerSpec) else TriggerSpec(**x) if isinstance(x, dict) else TriggerSpec("window_shows", x)
    if spec.kind not in ("window_shows", "file_exists"):
        raise Refused("a check has to be something he can see: words in a window, or a file")
    return spec


# ---- a step -----------------------------------------------------------------------
def step_of(x):
    """Only what is known of a step. That somebody writes "approved" on it changes nothing."""
    s = {k: x[k] for k in ("do", "label", "role", "value", "say") if x.get(k) is not None}
    s.update(id=str(x.get("id") or ""), do=str(s.get("do") or "work"), label=flat(s.get("label")))
    if not re.fullmatch(r"[\w.-]{1,40}", s["id"]) or privacy.secret(s["id"]):
        raise Refused("each step needs a short id")
    s["say"] = flat(s.get("say")) or flat(f"{s['do']} {s['label']}")
    if s["say"] == "work":
        raise Refused(f"step {s['id']} does not say what it does")
    return s | {k: True for k in ("held", "unsure") if x.get(k) is True}


def consequence(step):
    """What he has to allow about this step, or "". Its description counts as well as its control."""
    if step["do"] not in DOES:
        return "unknown"
    said, do = step["say"], "click" if step["do"] == "work" else step["do"]
    return (step["label"] and workflows.consequence(dict(step, do=do)) or workflows.consequence(dict(do="read", label=said)) or
            ("commits" if effects.wants(said) or pilot.RISK.search(said) or any(effects.ANYWHERE[k].search(said) for k in effects.ALONE) else ""))


def number(x, name, most=math.inf):
    if type(x) not in (int, float) or not math.isfinite(x) or not 0 < x <= most:
        raise Refused(f"{name} has to be a number above 0" + f" and at most {most:g}" * (most < math.inf))
    return x


# ---- the job ----------------------------------------------------------------------
class OvernightJob:
    """key: a secret of this PC, 16 bytes or more, with which checkpoints and packs are sealed. path: where the checkpoint goes, if the job is to outlive this program.
    clock and wait are there so that a night can be tried in a second."""

    def __init__(self, goal, acceptance_checks, steps, max_minutes, key, max_tokens=None, max_usd=None, trigger=None, path=None, clock=time.time, wait=None):
        self.goal, self.key, self.path, self.clock = flat(goal), sound_key(key), path and Path(path), clock
        if not self.goal:
            raise Refused("nobody said what the job is")
        if max_tokens is None and max_usd is None:
            raise Refused("it needs an end to what it may spend: max_tokens or max_usd")
        self.limits = dict(minutes=number(max_minutes, "max_minutes", MOST))
        self.limits |= {k: number(v, "max_" + k) for k, v in (("tokens", max_tokens), ("usd", max_usd)) if v is not None}
        self.used = dict(minutes=0.0, tokens=0, usd=0.0)
        self.checks = [check_of(x) for x in ([acceptance_checks] if isinstance(acceptance_checks, str) else acceptance_checks or ())]
        self.steps = [step_of(x) for x in steps]                    # what is left
        if len({s["id"] for s in self.steps}) != len(self.steps):
            raise Refused("two steps have the same id")
        if trigger is not None and not isinstance(trigger, TriggerSpec):
            raise Refused("the trigger has to be a TriggerSpec")
        self.trigger, self.done, self.declined = trigger, [], []
        self.id, self.nonce, self.when, self.tick = secrets.token_hex(8), "", clock(), clock()
        self.status, self.why, self.unmet, self.pack = "new", "", [], ""
        self.seen, self.slept, self.changed = "", False, False      # how the window looked at the last checkpoint; was there a sleep or a break since the start; did it look different after that
        self.bell, self.stopping, self.going = threading.Event(), False, threading.Lock()
        self.wait = wait or self.nap

    # ---- before it begins ----------------------------------------------------------
    def plan(self):
        """What he sees before he says yes to the start."""
        return dict(kind="start", goal=self.goal, acceptance_checks=[x.say() for x in self.checks], steps=[dict(s, asks=consequence(s)) for s in self.steps], limits=dict(self.limits), trigger=self.trigger.say() if self.trigger else "")

    def start(self, approve, look=lambda: None):
        """He sees the checks, the steps and the limits, and says yes. That is leave to begin, and for none of the steps that are asked about."""
        if self.status != "new":
            raise Refused("it has begun already")
        if not self.checks:
            raise Refused("nobody said how to see that it worked, so I do not begin")
        if not self.steps:
            raise Refused("there is nothing to do in it")
        window = look()
        if there := [x.say() for x in self.checks if x.met(lambda: window, self.clock())]:
            raise Refused(f"that is so already, and would prove nothing: {there[0]}")
        if approve(self.plan()) is not True:
            raise Refused("he did not say yes to the start")
        self.checkpoint(window, "ready")

    # ---- time and money --------------------------------------------------------------
    def over(self):
        """Which limit is reached, or ""."""
        now = self.clock()
        self.used["minutes"] += max(0.0, now - self.tick) / 60      # a clock that is put back takes nothing away
        self.tick = now
        return next((k for k in ("minutes", "tokens", "usd") if k in self.limits and self.used[k] >= self.limits[k]), "")

    def spend(self, tokens=0, usd=0.0):
        """What the last question to a model took. Said right after each one: raises Capped when there is nothing left for another."""
        if any(type(x) not in (int, float) or not math.isfinite(x) or x < 0 for x in (tokens, usd)):
            raise ValueError("what was spent is a number, and not below 0")
        self.used["tokens"] += tokens
        self.used["usd"] += usd
        if why := self.over():
            raise Capped(why)

    # ---- waiting ---------------------------------------------------------------------
    def nap(self, seconds):
        self.bell.wait(seconds)
        self.bell.clear()

    def poke(self):
        """Something may have happened: look now. For whoever hears of it from Windows, such as habits.py."""
        self.bell.set()

    def stop(self):
        self.stopping = True
        self.bell.set()

    def sleep(self, look):
        """Until the trigger is met: "", or why it was not waited for to the end. Nothing in here can ask a model."""
        while not self.stopping:
            if why := self.over():
                return why
            if self.trigger.met(look, self.clock()):
                self.trigger = None
                return ""
            self.wait(max(.001, min((self.limits["minutes"] - self.used["minutes"]) * 60, self.trigger.due(self.clock()))))
        return "stopped"

    # ---- doing it --------------------------------------------------------------------
    def requires_fresh_approval(self, step):
        """Does he have to say yes to this one right before it is done? What was said earlier is kept nowhere, so for these it is always so."""
        return bool(step.get("unsure") or consequence(step))

    def pending(self):
        return [dict(s, requires_fresh_approval=self.requires_fresh_approval(s)) for s in self.steps]

    def action(self, step):
        """The same for the same action, whatever its id is."""
        return mark(self.id, step["do"], (step["label"] or step["say"]).casefold(), str(step.get("value") or ""))

    def decline(self, step):
        self.declined.append(dict(step_id=step["id"], what=step["say"], mark=self.action(step)))
        self.steps.remove(step)

    def run(self, perform, approve, look):
        """Goes on until it is done or something stops it.
        perform(step, spend): does one step and gives the text that was read back as its proof, or "" if nothing showed it. It says spend(tokens, usd) after each question to a model.
        approve(question): True, False for no, None if nobody answered. look(): the window as it is now, or None.
        Gives report(). A paused job can be run again: what he said no to is left out then."""
        if not self.going.acquire(blocking=False):
            raise Refused("it is running already")
        try:
            if self.status not in ("ready", "paused"):
                raise Refused("it was never started" if self.status == "new" else f"it is {self.status}")
            self.slept = self.slept or self.status == "paused"
            self.tick, self.stopping, self.status, self.why, self.unmet = self.clock(), False, "running", "", []
            try:
                status, self.why = self.go(perform, approve, look)
            except BaseException:                       # something nobody expected, such as a full disk
                self.status, self.why = "paused", "failed"
                raise
            self.checkpoint(look(), status)
            return self.report()
        finally:
            self.going.release()

    def go(self, perform, approve, look):
        differs = lambda: fingerprint(look(), self.id) != self.seen
        self.changed = self.slept and differs()
        if self.trigger:
            self.checkpoint(look())
            self.slept = True
            if why := self.sleep(look):
                return "paused", why
            self.changed = differs() or self.changed
        while self.steps:
            step = self.steps[0]
            if why := "stopped" if self.stopping else self.over():
                return "paused", why
            if any(x["mark"] == self.action(step) for x in self.declined):
                self.decline(step)
                continue
            if step.get("held"):                        # a secret was taken out of it on the way here
                return "paused", "missing"
            if self.requires_fresh_approval(step):
                before = fingerprint(look(), self.id)
                yes = self.ask(step, approve)
                if yes is None:
                    return "paused", "unanswered"
                if not yes:
                    self.decline(step)
                    return "paused", "declined"
                if fingerprint(look(), self.id) != before:          # he said yes to what he saw then
                    return "paused", "changed"
                if why := "stopped" if self.stopping else self.over():
                    return "paused", why
            if why := self.do(step, perform, look):
                return "paused", why
        window = look()
        self.unmet = [x.say() for x in self.checks if not x.met(lambda: window, self.clock())]
        return ("paused", "unproven") if self.unmet else ("done", "")

    def ask(self, step, approve):
        try:
            yes = approve(dict(kind=consequence(step) or "again", step=step["id"], what=step["say"], label=step["label"], value=privacy.scrub(str(step.get("value") or "")), maybe_done=bool(step.get("unsure")), after_sleep=self.slept, changed=self.changed))
        except pilot.Unheard:
            return None
        return True if yes is True else None if yes is None else False

    def do(self, step, perform, look):
        """One step: "" if it is done and proved, else what stopped it. It is written down as begun before it begins: if the PC goes off in the middle, it counts as maybe done."""
        step["unsure"] = True
        self.checkpoint()
        try:
            shown = perform({k: v for k, v in step.items() if k != "unsure"}, self.spend)
        except Capped as e:
            return str(e)
        except (pilot.No, pc.Declined):
            self.decline(step)
            return "declined"
        except pilot.Unheard:
            return "unanswered"
        except Exception as e:                          # whatever it was, the night's work so far has to be kept
            return "failed: " + privacy.scrub(flat(e) or type(e).__name__)[:160]
        if not isinstance(shown, str) or not shown.strip():
            return "unproven"
        self.steps.remove(step)
        self.done.append(dict(step_id=step["id"], what=step["say"], proof_hash=mark(self.id, shown)))
        self.checkpoint(look())
        return ""

    def report(self):
        return dict(status=self.status, why=self.why, done=[x["step_id"] for x in self.done], left=[s["id"] for s in self.steps], declined=[x["step_id"] for x in self.declined], unmet=list(self.unmet),
                    used=dict(self.used), limits=dict(self.limits), changed=self.changed, slept=self.slept)

    def tell(self):
        """Where it stands, to be said aloud, in the words of every other run."""
        some = [(x["what"], "done") for x in self.done] + [(x["what"], "skipped") for x in self.declined] + [(s["say"], "") for s in self.steps]
        run = course.new(course.short(self.goal, 60), [x for x, _ in some])
        return course.tell(dict(run, state=[x for _, x in some], at=min(len(some) - len(self.steps), len(some) - 1), how="paused" if self.steps else "finished"))

    # ---- on the disk, and to another agent -------------------------------------------
    NOBODY = object()

    def checkpoint(self, window=NOBODY, status=None):
        """Where it stands now. Without a window: nobody looked at it for this one, and what was seen last still counts."""
        self.status, self.when = status or self.status, self.clock()
        if window is not self.NOBODY:
            self.seen = fingerprint(window, self.id)
        if self.path:
            pc.keep(self.path, sealed(self.body("checkpoint"), self.key))

    def body(self, kind):
        def without(step):
            """A step without its secrets. It cannot be done like that: nobody may type "(not kept)" into a box."""
            out, value = privacy.clean(step), str(step.get("value") or "")
            if out == step and not (value and ledger.hidden(dict(step, do="set"), dict(label=step["label"] or step["say"]), value)):
                return out
            out.pop("value", None)
            return dict(out, held=True)
        told = lambda some: [dict(x, what=privacy.clean(x["what"])) for x in some]          # the marks beside it are no words, and a run of digits in one is no card
        return dict(format=FORMAT, kind=kind, id=self.id, nonce=self.nonce, when=self.when, status=self.status, goal=privacy.clean(self.goal), acceptance_checks=privacy.clean([x.plain() for x in self.checks]),
                    completed_steps=told(self.done), remaining_steps=[dict(without(s), requires_fresh_approval=self.requires_fresh_approval(s)) for s in self.steps], declined_actions=told(self.declined),
                    state_fingerprint=self.seen, limits=self.limits, used=self.used, trigger=self.trigger and (dict(kind="predicate") if self.trigger.kind == "predicate" else privacy.clean(self.trigger.plain())))

    @classmethod
    def of(cls, body, key, trigger=None, **more):
        """The job in a body whose seal was right. It was going on before, so it wakes from a sleep. trigger: only for one that waited for a test, which no file can hold."""
        waits, limits = body["trigger"], body["limits"]
        if waits and waits["kind"] == "predicate":
            if trigger is None:
                raise Refused("it was waiting for a test that only the old program knew. Say again what it waits for")
        else:
            trigger = waits and TriggerSpec(**waits)
        job = cls(body["goal"], body["acceptance_checks"], body["remaining_steps"], limits["minutes"], key, limits.get("tokens"), limits.get("usd"), trigger, **more)
        if not -60 <= job.clock() - body["when"] < course.LONG:
            raise Refused("it stopped too long ago to go on with it")
        job.id, job.used, job.seen, job.when = body["id"], body["used"], body["state_fingerprint"], body["when"]
        job.done, job.declined, job.status, job.slept = body["completed_steps"], body["declined_actions"], "paused", True
        return job

    @classmethod
    def resume(cls, path, key, **more):
        """After a restart, from its checkpoint."""
        body = opened(Path(path).read_text("utf-8"), key, "checkpoint")
        if body["status"] not in ("ready", "running", "paused"):
            raise Refused(f"it is {body['status']}")
        return cls.of(body, key, path=path, **more)


# ---- the seal ---------------------------------------------------------------------
def sound_key(key):
    if not isinstance(key, bytes) or len(key) < 16:
        raise Refused("it needs a key of 16 bytes or more")
    return key


def written(body):
    return json.dumps(body, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)


def seal_of(body, key):
    return hmac.new(sound_key(key), written(body).encode(), hashlib.sha256).hexdigest()


def sealed(body, key):
    return written(dict(body=body, seal=seal_of(body, key)))


def opened(text, key, kind):
    """What is in it, if nobody has changed it since. A checkpoint is no pack: that one can be opened as often as he likes."""
    try:
        pack = json.loads(text)
        body = pack["body"]
        good = hmac.compare_digest(str(pack["seal"]).encode("utf-8", "replace"), seal_of(body, key).encode())
    except (ValueError, KeyError, TypeError, RecursionError):
        good = False
    if not good:
        raise Tampered("this pack was changed, or it was sealed on another PC. I leave it alone")
    if body["format"] != FORMAT or body["kind"] != kind:
        raise Refused("this is not a pack that I can go on with")
    return body


def export_handoff(job, look=lambda: None):
    """Everything another agent needs to go on, as text. From then on this job does nothing more. Asked again, it gives the same text."""
    if not job.going.acquire(blocking=False):
        raise Refused("stop it first")
    try:
        if job.pack:
            return job.pack
        if job.status not in ("ready", "paused"):
            raise Refused("it was never started" if job.status == "new" else f"it is {job.status}")
        if job.trigger and job.trigger.kind == "predicate":
            raise Refused("it waits for a test that only this program knows, so it cannot be handed on yet")
        window, was, job.nonce = look(), job.status, secrets.token_hex(8)
        try:
            job.checkpoint(window, "handed on")         # written first: this one must not wake up again beside the other
        except Exception:
            job.status = was
            raise
        job.pack = sealed(job.body("handoff"), job.key)
        return job.pack
    finally:
        job.going.release()


def resume_handoff(text, key, claims, **more):
    """The job, for whoever goes on with it: run() does what is left and nothing else. claims: a folder that all agents on this PC share. A pack is taken there once, so that two never do the same.
    more: path, clock and wait, as for OvernightJob."""
    body = opened(text, key, "handoff")
    job = OvernightJob.of(body, key, **more)
    Path(claims).mkdir(parents=True, exist_ok=True)
    try:
        (Path(claims) / f"{body['nonce']}.taken").open("x").close()
    except FileExistsError:
        raise Refused("somebody goes on with this one already") from None
    job.checkpoint()
    return job
