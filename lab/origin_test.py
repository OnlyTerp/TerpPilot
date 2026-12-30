"""Offline owner-input controls. Use lab's real queue, no audio or desktop."""
import unittest, time, sys
from unittest.mock import Mock, patch
from types import SimpleNamespace
from addressed_test import Joined, app, Complete

class Ordinary(BaseException):
    pass

class Origin(Joined):
    raw = "Hey Hermes, draft a checklist"

    def setUp(self):
        super().setUp()
        s=self.s
        s.from_phone = app.Session.from_phone.__get__(s)
        s.dictation=SimpleNamespace(on=False)
        s.off, s.truth, s.head = (0,""), ("",0), None
        s.lined=s.turned=0
        s.silenced=(0,None)
        s.ear=0
        s.played=s.rung=s.steer=s.far=lambda *x,**y:False
        s.ears.model=True
        s.names=None
        s.wake=None
        s.voice.hush=lambda:None
        s.ends=s.in_line=s.beside=lambda *x:False
        s.called_off=lambda *x:None
        s.moded=lambda *x:False
        s.outside=SimpleNamespace(visit=Mock(side_effect=Ordinary()))
        self.h.doing=lambda *x: False
        s.desktop.current.side_effect=Ordinary()
        s.terppilot.run.side_effect=Ordinary()

    def test_inputs(self):
        s=self.s
        for kind in ['phone','background','regular-errand','inbound','guest','service','service-existing']:
            with self.subTest(kind=kind):
                s.going=s.head=None
                s.terppilot.guest=kind=='guest'
                if kind=='inbound':
                    item=app.outside.Job(SimpleNamespace(name='mock',key='example'),"task",dict(goal=self.raw))
                    s.jobs.put((s.epoch,item.verb,[],item))
                elif kind.startswith('service'):
                    if kind=='service-existing':
                        s.head=app.Head(self.raw)
                        s.jobs.put((s.epoch,self.raw,[],s.head))
                    s.goes(self.raw,[],None,True)
                else:
                    b=app.Errand()
                    b.phone='test' if kind=='phone' else False
                    b.waits=kind in ('phone','background')
                    b.here=kind=='guest'
                    s.jobs.put((s.epoch,self.raw,[],b))
                with self.assertRaises(Ordinary):
                    s.carry_out()
                self.assertEqual(self.sink,[])
        s.outside.visit.assert_called_once()

    def test_typed(self):
        s=self.s
        class Enqueued(BaseException): pass
        with patch.object(app.Errand,"get",side_effect=Enqueued()):
            with self.assertRaises(Enqueued):
                s.written(self.raw)
        with self.assertRaises(Complete):
            s.carry_out()
        self.assertEqual(self.sink,[("hermes","new","draft a checklist")])

    def continuation(self,heard,handed):
        s=self.s
        s.alone=False
        original=s.went_on
        def inject(head,step=None):
            s.since, s.turn, s.taken=[],app.words.clean(heard),0
            s.raw=heard
            s.claim=None
            s.ear=time.perf_counter()+.3
            s.passed_on(dict(text=handed,talk=[('user',heard)]))
            self.assertEqual(head.added,handed)
            return original(head,step)
        s.went_on=inject
        self.turn(self.raw)

    def test_same(self):
        # The service wrote both. This PC's ears heard neither.
        self.continuation("for the blue team","for the blue team")
        self.assertEqual(self.sink,[])
        self.assertIn("two versions",str(self.h.spoken))

    def test_difference(self):
        self.continuation("for the blue team","for the red team")
        self.assertEqual(self.sink,[])
        self.assertIn("two versions",str(self.h.spoken))

    def test_exact(self):
        self.continuation("for Beta-1","for Beta 1")
        self.assertEqual(self.sink,[])
        self.assertIn("two versions",str(self.h.spoken))

if __name__=="__main__":
    suite=unittest.TestSuite(Origin(k) for k in vars(Origin) if k.startswith("test_"))
    sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
