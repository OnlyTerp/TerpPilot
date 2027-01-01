"""Which files did he change today? What was unpacked, copied or only opened today was not changed today, and the number that is told is the number of the list.
And the newest file is the one that changed last, whatever order the names on the screen have.

    python lab/changed_files_test.py        real files in a folder of its own. No window, no model
"""
from here import ROOT, SCRATCH
import os, shutil, sys, time, unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path[:0] = [ROOT]
import system

HOME = Path(SCRATCH) / "changed_files"
LOCAL = datetime.now()
TODAY = min(LOCAL - timedelta(minutes=2), LOCAL)
NOON = LOCAL.replace(hour=12, minute=0, second=0, microsecond=0)


class Changed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        shutil.rmtree(HOME, ignore_errors=True)
        cls.docs = HOME / "Documents"
        (cls.docs / "kit" / "old").mkdir(parents=True)          # these folders were made today, and are no files
        for n in range(17):                     # out of a zip a moment ago, written long before
            cls.put(f"kit/page {n:02}.txt", NOON - timedelta(days=3 + n))
        for name in ("budget.csv", "notes.txt"):
            cls.put(name, TODAY)
        cls.put("Browser.lnk", TODAY)          # an update of the browser wrote its shortcut anew
        recent = HOME / "Recent"
        recent.mkdir()
        (recent / "page 03.txt.lnk").write_bytes(b"")          # and one of the old ones he has only opened
        cls.files = system.Files({"documents": [cls.docs]}, wait=0, used=recent)
        cls.files.ask = lambda query: []
        cls.files.ready[str(cls.docs)].wait(5)

    @classmethod
    def tearDownClass(cls):
        cls.files.close()

    @classmethod
    def put(cls, name, when):
        path = cls.docs / name
        path.write_text(name, "utf-8")
        os.utime(path, (when.timestamp(),) * 2)

    def find(self, said, **step):
        s = system.System.__new__(system.System)
        s.files, s.found, s.every, s.fresh = self.files, [], [], 0
        s.host = Fake(said=said, terppilot=Fake(goal=said, halted=False))
        try:
            return s.do_find(dict(do="sys", act="find", **step), None), s
        except system.Trouble as e:
            return str(e), s

    def test_only_what_he_changed(self):
        for said in ("Which files did I change today?", "How many files in my documents were modified today?", "show me the files I edited today", "what have I worked on today", "list everything I've updated today", "which files have I edited and saved today"):
            told, s = self.find(said, when="today", **{"in": "documents"})
            self.assertEqual({Path(p).name for p in s.every}, {"budget.csv", "notes.txt"}, said)
            self.assertTrue(told.startswith("Found 2."), told)

    def test_in_other_languages(self):
        for said in ("Welche Dateien habe ich heute geändert?", "Quels fichiers ai-je modifiés aujourd'hui ?", "¿Qué archivos he cambiado hoy?", "Que arquivos foram alterados hoje?"):
            told, _ = self.find(said, when="today")
            self.assertTrue(told.startswith("Found 2."), (said, told))

    def test_new_here_is_still_new_here(self):
        for said in ("what did I download today", "what is new or changed in my documents today", "find today's files", "find the file I got today and change its name"):
            self.assertEqual(len(self.find(said, when="today")[1].every), 20, said)

    def test_two_searches_in_one_answer_count_on(self):
        """Both said "file 1" once, and the text for a banner was opened in place of its picture."""
        first, _ = self.find("", words="budget")
        self.assertTrue(first.startswith("Found it: budget.csv"), first)
        s = system.System.__new__(system.System)
        s.files, s.found, s.every, s.fresh, answer = self.files, [], [], 0, object()
        s.host = Fake(said="", terppilot=Fake(goal="", halted=False, posed=answer))
        look = lambda name: s.do_find(dict(do="sys", act="find", words=name), None)
        look("budget")
        self.assertTrue(look("notes").startswith("Found it, file 2: notes.txt"))
        self.assertEqual([Path(p).name for p in s.found], ["notes.txt"])            # a step of the same answer means what was found just now
        s.host.terppilot.posed = object()       # it has read both now
        opened, s.open = [], lambda path, by=None: opened.append(Path(path).name)
        s.host.at = None
        with patch.object(system.pointing, "check", lambda *a: None):
            s.do_file(dict(n=1), None)
            s.do_file(dict(n=2), None)
        self.assertEqual(opened, ["budget.csv", "notes.txt"])
        self.assertTrue(look("budget").startswith("Found it: budget.csv"))           # a later answer begins again

    def test_the_number_is_the_list(self):
        told, s = self.find("find today's files", when="today")
        self.assertIn("Found 20, the newest 5:", told)
        self.assertEqual(sum(f"{n}. " in told for n in range(1, 20)), 5, told)

    def test_yesterday(self):
        self.put("letter.txt", NOON - timedelta(days=1))
        time.sleep(.3)
        told, s = self.find("which files did I change yesterday", when="yesterday")
        self.assertEqual([Path(p).name for p in s.every], ["letter.txt"])
        self.assertIn("yesterday at 12:00 PM", told)

    ORDER = [f"page {n:02}.txt" for n in range(17)]          # by the day of their last change; they all came here at one moment

    def test_the_newest_is_what_changed_last(self):
        for step in (dict(), dict(kind="document")):
            _, s = self.find("List the files I saved most recently, wherever they are", **step)
            names = [Path(p).name for p in s.every]
            self.assertEqual(set(names[:2]), {"budget.csv", "notes.txt"} if not step else {"notes.txt", names[1]}, step)
            self.assertEqual([x for x in names if x.startswith("page")], self.ORDER, step)

    def recent(self, said, **step):
        s = system.System.__new__(system.System)
        s.files, s.found, s.every, s.fresh = self.files, [], [], 0
        s.host = Fake(said=said, terppilot=Fake(goal=said, halted=False, steps=[]))
        return s.do_recent(dict(do="sys", act="recent", **step), None), s

    def test_recent_without_a_folder_goes_through_all(self):
        for step in (dict(), {"in": "everywhere"}, dict(kind="file", n=7)):
            told, s = self.recent("what are my newest files", **step)
            self.assertIn("all of them together", told)
            self.assertEqual([Path(p).name for p in s.every if "page" in p], self.ORDER)
            self.assertEqual(sum(f"{n}. " in told for n in range(1, 20)), step.get("n", 5), told)

    def test_the_folder_that_happens_to_be_open(self):
        kit = self.docs / "kit"
        with patch.object(system.System, "recent_here", return_value=(1, kit)), patch.object(system.System, "recent_window", side_effect=system.Trouble("this folder")):
            for said, one in (("Bring up the last thing I saved", False), ("Can you pull up the last five files I modified?", False), ("what are the newest files here", True), ("newest in this folder", True), ("what is new in kit", True)):
                for where in ("this", "kit"):
                    if one:
                        with self.assertRaisesRegex(system.Trouble, "this folder"):
                            self.recent(said, **{"in": where})
                    else:
                        self.assertIn("all of them together", self.recent(said, **{"in": where})[0], (said, where))
            with self.assertRaisesRegex(system.Trouble, "this folder"):          # another folder than the open one was the brain's reading of his words
                self.recent("what did I just put there", **{"in": "documents"})

    def test_a_name_read_off_the_screen_is_not_the_newest(self):
        with patch.object(system.carry, "seen", return_value=[(1, str(self.docs / "kit"), [])]):
            told, s = self.find("Bring up the last thing I saved", words="page 09", open=True)
            self.assertIn("did not say that name", told)
            self.assertEqual(s.every, [])
            s.found = s.every = [str(self.docs / "kit" / "page 09.txt")]          # found an hour ago, for another request
            with self.assertRaisesRegex(system.Trouble, "earlier request"):
                s.do_file(dict(do="sys", act="file", n=1, how="open"), None)
            for said in ("open the latest page 09", "open page 09"):
                self.assertIn("page 09.txt", self.find(said, words="page 09")[0], said)

    def test_a_new_line_is_nothing_that_arrived(self):
        for said in ("Open the newest file, write paid on Friday on a new line at the end and save it as Invoice paid.", "add a new row to the latest file", "give my newest file a new name"):
            _, s = self.recent(said)
            self.assertEqual([Path(p).name for p in s.every if "page" in p], self.ORDER, said)
        self.assertTrue(system.ARRIVED.search("what is new or changed in my documents today"))

    def test_a_folder_by_the_end_of_its_path(self):
        for name in ("kit/old", "Kit\\Old", "Documents/kit/old", "old"):
            self.assertEqual([Path(p) for p in self.files.where(name)], [self.docs / "kit" / "old"], name)
        for name in ("it/old", "kit/new"):
            with self.assertRaisesRegex(system.Trouble, "couldn't find the folder"):
                self.files.where(name)

    def test_an_older_list_is_not_offered_and_no_answer(self):
        _, s = self.recent("what are my newest files")
        s.kept, s.clip = dict(layouts={}), Fake(now=("nothing", 0))
        with patch.object(system.carry, "seen", return_value=[]):
            for said, hidden in (("What was the last thing I saved?", True), ("Open the document I changed just now.", True), ("open the second one", False), ("read me the first", False)):
                s.host.said = s.host.terppilot.goal = said
                self.assertEqual("Found files" not in s.around(), hidden, said)
                self.assertEqual(bool(s.undated(said, f"That is {Path(s.every[0]).name}.", [])), hidden, said)
            s.host.terppilot.steps = [dict(do="sys", act="recent")]
            s.host.said = s.host.terppilot.goal = "What was the last thing I saved?"
            self.assertIn("Found files", s.around())           # once this request has looked, the list is its own

    def test_what_is_new_elsewhere_is_no_question_of_dates(self):
        _, s = self.recent("what are my newest files")
        opened = []
        s.open = lambda path, app=None: opened.append(path)
        for said, his in (("What is new in my mail? Open the file from it", False), ("Read me the latest message and open that file", False), ("what's new on this page", False), ("open the last email", False),
                          ("What is new?", True), ("open the latest pdf", True), ("open the newest file from my mail", True), ("what\u2019s new in my downloads", True), ("the last file I got by mail", True)):
            s.host.said = s.host.terppilot.goal = said
            self.assertEqual(s.wants_newest(), his, said)
            opened.clear()
            if not his:
                s.do_file(dict(do="sys", act="file", n=1, how="open"), None)
                self.assertEqual(opened, s.every[:1], said)

    def test_three_files_are_three(self):
        _, s = self.recent("open my three newest files")
        opened = []
        s.open = lambda path, app=None: opened.append(path)
        s.host.terppilot.steps = [dict(do="sys", act="recent")]
        told = s.do_file(dict(do="sys", act="file", n=[1, 2, 3], how="open"), None)
        self.assertEqual(opened, s.every[:3])
        self.assertTrue(all(Path(p).name in told for p in opened), told)
        s.open = lambda path, app=None: opened.append(path) if path != s.every[1] else (_ for _ in ()).throw(system.Declined("the user said no, so it was not opened"))
        with self.assertRaisesRegex(system.Declined, "Opened before that: " + Path(s.every[0]).name):
            s.do_file(dict(do="sys", act="file", n=[1, 2, 3], how="open"), None)

    def test_an_answer_without_dates_is_no_answer(self):
        s = system.System.__new__(system.System)
        said, say = "What files were just saved here?", "The latest are page 00.txt and page 01.txt."
        for sort, steps, wrong in (("prop:System.ItemNameDisplay;", [], True), ("prop:System.DateModified;", [], True), ("prop:-System.DateModified;", [], False),
                                   ("prop:System.ItemNameDisplay;", [dict(do="click", id=3)], True), ("prop:System.ItemNameDisplay;", [dict(do="sys", act="recent")], False)):
            with patch.object(system.carry, "seen", return_value=[(1, str(self.docs / "kit"), [])]), patch.object(system.carry, "view", return_value=dict(sort=sort)):
                self.assertEqual(bool(s.undated(said, say, steps)), wrong, (sort, steps))
                self.assertEqual(bool(s.undated("What was the last thing I saved?", say, steps)), not any(x["do"] == "sys" for x in steps), (sort, steps))        # that is about all folders
                self.assertEqual(s.undated("is page 00 in here", "Yes, page 00.txt is there.", steps), "")
                self.assertEqual(s.undated("what is the latest iPhone", "The latest one came out in September.", steps), "")


if __name__ == "__main__":
    unittest.main()
