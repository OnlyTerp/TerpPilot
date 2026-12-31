"""Which files did he change today? What was unpacked, copied or only opened today was not changed today, and the number that is told is the number of the list.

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

    def test_delete_reports_the_verified_name_without_waiting_for_the_window(self):
        with patch.object(system.pointing, "check", lambda *a: None):
            for order, last in (("Delete the budget file", True), ("Delete budget.csv and show my notes", False),
                                ("Delete budget.csv and notes.txt", False), ("Delete the notes file", False)):
                _, s = self.find(order, words="budget")
                s.host.order = order
                sent = []
                s.delete_files = lambda step, paths: sent.extend(paths)
                result = s.do_file(dict(n=1, how="delete"), None)
                self.assertEqual([Path(x) for x in sent], [self.docs / "budget.csv"])
                self.assertEqual(result, "budget.csv is in the Recycle Bin.")
                self.assertEqual(result.final, last, order)
                def missing(step, paths):
                    raise system.Trouble("I cannot see it in the Recycle Bin")
                s.delete_files = missing
                self.assertRaises(system.Trouble, s.do_file, dict(n=1, how="delete"), None)

    def test_project_miss_needs_one_exact_file_and_no_named_folder(self):
        import bugmate, projectwork, small
        _, s = self.find("Delete the budget file", words="budget")
        s.host.order = s.host.terppilot.goal
        s.host.addons = dict(system=s)
        part = projectwork.Projectwork(s.host)
        part.front = lambda w: str(self.docs / "kit")
        sent = []
        s.delete_files = lambda step, paths: sent.extend(paths)
        with patch.object(bugmate, 'local_folder', return_value=True), patch.object(projectwork.playtest, 'linked', os.path.islink):
            result = part.serve(dict(do="project", act="delete", files=["budget"]), None)
            self.assertEqual([Path(p) for p in sent], [self.docs / "budget.csv"])
            self.assertEqual(result, "budget.csv is in the Recycle Bin.")
            self.assertTrue(result.final)
            sent.clear()
            for text in ("Delete budget in this project", "Delete the notes file", "Delete budget, then open notes"):
                s.host.order = s.host.terppilot.goal = text
                self.assertRaises(system.Trouble, part.serve, dict(do="project", act="delete", files=["budget"]), None)
            s.host.order = s.host.terppilot.goal = "Delete the budget file"
            many = [(str(self.docs / name), 1, 1) for name in ("budget.csv", "budget.xlsx")]
            with patch.object(s.files, "find", return_value=(many, 2, [])):
                self.assertRaises(small.Which, part.serve, dict(do="project", act="delete", files=["budget"]), None)
            self.assertEqual(sent, [])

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


if __name__ == "__main__":
    unittest.main()
