"""An answer to our question about a job, and "actually, make it 380" right after it or while it runs, go on with that job.

The real planner loop, the real ledger and the real session with its work thread. The brain, the windows and the person are made up. No windows, sound or network.
"""
from here import LAB, ROOT
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path[:0] = [ROOT, LAB, LAB + "/voice"]
import app
import dont_test
import ledger_test
import onejob
import pilot
import settled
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
        for x in ("In the parts csv the code of the chain is wrong, it should be 0042", "beans go to bed 4 in plants.csv", "set the volume in settings.json to 40", "Which visit in door.log took the longest?", "Where is oldSum still called in lib.ts in the calc-lib project?", "Find every TODO in parser.py"):
            self.assertTrue(onejob.names_text(x), x)
        for x in ("open plants.csv", "save this table as a csv", "export the orders to csv", "find the json of the robot", "turn on dark mode", "send Anna the plants.csv"):
            self.assertFalse(onejob.names_text(x), x)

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


    def test_a_correction_without_an_actually(self):
        """Each of these was taken for a new request, and all the rest of the job was dropped."""
        deck = "Take the minutes from week 12 and make a short slide deck for the team, one slide per heading. Start from the slides template and save it as team_update.odp"
        table = "The timetable needs the teacher swap in it. Update rooms_2024 so Tuesday period 2 shows Brandt. Then write one line in a new file called swap_done.txt"
        self.assertTrue(onejob.belongs("Drop the software slide, Tomas does that, the deck is just hiring and the office move.", deck, "", 5))
        self.assertTrue(onejob.belongs("the swap is Tuesday period 1, not period 2. Change that row.", table, "", 5))
        for x in ("Make a new slide deck for the team", "open the slides template", "Find the minutes from week 12", "Is the slide deck for the team done?", "Take a note: call Tom", "Turn the volume down", "Use my other headset", "Send the team the slides"):
            self.assertFalse(onejob.belongs(x, deck, "", 5), x)
        self.assertFalse(onejob.belongs("Drop the software slide from the deck, it is just hiring.", deck, "", 400))           # by then it can be anything

    def test_one_detail_and_the_boundary(self):
        for said in ("Make it large instead", "Make the size large", "London, not Frankfurt", "Skip the output", "380 instead of 300"):
            self.assertTrue(onejob.belongs(said, BUILD, "", 20), said)
            self.assertFalse(onejob.belongs(said, BUILD, "", 20.01), said)
        for said in ("Actually, open a new build folder", "Make a new demo project", "Open the output folder", "Play jazz instead"):
            self.assertFalse(onejob.belongs(said, BUILD, "", 0), said)

    def test_changes_by_reference_not_just_the_first_word(self):
        goal = "Read inventory.xlsx and write current.csv and a count.txt with the total for the week"
        for said in ("Hold off on count.txt", "Ignore the pending rows in inventory.xlsx", "Include June in current.csv too", "Only count the paid ones", "No, skip the CSV"):
            self.assertTrue(onejob.belongs(said, goal, "", 4), said)
        for said in ("Open inventory.xlsx and print a copy", "Find me another inventory", "Add an appointment for June"):
            self.assertFalse(onejob.belongs(said, goal, "", 4), said)

    def test_two_short_results_and_an_input(self):
        for goal in ("Set Region to Rome and Size to large", "Write one.txt and two.txt"):
            self.assertTrue(onejob.several(goal))
        self.assertEqual(onejob.tasks("Make total.csv using the values I have in source.csv. Write note.txt from total.csv."),
                         ["write total.csv", "read source.csv", "write note.txt"])

    def test_which_files_he_wants_and_which_he_only_names(self):
        for goal, writes in (
                ("In Documents/Docs, compare staging.ini and prod.ini and write diff.csv with the keys that differ, in the order they appear in staging.ini.", {"diff.csv"}),
                ("In Documents/Web, make links.md, taking every row of links.csv where page is home, and update site.ini so its count key holds their number. Make sure that notes.cfg is untouched too.", {"links.md", "site.ini"}),
                ("In Documents/Stock, write new.csv with the same columns and merge rows that share a bin. Without changing old.csv, write total.txt with the sum.", {"new.csv", "total.txt"}),
                ("Write the lines of door.log that contain FAULT into faults.txt.", {"faults.txt"}),
                ("Save a copy of plan.txt as plan_old.txt", {"plan_old.txt"}),
                ("Add the hours of june.csv and july.csv into summer.csv", {"summer.csv"}),
                ("Change the title of index.html and the total in cart.js", {"index.html", "cart.js"}),
                ("Write costs.csv ordered as in menu.json", {"costs.csv"}),
                ("Add up the paid sums for each club in clubs.xlsx in the Money folder and put them into sums.csv next to it", {"sums.csv"}),
                ("In Documents/Rates, go through the requests in open.xlsx and put the ones over 40 in a new file called over.csv. Then run check.py.", {"over.csv"})):
            wants = onejob.Checklist(goal).wants
            self.assertEqual({x.partition(" ")[2] for x in wants if x.startswith("write ")}, writes, list(wants))
            self.assertEqual([x for x in wants if x.split()[0] not in ("read", "write")], ["run check.py"] if "check.py" in goal else [])

    def test_a_whole_file_taken_back_by_what_it_is_called(self):
        goal = "In Documents/Audit, write audit_report.md with the table, a copyleft.txt with the names and a trip_cost.json with the sum."
        for change, left in (("Drop the copyleft list entirely, I don't want that file anymore. And only include the ones over 100.", {"audit_report.md", "trip_cost.json"}),
                             ("Scratch the trip_cost.json idea, I only need the other two now.", {"audit_report.md", "copyleft.txt"}),
                             ("Drop the merging step from audit_report.md.", {"audit_report.md", "copyleft.txt", "trip_cost.json"}),
                             ("Forget the copyleft list. Instead put the five longest names into copyleft.txt.", {"audit_report.md", "copyleft.txt", "trip_cost.json"}),
                             ("I don't need the report or the table.", {"audit_report.md", "copyleft.txt", "trip_cost.json"})):
            plan = onejob.Checklist(goal)
            plan.revise(change, SimpleNamespace(more=0, did=[]), lambda name: True)
            self.assertEqual({x.partition(" ")[2] for x in plan.wants}, left, change)
            self.assertTrue(onejob.belongs(change, goal, "", 5), change)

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

    def test_what_a_correction_leaves_as_it_is_still_has_to_be_made(self):
        plan = onejob.Checklist("In Documents/Web, write footer.md with the links and sitemap_stub.txt with one url per line.")
        plan.revise("Only take links that do not start with Shop, and leave the sitemap as it is", SimpleNamespace(more=0, did=[]), lambda name: True)
        self.assertIn("write sitemap_stub.txt", plan.wants)
        self.assertEqual(plan.same(), ["sitemap_stub.txt"])

    def test_a_draft_that_is_to_go_out_after_all(self):
        import mailweb
        for goal, held in (("Write him a short reply in drafts, don't send it, I'll look first. Scratch the lunch draft, reply that Thursday works and send it.", False), ("Send it, no wait, don't send it", True),
                           ("Send the list to Petra and write Tomasz a reply, but do not send it", True), ("Write it, don't send it until I send you the okay", True), ("Write it. Don't send it. Never send the draft", True), ("Reply yes and send it", False)):
            self.assertEqual(mailweb.unsent(goal), held, goal)


