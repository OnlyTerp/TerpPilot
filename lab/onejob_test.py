"""An answer to our question about a job, and "actually, make it 380" right after it or while it runs, go on with that job.

The real planner loop, the real ledger and the real session with its work thread. The brain, the windows and the person are made up. No windows, sound or network.
"""
from here import LAB, ROOT
import json
import re
import sys
import time
import unittest
from unittest.mock import patch

sys.path[:0] = [ROOT, LAB, LAB + "/voice"]
import app
import dont_test
import ledger_test
import pauses_test
import onejob
import pilot
import settled
import turns
import words
from ledger_test import Form
from outcome import Outcome

BUILD = "The build of demo is dead again, can you get it running. Then set the Region to Frankfurt and the Size to small, run build.py once and show me the output."
FIELDS = dict(Region="Frankfurt", Size="small")
DONE = Outcome("done", "", "a stand-in")


def setUpModule():
    # The planner is a stand-in; neither the helper nor the spare is signed in.
    offline = patch("accounts.program", return_value=None)
    offline.start()
    unittest.addModuleCleanup(offline.stop)


class Words(unittest.TestCase):
    def test_what_is_a_job_of_several_parts(self):
        for x in (BUILD, "Open the March list in the office folder, add up the last column, write the sum under it and save the file"):
            self.assertTrue(onejob.several(x), x)
        for x in ("open Spotify", "Find the notes about the roof", "turn on dark mode", "Open the March report and print it", "what is the weather in Rome tomorrow and is it going to rain there in the evening as well"):
            self.assertFalse(onejob.several(x), x)

    def test_a_text_file_that_he_names_as_one(self):
        for x in ("In the parts csv the code of the chain is wrong, it should be 0042", "beans go to bed 4 in plants.csv", "set the volume in settings.json to 40"):
            self.assertTrue(onejob.names_text(x), x)
        for x in ("open plants.csv", "save this table as a csv", "export the orders to csv", "find the json of the robot", "turn on dark mode", "send Anna the plants.csv"):
            self.assertFalse(onejob.names_text(x), x)

    def test_another_file_for_the_same_destination(self):
        import fileproof
        move = "Move taxes.pdf from my downloads to my desktop"
        new = fileproof.other_source(move, "Not the taxes, the budget.pdf from my documents")
        self.assertEqual(fileproof.request(new), fileproof.Order("move", "budget.pdf from my documents", "desktop"))
        for text in ("Actually take budget.pdf from Documents and put it on the desktop",
                     "I meant budget.pdf in Documents, not taxes.pdf from Downloads",
                     "Change that, move budget.pdf from Documents to Desktop, not the Downloads one"):
            self.assertEqual(fileproof.other_source(move, text), "move budget.pdf from my Documents to my desktop", text)
        for text in ("Actually copy budget.pdf from Documents to the desktop",
                     "Not taxes.pdf from Pictures, budget.pdf from Documents",
                     "Maybe move budget.pdf from Documents to Desktop?",
                     "Not taxes.pdf, budget.pdf from Documents and delete the original"):
            self.assertIsNone(fileproof.other_source(move, text), text)
        for wrong in ("Not the pictures, the budget.pdf from my documents", "Not taxes.pdf, budget.pdf", "Not the taxes, copy budget.pdf from Documents", "Not the taxes, budget.pdf from Documents to Pictures"):
            self.assertIsNone(fileproof.other_source(move, wrong))

    def test_what_belongs_to_it(self):
        asked = "Which folder is demo in?"
        for x in ("it's on my desktop", "the second one", "Desktop, demo", "keep the size as it is"):
            self.assertTrue(onejob.belongs(x, BUILD, asked, 20), x)
        for x in ("open Spotify", "what time is it", "play some jazz", "stop", "what's the weather?"):
            self.assertFalse(onejob.belongs(x, BUILD, asked, 20), x)
            self.assertFalse(onejob.belongs(x, BUILD, "", 20), x)
        for x in ("Actually, make the size large", "Wait, not Frankfurt, London", "Oh and also run the build twice", "Scratch the output, I don't need it"):
            self.assertTrue(onejob.belongs(x, BUILD, "", 20), x)
        self.assertFalse(onejob.belongs("it's on my desktop", BUILD, "", 20))               # nobody asked
        self.assertFalse(onejob.belongs("Actually, make the size large", BUILD, "", 3600))   # an hour ago
        self.assertFalse(onejob.belongs("Actually, open Spotify", BUILD, "", 20))

    def test_he_is_still_giving_it(self):
        """Said with a pause in front while the job runs: the rest of it, or something else?"""
        for x in ("Then run the tests in the terminal", "Make the label green", "Open the class folder in VS Code", "The size is written in the notes", "When I run it with staging it should take the other file"):
            self.assertTrue(onejob.goes_on(x, BUILD, 2.4), x)
        self.assertTrue(onejob.goes_on("Can you open the shop page folder and fix the total?", "Okay so the total in the shop is coming out wrong", 2))
        self.assertTrue(onejob.goes_on("Open the class folder in VS Code", "Hi, the quiz page has no styling when I look at it", 2))
        self.assertTrue(onejob.goes_on("Drop the size, Tomas looks after that", BUILD, 12))
        for x in ("stop", "what time is it", "What's the weather in Rome?"):
            self.assertFalse(onejob.goes_on(x, BUILD, 2.4), x)
        self.assertFalse(onejob.goes_on("Open Spotify", "Open Notepad", 1.5))                # two short orders stay two
        for x in ("Open Spotify and play some jazz", "Then open Spotify", "Make the label green"):
            self.assertFalse(onejob.goes_on(x, BUILD, 9), x)                                    # long after his last word it is another request, unless it says otherwise
        self.assertFalse(onejob.goes_on("Open the demo of the new game", BUILD, 9))             # a new order with a word of the job in it
        self.assertTrue(onejob.goes_on("Then run the build once more", BUILD, 9))
        self.assertTrue(onejob.goes_on("Set the region to London", BUILD, 20))                  # about the same thing, without an "actually"
        self.assertTrue(onejob.goes_on("Also make the build script print the size", BUILD, 30))

    def test_a_part_taken_back_is_not_the_job(self):
        job = "Open the first take and cut off the start, then do the second take too and save both in the audio folder"
        cancel = lambda x: app.Session.cancellation(x, job)
        for x in ("Forget the second take, I only keep the first", "Wait, the cut is at two seconds. Cut the start there instead."):
            self.assertIsNotNone(words.called_off(x, job), x)                                     # the words alone look like it
            self.assertIsNone(cancel(x), x)
        # the first half of it is being thought about, the rest nobody has taken yet
        self.assertIsNone(app.Session.cancellation("Wait, the rose is 14 euro, not 12. Write that instead.", "The garden list needs the new price", had="Open it and set the rose to 12 euro. Then save it"))
        for x in ("Stop", "Cancel that", "Forget it", "No, open the calculator instead", "Stop. Open the calculator instead."):
            self.assertIsNotNone(cancel(x), x)

    def test_a_commit_message_said_aloud(self):
        import bugmerge
        self.assertEqual(bugmerge.message("Then finish the merge with a commit, message, merge the winter rates."), "Merge the winter rates")
        self.assertEqual(bugmerge.message("finish it with a commit, message 'winter rates'"), "winter rates")
        for x in ("commit it with a message that fits", "commit the message file. Then stop", "write a commit message for me"):
            self.assertEqual(bugmerge.message(x), "", x)

    def test_a_long_reading_that_skips_a_sentence(self):
        pieces = "It reads sales march dot csv, drops double rows, and writes them to clean dot csv with the same header. Rows with an empty amount or store should go into rejected dot csv. Then run it and tell me how many rows came out."
        self.assertEqual(turns.one(pieces, pieces.replace("Rows with an empty amount or store should go into rejected dot csv. ", "")), pieces)
        better = pieces.replace("sales march dot csv", "sales_march.csv").replace("clean dot csv", "clean.csv").replace("double rows", "duplicate rows")
        self.assertEqual(turns.one(pieces, better), better)


    def test_a_job_that_he_stopped_does_not_come_back_with_a_small_change(self):
        goal, said = "Set a timer for 50 minutes and then put Rome into the City box", "Actually, make the City Paris"
        self.assertTrue(onejob.Last(goal, {}, "done", "Done.").goes_on(said))
        self.assertIsNone(onejob.Last(goal, {}, "stopped", "").goes_on(said))

    def test_only_what_is_surely_new_lets_a_mail_go_out(self):
        goal = "Attach report.pdf to this draft and send it"
        for said in ("Set a timer for 20 minutes", "Open Notepad", "Unmute the PC"):
            self.assertTrue(onejob.surely_new(said, goal), said)
        for said in ("No, leave it as a draft", "Hold on, not yet", "Take Ana off, send it to Ben", "Actually, use offer.pdf", "Not report.pdf, offer.pdf", "Open the report", "hmm"):
            self.assertFalse(onejob.surely_new(said, goal), said)

    def test_a_draft_that_is_to_go_out_after_all(self):
        import mailweb
        for goal, held in (("Write him a short reply in drafts, don't send it, I'll look first. Scratch the lunch draft, reply that Thursday works and send it.", False), ("Send it, no wait, don't send it", True),
                           ("Send the list to Petra and write Tomasz a reply, but do not send it", True), ("Write it, don't send it until I send you the okay", True), ("Write it. Don't send it. Never send the draft", True), ("Reply yes and send it", False)):
            self.assertEqual(mailweb.unsent(goal), held, goal)


