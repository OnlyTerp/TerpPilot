"""Concurrent desktop jobs. Windows only with: python lab/aside.py lab/crew_test.py windows"""
import asyncio
import contextlib
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent / 'voice'))
import rules
import app
import crew
import crewmind
import native
import sent


def session():
    s = rules.fresh()
    s.worker = threading.current_thread()
    s.state, s.gone, s.speak = 'idle', False, s.told.append
    s.outside = Box(now=None)
    s.desktop = Box(front=None, numbers={}, eyes=None, shy=lambda h: False)
    s.whose = Box(clicked=lambda text: None)
    s.host.terppilot = s.terppilot
    s.dictation = Box(on=False)
    s.looked_at, s.hush = {}, False
    s.terppilot.gone = lambda: False
    return s


def plan(rows):
    parts = []
    for i, row in enumerate(rows, 1):
        order = f'type "Orchid {i}" in {row["title"]}'
        parts.append(crewmind.Part(str(i), f'Practice {i}', order, str(row["window_id"]), words=order))
    return crewmind.Plan(parts, 'results', len(parts))


def until(read, timeout=3):
    deadline = time.monotonic() + timeout
    while not (result := read()):
        if time.monotonic() > deadline:
            raise AssertionError('timed out waiting for ' + read.__name__)
        time.sleep(.001)
    return result


class Safety(unittest.TestCase):
    def test_model_cannot_execute_before_job_assignment(self):
        import workers
        mate = crew.Mate('Blue', 'blue', None, None)
        assigned = workers.win32job.AssignProcessToJobObject
        with tempfile.TemporaryDirectory() as folder:
            mark = Path(folder) / 'ran'
            def delayed(box, handle):
                import win32event
                self.assertEqual(win32event.WaitForSingleObject(handle, 350), win32event.WAIT_TIMEOUT)
                self.assertFalse(mark.exists())
                return assigned(box, handle)
            try:
                with patch.object(threading.current_thread(), 'crew_process', mate.attach, create=True), \
                        patch.object(workers.win32job, 'AssignProcessToJobObject', delayed):
                    with crew.brain.chatgpt.launch([sys.executable, '-c', 'open("ran","w").close()'], cwd=folder,
                                                   creationflags=0x08000000) as child:
                        self.assertEqual(child.wait(timeout=3), 0)
                        self.assertTrue(mark.is_file())
                        self.assertIsNotNone(mate.box)
            finally:
                mate.close()

    def test_late_click_needs_the_actual_crew_card(self):
        s = session()
        s.pending = p = dict(job=True, mate=object(), done=threading.Event(), shown=0, card={'of': 'second'}, quick=False, reads=0)
        s.clicked(True, 'first')
        s.clicked(True)
        self.assertFalse(p['done'].is_set(), 'an unbound yes approved the next worker')
        s.clicked(True, 'second')
        self.assertTrue(p['yes'])

    def test_new_request_does_not_close_a_mates_sent_record(self):
        book = sent.Book()
        book.begin('first')
        other = book.branch('edit', 'Coral')
        book.begin('second')
        with book.for_mate(other, Box(window=None), Box()):
            book.ask({'role': 'plan'}, 'private to Coral', None, 0)
            book.over('edit', 'done', '', 4)
        self.assertEqual([c.text for c in other.calls], ['private to Coral'])
        self.assertEqual(book.current().goal, 'second')
        self.assertFalse(book.current().calls)
        self.assertIsNone(book.current().over)

    def test_late_worker_costs_are_not_the_next_requests(self):
        book, meter = sent.Book(), app.meter.Book()
        with patch.object(sent, 'BOOK', book), patch.object(app.meter, 'book', meter), \
                patch.object(app.parts, 'goes', lambda m: 'Practice'), patch.object(app.meter, 'cost', lambda m: 'Practice'):
            book.begin('compare')
            root = book.current()
            book.over('compare', 'working', '', 0)
            def question(i):
                branch = book.branch('read', 'Blue', root)
                with book.for_mate(branch, Box(window=None), Box()):
                    talk = Box(ask=lambda *a: None, rest=lambda: None, late=False)
                    app.meter.watch(talk, dict(use='local', model='script')).ask('read')
                    talk.spent(i, 0, 1)
                    book.over('read', 'done', '', 1)
            for i in range(1, 15): question(i)
            self.assertIs(book.current(), root)
            self.assertEqual((meter.task()['questions'], meter.task()['read']), (14, 105))
            book.begin('open calculator')
            book.over('open calculator', 'done', '', 2)
            question(15)
            self.assertEqual(meter.task()['questions'], 0)
            self.assertEqual(len(root.costs), 15)


class Table:
    crew = 0
    window = staticmethod(lambda hwnd: ('window', hwnd))

    def __init__(self):
        self.held, self.named = {}, {}

    @contextlib.contextmanager
    def join(self, owner, **kw):
        self.named[owner] = []
        try:
            yield
        finally:
            self.free(owner)

    def allow(self, owner, hwnd):
        self.named[owner].append(hwnd)

    def claim(self, hwnd, why):
        self.named[why] = [hwnd]

    def free(self, owner):
        self.held.pop(owner, None)

    @contextlib.contextmanager
    def take(self, owner, key, **kw):
        if key in self.held.values():
            raise crew.leases.Taken('busy')
        self.held[owner] = key
        try:
            yield
        finally:
            self.free(owner)


class Script:
    slow, long, name = False, 10**9, 'practice'

    def __init__(self, mate):
        self.mate, self.killed = mate, False

    def kill(self): self.killed = True
    def drop(self): return False

    def ask(self, text, on_text, picture=None):
        window = self.mate.core.window
        edit = next(n for n, r in window.rows.items() if r.get('role') in ('Edit', 'Document'))
        if not self.mate.core.steps:
            on_text(json.dumps(dict(do='set', id=edit, value='Orchid ' + self.mate.part.id)) + '\n')
        on_text(json.dumps(dict(do='done', say='Done.')) + '\n')
        return dict(final='', text='')


class Practice:
    def __init__(self, n, case, seed):
        self.n, self.case = n, case
        self.table, self.s = Table(), session()
        self.c = crew.Crew(self.s)
        self.rows = [dict(window_id=i, pid=100 + i, title=f'Practice {i}', app_name='notepad.exe') for i in range(1, n + 1)]
        self.plan = plan(self.rows)
        self.goal = '; '.join(p.order for p in self.plan.parts)
        self.s.desktop.windows = lambda: self.rows
        self.locked, self.closed, self.private = False, set(), set()
        self.effects, self.reads, self.calls, self.logs, self.rooms = [], [], [], [], []
        self.s.log = lambda kind, **f: self.logs.append((kind, f))
        self.values, self.entered, self.go = {}, threading.Event(), threading.Event()
        rng = random.Random(seed)
        self.delays = [rng.random() * .002 for _ in self.rows]

    def open(self, kind, name):
        hands = Box(session=name, call=lambda *a, **kw: None, p=Box(poll=lambda: None))
        room = Box(hands=lambda: hands, windows=lambda: self.rows, enter=contextlib.nullcontext, closed=False)
        room.close = lambda: setattr(room, 'closed', True)
        room.browser = lambda: self.rows[int(name.split('-')[1]) - 1]
        self.rooms.append(room)
        return room

    def at(self, row):
        h = row['window_id']
        window = Box(at=dict(window_id=h, pid=row['pid']), app=row['app_name'], title=row['title'])
        def read():
            self.reads.append(h)
            window.text = self.values.get(h, '')
        window.read = read
        return window

    def run(self, core, goal, window, turns, desktop):
        mate = core.mate
        core.goal = goal
        i = int(mate.part.id)
        self.calls.append((i, mate.attempt, core, core.brain, core.hands, desktop, goal, sent.BOOK.current()))
        time.sleep(self.delays[i - 1])
        if i == 1 and mate.attempt == 1:
            self.entered.set()
            if self.case in ('one', 'all', 'lock', 'end', 'close', 'new', 'stuck', 'hold'):
                if not self.go.wait(3):
                    raise AssertionError('test did not release worker')
            if self.case == 'crash':
                raise RuntimeError('connection lost')
            if self.case == 'model':
                return dict(status='failed', broke=True)
            if self.case == 'driver':
                core.hands.p.poll = lambda: 1
                return dict(status='failed')
        if self.case in ('cards', 'cancel card') and i <= 2:
            if not core.approve('Delete order', ['Practice']):
                return dict(status='declined')
        if self.case == 'down' and i == 1:
            raise RuntimeError('persistent outage')
        if self.case == 'lies' and i == 1:
            return dict(status='done', say='Done.')
        core.check()
        step = dict(do='set', id=7, value=f'Orchid {i}')
        core.crew_dispatch(step, window, dict(at=(1, 2, 9, 12)))
        core.check()
        hwnd = window.at['window_id']
        self.effects.append((i, hwnd, self.table.held.get(mate.owner), core.gone()))
        self.values[hwnd] = step['value']
        core.past.add('edit', window.title)
        core.emit('step', step=step, ok=True, ms=1)
        if self.case == 'lost receipt' and i == 1 and mate.attempt == 1:
            raise RuntimeError('reply lost')
        return dict(status='done', say='Done.')

    @contextlib.contextmanager
    def use(self):
        with contextlib.ExitStack() as stack:
            def swap(obj, name, value): stack.enter_context(patch.object(obj, name, value))
            swap(crew.rooms, 'open', self.open)
            swap(crew.crewlook, 'box', lambda h: (0, 0, 100, 100) if h else None)
            swap(crew.crewlook, 'seen', lambda *a: True)
            swap(crew.crewlook, 'room', lambda *a: [True] * 4)
            swap(crew.crewlook.stage, 'film', lambda: None)
            swap(crew.leases, 'HERE', self.table)
            swap(crew.View, 'at', self.at)
            swap(crew.Core, 'run', lambda core, *a: self.run(core, *a))
            swap(crew.Crew, 'planner', lambda c, mate: Script(mate))
            swap(crew.privacy.names, 'shut', lambda h, *a: h in self.private)
            swap(crew.outside.Outside, 'secret', staticmethod(lambda *a: False))
            swap(native.keep_focus, 'identity', lambda h: (10, 0 if h in self.closed else 100 + h))
            swap(native, 'locked', lambda: self.locked)
            book = sent.Book()
            book.veiled = dict.fromkeys(range(1, self.n + 1), False)
            swap(sent, 'BOOK', book)
            swap(app.pc, 'others', lambda host: False)
            swap(app.agentlog, 'answered', lambda *a: None)
            self.s.put_aloud = lambda question, card: self.s.told.append(question)
            try:
                yield self
            finally:
                self.go.set()
                if active := self.s.crew:
                    active.stop()
                    active.job.done.wait(3)


