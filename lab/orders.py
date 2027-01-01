"""Every order in which things can happen, one after the other: a clock and a scheduler of our own under the real program.

A bug of timing hides from a test that waits and hopes. Here nothing is left to chance. While a story is told, only one thread runs at a time, and each lock, each wait and, if wanted, each line of
the files under test is a place where another one can get its turn. The clock is made up as well: when everybody waits, it jumps to the next moment that somebody waits for, so a question that stays
open for forty seconds costs nothing.

    world = Story(program, events)      program(): builds everything and starts it. events: [(name, function)], what comes from outside: his stop, his yes, a line that drops
    search(...)                         tells the story again and again, each time with the events at other places, first one, then two, and stops at the shortest one that breaks a rule

The same plan always gives the same run, so whatever is found can be told again: replay(...). lab/orders_test.py has the stories and the rules.

install() has to run before the program is imported: whoever made a lock before that has a real one.
"""
import _thread, collections, queue, sys, threading, time, traceback

real = {k: getattr(time, k) for k in ("time", "monotonic", "perf_counter", "time_ns", "monotonic_ns", "perf_counter_ns", "sleep")}
Real = {k: getattr(threading, k) for k in ("Lock", "RLock", "Condition", "Event")}
start, join, alive = threading.Thread.start, threading.Thread.join, threading.Thread.is_alive
always = []                     # threads that are there before any story begins
now = None                      # the story that is being told
BASE, WALL = 5000.0, 1798700000.0


class Over(BaseException):
    """The story is over, and whoever still waits goes home."""


class Task:
    """A thread of the story."""
    def __init__(self, story, name, run, outside=False):
        self.story, self.name, self.run, self.outside = story, name, run, outside
        self.turn = Real["Lock"](); self.turn.acquire()
        self.until = self.end = None            # what it waits for, and when it stops waiting
        self.over, self.error, self.at = False, None, ""

    def ready(self): return not self.over and (self.until is None or self.until() or self.end is not None and self.story.t >= self.end)

    def boot(self):
        self.turn.acquire()
        try:
            if self.story.lines: sys.settrace(self.story.trace)
            self.story.dead or self.run()
        except (Over, SystemExit): pass
        except BaseException as e: self.error = e; self.story.died.append((self.name, e, traceback.format_exc()))
        finally:
            sys.settrace(None); self.over = True; self.story.leave(self)


def me(): return now and now.tasks.get(_thread.get_ident())


# ---- what the program finds in place of threading's own -----------------------------------------------------
def wait(until, seconds=None):
    """This thread waits. Gives whether what it waited for has come. Outside of a story nobody else is there who could bring it."""
    if until():
        me() and now.point("there"); return True           # it may lose its turn here too: whoever cannot do with that looks once more
    if not (t := me()):
        if seconds is None: raise RuntimeError("this would wait for ever")
        return False
    return now.park(t, until, seconds)


class Lock:
    owner = None
    def acquire(self, blocking=True, timeout=-1):
        t = me(); t and now.point("lock")
        while self.owner is not None:
            if not blocking or not wait(lambda: self.owner is None, None if timeout is None or timeout < 0 else timeout): return False
        self.owner = t or "nobody"; return True
    def release(self):
        if self.owner is None:
            if now and now.dead: return
            raise RuntimeError("release unlocked lock")
        self.owner = None; me() and now.point("unlock")
    def locked(self): return self.owner is not None
    __enter__ = acquire
    def __exit__(self, *_): self.release()
    _at_fork_reinit = lambda self: None


class RLock:
    owner, n = None, 0
    def acquire(self, blocking=True, timeout=-1):
        t = me() or "nobody"
        if self.owner is t: self.n += 1; return True
        t != "nobody" and now.point("lock")
        while self.owner is not None:
            if not blocking or not wait(lambda: self.owner is None, None if timeout is None or timeout < 0 else timeout): return False
        self.owner, self.n = t, 1; return True
    def release(self):
        if self.owner is not (me() or "nobody"):
            if now and now.dead: return
            raise RuntimeError("cannot release un-acquired lock")
        self.n -= 1
        if not self.n: self.owner = None; me() and now.point("unlock")
    __enter__ = acquire
    def __exit__(self, *_): self.release()
    def _is_owned(self): return self.owner is (me() or "nobody")
    def _release_save(self): n, self.n = self.n, 1; self.release(); return n
    def _acquire_restore(self, n): self.acquire(); self.n = n