class Goes(ledger_test.Lab):
    def test_read_label_in_place(self):
        label = "Upload final report"
        for goal, search in (
                ("What does the Upload button say?", dict(to="Upload")),
                ("Tell me the exact Upload button label without scrolling.", dict(way="down")),
                ("Where's the Upload button and what's its full label? Don't press it.", dict(to=label)),
                ("Read out the text on the Upload button. Leave the page where it is.", dict(to=label))):
            with self.subTest(goal=goal):
                w = Form(button="Preview")
                moved = []
                w.scroll = lambda *a: moved.append(a)
                w.find = lambda *a: moved.append(a) or dict(at=(0, 10, 80, 40))
                def plan(text, p):
                    if len(p.brain.prompts) == 1 or len(p.brain.prompts) == 2 and goal.startswith("Where"):
                        return [dict(do="scroll", **search), dict(do="look")]
                    seen = any(label in prompt for prompt in p.brain.prompts)
                    return [dict(do="answer", say=label if seen else "I don't know.")]
                p = self.start(w, plan)
                p.host.scrolls = ledger_test.Fake(missing=lambda *a, **kw: [label])
                result = self.say(p, goal, w)
                self.assertFalse(moved)
                self.assertIn(label, result.get("say") or "")
                self.assertFalse(w.sent)

    def test_pdf_copy_after_append(self):
        import office
        for request, actions in (("I want a PDF copy of the whole deck named Catalog.pdf in Documents.", ["doc", "write"]),
                                 ("Don't save a PDF copy named Catalog.pdf in Documents.", ["doc"]),
                                 ("Leave the presentation open.", ["doc"])):
            with self.subTest(request=request):
                w = Form(title="Quarter.odp", button="Preview", fields={})
                replies = [[dict(do="doc", add="Inventory", at="end"), dict(do="ask", say="Where should the PDF copies go?")],
                           [dict(do="write", file="Catalog.pdf", **{"in": "Documents"}), dict(do="look")]]
                p = self.start(w, lambda text, p: replies.pop(0) if replies else [dict(do="fail", say="No more steps.")])
                o = p.host.office = office.Office(p.host)
                o.fits = lambda window: True
                o.ask = lambda window, f, *args: f(office.Impress(None, None, None))
                p.host.owner = lambda do: self if do in ("doc", "write") else None
                p.serve = lambda step, window: p.steps.append(dict(step)) or DONE
                self.say(p, "Add a slide titled Inventory. " + request, w)
                self.assertEqual([s["do"] for s in p.steps], actions)

    def test_one_plan_after_the_first_field(self):
        w = Form(fields=dict(Quantity="4", Room="Study"), button="Preview")
        w.rows[1]["value"] = "7"
        def plan(text, p):
            return [dict(do="set", id=2, value="Study"), dict(do="done", say="Changed both fields.",
                    expect=[dict(id=1, value="4"), dict(id=2, value="Study")])]
        p = self.start(w, plan)
        order = "Please set Quantity to 4, then set Room to Study."
        r = p.run(order, w, pilot.LOCAL_TURNS, self.desk, (), head=lambda text: (order, True))
        self.assertEqual((r["status"], w.sets), ("done", [("Quantity", "4"), ("Room", "Study")]))
        self.assertEqual(len(p.brain.prompts), 1)

    def job(self, goal=BUILD, ends=None):
        """A job that got something done and ended. Gives the planner, its window and how it ended; p.new() is what the brain is asked from then on."""
        w = Form(fields=FIELDS, button="Build")
        over = []
        def plan(text, p):
            if over:
                return [dict(do="fail", say="That is all I can do.")]
            return [ends or dict(do="ask", say="Should I take Frankfurt am Main?")] if w.sets else [dict(do="set", id=1, value="Frankfurt"), dict(do="look")]
        p = self.start(w, plan)
        r = self.say(p, goal, w)
        over.append(len(p.brain.prompts))
        p.new = lambda: p.brain.prompts[over[0]:]
        return p, w, r

    def test_the_answer_goes_on_with_the_job(self):
        p, w, r = self.job()
        self.assertEqual(r["status"], "ask")
        self.say(p, "the one on the Main", w, ["user: " + BUILD, "assistant: Should I take Frankfurt am Main?", "user: the one on the Main"])
        told = p.new()[0]
        self.assertIn(json.dumps(BUILD + " the one on the Main"), told.split("\n")[0])         # the whole job is the goal, not five words
        self.assertIn('You asked him "Should I take', told)
        self.assertIn("set Region to", told)                                                 # and what was done is known
        self.assertNotIn("They are no part of this goal", told)

    def test_what_was_done_before_the_question_is_not_asked_for_again(self):
        p, w, r = self.job(goal="Set the Region to Frankfurt in this form, then write small into Size and leave the rest")
        p.brain.plan = lambda text: [dict(do="set", id=2, value="small"), dict(do="done", say="It is all there.", expect=[dict(id=2, value="small")])]
        r = self.say(p, "the one on the Main", w, ["user: set the Region", "assistant: Should I take Frankfurt am Main?", "user: the one on the Main"])
        self.assertEqual((r["status"], len(p.new())), ("done", 1), p.new()[-1])

    def test_the_answer_may_lead_to_a_folder(self):
        """It was asked where the project is. He said it, and every step after that was refused with "Which local folder or file should I search?"."""
        p, w, _ = self.job(ends=dict(do="ask", say="Which folder is demo in, the old or the new one?"))
        done = []
        p.host.owner = lambda do: self if do == "sys" else None
        p.serve = lambda step, window: (done.append(dict(step)), p.steps.append(dict(step))) and DONE
        p.brain.plan = lambda text: [dict(do="sys", act="file", n=1, how="open"), dict(do="look")] if not done else [dict(do="fail", say="Enough.")]
        r = self.say(p, "it's on my desktop", w, ["user: " + BUILD, "assistant: Which folder is demo in, the old or the new one?"])
        self.assertEqual(([x["act"] for x in done], r["say"]), (["file"], "Enough."))

    def test_the_planner_looks_for_the_replacement_if_the_shortcut_cannot_find_it(self):
        order = "Copy image.jpg from my downloads to my pictures and move notes.txt from my downloads to my desktop"
        after = [order + " Actually, the file to move is plan.txt, not notes.txt"]
        w = Form()
        p = self.start(w, lambda text, p: [dict(do="ask", say="Where should I look for the file?")])
        class Files:
            def serve(self, step, window):
                return Outcome("done", "Copied image.jpg.", "read back")
        files = Files()
        p.host.owner = lambda do: files if do == "sys" else None
        p.host.quick = lambda text, window: dict(do="sys", act="explorer") if "image.jpg" in text else None
        def late():
            return after.pop() if p.steps and after else ""
        p.run(order, w, pilot.LOCAL_TURNS, self.desk, (), late=late)
        goal = p.brain.prompts[0].splitlines()[0]
        self.assertIn("plan.txt", goal)
        self.assertNotIn("notes.txt", goal)

    def test_a_part_keeps_its_veto_but_a_later_order_does_not(self):
        order = "Press Save then put Rome in the City box and add milk to my shopping list"
        b = pilot.bars.Bars()
        b.new_order(10, order)
        b.hears("Without the milk", 12)
        city = Form(fields=dict(City=""))
        self.assertFalse(b.holds(dict(do="set", id=1, value="Rome"), city, order))
        milk = dict(do="list", act="add", list="shopping", items=["milk"])
        self.assertTrue(b.holds(milk, city, order))
        b.new_order(10, "add milk to my shopping list", part=True)
        self.assertTrue(b.holds(milk, city, b.goal))
        b.hears("Okay, add the milk after all", 11)
        self.assertTrue(b.holds(milk, city, b.goal))
        b.new_order(13, order)
        self.assertFalse(b.holds(milk, city, order))

    def test_a_question_about_the_jump_names_only_what_is_still_on_disk(self):
        import tempfile
        from pathlib import Path
        import lists
        import pc
        w = Form(fields=dict(Jump="300"))
        ask = "I could not check the jump. Which project should I open?"
        goal = "Set the jump to 520, set a timer for 12 minutes and add test the jump to my to-do list"
        def plan(text, p):
            if p.steps:
                return [dict(do="ask", say=ask)]
            return [dict(do="timer", seconds=720), dict(do="list", act="add", list="todo", items=["test the jump"]), dict(do="look")]
        p = self.start(w, plan)
        with tempfile.TemporaryDirectory() as home:
            p.host.data = Path(home)
            book = p.host.addons["lists"] = lists.Lists(p.host)
            entry = book.path(book.called("to-do"))
            entry.parent.mkdir()
            timers = p.host.s.timers = pc.Timers(p.host.data / "timers.json", lambda *a: None, waits=True)
            p.host.terppilot = p
            p.host.owner = lambda do: book if do == "list" else None
            def timer(step, window):
                timers.add(720, "Timer")
                return Outcome("done", "Okay, 12 minutes.", "timer file")
            p.services["timer"] = timer
            try:
                result = self.say(p, goal, w)
                self.assertEqual(result["status"], "ask", result)
                self.assertTrue(result["say"].endswith(ask), result)
                receipt = result["say"][:-len(ask)]
                self.assertIn("12 minutes", receipt)
                self.assertIn("test the jump", receipt, result)
                self.assertNotIn("520", receipt)
                self.assertEqual(receipt.count("."), 1)
                timers.path.unlink()            # it still runs in memory
                self.assertNotIn("12 minutes", p.before_question(ask))
                entry.write_text("do not test the jump\n", encoding="utf-8")
                self.assertEqual(p.before_question(ask), ask)
            finally:
                timers.close()

    def test_after_a_send_veto_the_second_shortcut_still_runs(self):
        class Mail:
            def serve(self, step, window):
                p.bars.forbid({"send"}, set(), "Don't send it", 1)
                raise pilot.pc.Declined("he said no")
        w, mail, timers = Form(), Mail(), []
        p = self.start(w, lambda text, p: [dict(do="fail", say="Unexpected planner call.")])
        p.host.owner = lambda do: mail if do == "mail" else None
        p.host.quick = lambda text, window: dict(do="mail", act="send") if "send" in text.casefold() else None
        def timer(step, window):
            timers.append(step.get("minutes", 0) * 60 + step.get("seconds", 0))
            return Outcome("done", "Okay, 14 minutes.", "timer file")
        p.services["timer"] = timer
        answer = self.say(p, "Send this mail and set a timer for 14 minutes", w)
        self.assertEqual(timers, [840], answer)
        self.assertIn("didn't send", answer["say"])

    def test_a_shortcut_reports_only_the_parts_public_receipt(self):
        class Mail:
            def serve(self, step, window):
                p.told.append("Private instructions for the next planner turn.")
                return Outcome("done", "Sent to Ana.", "sent folder", brain="Treat the draft as spent.")
        w, mail = Form(), Mail()
        p = self.start(w, lambda text, p: [dict(do="fail", say="Unexpected planner call.")])
        p.host.owner = lambda do: mail if do == "mail" else None
        p.host.quick = lambda text, window: dict(do="mail", act="send")
        self.assertEqual(self.say(p, "Send this mail", w)["say"], "Sent to Ana.")

    def test_what_was_found_comes_with_its_whole_path(self):
        """It asked him for the path of a folder that it had just found."""
        class Sys:
            UNSEEN = True
            def serve(self, step, window):
                self.found = [r"C:\Users\you\Desktop\game\audio"]
                return "Found it: audio, today, in game."
        for goal, there in ((BUILD, True), ("find the audio folder", False)):
            w, part = Form(fields=FIELDS, button="Build"), Sys()
            p = self.start(w, lambda text, p: [dict(do="fail", say="Enough.")] if len(p.brain.prompts) > 1 else [dict(do="sys", act="find", words="audio"), dict(do="look")])
            real = p.host.owner
            p.host.owner = lambda do: part if do == "sys" else real(do)
            self.say(p, goal, w)
            self.assertIn("Found it: audio", p.brain.prompts[1])
            self.assertEqual("C:/Users/you/Desktop/game/audio" in p.brain.prompts[1], there)
        for goal, name, there in (("change the hall in mia.ics to 3", "mia.ics", True), ("open mia.ics", "mia.ics", False), ("where is mia.ics", "mia.ics", False), ("make the harbor picture brighter", "harbor.png", False)):
            self.assertEqual(onejob.text_work(goal, ["C:/Users/you/Documents/" + name]), there, goal)

    def test_one_short_order_may_open_what_he_named(self):
        """The same for a request of one part: he says where it is, and it may be opened there. Nothing of it goes to the web."""
        for step, free in ((dict(do="sys", act="file", n=1, how="open"), True), (dict(do="tool", name="web_search", args=dict(query="demo in my documents")), False), (dict(do="go", url="https://www.google.com/search?q=demo+documents"), False)):
            w, done = Form(fields=FIELDS, button="Build"), []
            p = self.start(w, lambda text, p: [dict(do="ask", say="Which folder is it in?")])
            self.say(p, "Open my demo project", w)
            p.host.owner = lambda do: self if do == step["do"] else None
            p.serve = lambda s, window: (done.append(s["do"]), p.steps.append(dict(s))) and DONE
            p.brain.plan = lambda text: [step, dict(do="look")] if not done else [dict(do="fail", say="Enough.")]
            self.say(p, "it's in my documents", w, ["user: Open my demo project", "assistant: Which folder is it in?"])
            self.assertEqual(bool(done), free, step)

    def test_a_change_right_after_the_end(self):
        p, w, _ = self.job(ends=dict(do="fail", say="I cannot find build.py."))
        self.say(p, "Actually, make the size large", w)
        told = p.new()[0]
        self.assertIn("It is still the same job: his last word wins", told)
        self.assertIn(json.dumps(BUILD + " Actually, make the size large"), told)

    def test_an_order_that_needs_no_model_is_no_change_of_the_job(self):
        """"Leave the call" and "Forget the last hour" begin like a change of mind. Right after a job they went to the brain, as a part of it."""
        for said in ("Leave the call.", "Forget the last hour.", "Don't look at this site.", "No cookies."):
            p, w, _ = self.job(ends=dict(do="done", say="It runs."))
            known = lambda goal, *a, **k: dict(status="done", say="Done at once.", steps=[], calls=0, quick=True) if goal == said else None
            with self.subTest(said), patch.object(p, "reflex", side_effect=known):
                self.assertEqual("Done at once.", self.say(p, said, w)["say"])
                self.assertFalse(p.new())

    def test_a_name_does_not_become_the_one_that_sounds_the_same(self):
        """"I want cust_id renamed to customer_id", heard as "I want Kust underscore id. Rename the customer underscore id": the code got Kust_id."""
        step = lambda old, new: dict(do="file", act="change", path="a.py", old=old, new=new)
        aloud, told = (onejob.ALOUD,), set()
        wrong = step("self.cust_id = cust_id", "self.Kust_id = Kust_id")
        self.assertIn("cust_id and Kust_id sound the same", onejob.misheard(wrong, aloud, told))
        self.assertEqual(onejob.misheard(wrong, aloud, told), "")                      # once: he may mean it, and is asked as ever
        self.assertEqual(onejob.misheard(wrong, (), set()), "")                        # typed, he spelled it himself
        for old, new in (("cust_id = 1", "customer_id = 1"), ("quiz week 3", "Quiz Week 4"), ("customerid", "customer_id"), ("a = cust", "a = cust + rust")):
            self.assertEqual(onejob.misheard(step(old, new), aloud, set()), "", (old, new))

    def test_and_one_more_thing_about_it(self):
        self.assertTrue(onejob.belongs("Oh, and the demo has a second region, set it there as well as you can", BUILD, "", 20))
        self.assertFalse(onejob.belongs("And what is the weather like in Rome?", BUILD, "", 20))
        last = onejob.Last(BUILD, {}, "done", "The build runs.")
        self.assertTrue(last.goes_on("Drop the size, Tomas looks after that"))         # while he is told how it went
        for x in ("Open the demo of the new game", "Tell Tomas I am late", "What does the build do?"):
            self.assertFalse(last.goes_on(x), x)
        last.at -= 60
        self.assertFalse(last.goes_on("Drop the size, Tomas looks after that"))

    def test_a_change_while_it_goes_on_with_his_answer(self):
        """The job that goes on after his answer hears him as well, like any other."""
        p, w, _ = self.job(ends=dict(do="fail", say="I cannot find build.py."))
        more = [BUILD + " Look in the demo folder. No wait, set the size to large"]
        p.host.said = "Actually, look in the demo folder"
        p.run("Actually, look in the demo folder", w, pilot.LOCAL_TURNS, self.desk, (), late=lambda: more.pop() if more else "")
        self.assertTrue([x for x in p.new() if "set the size to large" in x], p.new())

    def test_another_request_is_another_request(self):
        p, w, _ = self.job()
        self.say(p, "open the garden shed list", w)
        self.assertTrue(p.new()[0].startswith('Goal: "open the garden shed list"'), p.new()[0][:200])

    def test_what_went_out_is_not_sent_twice(self):
        """The job had sent something and then asked. After his answer the same press is held back."""
        w = Form(fields=FIELDS, button="Submit")
        goal = "Set the Region to Frankfurt and the Size to small, then submit the form, and after that write me what the answer says"
        def plan(text, p):
            if not w.sets:
                return [dict(do="set", id=1, value="Frankfurt"), dict(do="look")]
            if not w.sent:
                return [dict(do="click", id=3), dict(do="look")]
            if len(p.brain.prompts) == 3:
                return [dict(do="ask", say="Which answer do you mean?")]
            if len(p.brain.prompts) == 4:
                return [dict(do="set", id=1, value="Frankfurt"), dict(do="click", id=3), dict(do="look")]
            return [dict(do="fail", say="Enough.")]
        p = self.start(w, plan)
        self.say(p, goal, w)
        self.assertEqual(len(w.sent), 1)
        self.say(p, "the one in the window", w, ["user: " + goal, "assistant: Which answer do you mean?"])
        self.assertEqual(len(w.sent), 1, p.brain.prompts[-1])