class Flow(unittest.TestCase):
    def test_research_reader_does_not_open_a_booking_or_sign_in(self):
        core = crew.Core(None, None, None)
        core.mate = Box(part=Box(mode='read'))
        page = Box(tap=bool, rows={1: dict(role='Button', label='')})
        with patch.object(crew.pilot.TerpPilot, 'risk', return_value='ordinary approval'):
            for label in ('Reserve Elm 19:00', 'Select flight AZ-8', 'Hold fare', 'Sign in', 'Add to cart Elm'):
                page.rows[1]['label'] = label
                with self.assertRaises(crew.pilot.Hint):
                    core.risk(dict(do='click', id=1), page)
            page.rows[1]['label'] = 'Apply filters'
            self.assertEqual(core.risk(dict(do='click', id=1), page), 'ordinary approval')
            page.rows[1]['label'] = 'Reserve Elm 19:00'
            core.mate.part.mode = 'write'
            self.assertEqual(core.risk(dict(do='click', id=1), page), 'ordinary approval')

    def test_native_reader_cannot_paste_or_reconfigure_the_source(self):
        core = crew.Core(None, None, None)
        core.mate = Box(part=Box(mode='read'))
        window = Box(rows={1: dict(role='Document'), 2: dict(role='ListItem')})
        for step in (dict(do='key', keys='ctrl+v'), dict(do='set', id=1, value='wrong'),
                     dict(do='menu', path=['Format', 'Word Wrap']), dict(do='click', id=1)):
            with self.assertRaises(crew.pilot.Hint):
                core.read_only(step, window)
        self.assertIsNone(core.read_only(dict(do='click', id=2), window))
        core.mate.part.mode = 'write'
        self.assertIsNone(core.read_only(dict(do='set', id=1, value='requested'), window))

    def test_only_readers_can_check_prior_visible_words(self):
        core = crew.Core(None, None, None)
        view = Box(at=dict(window_id=8))
        core.mate = Box(part=Box(mode='read'), readings=[dict(text='Green bag\n\n$19.99', hwnd=8)])
        core.pressed = None
        checks = [dict(shows='Green bag $19.99')]
        with patch.object(crew.pilot.TerpPilot, 'shows', return_value=checks):
            self.assertFalse(core.shows(view, checks))
            self.assertTrue(core.shows(view, [dict(shows='Green bag $19')]))
            self.assertTrue(core.shows(view, [dict(gone='Green bag')]))
            core.pressed = object()
            self.assertTrue(core.shows(view, checks))
            core.search_press = core.pressed
            self.assertFalse(core.shows(view, checks))
            core.mate.part.mode = 'write'
            self.assertTrue(core.shows(view, checks))

    def test_model_turn_ends_at_look_and_memory_keeps_no_unseen_tail(self):
        class Answer(crew.brain.OpenBrain):
            def __init__(self):
                self.talk, self.asking, self.dropped, self.keeps = [], True, False, True
            def ask(self, prompt, feed):
                chunk = '{"do":"look"}\n{"do":"click","id":8}\n'
                feed(chunk)
                if not self.dropped:
                    feed('{"do":"click","id":9}\n')
                self.talk.append(dict(role='assistant', content=chunk))
                return dict(text=chunk)
        core = crew.Core(None, Answer(), None)
        core.mate = crew.Mate('A', 'red', None, None)
        core.crew_dispatch = bool
        out = crew.queue.SimpleQueue()
        crew.pilot.TerpPilot.think(core, 'Goal: read', out)
        self.assertEqual(out.get_nowait(), ('step', dict(do='look')))
        self.assertEqual(out.get_nowait(), ('end', 1))
        self.assertTrue(core.brain.dropped)
        self.assertNotIn('click', core.brain.talk[-1]['content'])

    def test_replay_uses_observed_controls_and_fresh_unique_results(self):
        items = ['Kugel', 'Tinte']
        first = dict(do='set', id=7, value=items[0])
        for surprise in ('', 'enter', 'wrong', 'duplicate', 'redirect', 'dialog', 'failed', 'moved', 'changed', 'order', 'old'):
            with self.subTest(surprise=surprise):
                page = Box(value_of=lambda r: r.get('live', r['value']), url='https://shop.example/',
                           labels=['Kugel 12 €'] if surprise == 'old' else ['Katalog'],
                           rows={7: dict(role='Edit', label='Was fehlt?', value='', at=(12, 23, 70, 45), focused=True),
                                 3: dict(role='Button', label='Los', at=(73, 23, 120, 45))})
                self.assertIsNone(crew.Searches.learn(page, first, items, 'Kugel'))
                self.assertIsNone(crew.Searches.learn(page, first, items, 'Kugel, Tintenfass'))
                series = crew.Searches.learn(page, first, items, 'Kugel, Tinte')
                series.step(page, first, surprise != 'failed')
                page.rows[7]['value'] = 'Kugel'
                submit = dict(do='key', keys='enter') if surprise == 'enter' else dict(do='click', id=3)
                series.step(page, submit, True)
                page.labels = ['1 / 18', 'Kugel XL 18 €', 'Kugel 12 €']
                if surprise == 'wrong':
                    page.labels.pop()
                if surprise == 'duplicate':
                    page.labels.append('Kugel 13 €')
                if surprise == 'redirect':
                    page.url += 'elsewhere'
                if surprise == 'dialog':
                    page.rows[10] = dict(role='Dialog')
                if surprise == 'order':
                    page.rows[3]['label'] = 'Buy'
                if surprise == 'moved':
                    page.rows[7]['at'] = (80, 23, 120, 45)
                batch = series.next(page)
                if surprise not in ('', 'enter', 'changed'):
                    self.assertIsNone(batch)
                    self.assertTrue(series.disabled)
                    continue
                self.assertEqual(series.found, {'Kugel': '12 €'})
                edit, click, look = batch
                self.assertEqual(edit, dict(do='set', id=7, value='Tinte'))
                self.assertEqual(click, submit)
                self.assertTrue(series.allows(page, edit))
                series.step(page, edit, True)
                self.assertFalse(series.allows(page, click))
                page.rows[7]['live'] = 'Tinte'
                if surprise == 'changed':
                    page.rows[3]['label'] = 'Submit order'
                self.assertEqual(series.allows(page, click), surprise != 'changed')
                if surprise == 'enter':
                    page.rows[7]['focused'] = False
                    self.assertFalse(series.allows(page, click))

    def test_duplicate_model_lookup_is_not_a_second_dispatch(self):
        page = Box(url='https://example.org/', labels=['Results'],
                   rows={7: dict(role='Edit', value='', at=(10, 10, 100, 40))})
        first = dict(do='set', id=7, value='Red')
        series = crew.Searches.learn(page, first, ['Red', 'Blue', 'Blue', 'Green'], 'Red, Blue and Green')
        self.assertEqual(series.items, ['Red', 'Blue', 'Green'])
        self.assertIsNone(crew.Searches.learn(page, first, ['Red', 'Red'], 'Red'))
        self.assertIsNone(crew.Searches.learn(page, first, ['Red', 'Blue', 'blue'], 'Red Blue blue'))

    def test_web_form_remount_binds_new_runtime_numbers_only_after_a_new_answer(self):
        for change in ('', 'id', 'moved', 'duplicate', 'old'):
            with self.subTest(change=change):
                def controls(i):
                    return {i: dict(web=True, role='Edit', hint='topic', label='Was?', value='Kugel', at=(8, 8, 42, 22)),
                            i+1: dict(web=True, role='Button', hint='go', label='Los', at=(44, 8, 82, 22))}
                page = Box(url='https://example.org/', labels=['Kugel 12 €'], rows=controls(3))
                first = dict(do='set', id=3, value='Kugel')
                series = crew.Searches.learn(page, first, ['Kugel', 'Tinte'], 'Kugel, Tinte')
                series.step(page, first, True)
                self.assertIsNone(series.next(page))
                series.step(page, dict(do='click', id=4), True)
                page.rows = controls(42)
                page.labels = ['Tabelle', 'Kugel 12 €' if change == 'old' else 'Für Kugel: Kugel 12 € - 1 Tag']
                if change == 'id':
                    page.rows[43]['hint'] = 'commit'
                if change == 'moved':
                    page.rows[43]['at'] = (40, 8, 78, 22)
                if change == 'duplicate':
                    page.labels.append('Kugel 16 €')
                result = series.next(page)
                if change:
                    self.assertIsNone(result)
                else:
                    self.assertEqual(result[:2], (dict(do='set', id=42, value='Tinte'), dict(do='click', id=43)))

    def test_repeat_keeps_non_numeric_observations_for_the_model(self):
        self.assertEqual(crew.crewmind.listing('紫', ['青: なし', '紫: 在庫あり']), '在庫あり')
        self.assertFalse(crew.crewmind.listing('紫', ['紫: 在庫あり', '紫: 12 €']))
        self.assertFalse(crew.crewmind.listing('紫', ['紫', '紫']))
        self.assertFalse(crew.crewmind.listing('紫', ['紫', 'Weiter']))

    def test_a_refusal_without_a_write_cannot_be_a_success(self):
        with Practice(2, 'normal', 0).use() as p:
            part = p.plan.parts[0]
            part.mode, part.fields, part.gives = 'write', ['result'], 'row'
            ordinary = p.run
            def work(core, goal, window, turns, desktop):
                if core.mate.part is part:
                    return dict(status='done', say='I cannot edit the document.')
                return ordinary(core, goal, window, turns, desktop)
            p.run = work
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(job.done.wait(3), p.logs)
            self.assertNotIn(part.id, job.claims)
            self.assertIn(part.title, job.result['failed'])
            self.assertEqual(p.values, {2: 'Orchid 2'})

    def test_distinct_archive_targets_require_one_unambiguous_selection(self):
        rows = {1: dict(role='ListItem', selected=True, label='(unread) Team: Meeting'),
                2: dict(role='ListItem', selected=False, label='Club: Invite')}
        press = Box(rows=rows)
        first = crew.selected_item('archive', press)
        self.assertTrue(first)
        rows[1]['label'] = 'Team: Meeting'
        self.assertEqual(crew.selected_item('archive', press), first)
        rows[2]['selected'] = True
        self.assertIsNone(crew.selected_item('archive', press))
        rows[1]['selected'] = False
        self.assertNotEqual(crew.selected_item('archive', press), first)
        self.assertIsNone(crew.selected_item('send', press))
        rows[2]['label'] = '(unread) Team: Meeting'
        self.assertIsNone(crew.selected_item('archive', press))

    def test_stop_one_says_which_and_all_counts_only_confirmed_steps(self):
        with Practice(2, 'one', 2).use() as p:
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(p.entered.wait(2))
            until(lambda: '2' in job.claims)
            p.c.stop('Blue')
            p.go.set()
            self.assertTrue(job.done.wait(2))
            self.assertIn('Stopped, as you said: Practice 1', job.speech)
            self.assertNotIn('Not verified', job.speech)
            self.assertEqual(job.stop_summary(), 'Stopped. 1 step had already run.')

    def test_lost_window_does_not_swallow_report_or_other_undo(self):
        with Practice(2, 'normal', 0).use() as p:
            ordinary = p.run
            def work(core, *args):
                result = ordinary(core, *args)
                if core.mate.part.id == '1':
                    core.window = None
                    return dict(status='failed')
                return result
            p.run = work
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(job.done.wait(3))
            self.assertEqual([m['status'] for m in p.s.pushed if m['t'] == 'result'], ['unverified'])
            self.assertEqual([d.said for d in p.s.terppilot.past.done], ['Practice 2'])
    def test_mouse_line_requires_measurement_and_an_untouched_front(self):
        for turns, injected, ready, expected in ((0, False, True, 0), (1, False, True, 1),
                                                 (0, True, True, None), (0, False, False, None)):
            with self.subTest(turns=turns, injected=injected, ready=ready), Practice(2, 'new', 4).use() as p:
                watch = Box(ready=ready, error='', moves=0, keys=0, injected=False, events={})
                p.table.turns = 15
                p.table.desk = Box(count_input=lambda: contextlib.nullcontext(watch))
                job = p.c.start(p.goal, p.plan)
                self.assertTrue(p.entered.wait(2))
                p.table.turns += turns
                watch.moves, watch.keys, watch.injected = 9, 2, injected
                p.go.set()
                self.assertTrue(job.done.wait(2))
                end = next(m for m in p.s.pushed if m['t'] == 'crew' and m.get('over'))
                self.assertEqual(end.get('touched'), expected)
                self.assertEqual(end.get('activity'), dict(moves=9, keys=2, front=turns) if ready else None)

    def test_partial_form_after_driver_loss_continues_from_readback(self):
        with Practice(2, 'normal', 0).use() as p:
            ordinary = p.run
            seen = []
            def work(core, order, window, turns, desktop):
                if core.mate.part.id == '1':
                    seen.append(window.text)
                    if core.mate.attempt == 1:
                        core.crew_dispatch(dict(do='set', id=9, value='North'), window, dict(role='Edit', label='Town'))
                        p.values[1] = 'North'
                        raise RuntimeError('driver exited between fields')
                return ordinary(core, order, window, turns, desktop)
            p.run = work
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(job.done.wait(3), p.logs)
            self.assertEqual(seen, ['', 'North'])
            self.assertEqual(p.values, {1: 'Orchid 1', 2: 'Orchid 2'})
            self.assertEqual(job.result['failed'], [])

    def test_invitation_wording_cannot_bypass_normal_credential_guard(self):
        with Practice(2, 'normal', 0).use() as p:
            p.s.crew_mode = 'auto'
            lead = 'In Practice 1, send a mail to club@example.test, subject Invitation: '
            rest = ' In Practice 2, update the notice.'
            with patch.object(app.parts, 'now', return_value={'brain': {'use': 'api'}}):
                for private in ('Your verification code 4192.', 'My password is bluejay.', 'My login. Code 4192.',
                                'Code 4192. My PIN is 9842.', 'Use this code 4192 to sign in.'):
                    self.assertIsNone(p.s.start_crew(lead + private + rest, p.s.epoch), private)
                    self.assertFalse(p.effects)
                self.assertIsNone(p.s.start_crew(lead + 'Come on May 19. Code 4192.' + rest, p.s.epoch))
                self.assertFalse(p.effects)

    def test_named_writes_start_without_the_leads_desktop(self):
        with Practice(2, 'normal', 0).use() as p:
            p.s.crew_mode = 'auto'
            goal = 'In Practice 1, update the address. In Practice 2, update the number.'
            p.private.add(2)
            with patch.object(p.s.desktop, 'windows', side_effect=AssertionError('unneeded lead discovery')), \
                    patch.object(app.parts, 'now', return_value={'brain': {'use': 'online'}}):
                launched = p.s.start_crew(goal, p.s.epoch)
                self.assertEqual(launched['status'], 'working')
                self.assertTrue(p.s.crew.job.done.wait(2))
                self.assertEqual(p.values, {1: 'Orchid 1'})

    def test_lost_reply_and_closed_target_still_report_attempt(self):
        with Practice(2, 'normal', 0).use() as p:
            part = p.plan.parts[0]
            part.mode, part.fields, part.order = 'write', ['result'], 'In Mail, send the note.'
            ordinary = p.run
            def work(core, goal, window, turns, desktop):
                if core.mate.part is not part:
                    return ordinary(core, goal, window, turns, desktop)
                core.crew_dispatch(dict(do='click', id=1), window, dict(role='Button', label='Send'), approved=True)
                p.closed.add(1)
                raise RuntimeError('closed on send')
            p.run = work
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(job.done.wait(2), p.logs)
            self.assertIn('Send attempted', job.speech)
            self.assertNotIn('1', job.claims)
            self.assertEqual(len(job.actions['1']), 1)

    def test_effect_receipts_require_the_right_record_and_a_new_copy(self):
        def press(key, row, labels, *, chat=False, sent='ciao', already=()):
            initial = {1: dict(role='Button', label='Send', id=1),
                       2: dict(role='Edit', label='Message' if chat else 'To', value=sent, id=2)}
            w = Box(at=dict(window_id=1), title='Mail', rows=initial, text='Mail', labels=list(already),
                    body=list(initial.values()), tap=True, url='https://example.test/mail')
            p = crew.proof.Press(dict(do='click', id=1), 'Send' if chat else 'Submit', w,
                                 [dict(do='set', id=2, value=sent)])
            w.rows = {**initial, 2: dict(initial[2], value='')}
            w.body = [*w.rows.values(), *(dict(role='Text', label=t, id=i) for i, t in enumerate(labels, 3))]
            a = dict(kind=key, acknowledged=True, status='unproven')
            mate = Box(receipt=(a, p, None), core=Box(pressed=p))
            crew.receipt(mate, w)
            self.assertEqual(a['status'], row, (key, labels))

        address = 'jules@example.test'
        press('send', 'done', ['Sent: ' + address + ': Subject'], sent=address)
        press('send', 'unproven', ['Sent: other@example.test'], sent=address, already=['other@example.test'])
        press('send', 'unproven', ['Sent: ' + address], sent=address, already=['Sent: ' + address])
        press('send', 'unproven', ['Sent to Jules'], chat=True, already=['Jules'])
        press('send', 'done', ['Sent to Jules', 'Me: hello there'], chat=True, sent='hello there', already=['Jules'])
        press('send', 'unproven', ['Sent to Jules', 'Me: hello there', 'Sending...'], chat=True, sent='hello there', already=['Jules'])
        press('press', 'done', ['Entry recorded', '10:03 ciao'])
        press('press', 'unproven', ['Entry recorded', '10:03 other'])

    def test_a_status_box_of_the_program_itself_is_read_too(self):
        """Vault Desk writes "Entry recorded" as the value of a box, and the line in its list says which."""
        def press(status, said, line, before='Ready', twin=False):
            rows = {8: dict(role='Button', label='Submit'), 9: dict(role='Edit', label='Note', value=''),
                    12: dict(role='Edit', label='Status', value=before), **({13: dict(role='Edit', label='Status', value='')} if twin else {})}
            w = Box(at=dict(window_id=1), title='Vault Desk', rows=rows, text='', labels=[])
            p = crew.proof.Press(dict(do='click', id=8), 'Submit', w, [dict(do='set', id=9, value='key 7029 handed to pavel')])
            w.rows = {8: dict(role='ListItem', label=line), 9: rows[8], 10: rows[9], 13: dict(rows[12], value=said), **({14: rows[13]} if twin else {})}
            a = dict(kind='press', acknowledged=True, status='unproven')
            crew.receipt(Box(receipt=(a, p, None), core=Box(pressed=p)), w)
            self.assertEqual(a['status'], status, (said, line, before))
        press('done', 'Entry recorded', '09:03  key 7029 handed to pavel')
        press('unproven', 'Entry recorded', '09:03  key 1111 handed to dario')
        press('unproven', 'Entry recorded', '09:03  key 7029 handed to pavel', before='Entry recorded')
        press('unproven', 'Entry recorded', '09:03  key 7029 handed to pavel', twin=True)
        press('unproven', 'Rejected: use a real mouse click in front', '09:02  Keys returned')

    def test_acknowledged_send_without_copy_is_not_done_or_safe_to_replay(self):
        with Practice(2, 'normal', 0).use() as p:
            part = p.plan.parts[0]
            part.mode, part.fields, part.order = 'write', ['result'], 'In Mail, send the note.'
            ordinary = p.run
            def work(core, goal, window, turns, desktop):
                if core.mate.part is not part:
                    return ordinary(core, goal, window, turns, desktop)
                step = dict(do='click', id=1)
                core.crew_dispatch(step, window, dict(role='Button', label='Send'), approved=True)
                core.emit('step', step=step, ok=True, ms=1)
                return dict(status='done', say='Sent and delivered.')
            p.run = work
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(job.done.wait(2), p.logs)
            self.assertIn('Send pressed', job.speech)
            self.assertNotIn('Sent', job.speech)
            self.assertNotIn('1', job.claims)
            self.assertIn('maybe', job.ledger['1'][0])
            self.assertTrue(job.actions['1'][0]['approved'])

    def test_dialog_is_not_a_send_receipt_or_permission_to_answer(self):
        with Practice(2, 'normal', 0).use() as p:
            part = p.plan.parts[0]
            part.mode, part.fields, part.order = 'write', ['result'], 'In Mail, send the note.'
            ordinary = p.run
            def work(core, goal, window, turns, desktop):
                if core.mate.part is not part:
                    return ordinary(core, goal, window, turns, desktop)
                step = dict(do='click', id=1)
                core.crew_dispatch(step, window, dict(role='Button', label='Send'), approved=True)
                core.emit('step', step=step, ok=True, ms=1)
                return dict(status='done', say='Sent.')
            p.run = work
            with patch.object(native, 'popups', return_value=[3]), patch.object(native, 'home', return_value=1):
                job = p.c.start(p.goal, p.plan)
                self.assertTrue(job.done.wait(2))
            self.assertIn('dialog', job.speech)
            self.assertNotIn('Sent', job.speech)
            self.assertEqual(len(job.ledger['1']), 1)

    def test_stream_works_before_last_token_and_never_falls_back(self):
        for broken in (False, True):
            with self.subTest(broken=broken), Practice(2, 'normal', 0).use() as p:
                def decide(goal, windows, advice, limits):
                    if callback := limits.get('on_part'):
                        callback(p.plan.parts[0])
                        p.go.wait(3)
                        if broken:
                            raise crewmind.IncompletePlan(p.plan.parts[:1])
                    return p.plan

                p.s.crew_mode = 'auto'
                with patch.object(crewmind, 'plan', side_effect=decide), \
                        patch.object(app.parts, 'now', return_value={'brain': {'use': 'local'}}):
                    result = p.s.start_crew(p.goal, p.s.epoch)
                    self.assertEqual(result['status'], 'working')
                    self.assertTrue(p.entered.wait(1), p.logs)
                    job = p.s.crew.job
                    self.assertEqual(list(job.rows), ['1'])
                    self.assertTrue(job.provisional)
                    p.go.set()
                    self.assertTrue(job.done.wait(2), p.logs)
                    self.assertEqual(sorted(p.values), [1] if broken else [1, 2])
                    self.assertEqual(len(p.effects), len(p.values))
                    self.assertEqual(bool(job.result['failed']), broken)

    def test_dispatched_send_survives_lost_reply_but_not_as_a_value(self):
        with Practice(3, 'normal', 0).use() as p:
            first, second, last = p.plan.parts
            for row, app_name in zip(p.rows, ('mail.exe', 'calendar.exe', 'sheet.exe')):
                row['app_name'] = app_name
            first.mode, first.fields, first.order = 'write', ['result'], 'In Mail, send the note.'
            second.mode, second.needs, second.order = 'write', ['1'], 'In Calendar, add tomorrow’s visit.'
            last.needs, last.order = ['1'], 'Copy the result into the sheet.'
            p.goal = ' '.join(part.order for part in p.plan.parts)
            ordinary = p.run
            def work(core, goal, window, turns, desktop):
                if core.mate.part is first:
                    core.crew_dispatch(dict(do='click', id=1), window, dict(role='Button', label='Send'))
                    p.effects.append('send')
                    raise RuntimeError('lost receipt')
                return ordinary(core, goal, window, turns, desktop)
            p.run = work
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(job.done.wait(2), p.logs)
            self.assertEqual(p.effects.count('send'), 1)
            self.assertIn(2, p.values, (p.logs, job.speech))
            self.assertNotIn(3, p.values)
            self.assertIn('1', job.result['unproven'])
            self.assertNotIn('1', job.result['results'])
            self.assertNotIn('no copy', p.calls[-1][6])
            self.assertIn('Send attempted', job.speech)

    def test_stop_acknowledges_the_job_that_obeyed_before_the_lock(self):
        with Practice(1, 'plain', 0).use() as p:
            p.c.job = job = crew.Job(p.c, p.goal, p.plan)
            signal = job.off.set
            def finish():
                signal()
                job.done.set()
            with patch.object(job.off, 'set', finish):
                self.assertTrue(p.c.stop())
                self.assertFalse(p.c.stop())

    def test_stop_does_not_wait_for_worker_start(self):
        with Practice(2, 'normal', 0).use() as p:
            original = threading.Thread.start
            def slow(thread):
                if thread.name == 'Crew Blue':
                    p.entered.set()
                    p.go.wait(1)
                return original(thread)
            with patch.object(threading.Thread, 'start', slow):
                job = p.c.start(p.goal, p.plan)
                self.assertTrue(p.entered.wait(1))
                start = time.monotonic()
                p.c.stop()
                p.go.set()
                self.assertLess(time.monotonic() - start, .1)
                self.assertTrue(job.done.wait(2), p.logs)
                self.assertFalse(p.effects)


