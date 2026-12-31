"""Each part of an order by itself: what he takes back before its act does not happen, the others do; and "done" is said of a part only when the thing itself, or the step that did it, shows it.

The real session with its queue, the real planner loop, the real routine that runs the parts one behind the other; made up are the page, the model and his voice. No windows, sound, account or network.
"""
from here import LAB, ROOT
import sys
import time
import unittest
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB, LAB + "/voice"]
import bars
import door
import letgo
import proofs
import takeback
import tongue

ORDER = "Press Save on the form and then put Rome into the City box and then add milk to my shopping list"


class TakesBack(unittest.TestCase):
    def setUp(self):
        tongue.use("en")

    def test_a_cut_only_where_something_new_begins(self):
        self.assertEqual(takeback.split(ORDER), ["Press Save on the form", "put Rome into the City box", "add milk to my shopping list"])
        self.assertEqual(takeback.split("set a timer for an hour and ten minutes and then add milk, eggs and bread to my list"), ["set a timer for an hour and ten minutes", "add milk, eggs and bread to my list"])
        self.assertEqual(takeback.split("Set the Region to Frankfurt and the Size to small"), ["Set the Region to Frankfurt", "set the Size to small"])
        self.assertEqual(takeback.split("Set Name to Ada and add milk to my shopping list"), ["Set Name to Ada", "add milk to my shopping list"])

    def test_a_title_ends_no_sentence(self):
        self.assertEqual(takeback.split("Email this to my landlord, Mr. Patel, and set a timer for 5 minutes"), ["Email this to my landlord, Mr. Patel", "set a timer for 5 minutes"])
        self.assertEqual(takeback.split("Open Notepad. Set a timer for 5 minutes"), ["Open Notepad", "Set a timer for 5 minutes"])

    def hit(self, said, order=ORDER, bound=""):
        back = takeback.read(said)
        return [p for p in takeback.split(order) if back and back.hits(p, bound)]

    def test_which_part_he_means(self):
        save, city, milk = takeback.split(ORDER)
        for said, part in (("Don't save it", save), ("Hold on, don't press Save", save), ("skip the save", save), ("Without the milk", milk), ("No milk", milk), ("Never mind the milk", milk),
                           ("Leave the City box alone", city), ("Wait, leave out the milk please", milk)):
            with self.subTest(said=said):
                self.assertEqual(self.hit(said), [part])
        self.assertEqual(self.hit("not that one", bound=city), [city])

    def test_what_takes_nothing_back(self):
        for said in ("No, the City is Paris", "Leave the Phone empty", "What about the milk?", 'Write "no milk"', "Add eggs too", "Stop"):
            with self.subTest(said=said):
                self.assertEqual(self.hit(said), [])
        self.assertFalse(takeback.read("Not Rome, Paris").only)

    def test_his_last_word_counts_by_the_time_he_spoke(self):
        b = bars.Bars()
        b.new_order(10.0, ORDER)
        milk = "add milk to my shopping list"
        b.hears("Without the milk", 12.0)
        self.assertTrue(b.off(milk))
        b.hears("Okay, add the milk after all", 11.0)       # written down later, said before
        self.assertTrue(b.off(milk))
        b.hears("Okay, add the milk after all", 13.0)
        self.assertFalse(b.off(milk))

    def test_a_part_that_begins_later_still_knows_it_and_a_new_order_does_not(self):
        b = bars.Bars()
        b.new_order(10.0, ORDER)
        b.forbid({"save"}, set(), "Don't save it", 10.5)
        b.new_order(10.0, "Press Save on the form", part=True)
        self.assertTrue(b.barred({"save"}))
        self.assertTrue(b.off("Press Save on the form"))
        b.new_order(11.0, "Press Save on the form")
        self.assertFalse(b.barred({"save"}))
        self.assertFalse(b.off("Press Save on the form"))

    def test_an_order_does_not_take_back_itself(self):
        b = bars.Bars()
        b.new_order(10.0, "Skip the ad")
        b.hears("Skip the ad", 10.1)
        self.assertFalse(b.off("Skip the ad"))

    def test_words_that_are_only_just_being_read_hold_as_well(self):
        b = bars.Bars()
        b.new_order(10.0, ORDER)
        window = Fake(rows={2: dict(role="Edit", label="City")})
        step = dict(do="set", id=2, value="Rome")
        self.assertFalse(b.holds(step, window, ORDER))
        b.fresh = lambda: ("Leave the City box alone",)
        self.assertTrue(b.holds(step, window, ORDER))
        self.assertFalse(b.holds(dict(do="list", act="add", list="shopping", items=["milk"]), window, ORDER))


