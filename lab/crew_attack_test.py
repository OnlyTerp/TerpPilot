"""Crew integration races, with invented windows, clocks and driver receipts only."""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

from crew_test import Practice, app, crew, crewmind, until
from leases_test import Desk, leases
import undo


class Ownership(unittest.TestCase):
    def setUp(self):
        self.now = 100.
        self.desk = Desk({1: (10, 0, False), 2: (20, 0, False)})
        self.table = leases.Leases(self.desk, lambda: self.now)
        self.enterContext(patch.object(leases, 'HERE', self.table))
        self.enterContext(patch.object(self.table, '_watch', lambda: None))
        self.enterContext(patch.object(leases, 'WAIT', 0))
        self.blue = self.enterContext(self.table.join('blue'))

    def test_page_keeps_focus_between_tap_and_letters_only_in_its_browser(self):
        blue, coral = crew.Core(None, None, None), crew.Core(None, None, None)
        one, two, three = [Box(at=dict(window_id=i, pid=pid)) for i, pid in enumerate((7, 7, 8), 1)]
        clicked = []
        def paint(core, step, page, row, *, spot=None):
            if step['do'] == 'click':
                clicked.append(page.at['window_id'])
                return
            with self.table.join('coral'):
                with self.assertRaises(leases.Taken):
                    coral.on_page(dict(do='click'), two, None)
                if row:
                    with self.assertRaises(leases.Taken):
                        coral.on_page(dict(do='click'), three, None)
                else:
                    coral.on_page(dict(do='click'), three, None)
                    with self.assertRaises(leases.Taken):
                        coral.on_page(dict(do='set'), three, dict(role='ComboBox'))
        with patch.object(crew.pilot.TerpPilot, 'on_page', paint):
            blue.on_page(dict(do='set'), one, None)
            blue.on_page(dict(do='set'), one, dict(role='ComboBox'))
            with self.table.join('coral'):
                coral.on_page(dict(do='click'), two, None)
        self.assertEqual(clicked, [3, 2])
    def test_owner_input_is_sticky_at_lease_even_for_a_new_lead(self):
        import activity
        watch = activity.Watch(count=True)
        watch.ready = True
        job = Box(crew=Box(watch=watch, since=self.now), goal='Fill the open form.')
        rows = [dict(window_id=1, title='Review request', app_name='forms.exe'),
                dict(window_id=2, title='Another request', app_name='forms.exe')]
        crew.WriteScope(job, Box(member=self.blue), rows)
        self.table.need(1)
        watch.record(1)
        self.now += 10
        with self.assertRaises(leases.Taken):
            self.table.need(1)
        self.table.free(self.blue)
        with self.table.join('lead') as lead:
            crew.WriteScope(job, Box(member=lead), rows)
            self.table.allow(lead, 1)  # ordinary app-level scheduling cannot restore permission
            with self.assertRaises(leases.Taken), self.table.step(1, wait=0):
                self.fail('the lead wrote into his form')
            self.table.need(2)
            self.table.worked(2)
            self.now += 60
            with self.assertRaises(leases.Taken):
                self.table.need(2)
            job.goal = 'Fill Review request.'
            crew.WriteScope(job, Box(member=lead), rows)
            with self.table.step(1, wait=0):
                self.table.need(1)
                self.assertTrue(self.table.mine(1))

    def test_lease_rechecks_an_open_document_after_approval(self):
        job = Box(crew=Box(watch=None, since=self.now), goal='Fill Annual.txt in Notepad.')
        rows = [dict(window_id=1, title='Annual.txt - Notepad', app_name='notepad.exe')]
        self.desk.title = lambda h: rows[0]['title']
        crew.WriteScope(job, Box(member=self.blue), rows)
        with self.table.step(1, wait=0):
            self.table.need(1)
            rows[0]['title'] = '*Private.txt - Notepad'
            with self.assertRaises(leases.Taken):
                self.table.need(1)
        with self.assertRaises(leases.Taken), self.table.effect('type', 1):
            self.fail('driver edited another document on the same handle')

    def test_reused_handle_before_next_step(self):
        self.table.need(1)
        self.desk.windows[1] = (11, 0, False)
        with self.assertRaises(leases.Taken), self.table.step(1, wait=0):
            self.fail('step ran on the replacement window')
        with self.table.join('coral'):
            self.table.need(1)
            self.assertTrue(self.table.mine(1))

    def test_reused_handle_during_step(self):
        with self.table.step(1):
            self.desk.windows[1] = (11, 0, False)
            with self.assertRaises(leases.Taken):
                self.table.need(1)
            with self.assertRaises(leases.Taken), self.table.effect('click', 1):
                self.fail('driver entered the replacement window')

    def test_timeout_without_a_competing_owner(self):
        self.table.need(1)
        self.now += leases.LONG + 1
        with self.assertRaises(leases.Taken):
            self.table.need(1)

    def test_idle_front_and_user_return(self):
        self.desk.types(2)
        self.table.look()
        self.now += 10
        with self.assertRaises(leases.Taken):
            self.table.need(2)
        self.table.need(1)
        self.desk.types(1)
        with self.assertRaises(leases.Taken), self.table.step(1, wait=0):
            self.fail('typed over the user after they took the window back')
        self.table.allow(None, 1)
        with self.table.step(1, wait=0):
            self.assertTrue(self.table.mine(1))

    def test_tabs_share_one_window_until_the_owner_exits(self):
        typed = []
        with self.table.step(1):
            typed.append('blue')
        with self.table.join('coral'):
            with self.assertRaises(leases.Taken), self.table.step(1, wait=0):
                typed.append('coral early')
            self.table.free(self.blue)
            with self.table.step(1, wait=0):
                typed.append('coral')
        self.assertEqual(typed, ['blue', 'coral'])

    def test_dictation_defers_only_the_inflight_call(self):
        self.blue.managed = True
        self.table.allow(None, 1)
        d = app.dictate.Dictation(Box(crew=True))
        d.front = lambda: 1
        self.addCleanup(d.reserve, None)
        with self.table.step(1):
            d.reserve(1)
            self.assertEqual(d.held(), app.dictate.AWAY)
            with self.assertRaises(leases.Taken):
                self.table.need(1)
        self.assertFalse(d.held())
        d.reserve(2)
        self.now += 10
        self.assertFalse(self.table.his(1))
        self.assertTrue(self.table.his(2))
        with self.assertRaises(leases.Taken):
            self.table.need(1)

    def test_dead_driver_does_not_delay_dictation(self):
        def disappear():
            threading.current_thread().crew = leases.Member('green', thread=threading.current_thread())
            self.table.step(1).__enter__()
        worker = threading.Thread(target=disappear)
        worker.start()
        worker.join(1)
        self.assertFalse(worker.is_alive())
        d = app.dictate.Dictation(Box(crew=True))
        d.front = lambda: 1
        self.addCleanup(d.reserve, None)
        d.reserve(1)
        self.assertFalse(d.held())
        self.assertEqual(self.table.who(leases.window(1)), leases.HIM.name)

    def test_dead_thread_no_longer_owns_window(self):
        def exit_without_release():
            m = leases.Member('green', thread=threading.current_thread())
            self.table.take(m, leases.window(1), stay=True)
            owners.append(self.table.who(leases.window(1)))
        owners = []
        worker = threading.Thread(target=exit_without_release)
        worker.start()
        worker.join(1)
        self.table.need(1)
        self.assertEqual(owners + [self.table.who(leases.window(1))], ['Green', 'Blue'])


