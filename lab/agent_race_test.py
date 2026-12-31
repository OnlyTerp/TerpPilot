"""Only fake adapters. Events force the exact ordering, no sleep or polling."""
from concurrent.futures import ThreadPoolExecutor
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import agent_direct_test as support
import addressed, native

class Race(support.Direct):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(native,'locked',return_value=False))
        self.s=self.h.s=SimpleNamespace(address_sent=None,hears_now=lambda:(False,0),host=self.h,push=self.h.push,epoch=1,from_phone=lambda:False,
            terppilot=SimpleNamespace(guest=False,halted=False))
        self.h.terppilot=self.s.terppilot
        self.h.addons={'agents':self.a}
        self.pool=self.enterContext(ThreadPoolExecutor(max_workers=3))
        self.ad=self.apps['hermes']
        self.goal='Hey Hermes, draft a test plan.'
    def call(self,goal=None):
        now=self.s.epoch
        return addressed.run(self.s,goal or self.goal,lambda:now!=self.s.epoch)
    def pause(self,obj,name,after=False):
        reached,released=threading.Event(),threading.Event()
        original=getattr(obj,name)
        def wrap(*args,**kw):
            if after: value=original(*args,**kw)
            reached.set()
            assert released.wait(5)
            return value if after else original(*args,**kw)
        self.enterContext(patch.object(obj,name,wrap))
        self.addCleanup(released.set)
        return reached,released
    def pending(self):
        ad=self.apps['t3']
        ad.workspaces.append(dict(ad.workspaces[0],id='b',title='Moon'))
        self.assertEqual(self.call('Hey use T3 Code and check the build')['status'],'ask')
        self.assertTrue(self.a.direct_pending())
    def abort(self):
        self.s.epoch+=1
        self.a.stop()
    def panel_stop(self,stage,everything=True):
        # A panel send has no foreground cancellation predicate. Use the real
        # receipt check, registration and saved file, with a fake T3 thread.
        ad=self.apps['t3']
        ad.chats=[ad.row()]
        self.a.shown_t3=self.a.panel_views('t3',ad.chats)
        request=dict(do='send',app='t3',id='abc',view=self.a.shown_t3['abc'][1],text='check the build')
        self.a.file=self.h.data/'agents_open.json'
        turn=self.a.book.return_value=support.agents.agentlog.Turn(windows=support.agents.agentlog.BEFORE[True])
        self.a.seen.side_effect=type(self.a).seen.__get__(self.a)
        self.follow.side_effect=type(self.a).follow.__get__(self.a)
        ad.landed=lambda *_:'landed'
        self.a.stay=lambda mine,*_:mine['gone'].wait(5)
        ready,go=self.pause(ad,'landed') if stage=='poll' else self.pause(self.h,'push',after=True)
        send=self.pool.submit(self.a.clicked,request)
        self.assertTrue(ready.wait(3))
        self.s.epoch+=1
        if everything:self.a.stop()
        else:self.a.letgo()
        before=len(self.h.pushed)
        go.set()
        send.result(4)
        self.assertEqual(self.sink,[('t3','abc','check the build')])
        self.assertEqual([p['ok'] for p in self.h.pushed if p.get('do')=='sent'],[True])
        self.assertEqual(len(self.a.open),int(not everything))
        self.assertEqual(len(self.a.saved(self.a.file)['open']),int(not everything))
        self.assertEqual(turn.over is None,not everything)
        sent=[p for p in self.h.pushed[before:] if p.get('do')=='sent' and p.get('waiting')]
        self.assertEqual(len(sent),int(not everything and stage=='poll'))
        if not everything:
            mine,=self.a.open.values()
            self.assertFalse(mine['gone'].is_set())
            self.a.stop()
            self.assertTrue(mine['gone'].is_set())
            with self.a.lock:
                self.assertFalse(self.a.saved(self.a.file)['open'])
    def test_stop_everything_during_panel_poll(self): self.panel_stop('poll')
    def test_stop_everything_inside_panel_notification(self): self.panel_stop('sent')
    def test_plain_stop_keeps_panel_wait(self): self.panel_stop('poll',everything=False)
    def test_single_use(self):
        step=self.a.direct_request(self.goal)
        gate=threading.Barrier(3)
        def run():
            gate.wait(4)
            return self.a.direct_run(step,cancelled=lambda:False)['status']
        self.assertCountEqual(self.pool.map(lambda _:run(),range(3)),['done','fail','fail'])
        self.assertEqual(len(self.sink),1)
    def test_parallel(self):
        ready,go=self.pause(self.ad,'new')
        first=self.pool.submit(self.call)
        self.assertTrue(ready.wait(3))
        second=self.call('Hey OMP, check the build')
        go.set()
        self.assertEqual((first.result(4)['status'],second['status']),('done','done'))
        self.assertCountEqual(self.sink,[('hermes','new','draft a test plan.'),('omp','new','check the build')])
        self.assertEqual(len({p['id'] for p in self.h.pushed if p.get('do')=='status'}),2)
    def stop_at(self,stage,after=False,existing=False,new_choice=False):
        if existing:self.ad.chats=[self.ad.row()]
        ready,go=self.pause(self.ad if stage in ('new','send','list') else self.a,stage,after)
        first=self.pool.submit(self.call)
        self.assertTrue(ready.wait(3))
        self.abort()
        if new_choice:self.pending()
        go.set()
        answer=first.result(4)
        self.assertEqual((answer['status'],answer['say']),('stopped',''))
        self.assertEqual(len(self.sink), int(after or stage in ('seen','follow')))
        if new_choice:
            self.assertTrue(self.a.direct_pending(),'stopped operation erased newer project choice')
            self.assertEqual(self.call('Beacon')['status'],'done')
        else:
            self.assertFalse([p for p in self.h.pushed if p.get('do')=='sent'])
            self.follow.assert_not_called()
    def test_before_dispatch(self): self.stop_at('list')
    def test_in_adapter(self): self.stop_at('new')
    def test_after_new(self): self.stop_at('new',True)
    def test_after_send(self): self.stop_at('send',True,True)
    def test_late_seen(self): self.stop_at('seen')
    def test_late_choice(self): self.stop_at('seen',new_choice=True)
    def test_cancelled_input(self):
        self.pending()
        old=addressed.run(self.s,'Moon',lambda:True)
        self.assertEqual(old['status'],'stopped')
        self.assertTrue(self.a.direct_pending(),'expired input consumed current choice')
    def test_overlap_ambiguous(self):
        self.ad.chats=[self.ad.row('old','Beacon'),self.ad.row('slow','Moon')]
        ready,go=self.pause(self.ad,'list')
        first=self.pool.submit(self.call)
        self.assertTrue(ready.wait(3))
        self.pending()
        go.set()
        old=first.result(4)
        self.assertEqual(self.call('Beacon')['status'],'done')
        self.assertEqual(self.sink,[('t3','a','check the build')], old)
    def test_after_send_binding(self):
        self.stop_at('send',True,True)
        self.assertFalse(self.a.last,'stopped delivery revived last-chat binding')
    def test_after_stop_new_binding(self):
        self.ad.chats=[self.ad.row('old')]
        ready,go=self.pause(self.ad,'send',True)
        first=self.pool.submit(self.call)
        self.assertTrue(ready.wait(3))
        self.abort()
        self.ad.chats=[]
        self.assertEqual(self.call('Hey Hermes, review the new work')['status'],'done')
        self.assertEqual(self.a.last['hermes'][0]['id'],'abc')
        go.set()
        self.assertEqual(first.result(4)['status'],'stopped')
        self.assertEqual(self.a.last['hermes'][0]['id'],'abc')

if __name__=='__main__':unittest.main(defaultTest='Race',verbosity=2)
