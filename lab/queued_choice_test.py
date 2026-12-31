"""Two turns with no time travel: capture who could actually have heard the question."""
import sys, unittest, time
from unittest.mock import patch
from origin_test import Origin, Ordinary, Complete, app

class Enqueued(BaseException):
    pass

class Check(Origin):
    def setUp(self):
        super().setUp()
        self.s.jobs=app.outside.Jobs()
        self.s.line=app.late.Line(self.s)
        self.s.in_line=app.Session.in_line.__get__(self.s)
        self.s.missing=lambda head,step: 0.0          # he has been quiet for long. The wait before a message has its own test, pauses_test.py
        self.server=object.__new__(app.Server)
        self.server.session=self.s
        self.delayed=[]

    def enqueue(self,kind,text):
        s=self.s
        with patch.object(app.Errand,'get',side_effect=Enqueued()):
            if kind=='ui':
                with patch.object(app.threading,'Thread') as thread:
                    self.server.asks(dict(t='type',text=text))
                    self.delayed.append(thread.call_args.kwargs['target'])
            elif kind=='typed':
                with self.assertRaises(Enqueued): s.written(text)
            elif kind=='voice':
                s.deliver_turn(text,time.perf_counter(),s.epoch,s.speech_cut,None)
            elif kind=='service':
                s.goes(text,[],None,True)
            else:
                with self.assertRaises(Enqueued):
                    s.errand(text,None,waits=True,phone='fixture' if kind=='phone' else False)

    def pair(self,kind,after=False,text='second one'):
        ad=self.apps['t3']
        ad.workspaces.append(dict(ad.workspaces[0],id='b',title='Moon'))
        s=self.s
        self.enqueue('typed','Hey use T3 Code and check the build')
        if not after:
            self.enqueue(kind,text)
            self.assertFalse(self.a.direct_pending())
            self.assertFalse(self.h.spoken)
        self.assertEqual(s.jobs.qsize(),1 if after or kind=='ui' else 2)
        with self.assertRaises(Complete):
            s.carry_out()
        self.assertTrue(self.a.direct_pending())
        self.assertFalse(self.sink)
        self.assertIn('Beacon',str(self.h.spoken))
        if after:
            self.enqueue(kind,text)
        if self.delayed:
            with patch.object(app.Errand,'get',side_effect=Enqueued()):
                with self.assertRaises(Enqueued):
                    self.delayed.pop()()
        self.assertEqual(s.jobs.qsize(),1)
        with self.assertRaises((Complete,Ordinary)):
            s.carry_out()
        if text.startswith('Hey Hermes'):
            self.assertEqual(self.sink,[('hermes','new','review the code')])
        elif not after and kind in ('typed','ui'):
            self.assertEqual(self.sink,[])
            self.assertTrue(self.a.direct_pending())
            self.assertIn('before I asked',str(self.h.spoken))
            self.enqueue('typed','Beacon')
            with self.assertRaises(Complete):
                s.carry_out()
            self.assertEqual(self.sink,[('t3','a','check the build')])
        else:
            self.assertEqual(self.sink,[('t3','b','check the build')] if after and kind in ('typed','voice','ui') else [])
    def test_pre_typed(self): self.pair('typed')
    def test_pre_named(self): self.pair('typed',text='Moon')
    def test_post_typed(self): self.pair('typed',True)
    def test_pre_voice(self): self.pair('voice')
    def test_post_voice(self): self.pair('voice',True)
    def test_background(self): self.pair('background')
    def test_phone(self): self.pair('phone')
    def test_service(self): self.pair('service')
    def test_ui_delayed_worker(self): self.pair('ui')
    def test_ui_new_answer(self): self.pair('ui',True)
    def test_unrelated_direct(self): self.pair('typed',text='Hey Hermes, review the code')

    def replaced_voice(self, delayed=False):
        ad=self.apps['t3']
        ad.workspaces.append(dict(ad.workspaces[0],id='b',title='Moon'))
        s=self.s
        self.enqueue('typed','Hey use T3 Code and check the old build')
        with self.assertRaises(Complete):
            s.carry_out()
        self.assertIn('2: Moon',self.h.spoken[-1])
        self.enqueue('typed','Hey use T3 Code and check the new build')
        ended=time.perf_counter()
        if not delayed:
            self.enqueue('voice','second one')
            self.assertEqual(s.jobs.qsize(),2)
        ad.workspaces.reverse()
        with self.assertRaises(Complete):
            s.carry_out()
        self.assertIn('2: Beacon',self.h.spoken[-1])
        if delayed:
            # The words ended before the new question, but recognition finished later.
            s.deliver_turn('second one',ended,s.epoch,s.speech_cut,None)
        self.assertEqual(s.jobs.qsize(),1)
        self.assertEqual(s.jobs.queue[0][3],'local-final')
        with self.assertRaises(Complete):
            s.carry_out()
        self.assertEqual(self.sink,[])
        self.assertTrue(self.a.direct_pending())
        self.assertIn('before I asked',self.h.spoken[-1])
        self.enqueue('voice','first one')
        with self.assertRaises(Complete):
            s.carry_out()
        self.assertEqual(self.sink,[('t3','b','check the new build')])
        self.assertFalse(self.a.direct_pending())
        self.assertTrue(s.jobs.empty())

    def test_game_result_stays_with_its_order(self):
        s = self.s
        first = 'Make a game, add a timer and then play it'
        changes = ['Make the jumps higher', 'Give me three lives', 'Change the hero to a cat',
                   'Add a boss at the end', 'Actually, make the timer longer']
        other = ['Open Notepad', 'Set a timer for two minutes', 'What is 12 plus 7?',
                 'Show my downloads', 'Turn up the volume']
        orders = [x for pair in zip(changes, other) for x in pair]
        s.desktop.current.side_effect = None
        s.desktop.current.return_value = None
        messages = []
        s.push = lambda **m: messages.append((m['t'], m.get('text')))
        s.speak = lambda text, **kw: messages.append(('speech', text))
        def run(goal, *a, **kw):
            if goal == first:
                s.terppilot.live_task.game_build = True
                s.steer = app.Session.steer.__get__(s)
                for i, order in enumerate(orders):
                    self.enqueue('voice' if i in (1, 2, 5) else 'typed', order)
                self.assertFalse(s.terppilot.live_task.switched)
            return dict(status='fail', say='Result: ' + goal, steps=[], calls=0)
        s.terppilot.run.side_effect = run
        self.enqueue('typed', first)
        with self.assertRaises(Complete):
            s.carry_out()
        self.assertEqual(s.jobs.qsize(), 10)
        self.assertEqual([x for x in messages if x[0] == 'job'], [('job', first)])
        self.assertEqual(sum('queued' in (text or '').lower() for _, text in messages), 10)
        for order in orders:
            with self.assertRaises(Complete):
                s.carry_out()
        self.assertEqual([x for x in messages if x[0] in ('job', 'result')],
                         [x for goal in [first, *orders] for x in (('job', goal), ('result', 'Result: ' + goal))])

    def test_voice_queued_for_previous_menu(self):
        self.replaced_voice()

    def test_voice_recognized_after_replacement(self):
        self.replaced_voice(delayed=True)

if __name__ == "__main__":
    suite=unittest.TestSuite(Check(k) for k in vars(Check) if k.startswith('test_'))
    sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