class Parallel(unittest.TestCase):
    def test_editor_write_needs_one_document_named_by_owner(self):
        for n in (2, 3, 4):
            for index in (0, n - 1):
                for personal in ('*Letter to Edda.txt', '*Untitled', 'Presents.txt'):
                    with self.subTest(n=n, index=index, personal=personal), Practice(n, 'normal', 0).use() as p:
                        own = p.rows[index]
                        output = p.rows[0 if index else -1]
                        own['title'] = personal + ' - Notepad'
                        own['minimized'] = bool(index)
                        output['title'] = 'Presents.txt - Notepad'
                        p.s.desktop.front = own['window_id']
                        p.values[own['window_id']] = 'My personal letter'
                        p.values[output['window_id']] = 'Name\tCount'
                        part = p.plan.parts[0]
                        part.mode, part.fields = 'write', ['result']
                        part.order = 'Owner text: Fill the table in Notepad.'
                        part.where = str(own['window_id'])  # a model ID is not permission
                        job = p.c.start('Fill the table in Notepad.', crewmind.Plan([part], 'results'))
                        self.assertTrue(job.done.wait(2), p.logs)
                        self.assertEqual(p.values[own['window_id']], 'My personal letter')
                        self.assertEqual(p.values[output['window_id']], 'Name\tCount')
                        self.assertIn('Which', job.speech)
                        part.where = 'Notepad'
                        goal = 'Fill Presents.txt in Notepad.' if index else 'Fill the Presents list in Notepad.'
                        job = p.c.start(goal, crewmind.Plan([part], 'results'))
                        self.assertTrue(job.done.wait(2), p.logs)
                        self.assertEqual(p.values[own['window_id']], 'My personal letter')
                        self.assertEqual(p.values[output['window_id']],
                                         'Name\tCount' if personal == 'Presents.txt' else 'Orchid 1', p.logs)

    def test_no_existing_notepad_by_elimination_or_after_a_tab_change(self):
        for named in (False, True):
            with self.subTest(named=named), Practice(1, 'new', 0).use() as p:
                p.rows[0]['title'] = 'Notes.txt - Notepad'
                p.plan.parts[0].mode = 'write'
                job = p.c.start('Fill Notes.txt.' if named else 'Fill the note in Notepad.', p.plan)
                if named:
                    self.assertTrue(p.entered.wait(1), p.logs)
                    p.rows[0]['title'] = '*Other.txt - Notepad'
                    p.go.set()
                self.assertTrue(job.done.wait(2), p.logs)
                self.assertFalse(p.effects)
                self.assertIn('Which', job.speech)

    def test_archive_binds_the_selected_message_not_the_common_addressee(self):
        with Practice(1, 'plain', 0).use() as p:
            p.c.job = job = crew.Job(p.c, p.goal, p.plan)
            mate = crew.Mate('Blue', 'blue', p.plan.parts[0], None)
            mate.core = Box(check=lambda: None, owed={})
            window = p.at(p.rows[0])
            window.rows = {1: dict(role='Edit', label='To', value='Circle'),
                           2: dict(role='Edit', label='Body', value='Invitation'),
                           3: dict(role='ListItem', label='(unread) Circle: July', selected=True),
                           4: dict(role='ListItem', label='Circle: August', selected=False)}
            def archive():
                job.journal(mate, window, dict(do='click', id=5), dict(label='Archive'),
                            'archive', True, Box(rows=window.rows), None)
            archive()
            window.rows[3]['selected'], window.rows[4]['selected'] = False, True
            archive()
            window.rows[3].update(selected=True, label='(read) Circle: July')
            window.rows[4]['selected'] = False
            window.rows[2]['value'] = 'Unrelated new preview'
            with self.assertRaises(crew.pilot.Stop):
                archive()
            window.rows[4]['selected'] = True
            with self.assertRaises(crew.pilot.Stop):
                archive()
            self.assertEqual(len(job.actions['1']), 2)

    def test_approved_recovery_cannot_dispatch_an_effect_twice(self):
        with Practice(2, 'plain', 0).use() as p:
            rng = random.Random(3051)
            for seed in range(500):
                job = crew.Job(p.c, p.goal, p.plan)
                p.c.job = job
                first, follow = p.plan.parts
                worker = crew.Mate('Blue', 'blue', first, None)
                lead = crew.Mate('Lead', 'coral', follow, None)
                worker.core = Box(check=lambda: None, owed={})
                lead.core = crew.LeadCore(None, None, None)
                lead.core.check = lambda: None
                lead.core.job, lead.core.mate = job, lead
                follow.mode = 'write'
                job.result = dict(results={}, failed=[follow.title])
                kind = rng.choice(('send', 'buy', 'press', 'post'))
                cut = rng.choice(('before', 'dispatching', 'unproven', 'done'))
                window = p.at(p.rows[0])
                window.rows = {1: dict(role='Edit', label='To', value='a@example.test'),
                               2: dict(role='Edit', label='Body', value='Return at noon')}
                def fire(mate):
                    job.journal(mate, window, dict(do='click', id=4), dict(label='Submit'),
                                kind, True, None, None)
                if cut != 'before':
                    fire(worker)
                    job.actions[first.id][-1]['status'] = cut
                    # A new composer, control ids and even a fresh approval
                    # must not let the lead submit the same message twice.
                    window.at = dict(window_id=2, pid=102)
                    window.rows = {n+10: r for n, r in window.rows.items()}
                    with self.assertRaises(crew.pilot.Stop, msg=(seed, 'before another card')):
                        lead.core.risk(dict(do='key', keys='enter'), window)
                    with self.assertRaises(crew.pilot.Stop, msg=(seed, cut, kind)):
                        fire(lead)
                else:
                    fire(lead)
                self.assertEqual(sum(map(len, job.actions.values())), 1)
                window.rows[next(iter(window.rows))]['value'] = 'b@example.test'
                fire(lead)
                self.assertEqual(sum(map(len, job.actions.values())), 2)

    def test_worker_loss_at_send_boundary_never_repeats(self):
        for failure in ('driver', 'stalled', 'slow'):
            for cut in ('before', 'at', 'after'):
                with self.subTest(failure=failure, cut=cut), Practice(1, 'normal', 0).use() as p:
                    part = p.plan.parts[0]
                    part.mode, part.order, part.fields = 'write', 'Send the message.', ['result']
                    def run(core, goal, window, turns, desktop):
                        def interrupt(phase):
                            if phase != cut or core.mate.attempt != 1:
                                return
                            if failure == 'driver':
                                raise RuntimeError('driver died')
                            p.entered.set()
                            if not p.go.wait(3):
                                raise AssertionError('worker was not released')
                            core.check()
                        step = dict(do='click', id=1)
                        interrupt('before')
                        core.crew_dispatch(step, window, dict(role='Button', label='Send'), approved=True)
                        interrupt('at')
                        p.effects.append('send')
                        interrupt('after')
                        core.emit('step', step=step, ok=True, ms=1)
                        return dict(status='done', say='Sent.')
                    p.run = run
                    job = p.c.start(p.goal, p.plan)
                    try:
                        if failure != 'driver':
                            self.assertTrue(p.entered.wait(1))
                        if failure == 'stalled':
                            first = job.running['1']
                            first.last -= 61
                            job.wake.set()
                            self.assertTrue(first.off.wait(1))
                    finally:
                        p.go.set()
                    self.assertTrue(job.done.wait(3), p.logs)
                    self.assertEqual(len(job.actions['1']), 1, p.logs)
                    self.assertEqual(len(p.effects), int(failure == 'slow' or cut != 'at'), p.logs)
                    self.assertNotIn('1', job.claims)

    def test_sibling_holding_the_same_window_is_not_a_failed_part(self):
        with Practice(2, 'hold', 0).use() as p:
            p.plan.parts[1].where = p.plan.parts[0].where
            job = p.c.start(p.goal, p.plan)
            try:
                self.assertTrue(p.entered.wait(1))
                self.assertEqual(job.rows['2'].state, 'waiting')
            finally:
                p.go.set()
            self.assertTrue(job.done.wait(2), p.logs)
            self.assertEqual([i for i, *_ in p.calls], [1, 2], p.logs)

    def test_lead_recovery_respects_declines_stop_and_dispatch_history(self):
        with Practice(2, 'lies', 0).use() as p:
            job = crew.Job(p.c, p.goal, p.plan)
            p.c.job = job
            job.result = dict(failed=['Practice 1'], results={})
            job.rows['1'].state = 'failed'
            job.ledger['1'].append(dict(step='click', maybe='Send', hwnd=1))
            job.notes['1'] = dict(answer='untrusted', reading='Reference 67')
            self.assertEqual(job.recovery_key(), '1')
            transfer = job.handoff()
            self.assertIn('Reference 67', transfer)
            self.assertIn('Send', transfer)
            lead = Box(core=crew.LeadCore(None, None, None))
            with self.assertRaises(crew.pilot.Stop):
                job.guard(lead, p.at(p.rows[1]), 'send')
            self.assertFalse(job.guard(lead, p.at(p.rows[1]), 'save'))
            job.decline('2')
            self.assertIsNone(job.recovery_key())
            job.declined.clear()
            job.off.set()
            self.assertIsNone(job.recovery_key())

    def test_lead_takes_destination_lease_on_silent_and_cached_switch(self):
        with Practice(2, 'plain', 0).use() as p:
            view = crew.LeadView(None, None, {1: 101, 2: 102}, None)
            view.windows = lambda age=2: [r for r in p.rows if r['window_id'] not in p.closed]
            view.numbers, view.front, view.at = {1: 5, 2: 8}, 1, p.at
            p.table.take = lambda owner, key, **kw: p.table.held.update({owner: key})
            p.table.look = p.table.give_back = lambda: None
            cached = p.at(p.rows[0])
            with patch.object(native.u, 'IsIconic', return_value=False):
                self.assertEqual(view.view(8, False).at['window_id'], 2)
                self.assertEqual((view.front, p.table.held.get(None)), (2, ('window', 2)))
                p.values[1] = 'New after preview'
                window = view.resume_window(cached)
                self.assertEqual((view.front, p.table.held.get(None)), (1, ('window', 1)))
                self.assertEqual(window.text, 'New after preview')
                p.closed.add(1)
                with self.assertRaises(crew.pilot.Stop):
                    view.resume_window(cached)
                p.closed.clear()
                p.rows[0]['pid'] = 201
                with self.assertRaises(crew.pilot.Stop):
                    view.resume_window(cached)

    def test_lead_begins_in_the_unique_requested_note_without_choosing_between_two(self):
        with Practice(2, 'plain', 0).use() as p:
            p.rows[0]['app_name'] = 'browser.exe'
            view = crew.LeadView(None, None, {1: 101, 2: 102}, None)
            view.shy = lambda hwnd: hwnd in p.private
            notebook = crew.across.Across(Box(desktop=view))
            pick = lambda: view.starting_window(notebook, ('notepad.exe',), p.rows, 1)
            self.assertEqual(pick(), 2)
            p.private.add(2)
            self.assertEqual(pick(), 1)
            p.private.clear()
            p.rows.append(dict(p.rows[1], window_id=3))
            self.assertEqual(pick(), 1)

    def test_lead_uses_only_a_named_open_output_not_another_note(self):
        with Practice(2, 'plain', 0).use() as p:
            view = crew.LeadView(None, None, {1: 101, 2: 102}, None)
            view.shy = lambda hwnd: hwnd in p.private
            notebook = crew.across.Across(Box(desktop=view))
            p.rows[0]['title'] = 'My letter.txt - Notepad'
            p.rows[1]['title'] = 'Workshop codes.tsv - Notepad'
            def pick(goal):
                return view.starting_window(notebook, ('notepad.exe',), p.rows, 3, goal, [p.plan.parts[1]])
            p.plan.parts[1].where = 'Notepad'
            goal = 'For workshop codes, put the results in Notepad.'
            with patch.object(crew.saves, 'of_title', side_effect=lambda title, pid: title.split(' - ')[0]):
                self.assertEqual(pick(goal), 3)  # read-only tasks cannot infer a note source from titles
                p.plan.parts[1].mode = 'write'
                self.assertEqual(pick(goal), 2)
                self.assertEqual(pick('Put the workshop results in Notepad.'), 3)
                self.assertEqual(pick('Put my letter and workshop codes in Notepad.'), 3)
                p.private.add(2)
                self.assertEqual(pick(goal), 3)

    def test_lead_does_not_accept_a_model_only_success_for_missing_output(self):
        with Practice(2, 'plain', 0).use() as p:
            job = crew.Job(p.c, p.goal, p.plan)
            job.result = dict(failed=['Practice 1'], results={'2': 'Orchid 2'})
            job.plan.parts[0].mode = 'write'
            job.targets['1'] = (1, 101)
            self.assertNotIn(job.plan.parts[1].order, job.remaining())
            self.assertIn(job.plan.parts[0].order, job.remaining())
            self.assertFalse(job.output_proved({}, []))
            self.assertFalse(job.output_proved({2: 'Orchid 1'}, []))
            self.assertTrue(job.output_proved({1: 'Orchid 1'}, []))
            job.actions['1'] = [dict(kind='send', status='unproven', dispatched=True)]
            self.assertFalse(job.output_proved({1: 'Orchid 1'}, []))

    def test_incomplete_stream_requests_one_continuation_without_replaying_checked_work(self):
        with Practice(2, 'plain', 0).use() as p:
            job = crew.Job(p.c, p.goal, p.plan)
            job.result = dict(failed=['Finish the plan'], results={'1': 'Orchid 1', '2': 'Orchid 2'})
            job.incomplete = job.provisional = True
            self.assertIn(job.recovery_key(), job.rows)
            self.assertIn('Orchid 1', job.handoff())
            job.recovery_ms = 10
            self.assertIsNone(job.recovery_key())

    def exercise(self, n, case, seed=0):
        with Practice(n, case, seed).use() as p:
            c, s = p.c, p.s
            if case == 'private': p.private.add(1)
            if case == 'dependency':
                p.plan.parts[-1].needs.append('1')
                p.private.add(1)
            job = c.start(p.goal, p.plan)
            stopped = set()
            failed = {1} if case in ('private', 'down', 'lies', 'close', 'dependency') else set()
            delay = None
            if case in ('one', 'all', 'lock', 'end', 'close', 'new', 'stuck', 'hold'):
                self.assertTrue(p.entered.wait(2), (case, p.logs))
                if case in ('one', 'all'):
                    start = time.perf_counter()
                    self.assertTrue(c.stop('Blue' if case == 'one' else None))
                    delay = (time.perf_counter() - start) * 1000
                    stopped = {int(r.id) for r in c.status() if r.state == 'stopped'}
                    self.assertIn(1, stopped)
                elif case == 'lock':
                    p.locked = True
                    job.wake.set()
                    self.assertTrue(job.off.wait(1))
                elif case == 'end':
                    s.state = 'live'
                    s.voice.hang_up = s.shut = s.no_head = lambda: None
                    with patch.object(app.spare_voice, 'over'), patch.object(app.meter, 'book'), patch.object(s, 'drop_speech'):
                        s.finish('owner left', kept=True)
                    self.assertTrue(job.off.is_set())
                elif case == 'close': p.closed.add(1)
                elif case == 'new':
                    self.assertIn('Blue', c.answer())
                    with patch.object(app.words, 'crew_order', lambda *a: None, create=True):
                        request = s.typed('Open Calculator', None, None, None, None)
                    self.assertEqual(request.asks[0], 'Open Calculator')
                    self.assertFalse(s.crew_candidate(p.goal))
                    self.assertIs(s.terppilot, job.owner)
                    self.assertFalse(job.done.is_set())
                elif case == 'stuck':
                    job.running['1'].last -= 61
                    job.wake.set()
                    until(lambda: any(i == 1 and attempt == 2 for i, attempt, *_ in p.calls))
                elif case == 'hold':
                    c.hold('voice', 'uncertain stop', 1)
                    p.go.set()
                    time.sleep(.01)
                    self.assertNotIn(1, p.values)
                    c.release('voice')
                p.go.set()
            elif case in ('cards', 'cancel card'):
                first = until(lambda: s.pending)
                key = int(first['mate'].part.id)
                self.assertIn(first['mate'].name, first['card']['who'])
                self.assertIn(first['mate'].name, first['question'])
                self.assertIs(first['core'], first['mate'].core)
                self.assertNotIn(key, p.values)
                if n > 2: until(lambda: 3 in p.values)
                token = first['card']['of']
                if case == 'cards':
                    self.assertIsNot(s.verdict(first, 'yes to all'), True)
                    s.terppilot.halted = True   # the ordinary hands stopped, not this mate
                    first['shown'] -= 5
                    s.clicked(True, token)
                else:
                    c.stop(str(key))
                    stopped.add(key)
                second = until(lambda: s.pending is not first and s.pending)
                s.clicked(True, token)
                self.assertFalse(second['done'].is_set())
                s.clicked(False, second['card']['of'])
                stopped.add(int(second['mate'].part.id))
            self.assertTrue(job.done.wait(4), (case, c.status(), p.logs))
            self.assertIsNone(s.crew)
            self.assertIsNone(s.pending)
            self.assertFalse(p.table.held)
            self.assertTrue(all(r.closed for r in p.rooms))
            if case in ('lock', 'end', 'all'):
                self.assertNotIn(1, p.values)
                self.assertTrue(all(r.state in ('done', 'stopped') for r in c.status()), (case, seed, c.status(), p.logs))
            else:
                for row in c.status():
                    i = int(row.id)
                    expected = ('failed' if i in failed else 'stopped' if i in stopped else
                                'blocked' if case == 'dependency' and i == n else 'done')
                    self.assertEqual(row.state, expected, (case, p.logs, c.status()))
                    self.assertEqual(i in p.values, expected == 'done')
                    self.assertEqual(str(i) in job.claims, expected == 'done')
            self.assertEqual(len(p.effects), len(p.values))
            for i, hwnd, lease, gone in p.effects:
                self.assertEqual((hwnd, lease, gone), (i, crew.leases.window(i), False), (case, seed))
                self.assertEqual(len(job.ledger[str(i)]), 1)
                self.assertTrue(any(m.get('k') == 'cursor' and m.get('who') == str(i) and m.get('down')
                                    and (m['x'], m['y']) == (5, 7) for m in s.pushed),
                                (case, seed, i, c.status(), p.logs))
            self.assertEqual(len(s.terppilot.past.done), len(p.effects))
            self.assertTrue(all(d.job == job.number for d in s.terppilot.past.done))
            for col in (2, 3, 4, 5, 7):
                self.assertEqual(len({id(call[col]) for call in p.calls}), len(p.calls))
            for i, attempt, core, brain, hands, view, goal, record in p.calls:
                self.assertEqual((hands.session, view.front, record.goal), (f'crew-{i}', i, goal))
                self.assertIn(p.plan.parts[i-1].order, goal)
                self.assertFalse(any(other.order in goal for other in p.plan.parts if other.id != str(i)))
                self.assertTrue(brain.killed)
            if case in ('crash', 'model', 'driver', 'stuck', 'down'):
                self.assertEqual([a for i, a, *_ in p.calls if i == 1], [1, 2])
            if case == 'lost receipt':
                self.assertEqual(sum(i == 1 for i, *_ in p.calls), 1)
                self.assertGreaterEqual(p.reads.count(1), 2)
            if case == 'private': self.assertNotIn(1, p.reads)
            return delay

    def test_panel_and_overlay(self):
        with Practice(2, 'new', 3).use() as p:
            server = app.Server.__new__(app.Server)
            overlay, panel, bar = [], [], []
            class Socket:
                def __init__(self, out): self.out = out
                async def send_json(self, m): self.out.append(m)
            server.session, server.latest = p.s, {}
            server.others, server.socket = {Socket(overlay): 'overlay', Socket(panel): 'panel'}, Socket(bar)
            p.s.desktop.shy = lambda h: True
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(p.entered.wait(2))
            job.look.take = lambda h: 'private picture'
            server.asks(dict(t='crew', do='look', on=True))
            self.assertTrue(job.look.panel)
            until(lambda: '1' in job.look.mates and job.look.mates['1'].row.get('hwnd'))
            job.look.shoot('1', job.look.mates['1'])
            self.assertFalse(job.look.mates['1'].shot)
            until(lambda: any(m.get('k') == 'hold' and m.get('rect') for m in p.s.pushed))
            p.s.desktop.shy = lambda h: False
            with patch.object(native, 'uncover') as uncover:
                server.asks(dict(t='crew', do='show', id='1'))
                uncover.assert_called_once_with(1)
            server.asks(dict(t='crew', do='look', on=False))
            server.asks(dict(t='crew', do='stop', id='1'))
            p.go.set()
            self.assertTrue(job.done.wait(3))
            self.assertEqual(p.values, {2: 'Orchid 2'})
            async def deliver():
                for m in p.s.pushed:
                    if m['t'] in ('crew', 'draw'):
                        await server.send(m)
            asyncio.run(deliver())
            self.assertTrue(server.latest['crew', None]['over'])
            self.assertEqual(panel[-1], bar[-1])
            self.assertNotIn('private picture', str(panel))
            asyncio.run(server.send(dict(t='crew', rows=[dict(id='1', thumb='fresh picture')])))
            self.assertEqual(panel[-1]['rows'][0]['thumb'], 'fresh picture')
            self.assertNotIn('thumb', bar[-1]['rows'][0])
            self.assertNotIn('thumb', server.latest['crew', None]['rows'][0])
            self.assertTrue(any(m['k'] == 'hold' and m.get('seen') == [True] * 4 for m in overlay))
            self.assertTrue(any(m['k'] == 'cursor' and m.get('down') and m.get('room') and 'away' in m and m.get('says') for m in overlay))

    def test_private_after_read_cancels_before_dispatch(self):
        with Practice(1, 'new', 2).use() as p:
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(p.entered.wait(2))
            p.private.add(1)
            p.go.set()
            self.assertTrue(job.done.wait(2))
            self.assertFalse(p.effects)
            self.assertFalse(job.ledger['1'])
            self.assertFalse(job.claims)

    def test_wrong_order_is_repaired_without_calling_the_writer_again(self):
        with tempfile.TemporaryDirectory() as tmp, Practice(2, 'normal', 1).use() as p:
            path = Path(tmp) / 'Report.tsv'
            part = p.plan.parts[1]
            part.mode, part.request, part.needs = 'write', 'Save Report.tsv sorted by Name.', ['1']
            heading = 'Name\tCount'
            p.values[2] = heading
            first = heading + '\nPine\t5\nAspen\t4\n'
            corrected = heading + '\nAspen\t4\nPine\t5\n'
            attempts = []
            def work(core, order, window, turns, desktop):
                if core.mate.part.id == '1':
                    return dict(status='answer', say='Pine 5 and Aspen 4')
                if not attempts:
                    value = first
                    window.rows = {7: dict(role='Document', value=heading)}
                else:
                    queue = crew.queue.SimpleQueue()
                    core.think('repair', queue)
                    results = []
                    while not queue.empty():
                        results.append(queue.get_nowait())
                    attempts.append(results)
                    value = results[0][1]['value']
                core.crew_dispatch(dict(do='set', id=7, value=value), window, window.rows[7])
                attempts.append(value)
                window.rows[7]['value'] = p.values[2] = value
                path.write_text(value, encoding='utf-8')
                core.saves[2] = Box(state='yes', how='disk', file=str(path))
                return dict(status='done', say='Saved.')
            def report(part, say, evidence):
                if part.id == '1':
                    return dict(where='Panel', seen='Aspen | 4\nPine | 5')
                return dict(where=evidence['readings'][-1]['where'], when=evidence['readings'][-1]['when'])
            original = crewmind.judge
            def check(part, claim, proof, brain=None):
                return 'ok' if part.id == '1' else original(part, claim, proof, brain)
            with patch.object(crew.Core, 'run', work), patch.object(crew.saves, 'of_title', return_value=str(path)), \
                    patch.object(crewmind, 'report', report), patch.object(crewmind, 'judge', check), \
                    patch.object(crew.Advice, 'ask', return_value=dict(text='{"ok":true}')), \
                    patch.object(crew.pilot.TerpPilot, 'think', side_effect=AssertionError('writer called twice')):
                job = p.c.start(p.goal, p.plan)
                self.assertTrue(job.done.wait(3))
                self.assertEqual(path.read_text(encoding='utf-8'), corrected, (attempts, p.logs))
                self.assertEqual(attempts[1][1], ('step', dict(do='key', keys='ctrl+s')))
                self.assertIn('2', job.claims, (job.speech, p.logs))

    def test_bad_patch_never_replaces_first_saved_version(self):
        first = 'Name\tCount\nAspen\t40\nFir\t5'
        for proposal, good in [('Name\tCount\nAspen\t4\nFir\t5', True),
                               ('Name\tCount\nAspen\t9\nFir\t5', False),
                               ('Name\tCount\nAspen\t4\nFir\t7', False)]:
            with self.subTest(proposal=proposal), tempfile.TemporaryDirectory() as tmp, Practice(2, 'normal', 1).use() as p:
                path = Path(tmp) / 'results.tsv'
                part = p.plan.parts[1]
                part.mode, part.request, part.needs = 'write', 'Save counts in results.tsv.', ['1']
                p.values[2] = 'Name\tCount'
                attempts = []
                def work(core, order, window, turns, desktop):
                    if core.mate.part.id == '1':
                        return dict(status='answer', say='Aspen 4 and Fir 5')
                    value = proposal if attempts else first
                    attempts.append(value)
                    core.crew_dispatch(dict(do='set', id=1, value=value), window, dict(role='Edit'))
                    p.values[2] = value
                    path.write_text(value, encoding='utf-8')
                    core.saves[2] = Box(state='yes', how='disk', file=str(path))
                    return dict(status='done', say='Saved.')
                def report(part, say, evidence):
                    if part.id == '1':
                        return dict(where='Panel', seen='Aspen | 4\nFir | 5')
                    return dict(where=evidence['readings'][-1]['where'], when=evidence['readings'][-1]['when'])
                original = crewmind.judge
                def check(part, claim, proof, brain=None):
                    if part.id == '1':
                        return 'ok'
                    return original(part, claim, proof, brain)
                with patch.object(crew.Core, 'run', work), patch.object(crew.saves, 'of_title', return_value=str(path)), \
                        patch.object(crewmind, 'report', report), patch.object(crewmind, 'judge', check), \
                        patch.object(crew.Advice, 'ask', return_value=dict(text='{"ok":true}')), \
                        patch.object(crew, 'time', wraps=time) as clock:
                    clock.time.return_value = time.time()
                    job = p.c.start(p.goal, p.plan)
                    self.assertTrue(job.done.wait(3))
                    self.assertEqual(attempts, [first, proposal], p.logs)
                    self.assertEqual(path.read_text(encoding='utf-8'), proposal if good else first)
                    self.assertEqual('2' in job.claims, good, p.logs)
                    if not good:
                        self.assertIn('40', job.speech)

    def test_one_correction_requires_an_unchanged_confirmed_save(self):
        for deny in ('', 'changed', 'lost save', 'again'):
            with self.subTest(deny=deny), tempfile.TemporaryDirectory() as tmp, Practice(1, 'normal', 1).use() as p:
                path = Path(tmp) / 'results.tsv'
                p.rows[0]['title'] = 'results.tsv - Notepad'
                p.goal = 'Save the table in results.tsv.'
                p.plan.parts[0].gives = p.plan.parts[0].mode = 'table'
                orders, checks = [], []
                def write(core, order, window, turns, desktop):
                    orders.append(order)
                    value = 'B\t2\nA\t1' if len(orders) == 1 else 'A\t1\nB\t2'
                    core.crew_dispatch(dict(do='set', id=1, value=value), window, dict(role='Edit'))
                    p.values[1] = value
                    path.write_text(value, encoding='utf-8')
                    core.saves[1] = Box(state='no' if deny == 'lost save' else 'yes', how='disk', file=str(path))
                    return dict(status='done', say='Done.')
                def check(part, claim, proof, brain=None):
                    checks.append(proof.get('file_readback'))
                    proof['reorder'] = True
                    if deny == 'changed':
                        path.write_text('his own work', encoding='utf-8')
                    return 'redo(lowest first)' if len(orders) == 1 or deny == 'again' else 'ok'
                with patch.object(crew.Core, 'run', write), patch.object(crew.saves, 'of_title', return_value=str(path)), \
                        patch.object(crewmind, 'judge', check):
                    job = p.c.start(p.goal, p.plan)
                    self.assertTrue(job.done.wait(3))
                    if deny in ('changed', 'lost save'):
                        self.assertEqual(len(orders), 1)
                    else:
                        self.assertEqual(len(orders), 2)
                        self.assertIn('lowest first', orders[1])
                        self.assertEqual(checks[:2], ['B\t2\nA\t1', 'A\t1\nB\t2'])
                    self.assertEqual(bool(job.claims), not deny)

    def test_recovery_uses_original_window_even_after_title_change(self):
        with Practice(1, 'lost receipt', 4).use() as p:
            p.plan.parts[0].where = 'Practice 1'
            do = p.run
            def edit(*args):
                try:
                    return do(*args)
                finally:
                    p.rows[0]['title'] = 'Edited document'
            p.run = edit
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(job.done.wait(2))
            self.assertEqual(len(p.effects), 1)
            self.assertEqual(p.c.status()[0].state, 'done', p.logs)
            self.assertGreaterEqual(p.reads.count(1), 2)

    def test_planner_refusal_does_not_reissue_the_request(self):
        with Practice(2, 'normal', 3).use() as p, patch.object(app.parts, 'now', lambda: {'brain': {'use': 'local'}}):
            with patch.object(crewmind, 'plan', side_effect=crew.brain.Refused('refused')):
                result = p.s.start_crew(p.goal, p.s.epoch)
            self.assertIsNotNone(result)
            self.assertEqual(result['status'], 'declined')
            self.assertFalse(p.effects)

    def test_scout_assigns_only_verified_items(self):
        goal = 'Compare the prices of eight hotels in Lisbon'
        payload = dict(parts=[dict(order='Find one nightly rate', fields=['name', 'price'], needs=[], mode='read',
                                   where='web', check='Compare the posted amount.')], join='table',
                       list='Find the eight distinct hotel names', count=8)
        names = [f'Hotel {x}' for x in 'ABCDEFGH']
        page = '\n'.join(f'{name} EUR {i+110}' for i, name in enumerate(names))
        for bad in ('', 'list', 'price'):
            with self.subTest(bad=bad), Practice(4, 'normal', 8).use() as p:
                planner = Box(ask=lambda prompt: dict(text=json.dumps(payload)))
                graph = crewmind.plan(goal, brain=planner, limits=dict(slots=4))
                p.values = dict.fromkeys(range(1, 5), page)
                issued = []
                def work(core, order, window, turns, view):
                    if core.mate.part.id == 'index':
                        claim = dict(items=names if bad != 'list' else names[:-1] + ['Invented Inn'])
                    else:
                        items = json.loads(order.splitlines()[-1])['items']
                        issued.append(items)
                        name, = items
                        i = names.index(name)
                        price = f'EUR {i+110}'
                        claim = dict(name=name, price='EUR 777' if bad == 'price' and not i else price, seen=f'{name} {price}')
                    return dict(status='answer', say=json.dumps(claim))
                p.run = work
                job = p.c.start(goal, graph)
                self.assertTrue(job.done.wait(3), p.logs)
                if bad == 'list':
                    self.assertFalse(issued)
                    self.assertFalse(job.claims)
                else:
                    self.assertCountEqual(issued, [[name] for name in names])
                    self.assertEqual(len(job.result['table']), 7 if bad else 8)
                    displayed = next(n['result'] for n in p.s.pushed if n['t'] == 'crew' and n.get('over'))
                    self.assertEqual(displayed['columns'], ['name', 'price'])
                    self.assertNotIn('EUR 777', str(displayed))
                    for name, price in displayed['rows']:
                        self.assertIn(name + ' ' + price, page)

    def test_a_press_that_never_got_its_pause_is_no_attempt(self):
        """It was noted before the window could come to the front. He never paused, so nothing was sent: nothing is said to be pressed, and the lead does not wait for him a second time."""
        for taken_back in (True, False):
            with self.subTest(taken_back=taken_back), Practice(1, 'normal', 3).use() as p:
                part, runs = p.plan.parts[0], []
                part.mode, part.order = 'write', 'In the desk, submit the note.'
                def work(core, goal, window, turns, desktop):
                    runs.append(core.mate.name)
                    press = Box(name='Submit', picks=False, delivery=False, chat=False)
                    core.crew_dispatch(dict(do='click', id=1), window, dict(role='Button', label='Submit'), press=press, approved=True)
                    if taken_back:
                        core.crew_withdraw()
                    core.mate.member = core.mate.member or crew.leases.Member('worker')
                    core.mate.member.no_pause = True
                    return dict(status='stopped', say='')
                p.run = work
                job = p.c.start(p.goal, p.plan)
                self.assertTrue(job.done.wait(3), p.logs)
                if taken_back:
                    self.assertEqual(job.actions['1'], [])
                    self.assertFalse([e for e in job.ledger['1'] if e.get('maybe')])
                    self.assertNotIn('ress', job.speech.split('I needed')[0])
                    self.assertIn('there was no pause', job.speech)
                    self.assertEqual(len(runs), 1)
                else:
                    self.assertEqual(len(job.actions['1']), 1)      # one that nobody took back can have gone through

    def test_wait_for_keyboard_does_not_restart_or_blame_a_stalled_driver(self):
        with Practice(1, 'hold', 77).use() as p:
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(p.entered.wait(1))
            mate = job.running['1']
            member = mate.member = crew.leases.Member('worker')
            member.pause_wait = True
            mate.last -= crew.STUCK + 1
            job.wake.set()
            try:
                job.schedule()
                self.assertEqual(p.c.status()[0].state, 'waiting')
                self.assertIn('keyboard', p.c.status()[0].says)
                self.assertIn('pause', p.c.answer())
                member.no_pause = True
                member.pause_wait = False
            finally:
                p.go.set()
            self.assertTrue(job.done.wait(2))
            self.assertEqual([c[1] for c in p.calls], [1])
            self.assertEqual(p.c.status()[0].state, 'failed')
            self.assertIn('pause', job.speech)
            self.assertFalse(p.effects)

    def test_waves(self):
        with Practice(14, 'normal', 71).use() as p:
            p.plan.width = 3
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(job.done.wait(3))
            self.assertEqual({k: f'Orchid {k}' for k in range(1, 15)}, p.values)
            self.assertEqual(len(job.claims), 14)
            self.assertEqual({call[4].session for call in p.calls}, {'crew-1', 'crew-2', 'crew-3'})
            displays = [notice for notice in p.s.pushed if notice['t'] == 'crew']
            for notice in displays:
                rows = notice['rows']
                self.assertLessEqual(len(rows), 3)
                self.assertEqual(len(rows), len({r['name'] for r in rows}))
            self.assertEqual(displays[-1]['parts'], dict(done=14, of=14))

    def test_routing(self):
        class Over(BaseException): pass
        with Practice(2, 'new', 19).use() as p, patch.object(app.parts, 'now', lambda: {'brain': {'use': 'local'}}):
            s = p.s
            first, second = app.Errand(), app.Errand()
            first.here = second.here = True
            goal = 'Compare the prices of the Lisbon hotels on these pages and put them in the open table'
            for row in p.rows:
                row['app_name'] = 'msedge.exe'
            s.goals, s.wrote, s.rests, s.desktop.current = 0, 0, lambda: None, lambda: None
            jobs = iter([(s.epoch, goal, [], first), (s.epoch, 'Open Calculator', [], second)])
            def take():
                item = next(jobs, None)
                if not item: raise Over()
                return item
            s.jobs.get = take
            requests = []
            def ordinary(text, *a, **kw):
                requests.append((text, bool(s.crew), s.active))
                return dict(status='answer', steps=[], calls=0, say='Here it is.', total_ms=3)
            s.terppilot.run = ordinary
            s.crew_mode = 'off'
            self.assertFalse(s.crew_candidate(goal))
            s.crew_mode = 'auto'
            self.assertTrue(s.crew_candidate(goal))
            self.assertFalse(s.crew_candidate('Manage my sessions while I am away'))
            self.assertFalse(s.crew_candidate('Use my Obsidian notes to answer this'))
            self.assertTrue(s.crew_candidate('Read the readings in A and B, then save the table in Notepad.'))
            with patch.object(crewmind, 'plan', return_value=p.plan) as split, self.assertRaises(Over):
                s.carry_out()
            self.assertEqual(split.call_count, 1)
            self.assertEqual(first.get_nowait()['status'], 'working')
            self.assertEqual(requests, [('Open Calculator', True, 'Open Calculator')])
            self.assertEqual(second.get_nowait()['say'], 'Here it is.')
            self.assertTrue(p.entered.wait(1))
            job = s.crew.job
            p.go.set()
            self.assertTrue(job.done.wait(3))
            self.assertEqual(len(job.claims), 2)

    def test_local_capacity_and_explicit_window(self):
        with Practice(3, 'normal', 5).use() as p:
            setup = app.parts.read(said=dict(brain=dict(use='local', model='tiny:3b')))
            with patch.object(app.parts, 'now', lambda: setup), patch.object(crewmind, 'plan', return_value=None) as plan:
                self.assertIsNone(p.s.start_crew(p.goal, p.s.epoch))
                self.assertIsNone(p.s.start_crew(p.goal, p.s.epoch))
                plan.assert_not_called()
                self.assertEqual(sum(m['t'] == 'note' for m in p.s.pushed), 1)
            setup['brain']['model'] = 'full:27b'
            with patch.object(app.parts, 'now', lambda: setup), patch.object(crewmind, 'plan', return_value=None) as plan:
                p.s.start_crew(p.goal, p.s.epoch)
                limits = plan.call_args.args[-1]
                self.assertFalse(limits['small'])
                self.assertGreaterEqual(limits['slots'], 4)
            p.rows[0]['title'] = 'Lisbon Table.tsv - Notepad'
            p.plan.parts[0].where = 'Lisbon Table.tsv'
            job = p.c.start('Put results in the open Lisbon Table.tsv', p.plan)
            self.assertTrue(job.done.wait(3))
            self.assertIn([1], p.table.named.values())
            self.assertNotIn([2], p.table.named.values())

    def test_ask_mode_decline_is_not_fallback_to_solo(self):
        with Practice(2, 'normal', 1).use() as p, patch.object(app.parts, 'now', lambda: {'brain': {'use': 'local'}}):
            p.s.crew_mode = 'ask'
            with patch.object(crewmind, 'plan', return_value=p.plan), patch.object(p.s, 'approve', return_value=False):
                result = p.s.start_crew(p.goal, p.s.epoch)
            self.assertEqual(result['status'], 'declined')
            self.assertFalse(p.effects)
            self.assertIsNone(p.s.crew)

    def test_independent(self):
        for case in ('normal', 'crash', 'driver', 'model', 'down', 'lost receipt', 'new', 'one', 'all', 'lock', 'end', 'close', 'private', 'lies', 'dependency', 'cards', 'cancel card', 'stuck', 'hold'):
            with self.subTest(case=case): self.exercise(4, case)

    def test_500_interleavings(self):
        cases = ('normal', 'one', 'all', 'lock', 'end', 'new', 'crash', 'driver', 'model', 'lost receipt', 'close', 'cards', 'cancel card')
        delays = []
        for seed in range(500):
            n, case = (1, 2, 4, 6)[seed % 4], cases[seed % len(cases)]
            if n == 1 and 'card' in case: case = 'all'
            delay = self.exercise(n, case, seed)
            if delay is not None: delays.append(delay)
        p99 = sorted(delays)[int(.99 * len(delays))]
        print(f'500 schedules, {len(delays)} stops, stop p99 {p99:.2f} ms')
        self.assertLess(p99, 100)


