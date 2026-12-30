"""One answer can set independent, explicitly named switches in separate windows."""
from concurrent.futures import ThreadPoolExecutor, wait
from copy import copy
from dataclasses import dataclass, replace
import json
import re
import threading
import time
from urllib.parse import urlsplit

import crewlook
import effects
import handover
import horizon
import manyeyes
import manysearch
import pilot
import tongue


@dataclass(frozen=True)
class Switch:
    window: int
    title: str
    bound: tuple
    id: int
    label: str
    role: str
    at: tuple
    hint: str
    was: bool
    on: bool

    @property
    def hwnd(self):
        return self.bound[0]

    def matches(self, w):
        row = w.rows.get(self.id)
        if (horizon.target(w) != self.bound or not row or row.get('hint') != self.hint or row['at'] != self.at
                or row['role'] != self.role or row['label'] != self.label or find(w, self.label) is not row):
            raise pilot.Stop('Switch changed')
        return row


ORDER = re.compile(r'(check|uncheck|tick|untick|turn on|turn off|switch on|switch off) (.+?) (?:in|on) (.+)', re.I)


def find(w, label):
    if (not hasattr(w, 'soft_switch') or w.fox or w.blind or w.asks or w.painted or w.picking()
            or not w.url.startswith(('https://', 'http://')) or handover.wall(w) or handover.about(w)
            or any(r.get('win') or r.get('is_password') for r in w.body)):
        return None
    matches = [r for r in w.body if r['role'] in ('CheckBox', 'Button') and r['label'].casefold() == label.casefold()]
    if len(matches) == 1:
        r = matches[0]
        if (r.get('web') and r.get('enabled') and type(r.get('selected')) is bool and not r.get('seen')
                and not effects.effect(label) and not effects.talks(label)):
            return r


def offer(reading, counts):
    """Only complete clauses. The title, setting and direction must come from the owner."""
    if reading.p.guest or reading.missing or not 2 <= len(reading.choices) <= 6:
        return ''
    goal = ' '.join(reading.goal.split()).removesuffix('.')
    clauses = re.split(r'\s*[,;.]\s*(?:and )?| and ', goal, flags=re.I)
    if len(clauses) != len(reading.choices):
        return ''
    switches, sites = {}, set()
    for clause in clauses:
        match = ORDER.fullmatch(clause)
        if not match:
            return ''
        verb, label, title = match.groups()
        if (not title.isprintable() or len(title) > 60 or not label.isprintable() or len(label) > 80
                or re.search(r'\b(?:then|after|before|unless|until|if|when|not|except)\b', clause, re.I)
                or counts[tongue.plain(title)] != 1):
            return ''
        n = next((i for i, x in reading.choices.items() if manyeyes.document(x['title']).casefold() == title.casefold()), None)
        if n not in reading.texts or n in switches:
            return ''
        w = reading.p.window if n == reading.current else reading.jobs[n].result()[0]
        try:
            row = find(w, label)
            host = urlsplit(w.url).hostname if row else None
            if not host:
                return ''
            site = tuple(host.rstrip('.').split('.')[-2:])
            if site in sites:
                return ''
            sites.add(site)
            switches[n] = Switch(n, title, horizon.target(w), row['id'], row['label'], row['role'], row['at'],
                                 row.get('hint'), row['selected'], verb.lower() in ('check', 'tick', 'turn on', 'switch on'))
        except manysearch.FAILURES:
            return ''
    if len({s.hwnd for s in switches.values()}) != len(switches):
        return ''
    reading.switches = switches
    plan = dict(do='hands', steps=[dict(window=n, id=s.id, on=s.on) for n, s in switches.items()])
    return ('\nIndependent switches. Check this hands plan against the goal and controls. '
            'on is the requested final state. If correct return this JSON alone:\n' + json.dumps(plan, separators=(',', ':')))