class LeftBehind(unittest.TestCase):
    def test_a_side_question_that_takes_too_long_stops_nothing(self):
        """LibreOffice's recovery window: whoever asked it something on the side was left behind, and 50 ms later the whole order ended with "Stopped before I changed anything"."""
        watch, heard = letgo.Watch(door.left), []       # as in TerpPilot._carry_out: halted is also true for a hand that nobody waits for

        def job():
            try:
                letgo.ask(time.sleep, .3)
            except letgo.Halt:
                heard.append("let go")
        with letgo.under(watch):
            hand = door.hand(job)
            time.sleep(.05)
            hand.left = True
            time.sleep(.15)
            self.assertEqual(heard, ["let go"])
            self.assertIsNone(watch.left())
            self.assertEqual(letgo.ask(lambda: "goes on"), "goes on")


class Proofs(unittest.TestCase):
    def setUp(self):
        tongue.use("en")

    def pilot(self, goal, steps=(), timers=(), window=None, deeds=()):
        rows = [dict(at=time.time() + s, long=s, what="Timer") for s in timers]
        return Fake(guest=None, goal=goal, host=Fake(addons={}, s=Fake(timers=Fake(all=rows, ringing=[]), desktop=Fake(windows=lambda: []))), window=window, ledger=Fake(plan=None, job=None),
                    steps=list(steps), deeds=list(deeds), job_wall=time.time(), began=time.perf_counter())

    def told(self, goal, say, status="done", **more):
        p, done = self.pilot(goal, **more), dict(status=status, say=say, calls=1, steps=[])
        proofs.told(p, done)
        return done

    def test_a_timer_that_is_not_there_is_not_set_already(self):
        for status in ("done", "answer"):
            done = self.told("Press Discard All and then set a timer for 20 minutes", "The 20-minute timer was already set.", status, steps=[dict(do="click", id=1)], deeds=["pressed Discard All"])
            self.assertEqual(done["status"], "unproven")
            self.assertIn("A timer for 20 minutes is not set.", done["say"])
            self.assertNotIn("already", done["say"])
        done = self.told("Press Discard All and then set a timer for 20 minutes", "The 20-minute timer was already set.", timers=[1200], steps=[dict(do="click", id=1)], deeds=["pressed Discard All"])
        self.assertEqual(done["status"], "done")

    def test_only_the_same_deed_on_the_same_thing_shows_a_part(self):
        for good, part, step, deeds in (
                (0, "send the email", dict(do="mail", act="find", words="deposit"), ()), (0, "send the email to Ben", dict(do="mail", act="write", to="Ben", text="Hello"), ()),
                (0, "send the email to Ben", dict(do="mail", act="send", to="Anna"), ()), (1, "send the email to Ben", dict(do="mail", act="send", to="Ben"), ()),
                (0, "delete the report", dict(do="sys", act="find", words="report"), ()), (0, "press Delete", dict(do="click", id=4), ("pressed Save",)), (1, "press Save on the form", dict(do="click", id=4), ("pressed Save",)),
                (0, "switch to the Notes window", dict(do="window", window=2), ("went to another window",)), (1, "open Notepad", dict(do="open", app="Notepad"), ())):
            with self.subTest(part=part, step=step):
                self.assertEqual(proofs.stepped(self.pilot("x", [step], deeds=deeds), part), bool(good))

    def test_what_nobody_saw_is_not_called_done(self):
        done = self.told("Set a 20 minute timer and send the email", "The timer is already set.", "answer")
        self.assertNotIn("Done:", done["say"])
        self.assertIn("I could not check whether the mail went out", done["say"])

    def test_why_he_asks_is_no_part_and_a_wish_is_one(self):
        for goal in ("I'm writing about volcanoes, open some articles", "Open some articles. Need it for school", "Go ahead and open some articles", "I need to see some articles, open some articles"):
            with self.subTest(goal=goal):
                self.assertEqual(self.told(goal, "Done.", steps=[dict(do="open", name="some articles")])["status"], "done")
        done = self.told("I need a timer for the eggs. Open Notepad", "Done.", steps=[dict(do="open", name="Notepad")])
        self.assertEqual(done["status"], "unproven")

    def test_a_press_from_before_the_question_still_counts(self):
        """LibreOffice asked "Are you sure?", he said yes, and heard "I could not check whether Discard All was pressed"."""
        p = self.pilot("Press Discard All in this window and then set a timer for 20 minutes", [dict(do="timer", minutes=20)], timers=[1200])
        self.assertEqual(proofs.conclude(p, {}, ["press Discard All in this window"])[2], ["press Discard All in this window"])
        p.pressed_before = ["pressed Discard All"]
        self.assertEqual(proofs.conclude(p, {}, ["press Discard All in this window"])[2], [])
        p.pressed_before = ["pressed Recover Selected"]
        self.assertFalse(proofs.stepped(p, "press Discard All in this window"))

    def test_download_it(self):
        goal = "Bring up the contract draft and download it"
        press = [dict(do="click", id=4)]
        self.assertTrue(proofs.stepped(self.pilot(goal, press, deeds=["pressed Download contract_draft.docx"]), "download it"))
        self.assertFalse(proofs.stepped(self.pilot(goal, press, deeds=["pressed Open contract_draft.docx"]), "download it"))

    def test_a_step_for_each_part_is_not_the_part(self):
        timer = dict(do="timer", minutes=20)
        for part, step in (("send the email to Ben", dict(do="mail", act="find", **{"from": "Ben"})), ("send the email to Ben", dict(do="mail", act="write", to="Ben", text="Hello")),
                           ("send the email to Ben", dict(do="mail", act="send", to="Ana")), ("delete the report", dict(do="sys", act="find", words="report")), ("play the song", dict(do="search", text="the song"))):
            for status in ("done", "answer"):
                with self.subTest(part=part, step=step, status=status):
                    done = self.told("Set a timer for 20 minutes and " + part, "All done.", status, steps=[timer, step], timers=[1200])
                    self.assertEqual(done["status"], "unproven")
                    self.assertIn("I could not check", done["say"])
        for say, stays in (("Sent the email to Ben \u2014 should I archive it?", "Should I archive it?"), ("Sent the email to Ben; should I archive it?", "Should I archive it?"), ("I sent the email to Ben, but should I archive it?", "Should I archive it?"),
                           ("I sent the email to Ben, right?", ""), ("What should I do next with Ana now that I sent the email to Ben?", "I could not check"), ("Sent the email to Ben. Anything else?", ""), ("I sent it but did not check the inbox.", "I did not check the inbox."), ("I sent the email to Ben. Which list do you mean?", "Which list do you mean?")):
            with self.subTest(say=say):
                done = self.told("Set a timer for 20 minutes and send the email to Ben", say, "answer", steps=[timer, dict(do="mail", act="find", words="Ben")], timers=[1200])
                self.assertEqual(done["status"], "unproven")
                self.assertNotRegex(done["say"], "(?i)I sent|^Sent|Anything else")
                self.assertIn(stays, done["say"])
        for say in ("Which Ben do you mean?", "Should I send the email to Ben?", "For Ben, which address should I use?"):
            done = self.told("Set a timer for 20 minutes and send the email to Ben", say, "answer", steps=[timer], timers=[1200])
            self.assertEqual((done["status"], done["say"]), ("answer", say))
        for part, say, step in (("send the email to Ben", "Sent the email to Ben.", dict(do="mail", act="write", to="Ben", text="Hello")), ("delete report.pdf", "I deleted report.pdf.", dict(do="sys", act="file", how="find", name="report.pdf")), ("play the song", "Playing the song.", dict(do="search", text="the song"))):
            with self.subTest(say=say):
                done = self.told("Set a timer for 20 minutes and " + part, say, "answer", steps=[timer, step], timers=[1200])
                self.assertEqual(done["status"], "unproven")
                self.assertNotIn(say, done["say"])
        done = self.told("Set a timer for 20 minutes and tell me who wrote Emma", "Jane Austen wrote it.", "answer", steps=[timer], timers=[1200])
        self.assertEqual((done["status"], done["say"]), ("answer", "Jane Austen wrote it."))
        done = self.told("Set a timer for 20 minutes and send the email to Ben", "Done.", steps=[timer, dict(do="mail", act="send", to="Ben")], timers=[1200])
        self.assertEqual(done["status"], "done")

    def test_a_box_shows_its_value(self):
        window = Fake(rows={1: dict(role="Edit", label="City", value="Rome"), 2: dict(role="Edit", label="Phone", value="")})
        p = self.pilot("Put Rome into the City box and set the Phone to 555", window=window)
        self.assertEqual([so for _, so in proofs.states(p)], ["proved", "missing"])

    def test_the_words_he_hears_are_no_piece_of_his_order(self):
        said = proofs.unsaid(["set a timer for 20 minutes", "write a.txt"], ["save it", "write b.csv", "write c.csv"])
        self.assertEqual(said, "A timer for 20 minutes is not set. There is no a.txt yet. I could not check whether it is saved and b.csv and c.csv are as you want them.")

    def test_its_own_doubt_is_kept_and_its_own_praise_is_not(self):
        self.assertEqual(proofs.doubted("I filled in Rome and Ada and did not save it."), "I did not save it.")
        self.assertEqual(proofs.doubted("I could not find Ben, but Ana has an address."), "I could not find Ben, but Ana has an address.")
        say = "Both files are in the folder. I could not check how the picture looks. All done."
        self.assertEqual(proofs.honest(say, (), True), "I could not check how the picture looks.")
        self.assertEqual(proofs.honest("rates.ods was not changed. summary.md was not made.", (), True), "")


if __name__ == "__main__":
    unittest.main(verbosity=1)
