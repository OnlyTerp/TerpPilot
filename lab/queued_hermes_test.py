"""Queued Hermes requests use the chat identity from before any intervening answer."""
import time
import unittest
from unittest.mock import Mock, patch
from queued_choice_test import Check, Complete
from agent_connect.adapters import hermes

class Queued(Check):
    def exercise(self, raw, swap=True, arrived=False, want=None, rebind=False):
        calls=[]
        class Wire:
            def rpc(self, op, data, **kw):
                calls.append((op,data["sessionId"]))
                if op=='session/load':
                    return {'sessionId':data['sessionId']}
                assert op=='session/prompt'
                return {'stopReason':'end_turn'}
            def close(self): pass
        adapter=self.apps['hermes']=hermes.HermesAdapter(home=self.h.data,argv=['fixture'],factory=lambda *a,**kw:Wire())
        def chat(ident):
            return hermes._Chat(ident,'Login',str(self.h.data.resolve()),'key-'+ident,time.time())
        old,new=chat('old'),chat('new')
        if rebind:
            new.id=old.id
        def answer(c):
            with patch.object(self.a,'arrived'),patch.object(self.a,'offer'):
                self.a.answered(dict(conv=c.row(),team=None,turn=Mock(),since=time.time()),'Received the draft.')
            self.assertEqual(self.a.last['hermes'][0]['id'],c.id)
        adapter._chats={old.id:old}
        answer(old)
        self.enqueue('typed',raw)
        self.assertEqual(self.s.jobs.qsize(),1)
        self.assertEqual(calls,[])
        if swap:
            adapter._chats={new.id:new}
        if arrived=="other":
            other=self.apps["omp"].row("other","Login")
            with patch.object(self.a, "arrived"), patch.object(self.a, "offer"):
                self.a.answered(dict(conv=other,team=None,turn=Mock(),since=time.time()), "Unrelated progress.")
            self.assertEqual(self.a.last["omp"][0]["id"],"other")
        elif arrived:
            active = new if swap else old
            active.revision += 1
            active.updated = time.time()
            answer(active)
        with self.assertRaises(Complete):
            self.s.carry_out()
        for c in (old,new):
            for turn in c.recent:
                self.assertTrue(turn.finished.wait(2))
        self.s.terppilot.run.assert_not_called()
        self.s.desktop.current.assert_not_called()
        self.assertFalse(self.h.asked)
        terminal=[e['state'] for e in self.h.pushed if e.get("do")=="status"]
        self.assertEqual(calls,[('session/load',want),('session/prompt',want)] if want else [])
        self.assertEqual(terminal,['done' if want else 'fail'])

    def test_named(self): self.exercise("Ask the Login chat in Hermes to continue")
    def test_bare(self): self.exercise("Hey Hermes, continue")
    def test_fresh(self): self.exercise("Ask the Login chat in Hermes to draft a test plan",want='new')
    def test_unchanged(self): self.exercise("Ask the Login chat in Hermes to continue",swap=False,want='old')
    def test_ordinary(self): self.exercise("Hey Hermes, draft a test plan",swap=False,want='old')
    def test_named_incoming(self): self.exercise("Ask the Login chat in Hermes to continue",arrived=True)
    def test_bare_incoming(self): self.exercise("Hey Hermes, continue",arrived=True)
    def test_implicit_retarget(self): self.exercise("Hey Hermes, check the build", arrived=True)
    def test_polite_continuation(self): self.exercise("Ask the Login chat in Hermes to please keep working on it", arrived=True)
    def test_contextual_answer(self): self.exercise("Ask the Login chat in Hermes to use the second option", arrived=True)
    def test_fresh_quoted_request(self): self.exercise('Ask the Login chat in Hermes to write the word "continue"', arrived=True, want="new")
    def test_same_identity_answer(self): self.exercise("Ask the Login chat in Hermes to continue",swap=False,arrived=True,want="old")
    def test_new_task_after_answer(self): self.exercise("Ask the Login chat in Hermes to draft a test plan",arrived=True,want="new")
    def test_ordinary_same_after_answer(self): self.exercise("Hey Hermes, draft a test plan",swap=False,arrived=True,want="old")
    def test_unrelated_update(self): self.exercise("Hey Hermes, continue",swap=False,arrived="other",want="old")
    def test_rebound_after_answer(self): self.exercise("Ask the Login chat in Hermes to continue",arrived=True,rebind=True)

    def test_terminal_big_catches_multilevel_globs(self):
        import sys
        from pathlib import Path
        root = str(Path(__file__).resolve().parents[1])
        if root not in sys.path:
            sys.path.insert(0, root)
        from addons.terminal import judge as terminal_judge
        for line, shell in (("rm -rf /*/*", "bash"), ("rm -rf ~/*/*", "bash"), ("rm -r C:\\*\\*", "powershell"), ("rm -rf /etc/*/*", "bash")):
            self.assertEqual(terminal_judge.judge(line, shell).level, terminal_judge.NEVER, line)
        self.assertEqual(terminal_judge.judge("rm -rf build/*/*", "bash").level, terminal_judge.DANGEROUS)


if __name__ == "__main__":
    suite = unittest.TestSuite(Queued(k) for k in vars(Queued) if k.startswith("test_"))
    raise SystemExit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
