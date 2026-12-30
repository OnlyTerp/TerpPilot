"""One model step. A window owns its form from the first check to the last read.
Only background searches; a change or a question goes back to the ordinary loop.
"""
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import contextmanager, nullcontext
from copy import copy
import json
import threading
import time
from urllib.parse import urlsplit

import bars
import effects
import handover
import horizon
import native
import pilot


# Window-only subset of the crew leases. Never wait for or take the front.
_lock = threading.Lock()
_held = set()


@contextmanager
def lease(hwnd):
    with _lock:
        if hwnd in _held:
            raise pilot.Stop('Window in use')
        _held.add(hwnd)
    try:
        yield
    finally:
        with _lock:
            _held.remove(hwnd)


FAILURES = (pilot.Stop, pilot.small.Which, OSError, ValueError, RuntimeError, AttributeError, KeyError, pilot.knobs.COMError)
TIMEOUT = 5


def form(p, w):
    if (not hasattr(w, 'search_step') or w.fox or w.blind or w.asks or w.painted or w.picking()
            or not w.url.startswith(('https://', 'http://')) or handover.wall(w) or handover.about(w)
            or any(r.get('win') or r.get('is_password') for r in w.body)):
        raise pilot.Stop('Not a search page')
    fields = [r for r in w.body if r['role'] in ('Edit', 'ComboBox', 'Spinner')]
    if len(fields) != 1:
        raise pilot.Stop('Search field changed')
    box = fields[0]
    if (box['role'] != 'Edit' or not box.get('web') or not box['enabled'] or box.get('plain')
            or box['id'] in w.options or effects.talks(box['label']) or pilot.secret(box, w)):
        raise pilot.Stop('Not a search field')
    button = p.button_of(w, box)
    if not button:
        # Enter must never be a way around a refusal for the button beside it.
        at = w.body.index(box)
        if any(r['role'] == 'Button' for r in w.body[at+1:at+3]) or not w.seeks(box['el']):
            raise pilot.Stop('No safe submit')
    if button and (not button.get('web') or effects.talks(button['label']) or effects.means(button.get('hint'))):
        raise pilot.Stop('Not a search button')
    shape = (box['label'], box.get('hint'), button and button['label'])
    return shape, box, button


def offer(p, w):
    try:
        shape, box, _ = form(p, w)
        if not w.search_state():
            return horizon.target(w), shape, box['value']
    except FAILURES:
        return None


def hint(boxes):
    if len(boxes) < 2:
        return ''
    return ('\nTo search several of these windows, use ONE step: '
            '{"do":"search","windows":' + json.dumps(list(boxes)) + ',"queries":["term"]}. '
            'Use exact terms from the goal. All results return together.')


def content(w):
    # The box keeping the query is not a result. Ignore control numbers and focus.
    return tuple((r['role'], r['label'], r.get('value')) for r in w.body if r['role'] not in ('Edit','Button'))


