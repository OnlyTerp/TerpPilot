"""Real addressed/Agents paths and adapter code. All process and mailbox seams are recorders."""
from types import SimpleNamespace
from unittest.mock import patch
import unittest
import agent_direct_test as support
import addressed, native
from agent_connect.adapters import omp,t3,hermes
from agent_connect.core import ConnectError

class Dispatch(support.Direct):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(native,"locked",return_value=False))
        self.s=self.h.s=SimpleNamespace(address_sent=None,hears_now=lambda:(False,0),host=self.h,push=self.push,epoch=1,from_phone=lambda:False,
            terppilot=SimpleNamespace(guest=False,halted=False))
        self.h.terppilot=self.s.terppilot
        self.h.addons={"agents":self.a}
        self.revoke=lambda:None
        self.mark='Sending'
        self.cli=self.enterContext(patch('subprocess.run',side_effect=OSError("recorded only")))
        def process(command,**options):
            """T3's command is started first and gets its text after the last look. Only that text is a message."""
            if 'thread' not in command: raise AssertionError("process")
            return SimpleNamespace(pid=2**30,poll=lambda:None,kill=lambda:None,returncode=0,
                                   communicate=lambda data=None,timeout=None:(b'',b'') if data is None else self.cli(command,input=data))
        self.popen=self.enterContext(patch('subprocess.Popen',side_effect=process))
        self.start=self.enterContext(patch.object(omp.OmpAdapter,'_start',side_effect=OSError("recorded only")))
        self.mail=self.enterContext(patch.object(omp.mailbox,'hand_over',side_effect=self.hand_over))
        self.enterContext(patch.object(omp,'agent_dir',return_value=str(self.h.data)))
        self.enterContext(patch.object(omp,'program',return_value=str(self.h.data/'omp.exe')))
        self.home=str(self.h.data)
    def hand_over(self,*args,cancelled):
        if cancelled():raise ConnectError("cancelled")
        self.sink.append(('mail',args[1]))
    def push(self,**event):
        self.h.push(**event)
        if event.get('step')==self.mark:self.revoke()
    def call(self,app):
        epoch=self.s.epoch
        result=addressed.run(self.s,'Hey '+app+', check the build',lambda:epoch!=self.s.epoch)
        self.assertIsNotNone(result)
        self.assertIn(self.mark,[p.get('step') for p in self.h.pushed],(result,self.h.pushed))
        self.assertFalse(self.h.asked)
        return result
    def stop(self):self.s.epoch+=1
    def unused(self):
        self.assertEqual((self.start.call_count,self.cli.call_count,len(self.sink)),(0,0,0))
    def use_omp(self,warm=False):
        ad=self.apps['omp']=omp.OmpAdapter()
        self.link='first'
        ad.connection=lambda:self.link
        card=dict(id='x',pid=33,began=100,changed=102,state='idle',target='session1',connection=self.link,cwd=self.home,title='Amber',
                  checksReady=True)
        self.enterContext(patch.object(omp.procs,'pids',return_value={33} if warm else set()))
        ad._cards=lambda link:omp._Index(x=card) if warm else omp._Index()
        self.enterContext(patch.object(omp.mailbox,'load',return_value=card))
        ad.list=lambda limit=20:[ad._live(card,0)] if warm else []
        ad._size=lambda conv:0
        return ad
    def use_t3(self,warm=False):
        ad=self.apps['t3']=t3.T3Adapter(self.home)
        self.pid=123
        ad._runtime=lambda:dict(port=2222,pid=self.pid,version='1')
        ad._ready=lambda:True
        ad._window=lambda:str(self.h.data/'T3 Code.exe')
        ad._command=lambda:str(self.h.data/'t3.cmd')
        ad.available=lambda:True
        ad._thread=lambda *args,**kw:{}
        row=dict(app='t3',id='chat',title='Amber',state=support.IDLE,status='open',extra=self.home,
            _binding=['owner',None],updated=1,steps=0)
        ad.list=lambda limit=20:[row] if warm else []
        ad._shell=lambda *args:dict(projects=[dict(id='a',title='Beacon',workspaceRoot=self.home)])
        self.provider='one'
        ad._selection=lambda *args:([],('codex',self.provider))
        return ad
    def test_omp_control(self):
        self.use_omp()
        self.call('OMP')
        self.start.assert_called_once()
    def test_omp_warm_control(self):
        self.use_omp(True)
        self.assertEqual(self.call('OMP')['status'],'done')
        self.assertEqual(self.sink,[('mail','x.33')])
    def test_omp_legacy_receiver(self):
        ad=self.use_omp(True)
        del ad._cards(self.link)['x']['checksReady']
        self.assertEqual(self.call('OMP')['status'],'fail')
        self.unused()
    def test_t3_control(self):
        self.use_t3()
        self.call('T3 Code')
        self.cli.assert_called_once()
    def test_t3_warm_control(self):
        self.use_t3(True)
        self.call('T3 Code')
        self.cli.assert_called_once()
    def test_omp_stop(self):
        self.use_omp()
        self.revoke=self.a.stop
        self.assertEqual(self.call('OMP')['status'],'stopped')
        self.unused()
    def test_omp_warm_stop(self):
        self.use_omp(True)
        self.revoke=self.stop
        self.assertEqual(self.call('OMP')['status'],'stopped')
        self.unused()
    def test_t3_stop(self):
        self.use_t3()
        self.revoke=self.stop
        self.assertEqual(self.call('T3 Code')['status'],'stopped')
        self.unused()
    def test_t3_warm_stop(self):
        self.use_t3(True)
        self.revoke=self.a.stop
        self.assertEqual(self.call('T3 Code')['status'],'stopped')
        self.unused()
    def test_t3_prepare_stop(self):
        ad=self.use_t3()
        self.mark='Finding project'
        ad._ready=lambda:False
        get=ad._window
        def find():
            self.stop()
            return get()
        ad._window=find
        self.assertEqual(self.call('T3 Code')['status'],'stopped')
        self.popen.assert_not_called()
        self.unused()
    def test_omp_prepare_stop(self):
        ad=self.use_omp()
        self.mark='Finding chat'
        ad.connection=lambda:self.stop() or ''
        self.assertEqual(self.call('OMP')['status'],'stopped')
        self.assertFalse((self.h.data/'extensions'/'terppilot.ts').exists())
        self.unused()
    def test_t3_final_command_stop(self):
        ad=self.use_t3()
        command=ad._command
        ad._command=lambda:self.stop() or command()
        self.assertEqual(self.call('T3 Code')['status'],'stopped')
        self.unused()
    def test_t3_final_command_runtime(self):
        ad=self.use_t3()
        command=ad._command
        ad._command=lambda:setattr(self,'pid',456) or command()
        self.call('T3 Code')
        self.unused()
    def test_t3_switch_provider(self):
        self.use_t3()
        self.revoke=lambda:setattr(self,'provider','two')
        self.call('T3 Code')
        self.unused()
    def test_t3_switch_runtime(self):
        self.use_t3()
        self.revoke=lambda:setattr(self,'pid',456)
        self.call('T3 Code')
        self.unused()
    def test_omp_switch_connection(self):
        self.use_omp()
        self.revoke=lambda:setattr(self,'link','second')
        self.call('OMP')
        self.unused()
    def test_omp_switch_warm_connection(self):
        self.use_omp(True)
        self.revoke=lambda:setattr(self,'link','second')
        self.call('OMP')
        self.unused()
    def test_omp_stop_during_id(self):
        self.use_omp()
        from uuid import uuid4
        invoked=[]
        def make_id():
            self.stop()
            invoked.append(True)
            return uuid4()
        with patch.object(omp,'uuid',SimpleNamespace(uuid4=make_id)):
            self.call('OMP')
        self.assertEqual(len(invoked),1)
        self.unused()
    def test_omp_final_connection_stop(self):
        ad=self.use_omp()
        def revoke():
            link=ad.connection
            def check():
                import sys
                if sys._getframe(1).f_code is omp.OmpAdapter.new.__code__ and 'link' in sys._getframe(1).f_locals:
                    self.stop()
                return link()
            ad.connection=check
        self.revoke=revoke
        self.call('OMP')
        self.unused()
    def replace(self,key,warm):
        original=self.apps[key]
        other=support.Local(key,self.sink,self.h.data)
        if warm:original.chats=other.chats=[original.row()]
        self.revoke=lambda:self.apps.update({key:other})
        self.call({'t3':'T3 Code','omp':'OMP','hermes':'Hermes'}[key])
        self.unused()
    def test_replace_t3(self):self.replace('t3',False)
    def test_replace_t3_warm(self):self.replace('t3',True)
    def test_replace_omp(self):self.replace('omp',False)
    def test_replace_omp_warm(self):self.replace('omp',True)
    def test_replace_hermes(self):self.replace('hermes',False)
    def test_replace_hermes_warm(self):self.replace('hermes',True)
    def test_replace_t3_start(self):
        self.mark='Finding project'
        self.replace('t3',False)
    def test_operation_detached(self):
        self.use_t3()
        self.revoke=lambda:self.h.addons.clear()
        self.call('T3 Code')
        self.unused()
    def test_omp_pending_replacement(self):
        old=self.apps['omp']
        old.chats=[old.row('a','Amber'),dict(old.row('b','Amber'),place='Blue')]
        self.mark='Finding chat'
        self.assertEqual(addressed.run(self.s,'Ask the Amber chat in OMP to check the build',lambda:False)['status'],'ask')
        new=self.apps['omp']=support.Local('omp',self.sink,self.h.data)
        new.chats=list(old.chats)
        addressed.run(self.s,'first one',lambda:False)
        self.unused()
    def use_hermes(self):
        def factory(*a,**k):
            self.sink.append('attempt')
            raise ConnectError('intercept')
        self.apps['hermes']=hermes.HermesAdapter(home=self.h.data,argv=['fake'],factory=factory)
    def test_hermes_control(self):
        self.use_hermes()
        self.call('Hermes')
        self.assertEqual(self.sink,['attempt'])
    def test_hermes_profile_change(self):
        self.use_hermes()
        self.revoke=lambda:setattr(self.apps['hermes'],'_home',self.h.data/'second')
        self.call('Hermes')
        self.unused()
if __name__=='__main__':unittest.main(defaultTest=['Dispatch.'+k for k in vars(Dispatch) if k.startswith('test_')],verbosity=2)