def windows():
    import aside
    import pilot
    from hands import Hands
    aside.unseen()
    with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as cleanup:
        rows = []
        for i in range(1, 5):
            path = Path(tmp) / f'Practice {i}.txt'
            path.touch()
            proc = subprocess.Popen(['notepad.exe', str(path)], cwd=tmp, shell=False)
            cleanup.callback(proc.wait, timeout=3)
            cleanup.callback(proc.terminate)
            h, pid, title = until(lambda: next((v for v in native.titles() if v[1] == proc.pid and path.stem in v[2]), None), 8)
            rows.append(dict(window_id=h, pid=pid, title=title, app_name='notepad.exe'))
        s = session()
        s.log = lambda kind, **f: print(kind, f, flush=True)
        c = crew.Crew(s)
        drivers = []
        def planner(mate):
            drivers.append(mate.core.hands.p)
            return Script(mate)
        c.planner = planner
        graph = plan(rows)
        job = c.start('; '.join(p.order for p in graph.parts), graph)
        cleanup.callback(c.stop)
        if not job.done.wait(65): raise AssertionError(c.status())
        print(job.elapsed(), c.status(), job.speech)
        reader = Hands('crew-reader')
        cleanup.callback(reader.close)
        for i, row in enumerate(rows, 1):
            w = pilot.Window(reader, row['pid'], row['window_id'])
            w.read()
            print(row['title'], w.text[:180])
            if f'Orchid {i}' not in w.text or any(f'Orchid {j}' in w.text for j in range(1, 5) if j != i):
                raise AssertionError((i, w.text[:200]))
        if len(job.claims) != 4 or any(len(e) != 1 for e in job.ledger.values()):
            raise AssertionError((job.claims, job.ledger))
        if len({driver.pid for driver in drivers}) != 4:
            raise AssertionError('Expected one independent driver per window')
        for driver in drivers:
            driver.wait(timeout=2)
        print('Drivers exited:', [driver.pid for driver in drivers])
        print('Four Notepads read back independently.')