class Search:
    def __init__(self, reading, n, cancel, focus):
        self.reading, self.n, self.cancel, self.focus = reading, n, cancel, focus
        self.parent = threading.current_thread()
        self.bound, self.shape, self.previous = reading.boxes[n]
        self.hwnd = self.bound[0]
        # risk() consults window, previous text and recent steps. Never exchange
        # focus, addresses, typing history or approvals between worker threads.
        self.p = copy(reading.p)
        self.p.check = self.check
        self.p.steps = list(self.p.steps)
        self.p.filled = dict(self.p.filled)
        self.p.input_fields = dict(self.p.input_fields)
        self.p.handwritten = set(self.p.handwritten)
        self.p.input_marks = dict(self.p.input_marks)
        self.results = []

    def check(self):
        p = self.reading.p
        p.check(cancelled=self.cancel.is_set)
        if p.goal != self.reading.goal:
            raise pilot.Halt()
        if p.activity and (not p.activity.ready or p.activity.mark(self.hwnd)[0]):
            raise pilot.Stop('User is working here')

    def live(self):
        self.check()
        if self.reading.d.shy(self.hwnd) or horizon.target(self.w) != self.bound:
            raise pilot.Stop('Window changed')
        self.check()

    def inspect(self):
        self.check()
        if horizon.target(self.w) != self.bound:
            raise pilot.Stop('Window changed')
        if state := self.w.search_state():
            raise pilot.Stop(state)
        shape, box, button = form(self.p, self.w)
        if shape != self.shape or self.w.value_of(box) != self.previous:
            raise pilot.Stop('Search form changed')
        self.check()
        return box, button

    @contextmanager
    def aiming(self):
        # Chromium windows in one process share input routing. Only the short
        # focus-sensitive part needs this lease, not arrival or reading.
        while not self.focus.acquire(timeout=.01):
            self.check()
        try:
            self.check()
            yield
        finally:
            self.focus.release()

    def perform(self, step, row):
        box, button = self.inspect()
        target = button if step['do'] == 'click' and row['role'] == 'Button' else box
        if step['do'] == 'key':
            if self.w.cursor() is not box or not self.w.seeks():
                raise pilot.Stop('Search lost focus')
        elif not target or target['id'] != step['id']:
            raise pilot.Stop('Search target changed')

        def stay():
            self.live()
            if self.w.value_of(box) != self.previous:
                raise pilot.Stop('Search text changed')
            self.check()
            # A harmless button and Enter both submit, regardless of the label.
            # Share the spoken veto, not the one outgoing save/send/undo slot.
            with self.p.bars.lock:
                self.p.bars.heed(('send',))

        with self.aiming():
            if step['do'] == 'key' or target is button:
                self.before = content(self.w)
            self.phase = 'Fill attempted.' if step['do'] == 'set' else (
                'Box selected.' if target is box and step['do'] == 'click' else 'Submit attempted; check before repeating.')
            self.w.search_step(step, target, stay)
        self.p.steps.append(step)

    def query(self, q):
        w, p = self.w, self.p
        p.bars.heed(('send',))
        # The last arrival was a complete reading. act checks the live control
        # again, even when the next term follows immediately.
        if not self.results:
            w.read()
        box, button = self.inspect()
        if self.previous != q:
            p.act(dict(do='set', id=box['id'], value=q), w, search=self.perform)
            self.previous = q
            p.typed = box['label'], q
            p.filled[self.hwnd, box['id']] = 'set', q, box['label']
        # Both click and key already renew the page in act before judging
        # the step. perform checks the exact read-back before either runs.
        with nullcontext() if button else self.aiming():
            if not button:
                p.act(dict(do='click', id=box['id']), w, search=self.perform)
                # The ordinary key freshness gate binds the focused row on
                # entry to act. It must see the cursor after the click.
                self.check()
                w.read()
                self.inspect()
            submit = dict(do='click', id=button['id']) if button else dict(do='key', keys='enter')
            p.act(submit, w, search=self.perform)
        end, last = time.monotonic() + TIMEOUT, None
        while time.monotonic() < end:
            self.check()
            w.read()
            self.check()
            now = horizon.target(w)
            if (now[:3] != self.bound[:3] or now[4] != self.bound[4]
                    or urlsplit(now[3])[:2] != urlsplit(self.bound[3])[:2]):
                raise pilot.Stop('Page changed')
            self.bound = now
            state = w.search_state()
            if state and state != 'loading':
                raise pilot.Stop(state)
            if handover.wall(w) or handover.about(w) or any(r.get('is_password') for r in w.body):
                raise pilot.Stop('Needs an ordinary step')
            value = None if state else content(w)
            if not value or value == self.before:
                last = None
            elif value != last:
                last, since = value, time.monotonic()
            elif time.monotonic() - since >= .16:
                self.live()
                self.inspect()
                return w.describe()
            self.cancel.wait(.04)
        raise pilot.Stop('Arrival not confirmed')

    def run(self, terms):
        threading.current_thread().by = self.parent
        q, self.phase = terms[0], 'Not started.'
        try:
            with lease(self.hwnd):
                self.check()
                if not self.reading.still(self.n):
                    raise pilot.Stop('Window changed')
                self.w = self.p.window = self.reading.d.at(self.reading.choices[self.n])
                # Keep a covered Chromium page describing changes between reads,
                # including while UIA waits for the value it just set.
                asleep = isinstance(self.w, pilot.Fresh) and self.w.sleeping(self.hwnd)
                with native.lit() if asleep else nullcontext():
                    for q in terms:
                        self.phase = 'Not started.'
                        self.check()
                        view = self.query(q)
                        self.results.append((q, view))
        except (bars.Said, pilot.Barred) as e:
            self.results.append((q, str(e)))
        except FAILURES as e:
            reason = str(e) if type(e) is pilot.Stop else 'Window unavailable'
            self.results.append((q, self.phase + ' Not confirmed. Continue by ordinary steps: ' + reason))
        return self.results


def together(reading, step):
    windows, terms = step.get('windows'), step.get('queries')
    if isinstance(terms, str):
        terms = [terms]
    if (reading.goal != reading.p.goal or reading.p.steps or not isinstance(windows, list) or not 2 <= len(windows) <= 6
            or any(type(n) is not int or n not in reading.boxes for n in windows) or len(set(windows)) != len(windows)
            or not isinstance(terms, list) or not 1 <= len(terms) <= 12 or any(
                not isinstance(q, str) or not q.strip() or not q.isprintable() or len(q) > 240
                or q.casefold() not in reading.goal.casefold() for q in terms)):
        raise pilot.Hint('Use the offered windows and exact search terms from the request, or ordinary steps.')
    if reading.p.activity is None and isinstance(reading.p.window, pilot.Fresh):
        reading.p.activity = reading.p.input_hooks.enter_context(pilot.activity.Watch())
    cancel = threading.Event()
    pool = ThreadPoolExecutor(len(windows), thread_name_prefix='search')
    try:
        jobs, focus = {}, {}
        for n, bound in reading.boxes.items():
            if n in windows:
                pid = bound[0][1]
                if pid not in focus:
                    focus[pid] = threading.RLock()
                jobs[n] = pool.submit(Search(reading, n, cancel, focus[pid]).run, terms)
        pending = set(jobs.values())
        while pending:
            reading.p.check()
            _, pending = wait(pending, timeout=.01)
        reading.p.check()
        out = ['Search results in request order (not window number order). Account for every query, including empty results.']
        limit = min(6000, 36000 // (len(windows)*len(terms)))
        for n, job in jobs.items():
            title = reading.choices[n]['title'][:100]
            if reading.d.shy(reading.choices[n]['window_id']):
                out.append(f'Window {n} unavailable')
                continue
            for q, text in job.result():
                view = text[:limit]
                reading.p.brought.append((time.time(), view))
                out.append(f'{len(out)}. {json.dumps(title, ensure_ascii=False)} (window {n}), search {json.dumps(q, ensure_ascii=False)}: '
                           + view + (' [truncated]' if len(text) > limit else ''))
        return '\n'.join(out)
    finally:
        cancel.set()
        pool.shutdown(wait=False, cancel_futures=True)
        reading.boxes.clear()
        for n in windows:
            reading.texts.pop(n, None)
