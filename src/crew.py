"""A swarm on Windows: several workers at once, each with a colour he can say, a session of its own with the driver, a window of its own and a pointer with its name.

    swarm = Swarm(SwarmConfig.read(), look=crewlook.Look(push, private=desktop.private), verify=read_back)
    swarm.run([TaskNode("a", "flights", hwnd=..., run_fn=...), ..., TaskNode("all", "the plan", depends_on=("a", "b"), run_fn=...)])
    swarm.command("stop coral")      only Coral stops; "stop" stops all of them

The lead (SwarmLead) runs the parts that are ready at the same time, as many as there are workers, and a part that needs others only after all of them are done.
A part is done only when its read-back says so: without one, or when it says no, the part failed. Whatever a worker does goes through Context.act(): it has
to be in its own window, hold the lease of what it touches (leases.py), and anything that matters (effects.effect() knows the words, or the worker says so) waits
for his yes in the ApprovalQueue, asked under the worker's own name. A yes for Blue is never one for Coral, and no answer is a no. After a stop nothing more is done.
"""
import itertools
import json
import math
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

import crewlook
import effects
import leases
import tongue

COLOURS = tuple(crewlook.TONES)             # blue, coral, green, violet, amber, teal: one per worker
MOST = len(COLOURS)                         # never more workers than colours, so that each can be named
ASKING = 60.0                               # seconds a question waits for his answer. Silence is a no
LEASE_WAIT = 30.0                           # seconds a part waits for its window and the rest of its things, at most its whole time
LOOK = .05                                  # the lead looks this often at what is running, for its time
NUMBERS = dict(one=1, two=2, three=3, four=4, five=5, six=6, first=1, second=2, third=3, fourth=4, fifth=5, sixth=6)


class Stopped(RuntimeError):
    """He stopped this worker, or all of them. Nothing more is done for it."""


class Declined(RuntimeError):
    """It needed his yes and did not get it, so it was not done."""


class OutOfBounds(RuntimeError):
    """A worker reached for a window that is not its own."""


class CycleError(ValueError):
    """The parts wait for each other in a circle, so none of them could ever start."""


# ---- [swarm] in setup.toml, or "swarm" in settings.json --------------------------------------
@dataclass(frozen=True)
class SwarmConfig:
    default_workers: int = 4
    max_workers: int = MOST
    worker_timeout_s: float = 120.0
    cursor_labels: bool = True
    verify_readback: bool = True

    def __post_init__(self):
        for name in ("default_workers", "max_workers"):
            if type(getattr(self, name)) is not int:
                raise ValueError(f"{name} in [swarm] should be a whole number")
        for name in ("cursor_labels", "verify_readback"):
            if type(getattr(self, name)) is not bool:
                raise ValueError(f"{name} in [swarm] should be true or false")
        t = self.worker_timeout_s
        if type(t) not in (int, float) or not math.isfinite(t) or t <= 0:
            raise ValueError("worker_timeout_s in [swarm] should be a number of seconds above 0")
        most = min(max(self.max_workers, 1), MOST)
        object.__setattr__(self, "max_workers", most)
        object.__setattr__(self, "default_workers", min(max(self.default_workers, 1), most))
        object.__setattr__(self, "worker_timeout_s", float(t))

    @classmethod
    def from_table(cls, table):
        table = dict(table or {})
        unknown = set(table) - set(cls.__dataclass_fields__)
        if unknown:
            raise ValueError(f"[swarm] has no setting called {', '.join(sorted(unknown))}")
        return cls(default_workers=table.get("default_workers", 4), max_workers=table.get("max_workers", MOST), worker_timeout_s=table.get("worker_timeout_s", 120.0),
                   cursor_labels=table.get("cursor_labels", True), verify_readback=table.get("verify_readback", True))

    @classmethod
    def read(cls, path=None):
        """From settings.json (its "swarm") or from setup.toml (its [swarm], checked by parts.read like every other part). Without a file: as above."""
        import parts
        path = Path(path or parts.FILE)
        if path.suffix.lower() == ".json":
            try:
                said = json.loads(path.read_text("utf-8-sig"))
            except FileNotFoundError:
                said = {}
            return cls.from_table(said.get("swarm") or {})
        return cls.from_table(parts.read(path)["swarm"])


