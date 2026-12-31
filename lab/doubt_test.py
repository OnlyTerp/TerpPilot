"""Doubt stops a live job, not an approval for an effect. Synthetic owner speech."""
from pathlib import Path
import sys
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import threading
import time
import unittest
from unittest.mock import patch
import words
import tongue
from stop_scope_test import session
import pilot


class Doubt(unittest.TestCase):
    def tearDown(self):
        tongue.use("en")

    def say(self, s, text, offset=0):
        began = time.perf_counter() + offset
        s.turn_here(text, began, began + .05)
        return began

    def test_uncertain_stop_holds_before_next_effect(self):
        for lang, text in (("en", "No more moving the mouse"), ("en", "Enough, end the reading"),
                           ("pt", "nao, deixa isso"), ("en", "leave that"), ("en", "not that one")):
            with self.subTest(text=text):
                tongue.use(lang)
                s = session("edit the document")
                self.say(s, text)
                self.assertTrue(s.terppilot.halted or not s.terppilot.clear.is_set())
                if not s.terppilot.halted:
                    self.assertEqual(s.told[-1], "Stop it?")
                    self.say(s, "sim" if lang == "pt" else "yes", 1)
                    self.assertTrue(s.terppilot.halted)

    def test_pace_and_constraint_routes_remain_live_task_additions(self):
        from rules import pace_and_a_constraint_in_one_breath
        self.assertTrue(pace_and_a_constraint_in_one_breath())

    def test_live_constraint_does_not_answer_or_release_an_existing_doubt(self):
        from app import LiveTask
        s = session("play this game")
        s.terppilot.live_task = LiveTask(s.epoch)
        self.say(s, "not that one")
        owner = s._stop_doubt["owner"]
        self.say(s, "No engine help and go faster", 1)
        self.assertFalse(s.terppilot.halted)
        self.assertFalse(s.terppilot.clear.is_set())
        self.assertIs(s._stop_doubt["owner"], owner)
        self.assertEqual(s.told.count("Stop it?"), 1)
        s.stop()

    def test_live_constraint_prefix_does_not_hide_a_new_operation(self):
        from app import LiveTask
        s = session("play this game")
        s.terppilot.live_task = LiveTask(s.epoch)
        self.say(s, "No engine help and publish the report")
        self.assertFalse(s.terppilot.clear.is_set())
        self.assertEqual(s.told[-1], "Stop it?")
        self.assertTrue(s.jobs.empty())
        s.stop()

    def test_resume_keeps_position_and_another_owner(self):
        s = session("edit the document")
        s.terppilot.hold("other", "unrelated", timeout=10)
        s.terppilot.steps = [dict(do="type", text="already written")]
        self.say(s, "not that one")
        self.say(s, "no, go on", 1)
        self.assertFalse(s.terppilot.halted)
        self.assertFalse(s.terppilot.clear.is_set())
        s.terppilot.release("other")
        s.terppilot.check()
        self.assertEqual(s.terppilot.steps, [dict(do="type", text="already written")])
        self.assertEqual(s.told.count("Stop it?"), 1)

    def test_second_doubt_stops_but_duplicate_listener_does_not(self):
        s = session("edit the document")
        began = self.say(s, "not that one")
        s.here("not that one", began, began + .05)
        self.assertFalse(s.terppilot.halted)
        self.assertEqual(s.told.count("Stop it?"), 1)
        self.say(s, "leave that", 1)
        self.assertTrue(s.terppilot.halted)

    def test_silence_ends_the_job(self):
        s = session("edit the document")
        self.say(s, "not that one")
        state = s._stop_doubt
        self.assertAlmostEqual(state["deadline"] - state["created"], 6)
        with patch.object(pilot.time, "monotonic", return_value=state["deadline"] + .01):
            with self.assertRaises(pilot.Halt):
                s.terppilot.check()
        self.assertTrue(s.terppilot.halted)
        self.assertIsNone(s._stop_doubt)

    def test_service_final_holds_and_resume_does_not_repeat_the_job(self):
        s = session("edit the document")
        s.alone = False
        s.on_voice("heard", dict(text="not that one", final=True))
        self.assertFalse(s.terppilot.clear.is_set())
        self.assertEqual(s.told.count("Stop it?"), 1)
        s.settled("no, go on", time.perf_counter() + 1)
        self.assertTrue(s.terppilot.clear.is_set())
        self.assertFalse(s.terppilot.halted)
        self.assertTrue(s.jobs.empty())

    def preview(self, s, text):
        with patch.object(threading.Timer, "start"):
            s.on_voice("heard", dict(text=text, final=False))
            s.quiet.function(*s.quiet.args)

    def test_unfinished_reply_cannot_release_the_stop_question(self):
        for reply in ("no, go on", "don't send it"):
            with self.subTest(reply=reply):
                s = session("edit the document")
                s.alone = False
                s.on_voice("heard", dict(text="not that one", final=True))
                self.assertFalse(s.terppilot.clear.is_set())
                self.preview(s, reply)
                self.assertFalse(s.terppilot.clear.is_set())
                s.on_voice("heard", dict(text=reply, final=True))
                self.assertTrue(s.terppilot.clear.is_set())
                self.assertFalse(s.terppilot.halted)

    def test_only_a_final_reversal_can_lift_dont_send(self):
        s = session("edit the document")
        s.alone = False
        s.on_voice("heard", dict(text="don't send it", final=True))
        self.assertTrue(s.terppilot.bars.barred({"send"}))
        self.preview(s, "now send it")
        self.assertTrue(s.terppilot.bars.barred({"send"}))
        s.on_voice("heard", dict(text="now send it?", final=True))
        self.assertTrue(s.terppilot.bars.barred({"send"}))
        self.preview(s, "now send it")
        s.on_voice("heard", dict(text="now send it", final=True))
        self.assertFalse(s.terppilot.bars.barred({"send"}))

    def test_independent_scroll_is_held_without_a_planner_job(self):
        s = session()
        s.terppilot.halted = True
        gate = s.terppilot.background()
        s.terppilot.roll.on = True
        self.say(s, "not that one")
        self.assertFalse(s.terppilot.clear.is_set())
        self.assertEqual(s.told[-1], "Stop it?")
        self.say(s, "yes", 1)
        self.assertFalse(s.terppilot.roll.on)
        self.assertFalse(gate())

    def test_repeated_followup_does_not_replay_an_earlier_request(self):
        from app import Head
        s = session()
        for goal, age in (("highlight the title", .5), ("underline the date", 10)):
            s.active = goal
            s.going = head = Head(goal)
            head.ended = time.perf_counter() - age
            head.began = head.ended - 1
            self.say(s, "in blue")
            s.turn_over(*s.piece, s.epoch)
            self.assertEqual(s.went_on(head, dict(do="look")), goal + " in blue")

    def test_typed_withdrawal_after_voice_reread_reaches_planner(self):
        from app import Head
        s = session("write the reply")
        s.ears.once_more = lambda began: "write a reply in blue"
        s.going = head = Head(s.active)
        head.ended = time.perf_counter() - .5
        head.began = head.ended - 1
        self.say(s, "in blue")
        s.turn_over(*s.piece, s.epoch)
        self.assertTrue(s.left_out("don't send it", time.perf_counter_ns()))
        self.assertEqual(s.went_on(head, dict(do="look")), "write a reply in blue don't send it")

    def test_late_doubt_callback_cannot_stop_replacement(self):
        s = session("edit the document")
        self.say(s, "not that one")
        old = s._stop_doubt
        s.stop()
        s.terppilot.halted = False
        s.active = "new work"
        s.expire_doubt(old)
        self.assertFalse(s.terppilot.halted)

    def test_desired_withdrawal_and_preserved_parameters(self):
        samples = dict(
            en=("I would like you to end this copying", "leave the indentation unchanged"),
            de=("Ich will dass du das Kopieren beendest", "lass die Einrückung unverändert"),
            es=("Quiero que dejes esta copia", "deja la sangría sin cambios"),
            fr=("Je veux que tu cesses cette copie", "laisse le retrait inchangé"),
            pt=("Quero que termines esta cópia", "deixa o recuo sem alterações"),
            it=("Voglio che termini questa copia", "lascia il rientro invariato"))
        for lang, (withdrawal, addition) in samples.items():
            tongue.use(lang)
            with self.subTest(lang=lang):
                self.assertTrue(words.stop_doubt(withdrawal))
                self.assertFalse(words.stop_doubt(addition))

    def test_positive_correction_and_attention_additions(self):
        for text in ("No, rename the folder.", "Never mind the chatter and add a note.", "Never mind, keep going."):
            with self.subTest(text=text):
                self.assertFalse(words.stop_doubt(text))

    def test_negated_parameter_with_a_partitive_article(self):
        tongue.use("fr")
        for text in ("pas de virgules dans le titre", "pas d'espaces dans le nom", "sans du gras dans le texte"):
            with self.subTest(text=text):
                s = session("write the document")
                self.say(s, text)
                self.assertTrue(s.terppilot.clear.is_set())
                self.assertNotIn("Stop it?", s.told)
                self.assertFalse(s.terppilot.halted)
        self.assertTrue(words.stop_doubt("pas de publication"))

    def test_additions_do_not_ask(self):
        samples = dict(en=("no spaces in the file name", "don't forget the attachment"),
                       de=("keine Leerzeichen im Dateinamen", "vergiss den Anhang nicht"),
                       es=("sin espacios en el nombre", "no olvides el adjunto"),
                       fr=("sans espaces dans le nom", "n'oublie pas la piece jointe"),
                       pt=("sem espacos no nome", "nao esquece o anexo"),
                       it=("senza spazi nel nome", "non dimenticare l'allegato"))
        for lang, texts in samples.items():
            tongue.use(lang)
            for text in texts:
                s = session("edit the document")
                self.assertFalse(s.pause_doubt(text, time.perf_counter()))
                self.assertTrue(s.terppilot.clear.is_set())
                self.assertFalse(s.terppilot.halted)
                self.assertNotIn("Stop it?", s.told)

    def test_quotes_other_speaker_and_idle_do_not_hold(self):
        for text in ('Write "not that one"', "don't forget the attachment"):
            s = session("edit the document")
            self.assertFalse(s.pause_doubt(text, time.perf_counter()))
        s = session()
        self.assertFalse(s.pause_doubt("not that one", time.perf_counter()))
        s = session("edit the document")
        s.doubtful = lambda *a: True
        s.voice.go_on = lambda: None
        self.say(s, "not that one")
        self.assertTrue(s.terppilot.clear.is_set())

    def test_certain_refusal_stays_with_the_existing_approval(self):
        for lang, text in (("en", "No."), ("de", "Nein."), ("es", "No."),
                           ("fr", "Non."), ("pt", "Não."), ("it", "No.")):
            tongue.use(lang)
            with self.subTest(lang=lang):
                s = session("edit the document")
                card = dict(what='Press "Send"', done=threading.Event(), yes=None)
                s.pending = card
                try:
                    self.assertFalse(s.pause_doubt(text, time.perf_counter()))
                    self.assertTrue(s.terppilot.clear.is_set())
                    self.assertNotIn("Stop it?", s.told)
                    self.assertIs(s.pending, card)
                finally:
                    s.terppilot.halted = True

    def test_a_correction_that_names_what_he_wants_is_no_question(self):
        for text in ("No, the other one.", "No, the blue one.", "Don't send it. Save it as a draft."):
            with self.subTest(text=text):
                s = session("edit the document")
                self.assertFalse(s.pause_doubt(text, time.perf_counter()))
                self.assertTrue(s.terppilot.clear.is_set())
                self.assertNotIn("Stop it?", s.told)

    def test_a_no_in_other_words_answers_the_card(self):
        for text in ("not that one", "No, leave it.", "not yet"):
            with self.subTest(text=text):
                s = session("edit the document")
                card = dict(what='Press "Send"', question="Send?", done=threading.Event(), yes=None, shown=time.perf_counter())
                s.pending = card
                self.say(s, text)
                self.assertTrue(card["done"].is_set())
                self.assertFalse(card["yes"])
                self.assertNotIn("Stop it?", s.told)

    def test_doubt_yes_never_approves_send(self):
        s = session("edit the document")
        card = dict(what='Press "Send"', question="Send?", done=threading.Event(), yes=None, shown=time.perf_counter())
        self.say(s, "not that one")
        self.assertEqual(s.told[-1], "Stop it?")
        s.pending = card                # it comes up while he is asked
        self.say(s, "yes", 1)
        self.assertIsNot(card["yes"], True)
        self.assertTrue(s.terppilot.halted)


if __name__ == "__main__":
    unittest.main()
