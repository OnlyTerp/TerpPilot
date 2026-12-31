"""What he says while a job runs belongs to that job: "make it 4", "the first two are enough", "nimm lieber die Rechnung". Taken for a request of its own, it ended the job half done, or came when the old thing was out.

    python lab/steerjoin_test.py

Whole jobs go through the real session, planner loop, ledger and gates with the made-up page and model of steerjoin_rig.py. steerjoin_cases.py has all seventy, written before the code was read: python lab/steerjoin_rig.py
"""
from here import LAB, ROOT
import sys
import unittest
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB, LAB + "/voice"]
import app
import bars
import ledger
import onejob
import saves
import steerjoin_cases as cases
import steerjoin_rig as rig
import takeback
import tongue
import words

LIST, MAIL = cases.JOBS["list"]["ask"], cases.JOBS["mail"]["ask"]
LISTE, POST = cases.JOBS["liste"]["ask"], cases.JOBS["post"]["ask"]


class Words(unittest.TestCase):
    def tearDown(self):
        tongue.use("en")

    def test_what_belongs_to_the_job(self):
        for lang, goal, said in (("en", MAIL, ("Make it 4, not 3.", "Hmm, five o'clock is better.", "Take the attachment out first.", "Add Lisa as well.", "Send it to Tim instead.", "without the attachment")),
                                 ("en", LIST, ("The first two are enough.", "Leave out the last one.", "And Greta as well.", "Save it as party.txt instead.")),
                                 ("de", POST, ("Mach 16 Uhr draus.", "Nimm lieber die rechnung.pdf.", "Donnerstag meinte ich.", "lass den Bericht weg")),
                                 ("de", LISTE, ("Lass den Letzten weg.", "Und schreib Frank auch noch dazu.", "Nur die ersten beiden."))):
            tongue.use(lang)
            for x in said:
                with self.subTest(said=x):
                    self.assertTrue(onejob.steers(x, goal))

    def test_what_does_not(self):
        for lang, goal, said in (("en", MAIL, ("Nice, that looks good.", "Which file are you attaching?", "I wonder if Tom even reads his mails.", "Mum, dinner is at seven, okay?", "Stop.", "Cancel that and open Chrome.", "Set a timer for 5 minutes.",
                                               "Play some jazz.", "Open the calendar.", "He said he comes at 4 too.", "hope Tom actually reads his mail for once")),
                                 ("de", POST, ("Super, genau so.", "An wen geht die Mail?", "Spiel mal Musik.", "ob der Kaffee noch warm ist", "das wird der Tom freuen, endlich mal pünktlich", "Schatz, hast du den Schlüssel gesehen?"))):
            tongue.use(lang)
            for x in said:
                with self.subTest(said=x):
                    self.assertFalse(onejob.steers(x, goal))

    def test_hold_it_dont_send_holds_the_send(self):
        self.assertEqual(words.forbids("Hold it, don't send.")[0], {"send"})


class Stands(unittest.TestCase):
    def test_the_order_as_it_stands(self):
        """The folder, the file and the name are read out of his order by rule. They held him to the old one: "That is not the folder you named. Use Archive"."""
        for job, said, there, gone in (("copy", "Put them in Backup, not Archive.", "Backup", "Archive"), ("code", "That should be settings.py, not config.py.", "settings.py", "config.py"), ("copy", "Not c, take e.txt.", "e.txt", "c.txt"),
                                       ("mail", "Make it 4, not 3.", " 4 ", " 3 "), ("mail", "Thursday, not Friday.", "Thursday", "Friday"), ("mail", "Take budget.pdf, not the report.", "budget.pdf", "report"), ("list", "No, not Carla, Clara.", "Clara", "Carla")):
            with self.subTest(said=said):
                goal = cases.JOBS[job]["ask"]
                j = ledger.Job(goal)
                j.changed(said, goal)
                text = j.asked()[0]
                self.assertIn(there, text)
                self.assertNotIn(gone, text)
                self.assertNotIn(there.strip() + "." + there.strip()[-3:], text)

    def test_what_exchanges_nothing(self):
        for said in ("Don't send it, not today.", "And e.txt as well.", "Nice, not bad."):
            self.assertIsNone(words.swaps(cases.JOBS["copy"]["ask"], said), said)