class HotelPlanner:
    """Free-form planner reply. No HWNDs, driver tokens, names or prices from the test."""
    def __init__(self):
        self.calls = 0

    def ask(self, text, on_text=None):
        if text.startswith('Check the final saved result'):
            rows = ('Hotel Verde', 'Hotel Sol', 'Hotel Azul')
            return dict(text=json.dumps(dict(ok=all(name in text for name in rows))))
        self.calls += 1
        if self.calls != 1 or 'Lisbon' not in text:
            raise AssertionError('unexpected planner question')
        rows = [dict(order=f'Read the hotel and nightly price on page {i}', where=f'page {i}', fields=['name', 'price'],
                     mode='read', needs=[], check='The name and nightly amount appear together.') for i in range(1, 4)]
        rows.append(dict(order='Put one row per hotel in the open table, cheapest first. Save it.',
                         where='table', mode='table', fields=['name', 'price'], needs=[1, 2, 3], check='Read back all rows.'))
        return dict(text=json.dumps(dict(parts=rows, join='table')))

    def kill(self): pass


class HotelWorker(Script):
    def ask(self, text, on_text, picture=None):
        core = self.mate.core
        def send(**step): on_text(json.dumps(step) + '\n')
        if self.mate.part.mode == 'read':
            found = re.search(r'(Hotel \w+) (EUR \d+)', core.window.text)
            if not found:
                raise AssertionError(core.window.text[:200])
            row = dict(name=found[1], price=found[2], seen=found[0])
            send(do='answer', say=json.dumps(row))
        else:
            offers = set(re.findall(r'(Hotel \w+) EUR (\d+)', core.goal))
            value = '\r\n'.join(f'{name}\tEUR {amount}' for name, amount in sorted(offers, key=lambda r: int(r[1])))
            edit = next(n for n, r in core.window.rows.items() if r.get('role') in ('Edit', 'Document'))
            if not core.steps:
                send(do='set', id=edit, value=value)
                send(do='key', keys='ctrl+s')
            send(do='done', say='Read back the table.')
        return dict(final='', text='')


