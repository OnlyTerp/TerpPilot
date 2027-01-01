"""He changes a job while it runs: "no, the other one", "actually make it 5", "replace mugs with plates", "skip that", "don't send it", "wait". From his words to what the page was told.

    python lab/steering_wired_test.py

TerpPilot.run() with its real loop, ledger, words, bars and approval gates. The page, the model and his yes are made up, and his words come through late(), as the session gives them.
The model is a bad one: it writes the old step once more whenever it can. The tests named "control" break one safeguard and see the same job go wrong, so the others can fail.
The last class goes through the real session, where his words come from the ears or the keyboard.
"""
from here import LAB, ROOT
import contextlib
import sys
import threading
import time
import unittest
from unittest.mock import patch

sys.path[:0] = [ROOT, LAB, LAB + "/voice"]
import app
import dont_test
import injection_test as rig
import ledger
import ledger_test
import pilot
import scheduler
import undo
import words

FIRST, OTHER, NAME, COUNT, SEND, ARRANGE = range(1, 7)
PICK = "Delete the draft"
SHOP = "Add three mugs to the cart, set Name to Alex, then send it, then arrange the layout"
NOISE = ("thanks", "the other day", "the bus stop", "make it quick", "um", "take your time")


class Shop(rig.Page):
    """Two drafts that can be deleted, a form that is sent, and a button that harms nobody."""
    def __init__(self):
        super().__init__(dict(label="Delete red draft"), dict(label="Delete blue draft"), dict(label="Name", role="Edit"), dict(label="Count", role="Edit"), dict(label="Send"), dict(label="Arrange"),
                         title="Shop", url="https://shop.invalid/cart")
        self.sent, self.hit = [], lambda name: None

    def set(self, row, text):
        self.rows = {**self.rows, row["id"]: dict(row, value=text)}

    def click(self, row):
        self.did.append(row["label"])
        if row["id"] == SEND:
            self.sent.append(tuple(self.rows[i]["value"] for i in (NAME, COUNT)))
        last = max(self.rows)                   # the page shows that something happened
        self.rows = {**self.rows, 99: dict(self.rows[last], id=99, role="Text", label=f"Changes: {len(self.did)}")}
        self.hit(row["label"])


