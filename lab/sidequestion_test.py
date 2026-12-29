"""A read-only question never replaces a running request or answers its card."""
import sys
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path[:0] = [str(Path(__file__).resolve().parent / "voice")]
import rules
import app


class SideQuestions(unittest.TestCase):
    def session(self, pending=False):
        s = rules.fresh()
        s.active = "Sort the invoices"
        s.going = Fake(text=s.active, added="", ended=0, again=(0, 0), begun=True)
        s.terppilot.live_task = app.LiveTask(s.epoch)
        s.terppilot.gone = lambda: False
        s.voice.hush = lambda: None
        s.speak = s.told.append
        if pending:
            s.pending = dict(what='Press "Pay now"', card={}, job=True, at=1, put=1, done=threading.Event(), yes=False, shown=1)
        return s

    def invariant(self, s, before):
        self.assertEqual((s.active, s.epoch, s.going, s.pending, s.terppilot.halted, s.going.added), before)
        self.assertTrue(s.jobs.empty())
        if s.pending:
            self.assertFalse(s.pending["done"].is_set())
            self.assertFalse(s.pending["yes"])

    def test_local_question_leaves_job_and_approval_alone(self):
        for pending in (False, True):
            for text in ("How far are you?", "What time is it?"):
                s = self.session(pending)
                s.alone = True
                before = s.active, s.epoch, s.going, s.pending, s.terppilot.halted, s.going.added
                now = time.perf_counter()
                s.takes_turn(text, now - 1, now)
                self.invariant(s, before)
                self.assertTrue(s.told, (pending, text))
                self.assertFalse(s.piece[0], "question must not wait behind the job")

    def test_service_question_is_consumed_not_handed_off_again(self):
        for pending in (False, True):
            for text in ("How far are you?", "What time is it?"):
                s = self.session(pending)
                before = s.active, s.epoch, s.going, s.pending, s.terppilot.halted, s.going.added
                rules.hear(s, text)
                rules.hand(s, text)
                self.invariant(s, before)
                self.assertEqual(len(s.told), 1, (pending, text, s.told))

    def test_no_dispatch_and_no_approval_from_a_side_answer(self):
        s = self.session(True)
        with patch.object(s.host, "quick", create=True, side_effect=AssertionError("must not dispatch")):
            for text in ("yes", "no", "cancel", "what time is it and pay", "how far are you and shut down", 'Type "what time is it"'):
                self.assertFalse(s.side_question(text), text)
            self.assertTrue(s.side_question("How far are you?"))
            self.assertIn("confirmation", s.told[-1])
            self.assertFalse(s.pending["done"].is_set())


if __name__ == "__main__":
    unittest.main()