class Priority(unittest.TestCase):
    def setUp(self):
        self.now = 100.
        self.desk = Desk({i: (10 * i, 0, False) for i in range(1, 4)})
        self.t = leases.Leases(self.desk, lambda: self.now)
        self.t._watch = lambda: None
        self.p = p = Practice(2, 'new', 31)
        p.table = self.t
        self.enterContext(p.use())
        self.job = p.c.start(p.goal, p.plan)
        self.assertTrue(p.entered.wait(1), p.logs)

    def waiting(self):
        p = self.p
        p.go.set()
        until(lambda: p.c.status()[0].state in crew.FINAL | {'waiting'})
        self.assertEqual(p.c.status()[0].state, 'waiting', p.effects)
        self.assertEqual(p.c.status()[0].says.lower(), 'you are writing there')
        self.assertTrue(self.job.private(1))
        until(lambda: 2 in p.values)
        self.assertFalse(any(i == 1 for i, *_ in p.effects))

    def leave(self):
        self.desk.types(3)
        self.t.look()
        self.now += 4.99
        self.assertFalse(self.job.done.wait(.075))
        self.now += .02
        self.assertTrue(self.job.done.wait(1), self.p.logs)
        self.assertGreaterEqual(self.p.reads.count(1), 2)

    def test_user_returns_to_named_window(self):
        self.desk.types(1)
        self.t.look()
        self.waiting()
        self.now += 12
        self.assertFalse(self.job.done.wait(.075))
        self.leave()
        self.assertEqual(self.p.values, {1: 'Orchid 1', 2: 'Orchid 2'})
        self.assertEqual(len(self.job.ledger['1']), 1)
        old, fresh = [call[2] for call in self.p.calls if call[0] == 1]
        self.assertIsNot(old, fresh)
        self.assertTrue(old.gone())

    def test_ordinary_request_preempts_but_guest_does_not(self):
        p, window = self.p, Box(at=dict(window_id=1))
        ordinary = p.s.terppilot
        touched = []
        def write(*a, **kw):
            with self.t.step(1, wait=0):
                touched.append(1)
                p.values[1] = 'His own change'
        with patch.object(ordinary, '_carry_out', write):
            with patch.object(ordinary, 'guest', object()), self.assertRaises(leases.Taken):
                ordinary.run('Other program', window)
            self.assertFalse(touched)
            ordinary.run('My edit', window)
        self.assertEqual(touched, [1])
        self.waiting()
        self.leave()
        self.assertEqual(p.values[1], 'His own change')
        self.assertEqual(self.job.ledger['1'], [])

    def test_dictation_takes_once_until_drop(self):
        p, dictate = self.p, app.dictate
        p.s.desktop.front, p.s.dictated = 1, lambda why: None
        d = p.s.dictation = dictate.Dictation(p.s)
        d.front, d.begin = lambda: 1, lambda *a: None
        self.enterContext(patch.object(dictate, 'touched', lambda s: None))
        self.enterContext(patch.object(dictate.styles.kept, 'look', lambda: None))
        self.enterContext(patch.object(dictate.lazy, 'todo', False))
        self.addCleanup(d.drop)
        d.start()
        p.values[1] = 'His words'
        self.waiting()
        self.now += 30
        self.assertTrue(self.t.his(1))
        d.drop()
        until(lambda: not self.t.writing)
        self.leave()
        self.assertEqual(p.values[1], 'His words')
        self.assertEqual([d.said for d in self.job.owner.past.done], ['Practice 2'])
        self.assertEqual([call[0] for call in p.calls].count(1), 1, 'his new text reached a planner')

    def test_stop_while_writing(self):
        self.desk.types(1)
        self.t.look()
        self.waiting()
        self.p.c.stop('Blue')
        self.assertTrue(self.job.done.wait(1))
        self.assertEqual(self.p.c.status()[0].state, 'stopped')
        self.assertEqual(self.p.values, {2: 'Orchid 2'})