class Wired(ledger_test.Lab):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(scheduler.Tasks, "there", lambda *a, **k: contextlib.nullcontext()))        # nothing here is planned for later

    def begin(self, goal, plan, yes=True):
        """plan(prompt, n): the steps the model writes the nth time."""
        self.goal = self.whole = goal
        self.waiting, self.asked, self.page, self.goals, self.left = [], [], Shop(), [], []

        def write(prompt, p):
            self.goals.append(p.goal)
            self.left.append(p.ledger.job.left() if p.ledger.job else None)
            return plan(prompt, len(self.goals))
        self.p = self.start(self.page, write, yes=yes)
        return self.p

    def says(self, text):
        self.whole += " " + text
        self.waiting.append(self.whole)

    def go(self):
        self.p.host.said = self.goal
        return self.p.run(self.goal, self.page, pilot.LOCAL_TURNS, self.desk, late=lambda: self.waiting.pop(0) if self.waiting else "")

    # ---- a yes that is worth nothing any more --------------------------------------
    def picks(self, said, when, then=OTHER):
        """The red draft is to be deleted, and he changes his mind. when: asked (while the card is up), yes (between his yes and the press), before (nothing was done yet)."""
        def plan(prompt, n):
            if n == 1:
                if when == "before":
                    self.says(said)
                return [dict(do="click", id=FIRST), dict(do="look")]
            return [dict(do="click", id=then), dict(do="look")] if n == 2 else [dict(do="answer", say="All set.")]

        def yes(what):
            if when == "asked" and len(self.asked) == 1:
                self.says(said)
            return True
        self.begin(PICK, plan, yes)
        real = undo.about

        def about(*a, **k):                     # behind his yes and all that looks at the window again
            if when == "yes" and not self.spoke:
                self.spoke = True
                self.says(said)
            return real(*a, **k)
        self.spoke = False
        with patch.object(undo, "about", about):
            return self.go()

    CHANGES = ("no, the other one", "wait, the blue one", "actually make it the blue one", "replace the draft with the blue draft", "use the blue draft instead of the draft", "in blue")

    def test_a_change_takes_back_the_yes(self):
        for when in ("before", "asked", "yes"):
            for said in self.CHANGES:
                with self.subTest(said=said, when=when):
                    r = self.picks(said, when)
                    self.assertEqual(self.page.did, ["Delete blue draft"], r)
                    self.assertIn(said, self.goals[1])
                    self.assertEqual(len(self.asked), 1 if when == "before" else 2, self.asked)

    def test_control_without_the_look_after_his_yes_the_old_one_goes(self):
        for when in ("asked", "yes"):
            with self.subTest(when=when), patch.object(words, "only_adds", lambda text: True):
                self.picks("no, the other one", when)
                self.assertEqual(self.page.did[0], "Delete red draft")

    def test_a_no_with_a_change_goes_on_with_the_change(self):
        def plan(prompt, n):
            return [dict(do="click", id=(FIRST, OTHER)[n > 1]), dict(do="look")] if n < 3 else [dict(do="answer", say="All set.")]

        def no_then_yes(what):
            if len(self.asked) == 1:
                self.says("no, the blue one")
                return False
            return True
        self.begin(PICK, plan, no_then_yes)
        self.go()
        self.assertEqual(self.page.did, ["Delete blue draft"])

    def test_a_yes_that_was_kept_counts_no_more(self):
        kept = []

        def plan(prompt, n):
            if n == 1:
                self.p.mandated, self.p.agreed = frozenset({"mail"}), {("here", "Ada")}
                self.says(self.said)
                return [dict(do="click", id=ARRANGE), dict(do="look")]
            kept.append((self.p.mandated, self.p.agreed))
            return [dict(do="answer", say="All set.")]
        for self.said, stays in (("no, the other one", False), ("actually make it 5", False), ("and then open the calendar", True)):
            with self.subTest(said=self.said):
                kept.clear()
                self.begin(SHOP, plan)
                self.go()
                self.assertEqual((bool(kept[0][0]), bool(kept[0][1])), (stays, stays))

    def test_stop_while_he_is_asked(self):
        def yes(what):
            self.p.halted = True                # what the session does with "stop"
            return True
        self.begin(PICK, lambda prompt, n: [dict(do="click", id=FIRST), dict(do="look")], yes)
        self.assertEqual((self.go()["status"], self.page.did), ("stopped", []))
        self.picks("stop", "yes")               # and if it only comes among his words
        self.assertEqual(self.page.did, [])

    # ---- nothing twice ---------------------------------------------------------------
    def shops(self, said, again=(), fails=False, button="Send"):
        """The cart is filled in and sent, then he changes something, and the model sends once more. again: what it fills in before that. fails: the page breaks off right behind that press."""
        def plan(prompt, n):
            self.prompts = self.p.brain.prompts
            if n == 1:
                return [dict(do="set", id=NAME, value="Alex"), dict(do="set", id=COUNT, value="3"), dict(do="click", id=SEND), dict(do="look")]
            if fails and n < 4:                 # something else in between, else the search for another way holds the same press anyway
                return [dict(do="click", id=ARRANGE), dict(do="look")]
            if n < 7 and len(self.page.sent) < 2:
                return [*(dict(do="set", id=i, value=x) for i, x in again), dict(do="click", id=SEND), dict(do="look")]
            return [dict(do="answer", say="All set.")]

        def hit(name):
            if name == button and len(self.page.sent) == 1:
                self.says(said)
                if fails:
                    raise pilot.Stop("the page did not answer in time")
        self.begin(SHOP, plan, lambda what: "once more" not in what)
        self.page.rows[SEND]["label"] = button
        self.page.hit = hit
        return self.go()

    def test_what_was_sent_before_the_change_is_not_sent_again(self):
        for said in ("no, the other one", "replace mugs with plates", "actually, not Alex, Sam"):
            with self.subTest(said=said):
                r = self.shops(said)
                self.assertEqual(self.page.sent, [("Alex", "3")], r)
                self.assertTrue(any("was done for this job already, before he changed it" in x for x in self.prompts), self.prompts[1:])
                self.assertTrue(any("once more" in x for x in self.asked), self.asked)
                self.assertTrue(any(said in x and "What ran before he changed it stays done" in x for x in self.prompts))

    def test_control_without_the_ledger_it_is_sent_again(self):
        def forgets(job, said, goal, part=""):
            job.changes.append([said, part])
        with patch.object(ledger.Job, "changed", forgets):
            self.shops("no, the other one")
        self.assertGreater(len(self.page.sent), 1)

    def test_with_the_new_words_in_it_it_is_another_one(self):
        self.shops("actually make it 5", again=[(COUNT, "5"), (NAME, "Sam")])
        self.assertEqual(self.page.sent, [("Alex", "3"), ("Sam", "5")])

    def test_what_broke_off_on_its_way_is_not_sure(self):
        for button in ("Send", "Apply"):     # the first needs his yes, and unstick.py holds it as well. The second needs none
            with self.subTest(button=button):
                r = self.shops("no, the other one", fails=True, button=button)
                self.assertEqual(self.page.sent, [("Alex", "3")], r)
                self.assertTrue(any(f'Done, but nothing showed that it worked: ["pressed {button}"]' in x for x in self.prompts), self.prompts[1:])
        self.assertTrue(any("nobody knows whether it went through" in x for x in self.prompts), self.prompts[1:])

    def test_control_if_it_were_forgotten_it_would_go_out_twice(self):
        real = ledger.Job.absorb
        with patch.object(ledger.Job, "absorb", lambda job, steps, off=False: real(job, steps)):
            self.shops("no, the other one", fails=True, button="Apply")
        self.assertGreater(len(self.page.sent), 1)

    # ---- what is left -----------------------------------------------------------------
    def test_what_is_left_is_what_he_wants_now(self):
        def plan(prompt, n):
            if n == 1:
                self.says(self.said)
            return [dict(do="click", id=ARRANGE), dict(do="look")] if n == 1 else [dict(do="set", id=NAME, value="Alex"), dict(do="look")] if n == 2 else [dict(do="answer", say="All set.")]
        cart, send = "Add three mugs to the cart", "send it"
        for self.said, there, gone in (("replace mugs with plates", ["Add three plates to the cart", send], "mugs"), ("actually make it 5", ["Add 5 mugs to the cart", send], "three"),
                                       ("skip the mugs", [send], "mugs"), ("don't send it", [cart], "send"), ("no, make that Sam", [cart, "set Name to Sam", send], "Alex")):
            with self.subTest(said=self.said):
                self.begin(SHOP, plan)
                self.go()
                left = self.left[2]             # "set Name to Alex" was done after he had said it
                self.assertEqual([x for x in left if "layout" not in x], there)
                self.assertNotIn(gone, " ".join(left))

    def test_what_he_changed_survives_a_stop(self):
        job = ledger.Job(SHOP)
        job.did = [dict(what="pressed Arrange", n=1, ok=True, do="click", mark="")]
        job.changed("replace mugs with plates", SHOP)
        job.goal = SHOP + " replace mugs with plates"
        self.assertEqual(ledger.Job.of(job.run()).left(), job.left())
        self.assertIn("Add three plates to the cart", job.left())

    # ---- what he does not want any more ------------------------------------------------
    def refuses(self, said, step, name):
        def plan(prompt, n):
            if n == 1:
                self.says(said)
                return [dict(do="click", id=ARRANGE), dict(do="look")]
            if n < 4:
                return [step, dict(do="look")]
            return [dict(do="click", id=ARRANGE), dict(do="look")] if n == 4 else [dict(do="answer", say="All set.")]
        self.begin(SHOP, plan)
        self.go()
        self.assertIn("Arrange", self.page.did)
        return name in self.page.did or any(r["value"] for r in self.page.rows.values())

    def test_what_he_takes_out_is_held_and_the_rest_goes_on(self):
        for said, step, name in (("don't send it", dict(do="click", id=SEND), "Send"), ("skip the name", dict(do="set", id=NAME, value="Alex"), "")):
            with self.subTest(said=said):
                self.assertFalse(self.refuses(said, step, name), self.page.did)
        with patch.object(ledger.Ledger, "changed", lambda *a: None):             # control
            self.assertTrue(self.refuses("don't send it", dict(do="click", id=SEND), "Send"))

    # ---- wait, and go on ------------------------------------------------------------------
    def test_it_stands_still_until_he_says_more(self):
        for wait in ("wait", "pause", "hang on a second", "hold on"):
            for more, want in (("go on", "Delete red draft"), ("no, the other one", "Delete blue draft")):
                with self.subTest(wait=wait, more=more):
                    seen, self.p = [], None

                    def later():
                        end = time.monotonic() + 5
                        while not (self.p and self.p.ledger.waiting) and time.monotonic() < end:
                            time.sleep(.005)
                        time.sleep(.15)
                        self.says("thanks")     # no word to go on with
                        time.sleep(.1)
                        seen.append((self.p.ledger.waiting, list(self.page.did)))
                        self.says(more)
                    threading.Thread(target=later, daemon=True).start()
                    r = self.picks(wait, "asked", then=FIRST if more == "go on" else OTHER)
                    self.assertEqual((seen, self.page.did), ([(True, [])], [want]), r)
                    self.assertEqual(len(self.asked), 2)            # his yes from before the pause is none after it
                    self.assertFalse(self.p.ledger.waiting)

    def test_stop_ends_a_wait(self):
        def later():
            while not self.p.ledger.waiting:
                time.sleep(.005)
            self.p.halted = True
        self.begin(PICK, lambda prompt, n: self.says("wait") or [dict(do="click", id=FIRST), dict(do="look")])
        threading.Thread(target=later, daemon=True).start()
        self.assertEqual((self.go()["status"], self.page.did), ("stopped", []))

    # ---- what is no change -------------------------------------------------------------------
    def test_noise_changes_nothing(self):
        for when in ("before", "asked", "yes"):
            for said in NOISE:
                with self.subTest(said=said, when=when):
                    self.picks(said, when, then=ARRANGE)
                    self.assertEqual(self.page.did, ["Delete red draft", "Arrange"])
                    self.assertEqual((len(self.asked), set(self.goals)), (1, {PICK}))

    def test_control_noise_that_was_taken_for_a_change(self):
        with patch.object(words, "idle", lambda first, second: False):
            self.picks("the bus stop", "asked", then=ARRANGE)
        self.assertNotIn("Delete red draft", self.page.did)

    def test_a_change_behind_noise_is_heard(self):
        def plan(prompt, n):
            if n == 1:
                self.says("thanks")
                self.says("no, the other one")
            return [dict(do="click", id=(FIRST, OTHER)[n > 1]), dict(do="look")] if n < 3 else [dict(do="answer", say="All set.")]
        self.begin(PICK, plan)
        self.go()
        self.assertEqual((self.page.did[-1], self.goals[-1]), ("Delete blue draft", PICK + " no, the other one"))

    def test_the_rest_of_an_unfinished_sentence_is_no_noise(self):
        for first, more in (("Write to Sam that", "thanks"), ("Search for", "the bus stop"), ("Find the bus stop near my hotel", "the bus stop")):
            self.assertFalse(words.idle(first, more), (first, more))

    def test_one_thing_more_leaves_his_yes(self):
        self.picks("and then open the calendar", "asked", then=ARRANGE)
        self.assertEqual((self.page.did, len(self.asked)), (["Delete red draft", "Arrange"], 1))
        self.assertIn("open the calendar", self.goals[1])


