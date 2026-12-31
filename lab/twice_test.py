"""A question of ours is put once, and a window that is gone ends no job. A made-up page and a brain that says what it is told to: no window, no model.

    python lab/twice_test.py
"""
import json
import queue
import unittest
from types import SimpleNamespace as Fake
from unittest.mock import patch

import planner_scope_test as scope
import pc
import pilot
import small

FOLDER = dict(do="ask", say="Which folder is it in?")
PRESS = dict(do="click", id=2, name="Save")


class Job(unittest.TestCase):
    def setUp(self):
        scope.SearchScope.setUp(self)
        self.page.rows[2] = dict(self.page.rows[1], id=2, label="Save", focused=False, role="Button")
        self.page.rows[3] = dict(self.page.rows[2], id=3, label="Details")
        self.asked = []

    def ask(self, goal, *plans, turns=8):
        self.plan[:] = [list(p) for p in plans]
        r = self.job.run(goal, self.page, turns, self.desk, talk=self.talk)
        self.talk.extend(("user: " + goal, "assistant: " + r["say"]))
        self.asked += [r["say"]] * (r["status"] == "ask")
        return r


class Once(Job):
    def test_the_same_question_goes_back_to_the_brain_with_his_answer(self):
        self.assertEqual(self.ask("Tidy the invoices and tell me when it is done", [FOLDER], [FOLDER])["status"], "ask")
        r = self.ask("The blue one", [FOLDER], [dict(do="answer", say="It is tidy now.")])
        self.assertEqual((r["status"], r["say"]), ("answer", "It is tidy now."))
        self.assertIn("The blue one", self.brain.prompts[-1])
        self.assertIn("do not ask it again", self.brain.prompts[-1])

    def test_and_after_that_it_ends_and_says_so(self):
        self.ask("Tidy the invoices and tell me when it is done", [FOLDER], [FOLDER])
        again = dict(FOLDER, say="Which folder is it in, please?")
        r = self.ask("The blue one", *[[again]] * 6)
        self.assertEqual((r["status"], self.asked), ("fail", [FOLDER["say"]]))
        self.assertIn("The blue one", r["say"])

    def test_another_question_and_a_yes_to_go_on_may_come(self):
        go_on = dict(do="ask", say="I have looked at this 30 times and it is not finished. Should I go on?")
        self.ask("Tidy the invoices and tell me when it is done", [FOLDER], [FOLDER])
        self.assertEqual(self.ask("The blue one", [dict(do="ask", say="Who should get the list?")], [dict(do="ask", say="Who should get the list?")])["status"], "ask")
        self.ask("Sort all of these letters", *[[go_on]] * 3)
        self.assertEqual(self.ask("Yes, go on", *[[dict(go_on, say=go_on["say"].replace("30", "60"))]] * 8)["status"], "ask")

    def test_which_item_is_asked_once_and_no_card_goes_up_for_another_one(self):
        card, said = dict(does="Sends this", to="Ann Fox", body="The sheet is ready."), "The one to Ann"
        order = "Make a sheet with the first column as names, then send the second draft"
        with self.assertRaises(small.Which):
            pilot.numbered_card(order, card, "Send", [], {})
        mark = {}
        pilot.numbered_card(order, card, "Send", [], mark, said=said)
        self.assertEqual(mark, {})              # the card names Ann itself. His words are never put on it as if they stood there
        with self.assertRaisesRegex(pilot.Stop, "Choose that one first"):
            pilot.numbered_card(order, dict(card, to="Bob Reed"), "Send", [], {}, said=said)
        with self.assertRaisesRegex(pilot.Stop, "Choose that one first"):
            pilot.numbered_card(order, card, "Send", [], {}, said="The one to Ann Reed")
        with self.assertRaises(small.Which):            # a card that could not be read shows nothing: then it stays a question
            pilot.numbered_card(order, dict(card, broken=True), "Send", [], {}, said=said)