class Goes(ledger_test.Lab):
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

    def project(self, w, plan, name=None):
        import filework
        p = self.start(w, plan, name=name)
        p.host.terppilot = p
        part = p.host.addons["filework"] = filework.Filework(p.host)
        docs = p.host.data / "Documents"
        part.roots = lambda: dict(documents=docs, scratch=part.scratch())
        p.host.owner = lambda do: part if do == "file" else None
        folder = docs / "Press"
        folder.mkdir(parents=True)
        return p, folder

    def test_a_saved_word_file_has_its_own_proof_and_inverse(self):
        import exactfile
        import filework
        w = Form(fields=FIELDS)
        goal = "In Documents/Press, write notice.docx with the headline News and create count.txt with the number 35."
        def plan(text, p):
            if p.steps:
                return [dict(do="done", say="Done.")]
            return [dict(do="write", file="notice.docx", text=["News"], open=False, **{"in": "Documents/Press"}),
                    dict(do="file", act="write", path="Documents/Press/count.txt", text="35"), dict(do="look")]
        p, folder = self.project(w, plan)
        writer = exactfile.Exactfile(p.host)
        writer.where = lambda name: folder
        p.host.owner = {"write": writer, "file": p.host.addons["filework"]}.get
        r = self.say(p, goal, w)
        self.assertTrue((folder / "notice.docx").exists(), r)
        self.assertEqual(r["status"], "done", r)
        with patch.object(filework.native, "titles", return_value=[]):
            r = self.say(p, "Skip notice.docx", w)
        self.assertFalse((folder / "notice.docx").exists(), r)
        self.assertEqual((folder / "count.txt").read_bytes(), b"35")
        self.assertEqual(r["status"], "done", r)

    def test_every_named_output_has_its_own_readback(self):
        w = Form(fields=FIELDS)
        goal = "In Documents/Press, combine price.csv with stock.csv. Output order.csv with the items and a count.txt with the total."
        def plan(text, p):
            if p.steps:
                return [dict(do="done", say="Done, both files are saved.")]
            read = lambda file: dict(do="file", act="read", path="Documents/Press/" + file)
            return [read("price.csv"), read("stock.csv"), dict(do="file", act="write", path="Documents/Press/order.csv", text="Paper,22"), read("count.txt"), dict(do="look")]
        p, folder = self.project(w, plan)
        for n, v in (("price.csv", "Paper,11"), ("stock.csv", "Paper,2"), ("count.txt", "Old total")):
            (folder / n).write_text(v, "utf8")
        result = self.say(p, goal, w)
        self.assertEqual(result["status"], "unproven", result)
        self.assertIn("count.txt", result["say"])
        self.assertTrue(result["say"].startswith("I wrote order.csv in Documents"), result)
        self.assertNotIn("done", result["say"].casefold())
        self.assertEqual((folder / "order.csv").read_bytes(), b"Paper,22")

    def test_files_are_compared_once_with_his_words_and_no_window_disproves_them(self):
        """The brain sees what it wrote before it may end. What the window in front shows says nothing about a file."""
        goal = "In Documents/Press, write total.txt with the line Total: 9 and names.csv with the names. Do not touch notes.md."
        path = "Documents/Press/"
        def plan(text, p):
            if not p.steps:
                return [dict(do="file", act="write", path=path + "total.txt", text="Sum: 9"), dict(do="file", act="write", path=path + "names.csv", text="Ada"), dict(do="look")]
            if "compare once" in text and "Sum: 9" in text:
                return [dict(do="file", act="change", path=path + "total.txt", old="Sum: 9", new="Total: 9"), dict(do="look")]
            return [dict(do="done", say="Both files are written. notes.md was not touched.", expect=[dict(shows="Total: 9")])]
        w = Form(fields=FIELDS)
        p, folder = self.project(w, plan)
        r = self.say(p, goal, w)
        self.assertEqual((r["status"], (folder / "total.txt").read_text()), ("done", "Total: 9"), r)
        self.assertEqual(r["say"], f"Done. I wrote total.txt and names.csv in {Path('Documents/Press')}.")
        self.assertEqual(sum("compare once" in x for x in p.brain.prompts), 2)
        self.assertFalse(any("something is open" in x or "do not hold" in x for x in p.brain.prompts))

    def test_leaving_alone_is_no_gap(self):
        goal = "Write a.csv from b.xlsx and put the count in c.txt. Leave b.xlsx alone."
        self.assertFalse(onejob.said_open("Both are written. b.xlsx was not touched.", goal))
        self.assertTrue(onejob.said_open("a.csv is written. c.txt was not touched.", goal))
        self.assertTrue(onejob.said_open("a.csv is written. The count is still to do.", goal))

    def test_a_previously_confirmed_file_was_changed_elsewhere(self):
        w = Form(fields=FIELDS)
        goal = "In Documents/Press, write the title in notice.txt and write copies.txt with the number 35."
        def plan(text, p):
            if not p.steps:
                return [dict(do="file", act="write", path="Documents/Press/notice.txt", text="News"), dict(do="look")]
            if not copies.exists():
                notice.write_bytes(b"Changed elsewhere")
                return [dict(do="file", act="write", path="Documents/Press/copies.txt", text="35"), dict(do="look")]
            return [dict(do="done", say="Done, both files are saved.")]
        p, folder = self.project(w, plan)
        notice, copies = folder / "notice.txt", folder / "copies.txt"
        result = self.say(p, goal, w)
        self.assertEqual(notice.read_bytes(), b"Changed elsewhere")
        self.assertEqual(copies.read_bytes(), b"35")
        self.assertEqual(result["status"], "unproven", result)
        self.assertIn("notice.txt", result["say"])
        self.assertIn("I wrote copies.txt", result["say"])
        self.assertNotRegex(result["say"], "I wrote [^.]*notice.txt")

    def test_the_disk_speaks_in_the_last_sentence(self):
        """Saved by a program: proven by the file. Nowhere: said so. A file he wanted left alone that is another one now: never "done"."""
        goal = "In Documents/Press, press Build to make out.txt and write names.csv with the names. Leave old.txt alone."
        def plan(text, p):
            if not p.steps:
                return [dict(do="file", act="write", path="Documents/Press/names.csv", text="Ada"), dict(do="click", id=3), dict(do="look")]
            return [dict(do="done", say="Done.", expect=[dict(shows="Sent 1")])]
        for case, status, say in (("saved", "done", "names.csv"), ("nowhere", "unproven", "There is no out.txt yet"), ("old", "unproven", "old.txt is not any more as it was")):
            with self.subTest(case=case):
                w = Form(fields=FIELDS, button="Build")
                p, folder = self.project(w, plan, "disk-" + case)
                (folder / "old.txt").write_text("old")
                click = w.click
                def build(row):
                    click(row)
                    if case != "nowhere":
                        (folder / "out.txt").write_text("built")
                    if case == "old":
                        (folder / "old.txt").write_text("overwritten")
                w.click = build
                r = self.say(p, goal, w)
                self.assertEqual(r["status"], status, r)
                self.assertIn(say, r["say"])

    def test_a_no_with_new_words_is_not_the_end_of_the_job(self):
        """While the card asked, he wrote what he wants instead, and then pressed No. That ended the whole job, and his words were lost."""
        goal = "In Documents/Press, write names.csv with the names and write total.txt with the number of them."
        change = "Actually, put Bo into names.csv instead of Ada."
        w = Form(fields=FIELDS)
        names = lambda who: dict(do="file", act="write", path="Documents/Press/names.csv", text=who)
        def plan(text, p):
            if change not in p.goal:
                return [names("Ada"), dict(do="look")]
            if not (folder / "names.csv").exists():
                return [names("Bo"), dict(do="file", act="write", path="Documents/Press/total.txt", text="1"), dict(do="look")]
            return [dict(do="done", say="Done.")]
        p, folder = self.project(w, plan)
        cards, new = [], []
        def approve(what, item="", *a, **k):
            cards.append((what, item))
            if len(cards) == 1:
                new.append(goal + " " + change)
                return False
            return True
        p.approve = p.host.approve = approve
        r = p.run(goal, w, pilot.LOCAL_TURNS, self.desk, late=lambda: new.pop() if new else "")
        self.assertEqual((r["status"], (folder / "names.csv").read_text(), (folder / "total.txt").read_text()), ("done", "Bo", "1"), r)
        self.assertEqual(len(cards), 3)

    def test_a_correction_that_is_so_already(self):
        """Nothing has to change. It is held against the files once, and then he hears that, not six more questions and "I couldn't verify"."""
        goal = "In Documents/Press, write names.csv with the paid names and write total.txt with the number of them."
        for lazy in (False, True):
            with self.subTest(lazy=lazy):
                def plan(text, p):
                    if not (folder / "total.txt").exists():
                        return [dict(do="file", act="write", path="Documents/Press/names.csv", text="Ada"), dict(do="file", act="write", path="Documents/Press/total.txt", text="1"), dict(do="look")]
                    if lazy and "compare once" in text and "Hold on" in text:
                        return [dict(do="file", act="write", path="Documents/Press/names.csv", text="Bo"), dict(do="file", act="write", path="Documents/Press/total.txt", text="1 name"), dict(do="look")] if (folder / "names.csv").read_text() == "Ada" else [dict(do="done", say="Done.")]
                    if lazy and p.steps and "Read it first" in text:
                        return [dict(do="file", act="read", path="Documents/Press/names.csv"), dict(do="file", act="read", path="Documents/Press/total.txt"), dict(do="look")]
                    return [dict(do="done", say="Done.")]
                w = Form(fields=FIELDS)
                p, folder = self.project(w, plan, f"already-{lazy}")
                self.assertEqual(self.say(p, goal, w)["status"], "done")
                had = len(p.brain.prompts)
                r = self.say(p, "Hold on, only take the ones that are marked as paid.", w)
                self.assertEqual(r["status"], "done", r)
                if lazy:
                    self.assertEqual((folder / "names.csv").read_text(), "Bo")
                else:
                    self.assertEqual(len(p.brain.prompts) - had, 2)
                    self.assertIn("I changed nothing", r["say"])

    def test_his_answer_to_a_program_goes_on_with_the_rest(self):
        """"Press Build and then set a timer": the press brought "Really build?", and after his yes the timer was forgotten."""
        import asking
        w, set_, once = Form(fields=FIELDS, button="Build"), [], iter(["The program asks: Really build? Should I press Yes or No?"])
        plan = lambda text, p: [dict(do="click", id=3), dict(do="timer", minutes=20), dict(do="done", say="Built, and the timer is set.")] if len(p.brain.prompts) == 1 else [dict(do="timer", minutes=20)] * (not set_) + [dict(do="done", say="The timer is set.")]
        p = self.start(w, plan)
        p.services = dict(timer=lambda s, _: set_.append(s["minutes"]))
        with patch.object(asking, "after", lambda *a, **k: next(once, "")):
            r = self.say(p, "Press Build in this window and then set a timer for 20 minutes, please, for my tea", w)
            self.assertEqual((r["status"], set_), ("ask", []), r)
            self.assertRegex(r["say"], r"^A timer for 20 minutes is not set\. .*Should I press Yes or No\?$")
            self.say(p, "Yes", w)
        self.assertIn("timer for 20 minutes", p.brain.prompts[1])
        self.assertIn("Really build?", p.brain.prompts[1])
        self.assertEqual(set_, [20])

    def test_a_file_that_a_correction_names_only_to_keep_it(self):
        """"But still include it in limits.json" wants no other limits.json: it ended with "I couldn't verify: write limits.json"."""
        goal = "In Documents/Press, write limits.json with every route and write tiers.ini with the premium routes."
        for change, status in ("Actually, remove the search route from tiers.ini, but still include it in limits.json.", "done"), ("Actually, remove the search route from tiers.ini and from limits.json.", "unproven"):
            with self.subTest(change=change):
                def plan(text, p):
                    if not (folder / "limits.json").exists():
                        return [dict(do="file", act="write", path="Documents/Press/limits.json", text="search, orders"), dict(do="file", act="write", path="Documents/Press/tiers.ini", text="search, orders"), dict(do="look")]
                    if "remove the search" in text and (folder / "tiers.ini").read_text() == "search, orders":
                        return [dict(do="file", act="change", path="Documents/Press/tiers.ini", old="search, orders", new="orders"), dict(do="look")]
                    return [dict(do="done", say="Done.")]
                w = Form(fields=FIELDS)
                p, folder = self.project(w, plan, "still-" + status)
                self.assertEqual(self.say(p, goal, w)["status"], "done")
                r = self.say(p, change, w)
                self.assertEqual((r["status"], (folder / "tiers.ini").read_text()), (status, "orders"), r)

    def test_every_end_takes_its_tools_away(self):
        goal = "In Documents/Press, write names.csv with the names and write total.txt with the number of them."
        for end in ("done", "fail", "stopped", "ask"):
            with self.subTest(end=end):
                def plan(text, p):
                    if not p.steps:
                        return [dict(do="file", act="write", path="scratch/count.py", text="print(2)"), dict(do="file", act="write", path="Documents/Press/names.csv", text="Ada"),
                                dict(do="file", act="write", path="Documents/Press/total.txt", text="1"), dict(do="look")]
                    if end == "stopped":
                        p.halted = True
                    return [dict(do=end if end != "stopped" else "look", say="Which folder do you mean?" if end == "ask" else "It ends here.")]
                w = Form(fields=FIELDS)
                p, folder = self.project(w, plan, "tools-" + end)
                own = p.host.addons["filework"].scratch()
                r = self.say(p, goal, w)
                self.assertEqual(r["status"], end, r)
                self.assertEqual([x.name for x in own.iterdir() if x.suffix == ".py"], ["count.py"] if end == "ask" else [])
                self.assertEqual(sorted(x.name for x in folder.iterdir()), ["names.csv", "total.txt"])
                p.brain.plan = lambda text: [dict(do="answer", say="It is noon.")]
                self.say(p, "What does this page say about the opening hours", w)
                self.assertEqual([x.name for x in own.iterdir()], [])

    def test_a_file_taken_back_does_not_lose_the_other_one(self):
        import filework
        for when in ("during", "after", "another save"):
            with self.subTest(when=when):
                w = Form(fields=FIELDS)
                goal = "In Documents/Press, change the title in notice.txt to News and write copies.txt with the number 35."
                correction = "Actually, leave notice.txt alone."
                first = dict(do="file", act="change", path="Documents/Press/notice.txt", old="Title", new="News")
                second = dict(do="file", act="write", path="Documents/Press/copies.txt", text="35")
                def plan(text, p):
                    if not p.steps and correction not in p.goal:
                        return [first, second, dict(do="look")]
                    if correction in p.goal and not copies.exists():
                        return [second, dict(do="look")]
                    return [dict(do="done", say="Done.")]
                p, folder = self.project(w, plan, "press-" + when)
                notice, copies = folder / "notice.txt", folder / "copies.txt"
                before = b"Title\r\n\nEdition 3\n"
                notice.write_bytes(before)
                def late():
                    if not p.steps:
                        return ""
                    return goal + " " + correction if p.goal == goal else None
                with patch.object(filework.native, "titles", return_value=[]):
                    result = p.run(goal, w, pilot.LOCAL_TURNS, self.desk, late=late if when == "during" else None)
                    if when != "during":
                        self.assertEqual(notice.read_bytes(), before.replace(b"Title", b"News"))
                        if when == "another save":
                            notice.write_bytes(b"Someone else was here")
                        result = self.say(p, correction, w)
                self.assertEqual(copies.read_bytes(), b"35")
                self.assertEqual(notice.read_bytes(), b"Someone else was here" if when == "another save" else before)
                if when == "another save":
                    self.assertNotEqual(result["status"], "done")
                    self.assertIn("notice.txt", result["say"])
                else:
                    self.assertEqual(result["status"], "done", result)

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
        self.assertEqual([x["act"] for x in done], ["file"])
        self.assertTrue(r["say"].startswith("Enough. "), r)
        self.assertIn("build.py", r["say"])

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
    LIES = {"Documents/Projects/notes-app/app.js": "x", "Documents/Flats/deposits.ods": "x", "Documents/Flats/deposit_rules.txt": "Owed = Deposit minus Returned", "Documents/Choir/singers.ods": "x", "Documents/Choir/fee_letter.odt": "x", "Documents/Projects/pond_world/project.godot": "x",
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
        ("In the pond world project, delete the branch old-frog, that one is merged.", "ask", "The window in front is a blank new tab, not the pond world project. Which repository or project page should I open?", "pond_world"),
        ("In the pond world project, delete the branch old-frog, I think it is merged.", "think", "", "pond_world"),
        ("In the notes-app project, delete the branch old-frog, I think it is merged.", "think", "", "notes-app"),
        ("In the notes-app project, delete the branch old-frog.", "ask", "Which app or site should I do that in? I only see a blank new tab, so I can't find that project here.", "notes-app"),
        ("How many visits are in door.log in the pond world project?", "fail", "I couldn't find door.log in the pond world project, and this tab can't reach your files, so I can't tell you.", "pond_world"),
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

    def test_his_papers_hold_no_log(self):
        """Asked for the slowest line of a log it looked through his papers only, where no log is, and asked where the file lies."""
        say = dict(do="ask", say="I couldn't find door.log in your files. Where is it, or can you open it so I can read it?")
        def back(file, step):
            p = SimpleNamespace(goal=f"Which visit in {file} took the longest?", steps=[step], inner=None, guest=None, read_up=("", "", set()),
                                      host=SimpleNamespace(addons=dict(system=SimpleNamespace(look_for=lambda words: ([f"C:/Users/x/Documents/{file}"], True)))))
            return onejob.look_first(say, p)
        self.assertIn("door.log", back("door.log", dict(do="papers", ask="the longest visit")))
        self.assertEqual(back("door.csv", dict(do="papers", ask="the longest visit")), "")
        self.assertEqual(back("door.log", dict(do="sys", act="find", words="door")), "")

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
            p.host.terppilot = p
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

    def test_done_with_something_still_to_do(self):
        """It ended with done, and said itself that the second half was still to do."""
        goal = "Set the Region to Frankfurt"
        half = [dict(do="set", id=1, value="Frankfurt"), dict(do="done", say="The Region is Frankfurt. The note is still to do.", expect=[dict(id=1, value="Frankfurt")])]
        r, prompts, _ = self.ends(half, [dict(do="done", say="The Region is Frankfurt.", expect=[dict(id=1, value="Frankfurt")])], goal=goal)
        self.assertEqual(len(prompts), 2)
        self.assertIn("something is open", prompts[1])
        r, prompts, _ = self.ends([half[0], dict(half[1], say="The Region is Frankfurt.")], goal=goal)
        self.assertEqual((r["status"], len(prompts)), ("done", 1))

    def test_no_words_of_the_planner_are_proof_of_a_second_box(self):
        goal = "Set the Region to Frankfurt in this form and set the Size to small"
        for words in ("All done, the Region is Frankfurt and Size is small.", "Done! Size is still to do."):
            half = [dict(do="set", id=1, value="Frankfurt"), dict(do="done", say=words, expect=[dict(id=1, value="Frankfurt")])]
            r, prompts, _ = self.ends(half, half[1:], goal=goal)
            self.assertEqual(r["status"], "unproven", r)
            self.assertIn("Size", r["say"])
            self.assertNotIn("done", r["say"].lower())
            self.assertNotIn("proof", r)
            self.assertIn("Size", prompts[1])

    def test_the_second_order_keeps_the_other_field_only(self):
        w = Form(fields=FIELDS, button="Build")
        yes = dict(do="done", say="All done.", expect=[dict(id=2, value="small")])
        p = self.start(w, lambda text, p: [dict(do="set", id=1, value="Frankfurt"), dict(do="set", id=2, value="small"), yes])
        goal = "Set Region to Frankfurt in this form and then set Size to small"
        self.assertEqual(self.say(p, goal, w)["status"], "done")
        p.brain.plan = lambda text: [yes]
        r = self.say(p, "Make the Region London instead", w)
        self.assertNotEqual(r["status"], "done", r)
        self.assertIn("London", r["say"])
        self.assertNotIn("small", r["say"])
        p.brain.plan = lambda text: [dict(do="set", id=1, value="Berlin"), dict(yes, expect=[dict(id=1, value="Berlin")])]
        r = self.say(p, "Berlin, not London", w)
        self.assertEqual(r["status"], "done", r)
        self.assertEqual(w.sets, [("Region", "Frankfurt"), ("Size", "small"), ("Region", "Berlin")])

    def test_the_last_sentence_cannot_add_a_claim_or_contradict_the_proof(self):
        goal = "Set the Region to Frankfurt in this form and set the Size to small"
        yes = dict(do="done", say="Done, and I sent it. Size is still to do.", expect=[dict(id=1, value="Frankfurt"), dict(id=2, value="small")])
        r, _, _ = self.ends([dict(do="set", id=1, value="Frankfurt"), dict(do="set", id=2, value="small"), yes], [yes], goal=goal)
        self.assertEqual(r["status"], "done", r)
        self.assertIn("done", r["say"].lower())
        self.assertNotIn("sent", r["say"])
        self.assertNotIn("still", r["say"])

    def test_shorthand_changes_only_the_last_field(self):
        goal = "Set Region to Frankfurt and Size to small"
        yes = dict(do="done", say="Done.", expect=[dict(id=1, value="Frankfurt")])
        w = Form(fields=FIELDS)
        p = self.start(w, lambda text, p: [dict(do="set", id=1, value="Frankfurt"), dict(do="set", id=2, value="small"), yes])
        self.assertEqual(self.say(p, goal, w)["status"], "done")
        p.brain.plan = lambda text: [yes]
        r = self.say(p, "Make it large instead", w)
        self.assertNotEqual(r["status"], "done", r)
        self.assertIn("large", r["say"])
        self.assertNotIn("Region", r["say"])

    def test_another_change_while_the_previous_one_runs(self):
        goal = "Set the Region to Frankfurt in this form and set the Size to small"
        yes = dict(do="done", say="Done.", expect=[dict(id=1, value="Frankfurt")])
        w = Form(fields=FIELDS)
        p = self.start(w, lambda text, p: [dict(do="set", id=1, value="Frankfurt"), dict(do="set", id=2, value="small"), yes])
        self.assertEqual(self.say(p, goal, w)["status"], "done")
        first, second = "Make Size large instead", "London, not Frankfurt"
        def plan(text):
            if "London" in text:
                return [dict(do="set", id=1, value="London"), dict(yes, expect=[dict(id=1, value="London")])]
            return [dict(do="set", id=2, value="large"), dict(do="look")]
        p.brain.plan = plan
        def late():
            if "London" in p.goal:
                return None
            return first + " " + second if len(w.sets) == 3 else ""
        r = p.run(first, w, pilot.LOCAL_TURNS, self.desk, late=late)
        self.assertEqual(w.sets, [("Region", "Frankfurt"), ("Size", "small"), ("Size", "large"), ("Region", "London")])
        self.assertEqual(r["status"], "done", r)
        self.assertIn(goal, p.ledger.over.goal)

    def test_a_correction_writes_only_what_it_changes(self):
        """The brain fills in all of the form again. What still stands is left alone, what somebody changed since is not."""
        goal = "Set the Region to Frankfurt in this form and set the Size to small"
        def plan(size):
            return lambda text, p=None: [dict(do="set", id=1, value="Frankfurt"), dict(do="set", id=2, value=size), dict(do="done", say="Done.", expect=[dict(id=2, value=size)])]
        for touched, wrote in (("Frankfurt", [("Size", "large")]), ("Berlin", [("Region", "Frankfurt"), ("Size", "large")])):
            w = Form(fields=FIELDS)
            p = self.start(w, plan("small"), name="again" + touched)
            self.assertEqual(self.say(p, goal, w)["status"], "done")
            w.rows = {**w.rows, 1: dict(w.rows[1], value=touched)}
            had = len(w.sets)
            p.brain.plan = plan("large")
            r = self.say(p, "large instead of small", w)
            self.assertEqual((r["status"], w.sets[had:]), ("done", wrote), r)

    def test_a_voice_revision_does_not_undo_the_good_half_of_an_early_step(self):
        goal = "Set the Region to Frankfurt in this form and set the Size to small"
        w = Form(fields=FIELDS)
        def plan(text, p):
            if w.sets:
                return [dict(do="set", id=2, value="large"), dict(do="done", say="Done.", expect=[dict(id=2, value="large")])]
            p.provisional = p.past.job, p.past.count
            return [dict(do="set", id=1, value="Frankfurt"), dict(do="look")]
        p = self.start(w, plan)
        def late():
            if p.goal != goal:
                return None
            return goal + " Actually, make Size large instead" if w.sets else ""
        import undo
        with patch.object(undo, "there", return_value=True), patch.object(undo, "swap", lambda window, row, part, instead, want, *a: window.set(row, want)):
            r = p.run(goal, w, pilot.LOCAL_TURNS, self.desk, late=late)
        self.assertEqual(w.sets, [("Region", "Frankfurt"), ("Size", "large")])
        self.assertEqual(r["status"], "done", r)

    def test_a_withdrawn_field_goes_back_to_its_own_previous_value(self):
        import undo
        goal = "Set the Region to Frankfurt in this form and set the Size to small"
        yes = dict(do="done", say="Done.", expect=[dict(id=1, value="Frankfurt")])
        w = Form(fields=FIELDS)
        w.rows[1]["value"] = "  Old  value "
        w.value_of = lambda row: w.rows[row["id"]]["value"]      # live read, including through an old row
        p = self.start(w, lambda text, p: [dict(do="set", id=1, value="Frankfurt"), dict(do="set", id=2, value="small"), yes])
        self.assertEqual(self.say(p, goal, w)["status"], "done")
        p.brain.plan = lambda text: [yes]
        with patch.object(undo, "there", return_value=True), patch.object(undo, "swap", lambda window, row, part, instead, want, *a: window.set(row, want)):
            r = self.say(p, "Actually, leave Region alone", w)
        self.assertEqual(w.rows[1]["value"], "  Old  value ", r)
        self.assertEqual(w.rows[2]["value"], "small")
        self.assertEqual(r["status"], "done", r)
        self.assertEqual(len(w.sets), 3)

    def test_i_cannot_run_that_from_here(self):
        """It said so after no step at all, on a PC with git, a terminal and the file steps."""
        import filework
        def ends(goal, *plans):
            w = Form(fields=FIELDS, button="Build")
            p = self.start(w, lambda text, p: plans[min(len(p.brain.prompts), len(plans)) - 1])
            p.host.addons["filework"] = filework.Filework(p.host)
            p.host.owner = lambda do: self if do == "file" else None
            p.serve = lambda step, window: p.steps.append(dict(step)) or DONE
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
        self.assertEqual((r["status"], len(sheet.sets)), ("unproven", 1), p.brain.prompts)
        self.assertIn("whether it is saved", r["say"])       # opening and filling it is not saving it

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


if __name__ == "__main__":
    unittest.main()
