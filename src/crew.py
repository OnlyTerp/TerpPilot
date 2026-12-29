"""One desktop job, independent windows. No worker ever borrows Session's planner or hands."""
import re
import secrets
import threading
import time
from dataclasses import dataclass, field, replace

import brain
import crewmind
import crewlook
import desktop
import host
import leases
import native
import outside
import parts
import pilot
import privacy
import rooms
import sent
import spare
import words

STUCK = 60
NAMES = ('Blue', 'Coral', 'Green', 'Violet', 'Amber', 'Teal')
FINAL = {'done', 'failed', 'stopped', 'blocked'}


@dataclass
class Row:
    id: str
    name: str
    tone: str
    title: str
    state: str = 'waiting'
    step: str = ''
    n: int = 0
    of: int = 0
    says: str = ''
    hwnd: int = 0


@dataclass(eq=False)
class Mate:
    name: str
    tone: str
    part: object
    room: object
    core: object = None
    brain: object = None
    desktop: object = None
    thread: object = None
    box: object = None
    owner: str = field(default_factory=lambda: secrets.token_hex(8))
    closing: threading.Lock = field(default_factory=threading.Lock)
    off: threading.Event = field(default_factory=threading.Event)
    last: float = field(default_factory=time.monotonic)
    attempt: int = 1

    def attach(self, process):
        """Claude/Codex can start again on the streaming thread. The driver belongs to Room."""
        import workers
        try:
            with self.closing:
                if self.off.is_set():
                    raise pilot.Halt()
                if self.box is None:
                    self.box = workers.bundle()
                workers.win32job.AssignProcessToJobObject(self.box, int(process._handle))
        except BaseException:
            process.kill()
            raise

    def close(self):
        self.off.set()
        with self.closing:
            if self.core:
                self.core.halted = True
                self.core.roll.stop()
            try:
                if self.box:
                    self.box.Close()
                    self.box = None
                if self.brain:
                    self.brain.kill()
                    self.brain = None
            finally:
                if self.room:
                    self.room.close()


class View(desktop.Desktop):
    """One window, not 'whatever is in front'. In particular, never prefetch his next page."""
    def __init__(self, hands, row, eyes):
        self.row = row
        super().__init__(hands, eyes=eyes, only={row['pid']}, watch=False)
        self.front = row['window_id']
        self.numbers[self.front] = 1

    def windows(self, age=2):
        return [self.row] if native.keep_focus.identity(self.front)[1] == self.row['pid'] else []

    def current(self):
        if not self.windows():
            raise pilot.Stop('The assigned window closed.')
        return self.at(self.row)

    def describe(self, window=None):
        return 'Open windows: only the assigned window [1].'


class Boundary:
    """The guest gate disables shortcuts, cross-window work, and using planner text as permission."""
    now = None
    shown = staticmethod(outside.Outside.shown)
    risk = outside.Outside.risk

    @staticmethod
    def barred(step):
        if step.get('do') not in pilot.ACTIONS:
            return 'Only the assigned window is available. Do not change windows or call services.'