class Passed(Job):
    def test_a_question_left_behind_is_not_part_of_the_next_jobs(self):
        order = "Make a list of milk and soap in todo.md"
        question = dict(do="ask", say="There is already a todo.md. Should I replace it or save the list under another name?")
        self.assertEqual(self.ask(order, [question], [question])["status"], "ask")
        for n, old in enumerate((
            "Should I replace todo.md?",
            "What should I name the milk and soap list instead?",
            "There is already a todo.md. Do you want to overwrite it?",
            "The table is open. What about the existing todo.md?",
            "Would you like to overwrite the existing file?",
            "May I save over todo.md?",
            "Should I write the groceries to todo.md after all?",
            "There is a file called todo.md. Keep that or use the new version?",
        )):
            with self.subTest(n=n):
                start = len(self.brain.prompts)
                r = self.ask(f"Read the total of column {n + 1} in sales.csv", [dict(do="ask", say=old)], [dict(do="answer", say="The total is 21.")])
                self.assertEqual((r["status"], r["say"]), ("answer", "The total is 21."))
                self.assertNotIn("todo.md", "".join(self.brain.prompts[start:]))
        self.assertEqual(self.ask("Go back to the todo.md list", [question], [question])["status"], "ask")

    def test_a_new_question_about_a_new_file_still_reaches_him(self):
        old = dict(do="ask", say="Should I overwrite notes.txt?")
        self.ask("Save the invoice in notes.txt", [old], [old])
        new = dict(do="ask", say="Should I overwrite report.txt?")
        r = self.ask("Write the totals to report.txt", [new], [new])
        self.assertEqual((r["status"], r["say"]), ("ask", new["say"]))

    def test_missing_price(self):
        for kind in ("done", "answer"):
            with self.subTest(kind=kind):
                end = dict(do=kind, say="Done.")
                r = self.ask("Click Details and tell me what the Pro plan costs a month",
                             [dict(do="click", id=3, name="Details")], *[[end]] * 6)
                self.assertNotIn(r["status"], ("done", "answer"))
                self.assertIn("couldn't find the price", r["say"].casefold())
                self.assertFalse(r["say"].startswith("Done."))

    def test_a_price_in_the_answer_is_not_lost(self):
        for price in ("57 dollars", "USD 57.00", "EUR 48.00", "free"):
            with self.subTest(price=price):
                end = dict(do="answer", say=f"The plan is {price} a month.")
                r = self.ask("Read the plans page and tell me what the Pro plan costs a month", *[[end]] * 5)
                self.assertEqual((r["status"], r["say"]), ("answer", end["say"]))


