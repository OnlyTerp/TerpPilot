"""Pure live-call rules with recording voices; never opens a microphone or window."""
from here import LAB, ROOT
import sys
import threading
import time
import unittest
sys.path[:0] = [ROOT, LAB + "/voice"]
sys.dont_write_bytecode = True
import app
import once
import rules


class Takeover(unittest.TestCase):
    def test_phrases_cancel_instead_of_becoming_work(self):
        for text in ("let me do it", "I'll take over", "I’ll take over", "Please, let me do it.", "Hey Terp, let me do it.", "TerpPilot, I'll take over", "Um, let me do it", "Hmm, let me do it", "uhm let me do it"):
            with self.subTest(text=text):
                self.assertEqual(app.Session.cancellation(text, "fill the form"), "")
                self.assertEqual(app.Session.cancellation(text, "fill the form", asked=True), "")

    def test_quotes_questions_and_messages_are_not_takeover(self):
        for text in ('"let me do it"', "write let me do it", "tell Sam I'll take over", "don't let me do it",
                     "will you let me do it?", "I'll take over tomorrow", "let me do it?", "yes, let me do it",
                     "hey Sam, let me do it", "Hey Terp, yes, let me do it"):
            with self.subTest(text=text):
                self.assertFalse(once.takeover(text))

    def test_pending_card_cannot_treat_takeover_as_yes(self):
        self.assertTrue(rules.takeover_is_never_a_yes())

    def test_early_local_listener_stops_before_dispatch(self):
        for text in ("let me do it", "I'll take over"):
            s = rules.fresh()
            s.active = "Fill the form"
            now = time.perf_counter()
            s.here(text, now - .2, now)
            self.assertTrue(s.terppilot.halted, text)
            self.assertTrue(s.jobs.empty(), text)

    def test_typed_takeover_uses_stop_without_queuing(self):
        for text in ("let me do it", "I'll take over"):
            s = rules.fresh()
            s.active = "Fill the form"
            s.written(text)
            self.assertTrue(s.terppilot.halted, text)
            self.assertTrue(s.jobs.empty(), text)

    def test_listeners_stop_with_open_card(self):
        for listener in ("here", "settled"):
            for text in ("let me do it", "I'll take over"):
                with self.subTest(listener=listener, text=text):
                    s = rules.fresh()
                    s.active = "Fill the form"
                    now = time.perf_counter()
                    p = s.pending = dict(put=now - 1, at=now - 2, shown=now - 1,
                                         what="Send the report", question="Send the report?", done=threading.Event())
                    if listener == "here":
                        s.here(text, now - .2, now)
                    else:
                        s.settled(text, now)
                    self.assertTrue(s.terppilot.halted)
                    self.assertFalse(p.get("yes"))
                    self.assertTrue(p["done"].is_set())
                    self.assertEqual(p["how"], "stop")
                    self.assertTrue(s.jobs.empty())

    def test_waiting_routine_counts_as_work(self):
        s = rules.fresh()
        s.routine = lambda: True
        self.assertTrue(s.running("let me do it"))
        self.assertTrue(s.running("I'll take over"))


if __name__ == "__main__":
    unittest.main()