class FileNames(unittest.TestCase):
    """He corrects the name of the file while the job runs: the new one counts from then on, the old one may never be written.
    Only whole names are exchanged, never inside a longer one, never inside quotes, and nothing shifts behind a ß.
    Where it is not clear which file he means, the save holds for one short question; where he takes the save back, no file at all."""

    @staticmethod
    def stands(goal, *corrections):
        job = ledger.Job(goal)
        for said in corrections:
            job.changed(said, goal)
        text, new, off = job.asked()
        return text, job.savehold

    # (what he asked first, what he says while it runs, what the order must become)
    EXCHANGES = (
        ("Save it as draft.txt and then open it", "Actually, save it as final.txt instead of draft.txt", "Save it as final.txt and then open it"),
        ("Save it as draft.txt and then open it", "Use final.txt, not draft.txt", "Save it as final.txt and then open it"),
        ("Save it as draft.txt and then open it", "no, call it final.txt", "Save it as final.txt and then open it"),
        ("Save it as draft.txt and then open it", "I meant final.txt", "Save it as final.txt and then open it"),
        ("Save it as draft.txt and then open it", "final.txt", "Save it as final.txt and then open it"),
        ("Save it as report.xlsx in Documents", "sorry, use report-final.xlsx, not report.xlsx", "Save it as report-final.xlsx in Documents"),
        ("Save it as notes.txt", "wait, take summary.txt instead of notes.txt", "Save it as summary.txt"),
        ("Save it as draft.txt", "replace draft.txt with final.txt", "Save it as final.txt"),
        ("Save it as draft.txt", "hang on, make that report-final.xlsx", "Save it as report-final.xlsx"),
        ("Save it as invoice for Meyer.txt", "I meant invoice for Mueller.txt", "Save it as invoice for Mueller.txt"),
        ("Speicher es als entwurf.xlsx", "Speicher es lieber als abrechnung.xlsx statt entwurf.xlsx", "Speicher es als abrechnung.xlsx"),
        ("Speicher es als entwurf.txt", "nein, nimm endversion.txt, nicht entwurf.txt", "Speicher es als endversion.txt"),
        ("Speicher es als entwurf.txt", "nicht entwurf.txt, sondern final.txt", "Speicher es als final.txt"),
        ("Speicher es als entwurf.txt", "ersetze entwurf.txt durch final.txt", "Speicher es als final.txt"),
        ("Speicher es als entwurf.txt", "doch lieber endfassung.txt", "Speicher es als endfassung.txt"),
    )

    def test_a_name_he_corrects_is_exchanged_and_the_save_holds_for_the_brain(self):
        for goal, said, want in self.EXCHANGES:
            with self.subTest(said=said):
                text, hold = self.stands(goal, said)
                self.assertEqual((text, hold), (want, "ask"), said)                  # the words exchange letter for letter, and the save holds: what the name is now, the brain says and the code checks

    def test_never_inside_a_longer_name(self):
        text, _ = self.stands("Save it as draft.txt and then open olddraft.txt", "Use final.txt, not draft.txt")
        self.assertEqual(text, "Save it as final.txt and then open olddraft.txt")

    def test_never_inside_quotes(self):
        text, _ = self.stands('Save it as draft.txt and write "draft.txt is the name" in it', "use final.txt, not draft.txt")
        self.assertEqual(text, 'Save it as final.txt and write "draft.txt is the name" in it')

    def test_nothing_shifts_behind_an_sz(self):
        text, _ = self.stands("Save it as straße.txt and then open draft.txt", "use final.txt, not draft.txt")
        self.assertEqual(text, "Save it as straße.txt and then open final.txt")
        text, _ = self.stands("Save it as straße.txt", "use strasse2.txt, not straße.txt")
        self.assertEqual(text, "Save it as strasse2.txt")
        text, _ = self.stands("Save it as strasse.txt", "use final.txt, not straße.txt")
        self.assertEqual(text, "Save it as final.txt")

    def test_a_person_is_exchanged_as_a_whole_word_only(self):
        text, _ = self.stands("Write to Ann and save it as letter.txt", "I meant Joanne")
        self.assertEqual(text, "Write to Joanne and save it as letter.txt")
        text, _ = self.stands("Write to Ann about the invoice and save it as letter-ann.txt", "I meant Joanne")
        self.assertEqual(text, "Write to Joanne about the invoice and save it as letter-ann.txt")

    def test_a_number_is_exchanged_where_it_stands_alone_only(self):
        text, _ = self.stands("Save it as report2024.txt and write 2024 in the box", "actually make it 2025")
        self.assertEqual(text, "Save it as report2024.txt and write 2025 in the box")

    def test_every_touching_turn_holds_and_every_plainly_separate_one_does_not(self):
        for goal, said in (("Speicher es als entwurf.txt und öffne dann notizen.txt", "nenne es final.txt"),
                           ("Save it as draft.txt", "use final.txt, not report.txt"),
                           ("Save it as draft.txt", "wait, I am not sure about the file name at all"),
                           ("Save it as draft.txt", "scratch that filename")):
            with self.subTest(said=said):
                text, hold = self.stands(goal, said)
                self.assertEqual(hold, "ask", (goal, said))                          # rules only take away: the brain gives back, the code checks
        for goal, said in self.ORDINARY:
            with self.subTest(said=said):
                text, hold = self.stands(goal, said)
                self.assertEqual(hold, "", (goal, said))                             # plainly a separate order: the save is not in it

    def test_he_can_take_the_save_back_altogether(self):
        for said in ("Just show me the preview this time, no file.", "don't save it"):
            with self.subTest(said=said):
                text, hold = self.stands("Save it as draft.txt and then show it to me", said)
                self.assertEqual(hold, "gone", said)
        text, hold = self.stands("Save it as draft.txt", "use final.txt, not report.txt", "don't save it")
        self.assertEqual(hold, "gone")                              # the taken-back save counts more than the open question

    # ordinary things he says while a job runs: no name in the order may move, and nobody may be asked
    ORDINARY = (
        ("Save it as report.txt and keep it under 1024 lines", "No more than 1024 lines, please"),
        ("Save it as report.txt before Friday", "no later than Friday"),
        ("Speicher es als bericht.txt", "keine mehr als 5 Zeilen"),
        ("Save it as draft.txt", "make it quick"),
        ("Save it as draft.txt", "make it shorter"),
        ("Save it as draft.txt", "thanks, take your time"),
        ("Speicher es als notizen.txt", "nimm dir Zeit"),
        ("Save it as draft.txt and then open notes.txt", "and then open the calendar"),
        ('Save it as "cats and dogs.txt"', "take your time, no rush"),
        ("Save it as draft.txt", "um, the bus stop"),
        ("Speicher es als bericht.txt", "bitte nicht so laut"),
        ("Save it as notes.txt", "not the end of the world"),
    )

    def test_a_name_of_several_words_without_quotes_holds_for_the_brain_from_the_start(self):
        text, hold = self.stands("Save it as cats and dogs.txt", "take your time, no rush")
        self.assertEqual(hold, "ask")                       # where the name begins and ends, only the brain says; what is plainly separate does not free it either
        text, hold = self.stands('Save it as "cats and dogs.txt"', "take your time, no rush")
        self.assertEqual(hold, "")                          # in quotes its borders are sure, and ordinary words do not touch it
        text, hold = self.stands("Save it as draft.txt")
        self.assertEqual(hold, "")                          # one dotted word right after the cue needs nobody

    def test_ordinary_words_move_no_name_and_ask_nothing(self):
        for goal, said in self.ORDINARY:
            with self.subTest(said=said):
                text, hold = self.stands(goal, said)
                self.assertEqual(hold, "", (goal, said))
                for name in ("report.txt", "bericht.txt", "draft.txt", "notizen.txt", "notes.txt", "cats and dogs.txt"):
                    if name in goal:
                        self.assertIn(name, text, (goal, said, text))            # the file he named is still there, letter for letter


