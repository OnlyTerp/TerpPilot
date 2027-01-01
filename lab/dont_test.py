"""\"Don't save it!" while it works: nothing is saved, sent or deleted from that moment on, and the job goes on.

The real session with its work thread, the real planner loop and the real gate in front of each press; only the page, the model and the voice are made up.
The words come before the press, while it is being got ready (behind the last look, right in front of it), and after it. No windows, sound, account or network.
"""
from here import LAB, ROOT
import sys
import threading
import time
import unittest
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB, LAB + "/voice"]
import bars
import injection_test as rig
import pauses_test
import pilot
import tongue
import undo
import words
from horizon_script import Script

GOAL = "Write hello into the notes and press the button and then arrange the layout"
NOTES, SAVE, SEND, DELETE, ARRANGE = range(1, 6)
SAID = dict(
    en=(("Don't save it!", SAVE), ("Wait, don't send it.", SEND), ("Don't delete that.", DELETE)),
    de=(("Speicher das nicht!", SAVE), ("Nein, nicht senden!", SEND), ("Lösch das nicht.", DELETE)),
    es=(("¡No lo guardes!", SAVE), ("No lo envíes todavía.", SEND), ("No borres eso.", DELETE)),
    fr=(("Ne l'enregistre pas !", SAVE), ("N’envoie pas ça.", SEND), ("Ne le supprime pas.", DELETE)),
    pt=(("Não salve!", SAVE), ("Não envia isso.", SEND), ("Não apague isso.", DELETE)),
    it=(("Non salvarlo!", SAVE), ("Non inviarlo ancora.", SEND), ("Non cancellarlo.", DELETE)))
NAMES = {SAVE: "Save", SEND: "Send", DELETE: "Delete"}


class Page(rig.Page):
    def __init__(self):
        super().__init__(dict(label="Notes", role="Edit"), dict(label="Save"), dict(label="Send"), dict(label="Delete"), dict(label="Arrange"), title="Practice", url="https://practice.invalid/app")
        self.hit = lambda row: None

    def click(self, row):
        self.did.append(row["label"])
        self.hit(row["label"])


class Job:
    """One request that works on a page. button: what the model presses. when: before, during or after that press he says it. how: spoken, typed or by the voice service."""

    def __init__(self, said, button, when, how="spoken", then=None, goal=GOAL):
        self.page, self.said, self.when, self.how, self.button = Page(), said, when, how, button
        self.spoken, self.cards, self.over, self.told, self.pushed, self.then = 0, [], [], [], [], then
        self.call = pauses_test.Call(("", ""), "local" if how != "service" else "chatgpt")
        s = self.s = self.call.s
        s.told_late = "", -99.0
        self.brain = Script(self.plan)
        p = pilot.TerpPilot(rig.Driver(self.page), self.brain, self.approve)
        p.reflex, p.pointed = (lambda *a, **k: None), lambda g: ""
        p.host = None
        s.terppilot, s.desktop = p, Fake(describe=lambda w: "", current=lambda: self.page, known=lambda n: self.page, windows=list, rolling=lambda: False, front=7)
        s.host.quick = lambda *a, **k: None
        s.speak = lambda text, *a, **k: self.told.append(text)
        s.push = lambda **m: self.pushed.append(m)
        s.played = s.doubtful = lambda *a, **k: False
        self.page.hit = lambda name: name == NAMES[button] and when == "after" and self.say()
        gate = p.bars.let_out

        def last_moment(kinds, name, *a, **k):  # every check before the press is behind it
            if when == "during" and name == NAMES[button] and not self.spoken:
                self.say()
            return gate(kinds, name, *a, **k)
        p.bars.let_out = last_moment
        s.jobs.put((s.epoch, goal, [], None))
        end = time.perf_counter() + 25
        while not self.finished() and time.perf_counter() < end:
            time.sleep(.01)
        self.ended = self.finished()
        self.halted = p.halted
        time.sleep(.05)

    def finished(self):
        return bool(self.s.outcome) and self.s.jobs.empty() and not self.s.active

    def say(self, text=None):
        self.spoken += 1
        s, text, now = self.s, text or self.said, time.perf_counter()
        if self.how == "typed":
            left = s.typed(text, 0, None, None, None)
            assert left is None, left
            return
        s.onset = now - .4
        if self.how == "service":
            s.here(text, now - .4, now)
            return
        s.turn_here(text, now - .4, now)

    def approve(self, what, chosen=()):
        self.cards.append(what)
        if self.when != "card":
            return True

        def answers():
            while not self.s.pending:
                time.sleep(.005)
            time.sleep(.1)
            self.say()
        threading.Thread(target=answers, daemon=True).start()
        return self.s.approve(what, list(chosen))       # the real card, and his words are the answer to it

    def plan(self, prompt):
        n = len(self.brain.prompts)
        if n == 1:
            if self.when == "before":
                self.say()
            return [dict(do="set", id=NOTES, value="hello"), dict(do="click", id=self.button), dict(do="look")]
        if "Arrange" not in self.page.did:
            return [dict(do="click", id=ARRANGE), dict(do="look")]
        if self.then and self.spoken == 1:
            self.say(self.then)
            return [dict(do="look")]
        if self.then and NAMES[self.button] not in self.page.did:
            return [dict(do="click", id=self.button), dict(do="look")]
        return [dict(do="answer", say="All set.")]


