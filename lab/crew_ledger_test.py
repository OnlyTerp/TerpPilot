"""Crew recovery. A separate process dies without running any finally blocks. No real windows or accounts."""
import contextlib
import json
import os
import random
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

from crew_test import Practice, app, crew, crewmind, until
import course
import habits
import meter
import privacy


@contextlib.contextmanager
def profile(folder, n=8, case='normal'):
    with Practice(n, case, 17).use() as p, patch.object(privacy.names, 'all', return_value=[]):
        s = p.s
        s.data = s.host.data = folder
        s.host.push, s.host.s, s.host.log, s.host.said = s.push, s, s.log, ''
        s.terppilot.host = s.host
        p.h = s.host.addons['habits'] = habits.Habits(s.host)
        p.plan.width = 1
        try:
            yield p
        finally:
            p.h.close()


def send_script(p, kill=-1):
    receipts = p.s.data / 'receipts'
    p.goal = 'Check and submit eight separate practice forms'
    for row in p.rows:
        row['app_name'] = 'forms.exe'
    for part in p.plan.parts:
        part.order = part.words = 'Check and submit form ' + part.id
        part.check = 'Read the receipt'
    sent = receipts.read_text().splitlines() if receipts.exists() else []
    p.values = {int(i): 'Receipt ' + i for i in sent}
    p.attempts = []
    def work(core, order, window, turns, view):
        key = core.mate.part.id
        i = int(key)
        p.attempts.append((key, window.text))
        if kill == 4 * (i - 1):
            os._exit(17)
        if not window.text:
            core.crew_dispatch(dict(do='click', id=1), window, dict(label='Submit'))
            if kill == 4 * (i - 1) + 1:
                os._exit(17)
            with receipts.open('a') as f:
                print(key, file=f)
            p.values[i] = 'Receipt ' + key
            if kill == 4 * (i - 1) + 2:
                os._exit(17)
        return dict(status='answer', say='Receipt ' + key)
    p.run = work
    if kill >= 0:
        original = crew.Job.start
        def start(job, part, attempt):
            if kill == 4 * (int(part.id) - 1) - 1:
                os._exit(17)
            return original(job, part, attempt)
        crew.Job.start = start


def resume(p, said='Go on with it'):
    started = []
    start = crew.Crew.start
    def begin(*a):
        started.append(start(*a))
        return started[-1]
    with patch.object(crew.Crew, 'start', begin), patch.object(app.parts, 'now', return_value={'brain': {'use': 'chatgpt'}}), \
            patch.object(crewmind, 'plan', side_effect=AssertionError('replanned the whole request')):
        assert p.s.crew_candidate(said), said
        reply = p.s.start_crew(said, p.s.epoch)
        assert reply and reply.get('crew'), reply
        return started[0]


