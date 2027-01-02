"""Recorded two-turn requests that must not survive a spoken or typed cancellation."""
import time, unittest, sys, threading
from unittest.mock import Mock, patch
from types import SimpleNamespace
from queued_choice_test import Check, Ordinary, Complete, Enqueued, app

class Cancellation(Check):
    def setUp(self):
        super().setUp()
        s=self.s
        s.called_off=app.Session.called_off.__get__(s)
        s.standing=s.trying=s.begun=s.delivering=s.put_by=None
        s.owed=s.covered=s.over=s.stilled=s.cut=s.near=s.turned=s.lined=0
        s.chess_report=s.saying=""
        s.speaking=s.ringing=s.playing=False
        s.showing=threading.RLock()
        s.ears.level=s.ears.peak=.1
        s.traced=[]; s.handed=[]; s.since=[]; s.turn=[]; s.taken=0
        s.terppilot.roll=SimpleNamespace(on=False,stop=Mock())
        s.terppilot.clear=threading.Event()
        s.terppilot.brain=s.terppilot.serving=None
        s.dictation.drop=Mock()
        s.routine=lambda:False
        s.followed=lambda:None
        s.answer=Mock()
        self.h.stop=Mock()
        self.h.busy=lambda:False
        s.voice.go_on=s.later=Mock()
        s.voice.know=Mock()
        self.enterContext(patch.object(app.extras,'those',return_value=[]))
        ad=self.apps['t3']
        ad.workspaces.append(dict(ad.workspaces[0],id='b',title='Moon'))

    def input(self,text,spoken=False):
        s=self.s
        with patch.object(app.Errand,'get',side_effect=Enqueued()):
            try:
                if spoken=='service':
                    s.settled(text,time.perf_counter()-.2)
                elif spoken=='local':
                    end=time.perf_counter()
                    s.turn_here(text,end-.2,end)
                    if s.piece[0]:
                        s.turn_over(*s.piece,s.epoch)
                else:
                    s.written(text)
            except Enqueued: pass
        if not s.jobs.empty():
            with self.assertRaises((Complete,Ordinary)):
                s.carry_out()

    def ask(self,alias):
        self.input('Hey use '+alias+' and check the build')
        self.assertTrue(self.a.direct_pending())
        self.assertIn('Beacon',str(self.h.spoken))
        self.assertFalse(self.sink)
        self.assertFalse(self.s.active)

    def test_fresh(self):
        self.ask('Tiki Code')
        self.input('Cancel','local')
        self.assertFalse(self.a.direct_pending())
        self.input('Hey use T3 Code and check the tests')
        self.assertTrue(self.a.direct_pending())
        self.input('Beacon')
        self.assertEqual(self.sink,[('t3','a','check the tests')])

    def hermes_menu(self):
        ad = self.apps['hermes']
        ad.chats = [ad.row('a', 'Amber', 'turn-a'), ad.row('b', 'Blue', 'turn-b')]
        self.input('Stop Hermes')
        self.assertTrue(self.a.direct_pending())
        self.assertIn('Blue', str(self.h.spoken))
        self.assertFalse(self.sink)

    def spoken_choice(self, stop, reply, mode):
        s = self.s
        ad = self.apps["hermes"]
        ad.chats = [ad.row("a", "Login", "one"), ad.row("b", "Billing", "two")]
        if not stop:
            # The default is automatic; "other" can mean either remaining chat.
            if mode != "named":
                ad.chats = [ad.row("a", "Login"), ad.row("b", "Billing")]
            ad.chats.insert(0, dict(ad.row("current", "Current"), updated=time.time()))
        s.near = s.ears.peak = s.ears.level = 1
        s.news, s.last, self.h.heard = [], None, Mock()
        s.in_video = lambda *_: False
        s.played = app.Session.played.__get__(s)
        s.far = app.Session.far.__get__(s)
        s.speakers = SimpleNamespace(theirs=lambda *_: False, surely=lambda *_: False)
        captured = time.perf_counter()
        if mode != "quiet":
            self.input("Stop Hermes" if stop else "Hey Hermes, the other chat, draft a plan", "local")
            self.assertTrue(self.a.direct_pending())
            self.assertIn("Billing", self.h.spoken[-1])
            self.assertFalse(self.sink)
        if mode == "fresh":
            self.input(reply, "local")
        elif mode in ("late", "global", "old_no"):
            if mode == "old_no":
                s.on_voice("said", dict(text=self.h.spoken[-1], final=False))
            s.turn_here(reply, captured - .2, captured, capture=s.voice_capture())
            if mode == "old_no":
                s.on_voice("said", dict(text=self.h.spoken[-1], final=True))
            if s.piece[0]:
                s.turn_over(*s.piece, s.epoch)
            if not s.jobs.empty():
                with self.assertRaises(Complete):
                    s.carry_out()
        else:
            phrase = self.h.spoken[-1] if mode != "quiet" else "Here's the result."
            s.on_voice("said", dict(text=phrase, final=False))
            if mode == "echo":
                s.speakers.theirs = lambda *_: True
            if mode == "far":
                s.ears.level = .05
            s.voice.hush = Mock()
            self.input(reply, "local")
            if mode == "quiet":
                s.voice.hush.assert_called_once()
                self.h.stop.assert_not_called()
            s.speakers.theirs = lambda *_: False
            s.ears.level = 1
            s.on_voice("said", dict(text=phrase, final=True))
        self.assertFalse(self.sink)
        if mode in ("global", "quiet"):
            self.assertFalse(self.a.direct_pending())
            if mode == "global":
                self.h.stop.assert_called_once()
            return
        keep = mode in ("late", "echo", "named", "far", "old_no", "pause")
        self.assertEqual(self.a.direct_pending(), keep)
        ad.chats.reverse()
        self.input("second one", "local")
        target = "two" if stop or mode == "named" else "draft a plan"
        self.assertEqual(self.sink, [("hermes", "b", target)] if keep else [])
        self.assertFalse(self.h.asked)

    def test_delayed_cancel(self):
        self.enqueue('ui', 'Cancel')
        self.hermes_menu()
        self.delayed.pop()()
        self.assertTrue(self.a.direct_pending())
        self.input('second one')
        self.assertEqual(self.sink, [('hermes', 'b', 'turn-b')])

    def test_delayed_withdrawal(self):
        self.enqueue('ui', 'Neither')
        self.hermes_menu()
        with patch.object(app.Errand, 'get', side_effect=Enqueued()):
            with self.assertRaises(Enqueued):
                self.delayed.pop()()
        with self.assertRaises(Complete):
            self.s.carry_out()
        self.assertTrue(self.a.direct_pending())
        self.input('first one')
        self.assertEqual(self.sink, [('hermes', 'a', 'turn-a')])

    def test_wake_capture_before_menu(self):
        at = time.perf_counter_ns()
        self.hermes_menu()
        self.s.wake = SimpleNamespace(request=SimpleNamespace(entered=at, still=lambda: True), hang_up=Mock())
        self.input('second one')
        self.assertFalse(self.sink)
        self.assertTrue(self.a.direct_pending())
        self.input('Cancel')
        self.s.wake.hang_up.assert_not_called()
        self.s.wake.request.entered = time.perf_counter_ns()
        self.input('Cancel')
        self.assertFalse(self.a.direct_pending())
        self.assertFalse(self.sink)
        self.s.wake.hang_up.assert_called_once()

    def test_global_stop(self):
        self.enqueue('ui', 'Stop everything')
        self.hermes_menu()
        with patch.object(self.a, 'stop', wraps=self.a.stop) as stop:
            self.delayed.pop()()
            stop.assert_called_once()
        self.assertFalse(self.a.direct_pending())
        self.assertFalse(self.sink)

    def test_question_changes_during_cancel(self):
        self.hermes_menu()
        def interleave(text):
            if text == 'Cancel':
                ad = self.apps["hermes"]
                ad.chats = [dict(ad.row("current"), updated=time.time()), ad.row("a", "Amber"), ad.row("b", "Blue")]
                self.input('Hey Hermes, the other chat, review Beacon.py')
            return False
        with patch.object(self.s, 'rung', side_effect=interleave):
            self.input('Cancel')
        self.assertTrue(self.a.direct_pending())
        self.input('first one')
        self.assertEqual(self.sink, [('hermes', 'a', 'review Beacon.py')])

    def handoff(self, channel, point):
        s = self.s
        self.enqueue(channel, 'Hey Hermes, draft a checklist')
        say = s.voice.say = Mock()
        ask = app.door.ask
        def cancel():
            if point == 'spoken':
                s.called_off('Stop', time.perf_counter() - .25)
            else:
                s.written('Stop')
        def door(host, what, action, *args, **kw):
            if point == 'narrate' and (what, action) == ('narrate', 'catch_up'):
                s.stop()
            return ask(host, what, action, *args, **kw)
        if point in ('claim', 'spoken'):
            app.spare.hand.return_value.acquire.side_effect = cancel
        if point == 'queued':
            cancel()
        if point == 'late':
            # No voice engine or thread. Stop arrives just before LocalVoice
            # acquires the lock and tries to enqueue the direct result.
            with patch.object(app.threading, 'Thread'):
                s.voice = app.speech.LocalVoice(Mock(), Mock())
            s.voice.live = True
            enqueue = s.voice.say
            def late(*args, **kw):
                s.stop()
                return enqueue(*args, **kw)
            s.voice.say = late
        take = s.jobs.get
        def pop():
            if s.jobs.empty():
                raise Complete
            return take()
        with patch.object(app.door, 'ask', door), patch.object(app.threading, 'Timer'), patch.object(s.jobs, 'get', pop):
            with self.assertRaises(Complete):
                s.carry_out()
        sent = point in ('normal', 'narrate', 'late')
        self.assertEqual(self.sink, [('hermes', 'new', 'draft a checklist')] if sent else [])
        if point == 'normal':
            say.assert_called_once()
        elif point == 'late':
            self.assertFalse(s.voice.saying)
            self.assertTrue(s.voice.lines.empty())
        else:
            say.assert_not_called()
        if sent and point != 'normal':
            self.assertIsNone(s.last)

    def test_page_menu_leaf_without_submenu(self):
        import knobs
        keys, el = [], SimpleNamespace(CurrentName="Copy", CurrentIsEnabled=True)
        btn = SimpleNamespace(CurrentExpandCollapseState=1)
        page = SimpleNamespace(
            at=dict(pid=1, window_id=2), body=[],
            steady=lambda: page, point=lambda r: (10, 10),
            tap=lambda *a: None, key=lambda k: keys.append(k),
        )
        r = dict(id=1, role="Button", label="More", el=btn)
        with (patch.object(knobs, "tops", side_effect=[[10], [10, 20]]),
              patch.object(knobs, "uia", return_value=(SimpleNamespace(ElementFromHandle=lambda h: h), None)),
              patch.object(knobs, "elements", return_value=[el]),
              patch.object(knobs, "opener", side_effect=lambda x: btn if x is btn else None)):
            with self.assertRaisesRegex(ValueError, "no menu behind it"):
                knobs.page_menu(page, ["Copy", "Plain text"], r)
        self.assertEqual(keys, ["escape"])

    def case(self,alias,cancel,voice,reply):
        self.s.alone=voice not in ('service','service_typed')
        self.ask(alias)
        if cancel:
            self.input(cancel,voice)
        pending=self.a.direct_pending()
        self.input(reply)
        if cancel:
            self.assertFalse(self.sink)
            self.assertFalse(pending)
        else:
            self.assertEqual(self.sink,[('t3','a' if reply=='Beacon' else 'b','check the build')])