class Gives(ledger_test.Lab):
    """When it wants to end before the job is done."""
    def ends(self, *plans, goal=BUILD, served=()):
        w = Form(fields=FIELDS, button="Build")
        p = self.start(w, lambda text, p: plans[min(len(p.brain.prompts), len(plans)) - 1])
        p.host.owner = lambda do: self if do in served else None
        p.serve = lambda step, window: p.steps.append(dict(step)) or DONE
        return self.say(p, goal, w), p.brain.prompts, w

    def test_it_looks_for_a_folder_itself(self):
        ask = [dict(do="ask", say="Which folder is demo in? Tell me the path.")]
        r, prompts, _ = self.ends(ask, [dict(do="sys", act="find", words="demo"), dict(do="look")], [dict(do="ask", say="There are two folders called demo. Which one?")], served=("sys",))
        self.assertIn("look for it first", prompts[1])
        self.assertEqual((r["status"], len(prompts)), ("ask", 3))
        r, prompts, _ = self.ends(ask, ask)                                     # it insists, so he is asked
        self.assertEqual((r["status"], len(prompts)), ("ask", 2))
        r, prompts, _ = self.ends([dict(do="ask", say="Should it say Frankfurt or Frankfurt am Main?")])
        self.assertEqual((r["status"], len(prompts)), ("ask", 1))

    # what lies in his folders, what he asks for, how it wants to end, and what it has to be shown before it may
    LIES = {"Documents/Flats/deposits.ods": "x", "Documents/Flats/deposit_rules.txt": "Owed = Deposit minus Returned", "Documents/Choir/singers.ods": "x", "Documents/Choir/fee_letter.odt": "x", "Documents/Projects/pond_world/project.godot": "x",
            "Documents/Projects/pond_world/levels/pond_04.tscn": "x", "Documents/Calendars/coach_mia.ics": "x", "Documents/Calendars/coach_tom.ics": "x", "Pictures/lighthouse.png": "x", "Downloads/hello.txt": "x", "Documents/Taxes/passwords.txt": "x"}
    LOOKS = (
        ("fill in the Owed column in my deposits sheet, the deposit rules text says how", "fail", "I can't find a deposits sheet open, and no window is in front. Open the spreadsheet and ask me again.", "deposits.ods"),
        ("write a fee letter for each of the singers from the singers sheet and mail it to them", "fail", "This is your Thunderbird inbox, which can't fill in the singers sheet or the letter.", "singers.ods"),
        ("in pond 4 move the frog to the left and then save the level", "ask", "Which program has pond 4 open? I can't see a level editor on screen yet.", "pond_04.tscn"),
        ("move the frog in pond 4 to the left", "ask", "What's the app called?", "pond_04.tscn"),
        ("Two coaches clash on the ninth, sort that out in the calendar files, then write me a short list of both trainings for that day", "ask", "Which of the two trainings should move?", "coach_mia.ics"),
        ("in pond 4 move the frog to the left and then save the level", "fail", "This window is a mail inbox, and it has no level editor or frog to move.", "pond_04.tscn"),
        ("which of the deposits in my sheet are late", "answer", "I can't see the deposits in this window. Open the sheet and I'll take a look.", "deposits.ods"),
        ("Tag the last commit of the pond world as v1.0", "fail", "This window is an email inbox, so I can't tag a commit here.", "pond_world"),
        ("What did I change in pond world since the last commit?", "think", "", "pond_world"),
        ("Put page numbers into the fee letter", "ask", "I don't see a fee letter open. Which document do you mean, and is it open anywhere?", "fee_letter.odt"),
        ("Crop the lighthouse photo to a square and save it", "think", "", "lighthouse.png"),
        ("The deposits have the wrong total, it should be 312, fix it", "fail", "I can't fix the deposits: the only thing I can see is an invoice from the water company in this window.", "deposits.ods"),
        ("How many of the singers sing alto?", "ask", "I can't see any singers in this window. Which message did you mean?", "singers.ods"),
        ("What does the fee letter say about late fees?", "think", "", "fee_letter.odt"),
        ("copy the lighthouse picture into the Flats folder", "fail", "This window is Audacity, so it cannot copy the picture. Open its folder first.", "lighthouse.png"),
    )

    def looks(self, goal, *plans, lies=None):
        import system
        home = ledger_test.HOME / "folders"
        for name, text in (self.LIES if lies is None else lies).items():
            at = home / name
            at.parent.mkdir(parents=True, exist_ok=True)
            at.write_text(text)
        class Sys(system.System):
            def __init__(self, host):
                self.host, self.every, self.fresh = host, [], 0
                self.files = system.Files({x.name.casefold(): [x] for x in home.iterdir()}, wait=0, used="nowhere")
        w = Form(fields=FIELDS, button="Build")
        p = self.start(w, lambda text, p: plans[min(len(p.brain.prompts), len(plans)) - 1])
        with patch.object(system.Files, "watch", lambda *a: None):
            p.host.addons["system"] = Sys(p.host)
            r = self.say(p, goal, w)
        p.host.addons["system"].files.halt = True
        return r, p.brain.prompts

    def test_it_looks_itself_before_it_gives_up(self):
        for goal, do, say, name in self.LOOKS:
            end = [dict(do=do, say=say)]
            r, prompts = self.looks(goal, end)                                  # it insists: it is asked once more and no third time
            self.assertEqual(len(prompts), 2, goal)
            self.assertIn("you had not looked for it, so I did", prompts[1], goal)
            self.assertIn(name, prompts[1], goal)
            self.assertNotIn("passwords", prompts[1])
            self.assertEqual(r["status"], do)
            if do in ("fail", "ask"):
                self.assertIn("I looked in your folders and saw ", r["say"], goal)
            self.assertIn(say, r["say"])
        r, prompts = self.looks("Fill in the Owed column in my deposits sheet, the deposit rules text says how, then save it", [dict(do="think", needs="window")], [dict(do="fail", say="Enough.")])
        self.assertIn("deposits.ods", prompts[1])                               # nothing to think about in the window in front
        for goal, needs in (("compare the two flats on this page and tell me which one is cheaper for a family of four", "window"), ("Fill in the Owed column in my deposits sheet from what the web says, then save it there", "web")):
            self.assertEqual(len(self.looks(goal, [dict(do="think", needs=needs)])[1]), 1, goal)

    def test_no_look_for_what_no_folder_can_tell(self):
        for goal, do, say in (("send the deposits sheet to Anna", "ask", "Which Anna do you mean?"), ("send the deposits sheet to Anna", "fail", "I can't see her e-mail address."), ("open my deposits", "fail", "Sign in first, then ask me again."),
                              ("make the picture brighter", "fail", "This window can't do that."), ("turn on dark mode", "fail", "This app has no dark mode."), ("which of these rows is marked", "fail", "This window cannot tell that."),
                              ("set the Region to Frankfurt", "ask", "Frankfurt am Main or Frankfurt an der Oder?"), ("say hello to Tom in the chat", "fail", "This is Notepad, so it can't chat.")):
            self.assertEqual(len(self.looks(goal, [dict(do=do, say=say)])[1]), 1, say)

    def test_looking_is_not_doing(self):
        """"I searched for the folder. Once you tell me where it is, I'll add the line", and that was "done"."""
        find = dict(do="sys", act="find", words="demo")
        end = [dict(do="done", say="I searched your PC for it. Once you tell me where it is, I'll add the line.")]
        r, prompts, _ = self.ends([find, *end], end, goal="add a line to the readme of demo", served=("sys",))
        self.assertIn("only looked for or read", prompts[1])
        self.assertEqual((r["status"], len(prompts)), ("fail", 2))
        p = ledger_test.Fake(steps=[find], goal="find the demo folder")
        for goal, say, it in (("find the demo folder", "Found it.", False), ("add up the hours in the demo list and tell me the sum", "It is 12.", False), ("set the count to 6 in demo.csv", "It is 6 already.", False), ("rename the demo", "Done.", True)):
            p.goal = goal
            self.assertEqual(onejob.only_looked(p, say), it, goal)
        p.steps, p.goal = [find, dict(do="file", act="change")], "rename the demo"
        self.assertFalse(onejob.only_looked(p, "Done."))

    def test_a_file_step_saves(self):
        """It had put the row into the file, was told that nothing speaks of "save it" and then that the row is nowhere, and ended without a word of the work."""
        import filework
        def ends(goal, say="I added the row and saved it."):
            w, there = Form(fields=FIELDS, button="Build"), []
            p = self.start(w, lambda text, p: [dict(do="file", act="change", path="Documents/list.csv", old="a", new="a;b"), dict(do="look")] if not p.steps else [dict(do="done", expect=[dict(shows="a;b")], say=say)])
            part = p.host.addons["filework"] = filework.Filework(p.host)
            part.shows = lambda steps, text: there.append(text) or text == "a;b"
            p.host.owner = lambda do: self if do == "file" else None
            p.serve = lambda step, window: p.steps.append(dict(step)) or DONE
            return self.say(p, goal, w), p.brain.prompts
        r, prompts = ends("Add a row for Tom at the end of the choir members list and save it")
        self.assertEqual((r["status"], len(prompts)), ("done", 2), prompts[-1][:300])
        r, prompts = ends("Add a row for Tom at the end of the choir members list and save it under the name singers", say="Added.")
        self.assertIn("save it under the name singers", prompts[2])                     # another name is another thing to do

    def test_open_it_yourself_is_no_answer(self):
        """"I can't find a deposits sheet open. Open the spreadsheet and ask me again", and it had not looked."""
        for say in ("I can't find a deposits sheet open. Open the spreadsheet and ask me again.", "No document is open here. Please open the lease first.", "Tell me which folder the photos are in."):
            r, prompts, _ = self.ends([dict(do="fail", say=say)], [dict(do="sys", act="find", words="deposits"), dict(do="look")], [dict(do="fail", say="I found no such file. Tell me where the sheet is.")], goal="fill in my deposits sheet", served=("sys",))
            self.assertIn("look for it first", prompts[1], say)
            self.assertEqual((r["status"], len(prompts)), ("fail", 3), say)      # it looked, so its word counts
        for say in ("Which Anna do you mean?", "I can't see her e-mail address. Open the contact first.", "Sign in to the folder first, then ask me again.", "The field takes no text.", "Which of the two sheets?", "Open the page first."):
            r, prompts, _ = self.ends([dict(do="ask", say=say)], goal="send the sheet to Anna")
            self.assertEqual(len(prompts), 1, say)

    def test_i_cannot_run_that_from_here(self):
        """It said so after no step at all, on a PC with git, a terminal and the file steps."""
        import filework
        def ends(goal, *plans):
            w = Form(fields=FIELDS, button="Build")
            p = self.start(w, lambda text, p: plans[min(len(p.brain.prompts), len(plans)) - 1])
            p.host.addons["filework"] = filework.Filework(p.host)
            p.host.owner = lambda do: self if do == "file" else None
            p.serve = lambda step, window: (p.steps.append(dict(step)), Outcome("done", "", "seen"))[1]
            return self.say(p, goal, w), p.brain.prompts
        no = [dict(do="fail", say="I can't run that from here. You need a terminal for it.")]
        r, prompts = ends("rebase my branch onto main", no, [dict(do="file", act="run", path="Documents/shop", command="git rebase main"), dict(do="look")], [dict(do="fail", say="I can't finish the rebase, two files clash.")])
        self.assertIn("This PC has: ", prompts[1])
        self.assertIn('"act":"run"', prompts[1])
        self.assertNotIn("This PC has: ", prompts[0])                           # an ordinary request hears of it only then
        self.assertEqual((r["status"], len(prompts)), ("fail", 3))
        r, prompts = ends("rebase my branch onto main", no, no)
        self.assertEqual((r["status"], len(prompts)), ("fail", 2))              # once
        for say in ("I can't sign in for you.", "I can't see her e-mail address.", "I can't help with that.", "There is no branch called that."):
            got = ends("rebase my branch onto main", [dict(do="fail", say=say)])[1]
            self.assertNotIn("This PC has: ", " ".join(got), say)

    def test_one_way_that_fails_is_not_the_end(self):
        no = [dict(do="fail", say="I could not open it in VS Code.")]
        r, prompts, w = self.ends(no, [dict(do="set", id=1, value="Frankfurt"), dict(do="look")], no, no)
        self.assertIn("do not give the job up yet", prompts[1])
        self.assertEqual((r["status"], len(prompts), len(w.sets)), ("fail", 4, 1))       # sent on once more after it got on, and then its word counts
        r, prompts, _ = self.ends([dict(do="fail", say="It wants a password, and that is his to give.")])
        self.assertEqual(len(prompts), 1)

    def test_one_part_done_is_not_the_job_done(self):
        said = [dict(do="set", id=1, value="Frankfurt"), dict(do="done", say="The Region is Frankfurt.", expect=[dict(id=1, value="Frankfurt")])]
        rest = [dict(do="set", id=2, value="small"), dict(do="click", id=3), dict(do="look")]
        r, prompts, w = self.ends(said, rest, [dict(do="done", say="All done.", expect=[dict(shows="Sent 1")])], goal="Set the Region to Frankfurt in this form, then write small into Size and press Build at the end")
        self.assertIn("No step so far speaks of", prompts[1])
        self.assertIn("Size", prompts[1])
        self.assertEqual((r["status"], len(w.sets), len(w.sent)), ("done", 2, 1))
        r, prompts, w = self.ends([*said[:1], dict(do="set", id=2, value="small"), dict(do="done", say="Both are set.", expect=[dict(id=2, value="small")])], goal="Set the Region to Frankfurt in this form here, and set the Size to small as well please")
        self.assertEqual((r["status"], len(prompts)), ("done", 1))               # both are there: not one question more

    def test_whether_to_go_on_is_no_question(self):
        said = lambda x: [dict(do="set", id=1, value="Frankfurt"), dict(do="ask", say=x)]
        r, prompts, _ = self.ends(said("I filled in the Region, but I cannot confirm the save. Should I keep trying the save, or would you rather check the file yourself?"), [dict(do="fail", say="Enough.")])
        self.assertIn("do not ask him whether to go on", prompts[1])
        for x in ("Should I send it to Anna as well?", "Should I take the old one or the new one?", "Do you want me to delete the old list?", "Which size do you mean?"):
            r, prompts, _ = self.ends(said(x))
            self.assertEqual((r["status"], len(prompts)), ("ask", 1), x)

    def test_five_checkpoints_do_not_split_a_job(self):
        fields = dict(World="East", Stage="Vale", Music="Low", Sky="Clear", Water="Calm", Season="Winter")
        w = Form(fields=fields)
        goal = ", then ".join(f"set {k} to {v}" for k, v in fields.items())
        def plan(text, p):
            i = len(w.sets)
            row = dict(id=i + 1, value=list(fields.values())[i])
            return [dict(do="set", **row), dict(do="ask", say="Should I continue?") if i < 5 else dict(do="done", say="All six set.", expect=[row])]
        p = self.start(w, plan)
        r = self.say(p, goal, w)
        self.assertEqual((w.sets, r["status"]), (list(fields.items()), "done"))

    def test_check_before_retry_and_continue_the_order(self):
        goal = "Set the Region to Frankfurt on this screen and set the Size to small"
        for say in ("Should I try exporting again and save it as draft.pdf? After that I'd finish the other rows.",
                    "Shall I move on to the next part?", "Should I check the file now, or re-export it?",
                    "Should I keep trying to open it, or is there another template I should use?",
                    "Shall I bring that window to the front and go on from there?",
                    "Shall I open it in the editor, or do you want to open it yourself and tell me when it's up?",
                    "Shall I continue with the next entry, or do you want something else first?"):
            r, prompts, w = self.ends([dict(do="set", id=1, value="Frankfurt"), dict(do="ask", say=say)],
                                      [dict(do="set", id=2, value="small"), dict(do="done", say="Both set.", expect=[dict(id=2, value="small")])], goal=goal)
            self.assertEqual((r["status"], w.sets), ("done", list(FIELDS.items())), say)
        ask = [dict(do="ask", say="Should I go on?")]
        r, prompts, _ = self.ends(ask, ask, goal=goal)
        self.assertEqual((r["status"], len(prompts)), ("ask", 2))

    def test_no_implicit_yes_or_choice(self):
        for say in ("Should I continue and overwrite notes.txt?", "Shall I continue and publish the game?",
                    "Should I continue and push to origin?", "Should I continue with the merge?",
                    "Should I continue and send it to Sam?", "Should I keep the red one or try the blue one?",
                    "Should I continue with this recipient?", "Which one is right? Shall I go on?",
                    "Should I keep going or put the old value back first?", "Should I continue and delete temp.txt?",
                    "Should I go on and pay?", "Should I keep trying to log in?",
                    "I found two possible folders. Should I go on with the first?",
                    "Should I go on with another contact?", "Should I open a different project?",
                    "There are two versions. Which file should I open first?",
                    "Shall I continue with this one, or do you want the other one first?",
                    "Shall I open it or do you want to open a different project yourself?",
                    "Shall I go on or do you want something else deleted first?"):
            r, prompts, w = self.ends([dict(do="ask", say=say)])
            self.assertEqual((r["status"], len(prompts), w.sets), ("ask", 1, []), say)
        r, prompts, w = self.ends([dict(do="set", id=1, value="Frankfurt"), dict(do="ask", say="Shall I go on?")],
                                  goal="Set the Region to Frankfurt then set the Size to small, but ask me before each step")
        self.assertEqual((r["status"], len(prompts), len(w.sets)), ("ask", 1, 1))

    def test_going_on_gives_no_leave_to_submit(self):
        w = Form(fields=FIELDS)
        plans = [[dict(do="set", id=1, value="Frankfurt"), dict(do="ask", say="Should I go on?")],
                 [dict(do="set", id=2, value="small"), dict(do="click", id=3), dict(do="look")]]
        p = self.start(w, lambda text, p: plans[min(len(p.brain.prompts), 2) - 1], yes=False)
        r = self.say(p, "Set the Region to Frankfurt, then set the Size to small and submit the form", w)
        self.assertEqual((w.sets, len(self.asked), w.sent), (list(FIELDS.items()), 1, []))
        self.assertNotEqual(r["status"], "done")

    def test_look_up_the_inputs_before_asking(self):
        ask = [dict(do="ask", say="I can't see the price list or the template. Where are they, and are the rates in the list?")]
        goal = "Open the price list and fill out the template with all the prices"
        r, prompts, _ = self.ends(ask, [dict(do="sys", act="find", words="price"), dict(do="look")],
                                  [dict(do="ask", say="There are two lists. Which one?")], goal=goal, served=("sys",))
        self.assertEqual((r["status"], len(prompts)), ("ask", 3))

    def test_i_will_go_on_is_not_going_on(self):
        """He took one part back. "Okay, I dropped it. I'll continue when you say go on", and that was all."""
        r, prompts, w = self.ends([dict(do="answer", say="Okay, I've dropped the output. I'll continue when you say go on.")], [dict(do="set", id=1, value="Frankfurt"), dict(do="set", id=2, value="small"), dict(do="look")], [dict(do="fail", say="Enough.")])
        self.assertIn("No step so far speaks of", prompts[1])
        self.assertEqual(len(w.sets), 2)

    def test_different_tries_are_no_circle(self):
        bad = lambda n: [dict(do="click", id=90 + n), dict(do="look")]
        r, prompts, _ = self.ends(*[bad(n) for n in range(5)], [dict(do="set", id=1, value="Frankfurt"), dict(do="look")], [dict(do="fail", say="Enough.")], [dict(do="fail", say="Enough.")])
        self.assertGreater(len(prompts), 5)
        r, prompts, _ = self.ends(*[bad(n) for n in range(9)], goal="press the build button")
        self.assertLessEqual(len(prompts), 5)