class Gone(Job):
    """"I cannot see this window" in the middle of a step, or while the window is read."""

    def test_a_step_that_meets_it_does_not_end_the_job(self):
        went = []
        def click(row):
            went.append(row["label"])
            if len(went) == 1:
                raise pc.Trouble("I cannot see this window")
        self.page.click = click
        r = self.ask("Look whether all is filled in here, and then save it", [PRESS], [dict(do="click", id=3, name="Details")], [dict(do="done", say="It is saved.")], [dict(do="done", say="It is saved.")])
        self.assertEqual(went, ["Save", "Details"], r)
        self.assertNotIn("error", r["status"])
        self.assertIn("I cannot see this window", "".join(self.brain.prompts))

    def test_the_look_after_a_step_may_meet_it_too(self):
        reads, was = [], self.page.read
        def read():
            reads.append(1)
            if len(reads) == 2:
                raise pc.Trouble("I cannot see this window")
            return was()
        self.page.read = read
        r = self.ask("Tell me what it says here", [dict(do="look")], [dict(do="look")], [dict(do="answer", say="It says Search.")], [dict(do="answer", say="It says Search.")])
        self.assertEqual((r["status"], r["say"]), ("answer", "It says Search."))
        self.assertGreater(len(reads), 2)

    def test_its_program_shows_a_new_one_of_it(self):
        there = {9}
        old = Fake(at=dict(window_id=7), title="Budget.ods - LibreOffice Calc", app="soffice.bin")
        new = Fake(at=dict(window_id=9))
        rows = [dict(window_id=8, app_name="soffice.bin", title="Letter.odt - LibreOffice Writer", minimized=False), dict(window_id=9, app_name="soffice.bin", title="Budget.ods - LibreOffice Calc", minimized=False),
                dict(window_id=10, app_name="notepad.exe", title="Budget.ods - Notepad", minimized=False)]
        desk = Fake(windows=lambda: rows, known=lambda h: new if h in there else None)
        self.job.window = old
        with patch.object(pilot.native, "u", Fake(IsWindow=lambda h: False)):
            self.assertIn("Budget.ods", self.job.found_again(desk))
        self.assertIs(self.job.window, new)

    def test_one_of_another_name_is_not_taken_for_it(self):
        self.job.window = old = Fake(at=dict(window_id=7), title="Budget.ods - LibreOffice Calc", app="soffice.bin")
        desk = Fake(windows=lambda: [dict(window_id=8, app_name="soffice.bin", title="Letter.odt", minimized=False)], known=lambda h: None)
        with patch.object(pilot.native, "u", Fake(IsWindow=lambda h: False)):
            self.assertEqual(self.job.found_again(desk), "")
        self.assertIs(self.job.window, old)

    def test_a_neighbour_or_another_process_is_not_the_missing_window(self):
        self.job.window = old = Fake(at=dict(window_id=7, pid=3), title="Budget.ods - LibreOffice Calc", app="soffice.bin")
        rows = [dict(window_id=8, pid=3, app_name=old.app, title="Letter.ods - LibreOffice Calc", minimized=False),
                dict(window_id=9, pid=5, app_name=old.app, title=old.title, minimized=False)]
        desk = Fake(windows=lambda: rows, known=lambda h: Fake(at=dict(window_id=h)))
        with patch.object(pilot.native, "u", Fake(IsWindow=lambda h: False)):
            self.assertEqual(self.job.found_again(desk), "")
        self.assertIs(self.job.window, old)

    def test_a_no_stays_a_no(self):
        def click(row): raise pc.Declined("he said no")
        self.page.click = click
        self.assertEqual(self.ask("Press Save", [PRESS], [PRESS])["status"], "declined")

    def test_a_picture_that_grew_old_on_the_way_is_left_out_and_blames_no_brain(self):
        """He typed a change while the question was being made, and the window under it was another one by then: "My brain stopped working on that", with a brain that was well."""
        got = []
        brain = Fake(sees=True, cut=0, reads_ahead=False, drop=lambda: True,
                     ask=lambda prompt, feed, **more: got.append((prompt, more)) or feed(json.dumps(PRESS) + "\n") or dict(first=0))
        self.job.brain, self.job.window = brain, self.page
        self.job.sheet, self.job.pictured = (brain, 0, Fake(drawn=lambda marks: "png"), 0, ("frame",)), None
        for turned, picture in ((lambda *a, **k: None, dict(picture="png")), (None, {})):
            with patch.object(self.job, "check_canvas", turned) if turned else patch.object(self.page, "unmarked", None, create=True):
                self.job.pictured = None
                self.job.think("Goal: save it", lines := queue.Queue())
            kinds = [lines.get_nowait()[0] for _ in range(lines.qsize())]
            self.assertNotIn("error", kinds)
            self.assertIn("step", kinds)
            self.assertEqual(got[-1][1], picture)
            self.assertEqual("no picture with it" in got[-1][0], not picture)
        with self.assertRaisesRegex(pilot.Stop, "current picture"):        # and nothing is pointed at before a new one went out
            self.job.check_canvas(self.page, self.job.sheet, sent=True)

    def test_an_obstacle_of_ours_is_not_the_brains(self):
        def broken(prompt, feed=None, **more):
            raise pc.Trouble("I cannot see this window")
        with patch.object(self.brain, "ask", broken):
            r = self.ask("Look whether all is filled in here, and then save it")
        self.assertNotIn("brain", r["say"])
        self.assertIn("window", r["say"])


if __name__ == "__main__":
    unittest.main()
