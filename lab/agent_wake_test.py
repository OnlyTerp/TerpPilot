import unittest
from addressed_test import Joined, Complete, patch, app, wake, Mock, SimpleNamespace, threading
class Proof(Joined):
    def setUp(self):
        super().setUp()
        s=self.s
        s.state='idle'
        s.names=SimpleNamespace()
        s.ears.model=True
        s.ears.feed=Mock()
        s.ears.keep=Mock()
        s.voice.hush=Mock()
        s.played=lambda *a: False
        s.rung=s.ends=s.in_line=s.beside=s.called_off=s.moded=lambda *a: False
        self.enterContext(patch.object(app.door,'ask',side_effect=lambda *a,**k:k.get('other')))
        with patch.object(threading.Thread,'start'):
            self.w=s.wake=wake.Wake(s)
        self.w.use(True,'Hey Terp')
        self.w.sound.get_nowait()
        self.w.judge=SimpleNamespace(address='hermes',alone=False,again=False,lead=0.,request=lambda *a:'')
        self.enterContext(patch.object(wake.ears,'voices',return_value=None))
        self.enterContext(patch.object(wake.words,'extra',return_value=0))
        self.text='Hey Hermes, draft a test plan.'
        self.enterContext(patch.object(wake.ears,'read',side_effect=lambda *a:self.text))
        self.handlers=[]
        start=threading.Thread.start
        self.enterContext(patch.object(threading.Thread,'start',new=lambda t:self.handlers.append(t) if getattr(t._target,'__name__','')=='does' else start(t)))
        self.enterContext(patch.object(threading.Timer,'start',return_value=None))
        self.dispatched=[]
        get=app.Errand.get
        def consume(q,*a,**k):
            self.dispatched.append(self.s.jobs.qsize())
            if self.queued:self.queued()
            with patch.object(s.jobs,'get',side_effect=[s.jobs.get_nowait(),Complete()]):
                with self.assertRaises(Complete):
                    s.carry_out()
            return get(q,timeout=.1)
        self.queued=None
        self.enterContext(patch.object(app.Errand,'get',consume))
    def frames(self,n,loud=False):
        import numpy as np
        for _ in range(n):
            data=np.full(wake.FRAME,6000 if loud else 0,dtype=np.int16).tobytes()
            if self.w.takes(data):
                while not self.w.sound.empty():self.w.take(self.w.sound.get_nowait())
    def begin(self):
        self.s.speakers=SimpleNamespace(theirs=lambda *a:False)
        self.w.hears=lambda x:True
        self.frames(13,True)
        self.frames(wake.REST)
        self.assertEqual(self.w.mode,'said')
    def settle(self,delay=None):
        self.frames(wake.DONE+1)
        if delay:delay()
        for t in self.handlers[:]:t.run()
        self.s.terppilot.run.assert_not_called()
        self.assertFalse(self.h.asked)
    def test_handoff(self):
        self.begin();self.settle()
        self.assertEqual(self.sink,[('hermes','new','draft a test plan.')],str((self.dispatched,self.h.pushed)))
    def test_breath_after_name(self):
        self.text='Hey Hermes.'
        self.begin();self.frames(wake.DONE+10)
        self.assertEqual(self.w.mode,'said')                    # still his turn: only the name so far
        self.assertFalse(self.handlers)
        self.text='Hey Hermes. Draft a test plan.'
        self.frames(13,True);self.settle()
        self.assertEqual([(x[0],x[2].lower()) for x in self.sink],[('hermes','draft a test plan.')])
    def one_breath(self,written,behind,lead=-2.,loud=36,address='omp',alone=False):
        """All of it is over when the slow look wakes: nothing comes in after that."""
        self.text=written
        self.w.judge=SimpleNamespace(address=address,alone=alone,again=False,lead=lead,request=lambda *a:behind)
        self.s.speakers=SimpleNamespace(theirs=lambda *a:False)
        self.w.hears=lambda x:True
        self.frames(loud,True);self.frames(wake.REST)
        self.assertEqual((self.w.mode,self.w.loud),('said',0))
        return self.w.heard()
    def test_short_request_over_before_it_wakes(self):
        self.assertEqual(self.one_breath('Hail on P, check the build.','Hey OMP, check the build.'),'Hey OMP, check the build.')
        self.settle()
        self.assertEqual([(x[0],x[2]) for x in self.sink],[('omp','check the build.')])
    def test_stop_over_before_it_wakes(self):
        for lead in (-2.,-11.4):
            with self.subTest(lead=lead):
                self.assertEqual(self.one_breath('83 code stop','Hey T3 Code, stop.',lead,24,'t3'),'Hey T3 Code, stop.')
                self.w.over()
    def test_one_word_waits_for_more(self):
        self.one_breath('Hail on P','Hey OMP, check.',-5.)
        self.frames(wake.DONE)
        self.assertEqual(self.w.mode,'said')
        self.assertFalse(self.handlers)
        self.text='Hey OMP, check the build.'
        self.frames(13,True);self.settle()
        self.assertEqual([(x[0],x[2]) for x in self.sink],[('omp','check the build.')])
    def test_made_up_behind_the_name(self):
        for behind,lead in (('Hey OMP, B'+'z'*200,-2.),('Hey OMP, F***',-2.),('Hey OMP, you',-2.),("Hey OMP, he's",-2.),('Hey OMP, 8.',-2.),('Hey OMP, please be careful.',-7.8)):
            with self.subTest(behind=behind[:30]):
                self.assertEqual(self.one_breath('Hail on P','' or behind,lead,24),'Hey OMP')
                self.w.over()
    def test_look_wrote_only_the_name(self):
        """The first look may write "Hey, OMP." and leave the rest out. The voice that is kept went on."""
        self.assertEqual(self.one_breath('Hey, OMP.','Hey OMP, check the build.',loud=50,alone=True),'Hey OMP, check the build.')
        self.w.over()
        self.assertEqual(self.one_breath('Hey, OMP.','Hey OMP, check the build.',loud=24,alone=True),'Hey OMP')
    def test_name_lost_when_read(self):
        self.text='Hey homies, draft a test plan.'
        self.w.judge.request=lambda *a:'Hey Hermes, draft a test plan.'
        self.begin();self.settle()
        self.assertEqual(self.sink,[('hermes','new','draft a test plan.')])
    def before_ready(self):
        self.s.speakers=SimpleNamespace(required=True,on=True,monitor_since=0.,theirs=lambda *a:False)
        self.s.ears.model,self.s.ears.up,self.s.ears.want=None,threading.Event(),dict(use='auto')
        self.w.hears=lambda x:True
        self.w.look()
        self.frames(13,True);self.frames(wake.DONE+1)
        self.assertFalse(self.handlers)
    def ready(self):
        self.s.ears.model=True
        self.s.ears.up.set()
        self.w.look()
        self.settle()
    def test_first_request_while_loading(self):
        self.before_ready()
        self.ready()
        self.assertEqual(self.sink,[('hermes','new','draft a test plan.')])
    def test_replaced_input_while_loading(self):
        self.before_ready()
        self.w.hang_up()
        self.ready()
        self.assertFalse(self.handlers)
    def test_monitor_gap_while_loading(self):
        self.before_ready()
        self.s.speakers.monitor_since=wake.time.perf_counter()
        self.ready()
        self.assertFalse(self.handlers)
    def test_lock_while_loading(self):
        self.before_ready()
        with patch.object(wake.native,'locked',return_value=True):self.w.look()
        self.ready()
        self.assertFalse(self.handlers)
    def test_wait_too_long(self):
        self.before_ready()
        self.s.slow_ears=Mock()
        self.frames(200)
        self.ready()
        self.assertFalse(self.handlers)
        self.assertIn('say that again',str(self.h.pushed))
        self.s.slow_ears.assert_called_once()
    def test_monitor_retry(self):
        self.s.speakers=SimpleNamespace(failed="unavailable")
        self.w.look()
        self.assertFalse(self.w.listens())
        self.assertTrue(self.w.monitor_wanted)
        self.assertEqual(self.h.pushed[-1],dict(t="wait",phrase="",on=True))
        self.assertFalse(self.w.takes(b""))
        self.s.speakers.failed=None
        self.w.look()
        self.assertEqual(self.w.told,"Hey Terp")
        self.assertTrue(self.w.listens())
        self.assertTrue(self.w.monitor_wanted)
        self.assertEqual(self.h.pushed[-1],dict(t="wait",phrase="Hey Terp",on=True))
    def test_monitor_disabled(self):
        self.s.speakers=SimpleNamespace(failed="unavailable")
        for locked in (True,None):
            with patch.object(wake.native,"locked",return_value=locked):
                self.w.look()
                self.assertFalse(self.w.listens())
                self.assertFalse(self.w.monitor_wanted)
        self.w.look()
        self.assertTrue(self.w.monitor_wanted)
        self.w.use(False,"Hey Terp")
        self.s.speakers.failed=None
        self.w.look()
        self.assertFalse(self.w.listens())
        self.assertFalse(self.w.monitor_wanted)
    def monitor_reply(self,saved,failed="unavailable"):
        self.s.speakers=SimpleNamespace(required=True,on=False,failed=failed)
        self.s.state="live"
        server=object.__new__(app.Server)
        server.session,server.held=self.s,False
        server.settings=dict(wake=False,silent=False,phrase="Hey Terp")
        def save(**new):
            server.settings.update(new)
            server.waits_for()
            return saved
        server.set=save
        with patch.object(app.parts,"now",return_value={"ears":{"use":"auto"}}),patch.object(app.silent,"on",False):
            reply=server.spoken_wake(self.s,True)
            self.assertIn("paused",reply)
            self.assertIn("PC audio",reply)
            self.assertEqual("couldn't save" in reply,not saved)
            self.assertFalse(self.w.listens())
            self.assertTrue(self.w.monitor_wanted)
            app.silent.on=True
            server.waits_for()
            self.assertFalse(self.w.monitor_wanted)
    def test_monitor_spoken(self):
        self.monitor_reply(True)
    def test_monitor_failed_save(self):
        self.monitor_reply(False)
    def test_monitor_starting(self):
        self.monitor_reply(True,None)
    def test_monitor_order(self):
        m=self.s.speakers=SimpleNamespace(required=True,on=False,failed=None,theirs=Mock())
        self.w.look()
        self.assertFalse(self.w.listens())
        self.assertTrue(self.w.monitor_wanted)
        m.monitor_since=wake.time.perf_counter()
        self.w.look()
        self.assertFalse(self.w.listens())
        m.on=True
        self.w.look()
        self.assertTrue(self.w.listens())
        m.theirs.assert_not_called()
    def test_monitor_changed_during_recognition(self):
        m=self.s.speakers=SimpleNamespace(required=True,on=True,monitor_since=0.,theirs=lambda *a:False)
        def hears(x):
            m.monitor_since=wake.time.perf_counter()
            return True
        self.w.hears=hears
        self.frames(13,True);self.frames(wake.REST)
        self.assertFalse(self.w.mode)
    def test_monitor_restarted_after_read(self):
        self.begin()
        m=self.s.speakers=SimpleNamespace(required=True,on=True,monitor_since=0.,theirs=lambda *a:False)
        def restart():
            m.monitor_since=wake.time.perf_counter()
        self.settle(restart)
        self.assertTrue(self.handlers)
        self.assertFalse(self.sink)
    def test_monitor_restarted_in_queue(self):
        self.begin()
        m=self.s.speakers=SimpleNamespace(required=True,on=True,monitor_since=0.,theirs=lambda *a:False)
        def restart():
            m.monitor_since=wake.time.perf_counter()
        self.queued=restart
        self.settle()
        self.assertTrue(self.dispatched)
        self.assertFalse(self.sink)
    def held_monitor(self,restart):
        self.s.names.look=Mock()
        m=self.s.speakers=SimpleNamespace(required=True,on=True,monitor_since=0.,theirs=lambda *a:False)
        self.w.use(False,"Hey Terp")
        self.w.press();self.frames(13,True);self.w.release(True)
        def released():
            self.assertFalse(self.w.mode)
            self.assertFalse(self.w.monitor_wanted)
            m.on=False
            if restart:
                m.monitor_since=wake.time.perf_counter()
                m.on=True
        self.settle(released)
        self.assertTrue(self.handlers)
    def test_monitor_held_release(self):
        self.held_monitor(False)
        self.assertEqual(self.sink,[('hermes','new','draft a test plan.')])
    def test_monitor_held_restart(self):
        self.held_monitor(True)
        self.assertFalse(self.sink)
    def test_disabled(self):
        self.w.use(False,'Hey Terp');self.frames(13,True);self.settle()
        self.assertFalse(self.handlers)
    def test_disable_after_wake(self):
        self.begin();self.w.use(False,'Hey Terp');self.settle()
        self.assertFalse(self.sink)
    def test_disable_after_read(self):
        self.begin();self.settle(lambda:self.w.use(False,'Hey Terp'))
        self.assertFalse(self.sink)
    def test_queued_disable(self):
        self.queued=lambda:self.w.use(False,'Hey Terp')
        self.begin();self.settle()
        self.assertFalse(self.sink)
    def asks(self):
        """Never sent on a guess, and never dropped without a word."""
        self.assertFalse(self.sink)
        self.assertIn('What should Hermes do?',str(self.h.pushed))
    def test_changed_address(self):
        self.text='Hey OMP, check the build.'
        self.begin();self.frames(80);self.settle()
        self.asks()
    def test_hangup(self):
        self.begin();self.settle(self.w.hang_up)
        self.assertFalse(self.sink)
    def test_queued_stop(self):
        self.queued=self.w.hang_up
        self.begin();self.settle()
        self.assertFalse(self.sink)
    def test_off_on(self):
        self.begin();self.w.use(False,'Hey Terp');self.w.use(True,'Hey Terp');self.settle()
        self.assertFalse(self.sink)
    def test_during_detection(self):
        def hears(x):
            self.w.use(False,'Hey Terp')
            return True
        self.s.speakers=SimpleNamespace(theirs=lambda *a:False)
        self.w.hears=hears
        self.frames(13,True);self.frames(wake.REST);self.settle()
        self.assertFalse(self.sink)
    def test_after_dequeue(self):
        push=self.s.push
        def received(**evt):
            if evt.get('do')=='progress':self.w.use(False,'Hey Terp')
            push(**evt)
        self.s.push=received
        self.begin();self.settle()
        self.assertFalse(self.sink)
        self.assertTrue(any(e.get('state')=='stopped' for e in self.h.pushed))
    def test_changed_phrase(self):
        self.begin();self.w.use(True,'Hello Pilot');self.settle()
        self.assertFalse(self.sink)
    def test_unchanged_phrase(self):
        self.begin();self.w.use(True,'Hey Terp');self.settle()
        self.assertEqual(self.sink,[('hermes','new','draft a test plan.')])
    def test_live(self):
        self.text='Hey, use Tiki Code and check the build'
        self.w.judge.address='t3'
        self.begin();self.s.state='live';self.settle()
        self.assertEqual(self.sink,[('t3','a','check the build')])
    def test_held(self):
        self.s.names.look=Mock()
        self.w.press();self.frames(13,True)
        self.w.use(False,'Hey Terp')
        self.w.release(True)
        self.settle()
        self.assertEqual(self.sink,[('hermes','new','draft a test plan.')])
    def test_lock_cycle(self):
        self.begin()
        with patch.object(wake.native,'locked',return_value=True):self.w.look()
        self.w.look()
        self.settle()
        self.assertFalse(self.sink)
    def test_no_destination(self):
        self.text='review the tests'
        self.begin();self.frames(80);self.settle()
        self.asks()
    def test_omp(self):
        self.text='Hey OMP, check the build'
        self.w.judge.address='omp'
        self.begin();self.settle()
        self.assertEqual(self.sink,[('omp','new','check the build')])
    def test_late_hangup(self):
        push=self.s.push
        def received(**evt):
            if evt.get('step')=='Sending':self.w.hang_up()
            push(**evt)
        self.s.push=received
        self.begin();self.settle()
        self.assertFalse(self.sink)
        self.assertTrue(any(e.get('state')=='stopped' for e in self.h.pushed))
if __name__=='__main__':
    unittest.main(defaultTest=['Proof.'+x for x in vars(Proof) if x.startswith('test_')])