# ---- his yes, asked per worker ----------------------------------------------------------------
class Request:
    """One question, from one worker, about one action. Its payload is a copy: what he was shown is what he answers."""

    def __init__(self, id, worker, title, action, payload, kind):
        self.id, self.worker_id, self.worker_name = id, worker.id, worker.name
        self.tag = f"[Worker: {crewlook.named(worker.name)} \u2014 {title or worker.title or 'its window'}]"
        self.action, self.kind = str(action), kind
        self.payload = frozen(payload)
        self.answer, self.why, self.done = None, "", threading.Event()

    def text(self):
        what = effects.DOES.get(self.kind, "")
        return f"{self.tag} {self.action}" + (f" ({what})" if what else "") + (f": {json.dumps(self.payload, ensure_ascii=False, sort_keys=True)}" if self.payload is not None else "")


def frozen(payload):
    """A copy that the asker cannot change any more. Anything that is not plain data stands there as its words."""
    return None if payload is None else json.loads(json.dumps(payload, default=str, sort_keys=True))


class ApprovalQueue:
    """Every question of every worker. Each is answered on its own, by its number. on_ask(request) shows it to him; if that fails, he never saw it, and it is a no."""

    def __init__(self, timeout=ASKING, on_ask=None):
        self.timeout, self.on_ask = timeout, on_ask
        self.lock, self.waiting, self.numbers = threading.Lock(), {}, itertools.count(1)

    def ask(self, worker, title, action, payload=None, kind=None, timeout=None):
        """True only for his yes to exactly this question. A no, silence until timeout, a stop: False."""
        with self.lock:
            r = Request(next(self.numbers), worker, title, action, payload, kind)
            self.waiting[r.id] = r
        try:
            if self.on_ask:
                self.on_ask(r)
            r.done.wait(self.timeout if timeout is None else timeout)
        except Exception as e:                  # the question did not reach him
            self.settle(r, False, f"the question could not be shown: {e}")
        self.settle(r, False, "no answer in time")
        return r.answer is True

    def settle(self, r, yes, why):
        with self.lock:
            self.waiting.pop(r.id, None)
            if r.answer is None:
                r.answer, r.why = yes is True, why
                r.done.set()
                return True
            return False

    def answer(self, id, yes, worker=None):
        """His answer to the question with this number. worker: who he thinks asked; when that is another one, nothing is answered."""
        with self.lock:
            r = self.waiting.get(id)
            if not r or worker is not None and worker not in (r.worker_id, r.worker_name):
                return False
        return self.settle(r, yes is True, "he said yes" if yes is True else "he said no")

    def approve(self, id, worker=None):
        return self.answer(id, True, worker)

    def deny(self, id, worker=None):
        return self.answer(id, False, worker)

    def pending(self, worker=None):
        with self.lock:
            return [r for r in self.waiting.values() if worker is None or worker in (r.worker_id, r.worker_name)]

    def cancel(self, worker=None, why="stopped"):
        """No to every open question of this worker, or of all of them."""
        for r in self.pending(worker):
            self.settle(r, False, why)


# ---- one worker -------------------------------------------------------------------------------
def default_hands(session):
    import hands
    return hands.Hands(session=session)