class Editor(ledger_test.Lab):
    def run_step(self, step, *items):
        self.page = ledger_test.rig.Page(*(dict(role="MenuItem", label=x) for x in items), app="Code.exe", url="vscode-file://vscode-app/editor")
        self.page.canvas = False
        self.page.keeps = ledger_test.Fake(of=lambda hwnd: ledger_test.Fake(stirred=0))
        for row in self.page.body:
            del row["el"]
        p = self.start(self.page, lambda text, p: [step, dict(do="look")] if len(p.brain.prompts) == 1 else [dict(do="fail", say="Enough.")], yes=False)
        self.say(p, "Show me Open Folder in the editor", self.page)
        return self.page.did

    def test_a_chord_sequence_is_two_checked_steps(self):
        self.assertEqual(self.run_step(dict(do="key", keys="Ctrl+K Ctrl+O")), ["key ctrl+k", "key ctrl+o"])
        self.assertEqual(self.run_step(dict(do="key", keys="Ctrl + Shift + P")), ["key ctrl+shift+p"])
        self.assertEqual(self.run_step(dict(do="key", keys="Ctrl+K Alt+F4")), ["key ctrl+k"])
        self.assertTrue(self.asked)
        self.assertEqual(self.run_step(dict(do="key", keys="Ctrl+K Ctrl+bogus")), [])
        self.assertEqual(self.run_step(dict(do="key", keys="Ctrl + Shift + K Ctrl + O")), ["key ctrl+shift+k", "key ctrl+o"])

    def test_a_switch_to_another_window_cancels_the_rest_of_the_shortcut(self):
        with patch.object(pilot.native.u, "GetForegroundWindow", lambda: 9 if self.page.did else 7):
            self.assertEqual(self.run_step(dict(do="key", keys="Ctrl+K Ctrl+O")), ["key ctrl+k"])

    def test_editor_exposes_only_the_focused_menu_entry_on_the_page(self):
        knobs = pilot.knobs
        page = ledger_test.rig.Page(dict(role="MenuItem", label="File", el=ledger_test.Fake(CurrentName="File")))
        top = page.rows[1]
        first = ledger_test.Fake(CurrentName="New Text File Ctrl+N", CurrentIsEnabled=True, CurrentIsOffscreen=False)
        folder = ledger_test.Fake(CurrentName="Open Folder... Ctrl+K Ctrl+O", CurrentIsEnabled=True, CurrentIsOffscreen=True)
        menu = ledger_test.Fake(CurrentName="File", CurrentIsOffscreen=False)
        page.tap = lambda *xy: page.rows.update({2: dict(top, id=2, label=first.CurrentName, el=first)})
        def children(root, role):
            if root is top["el"] and role == knobs.MENU:
                return [menu] if 2 in page.rows else []
            return [first, folder] if root is menu and role == knobs.MENUITEM else []
        with patch.object(knobs, "tops", return_value=[]), patch.object(knobs, "opener", return_value=True), \
                patch.object(knobs, "elements", children), patch.object(knobs, "invoke") as invoke:
            knobs.page_menu(page, ["Open Folder"], top)
            invoke.assert_called_once_with(folder)
            del page.rows[2]
            folder.CurrentIsEnabled = False
            with self.assertRaisesRegex(ValueError, "greyed out"):
                knobs.page_menu(page, ["Open Folder"], top)
            folder.CurrentIsEnabled = True
            with self.assertRaises(ValueError):        # never borrow a pre-existing menu
                knobs.page_menu(page, ["Open Folder"], top)
            invoke.assert_called_once()
        with self.assertRaises(ValueError):
            knobs.one("Open", ["Open Folder... Ctrl+K Ctrl+O"])
        with self.assertRaises(ValueError):
            knobs.one("Send", ["Send Ctrl+Alt+Del"])

    def test_file_menu_of_an_editor_that_is_a_page(self):
        visits = []
        def choose(page, path, row, check):
            visits.append((row["label"], path))
            return []
        with patch.object(pilot.knobs, "page_menu", choose), patch.object(pilot, "Fresh", ledger_test.rig.Page):
            request = dict(do="menu", path=["File", "Open Folder"])
            self.run_step(request, "File", "Edit")
            self.run_step(request, "File", "File")
            self.run_step(request, "Files")
        self.assertEqual(visits, [("File", ["Open Folder"])])