def lisbon(shops=False):
    """Three local browser pages and an empty, already-open TSV. No network or account needed."""
    import aside
    import workers
    aside.unseen()
    edge = Path(r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')
    hotels = [('Hotel Azul', 148), ('Hotel Verde', 115), ('Hotel Sol', 127)]
    if shops:
        hotels = [('Shop Birch', 148), ('Shop Elm', 115), ('Shop Maple', 127)]
    with contextlib.ExitStack() as cleanup:
        folder = tempfile.TemporaryDirectory()
        tmp = folder.name
        def remove_profiles():
            # Edge's cache files can stay locked briefly even after job exit.
            deadline = time.monotonic() + 5
            while True:
                try:
                    return folder.cleanup()
                except PermissionError as error:
                    if error.winerror != 32 or time.monotonic() >= deadline:
                        raise
                    time.sleep(.05)
        cleanup.callback(remove_profiles)
        box = workers.bundle()
        children = []
        def launch(*args):
            process = subprocess.Popen(list(args), cwd=tmp, shell=False)
            children.append(process)
            workers.win32job.AssignProcessToJobObject(box, int(process._handle))
            return process
        def close():
            # Edge's cache is held by grandchildren, not the browser Popen.
            jobs = workers.win32job
            try:
                jobs.TerminateJobObject(box, 1)
                until(lambda: not jobs.QueryInformationJobObject(
                    box, jobs.JobObjectBasicAccountingInformation)['ActiveProcesses'], 5)
                for process in children:
                    process.wait(timeout=5)
            finally:
                box.Close()
        cleanup.callback(close)
        pages = []
        for i, (name, price) in enumerate(hotels):
            path = Path(tmp) / f'hotel{i}.html'
            label = 'Desk lamp' if shops else 'Nightly rate'
            path.write_text(f'<title>Lisbon {i}</title><h1>{label}</h1><p>{name} EUR {price}</p>', encoding='utf-8')
            browser = launch(str(edge), '--user-data-dir=' + str(Path(tmp) / f'profile{i}'), '--new-window',
                             '--no-first-run', '--no-default-browser-check', '--disable-sync', '--mute-audio',
                             '--disable-background-networking', '--force-renderer-accessibility', path.as_uri())
            pages.append(browser.pid)
        tsv = Path(tmp) / 'Lisbon Table.tsv'
        tsv.touch()
        editor = launch('notepad.exe', str(tsv))
        def ready():
            rows = [dict(window_id=h, pid=pid, title=t, app_name='notepad.exe' if pid == editor.pid else 'msedge.exe')
                    for h, pid, t in native.titles() if pid in [*pages, editor.pid] and 'Lisbon' in t]
            if len(rows) == len({r['pid'] for r in rows}) == 4:
                # Edge can publish its title before UIA exposes its privacy indicator.
                if not any(sent.BOOK.check(r['window_id']) for r in rows if r['pid'] in pages):
                    return rows
        rows = until(ready, 25)
        print('Windows:', rows)
        s = session()
        s.desktop.windows = lambda: rows
        s.log = lambda kind, **fields: print(kind, fields, flush=True)
        planner = HotelPlanner()
        goal = 'Compare the prices of the Lisbon hotels on these pages and put them in the open table'
        with contextlib.ExitStack() as model:
            if shops:
                goal = ('Compare the desk lamp prices from the three shops on these pages. '
                        'Put the shop name and price in EUR in the open Lisbon Table.tsv, cheapest first. '
                        'Keep the EUR prefix and space. Use one tab between the two fields, one line per shop, no header. Save it.')
                port = int(os.environ.get('CREW_LAB_OLLAMA_PORT', '11434'))
                setup = app.parts.read(said=dict(brain=dict(use='local', address=f'http://127.0.0.1:{port}/v1',
                                                           model='qwen3.8:27b-q4_K_M', effort='none', context=8192,
                                                           extra=dict(temperature=0))))
                model.enter_context(patch.object(app.parts, 'now', lambda: setup))
            else:
                model.enter_context(patch.object(crew.brain, 'make', return_value=planner))
                model.enter_context(patch.object(crew.Crew, 'planner', lambda c, mate: HotelWorker(mate)))
                model.enter_context(patch.object(app.parts, 'now', lambda: {'brain': {'use': 'local', 'slots': 4}}))
            if not s.crew_candidate(goal): raise AssertionError('request went solo')
            launched = s.start_crew(goal, s.epoch)
            if not launched or not s.crew: raise AssertionError(launched)
            c = s.crew
            cleanup.callback(c.stop)
            if not c.job.done.wait(165 if shops else 65): raise AssertionError((c.status(), s.pending))
            print(c.status(), c.job.speech)
            actual = tsv.read_text(encoding='utf-8-sig').splitlines()
            expected = [f'{name}\tEUR {price}' for name, price in sorted(hotels, key=lambda pair: pair[1])]
            print('Saved table:', actual)
            if actual != expected or not shops and planner.calls != 1 or len(c.job.claims) != 4 or c.job.result['failed']:
                raise AssertionError((actual, expected, planner.calls, list(c.job.claims)))
            print('Three browser sources and one saved table verified.')


if __name__ == '__main__':
    if sys.argv[1:] == ['windows']: windows()
    elif sys.argv[1:] == ['lisbon']: lisbon()
    elif sys.argv[1:] == ['shops']: lisbon(shops=True)
    else: unittest.main()