class Worker:
    """One pair of hands: a colour, its own session with the driver, its own brain, and one window at a time."""

    def __init__(self, swarm, index, colour):
        self.swarm, self.index, self.id, self.name = swarm, index, f"w{index}", colour
        self.session = f"terppilot-swarm-{self.id}"
        self.halt, self.going, self.acting = threading.Event(), threading.Event(), threading.RLock()
        self.going.set()
        self.state, self.title, self.hwnd, self.step, self.n, self.of, self.says, self.why = "waiting", "", 0, "", 0, 0, "", ""
        self.node, self.actions, self.used, self._hands = None, 0, False, None
        self.brain = swarm.brains(self) if swarm.brains else None

    @property
    def hands(self):
        """Its own session with the driver, started when it is first needed. Never TerpPilot's own one."""
        with self.acting:
            if self.halt.is_set():
                raise Stopped(f"{self.named()} was stopped")
            if self._hands is None:
                self._hands = self.swarm.hands_factory(self.session)
            return self._hands

    def named(self):
        return crewlook.named(self.name)

    def row(self):
        return dict(id=self.id, name=self.name, title=self.title, state=self.state, step=self.step, n=self.n, of=self.of, says=self.says, hwnd=self.hwnd)

    def set(self, **change):
        for k, v in change.items():
            setattr(self, k, v)
        self.swarm.show()

    def stop(self, why="stopped", state="stopped", wait=True):
        """Nothing more is done for it: what it asked is a no, what it held is free, its pointer goes. An effect that already began is waited for, unless wait is False."""
        self.halt.set()
        self.going.set()                        # a paused one wakes up, to see that it is stopped
        self.swarm.queue.cancel(self.id, why)
        self.swarm.table.release_all(self.id)
        if wait and self.acting.acquire(timeout=10):
            self.acting.release()
        self.state, self.why = state, why
        if self.swarm.look:
            self.swarm.look.stop(self.id)
        self.close()

    def close(self):
        h, self._hands = self._hands, None
        if h is not None and hasattr(h, "close"):
            h.close()


class Context:
    """What a part gets to work with: its worker, its window, what the parts before it found, and the one way to do something."""

    def __init__(self, worker, node, inputs):
        self.worker, self.node, self.inputs = worker, node, inputs
        self.swarm, self.hwnd, self.title = worker.swarm, node.hwnd, node.title
        self.brain, self.session = worker.brain, worker.session

    @property
    def hands(self):
        return self.worker.hands

    def check(self):
        """Waits while he paused this worker. Raises Stopped once it is stopped."""
        w = self.worker
        while True:
            if w.halt.is_set() or self.swarm.halted.is_set():
                raise Stopped(f"{w.named()} was stopped")
            if w.going.wait(.1):
                if w.halt.is_set() or self.swarm.halted.is_set():
                    raise Stopped(f"{w.named()} was stopped")
                return

    def step(self, says, n=None, of=None):
        self.check()
        w = self.worker
        w.set(step=str(says), says=str(says), n=w.n if n is None else n, of=w.of if of is None else of)

    def point(self, x, y, down=False):
        """Its pointer goes there, with its name, in its own window."""
        self.check()
        look = self.swarm.look
        if look and self.swarm.config.cursor_labels:
            look.point(self.worker.id, x, y, down=down, hwnd=self.hwnd or None)

    def act(self, label, do, *, payload=None, needs_approval=False, hwnd=None, resources=()):
        """Does do(), the one effect that label names, in its own window. What it returns comes back.
        needs_approval: it needs his yes even where the words do not say so. It never takes away a yes that the words ask for."""
        w, swarm = self.worker, self.swarm
        if hwnd is not None and int(hwnd) != self.hwnd:
            raise OutOfBounds(f"{w.named()} works in window {self.hwnd}, not in {hwnd}: nothing was done")
        things = ([leases.window(self.hwnd)] if self.hwnd else []) + list(resources)
        kind = effects.effect(label)
        self.check()
        swarm.table.check(w.id, things)
        if needs_approval or kind:
            shown = frozen(payload)
            w.set(state="asks", says=str(label))
            yes = swarm.queue.ask(w, self.title, label, payload, kind)
            if w.halt.is_set() or swarm.halted.is_set():
                raise Stopped(f"{w.named()} was stopped")
            w.set(state="working")
            if not yes:
                raise Declined(f"{w.named()}: {label} needed your yes, so it was not done")
            if frozen(payload) != shown:
                raise Declined(f"{w.named()}: {label} changed after the question, so it was not done")
        while True:
            self.check()
            with w.acting:
                if w.halt.is_set() or swarm.halted.is_set():
                    raise Stopped(f"{w.named()} was stopped")
                if not w.going.is_set():
                    continue                    # paused meanwhile: wait outside, then look again
                with swarm.table.using(w.id, things):
                    w.actions += 1
                    swarm.did.append((w.id, str(label), time.monotonic()))
                    return do()