class Recovery(unittest.TestCase):
    def test_offer_after_target_loss_resumes_only_that_part(self):
        with tempfile.TemporaryDirectory() as tmp, profile(Path(tmp), 2, 'close') as p:
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(p.entered.wait(2))
            p.closed.add(1)
            p.go.set()
            self.assertTrue(job.done.wait(2))
            self.assertIn('Shall I do Practice 1 again?', job.speech)
            self.assertEqual(set(p.values), {2})
            p.closed.clear()
            p.case = 'normal'
            again = resume(p, 'Go on with it')
            self.assertTrue(again.done.wait(3))
            self.assertEqual([i for i, *_ in p.effects], [2, 1])
            self.assertFalse(p.h.unfinished())

    def test_no_leaves_dependents_alone_even_when_another_part_resumes(self):
        with tempfile.TemporaryDirectory() as tmp, profile(Path(tmp), 4, 'cards') as p:
            p.plan.parts[1].needs = ['1']
            p.private.add(3)
            job = p.c.start(p.goal, p.plan)
            card = until(lambda: p.s.pending)
            p.s.clicked(False, card['card']['of'])
            self.assertTrue(job.done.wait(3), p.logs)
            self.assertEqual(job.result.get('declined'), ['Practice 1', 'Practice 2'])
            self.assertEqual(job.result['failed'], ['Practice 3'])
            self.assertEqual(job.speech.count('Left alone, as you said'), 1)
            self.assertEqual(set(p.values), {4})
            p.private.clear()
            p.case = 'normal'
            again = resume(p)
            self.assertTrue(again.done.wait(3), p.logs)
            self.assertEqual(set(p.values), {3, 4})
            self.assertFalse(p.h.unfinished())

    def test_twenty_process_losses(self):
        cuts = random.Random(371).sample(range(31), 20)
        for cut in cuts:
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                lost = subprocess.run([sys.executable, str(Path(__file__).resolve()), 'crash', tmp, str(cut)],
                                      cwd=tmp, shell=False, timeout=15, env=dict(os.environ, TERPPILOT_DATA=tmp))
                self.assertEqual(lost.returncode, 17)
                with profile(folder) as p:
                    send_script(p)
                    h = p.h
                    self.assertIsNone(p.s.crew)
                    self.assertEqual(len(h.unfinished()), 1, cut)
                    run, = h.unfinished()
                    checked = (cut + 1) // 4
                    self.assertEqual(run['state'], ['done'] * checked + [''] * (8 - checked), cut)
                    listing = h.picked(h.about('What is unfinished?'))
                    self.assertIn(p.goal, listing)
                    for i in range(1, checked + 1):
                        self.assertIn('Receipt ' + str(i), listing)
                    self.assertIn('Open: Practice ' + str(checked + 1), listing)
                    if cut % 4 in (1, 2):
                        self.assertIn('Submit', listing)
                    asked = []
                    p.s.approve = lambda what, *a, **kw: asked.append(what) is None
                    job = resume(p)
                    self.assertTrue(job.done.wait(3), p.logs)
                    self.assertEqual([k for k, _ in p.attempts], [str(i) for i in range(checked + 1, 9)])
                    self.assertEqual(bool(asked), cut % 4 == 1, cut)
                    self.assertEqual((folder / 'receipts').read_text().splitlines(), list('12345678'))
                    self.assertEqual(h.unfinished(), [], (cut, p.logs))
                    self.assertEqual(len(job.result['results']), 8)
                    if checked:
                        self.assertIn('checked earlier, not re-read', job.speech)
                        self.assertEqual(job.result['earlier'], list('12345678')[:checked])

    def test_order_only_child_of_a_lost_send_stays_done(self):
        with tempfile.TemporaryDirectory() as tmp, profile(Path(tmp), 3) as p:
            first, second, third = p.plan.parts
            for row, app_name in zip(p.rows, ('mail.exe', 'calendar.exe', 'sheet.exe')):
                row['app_name'] = app_name
            first.mode, first.fields, first.order = 'write', ['result'], 'In Mail, send the note.'
            second.mode, second.needs, second.order = 'write', ['1'], 'In Calendar, add tomorrow’s visit.'
            third.needs, third.order = ['1'], 'Copy the result into the sheet.'
            p.goal = ' '.join(part.order for part in p.plan.parts)
            ordinary = p.run
            def work(core, goal, window, turns, desktop):
                if core.mate.part.id == '1':
                    core.crew_dispatch(dict(do='click', id=1), window, dict(role='Button', label='Send'))
                    p.effects.append('send')
                    raise RuntimeError('lost receipt')
                return ordinary(core, goal, window, turns, desktop)
            p.run = work
            self.assertTrue(p.c.start(p.goal, p.plan).done.wait(3))
            run, = p.h.unfinished()
            self.assertEqual(run['state'], ['', 'done', ''])
            broken = json.loads(json.dumps(run))
            broken['trail'] = {}
            with self.assertRaises(ValueError):
                crew.ledger.crew_plan(broken)
            broken = json.loads(json.dumps(run))
            broken['crew']['parts'][1]['order'] = third.order
            with self.assertRaises(ValueError):
                crew.ledger.crew_plan(broken)
            asked = []
            p.s.approve = lambda what, *a, **kw: asked.append(what) or False
            resumed = resume(p)
            self.assertTrue(resumed.done.wait(3))
            self.assertEqual(len(asked), 1)
            self.assertEqual(p.effects.count('send'), 1)
            self.assertEqual([call[0] for call in p.calls], [2])
            self.assertEqual(resumed.result['earlier'], ['2'])

    def test_reused_window_handle_is_not_an_identity(self):
        with tempfile.TemporaryDirectory() as tmp, profile(Path(tmp), case='all') as p:
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(p.entered.wait(2))
            p.c.stop()
            p.go.set()
            self.assertTrue(job.done.wait(3))
            p.rows[0]['title'], p.rows[1]['title'] = 'Unrelated notes', 'Practice 1'
            resumed = resume(p)
            self.assertTrue(resumed.done.wait(3))
            self.assertNotIn(1, p.values)
            self.assertEqual(p.values[2], 'Orchid 1')
            self.assertEqual(p.h.unfinished()[0]['state'][:2], ['done', ''])

    def test_stop_does_not_wait_for_the_journal(self):
        with tempfile.TemporaryDirectory() as tmp, profile(Path(tmp), case='all') as p:
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(p.entered.wait(2))
            writing, release, stopped = threading.Event(), threading.Event(), threading.Event()
            save = p.h.save
            def slow():
                writing.set()
                release.wait(3)
                save()
            p.h.save = slow
            try:
                p.go.set()
                self.assertTrue(writing.wait(2))
                threading.Thread(target=lambda: (p.c.stop(), stopped.set())).start()
                self.assertTrue(stopped.wait(1), 'stop waited for habits.json')
            finally:
                release.set()
            self.assertTrue(job.done.wait(3))
            self.assertFalse(p.effects)

    def test_broken_progress_never_starts_a_worker(self):
        with tempfile.TemporaryDirectory() as tmp, profile(Path(tmp), case='all') as p:
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(p.entered.wait(2))
            p.c.stop()
            p.go.set()
            self.assertTrue(job.done.wait(3))
            p.h.unfinished()[0]['checked']['alien'] = 'no such part'
            with patch.object(app.parts, 'now', return_value={'brain': {'use': 'chatgpt'}}):
                reply = p.s.start_crew('Go on with it', p.s.epoch)
            self.assertEqual(reply['status'], 'failed')
            self.assertFalse(p.effects)

    def test_ambiguous_receipt_needs_a_fresh_yes(self):
        with tempfile.TemporaryDirectory() as tmp, profile(Path(tmp)) as p:
            send_script(p)
            def lost(core, order, window, turns, view):
                core.crew_dispatch(dict(do='key', keys='enter'), window, None)
                p.c.stop()
                return dict(status='stopped')
            p.run = lost
            self.assertTrue(p.c.start(p.goal, p.plan).done.wait(3))
            send_script(p)
            asked = []
            p.s.approve = lambda what, *a, **kw: asked.append(what) or False
            job = resume(p)
            self.assertTrue(job.done.wait(3))
            self.assertEqual(len(asked), 1)
            self.assertNotIn('1', (Path(tmp) / 'receipts').read_text().splitlines())
            self.assertEqual(p.h.unfinished()[0]['state'][0], '')

    def test_stop_forget_and_ordinary_slot(self):
        with tempfile.TemporaryDirectory() as tmp, profile(Path(tmp), case='all') as p:
            old = p.h.state['course'] = course.new('morning', ['open notes'])
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(p.entered.wait(2))
            self.assertIs(p.h.state['course'], old)
            self.assertEqual(len(p.h.unfinished()), 2)
            self.assertIn('Practice 8', p.h.list_unfinished())
            p.h.forget_run(p.h.numbered(2))
            p.c.stop()
            p.go.set()
            self.assertTrue(job.done.wait(3))
            self.assertEqual(p.h.unfinished(), [old])
            self.assertNotIn('Orchid', p.h.path.read_text())

    def test_short_and_private_are_memory_only(self):
        for n, private in ((2, False), (8, True)):
            with tempfile.TemporaryDirectory() as tmp, profile(Path(tmp), n, 'all') as p:
                if private:
                    p.goal += ' password is verysecretword'
                job = p.c.start(p.goal, p.plan)
                self.assertTrue(p.entered.wait(2))
                p.c.stop()
                p.go.set()
                self.assertTrue(job.done.wait(3))
                self.assertEqual(len(p.h.unfinished()), 1)
                self.assertNotIn('verysecretword', p.h.list_unfinished())
                self.assertFalse(p.h.path.exists() and 'Orchid' in p.h.path.read_text())


