import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace
import agent_direct_test as t
import addressed, native
from agent_connect.core import ThreadList
class Parity(unittest.TestCase):
    def setUp(self):
        t.Direct.setUp(self)
        self.h.addons={"agents":self.a}
        self.h.terppilot=SimpleNamespace(halted=False,guest=False)
        self.s=SimpleNamespace(address_sent=None,host=self.h,terppilot=self.h.terppilot,from_phone=lambda:False,push=self.h.push)
        self.locked=self.enterContext(patch.object(native,"locked",return_value=False))
        for name in ("claude","agy","tern","codex"):
            ad=self.apps[name]=t.Local(name,self.sink,self.h.data)
            ad.chats=[ad.row(title="PERSONAL",turn="1")]
            ad.list=Mock(wraps=ad.list)
            for method in ("read","send","cancel","new","ensure_outbound"):
                setattr(ad,method,Mock(side_effect=AssertionError(method)))
    def tearDown(self):
        for k in ("claude","agy","tern","codex"):
            for method in ("read","send","cancel","new","ensure_outbound"):
                getattr(self.apps[k],method).assert_not_called()
        self.assertFalse(self.h.asked or self.sink)
        self.assertNotIn("PERSONAL",str(self.h.pushed))
    def query(self,text):
        r=addressed.run(self.s,text,lambda:False)
        self.assertIsNotNone(r,text)
        self.assertNotIn("PERSONAL",str(r))
        return r
    def test_status(self):
        for k,text in (("codex","What's going on in Codex?"),("claude","Hey Claude Code, status."),("agy","Check the status of Antigravity"),("tern","What's happening in Tern?")):
            with self.subTest(k=k):
                r=self.query(text)
                self.assertEqual(r["status"],"answer")
                self.assertEqual(self.h.pushed[-1]["step"],"Working")
                self.assertEqual(self.h.pushed[-2]["id"],self.h.pushed[-1]["id"])
                self.apps[k].list.assert_called_once()
    def test_nonstatus(self):
        for text in ("Hey Codex, fix this","Hey Claude, stop","Ask Tern to write the file","Status of Grok","What is happening in Antigravity and Codex?","What's going on in Codex? Then send it","Search for Claude status","Claude status and cancel", "Claude status\nthen stop"):
            self.assertIsNone(self.a.direct_request(text),text)
            self.assertFalse(addressed.wake_target(text))
    def test_private(self):
        ad=self.apps["codex"]
        for state in ("sdk-cli","t3-code","T3 Code","Folder","Title"):
            with self.subTest(state=state):
                ad.chats=[dict(ad.row(title="Title",turn="x"),kind=state,extra=str(self.h.data / "Folder"))]
                with patch.object(self.a,"private",side_effect=lambda app,title="":state in ("Folder","Title") and title==state):
                    self.query("Codex status")
                    self.assertNotIn(self.h.pushed[-1]["step"],["Working","Waiting","Idle"])
    def test_partial_and_stop(self):
        ad=self.apps["codex"]
        ad.chats=ThreadList(ad.chats,1,partial=True)
        self.assertEqual(self.query("Codex status")["status"],"fail")
        self.locked.return_value=True
        self.assertEqual(self.query("Codex status")["status"],"stopped")
        self.locked.return_value=False
        self.h.by_phone=True
        self.assertEqual(self.query("Codex status")["status"],"stopped")
        self.h.by_phone=False
        self.h.terppilot.guest=True
        self.assertEqual(self.query("Codex status")["status"],"stopped")
        ad.list.assert_called_once()
    def test_changes(self):
        ad=self.apps["claude"]
        ad.chats=[ad.row()]
        for state,expected in ((t.IDLE,"Idle"),(t.NEEDS_YOU,"Waiting"),(t.WORKING,"Working")):
            ad.chats[0]["state"]=state
            self.assertEqual(self.query("Claude status")["status"],"answer")
            self.assertEqual(self.h.pushed[-1]["step"],expected)
        ad.list.side_effect=lambda limit: setattr(self.h.terppilot,"halted",True) or ad.chats
        self.assertEqual(self.query("Claude status")["status"],"stopped")
    def test_hidden(self):
        with patch.object(self.a,"private",side_effect=lambda app,title="":app=="claude"):
            self.assertEqual(self.query("Claude status")["status"],"fail")
            self.apps["claude"].list.assert_not_called()
import addressed_test as j
class SessionStatus(j.Joined):
    def check_route(self,app,text,alone):
        self.s.alone=alone
        ad=self.apps[app]=t.Local(app,self.sink,self.h.data)
        ad.chats=[ad.row(title="PERSONAL",turn="1")]
        ad.list=Mock(wraps=ad.list)
        for method in ("read","send","cancel","new","ensure_outbound"):
            setattr(ad,method,Mock(side_effect=AssertionError(method)))
        self.turn(text)
        self.assertEqual(self.h.spoken,[addressed.NAMES[app]+" has a visible session working."])
        self.assertNotIn("PERSONAL",str(self.h.pushed))
        self.assertFalse(self.sink)
        ad.list.assert_called_once()
        for method in ("read","send","cancel","new","ensure_outbound"):
            getattr(ad,method).assert_not_called()


class Routes(SessionStatus):
    def test_all(self):
        for app, raw in (("codex","What's going on in Codex?"), ("claude","Hey Claude Code, status."),
                         ("agy","Check the status of Antigravity"), ("tern","What's happening in Tern?")):
            for alone in (True, False):
                with self.subTest(app=app, alone=alone):
                    case = SessionStatus()
                    try:
                        case.setUp()
                        case.check_route(app, raw, alone)
                    finally:
                        case.doCleanups()