# ---- the swarm --------------------------------------------------------------------------------
class Swarm:
    """hands_factory(session) gives a worker its session with the driver; brains(worker) its own planner; verify(context, output) reads a part back: True, or (True, what it saw)."""

    def __init__(self, config=None, *, workers=None, look=None, table=None, queue=None, hands_factory=default_hands, brains=None, verify=None, on_ask=None):
        self.config = config or SwarmConfig()
        self.look, self.hands_factory, self.brains, self.verify = look, hands_factory, brains, verify
        self.table = table or leases.LeaseTable()
        self.queue = queue or ApprovalQueue(on_ask=on_ask)
        self.lock, self.halted, self.began, self.did = threading.RLock(), threading.Event(), time.monotonic(), []
        count = min(max(int(workers or self.config.default_workers), 1), self.config.max_workers)
        self.workers = [Worker(self, i + 1, colour) for i, colour in enumerate(COLOURS[:count])]

    def find(self, ref):
        """A worker by its number, its id or its colour, in English or in his language."""
        if isinstance(ref, int) and not isinstance(ref, bool):
            return self.workers[ref - 1] if 1 <= ref <= len(self.workers) else None
        said = " ".join(str(ref or "").casefold().split())
        said = re.sub(r"^(?:worker|number|no\.?)\s+", "", said)
        if said.isdigit() or said in NUMBERS:
            return self.find(int(said) if said.isdigit() else NUMBERS[said])
        return next((w for w in self.workers if said in (w.id, w.name, w.named().casefold())), None)

    def show(self):
        if self.look:
            with self.lock:
                rows = [w.row() for w in self.workers if w.used]
            self.look.rows(rows, took=1000 * (time.monotonic() - self.began), touched=self.table.touched_user)

    def stop(self):
        """Everything stops now. When this returns, no worker does anything any more."""
        self.halted.set()
        self.queue.cancel(None, "stopped")
        for w in self.workers:
            w.stop()
        if self.look:
            self.look.stop()
        return len(self.workers)

    def stop_worker(self, ref, why="stopped"):
        """Only this one stops; the others go on. The worker, or None when there is none by that name."""
        w = self.find(ref)
        if w:
            w.stop(why)
            self.show()
        return w

    def pause_worker(self, ref):
        """It waits before its next step until it is resumed or stopped. An effect that already began is waited for."""
        w = self.find(ref)
        if w and not w.halt.is_set():
            w.going.clear()
            if w.acting.acquire(timeout=10):
                w.acting.release()
            w.set(state="waiting", says="paused")
        return w

    def resume_worker(self, ref):
        w = self.find(ref)
        if w and not w.halt.is_set() and not w.going.is_set():
            w.set(state="working", says="")
            w.going.set()
        return w

    def command(self, text):
        """What he said to the swarm, done. What to tell him, or None when it was not meant for the swarm."""
        said = parse_worker_command(text)
        if not said:
            return None
        verb, who = said
        if who == "all":
            if verb == "stop":
                self.stop()
                return tongue.bar("All of them stopped.")
            if verb == "status":
                return crewlook.all_of([w.row() for w in self.workers if w.used])
            done = [x for x in (getattr(self, f"{verb}_worker")(w.id) for w in self.workers) if x]
            return f"{len(done)} {PAST[verb]}."
        w = self.find(who)
        if not w:
            return tongue.bar("There is no {}.").format(who)
        if verb == "status":
            return crewlook.one(w.row())
        getattr(self, f"{verb}_worker")(w.id)
        return f"{w.named()} {PAST[verb]}."

    def run(self, nodes):
        return SwarmLead(self, nodes).run()


ALL = r"all(?: of (?:them|you))?|everyone|everybody|everything|(?:the )?(?:whole )?swarm|(?:all )?(?:the )?workers"
WHO = rf"{ALL}|(?:worker|number) \w+|\w+(?: worker)?"
COMMAND = re.compile(rf"(?:(?:please|hey|ok|okay)\W+)?(?P<verb>stop|halt|cancel|pause|hold|resume|unpause|continue|status(?: of)?|how is|how's|what is|what's)"
                     rf"(?:\s+(?:the\s+)?(?P<who>{WHO}))?(?:\s+doing)?(?:\W+please)?\W*", re.I)
