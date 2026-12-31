"""When his order means a file, what was filled in ends in that file: the brain is told once, and if it does not do it the program saves it itself, with the card that this step has.

    python lab/keptfile_test.py

Twenty made cases. Real files in a folder of its own; Excel, LibreOffice and the brain are made up. No window, no model, no network.
"""
from here import LAB, ROOT, SCRATCH
import contextlib
import os
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path[:0] = [ROOT, LAB]
import asking
import bars
import exactfile
import files_kept
import office
import pc
import undo


class Kept(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=SCRATCH, ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.at = Path(folder.name).resolve()
        for name, stand in (("usual", lambda: [str(self.at)]), ("lately", lambda name: [])):
            p = patch.object(files_kept, name, stand)
            p.start()
            self.addCleanup(p.stop)

    def job(self, goal, title="Untitled 1 \u2014 LibreOffice Calc", file=None, sheet=True, steps=(dict(do="cells", put=[["a", 1]], at="A1"),), app="LibreOffice", age=60):
        """A job that has filled something into this window and wants to end. file: the one that is open there, None for a new one."""
        path = file and self.at / file
        if path:
            path.write_text("old")
            os.utime(path, (time.time() - age,) * 2)
        front = types.SimpleNamespace(on_disk=lambda: path, app=app, **(dict(sheet=1) if sheet else dict(text=list)))
        window = types.SimpleNamespace(at=dict(window_id=1, pid=2), app="soffice.bin")
        part = types.SimpleNamespace(fits=lambda w: True, ask=lambda w, f, *a: f(front))
        me = types.SimpleNamespace(goal=goal, order=goal, guest=None, window=window, steps=list(steps), saves={}, fetched={}, bars=bars.Bars(), host=types.SimpleNamespace(office=part), kept_off=set(), served=[])
        me.serve = lambda step, w: me.served.append(step)
        me.asked_by = asking.Watch.__new__(asking.Watch)
        me.asked_by.owes, me.asked_by.kept, me.asked_by.wall = False, False, time.time() - 5
        self.title = title
        return me

    def last(self, me):
        with patch("native.title", lambda h: self.title):
            return asking.last(me)

    def saves(self, goal, step, **how):
        """The brain hears it once; it ends again all the same, and it is done here."""
        me = self.job(goal, **how)
        self.assertIn("not finished", self.last(me))
        self.assertEqual(me.served, [])
        self.assertEqual((self.last(me), me.served), ("", [step]))
        self.assertEqual((self.last(me), len(me.served)), ("", 1))

    def leaves(self, goal, **how):
        me = self.job(goal, **how)
        self.assertEqual((self.last(me), self.last(me), me.served), ("", "", []))

    def test_01_a_new_table_under_a_name(self): self.saves("Put the three costs into a new table and save it as costs.ods", dict(do="write", file="costs.ods"))
    def test_02_without_the_word_save(self): self.saves("Make a table called budget.xlsx with rent and food", dict(do="write", file="budget.xlsx"))
    def test_03_in_a_folder_that_he_names(self): self.saves("Create guests.ods in the Party folder with these four names", dict(do="write", file="guests.ods", **{"in": "Party"}))
    def test_04_on_the_desktop(self): self.saves("Write the names into a table and save it as guests.ods on the desktop", dict(do="write", file="guests.ods", **{"in": "desktop"}))
    def test_05_a_name_without_an_ending(self): self.saves("Type the three costs into a sheet and save it as March costs", dict(do="write", file="March costs.ods"))
    def test_06_the_ending_of_excel(self): self.saves("Type the three costs into a sheet and call it March costs, then save it", dict(do="write", file="March costs.xlsx"), app="Excel", title="Book1 - Excel")
    def test_07_a_letter(self): self.saves("Write a short thank you note and save it as thanks.odt", dict(do="write", file="thanks.odt"), sheet=False, steps=[dict(do="doc", add="Thank you.")])
    def test_08_an_open_file_that_he_wants_saved(self): self.saves("Set B2 to 5 and save it", dict(do="cells", save=True), title="plan.ods \u2014 LibreOffice Calc", file="plan.ods")
    def test_09_an_open_file_that_his_order_names(self): self.saves("Add a row for Ann to team.xlsx", dict(do="cells", save=True), title="team.xlsx \u2014 LibreOffice Calc", file="team.xlsx")
    def test_10_excel_hides_the_ending(self): self.saves("Add a row for Ann to team.xlsx", dict(do="cells", save=True), title="team - Excel", file="team.xlsx", app="Excel")

    def test_11_no_file_is_meant(self): self.leaves("Put the three costs into this table")
    def test_12_he_does_not_want_it_saved(self): self.leaves("Add a row for Ann to team.xlsx but don't save it", title="team.xlsx \u2014 LibreOffice Calc", file="team.xlsx")
    def test_13_only_a_trial(self): self.leaves("Just to try it, set the rent in team.xlsx to 5", title="team.xlsx \u2014 LibreOffice Calc", file="team.xlsx")
    def test_14_another_file_is_in_front(self): self.leaves("Take the names from team.xlsx and write names.txt", title="team.xlsx \u2014 LibreOffice Calc", file="team.xlsx")
    def test_15_the_file_that_his_order_changes(self):
        """GymKeeperTwo: "Update rooms_2024 so ...", the cell was right and the file was not saved, "because you did not ask me to save"."""
        for goal, name in (("Update rent.xlsx, B4 has to be 950. Actually, make it 980.", "rent.xlsx"), ("Correct the rent in budget.ods to 950", "budget.ods"), ("Fix the name in guests.xlsx, it is Anne", "guests.xlsx"), ("Update rooms_2024 so Ann has room 5 and Ben room 7", "rooms_2024.xlsx"),
                           ("Update rooms 2024 so that Ann has room 5. No, room 6.", "rooms_2024.xlsx"), ("Bring stock.xlsx up to date, mugs are 12 now", "stock.xlsx"), ("In rent.xlsx the March value should be 980", "rent.xlsx"), ("Remove Ann from guests.xlsx", "guests.xlsx"),
                           ("Update the budget sheet, the rent is 980", "budget.xlsx"), ("Update rent.xlsx with the values from may.xlsx", "rent.xlsx"), ("Swap Ann and Ben in room-plan.ods, then write done.txt", "room-plan.ods")):
            self.assertTrue(files_kept.ordered(goal, f"C:/x/{name}"), goal)
        for goal, name in (("Update the total in the open sheet", "rent.xlsx"), ("Set the rent to 980", "rent.xlsx"), ("Update rent.xlsx but don't save it", "rent.xlsx"), ("Look at rent.xlsx and tell me the total", "rent.xlsx"), ("Update rent.xlsx with the values from may.xlsx", "may.xlsx"),
                           ("Compare rent.xlsx with may.xlsx", "rent.xlsx"), ("Correct the total and mail offer.docx to Ann", "offer.docx"), ("Update plan.xlsx and leave rent.xlsx alone", "rent.xlsx"), ("What should be in rent.xlsx?", "rent.xlsx"), ("Put the sum of rooms_2024 into total.txt", "rooms_2024.xlsx"),
                           ("Copy the numbers in rent.xlsx into plan.xlsx", "rent.xlsx"), ("Change B4 to 980", "Untitled 1.ods"), ("Just to try it, put 5 into B2 in rent.xlsx", "rent.xlsx")):
            self.assertFalse(files_kept.ordered(goal, f"C:/x/{name}"), goal)
        self.saves("Update rooms_2024 so Ann has room 5. No, room 6.", dict(do="cells", save=True), title="rooms_2024.xlsx \u2014 LibreOffice Calc", file="rooms_2024.xlsx")

    def test_15_it_is_there_already(self):
        me = self.job("Put the three costs into a new table and save it as costs.ods")
        (self.at / "costs.ods").write_text("x")
        self.assertEqual((self.last(me), me.served), ("", []))
    def test_16_only_read_and_counted(self): self.leaves("How much is open in team.xlsx", title="team.xlsx \u2014 LibreOffice Calc", file="team.xlsx", steps=[dict(do="cells", tally=dict(sum="Amount")), dict(do="cells", read="A1:B9")])

    # ---- the saving itself
    def excel(self, goal, path, yes=True, writer=None, fetched=None):
        """office.Office over a workbook that is open: (what was stored, the cards)."""
        stored, cards, past = [], [], undo.Past()
        past.begin()
        me = types.SimpleNamespace(goal=goal, order=goal, fetched=fetched if fetched is not None else {}, bars=bars.Bars(), guest=None, window=None, steps=[], saves={}, past=past, halted=False, check=lambda: None, kept_off=set(), may_save=set(), job_wall=9)
        o = object.__new__(office.Office)
        o.host = types.SimpleNamespace(terppilot=me, exactfile=writer, approve=lambda what, item="", **k: cards.append(what) or yes)
        o.made, o.count, o.line, o.last, o.goal, o.fits = set(), iter(range(9)), None, "", lambda: goal, lambda w: True
        doc = types.SimpleNamespace(Saved=True)
        app = types.SimpleNamespace(on_disk=lambda: path, doc=doc, book=None, sheet=1, store=lambda: (stored.append(1), path.write_text(f"new {len(stored)} {time.time()}"), path.name)[2], title=lambda: "S", app="Excel")
        o.ask = lambda w, work, *a, **k: work(app)
        if writer:
            writer.host = o.host
            o.own(app, True)            # the change before it: whose file is it
            doc.Saved = False
        w = types.SimpleNamespace(at=dict(window_id=1, pid=2), app="EXCEL.EXE", title=f"{path.name} - Excel", rows={})
        with patch.object(office.native, "kind", lambda h: "XLMAIN"), contextlib.suppress(pc.Trouble, pc.Declined):
            o.serve(dict(do="cells", save=True), w)
        return len(stored), cards

    def test_17_a_file_of_his_is_saved_after_one_yes(self):
        path = self.at / "team.xlsx"
        path.write_text("old")
        self.assertEqual(self.excel("Add a row for Ann to team.xlsx", path), (1, ["Save team.xlsx"]))
        self.assertEqual(self.excel("Add a row for Ann to team.xlsx", path, yes=False), (0, ["Save team.xlsx"]))

    def test_18_one_that_he_does_not_name_is_left_alone(self):
        path = self.at / "team.xlsx"
        path.write_text("old")
        self.assertEqual(self.excel("Add a row for Ann", path), (0, []))
        self.assertEqual(self.excel("Add a row for Ann to team.xlsx but do not save it", path), (0, []))

    def test_19_a_change_that_he_wants_a_minute_later(self):
        path, writer = self.at / "costs.xlsx", exactfile.Exactfile(types.SimpleNamespace(terppilot=types.SimpleNamespace(job_wall=1, goal="")))
        path.write_text("made for him")
        writer.keep_mark(path)
        job, mark, at = writer.mine[os.path.normcase(path)]
        writer.mine[os.path.normcase(path)] = job, mark, at - 600
        self.assertEqual(self.excel("Set the rent to 950", path, writer=writer), (1, ["Save costs.xlsx"]))
        self.assertTrue(writer.as_left(path))           # and the next change is saved as well
        path.write_text("he wrote into it")
        self.assertEqual(self.excel("Set the rent to 960", path, writer=writer), (0, []))

    def test_20_what_the_job_saved_under_a_name_is_known_as_its_own(self):
        cards, me = [], types.SimpleNamespace(goal="Save it as costs.ods", order="Save it as costs.ods", check=lambda: None, job_wall=1, past=undo.Past(), talk=())
        me.past.begin()
        host = types.SimpleNamespace(terppilot=me, said="Save it as costs.ods", approve=lambda *a, **k: cards.append(a) or True)
        host.office = types.SimpleNamespace(fits=lambda w: True, ask=lambda w, f, *a: ("", False) if getattr(f, "begun", None) is None else (self.at / "costs.ods").write_text("new"))
        writer = exactfile.Exactfile(host)
        writer.where = lambda name: self.at
        with patch.object(files_kept, "judge", lambda *a: ""), patch.object(exactfile.native, "title", lambda h: "Untitled 1"):
            writer.other({}, types.SimpleNamespace(at=dict(window_id=1, pid=2)), "", "costs.ods", "ods")
        self.assertTrue(writer.still_mine(self.at / "costs.ods"))


if __name__ == "__main__":
    unittest.main()