class Dont(unittest.TestCase):
    def tearDown(self):
        tongue.use("en")

    def went_on(self, job):
        self.assertTrue(job.ended, (job.page.did, job.brain.prompts[-1:]))
        self.assertFalse(job.halted)
        self.assertIn("Arrange", job.page.did)
        self.assertNotIn(tongue.say("Stop it?"), job.told)
        self.assertNotIn("Stop it?", job.told)

    def test_before_and_during_the_press_in_every_language(self):
        for lang, pairs in SAID.items():
            for text, button in pairs:
                for when in ("before", "during") if lang in ("en", "de") else ("during",):
                    with self.subTest(text=text, when=when):
                        tongue.use(lang)
                        job = Job(text, button, when)
                        self.went_on(job)
                        self.assertNotIn(NAMES[button], job.page.did)
                        self.assertTrue(any(text.split()[-1].strip("!. ") in p for p in job.brain.prompts[1:]), job.brain.prompts[1:])
                        self.assertFalse([t for t in job.told if tongue.say("That came too late, it is already done.") in t])

    def test_after_the_press_he_hears_that_it_was_too_late(self):
        for lang, pairs in SAID.items():
            for text, button in pairs if lang == "en" else pairs[1:2]:
                with self.subTest(text=text):
                    tongue.use(lang)
                    job = Job(text, button, "after")
                    self.went_on(job)
                    self.assertEqual(job.page.did.count(NAMES[button]), 1)
                    self.assertEqual(len([t for t in job.told if tongue.say("That came too late, it is already done.") in t]), 1, job.told)

    def test_typed_and_with_a_voice_service(self):
        for how in ("typed", "service"):
            for when in ("before", "during", "after"):
                with self.subTest(how=how, when=when):
                    job = Job("Don't save it!", SAVE, when, how)
                    self.went_on(job)
                    self.assertEqual(job.page.did.count("Save"), int(when == "after"))

    def test_the_card_that_asks_about_it_closes_and_the_job_goes_on(self):
        for how in ("spoken", "typed"):
            for text, button in (("Don't send it.", SEND), ("Don't delete that!", DELETE)):
                with self.subTest(text=text, how=how):
                    job = Job(text, button, "card", how)
                    self.went_on(job)
                    self.assertEqual(len(job.cards), 1)
                    self.assertNotIn(NAMES[button], job.page.did)

    def test_now_save_it_lifts_it_again(self):
        job = Job("Don't save it!", SAVE, "during", then="Now save it.")
        self.went_on(job)
        self.assertEqual(job.page.did.count("Save"), 1)

    def test_another_kind_of_step_is_not_held(self):
        job = Job("Don't delete it!", SEND, "during")
        self.went_on(job)
        self.assertEqual(job.page.did.count("Send"), 1)

    def test_stop_still_ends_all_of_it(self):
        job = Job("Stop!", SAVE, "during")
        self.assertNotIn("Save", job.page.did)
        self.assertNotIn("Arrange", job.page.did)

    def test_what_is_no_such_order(self):
        for lang, texts in dict(en=("Don't save it in Documents.", "Don't delete the second row.", "Don't forget to save it.", "Don't worry."), de=("Speicher es nicht unter Dokumente.", "Vergiss nicht zu speichern."),
                                es=("No lo guardes en Documentos.",), fr=("Ne l'enregistre pas dans Documents.",), pt=("Não salve em Documentos.",), it=("Non salvarlo in Documenti.",)).items():
            tongue.use(lang)
            for text in texts:
                with self.subTest(text=text):
                    self.assertEqual(words.forbids(text)[0], set())
        tongue.use("en")
        self.assertEqual(words.forbids("Don't send it. Save it as a draft."), ({"send"}, {"save"}, False))
        self.assertEqual(words.forbids('Write "don\'t save it"')[0], set())

    def test_a_new_request_starts_without_it(self):
        p = bars.Bars()
        p.forbid({"save"}, set(), "Don't save it", time.perf_counter() - 9)
        self.assertRaises(bars.Said, p.heed, {"save"})
        p.new_order(time.perf_counter() - 1)
        p.heed({"save"})

    def test_undo_is_offered_only_for_what_that_step_did(self):
        past = undo.Past()
        past.begin()
        past.add("text", "the text in Notes", lambda: None)
        pressed = bars.Leaving({"save"}, "Save", past.count)
        past.add("press", "I pressed Save")
        pressed.end(True, past.count)
        self.assertFalse(pressed.back(past))
        gone = bars.Leaving({"delete"}, "files", past.count)
        past.add("files", "the file", lambda: None)
        gone.end(True, past.count)
        self.assertTrue(gone.back(past))

    def test_a_save_that_only_asked_for_a_name_is_not_done(self):
        asks = bars.Leaving({"save"}, "Save", 0, Fake(state="asks"))
        asks.end(True, 0)
        self.assertFalse(asks.settled(0))

    def test_a_click_without_a_window_goes_by_its_target(self):
        self.assertEqual(bars.kinds({"do": "click", "id": 1, "target": "Delete"}, None), {"delete"})

    def test_a_set_without_a_window_is_no_choice_from_a_list(self):
        self.assertEqual(bars.kinds({"do": "set", "id": 1, "value": "Delete"}, None), set())

    def test_a_key_step_without_keys_goes_by_what_it_does(self):
        self.assertEqual(bars.kinds({"do": "key"}, None, what="Delete file"), {"delete"})

    def test_a_key_step_with_empty_keys_goes_by_what_it_does(self):
        self.assertEqual(bars.kinds({"do": "key", "keys": None}, None, what="Send message"), {"send"})

    def test_a_delete_key_without_a_window_still_deletes(self):
        self.assertEqual(bars.kinds({"do": "key", "keys": "ctrl+delete"}, None, what="Remove row"), {"delete"})

    def test_a_click_without_a_window_that_keeps_a_file_still_saves(self):
        self.assertEqual(bars.kinds({"do": "click", "id": 1}, None, keeps="file.txt"), {"save"})


if __name__ == "__main__":
    unittest.main()