VERBS = {"stop": "stop", "halt": "stop", "cancel": "stop", "pause": "pause", "hold": "pause", "resume": "resume", "unpause": "resume", "continue": "resume"}
PAST = dict(stop="stopped", pause="paused", resume="resumed")


def parse_worker_command(text):
    """("stop" | "pause" | "resume" | "status", "all" | a colour | a number), or None when it is not about the swarm's workers.
    "stop" and "status" alone mean all of them. "pause" or "continue" alone may be about a song or a film, so those need a name."""
    said = " ".join(str(text or "").split())
    m = COMMAND.fullmatch(said)
    if not m:
        return None
    word = m["verb"].casefold()
    verb = "status" if word.startswith(("status", "how", "what")) else VERBS[word]
    who = (m["who"] or "").casefold()
    if not who:
        return (verb, "all") if verb == "stop" or word == "status" else None
    if re.fullmatch(ALL, who):
        return verb, "all"
    who = who if who.startswith("worker ") else re.sub(r" worker$", "", who)
    if who.startswith(("worker ", "number ")):
        n = who.split()[1]
        n = int(n) if n.isdigit() else NUMBERS.get(n)
        return (verb, n) if n and 1 <= n <= MOST else None
    colours = {c: c for c in COLOURS} | {crewlook.named(c).casefold(): c for c in COLOURS}
    if who in colours:
        return verb, colours[who]
    return None


# ---- the lead ---------------------------------------------------------------------------------
@dataclass
class TaskNode:
    """One part of the job. run_fn(context) does it and gives what it found; verify(context, output), or the swarm's, reads it back."""
    id: str
    title: str
    goal: str = ""
    hwnd: int = 0
    depends_on: tuple = ()
    resources: tuple = ()
    run_fn: Callable = None
    verify: Callable = None


@dataclass
class NodeRun:
    id: str
    state: str = "pending"                  # pending, running, then done, failed, stopped or skipped
    output: Any = None
    why: str = ""
    worker: str = ""
    readback: Any = None


@dataclass
class LeadResult:
    runs: dict = field(default_factory=dict)
    took: float = 0.0
    touched: int = 0
    text: str = ""

    def states(self):
        return {k: r.state for k, r in self.runs.items()}


