"""Which window is meant? The one in front first, and after a file was opened its own new window. Never a browser that lies behind.

    python lab/whichwindow_test.py        no window, no model
"""
from here import ROOT, SCRATCH
import sys, time, unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path[:0] = [ROOT]
import app, native, system

BAR, POINTER, BROWSER, EDITOR, VIDEO = 1, 7, 21, 22, 23


class InFront(unittest.TestCase):
    """The driver's pointer lies over everything. He works in the editor, which came up by itself, and a blank browser is what he was last known to work in."""

    def origin(self, pile, front=POINTER, worked=BROWSER):
        num = lambda h: getattr(h, "value", h)
        styles = {POINTER: 0x080800A0, VIDEO: 8}
        u = Fake(GetForegroundWindow=lambda: front, IsWindowVisible=lambda h: num(h) in pile, IsIconic=lambda h: False, GetWindowLongW=lambda h, _: styles.get(num(h), 0), EnumWindows=lambda f, _: [f(h, 0) for h in pile])
        s = app.Server.__new__(app.Server)
        s.came, s.windows, s.session = None, dict(capsule=BAR), Fake(desktop=Fake(front=worked, prior=None, allowed=lambda pid: pid != 99))
        with patch.object(app.native, "u", u), patch.object(app.native, "shape", lambda h: (0, 0, 9, 9, False, 0)), patch.object(app.native, "PROC", lambda f: f), patch.object(app.native, "title", lambda h: "" if h == 30 else f"window {h}"), \
                patch.object(app.went, "bare", lambda h: h == 40), patch.object(app, "window_owner", lambda h: 99 if h == 31 else h * 10):
            s.works_in()
        return s.origin

    def test_the_one_he_sees(self):
        self.assertEqual(self.origin([BAR, POINTER, EDITOR, BROWSER]), (EDITOR, 220))
        self.assertEqual(self.origin([BAR, POINTER, BROWSER, EDITOR]), (BROWSER, 210))

    def test_what_is_none(self):
        self.assertEqual(self.origin([BAR, POINTER, VIDEO, 30, 31, 40, EDITOR, BROWSER]), (EDITOR, 220))         # a video on top, one without a name, one of TerpPilot, the bare desktop

    def test_a_real_one_in_front_counts_as_it_is(self):
        self.assertEqual(self.origin([BAR, EDITOR, BROWSER], front=EDITOR), (EDITOR, 220))


class ItsOwnWindow(unittest.TestCase):
    """A file is opened, and its window comes in the end."""

    def setUp(self):
        self.enterContext(patch.object(system, "choosers", lambda since: []))

    def opened(self, *stages, starting=0, slow=None):
        """stages: (seconds, windows from then on). Gives what he hears and which window was brought up."""
        s, front, began, left = system.System.__new__(system.System), [], [None], [starting]
        s.halt, s.found = False, []
        there = [(5, 1, "chrome.exe", "about:blank - Google Chrome")]

        def windows():
            now = time.perf_counter() - began[0] if began[0] else -1
            return there + [w for at, ws in stages if now >= at for w in ws]

        def busy(since):
            left[0] -= 1
            return left[0] >= 0
        s.windows, s.front = windows, front.append
        s.host = Fake(desktop=Fake(starting=busy), terppilot=Fake(halted=False))
        s.starts = None
        quick = lambda test, wait, every=.04, was=system.until: was(test, max(wait / 10, 1.2) if system.choosers(0) else max(wait / 10, .1), .005)
        path = str(Path(SCRATCH) / "notes.txt")
        with patch.object(system.os, "startfile", lambda p: began.__setitem__(0, time.perf_counter())), patch.object(system, "starts", lambda p: False), patch.object(system, "until", quick), \
                patch.object(system, "SETTLES", .12, create=True), patch.object(native, "passing", lambda h, t="": "looks so" if t == "" or "start" in t else ""):
            return s.open(path), front

    def test_not_what_comes_up_meanwhile(self):
        chat, own = (8, 2, "slack.exe", "Sam: hello"), (9, 3, "Code.exe", "notes.txt - Visual Studio Code")
        self.assertEqual(self.opened((.01, [chat]), (.05, [own])), (None, [9]))

    def test_an_editor_that_starts_slowly(self):
        own = (9, 3, "Code.exe", "notes.txt - Visual Studio Code")
        self.assertEqual(self.opened((.75, [own]), starting=20), (None, [9]))
        self.assertIn("no window has come up", self.opened()[0])

    def test_windows_asks_which_program(self):
        """After a program was installed Windows asks before it opens a text file, in a window without a title. It has a program for it all the same."""
        killed, own = [], (9, 3, "notepad.exe", "notes.txt - Notepad")
        chooser = Fake(kill=lambda: killed.append(1))
        with patch.object(system, "choosers", lambda since: [] if killed else [chooser]), patch.object(system, "registered", lambda p: "C:/Windows/notepad.exe"), patch.object(system.subprocess, "Popen", lambda argv: killed.append(argv[1])):
            self.assertEqual(self.opened((1.1, [own])), (None, [9]))
            self.assertEqual((killed[0], Path(killed[1]).name), (1, "notes.txt"))
        with patch.object(system, "choosers", lambda since: [chooser]), patch.object(system, "registered", lambda p: ""):
            said, front = self.opened()
            self.assertIn("asks which program", said)
            self.assertEqual(front, [])

    def test_a_window_that_names_no_file(self):
        self.assertEqual(self.opened((.01, [(9, 3, "viewer.exe", "Viewer")])), (None, [9]))
        self.assertEqual(self.opened((.01, [(9, 3, "OpenWith.exe", "How do you want to open this file?")])), (None, [9]))


class CodefindPathInTitle(unittest.TestCase):
    def test_title_and_prompt_suffix_resolve_project_not_parent(self):
        import tempfile
        sys.path.append(str(Path(ROOT).parent / "kit"))
        import practice
        addon, _ = practice.load(Path(ROOT).parent / "addons" / "codefind")
        places = addon.module.places
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            root = Path(tmp).resolve()
            shop = root / "projects" / "shop"
            (shop / "src").mkdir(parents=True)
            (shop / "src" / "app.py").write_text("def run(): pass\n", "utf-8")
            self.assertEqual(places.in_text(f"{shop} - Visual Studio Code"), shop)
            self.assertEqual(places.in_text(f"{shop} (main) $ pytest"), shop)
            self.assertEqual(places.in_text(f"{shop / 'src' / 'app.py'} - Visual Studio Code"), shop / "src")


if __name__ == "__main__":
    unittest.main()