class Hand:
    def __init__(self, p, desktop, switch, cancel, questions, direction, pointer=None):
        self.parent, self.d, self.s = p, desktop, switch
        self.cancel, self.questions, self.direction, self.pointer = cancel, questions, direction, pointer
        self.goal, self.job, self.thread = p.goal, p.past.job, threading.current_thread()
        self.attempted = False

    def check(self, *, final=False):
        def stale():
            raise pilot.Stop('Held during the final check')
        p = self.parent
        p.check(cancelled=self.cancel.is_set, on_hold=stale if final else None)
        self.direction()
        if self.goal != p.goal or self.job != p.past.job:
            raise pilot.Halt()
        if p.activity and (not p.activity.ready or p.activity.mark(self.s.hwnd)[0]):
            raise pilot.Stop('User is working here')

    def live(self):
        self.check()
        if self.d.shy(self.s.hwnd) or self.w.search_state():
            raise pilot.Stop('Window unavailable')
        row = self.s.matches(self.w)
        self.check()
        return row

    def approve(self, what, chosen):
        # Session reads its pilot's card. Only lend it the current question,
        # not this worker's state or a sibling's approval.
        while not self.questions.acquire(timeout=.02):
            self.check()
        p = self.parent
        try:
            self.live()
            if effects.physical(what, self.p.card):
                raise pilot.Stop('Needs an ordinary step')
            change = 'Turn on' if self.s.on else 'Turn off'
            named = f'{change} {self.s.label} in {self.s.title}'
            if what != self.s.label:
                named += f': {what}'
            card = dict(self.p.card, what=named)
            p.card = card
            p.approval_count += 1
            try:
                return p.approve(named, chosen)
            finally:
                if p.card is card:
                    p.card = {}
        finally:
            self.questions.release()

    def press(self, row):
        s, p = self.s, self.parent
        def check():
            if self.live() is not row or row['selected'] != s.was:
                raise pilot.Stop('Switch changed')
        def dispatch():
            self.check(final=True)
            if not p.past.busy:
                desktop = self.d
                def back():
                    reverse = replace(s, was=s.on, on=s.was)
                    Hand(p, desktop, reverse, threading.Event(), threading.Lock(), lambda: None).change()
                p.past.add('click', f'{s.label} in {s.title}', back, job=self.job)
            self.attempted = True
        self.w.soft_switch(row, check, dispatch)
        if self.pointer and not self.cancel.is_set():
            self.pointer()

    def change(self):
        s = self.s
        with manysearch.lease(s.hwnd):
            self.check()
            item = next((x for x in self.d.windows(age=0) if x['window_id'] == s.hwnd), None)
            if (not item or item['pid'] != s.bound[1] or not manyeyes.visible(item, self.d)
                    or manyeyes.document(item['title']).casefold() != s.title.casefold()):
                raise pilot.Stop('Window changed')
            w = self.w = self.d.at(item)
            w.quit = lambda: self.cancel.is_set() or self.parent.halted
            w.read()
            row = self.live()
            if row['selected'] == s.on:
                return
            # act owns the ordinary risk, card and freshness checks. No generated
            # click fields, foreground fallback, or mutable shared card state.
            p = self.p = copy(self.parent)
            p.window, p.check, p.approve = w, self.check, self.approve
            p.input_fields, p.input_marks, p.agreed = dict(p.input_fields), dict(p.input_marks), set(p.agreed)
            p.steps = []
            p.act(dict(do='click', id=s.id), w, (s.role, s.label), background=self.press)
            end = time.monotonic() + 1.5
            while True:
                self.check()
                w.read()
                if self.live()['selected'] == s.on:
                    return
                if time.monotonic() >= end:
                    raise pilot.Stop('Switch not confirmed')
                self.cancel.wait(.04)

    def run(self):
        threading.current_thread().by = self.thread
        try:
            self.change()
            return ''
        except PermissionError:
            return 'left alone'
        except (pilot.DirectionChanged, *manysearch.FAILURES):
            return 'not confirmed' if self.attempted else 'left alone'


def together(reading, step, direction):
    p, switches, steps = reading.p, reading.switches, step.get('steps')
    if (not switches or p.steps or p.goal != reading.goal or step.get('do') != 'hands' or set(step) != {'do', 'steps'}
            or not isinstance(steps, list) or len(steps) != len(switches)
            or any(not isinstance(a, dict) or set(a) != {'window', 'id', 'on'} or type(a['window']) is not int
                   or type(a['id']) is not int or type(a['on']) is not bool for a in steps)
            or {(a['window'], a['id'], a['on']) for a in steps} != {(n, s.id, s.on) for n, s in switches.items()}):
        return 'fail', 'I could not match every switch to a separate window. I left them alone.'
    cancel, questions = threading.Event(), threading.Lock()
    pool = ThreadPoolExecutor(len(switches), thread_name_prefix='hand')
    try:
        def point(s, i):
            def show():
                mark = crewlook.Glance(p.host.push, {s.window: s.hwnd}, reading.busy, lambda: p.halted, pressed=(i, s.at))
                mark.read()
            return show
        hands = [Hand(p, reading.d, s, cancel, questions, direction, point(s, i) if reading.look else None)
                 for i, s in enumerate(switches.values())]
        jobs = [pool.submit(hand.run) for hand in hands]
        pending = set(jobs)
        while pending:
            p.check()
            _, pending = wait(pending, timeout=.01)
        p.check()
        missed = []
        for hand, job in zip(hands, jobs):
            s = hand.s
            if hand.attempted:
                p.steps.append(dict(do='click', window=s.window, id=s.id))
            if problem := job.result():
                missed.append(f'{s.title}: {problem}.')
        if missed:
            return 'unproven', f'I verified {len(jobs) - len(missed)} of {len(jobs)} switches. ' + ' '.join(missed)
        return 'done', f'All {len(jobs)} switches are set as requested.'
    finally:
        cancel.set()
        pool.shutdown(wait=False, cancel_futures=True)