if __name__=='__main__':
    suite=unittest.TestSuite()
    for alias,reply in [('T3 Code','second one'),('Tiki Code','Moon'),('T3 Code','Beacon')]:
        for cancel in ('','Stop','Cancel','Cancel that','Never mind'):
            for voice in (['typed','local','service','service_typed'] if cancel else ['typed','service_typed']):
                k=f"test_{alias}_{cancel or 'answer'}_{voice}_{reply}".replace(' ','_')
                setattr(Cancellation,k,lambda self,args=(alias,cancel,voice,reply):self.case(*args))
                suite.addTest(Cancellation(k))
    for channel in ('voice', 'typed'):
        for point in ('normal', 'claim', 'queued', 'spoken', 'narrate', 'late'):
            key = f'test_handoff_{channel}_{point}'
            setattr(Cancellation, key, lambda self, args=(channel, point): self.handoff(*args))
            suite.addTest(Cancellation(key))
    for stop in (True, False):
        for mode, replies in (("barge", ("no", "nope", "no wait")),
                              ("late", ("cancel that", "never mind", "actually, cancel", "no",
                                        "Hey Hermes, never mind", "Hey Hermes, cancel that")),
                              ("fresh", ("Hey Hermes, never mind", "Hey Hermes, cancel that")),
                              ("far", ("no",)), ("old_no", ("no",)), ("pause", ("wait",)),
                              ("echo", ("no",)), ("named", ("Hey Hermes, cancel",)),
                              ("global", ("Stop everything",))):
            for reply in replies:
                key = f"test_voice_{stop}_{mode}_{reply}".replace(" ", "_")
                setattr(Cancellation, key, lambda self, args=(stop, reply, mode): self.spoken_choice(*args))
                suite.addTest(Cancellation(key))
    setattr(Cancellation, "test_quiet_no", lambda self: self.spoken_choice(False, "no", "quiet"))
    suite.addTest(Cancellation("test_quiet_no"))
    suite.addTest(Cancellation("test_fresh"))
    for name in ("test_delayed_cancel", "test_delayed_withdrawal", "test_wake_capture_before_menu", "test_global_stop",
                 "test_question_changes_during_cancel", "test_page_menu_leaf_without_submenu"):
        suite.addTest(Cancellation(name))
    sys.exit(not unittest.TextTestRunner().run(suite).wasSuccessful())