class Condition:
    def __init__(self, lock=None):
        self.lock, self.waiting = lock or RLock(), []
        self.acquire, self.release = self.lock.acquire, self.lock.release
    def __enter__(self): return self.lock.__enter__()
    def __exit__(self, *a): return self.lock.__exit__(*a)
    def wait(self, timeout=None):
        mine = [False]; self.waiting.append(mine)
        n = self.lock._release_save() if hasattr(self.lock, "_release_save") else self.lock.release()
        try: return wait(lambda: mine[0], timeout)
        finally:
            if mine in self.waiting: self.waiting.remove(mine)
            self.lock._acquire_restore(n) if hasattr(self.lock, "_acquire_restore") else self.lock.acquire()
    def wait_for(self, test, timeout=None):
        end = None if timeout is None else time.monotonic() + timeout
        while not (r := test()):
            left = None if end is None else end - time.monotonic()
            if left is not None and left <= 0: break
            self.wait(left)
        return r
    def notify(self, n=1):
        for x in self.waiting[:n]: x[0] = True; self.waiting.remove(x)
    def notify_all(self): self.notify(len(self.waiting))
    notifyAll = notify_all


class Event:
    on = False
    def is_set(self): return self.on
    isSet = is_set
    def set(self): self.on = True; me() and now.point("set")
    def clear(self): self.on = False
    def wait(self, timeout=None): return wait(lambda: self.on, timeout)
    _at_fork_reinit = clear


class SimpleQueue:
    def __init__(self): self.all = collections.deque()
    def put(self, x, block=True, timeout=None): self.all.append(x); me() and now.point("put")
    put_nowait = put
    def get(self, block=True, timeout=None):
        while not self.all:
            if not (block and wait(lambda: self.all, timeout)): raise queue.Empty
        return self.all.popleft()
    def get_nowait(self): return self.get(False)
    def empty(self): return not self.all
    def qsize(self): return len(self.all)


def begin(thread):
    """Thread.start: within a story it only gets in line. What the program starts while it is imported runs in every story, from its beginning."""
    if not me():
        thread._started.set(); always.append((thread.name, vars(thread).get("_target") or thread.run, vars(thread).get("_args") or (), vars(thread).get("_kwargs") or {})); return
    if thread._started.is_set(): raise RuntimeError("threads can only be started once")
    def run():
        ident = _thread.get_ident(); thread._ident = ident; threading._active[ident] = thread
        try: thread.run()
        finally: threading._active.pop(ident, None)
    thread._started.set(); thread._task = now.add(thread.name, run)
    now.point("start")


def joined(thread, timeout=None):
    if not (t := vars(thread).get("_task")): return join(thread, timeout)
    wait(lambda: t.over, timeout)


def lives(thread): return not t.over if (t := vars(thread).get("_task")) else alive(thread)


def clock(name, scale, base):
    def read():
        if not me(): return real[name]()
        now.t += 1e-7; return scale(base + now.t)
    return read


def install():
    """From here on whoever asks for a lock, a thread or the time gets ours. Outside of a story they work as long as nobody has to wait."""
    threading.Lock, threading.RLock, threading.Condition, threading.Event, queue.SimpleQueue = Lock, RLock, Condition, Event, SimpleQueue
    threading.Thread.start, threading.Thread.join, threading.Thread.is_alive = begin, joined, lives
    same, whole = float, lambda x: int(x * 1e9)
    for name, scale, base in (("time", same, WALL), ("monotonic", same, BASE), ("perf_counter", same, BASE), ("time_ns", whole, WALL), ("monotonic_ns", whole, BASE), ("perf_counter_ns", whole, BASE)):
        setattr(time, name, clock(name, scale, base))
    time.sleep = lambda s: wait(lambda: False, s) if me() else real["sleep"](s)
    queue.time = time.monotonic