class Joined(unittest.TestCase):
    def practice(self, n=1, case='normal'):
        return self.enterContext(Practice(n, case, 31).use())

    def test_pending_thumbnail_withdrawn(self):
        for state in ('waiting', 'stopped', 'done'):
            with self.subTest(state=state):
                sent = []
                look = crew.crewlook.Look(lambda **m: sent.append(m), private=lambda _: False, take=lambda h: 'Blue only')
                look.run = lambda: None
                look.panel = True
                row = dict(id='1', name='Blue', state='working', hwnd=1)
                look.rows([row])
                look.shoot('1', look.mates['1'])
                look.rows([dict(row, state=state)])
                look.send()
                self.assertEqual(sent[-1]['rows'][0].get('thumb'), '')

    def test_capture_finishes_after_window_change(self):
        sent = []
        row = dict(id='1', name='Blue', state='working', hwnd=1)
        def take(hwnd):
            look.rows([dict(row, hwnd=2)])
            return 'First window only'
        look = crew.crewlook.Look(lambda **m: sent.append(m), private=lambda _: False, take=take)
        look.run = lambda: None
        look.panel = True
        look.rows([row])
        look.shoot('1', look.mates['1'])
        look.send()
        self.assertNotIn('First window only', repr(sent))
        look.take = lambda _: 'Second window'
        look.shoot('1', look.mates['1'])
        look.send()
        self.assertEqual(sent[-1]['rows'][0]['thumb'], 'Second window')

    def test_replacement_window_after_delayed_read(self):
        p = self.practice(case='new')
        job = p.c.start(p.goal, p.plan)
        self.assertTrue(p.entered.wait(1))
        p.closed.add(1)
        p.go.set()
        self.assertTrue(job.done.wait(1))
        self.assertFalse(p.effects)
        self.assertFalse(job.ledger['1'])
        self.assertNotIn('1', job.claims)

    def test_taking_over_after_dispatch_discards_the_old_undo(self):
        p = Practice(1, 'normal', 31)
        clock = [100.]
        p.table = leases.Leases(Desk({1: (10, 0, False), 2: (20, 0, False)}), lambda: clock[0])
        p.table._watch = lambda: None
        self.enterContext(p.use())
        original = p.run
        def handoff(*a):
            result = original(*a)
            p.table.desk.types(1)
            p.table.look()
            p.values[1] = 'Mine now'
            return result
        p.run = handoff
        job = p.c.start(p.goal, p.plan)
        until(lambda: p.values.get(1) == 'Mine now' and p.c.status()[0].state == 'waiting')
        p.table.desk.types(2)
        p.table.look()
        clock[0] += 5.01
        self.assertTrue(job.done.wait(1), p.logs)
        self.assertEqual(len(job.ledger['1']), 1)
        self.assertEqual(len(p.effects), 1)
        self.assertEqual(p.values[1], 'Mine now')
        self.assertFalse(job.claims)
        self.assertFalse(job.owner.past.done)

    def test_user_takes_window_with_card_open(self):
        p = Practice(1, 'cards', 31)
        p.table = leases.Leases(Desk({1: (10, 0, False)}))
        p.table._watch = lambda: None
        self.enterContext(p.use())
        job = p.c.start(p.goal, p.plan)
        card = until(lambda: p.s.pending)
        p.table.desk.types(1)
        p.table.look()
        self.assertTrue(card['done'].wait(1))
        p.s.clicked(True, card['card']['of'])
        self.assertFalse(card['yes'])
        until(lambda: p.c.status()[0].state == 'waiting')
        self.assertTrue(p.c.stop())
        self.assertTrue(job.done.wait(1))
        self.assertFalse(p.effects)

    def test_failed_driver_receipt_does_not_show_a_press(self):
        p = self.practice(2)
        def work(core, goal, window, turns, desktop):
            step = dict(do='click', id=7)
            core.crew_dispatch(step, window, dict(at=(1, 2, 9, 12)))
            ok = desktop.front == 2
            if ok:
                p.effects.append(desktop.front)
            core.emit('step', step=step, ok=ok, ms=7)
            return dict(status='failed')
        p.run = work
        job = p.c.start(p.goal, p.plan)
        self.assertTrue(job.done.wait(2), p.logs)
        self.assertEqual(p.effects, [2])
        shown = [(m['who'], m['x'], m['y']) for m in p.s.pushed if m.get('k') == 'cursor' and m.get('down')]
        self.assertEqual(shown, [('2', 5, 7)])

    def test_unrelated_refresh_does_not_prove_a_write(self):
        p = self.practice()
        p.values[1] = 'Title: Orchid 1\nTime: 10'
        def refresh(*args):
            p.values[1] = 'Title: Orchid 1\nTime: 11'
            return dict(status='done', say='Done.')
        p.run = refresh
        job = p.c.start(p.goal, p.plan)
        self.assertTrue(job.done.wait(2))
        self.assertFalse(p.effects)
        self.assertEqual(job.result['results'], {})
        self.assertEqual(p.c.status()[0].state, 'failed')

    def test_idle_typed_job_stops_on_sleep(self):
        p = self.practice(case='new')
        s = p.s
        s.door, s.thinker, s.searcher = threading.RLock(), None, None
        s.host.minds, s.outside.brain = {}, None
        job = p.c.start(p.goal, p.plan)
        self.assertTrue(p.entered.wait(1))
        s.terppilot.brain = app.brains.Web.__new__(app.brains.Web)  # no ordinary reconnect
        with patch.object(app.line, 'slept'):
            s.slept(40)
        p.go.set()
        self.assertTrue(job.done.wait(2))
        self.assertFalse(p.effects)
        self.assertTrue(job.off.is_set())

    def test_wake_before_idle_monitor_runs(self):
        p = self.practice(case='new')
        job = p.c.start(p.goal, p.plan)
        self.assertTrue(p.entered.wait(1))
        p.s.tick = time.monotonic() - 25
        p.go.set()
        self.assertTrue(job.done.wait(2))
        self.assertFalse(p.effects)

    def test_off_between_candidate_and_planning(self):
        p = self.practice(2)
        s = p.s
        goal = 'Compare the prices of eight hotels in Lisbon'
        self.assertTrue(s.crew_candidate(goal))
        s.crew_mode = 'off'
        with patch.object(app.parts, 'now', return_value={'brain': {'use': 'local'}}), \
                patch.object(crewmind, 'plan', return_value=p.plan) as model:
            s.start_crew(goal, s.epoch)
        self.assertFalse(p.effects)
        model.assert_not_called()

    def test_call_ends_while_model_is_planning(self):
        p = self.practice(2)
        s = p.s
        s.state = 'live'
        s.voice.hang_up = s.shut = s.no_head = lambda: None
        def decide(*args):
            s.finish('connection lost', kept=True)
            return p.plan
        with patch.object(app.parts, 'now', return_value={'brain': {'use': 'local'}}), \
                patch.object(app.spare_voice, 'over'), patch.object(app.meter, 'book'), \
                patch.object(s, 'drop_speech'), patch.object(crewmind, 'plan', side_effect=decide):
            result = s.start_crew(p.goal, s.epoch)
        self.assertEqual(result['status'], 'stopped', p.logs)
        self.assertFalse(p.rooms)

    def test_dictating_before_plan_returns(self):
        p = self.practice(2)
        def decide(*args):
            p.s.dictation.on = True
            return p.plan
        with patch.object(app.parts, 'now', return_value={'brain': {'use': 'local'}}), \
                patch.object(crewmind, 'plan', side_effect=decide):
            result = p.s.start_crew(p.goal, p.s.epoch)
        self.assertEqual(result['status'], 'stopped')
        self.assertFalse(p.rooms)

    def test_stop_after_card_before_dispatch(self):
        p = self.practice(case='cards')
        run = p.run
        def work(core, *args):
            ask = core.approve
            def delayed(*a, **kw):
                yes = ask(*a, **kw)
                if yes:
                    p.entered.set()
                    p.go.wait(2)
                return yes
            core.approve = delayed
            return run(core, *args)
        p.run = work
        job = p.c.start(p.goal, p.plan)
        card = until(lambda: p.s.pending)
        card['shown'] -= 10
        p.s.clicked(True, card['card']['of'])
        self.assertTrue(p.entered.wait(1))
        p.c.stop('Blue')
        p.go.set()
        self.assertTrue(job.done.wait(2))
        self.assertFalse(p.effects)
        self.assertFalse(job.ledger['1'])

    def test_voice_binds_only_one_waiting_card(self):
        p = self.practice(2, 'cards')
        s = p.s
        s.state, s.alone = 'live', True
        s.speakers = Box(others=lambda: False)
        s.whose.doubt = lambda *a: None
        s.live = s.was_played = s.played = lambda *a: False
        s.tell = lambda *a, **kw: None
        s.put_aloud = lambda question, card: card.update(put=time.perf_counter())
        job = p.c.start(p.goal, p.plan)
        first = until(lambda: len(p.c.line) == 2 and s.pending and s.pending['put'] and s.pending)
        self.assertIn(first['mate'].name, first['question'])
        onset = time.perf_counter()
        s.settled('yes', onset)
        second = until(lambda: s.pending and s.pending is not first and s.pending['put'] and s.pending)
        self.assertIsNot(second['mate'], first['mate'])
        s.settled('yes', onset)
        s.clicked(True, first['card']['of'])
        self.assertFalse(second['done'].is_set())
        s.clicked(False, second['card']['of'])
        self.assertTrue(job.done.wait(2))
        self.assertEqual(list(p.values), [int(first['mate'].part.id)])

    def test_two_steps_two_cards(self):
        p = self.practice()
        def work(core, *args):
            for i in (1, 2):
                if core.approve('Delete order', [f'Practice {i}']):
                    p.effects.append(i)
            return dict(status='declined')
        p.run = work
        job = p.c.start(p.goal, p.plan)
        first = until(lambda: p.s.pending)
        first['shown'] -= 10
        p.s.clicked(True, first['card']['of'])
        second = until(lambda: p.s.pending is not first and p.s.pending)
        self.assertNotEqual(first['card']['of'], second['card']['of'])
        p.s.clicked(True, first['card']['of'])
        p.s.clicked(False, second['card']['of'])
        self.assertTrue(job.done.wait(2))
        self.assertEqual(p.effects, [1])

    def test_process_loss_either_side_of_submit(self):
        from crew_ledger_test import profile, send_script, resume
        for cut in (1, 2):
            with self.subTest(cut=cut), tempfile.TemporaryDirectory() as tmp:
                script = Path(__file__).resolve().with_name('crew_ledger_test.py')
                child = subprocess.run([sys.executable, str(script), 'crash', tmp, str(cut)],
                                       cwd=tmp, shell=False, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW,
                                       env=dict(os.environ, TERPPILOT_DATA=tmp))
                self.assertEqual(child.returncode, 17)
                with profile(Path(tmp)) as p:
                    send_script(p)
                    saved, = p.h.unfinished()
                    prior, = saved['trail']['1']
                    self.assertNotIn('hwnd', prior)
                    self.assertEqual(prior['id'], saved['id'] + ':1:1')
                    decisions = []
                    p.s.approve = lambda what, *a, **kw: decisions.append(what) is None
                    job = resume(p)
                    self.assertTrue(job.done.wait(3), p.logs)
                    self.assertEqual(job.record.trail['1'], [prior])
                    self.assertEqual(len(decisions), 1 if cut == 1 else 0)
                    ids = [prior['id']] + [e['id'] for k, e in p.logs if k == 'dispatch']
                    self.assertEqual(len(ids), len(set(ids)))
                    self.assertEqual((Path(tmp) / 'receipts').read_text().splitlines(), list('12345678'))

    def test_lost_receipt_replacement_reads_only(self):
        p = self.practice(2, 'lost receipt')
        job = p.c.start(p.goal, p.plan)
        self.assertTrue(job.done.wait(2))
        self.assertEqual(sorted(i for i, *_ in p.effects), [1, 2])
        self.assertEqual(len(p.rooms), 3)
        self.assertGreaterEqual(p.reads.count(1), 3)
        ids = [e['id'] for kind, e in p.logs if kind == 'dispatch']
        self.assertCountEqual(ids, [f'{job.id}:1:1', f'{job.id}:2:1'])
        self.assertEqual(set(job.claims), {'1', '2'})

    def test_ordinary_undo_does_not_mix_late_crew_deeds(self):
        p = self.practice(2, 'new')
        job = p.c.start(p.goal, p.plan)
        self.assertTrue(p.entered.wait(1))
        past = job.owner.past
        past.begin()
        restored = []
        past.add('text', 'own', lambda: restored.append('own'))
        p.go.set()
        self.assertTrue(job.done.wait(2))
        self.assertEqual([len(g) for g in past.jobs()], [1, 2])
        self.assertTrue(undo.take(job.owner, {'do': 'undo'})[0])
        self.assertEqual(restored, ['own'])
        self.assertEqual([d.job for d in past.done], [job.number, job.number])

    def test_ordinary_and_outside_during_crew(self):
        p = self.practice(case='new')
        job = p.c.start(p.goal, p.plan)
        self.assertTrue(p.entered.wait(1))
        s = p.s
        guest = crew.outside.Outside.__new__(crew.outside.Outside)
        guest.s = s
        self.assertTrue(guest.free(False))
        s.dictation.on = True
        self.assertFalse(guest.free(False))
        self.assertFalse(s.crew_candidate('Compare the prices of eight hotels in Lisbon'))
        s.dictation.on = False
        self.assertEqual(s.typed('Open Calculator', None, None, None, None).asks[0], 'Open Calculator')
        self.assertIs(job.owner, s.terppilot)
        p.go.set()
        self.assertTrue(job.done.wait(2))
        self.assertEqual(p.values, {1: 'Orchid 1'})

    def test_no_second_wave_after_failed_scout(self):
        p = self.practice()
        raw = dict(parts=[dict(order='Find one nightly rate', fields=['name', 'price'], needs=[], mode='read',
                               where='web', check='Compare the posted amount.')], join='table',
                   list='Find the eight distinct hotel names', count=8)
        goal = 'Compare the prices of eight hotels in Lisbon'
        graph = crewmind.plan(goal, brain=Box(ask=lambda _: dict(text=json.dumps(raw))))
        p.run = lambda *a: dict(status='answer', say=json.dumps(dict(items=['A'] * 8)))
        job = p.c.start(goal, graph)
        self.assertTrue(job.done.wait(2), p.logs)
        self.assertEqual(len(p.rooms), 1)
        self.assertTrue(job.result['failed'])

    def test_lock_and_quit_release_room(self):
        for reason in ('lock', 'quit'):
            with self.subTest(reason), Practice(1, 'new', 17).use() as p:
                job = p.c.start(p.goal, p.plan)
                self.assertTrue(p.entered.wait(1))
                s = p.s
                if reason == 'lock':
                    p.locked = True
                    job.wake.set()
                else:
                    s.end = lambda: None
                    s.listening = s.limited = s.standin = s.thinker = s.searcher = None
                    s.searching = threading.Lock()
                    dummy = Box(close=lambda: None)
                    s.spare = s.host = s.wake = s.timers = s.voice = s.speakers = s.hands = s.outside = dummy
                    s.terppilot.brain = None
                    with patch.object(app.meter, 'book'), patch.object(app.pc, 'player', dummy):
                        s.close()
                self.assertTrue(job.off.wait(1))
                p.go.set()
                self.assertTrue(job.done.wait(2))
                self.assertFalse(p.effects)
                self.assertTrue(all(room.closed for room in p.rooms))

    def test_stalled_model_has_only_one_replacement(self):
        p = self.practice()
        attempts = []
        def stall(core, *a):
            attempts.append(core.mate.attempt)
            core.mate.last -= crew.STUCK + 1
            p.c.job.wake.set()
            core.mate.off.wait(2)
            core.check()
        p.run = stall
        job = p.c.start(p.goal, p.plan)
        self.assertTrue(job.done.wait(1))
        self.assertEqual(attempts, [1, 2])
        self.assertEqual(p.c.status()[0].state, 'failed')
        self.assertTrue(all(r.closed for r in p.rooms))
        self.assertFalse(p.effects)

    def test_mate_scoped_records_and_quoted_data(self):
        p = self.practice(2)
        job = p.c.start(p.goal, p.plan)
        self.assertTrue(job.done.wait(2))
        for i, _, _, _, _, view, prompt, record in p.calls:
            self.assertEqual(record.goal, prompt)
            self.assertNotIn(f'Orchid {3-i}', prompt)
            self.assertEqual(set(view.numbers), {i})
            self.assertNotIn(prompt, str(p.logs))
        part = p.plan.parts[1]
        part.needs = ['1']
        title = 'Plant list\nSecond line.csv'
        order = crewmind.order(part, {'1': dict(claim=dict(name=title, seen='Observation', when=1))})
        lead, data = order.rsplit('\n', 1)
        self.assertNotIn(title, lead)
        self.assertEqual(json.loads(data), {'1': {'name': title}})


def timing():
    """python lab/crew_attack_test.py timing: interleaved stand-in WM_CHAR delivery; no microphone, hooks or real windows."""
    import statistics
    dictate = app.dictate
    t = leases.Leases(Desk({1: (10, 0, False)}))
    t._watch = lambda: None
    d = dictate.Dictation(Box(crew=True))
    box = dictate.Box.__new__(dictate.Box)
    box.password, box.page, box.at_once, box.hwnd = lambda: False, False, False, 1
    samples = [[], []]
    with patch.object(leases, 'HERE', t), t.join('blue'), \
            patch.object(dictate.native, 'u', Box(PostMessageW=lambda *a: 1)):
        for i in range(200):
            for active in (i % 2, 1 - i % 2):
                start = time.perf_counter_ns()
                if active:
                    d.reserve(1)
                for _ in range(32):
                    box.put('abcdefghijklmnop')
                if active:
                    d.reserve(None)
                samples[active].append((time.perf_counter_ns() - start) / 1000)
    print('512 stand-in characters, median microseconds without/with reservation:', *map(statistics.median, samples))


if __name__ == '__main__':
    if sys.argv[1:] == ['timing']:
        timing()
    else:
        unittest.main(verbosity=2)
