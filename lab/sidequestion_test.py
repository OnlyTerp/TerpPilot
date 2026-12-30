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

    def test_progress_does_not_repeat_a_private_goal_or_skip_a_pending_question(self):
        for pending in (False, True):
            s = self.session(pending)
            self.assertTrue(s.side_question("How far are you?"))
            self.assertEqual(s.told, ["I need your answer first." if pending else "I'm working out how to do that."])

    def test_service_question_is_consumed_not_handed_off_again(self):
        for pending in (False, True):
            for text in ("How far are you?", "What time is it?"):
                s = self.session(pending)
                before = s.active, s.epoch, s.going, s.pending, s.terppilot.halted, s.going.added
                rules.hear(s, text)
                rules.hand(s, text)
                self.invariant(s, before)
                self.assertEqual(len(s.told), 1, (pending, text, s.told))

    def test_read_only_aside_preserves_send_but_retires_old_yes(self):
        import words, tongue
        samples = {
            "en": ("What time is it in Tokyo?", "How far are you?", "What's 12 times 12?",
                   "By the way, how much memory is free?", "Side note, what's 9 times 8. Don't lose the email draft."),
            "de": ("Wie viel ist 12 mal 12?",),
            "es": ("¿Cuánto es 12 por 12?",),
            "fr": ("Combien font 12 fois 12 ?",),
            "pt": ("Quanto é 12 vezes 12?",),
            "it": ("Quanto fa 12 per 12?", "Comunque, quante once in una libbra?"),
        }
        self.addCleanup(tongue.use, "en")
        for lang, text in ((lang, text) for lang, texts in samples.items() for text in texts):
            tongue.use(lang)
            with self.subTest(lang=lang, text=text):
                s = self.session(True)
                p = s.pending
                p.update(what="Send this to Alex", service_yes=(1, None, "voice"), captured_yes=True)
                self.assertTrue(s.no_news(p, text))
                self.assertNotIn("service_yes", p)
                self.assertNotIn("captured_yes", p)
                self.assertFalse(p["done"].is_set())
                self.assertFalse(p["yes"])
                # Removing the exception reproduces the consumer-visible loss
                # of the card; this is not an assertion about source wiring.
                with patch.object(words, "side_query", return_value=False):
                    if "Tokyo" in text:
                        self.assertTrue(s.overtaken(p, text))
                        self.assertTrue(p["done"].is_set())
                        self.assertFalse(p["yes"])

    def test_early_yes_explained_then_fresh_spoken_yes_answers_the_card(self):
        for many in (False, True):
            with self.subTest(many=many):
                s = self.session(True)
                s.alone = True
                p = s.pending
                question = "Chat 1; list the open bugs. Send to Hermes Agent. Should I?" if many else "Move the file to the folder. Should I?"
                p.update(put=None, asked=1, item="Chat 1; list the open bugs" if many else "", own="", full=False,
                         what="Send to Hermes Agent" if many else "Move the file to the folder", question=question,
                         card=dict(many=many), shown=time.perf_counter() - 8, at=time.perf_counter() - 8)
                s.on_voice("said", dict(text="Chat 1" if many else "Move the file", final=False))
                early = time.perf_counter()
                s.settled("Yes.", early)
                self.assertFalse(p["done"].is_set())
                self.assertTrue(s.told and "after" in s.told[-1] and question in s.told[-1], s.told)
                s.on_voice("said", dict(text=s.told[-1], final=True))
                s.settled("Yes.", early)
                self.assertFalse(p["done"].is_set(), "the same yes cannot carry over")
                s.settled("Yes.", time.perf_counter())
                self.assertTrue(p["yes"] and p["done"].is_set(), p)

    def test_unfinished_yes_keeps_card_without_approving(self):
        import tongue
        self.addCleanup(tongue.use, "en")
        for lang, yes, join in (("en", "Yes", "and"), ("de", "Ja", "und"),
                                ("es", "Sí", "y"), ("fr", "Oui", "et"),
                                ("pt", "Sim", "e"), ("it", "Sì", "e")):
            tongue.use(lang)
            for ending, kept in ((join, True), (join + " Sam", False)):
                with self.subTest(lang=lang, ending=ending):
                    s = self.session(True)
                    p = s.pending
                    p["what"] = "Send this to Alex"
                    text = yes + ", " + ending
                    self.assertIsNone(s.verdict(p, text))
                    self.assertEqual(s.overtaken(p, text), not kept)
                    self.assertEqual(p["done"].is_set(), not kept)
                    self.assertFalse(p["yes"])

    def test_service_side_answer_retires_unfinished_yes(self):
        s = self.session(True)
        p = s.pending
        p.update(what="Send this to Alex", service_yes=(1, None, "voice"), captured_yes=True)
        rules.hear(s, "What time is it?")
        self.assertFalse(p["done"].is_set())
        self.assertNotIn("service_yes", p)
        self.assertNotIn("captured_yes", p)

    def test_possible_replacements_and_mixed_questions_close_send(self):
        for text in ("What about Sam?", "What time is it, actually make that Sam",
                     "What time is it? Send it to Sam.", "Thursday?", "60?",
                     "What time is it in Teams?", "How many days until Thursday?",
                     "What is $60 plus $10?", "What time is it, and open Chrome.",
                     "What's 12 times 12? Yes.", "How far is Sam?", "Was for my team.", "What to my team?"):
            with self.subTest(text=text):
                s = self.session(True)
                p = s.pending
                p["what"] = "Send this to Alex"
                self.assertTrue(s.overtaken(p, text))
                self.assertTrue(p["done"].is_set())
                self.assertFalse(p["yes"])

    def test_no_dispatch_and_no_approval_from_a_side_answer(self):
        s = self.session(True)
        with patch.object(s.host, "quick", create=True, side_effect=AssertionError("must not dispatch")):
            for text in ("yes", "no", "cancel", "what time is it and pay", "how far are you and shut down", 'Type "what time is it"'):
                self.assertFalse(s.side_question(text), text)
            self.assertTrue(s.side_question("How far are you?"))
            self.assertEqual(s.told[-1], "I need your answer first.")
            self.assertFalse(s.pending["done"].is_set())


if __name__ == "__main__":
    unittest.main()