class Story:
    """One run. plan: {step: what happens there}: the number of an event, or "next": whoever has the turn loses it."""
    def __init__(self, program, events, plan={}, lines=(), limit=60000, hours=.5):
        self.program, self.events, self.plan, self.lines, self.limit, self.hours = program, events, dict(plan), lines, limit, hours
        self.tasks, self.line, self.t, self.step, self.dead, self.died, self.places, self.stuck = {}, [], 0.0, 0, False, [], [], ""
        self.done, self.here, self.all, self.came = Real["Lock"](), None, [], []          # came: which event at which step and moment
        self.done.acquire()

    # -- the threads
    def add(self, name, run, outside=False):
        t = Task(self, name, run, outside); self.all.append(t); self.line.append(t)
        ready = Real["Lock"](); ready.acquire()
        def boot(): self.tasks[_thread.get_ident()] = t; ready.release(); t.boot()
        _thread.start_new_thread(boot, ()); ready.acquire(); return t

    def give(self, t):
        self.here = t; t.until = t.end = None; t.turn.release()

    def hand_on(self, mine=None):
        """The turn goes to the next one who can use it. Nobody can: the clock jumps, and when nobody waits for a moment either, the story is over."""
        while True:
            t = next((t for t in self.line if t.ready()), None)
            if t:
                self.line.remove(t); self.line.append(t)
                if t is mine: t.until = t.end = None; self.here = t; return
                self.give(t); break
            if (e := self.due("quiet")) is not None: self.come(e); continue
            ends = [t.end for t in self.line if t.end is not None]
            if not ends or min(ends) > 3600 * self.hours:
                self.dead = True
                if mine: raise Over
                return self.wake()
            self.t = max(self.t, min(ends))
        if mine: self.sleep(mine)

    def sleep(self, t):
        t.turn.acquire()
        if self.dead: raise Over
    def leave(self, t):
        t in self.line and self.line.remove(t); self.tasks.pop(_thread.get_ident(), None)
        if self.dead: self.wake()
        else: self.hand_on()

    def wake(self):
        """At the end one after the other gets up, sees that it is over, and goes."""
        t = next((t for t in self.line if not t.over), None)
        if t: self.line.remove(t); t.turn.release()
        else: self.done.release()

    # -- the places
    def due(self, what):
        """Another step. What does the plan have for it?"""
        if not self.open: return None
        self.step += 1
        if self.watch is not None: self.places.append((self.step, self.here.name if self.here else "", what))
        x = self.plan.get(self.step); return x if type(x) is int else None
    watch = None
    open = False            # the program is still being built, and nothing can come in between

    def come(self, e):
        name, f = self.events[e]; self.came.append((self.step, round(self.t, 3), name)); t = self.add("he: " + name, f, True); self.line.remove(t); self.line.insert(0, t); return t

    def point(self, what):
        t = self.tasks.get(_thread.get_ident())
        if self.dead: raise Over
        if self.step > self.limit: self.dead, self.stuck = True, "it goes on for ever"; raise Over
        e = self.due(what)
        if e is None and self.plan.get(self.step) != "next": return
        if e is not None: self.come(e)
        else:
            self.line.remove(t); self.line.append(t)
        x = next((x for x in self.line if x is not t and x.ready()), None)
        if x is None: return
        self.line.remove(x); self.line.append(x) if e is None else self.line.insert(0, x)
        self.give(x); self.sleep(t)

    def park(self, t, until, seconds):
        if self.dead: raise Over
        t.until, t.end = until, None if seconds is None else self.t + max(0, seconds)
        self.hand_on(t); return bool(until())

    def trace(self, frame, event, arg):
        if frame.f_code.co_filename.rpartition("/")[2].rpartition("\\")[2] not in self.lines: return None
        def line(frame, event, arg):
            if event == "line": self.point((frame.f_code.co_filename.rpartition("/")[2], frame.f_lineno, frame.f_code.co_name))
            return line
        return line

    def tell(self, watch=False):
        global now
        self.watch = watch or None; now = self
        try:
            for name, f, a, k in always: self.add(name, lambda f=f, a=a, k=k: f(*a, **k))
            t = self.add("program", lambda: self.program(self)); self.line.remove(t); self.line.append(t); self.give(t); self.done.acquire()
        finally: now = None
        return self


# ---- the search ------------------------------------------------------------------------------------------------
def replay(program, events, plan, **how): return Story(program, events, plan, **how).tell(True)


def after(story, plan): last = max(plan, default=0); return range(last + 1, story.step + 1)


def search(program, events, rules, most=2, every=1, only=None, seconds=60, part=(0, 1), first=True, turns=False, **how):
    """Tells the story with ever more things happening in it, each at every place: first one, then two. events: each comes once at most. turns: also takes the turn from whoever has it.
    rules(story) gives what is wrong, as {rule: what}. Gives {rule: (plan, what)}, the shortest plan for each, and how many stories were told. part: (which, of how many), for several programs side by side."""
    found, told, end, todo = {}, 0, real["time"]() + seconds, collections.deque([{}])
    choices = list(range(len(events))) + ["next"] * turns
    while todo and real["time"]() < end:
        plan = todo.popleft(); story = Story(program, events, plan, **how).tell(); told += 1
        for rule, what in (rules(story) or {}).items():
            if rule not in found: found[rule] = plan, what
        if len(plan) >= most or first and found and len(plan) >= min(len(p) for p, _ in found.values()): continue
        for n, at in enumerate(after(story, plan)):
            if n % every or not plan and at // every % part[1] != part[0]: continue
            for x in choices:
                if x == "next" or x not in plan.values() and (not only or only(plan, x)): todo.append({**plan, at: x})
    return found, told, len(todo)
