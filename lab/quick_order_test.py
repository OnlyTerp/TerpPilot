"""Three parts want the same short sentence. Who gets it: the open card, the list he just heard, a whole order in other words, the add-ons, and only then the brain.

    python lab/quick_order_test.py

The real Host.quick with the real pointing.py, daywords.py and door.py. No window, no model, no account."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import daywords
import host
import jobs
import pointing

BOTH = "Switch over to OBS Studio, please."          # a name on the list, and the order for the program


class Greedy:
    """An add-on that is certain about everything, and writes down that it was asked."""
    DO = {"greedy"}

    def __init__(self): self.heard = []

    def quick(self, text, window):
        self.heard.append(text)
        return dict(do="greedy")


class Order(unittest.TestCase):
    def setUp(self):
        self.pilot = Fake(guest=None, shy=False, open=False, past=Fake(job=0))
        self.host = host.Host.__new__(host.Host)
        self.host.s = Fake(pending=None, terppilot=self.pilot)
        self.pilot.host = self.host
        self.greedy = Greedy()
        self.host.addons = {}
        self.host.log = self.host.push = lambda *_, **kw: None
        self.host.desktop = Fake(has=lambda app: app in ("obs", "chrome", "notepad"))
        self.page = Fake(at={"window_id": 45, "pid": 99}, app="explorer.exe", url="")

    def ask(self, text):
        self.pilot.goal = text
        return self.host.quick(text, self.page)

    def windows(self):
        pointing.show(self.host, "windows", [((7, 1), "Notes"), ((8, 2), "OBS Studio")])

    def files(self, *names):
        self.host.addons["system"] = Fake(found=list(names), newer=lambda: None)
        pointing.files(self.host, list(names))

    def test_an_open_card_is_answered_by_nobody_here(self):
        self.windows()
        self.host.s.pending = {"what": "Send this?"}
        self.host.addons["greedy"] = self.greedy
        for text in (BOTH, "The second one", "Close the last one"):
            self.assertIsNone(self.ask(text), text)
        self.assertEqual(self.greedy.heard, [])

    def test_the_list_he_heard_comes_before_the_matcher(self):
        self.windows()
        self.host.addons["greedy"] = self.greedy
        step = self.ask(BOTH)
        self.assertIsInstance(step, pointing.Pick)
        self.assertEqual((step["do"], step["act"], step["n"]), ("windowing", "to", 2))
        self.assertEqual(self.greedy.heard, [])

    def test_the_matcher_comes_before_the_add_ons(self):
        self.host.addons["greedy"] = self.greedy
        step = self.ask(BOTH)
        self.assertIsInstance(step, daywords.Pick)
        self.assertEqual((step.hit.kind, step.hit.value), ("app", "obs"))
        self.assertEqual(self.greedy.heard, [])

    def test_the_add_ons_come_before_the_brain(self):
        self.assertIsNone(self.ask("Water the plants on the balcony"))
        self.host.addons["greedy"] = self.greedy
        self.assertEqual(self.ask("Water the plants on the balcony"), dict(do="greedy"))

    def test_a_program_by_its_name_is_not_a_file_that_mentions_it(self):
        self.files("C:/Users/you/obs settings.txt", "C:/Users/you/chrome setup.exe")
        for text, app in (("Open OBS", "obs"), ("Open Chrome", "chrome")):
            step = self.ask(text)
            self.assertIsInstance(step, daywords.Pick, text)
            self.assertEqual(step.hit.value, app)
        for text, n in (("Open the OBS one", 1), ("Open OBS settings", 1), ("Open the chrome file", 2), ("Open the second one", 2)):
            step = self.ask(text)
            self.assertIsInstance(step, pointing.Pick, text)
            self.assertEqual(step["n"], n, text)

    def test_the_job_list_is_only_about_what_he_gave_us(self):
        """Both ways to it: a whole order in other words, and jobs.py itself."""
        own = jobs.Jobs.__new__(jobs.Jobs)
        own.host, own.stores, self.host.steps, self.host.habits = self.host, {}, None, None
        self.host.addons["jobs"] = own
        self.page = Fake(at={"window_id": 45, "pid": 99}, app="chrome.exe", tap=1, tabs=[1], url="https://github.com/acme/app/pulls", title="Pull requests - acme/app - GitHub",
                         body=[dict(role="Text", label=x) for x in ("Pull requests", "Actions", "Running jobs", "Tasks")])
        for text in ("Show me the open pull requests assigned to me", "List the open merge requests", "What requests are open", "Show all running jobs", "Show me the unfinished tasks on this board"):
            self.assertNotEqual("jobs", (self.ask(text) or {}).get("do"), text)
        for text in ("What was I doing?", "Which tasks are you running", "What are you working on"):
            self.assertEqual(("jobs", "list"), tuple((self.ask(text) or {}).get(k) for k in ("do", "act")), text)
        self.page = Fake(at={"window_id": 45, "pid": 99}, app="notepad.exe", url="", title="Untitled", body=[])
        self.assertEqual("jobs", (self.ask("Show my open tasks") or self.ask("List my open jobs") or {}).get("do"))

    def test_a_question_of_the_list_keeps_its_answer(self):
        self.files("C:/Users/you/obs old.txt", "C:/Users/you/obs new.txt")
        step = self.ask("Open the OBS file")
        self.assertIsInstance(step, pointing.Question)
        self.host.s.hush = False
        step.present(self.host)
        self.pilot.open = True
        self.assertEqual(self.ask("The second one")["n"], 2)


if __name__ == "__main__":
    unittest.main()