class Limits(unittest.TestCase):
    def test_parts_and_width(self):
        with tempfile.TemporaryDirectory() as tmp, profile(Path(tmp)) as p:
            (p.s.data / 'settings.json').write_text(json.dumps(dict(crew_width=2, crew_parts=5)))
            p.plan.width = 100
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(job.done.wait(3))
            self.assertEqual(job.width, 2)
            self.assertEqual(len(p.effects), 5)
            self.assertEqual(len(p.h.unfinished()), 1)
            self.assertIn('go on', job.speech.lower())
            self.assertEqual(sum('80%' in m.get('text', '') for m in p.s.pushed), 1)

    def test_deadline_share_and_stop(self):
        for way in ('time', 'plan', 'stop', 'override'):
            with self.subTest(way=way), patch.object(meter, 'book', meter.Book()), \
                    tempfile.TemporaryDirectory() as tmp, profile(Path(tmp), case='all') as p:
                def usage(n): meter.book.plan('ChatGPT', [(meter.window(300), n, 0), (meter.window(10080), 100, 0)])
                usage(50)
                job = p.c.start(p.goal, p.plan)
                self.assertTrue(p.entered.wait(2))
                if way == 'override':
                    self.assertTrue(p.c.command('Use as much as you need.'))
                if way == 'time':
                    job.budget.started -= 20 * 60
                else:
                    usage(75)
                if way == 'stop':
                    p.c.stop()
                job.wake.set()
                if way != 'override':
                    self.assertTrue(job.off.wait(1))
                p.go.set()
                self.assertTrue(job.done.wait(3))
                self.assertEqual(len(p.effects), 8 if way == 'override' else 0)
                self.assertEqual('go on' in job.speech.lower(), way in ('time', 'plan'))

    def test_default_part_limit_then_finish_the_open_part(self):
        with tempfile.TemporaryDirectory() as tmp, profile(Path(tmp), 61) as p:
            p.plan.width = 100
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(job.done.wait(10), p.logs)
            self.assertEqual(job.width, 6)
            self.assertEqual(len(p.effects), 60)
            self.assertEqual(p.h.unfinished()[0]['state'], ['done'] * 60 + [''])
            resumed = resume(p, 'Use as much as you need.')
            self.assertTrue(resumed.done.wait(3))
            self.assertTrue(resumed.budget.more)
            self.assertEqual(sorted(i for i, *_ in p.effects), list(range(1, 62)))
            self.assertFalse(p.h.unfinished())
            another = crew.Crew(p.s).start(p.goal, p.plan)
            self.assertFalse(another.budget.more)
            another.crew.stop()
            self.assertTrue(another.done.wait(3))

    def test_only_the_active_service_and_only_positive_increases(self):
        with patch.object(meter, 'book', meter.Book()), patch.object(meter.time, 'time', return_value=1999999900):
            def usage(who, n, reset=2000000000):
                meter.book.plan(who, [(meter.window(300), n, reset), (meter.window(10080), 100, reset)])
            usage('Claude', 10)
            usage('ChatGPT', 50)
            b = meter.CrewBudget(None, 'chatgpt')
            usage('Claude', 100)
            self.assertFalse(b.check())
            usage('ChatGPT', 70)
            self.assertFalse(b.check())
            self.assertTrue(b.warned)
            usage('ChatGPT', 45)
            self.assertFalse(b.check())
            usage('ChatGPT', 5, 2000020000)
            self.assertEqual(b.check(), 'five-hour plan')

    def test_planner_cannot_fall_through_to_solo_at_the_limit(self):
        with tempfile.TemporaryDirectory() as tmp, profile(Path(tmp), case='all') as p:
            (p.s.data / 'settings.json').write_text('{"crew_calls":5}')
            calls = []
            def plan(*args):
                model = Box(ask=lambda *a: calls.append(1), rest=lambda: None, late=False)
                meter.watch(model, dict(use='chatgpt', model='script'))
                for _ in range(20):
                    model.ask('another wave')
            with patch.object(app.parts, 'now', return_value={'brain': {'use': 'chatgpt'}}), \
                    patch.object(crewmind, 'plan', side_effect=plan):
                reply = p.s.start_crew(p.goal, p.s.epoch)
            self.assertEqual(len(calls), 5)
            self.assertTrue(reply, 'would have replayed the request through the ordinary model')
            self.assertEqual(reply['status'], 'ask')
            self.assertIn('go on', reply['say'].lower())
            self.assertFalse(p.effects)
            self.assertIn(p.goal[:80], p.h.list_unfinished())
            with patch.object(app.parts, 'now', return_value={'brain': {'use': 'chatgpt'}}), \
                    patch.object(crewmind, 'plan', return_value=p.plan):
                reply = p.s.start_crew('Go on with it', p.s.epoch)
                self.assertTrue(reply.get('crew'))
                self.assertTrue(p.entered.wait(2))
                job = p.s.crew.job
                p.go.set()
                self.assertTrue(job.done.wait(3))
            self.assertEqual(len(p.effects), 8)
            self.assertFalse(p.h.unfinished())

    def test_forever_questions(self):
        with tempfile.TemporaryDirectory() as tmp, profile(Path(tmp)) as p:
            (p.s.data / 'settings.json').write_text('{"crew_calls":5}')
            calls = []
            def work(*a):
                model = Box(ask=lambda *a: calls.append(1), rest=lambda: None, late=False)
                meter.watch(model, dict(use='chatgpt', model='script'))
                for _ in range(20):
                    model.ask('next')
                return dict(status='failed')
            p.run = work
            job = p.c.start(p.goal, p.plan)
            self.assertTrue(job.done.wait(3))
            self.assertEqual(len(calls), 5, p.logs)
            self.assertIn('go on', job.speech.lower())
            self.assertEqual(sum('80%' in m.get('text', '') for m in p.s.pushed), 1)


if __name__ == '__main__':
    if sys.argv[1:2] == ['crash']:
        with profile(Path(sys.argv[2])) as practice:
            send_script(practice, int(sys.argv[3]))
            practice.c.start(practice.goal, practice.plan).done.wait(5)
            raise AssertionError(practice.logs)
    else:
        unittest.main()