class SwarmLead:
    def __init__(self, swarm, nodes):
        self.swarm, self.nodes = swarm, {}
        for n in nodes:
            if not isinstance(n.id, str) or not n.id or n.id in self.nodes:
                raise ValueError(f"every part needs a name of its own, and {n.id!r} is not one")
            if not callable(n.run_fn):
                raise ValueError(f"the part {n.id} has nothing that does it")
            self.nodes[n.id] = n
        for n in self.nodes.values():
            n.depends_on = tuple(n.depends_on)
            wrong = [d for d in n.depends_on if d not in self.nodes or d == n.id]
            if wrong:
                raise ValueError(f"the part {n.id} waits for {', '.join(map(str, wrong))}, and there is no such other part")
        self.order = order(self.nodes)
        self.cond = threading.Condition()
        self.runs = {k: NodeRun(k) for k in self.order}
        self.running = {}                       # node: (worker, deadline, token)

    def run(self):
        swarm, cfg, began = self.swarm, self.swarm.config, time.monotonic()
        with self.cond:
            while True:
                self.settle()
                now = time.monotonic()
                for id, (w, deadline, _) in list(self.running.items()):
                    if now >= deadline:
                        self.timed_out(id, w)
                waiting = [k for k in self.order if self.runs[k].state == "pending"]
                if swarm.halted.is_set():             # every worker is halted and its last effect is over: what still runs can do nothing more
                    for k in [*waiting, *self.running]:
                        self.end(k, "stopped", "everything was stopped")
                    waiting = []
                    self.running.clear()
                ready = [k for k in waiting if all(self.runs[d].state == "done" for d in self.nodes[k].depends_on)]
                free = [w for w in swarm.workers if w.node is None and not w.halt.is_set()]
                if waiting and not self.running and not any(not w.halt.is_set() for w in swarm.workers):
                    for k in waiting:
                        self.end(k, "stopped", "no worker is left to do it")
                    waiting = []
                for k, w in zip(ready, free):
                    self.start(k, w, cfg)
                if not self.running and not waiting:
                    break
                self.cond.wait(LOOK)
        for w in swarm.workers:
            w.close()
        result = LeadResult(self.runs, 1000 * (time.monotonic() - began), swarm.table.touched_user)
        done = sum(r.state == "done" for r in self.runs.values())
        result.text = f"{done} of {len(self.runs)} parts done and read back."
        if swarm.look:
            swarm.look.over(result.took, result.touched, result.text, dict(title="parts", columns=["part", "worker", "state", "why"],
                                                                        rows=[[k, r.worker, r.state, r.why] for k, r in self.runs.items()]))
        return result

    def settle(self):
        """A part whose earlier part did not get done is not started at all."""
        for k in self.order:
            r = self.runs[k]
            if r.state == "pending":
                bad = next((d for d in self.nodes[k].depends_on if self.runs[d].state in ("failed", "stopped", "skipped")), None)
                if bad:
                    self.end(k, "skipped", f"{bad} was not done")

    def end(self, k, state, why):
        r = self.runs[k]
        r.state, r.why = state, why

    def start(self, k, w, cfg):
        node, r = self.nodes[k], self.runs[k]
        r.state, r.worker, w.node, w.used = "running", w.id, k, True
        token = object()
        self.running[k] = w, time.monotonic() + cfg.worker_timeout_s, token
        w.set(state="working", title=node.title, hwnd=node.hwnd, step="", says=node.goal, n=0, of=0, why="")
        inputs = {d: self.runs[d].output for d in node.depends_on}
        threading.Thread(target=self.go, args=(node, w, inputs, token, cfg), daemon=True, name=f"swarm-{w.name}").start()

    def go(self, node, w, inputs, token, cfg):
        swarm, state, out, why, readback = self.swarm, "failed", None, "", None
        things = ([leases.window(node.hwnd)] if node.hwnd else []) + list(node.resources)
        try:
            swarm.table.take(w.id, things, timeout=min(LEASE_WAIT, cfg.worker_timeout_s))
            try:
                ctx = Context(w, node, inputs)
                ctx.check()
                out = node.run_fn(ctx)
                ctx.check()
                if not cfg.verify_readback:
                    state = "done"
                elif not (node.verify or swarm.verify):
                    why = "nothing read it back, so it does not count as done"
                else:
                    w.set(state="checking")
                    readback = (node.verify or swarm.verify)(ctx, out)
                    ok = readback[0] if isinstance(readback, tuple) and readback else readback
                    state, why = ("done", "") if ok is True else ("failed", "the read-back did not find it done")
            finally:
                swarm.table.release(w.id, things)
        except Exception as e:
            state = "stopped" if w.halt.is_set() or swarm.halted.is_set() else "failed"
            why = str(e) or type(e).__name__
        self.finish(node.id, w, token, state, out, why, readback)

    def finish(self, k, w, token, state, out, why, readback):
        with self.cond:
            if (self.running.get(k) or (None, 0, None))[2] is not token:
                return                          # its time was over before: it stays failed, whatever it says now
            del self.running[k]
            r = self.runs[k]
            r.state, r.output, r.why, r.readback = state, out if state == "done" else None, why, readback
            w.node = None
            if not w.halt.is_set():
                w.set(state=state, why=why)
            else:
                self.swarm.show()
            self.cond.notify_all()

    def timed_out(self, k, w):
        del self.running[k]
        why = f"it took longer than {self.swarm.config.worker_timeout_s:g} s"
        self.end(k, "failed", why)
        w.node = None
        w.stop(why, state="failed", wait=False)
        self.swarm.show()


def order(nodes):
    """The parts so that each comes after those it waits for. CycleError when some of them wait for each other."""
    left = {k: set(n.depends_on) for k, n in nodes.items()}
    out = []
    while left:
        ready = [k for k, deps in left.items() if not deps]
        if not ready:
            raise CycleError(f"these parts wait for each other, so none could start: {', '.join(sorted(left))}")
        for k in ready:
            del left[k]
            out.append(k)
        for deps in left.values():
            deps.difference_update(ready)
    return out