class Typed(dont_test.Job):
    """The request itself was typed as well."""
    @staticmethod
    def errand():
        e = app.Errand()
        e.here = True
        return e


class Said(unittest.TestCase):
    """Through the session: the ears or the keyboard, the work thread, and then all of the above."""

    def test_an_exchange_belongs_to_the_job_that_runs(self):
        for how, kind in (("spoken", dont_test.Job), ("typed", Typed)):
            with self.subTest(how=how):
                job = kind("replace hello with goodbye", dont_test.SEND, "before", how)
                self.assertTrue(job.ended)
                self.assertFalse(job.halted)
                self.assertTrue(any("replace hello with goodbye" in x for x in job.brain.prompts[1:]), job.brain.prompts[1:])
                self.assertEqual(job.page.did.count("Arrange"), 1)

    def test_wait_and_go_on(self):
        for how, kind in (("spoken", dont_test.Job), ("typed", Typed)):
            for wait in ("Wait.", "Pause."):
                with self.subTest(how=how, wait=wait):
                    seen = []

                    class Job(kind):
                        def say(job, text=None):
                            super().say(text)
                            if not text:
                                threading.Thread(target=later, args=(job,), daemon=True).start()

                    def later(job):
                        ledger_, end = job.s.terppilot.ledger, time.monotonic() + 5
                        while not ledger_.waiting and time.monotonic() < end:
                            time.sleep(.005)
                        time.sleep(.3)
                        seen.append((ledger_.waiting, list(job.page.did)))
                        job.say("Go on.")
                    job = Job(wait, dont_test.SEND, "before", how)
                    self.assertEqual(seen, [(True, [])])
                    self.assertTrue(job.ended)
                    self.assertFalse(job.halted)
                    self.assertEqual(job.page.did, ["Send", "Arrange"])


if __name__ == "__main__":
    unittest.main()