class Saves(unittest.TestCase):
    def tearDown(self):
        tongue.use("en")

    def test_an_order_to_save_behind_other_parts(self):
        """Said in German, the list was written and never saved: "The user did not ask to save"."""
        for lang, yes, no in (("de", (LISTE, LISTE + " Lass den Letzten weg.", "Schreib Hallo hinein und dann speicher das."), ("Schreib Hallo hinein.", "Schreib Hallo hinein und speicher es nicht.", "Schreib \"speicher das\" hinein.", "Schreib, wie viel Speicher frei ist.")),
                              ("es", ("Escribe hola y guárdalo.",), ("Escribe hola y no lo guardes.",)), ("fr", ("Écris bonjour et enregistre le fichier.",), ("Écris bonjour et ne l'enregistre pas.",)),
                              ("it", ("Scrivi ciao e salvalo.",), ("Scrivi ciao e non salvarlo.",)), ("pt", ("Escreve olá e salva o ficheiro.",), ("Escreve olá e não salva.",))):
            tongue.use(lang)
            for x in yes + no:
                with self.subTest(order=x):
                    self.assertEqual(saves.requested(x), x in yes)


class Held(unittest.TestCase):
    """ "Not Carla" holds Carla, and not the names beside her."""
    def holds(self, said, step, goal=LIST, at=""):
        b = bars.Bars()
        b.new_order(1.0, goal)
        b.at_part = at or takeback.split(goal)[0]
        b.hears(said, 2.0)
        return b.holds(step, None, goal)

    def test_one_of_several(self):
        for said in ("No, not Carla, Clara.", "skip Carla", "without Carla"):
            with self.subTest(said=said):
                self.assertTrue(self.holds(said, dict(do="set", id=3, value="Carla")))
                self.assertFalse(self.holds(said, dict(do="set", id=4, value="David")))
                self.assertFalse(self.holds(said, dict(do="set", id=3, value="Clara")))

    def test_the_last_one_is_for_the_brain(self):
        for said in ("Leave out the last one.", "Forget the last one."):
            self.assertFalse(self.holds(said, dict(do="set", id=4, value="David")))

    def test_a_whole_part_is_held_as_before(self):
        goal = "Write the report into the notes and mail it to Tom"
        self.assertTrue(self.holds("without the mail", dict(do="type", text="mail to Tom"), goal, takeback.split(goal)[1]))


class Jobs(unittest.TestCase):
    """The hearing, the job and what stands on the page at the end."""
    def test_done_as_he_last_wanted(self):
        for id in ("c02", "c03", "c17", "c23", "c30", "y04"):
            with self.subTest(id=id):
                case = next(x for x in cases.ALL if x[0] == id)
                run = rig.Run(case)
                self.assertEqual(run.verdict(), [], run.row())

    def test_typed(self):
        for id in ("c22", "c31", "y03"):
            with self.subTest(id=id):
                case = next(x for x in cases.ALL if x[0] == id)
                run = rig.Run(case, "typed")
                self.assertEqual(run.verdict(), [], run.row())

    def test_words_that_nobody_took_along_are_not_lost(self):
        """He heard "I'll take that into account", and the job was just being closed."""
        on = lambda text, added="": Fake(text=text, added=added)
        for have, want in ((on(LIST), ""), (on(LIST, "Add Greta too."), "Add Greta too."), (on(LIST + " Add Greta too."), "Add Greta too."), (on(LIST + " thanks"), ""), (on(LIST + " Wait. Go on."), "")):
            with self.subTest(text=have.text[len(LIST):], added=have.added):
                self.assertEqual(app.unused(LIST, have), want)

    def test_said_at_the_last_step_of_an_answer_with_its_done(self):
        for id in ("c06", "c16"):
            with self.subTest(id=id):
                run = rig.Run(next(x for x in cases.ALL if x[0] == id), "typed", once=True, state="over")
                self.assertEqual(run.verdict(), [], run.row())

    def test_what_changes_nothing_leaves_the_job_alone(self):
        for id in ("n11", "n17"):
            with self.subTest(id=id):
                run = rig.Run(next(x for x in cases.ALL if x[0] == id))
                self.assertEqual((run.verdict(), run.minds[0], run.minds[1]), ([], "old", "old"), run.row())


if __name__ == "__main__":
    unittest.main()