class Core(pilot.TerpPilot):
    def think(self, prompt, lines):
        threading.current_thread().crew_process = self.mate.attach
        with self.mate.room.enter(), sent.BOOK.for_mate(self.mate.request, self, self.mate.desktop):
            return super().think(prompt, lines)

    def touch(self, row, **how):
        self.point(row, False)

    def point(self, row, down):
        rect = (row or {}).get('at')
        if rect and len(rect) == 4 and not self.gone():
            x, y, right, bottom = rect
            self.look.point(self.mate.part.id, (x + right) // 2, (y + bottom) // 2, down, self.mate.desktop.front)


class Job:
    def __init__(self, crew, goal, plan):
        self.crew, self.goal, self.plan = crew, goal, plan
        self.id = secrets.token_hex(8)
        self.epoch = crew.s.epoch
        self.started = time.monotonic()
        self.done, self.off, self.wake = threading.Event(), threading.Event(), threading.Event()
        self.look = crewlook.Look(crew.s.push)
        self.rows, self.running, self.claims, self.ledger = {}, {}, {}, {}
        self.before, self.targets, self.deeds, self.holds = {}, {}, [], {}
        self.speech, self.result = '', None
        self.shown = None
        self.retired = []
        self.order = {part.id: i for i, part in enumerate(plan.parts)}
        self.width = min(len(plan.parts), len(NAMES), max(1, getattr(plan, 'width', 4)))
        for i, part in enumerate(plan.parts):
            name = NAMES[i % len(NAMES)]
            self.rows[part.id] = Row(part.id, name, name.lower(), privacy.scrub(part.title))
            self.ledger[part.id] = []
        self.owner = crew.s.terppilot
        self.owner.past.begin()
        self.number = self.owner.past.job

    def gone(self):
        return self.off.is_set() or self.epoch != self.crew.s.epoch or self.crew.s.gone

    def elapsed(self):
        return round(1000 * (time.monotonic() - self.started))

    def show(self):
        rows = self.crew.status()
        if rows != self.shown:
            self.shown = rows
            self.look.rows([vars(row) for row in rows], took=self.elapsed())

    def start(self, part, attempt):
        row = self.rows[part.id]
        mate = Mate(row.name, row.tone, part, None, attempt=attempt)
        self.running[part.id] = mate
        row.state, row.says = 'working', 'Looking again' if attempt > 1 else 'Getting ready'
        mate.thread = threading.Thread(target=self.crew.work, args=(self, mate), name='Crew ' + row.name, daemon=True)
        mate.thread.start()

    def schedule(self):
        """Only the lead dispatches. A replacement never inherits authority from a timed-out thread."""
        now = time.monotonic()
        with self.crew.lock:
            if self.gone() or any(deadline <= now for deadline in self.holds.values()):
                self.crew.stop()
                return False
            for key, mate in list(self.running.items()):
                row = self.rows[key]
                if row.state in FINAL:
                    del self.running[key]
                elif not self.holds and row.state != 'asks' and now - mate.last >= STUCK:
                    self.crew.revoke(mate)
                    del self.running[key]
                    if mate.attempt == 1:
                        self.start(mate.part, 2)
                    else:
                        row.state, row.says = 'failed', 'Stopped responding'
            for part in self.plan.parts:
                row = self.rows[part.id]
                if row.state != 'waiting':
                    continue
                needs = [self.rows[k].state for k in part.needs]
                if any(state in FINAL and state != 'done' for state in needs):
                    row.state, row.says = 'blocked', 'Missing earlier result'
                elif all(state == 'done' for state in needs) and len(self.running) < self.width and not self.holds:
                    self.start(part, 1)
            return any(row.state not in FINAL for row in self.rows.values())

    def lead(self):
        try:
            while True:
                self.wake.clear()
                if self.gone() or native.locked() is not False:
                    self.crew.stop()
                    break
                active = self.schedule()
                self.show()
                if not active:
                    break
                self.wake.wait(.05)
            if not self.gone():
                self.speech, self.result = crewmind.join(self.plan, self.claims)
        except Exception as error:
            self.crew.s.log('fault', error=type(error).__name__, crew=self.id)
            self.crew.stop()
        finally:
            end = time.monotonic() + 2
            for thread in self.retired:
                thread.join(max(0, end - time.monotonic()))
            self.crew.finish(self)


class Crew:
    def __init__(self, session):
        self.s = session
        self.lock = threading.RLock()
        self.cards, self.line = threading.Condition(), []
        self.job = None

    def start(self, goal, plan):
        with self.lock:
            if self.job and not self.job.done.is_set():
                raise ValueError('One crew job at a time.')
            pending = {part.id: set(part.needs) for part in plan.parts}
            if not pending or len(pending) != len(plan.parts) or len(pending) > len(NAMES):
                raise ValueError('A crew needs one to six distinct parts.')
            while pending:
                ready = {key for key, needs in pending.items() if not needs}
                if not ready:
                    raise ValueError('A part depends on a missing or unfinished part.')
                pending = {k: v - ready for k, v in pending.items() if k not in ready}
            if any(part.gives != 'value' for part in plan.parts):
                raise ValueError('These results require a different reader.')
            self.job = job = Job(self, goal, plan)
            self.s.crew = self
            try:
                threading.Thread(target=job.lead, daemon=True, name='Crew lead').start()
            except RuntimeError:
                self.s.crew = None
                raise
            return job

    def status(self):
        with self.lock:
            return [replace(row) for row in self.job.rows.values()] if self.job else []

    def answer(self):
        rows = self.status()
        return f'{sum(r.state == "done" for r in rows)} of {len(rows)} checked. ' + '; '.join(f'{r.name}: {r.title}, {r.state}' for r in rows)

    def control(self, order):
        job = self.job
        key, action = order.get('id'), order.get('do')
        if action == 'stop':
            return self.stop(key)
        if action == 'look':
            job.look.look(order.get('on') is True)
        elif action == 'pause':
            self.hold('user', 'Paused', 600)
        elif action == 'go':
            self.release('user')
        elif action == 'show' and key in job.targets:
            hwnd, pid = job.targets[key]
            if native.keep_focus.identity(hwnd)[1] == pid and native.locked() is False and not privacy.names.shut(hwnd):
                native.uncover(hwnd)
        elif action in ('what', 'which', 'who'):
            answer = self.answer()
            self.s.push(t='note', text=answer)
            self.s.speak(answer)
        else:
            return False
        return True

    def command(self, text):
        if words.is_stop(text):
            return False
        order = words.crew_order(text, [vars(row) for row in self.status()])
        return bool(order and self.control(order))

    def hold(self, owner, reason, timeout):
        with self.lock:
            job = self.job
            job.holds[owner] = time.monotonic() + timeout
            for mate in job.running.values():
                if mate.core:
                    mate.core.hold(owner, reason, timeout=timeout)
            job.wake.set()

    def release(self, owner):
        with self.lock:
            job = self.job
            if job.holds.pop(owner, None) is not None:
                for mate in job.running.values():
                    mate.last = time.monotonic()
                    if mate.core:
                        mate.core.release(owner)
                job.wake.set()

    def revoke(self, mate):
        mate.off.set()
        if mate.core:
            mate.core.halted = True
        leases.HERE.free(mate.owner)
        p = self.s.pending
        if p and p.get('mate') is mate:
            self.s.answer(False, 'stop', p)
        closer = threading.Thread(target=mate.close, name='Close ' + mate.name, daemon=True)
        closer.start()
        self.job.retired.extend((closer, mate.thread))

    def stop(self, who=None):
        with self.lock:
            job = self.job
            if not job or job.done.is_set():
                return False
            if who is None:
                job.off.set()
            elif who not in job.rows:
                who = next((k for k, r in job.rows.items() if r.name.casefold() == str(who).casefold()), '')
            found = False
            for key, row in job.rows.items():
                if who is None or who == key:
                    if row.state not in FINAL:
                        row.state, row.says = 'stopped', 'Stopped'
                        if mate := job.running.get(key):
                            self.revoke(mate)
                        found = True
            job.wake.set()
        if found:
            with self.cards:
                self.cards.notify_all()
            job.look.stop(who)
        return found

    def change(self, mate, state, says):
        with self.lock:
            if not mate.off.is_set() and not self.job.gone():
                row = self.job.rows[mate.part.id]
                row.state, row.says, mate.last = state, says, time.monotonic()
                self.job.wake.set()

    def approve(self, mate):
        def ask(what, chosen='', **kwargs):
            # Session.asking also includes the ordinary job and background offers.
            # Keep FIFO order among mates, without a lease on the foreground.
            self.change(mate, 'asks', 'Needs your answer')
            with self.cards:
                self.line.append(mate)
                self.cards.wait_for(lambda: self.line[0] is mate or mate.off.is_set())
            try:
                if mate.off.is_set() or mate.core.gone():
                    return False
                answer = self.s.approve(what, chosen, f'{mate.name}: {mate.part.title}', mate=mate, **kwargs)
                return answer and not mate.core.gone()
            finally:
                with self.cards:
                    self.line.remove(mate)
                    self.cards.notify_all()
                self.change(mate, 'working', 'Checking window')
        return ask

    def emit(self, mate):
        def seen(kind, **fields):
            if mate.off.is_set():
                return
            if kind == 'step':
                step = fields['step']['do']
                with self.lock:
                    row = self.job.rows[mate.part.id]
                    row.step, row.n, mate.last = step, row.n + 1, time.monotonic()
                    self.job.wake.set()
                self.s.log('step', text=f'{mate.name}: {step}', crew=self.job.id, part=mate.part.id, ok=fields['ok'], ms=fields['ms'])
        return seen

    def planner(self, mate):
        setup = spare.setup('brain') or parts.now()
        return brain.make('brain', host.instructions({}, setup), setup=setup)

    def target(self, job, mate):
        key = mate.part.id
        where = str(mate.part.where).casefold()
        rows = mate.room.windows()
        matches = [r for r in rows if where in (str(r['window_id']), r['title'].casefold(), r['app_name'].casefold().removesuffix('.exe'))]
        if len(matches) != 1:
            raise pilot.Stop('I could not identify one window.')
        row = matches[0]
        hwnd, pid = row['window_id'], row['pid']
        if job.targets.setdefault(key, (hwnd, pid)) != (hwnd, pid) or privacy.names.shut(hwnd) or outside.Outside.secret(hwnd, row['app_name'], row['title']):
            raise pilot.Stop('That window changed or is private.')
        return row

    @staticmethod
    def read(core, window):
        core.check()
        window.read()
        core.check()
        if privacy.names.shut(window.at['window_id'], getattr(window, 'url', None)):
            raise pilot.Private('That window is private.')
        outside.Outside.shown(window)
        return privacy.scrub(window.text or '')

    def run(self, job, mate, target):
        key, part = mate.part.id, mate.part
        hands = mate.room.hands()
        hands.call('set_agent_cursor_enabled', enabled=False)
        view = mate.desktop = View(hands, target, self.s.desktop.eyes)
        window = view.current()
        core = mate.core = Core(hands, None, self.approve(mate), self.emit(mate))
        core.mate, core.look, core.guest, core.been = mate, job.look, Boundary(), []
        core.host = host.Host.for_mate(self.s.host, core, view)
        core.gone = view.quit = lambda: mate.off.is_set() or job.gone() or native.locked() is not False
        core.window = window
        with self.lock:
            for owner, deadline in job.holds.items():
                core.hold(owner, 'Waiting for you', timeout=max(.001, deadline - time.monotonic()))
        def dispatch(step, window, row):
            core.check()
            if window.at != dict(window_id=target['window_id'], pid=target['pid']) or not view.windows():
                raise pilot.Stop('The assigned window changed.')
            with self.lock:
                if mate.off.is_set() or job.gone():
                    raise pilot.Halt()
                effects = job.ledger[key]
                effect = dict(id=f'{job.id}:{key}:{len(effects) + 1}', step=step['do'], hwnd=view.front)
                effects.append(effect)
            self.s.log('dispatch', crew=job.id, part=key, **effect)
            core.point(row, True)
        core.crew_dispatch = dispatch
        mate.request = sent.BOOK.branch(part.order, mate.name)
        with sent.BOOK.for_mate(mate.request, core, view):
            try:
                before = self.read(core, window)
                original = job.before.setdefault(key, before)
                if job.ledger[key]:
                    # An earlier dispatch may have committed even without a receipt. Recovery
                    # gets eyes only. Never let a new conversation repeat the old order.
                    claim = 'Done.'
                else:
                    core.check()
                    core.brain = mate.brain = self.planner(mate)
                    core.check()
                    self.change(mate, 'working', 'Working')
                    result = core.run(part.order, window, 16, view)
                    if result.get('broke') or getattr(hands, 'p', None) and hands.p.poll() is not None:
                        raise RuntimeError('Worker connection ended')
                    if result['status'] not in ('done', 'answer', 'unproven', 'unverified'):
                        return None
                    claim = result['say']
                self.change(mate, 'checking', 'Reading back')
                after = self.read(core, window)
                evidence = dict(where=part.where, readback=after, changed=original != after, read_back=True, steps=len(job.ledger[key]))
                if crewmind.judge(part, claim, evidence) == 'ok':
                    mate.verified = True
                    return dict(claim=claim, evidence=evidence)
            finally:
                sent.BOOK.over(part.order, 'done' if getattr(mate, 'verified', False) else 'unverified', '', job.elapsed())

    def work(self, job, mate):
        key = mate.part.id
        claim, retry = None, False
        threading.current_thread().crew_process = mate.attach
        try:
            mate.room = rooms.open('here', name=f'crew-{job.order[key] + 1}')
            with mate.room.enter():
                if mate.off.is_set() or job.gone():
                    return
                target = self.target(job, mate)
                hwnd = target['window_id']
                clause = mate.part.words or mate.part.order
                names = (target['title'], target['app_name'].casefold().removesuffix('.exe'))
                named = [hwnd] if any(x and re.search(r'(?<!\w)' + re.escape(x) + r'(?!\w)', clause, re.I) for x in names) else []
                with leases.HERE.join(mate.owner, name=mate.name, named=named, stopped=lambda: mate.off.is_set() or job.gone()):
                    self.change(mate, 'working', 'Waiting for window')
                    with leases.HERE.take(mate.owner, leases.window(hwnd), wait=20, why=mate.name):
                        job.rows[key].hwnd = hwnd
                        claim = self.run(job, mate, target)
        except (pilot.Stop, pilot.Halt, leases.Taken, brain.Refused):
            pass
        except Exception as error:
            retry = True
            self.s.log('fault', error=type(error).__name__, crew=job.id, part=key)
        finally:
            try:
                mate.close()
            finally:
                with self.lock:
                    if mate.core and not job.done.is_set():
                        job.deeds.extend((d, mate.core) for d in mate.core.past.done)
                    if job.running.get(key) is mate and not job.done.is_set():
                        row = job.rows[key]
                        if row.state not in FINAL and (job.gone() or native.locked() is not False):
                            self.stop()
                        if row.state not in FINAL:
                            if retry and mate.attempt == 1:
                                job.start(mate.part, 2)
                            elif claim:
                                job.claims[key] = claim
                                row.state, row.says = 'done', 'Checked'
                            else:
                                row.state, row.says = 'failed', 'Could not verify'
                        job.wake.set()

    def finish(self, job):
        s = self.s
        try:
            # Publish one undo group. Closures re-read the original window through
            # the ordinary driver, not a now closed room or a stale worker token.
            owner, past = job.owner, job.owner.past
            with self.lock, past.lock:
                for deed, core in sorted(job.deeds, key=lambda pair: pair[0].at):
                    core.hands = core.window.hands = owner.hands
                    core.gone, core.halted = lambda: owner.halted or owner.gone(), False
                    core.approve, core.emit, core.crew_dispatch = owner.approve, owner.emit, None
                    core.host, core.brain, core.mate, core.look = owner.host, None, None, None
                    past.count += 1
                    deed.job, deed.n = job.number, past.count
                    past.done.append(deed)
                if job.deeds:
                    past.done.sort(key=lambda d: d.at)
                    del past.done[:-500]
            job.show()
            if job.gone() or native.locked() is not False:
                job.look.over(job.elapsed(), None, 'Stopped.')
                return
            job.look.over(job.elapsed(), None, job.speech)
            status = 'done' if len(job.claims) == len(job.rows) else 'unverified'
            s.log('result', crew=job.id, status=status, say=job.speech, ms=job.elapsed())
            if not s.active and not s.pending:
                offer = s.offers(job.number - 1) if past.job == job.number else {}
                s.push(t='result', status=status, text=job.speech, ms=job.elapsed(), **offer)
                if s.state == 'live' and job.speech:
                    s.tell(job.speech, current=lambda: not job.gone() and not s.pending and self.job is job and native.locked() is False)
        finally:
            job.before.clear()
            with self.lock:
                if s.crew is self and self.job is job:
                    s.crew = None
                job.done.set()