class Slow(ledger_test.Lab):
    def setUp(self):
        super().setUp()
        titles = patch.object(pilot.native, "titles", return_value=[])          # not those of the person at this PC
        titles.start()
        self.addCleanup(titles.stop)

    def test_editor_not_an_association_and_only_the_named_document_in_front(self):
        import system, tempfile
        from pathlib import Path
        from types import SimpleNamespace as Fake
        s = system.System.__new__(system.System)
        s.front = lambda h, pid: True
        with tempfile.TemporaryDirectory() as d, patch.object(system.tidy, "openers", return_value=[]), \
                patch.object(system.subprocess, "Popen") as launch, patch.object(system.os, "startfile", create=True) as shell, \
                patch.object(system.native, "passing", return_value=False), patch.object(system.native, "kind", return_value="Frame"), \
                patch.object(system.u, "GetForegroundWindow", return_value=61) as fg, patch.object(system, "born", return_value=[]), \
                patch.object(system, "starts", return_value=True), patch.object(system, "until", side_effect=lambda test, *a: test()):
            exe = Path(d, "Code.exe")
            exe.touch()
            desk = Fake(installed=lambda: {"visual studio code": dict(launch_path=str(exe))}, starting=lambda since: False, meant_app=lambda name, apps: "visual studio code")
            s.host = Fake(desktop=desk, approve=lambda *a: True, order="Open it in the editor")
            for ext in "js py ps1 cmd bat ts jsx tsx go rs c cpp h cs rb md yaml json toml lua".split():
                with self.subTest(ext=ext):
                    path = Path(d, "cart." + ext)
                    path.touch()
                    launch.reset_mock()
                    row = (61, 8, "Code.exe", path.name + " - Shop - Visual Studio Code")
                    s.windows = lambda: [row] if launch.called else []
                    self.assertIsNone(s.open(str(path), "VS Code"))
                    self.assertEqual(launch.call_args.args[0], [str(exe), str(path)])
                    shell.assert_not_called()
            ordinary = desk.installed
            desk.installed = lambda: {"code": dict(launch_path=str(exe), ambiguous=True, commands=[str(exe), "shell:AppsFolder\\Code"])}
            launch.reset_mock()
            s.windows = lambda: [row] if launch.called else [(61, 8, "Code.exe", "Shop - Visual Studio Code")]
            with patch.object(system.psutil, "Process", return_value=Fake(exe=lambda: str(exe))):
                self.assertIsNone(s.open(str(path), "VS Code"))
                self.assertEqual(launch.call_args.args[0], [str(exe), str(path)])
            launch.reset_mock()
            with patch.object(system.psutil, "Process", return_value=Fake(exe=lambda: str(exe.parent / "other" / "Code.exe"))):
                self.assertFalse(s.open(str(path), "VS Code").done)
                launch.assert_not_called()
            desk.installed = ordinary
            s.windows = lambda: [row] if launch.called else []
            for app, title, front in (("OpenWith.exe", path.name, 61), ("Code.exe", "other-" + path.name, 61),
                                      ("Code.exe", path.name + ".bak", 61), ("other.exe", path.name, 61),
                                      ("Code.exe", path.name, 62), ("Code.exe", "Welcome", 61)):
                launch.reset_mock()
                row = (61, 8, app, title)
                fg.return_value = front
                self.assertFalse(s.open(str(path), "VS Code").done, row)

    def test_a_matching_process_can_still_be_loading_a_file(self):
        import system
        with patch.object(system.native, "passing", return_value=False), patch.object(system.native, "kind", return_value="Frame"), \
                patch.object(system.Opening, "launched", return_value=True):
            for name, exe, start, ready in (
                    ("banner.png", "gimp-3.exe", "GNU Image Manipulation Program", "[banner] (imported)-1.0 – GIMP"),
                    ("wavelet.wav", "Audacity.exe", "Audacity", "wavelet"),
                    ("crate.blend", "blender.exe", "* (Unsaved) - Blender 4.5.5 LTS", "crate.blend - Blender"),
                    ("unpack.msi", "msiexec.exe", "Starting up", "Product installer")):
                with self.subTest(exe=exe):
                    opening = system.Opening(name, None, {})
                    self.assertFalse(opening.fits(61, 8, exe, start))
                    self.assertTrue(opening.fits(61, 8, exe, ready))
            with patch.object(system.os.path, "isdir", return_value=True):
                project = system.Opening("Market Project", "VS Code", {})
                self.assertFalse(project.fits(61, 8, "Code.exe", "Visual Studio Code"))
                self.assertFalse(project.fits(62, 9, "other.exe", "Market Project - Other"))
                self.assertTrue(project.fits(61, 8, "Code.exe", "Market Project - Visual Studio Code"))
                self.assertTrue(system.Opening("Market Project", "Windows Explorer", {}).fits(63, 10, "explorer.exe", "Market Project"))

    def test_the_next_look_is_at_the_file_not_the_splash_or_the_old_window(self):
        import system
        sheet = Form(title="deposits.ods — LibreOffice Calc", fields=FIELDS)
        actual = sheet.at["window_id"]
        pictures = iter([[], [(61, 8, "soffice.bin", "LibreOffice Splash")],
                         [(62, 8, "soffice.bin", "Recover deposits.ods?")],
                         [(63, 9, "other.exe", "Other window")]])
        arrived = (actual, 8, "soffice.bin", sheet.title)
        p = self.start(sheet, lambda text, p: [dict(do="sys", act="file", n=1, how="open"), dict(do="look")] if not p.steps else [dict(do="fail", say="Enough.")])
        s, raised = system.System.__new__(system.System), []
        s.windows, s.host = lambda: next(pictures, [arrived]), p.host
        p.host.owner = lambda do: s if do == "sys" else None
        p.host.terppilot, p.host.desktop = p, self.desk
        p.host.hands = ledger_test.Fake(call=lambda tool, **k: raised.append(k["window_id"]) or dict(ok=True))
        def serve(step, window):
            p.steps.append(dict(step))
            return s.open("deposits.ods") or DONE
        p.serve = serve
        self.desk.windows = lambda *a: [dict(window_id=actual, pid=8, app_name="soffice.bin", title=sheet.title)]
        self.desk.front_of = lambda x: sheet
        with patch.object(system.os, "startfile"), patch.object(system, "starts", return_value=False), \
                patch.object(system.terminal, "owner", return_value=8), patch.object(system.u, "IsWindow", return_value=True), \
                patch.object(system.native.u, "IsWindow", return_value=True), patch.object(system.native, "kind", return_value="Frame"), \
                patch.object(system.u, "GetForegroundWindow", return_value=actual), patch.object(pilot.native.u, "GetForegroundWindow", return_value=actual), \
                patch.object(pilot.native, "title", return_value=sheet.title), \
                patch.object(pilot, "time", ledger_test.Fast()), patch.object(system.native, "passing", side_effect=lambda h, title: h == 61):
            p.run("Read the entries in the deposits sheet and tell me which ones are large", None, pilot.LOCAL_TURNS, self.desk, ())
        self.assertEqual(raised, [actual])
        self.assertIn("Region", p.brain.prompts[1])
        self.assertNotIn("No window is open in front", p.brain.prompts[1])

    def test_a_handle_that_died_while_coming_forward_is_not_kept(self):
        import system
        s = system.System.__new__(system.System)
        s.host = ledger_test.Fake(desktop=ledger_test.Fake(front=10), hands=ledger_test.Fake(call=lambda *a, **k: dict(ok=True)))
        with patch.object(system.terminal, "owner", return_value=8), patch.object(system.u, "IsWindow", side_effect=[True, False]):
            s.front(21)
        self.assertNotEqual(s.host.desktop.front, 21)

    def test_a_handle_that_disappeared_before_the_next_look_is_forgotten(self):
        import system
        clock = ledger_test.Fast()
        p = self.start(Form(fields=FIELDS), lambda text, p: [])
        opening = system.Opening("report.xlsx", None, {})
        opening.target = 21, 8
        p.awaited = dict(before={}, name=opening.name, at=clock.monotonic(), opening=opening)
        desk = ledger_test.Fake(front=21, windows=lambda *a: [])
        with patch.object(pilot, "time", clock), patch.object(pilot.native.u, "IsWindow", return_value=False):
            p.arrives(desk, lambda: False, lambda text: None, most=1)
        self.assertIsNone(desk.front)

    def test_a_program_that_is_slow_to_come_up(self):
        """An office took half a minute after an update. The brain looked twice, saw nothing, and the job was over."""
        sheet, clock = Form(title="deposits.ods - Calc", fields=FIELDS, button="Save"), ledger_test.Fast()
        began = clock.monotonic()
        p = self.start(sheet, lambda text, p: [dict(do="sys", act="file", n=1, how="open"), dict(do="look")] if not p.steps else [dict(do="set", id=1, value="Frankfurt"), dict(do="look")] if not sheet.sets else [dict(do="done", say="It is in.", expect=[dict(id=1, value="Frankfurt")])])
        there = lambda: [dict(window_id=3, title="LibreOffice Updater"), *([dict(window_id=sheet.at["window_id"], title=sheet.title)] if clock.monotonic() > began + 40 else [])]
        def serve(step, window):
            p.steps.append(dict(step))
            p.awaited = dict(before={}, stem="deposits", name="deposits.ods", at=clock.monotonic())
            back = Outcome("unsure", "Windows took deposits.ods, but no window has come up for it yet.")
            settled.came(p, step, window, back)         # over once the window is there: the job ends as done
            return back
        p.host.owner, p.serve = lambda do: self if do == "sys" else None, serve
        self.desk.windows, self.desk.front_of = lambda *a: there(), lambda x: sheet
        with patch.object(pilot, "time", clock):
            r = p.run("Fill in the Region of my deposits sheet with Frankfurt and then save the sheet for me", None, pilot.LOCAL_TURNS, self.desk, ())
        self.assertIn("deposits.ods is open now", p.brain.prompts[1])
        self.assertEqual((r["status"], len(sheet.sets)), ("done", 1), p.brain.prompts)

    def test_one_that_never_comes(self):
        w = Form(fields=FIELDS, button="Build")
        p = self.start(w, lambda text, p: [])
        clock = ledger_test.Fast()
        p.awaited = dict(before={1: "x"}, stem="plan", name="plan.ods", at=clock.monotonic())
        said = []
        with patch.object(pilot, "time", clock):
            told = p.arrives(ledger_test.Fake(windows=lambda *a: [dict(window_id=1, title="x"), dict(window_id=2, title="Recover documents?")]), lambda: False, said.append)
        self.assertIn("has not come up in 30 seconds", told)
        self.assertIn("Recover documents?", told)
        self.assertEqual(said, ["Waiting for plan.ods"])


