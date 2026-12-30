"""Recording queue and no audio engine. No live threads, accounts, devices or model."""
from types import SimpleNamespace
from unittest.mock import Mock,patch
import threading,unittest,queue
import agent_direct_test as support
import app,host,speech,pc

class Origin(support.Direct):
    def setUp(self):
        super().setUp()
        s=self.s=object.__new__(app.Session)
        h=s.host=self.h
        h.s=s
        h.addons={'agents':self.a}
        h.say=host.Host.say.__get__(h)
        h.heard=Mock()
        s.epoch,s.state,s.alone,s.goals=1,'live',True,-1
        s.mode,s.active,s.pending,s.last,s.wake='',None,None,None,None
        s.call,s.ears,s.jobs=42,SimpleNamespace(talking=False),queue.Queue()
        s.showing=threading.RLock()
        s.news,s.recent,s.speaking,s.saying,s.spoke=[],[],False,'',0
        s.push,s.log,s.secret=h.push,h.log,lambda _:False
        s.aside=lambda:False
        s.cut_short=Mock()
        with patch.object(threading.Thread,'start'):
            s.voice=speech.LocalVoice(s.on_voice,s.push)
        s.voice.live=True
        s.voice.know=Mock()
        self.locked=self.enterContext(patch.object(app.native,'locked',return_value=False))
        self.reads=self.enterContext(patch.object(app.access,'reads',return_value=False))
        self.enterContext(patch.object(host.gaming,'brief',lambda s,t:t))
        self.enterContext(patch.object(app.silent,'typed',lambda t:t))
        self.enterContext(patch.object(app.tongue,'say',lambda t:t))
        self.enterContext(patch.object(pc,'held',return_value=None))
        self.enterContext(patch.object(host.door,'left',return_value=False))
        self.routing=self.enterContext(patch.object(app.door,'ask',return_value=None))
        self.enterContext(patch.object(app,'answers',lambda s,t:t))
        self.timers=[]
        def timer(delay,check,args):
            self.timers.append(lambda:check(*args))
            return SimpleNamespace(start=lambda:None)
        self.enterContext(patch.object(threading,'Timer',timer))
        self.row=self.apps['hermes'].row()
    def deliver(self):
        self.a.arrived(self.row,'Four tests passed.','Four tests passed.')
        return self.a.answers[('hermes','abc')]
    def events(self):
        events=[x for x in self.h.pushed if x.get('t') in ('saying','said')]
        for e in events:
            self.assertFalse(set(e)-{'t','text','final','quiet','agentReply','replySequence'},e)
            if e.get('agentReply'):
                self.assertIs(type(e.get('replySequence')),int)
                self.assertGreater(e['replySequence'],0)
            else:
                self.assertNotIn('replySequence',e)
        return [(e['t'],e.get('agentReply')) for e in events]
    def play(self):
        self.assertTrue(self.s.voice.saying)
        for n,*_ in list(self.s.voice.saying):
            self.s.voice.spoke(n,False)
            self.s.voice.spoke(n,True)
    def test_local(self):
        info=self.deliver()
        self.play()
        self.assertTrue(info['heard'])
        self.assertEqual(self.events(),[('saying',True),('said',True),('said',True)])
    def test_failed_opening_stays_readable(self):
        info=self.deliver()
        self.assertFalse(info["heard"])
        for n,*_ in list(self.s.voice.saying):
            self.s.voice.failed(n)
        self.assertIn("Four tests passed.",self.a.missed())
        self.assertFalse(info["heard"])
        self.assertIn("Four tests passed.",self.a.unheard())
        self.assertTrue(info["heard"])
        self.assertFalse(self.a.missed())

    def test_queued_answer_must_still_be_current(self):
        # Use the real consumer with an inert engine. No sound, thread or network.
        for when in ("before", "during", "never"):
            with self.subTest(when=when):
                self.locked.return_value=False
                info=self.deliver()
                voice=self.s.voice
                engine=Mock(least=0,english=True)
                engine.speaks.return_value=True
                rendered=[]
                def render(text,*args):
                    if text!="Ready.":
                        rendered.append(text)
                        if when=="during":
                            self.locked.return_value=True
                    return bytes(96)
                engine.wav.side_effect=render
                self.h.pushed.clear()
                self.locked.return_value=when=="before"
                voice.lines.put((None,"",False))
                with patch.object(speech,"choose",return_value=engine):
                    voice.talk()
                sent=[event for event in self.h.pushed if event.get("t")=="speak" and "wav" in event]
                self.assertEqual(bool(rendered),when!="before")
                self.assertEqual(bool(sent),when=="never")
                self.assertFalse(info["heard"])
                if sent:
                    self.play()
                    self.assertTrue(info["heard"])

    def test_partial_playback_is_not_delivery(self):
        for edge in ("failed", "text", "played"):
            with self.subTest(edge=edge):
                played=Mock()
                v=self.s.voice
                v.say("One ordinary line. Some other line.",reply_current=lambda:True,sequence=5,played=played)
                ids=[s[0] for s in v.saying]
                self.assertGreater(len(ids),1)
                if edge=="failed":
                    v.failed(ids[0])
                else:
                    v.spoke(ids[0],True,audible=edge=="played")
                played.assert_not_called()
                for n in ids[1:]:
                    v.spoke(n,True)
                    v.spoke(n,True)
                self.assertEqual(played.call_count,int(edge=="played"))

    def test_more_after_a_failed_answer(self):
        info=self.deliver()
        for n,*_ in list(self.s.voice.saying):
            self.s.voice.failed(n)
        self.assertFalse(info["heard"])
        self.assertIn("Four tests passed.",self.a.more({}))
        self.assertTrue(info["heard"])
        self.assertEqual(self.a.more({}),"That was all of it.")

    def test_more_respects_playback(self):
        first="First detail."
        for heard in (True, False):
            with self.subTest(heard=heard):
                self.a.arrived(self.row,first+" Remaining details. "+"More detail. "*6,first)
                if heard:
                    self.play()
                else:
                    for n,*_ in list(self.s.voice.saying):
                        self.s.voice.failed(n)
                text=self.a.more({})
                self.assertEqual(first in text,not heard)
                self.assertIn("Remaining details.",text)

    def test_identical_after_stop(self):
        self.deliver()
        text=self.h.pushed[-1]['text']
        self.s.drop_speech()
        self.s.voice.hush()
        self.h.say(text)
        self.play()
        self.assertEqual(self.events(),[('saying',True),('saying',None),('said',None),('said',None)])
    def test_partial_hush(self):
        self.deliver()
        n=self.s.voice.saying[0][0]
        self.s.voice.spoke(n,False)
        self.s.drop_speech()
        self.s.voice.hush()
        self.s.voice.spoke(n,True)
        self.assertEqual(self.events(),[('saying',True),('said',True),('said',True)])
        self.assertEqual([e for e in self.h.pushed if e.get("t") == "said"][-1]["text"], "")
        self.assertIsNone(self.s.rest)
    def test_reader(self):
        self.reads.return_value=True
        self.assertTrue(self.deliver()['heard'])
        self.assertEqual(self.events(),[('saying',True),('said',True)])
    def test_quiet(self):
        self.s.mode='hold'
        self.deliver()
        self.assertEqual(self.events(),[('saying',True),('saying',True)])
    def test_forged(self):
        self.h.say('Four tests passed.',of=dict(conv=self.row,reply_id=501,heard=False))
        self.assertFalse(self.s.voice.saying)
        self.assertFalse(self.events())
    def test_late_copy(self):
        info=self.deliver()
        self.s.voice.hush()
        self.h.pushed.clear()
        self.h.say('Late reply',of=dict(info))
        self.assertFalse(self.s.voice.saying)
        self.assertFalse(self.events())
    def test_identical_overlap(self):
        self.deliver()
        self.h.say(self.h.pushed[0]['text'])
        self.play()
        self.assertEqual(self.events(),[('saying',True),('saying',None),('said',True),('said',True),('said',None),('said',None)])
    def test_failed_tail(self):
        self.deliver()
        self.h.say('Missing.')
        v=self.s.voice
        v.spoke(1,False)
        v.spoke(1,True)
        v.failed(2)
        self.assertEqual(self.events()[-1],('said',True))
        self.assertTrue(self.h.pushed[-1]['final'])
    def test_after_old_failure(self):
        self.deliver()
        self.h.say('Next task.')
        v=self.s.voice
        v.failed(1)
        self.play()
        self.assertEqual(self.events()[-2:],[('said',None),('said',None)])
    def test_raw_voice_flags(self):
        self.s.on_voice('said',dict(text='Four tests passed.',final=True,agentReply=True,reply_id=443,
                                    replySequence=654,_sequence=654,_origin='AGENT_REPLY'))
        self.assertEqual(self.events(),[('said',None)])
    def test_announcements_straddle_result(self):
        info=self.deliver()
        text=self.h.pushed[-1]['text']
        self.h.push(t='result',status='done',text='Opened Calculator.',ms=100)
        self.h.say(text,of=info)  # identical answer and words, new announcement
        self.play()
        self.events()
        seq=[x['replySequence'] for x in self.h.pushed if x.get('agentReply')]
        old,fresh=seq[:2]
        self.assertLess(old,fresh)
        self.assertEqual(seq,[old,fresh,old,old,fresh,fresh])
    def test_quiet_and_reader_share_first_marker(self):
        self.s.mode='hold'
        self.deliver()
        self.s.mode=''
        self.reads.return_value=True
        self.deliver()
        self.events()
        seq=[x['replySequence'] for x in self.h.pushed if x.get('agentReply')]
        self.assertEqual(seq,[seq[0],seq[0],seq[2],seq[2]])
        self.assertLess(seq[0],seq[2])
    def test_interrupted_before_queue(self):
        self.routing.side_effect=lambda *a,**k:self.s.drop_speech()
        info=self.deliver()
        self.assertFalse(self.s.voice.saying)
        self.assertFalse(info['heard'])
    def test_lock_while_narrating(self):
        self.routing.side_effect=lambda *a,**k:setattr(self.locked,'return_value',True)
        self.deliver()
        self.assertFalse(self.s.voice.saying)
    def realtime(self):
        self.s.alone=False
        self.s.voice=SimpleNamespace(kind="",sure=False,say=Mock())
        info=self.deliver()
        self.assertEqual(len(self.timers),1)
        return info
    def test_retry_stop(self):
        info=self.realtime()
        self.s.drop_speech()
        self.timers[0]()
        self.assertFalse(info['heard'])
        self.assertEqual(self.s.voice.say.call_count,1)
    def test_retry_locked(self):
        self.realtime()
        self.locked.return_value=True
        self.timers[0]()
        self.assertEqual(self.s.voice.say.call_count,1)
    def test_retry_replaced(self):
        self.realtime()
        self.a.answers.clear()
        self.timers[0]()
        self.assertEqual(self.s.voice.say.call_count,1)
    def test_retry_positive(self):
        info=self.realtime()
        self.timers[0]()
        self.assertEqual(self.s.voice.say.call_count,2)
        self.s.on_voice('said',dict(text='Four tests passed.',final=True))
        self.assertTrue(info['heard'])
        self.assertEqual(self.events(),[('saying',True),('said',None)])
    def test_guarded_history(self):
        self.s.speak("Juniper is working.", wake_current=lambda:True)
        self.s.speak("Another announcement.")
        self.play()
        self.assertNotIn("Juniper",str(self.s.recent))
        self.s.speak("The tide is low.")
        self.play()
        self.assertIn("The tide is low.",str(self.s.recent))

    def test_reader_history(self):
        self.reads.return_value=True
        self.s.speak("Juniper is working.",wake_current=lambda:True)
        self.assertNotIn("Juniper",str(self.s.recent))
        self.s.voice.know.assert_not_called()

    def test_service_history(self):
        self.s.voice=Mock()
        with patch.object(app.privacy,"names",app.privacy.Names(self.h.data / "private")):
            self.s.speak("Juniper is working.",wake_current=lambda:True)
            talk=[("assistant","Juniper is working."),("user","Explain the tides")]
            self.assertIn("Juniper",str(self.s.planner_talk(talk)))
            app.privacy.names.add("Juniper")
            self.assertEqual(self.s.planner_talk(talk),["user: Explain the tides"])

    def test_plain(self):
        self.h.say('Hermes says: Four tests passed.')
        self.play()
        self.assertEqual(self.events(),[('saying',None),('said',None),('said',None)])
if __name__=='__main__': unittest.main(defaultTest=['Origin.'+k for k in vars(Origin) if k.startswith('test_')],verbosity=2)