class Typed(dont_test.Job):
    @staticmethod
    def errand():
        e = app.Errand()
        e.here = True
        return e


class While(unittest.TestCase):
    GOAL = "Write hello into the notes box of this page, press the Save button and then arrange the layout of the page"

    def test_a_change_typed_while_it_works(self):
        job = Typed("Actually, write goodbye into the notes", dont_test.SAVE, "before", "typed", goal=self.GOAL)
        self.assertTrue(job.ended)
        told = next((x for x in job.brain.prompts if "goodbye" in x), "")
        self.assertIn(json.dumps(self.GOAL + " Actually, write goodbye into the notes"), told)
        self.assertNotIn("Save", job.page.did[:job.page.did.index("Arrange")] if "Arrange" in job.page.did else [])        # what was planned without it did not run

    def test_another_order_waits_its_turn(self):
        job = Typed("Open the garden list", dont_test.SAVE, "before", "typed", goal=self.GOAL)
        self.assertFalse([x for x in job.brain.prompts if self.GOAL + " Open the garden list" in x])

    def test_the_rest_of_it_said_while_it_works(self):
        """An order of its own by its words, and yet the next part of the same job."""
        job = dont_test.Job("Then write goodbye into the notes box as well", dont_test.SAVE, "before", goal=self.GOAL)
        self.assertTrue(job.ended)
        self.assertTrue([x for x in job.brain.prompts if re.search(re.escape(self.GOAL) + r"\.? Then write goodbye", x.partition("Recent talk")[0])], job.brain.prompts)

    def spoken(self, *said):
        """Phrases of his, each with the seconds of quiet in front of it. Gives what reached the brain and what he was told."""
        call = pauses_test.Call(("", ""), "local")
        s, told, goals = call.s, [], []
        s.speak = lambda text, *a, **k: told.append(text)
        s.played = s.doubtful = lambda *a, **k: False
        for gap, text in said:
            time.sleep(gap)
            s.ears.since, s.ears.talking = time.perf_counter(), True
            time.sleep(.3)
            now = time.perf_counter()
            s.turn_here(text, now - .3, now)
            s.ears.talking = False
        end = time.perf_counter() + 6
        while time.perf_counter() < end and not goals:
            goals = [x["text"] for _, kind, x in call.log if kind == "heard"]
            time.sleep(.02)
        return goals, told

    def test_he_puts_a_word_right_while_he_says_it(self):
        goals, told = self.spoken((0, "I want the first column of the list renamed to client."), (.3, "No."), (.4, "Customer, everywhere in the list."))
        self.assertEqual(len(goals), 1)
        self.assertRegex(goals[0], r"(?i)client, no, customer, everywhere")
        self.assertFalse([x for x in told if "Stop" in x])

    def test_a_no_with_nothing_behind_it_is_a_no(self):
        goals, told = self.spoken((0, "Delete the first column of the list and save it."), (.3, "No."))
        self.assertTrue([x for x in told if "Stop" in x], (goals, told))


if __name__ == "__main__":
    unittest.main()
