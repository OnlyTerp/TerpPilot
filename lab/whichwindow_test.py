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
        self.enterContext(patch.object(system, "registered", lambda p: ""))
        self.enterContext(patch.object(system, "born", lambda name, since: []))

    def opened(self, *stages, starting=0, later=list):
        """stages: (seconds, windows from then on). Gives what he hears and which window was brought up."""
        s, front, began, left = system.System.__new__(system.System), [], [None], [starting]
        s.halt, s.found = False, []
        there = [(5, 1, "chrome.exe", "about:blank - Google Chrome")]

        def windows():
            now = time.perf_counter() - began[0] if began[0] else -1
            return there + [w for at, ws in stages if now >= at for w in ws] + later()

        def busy(since):
            left[0] -= 1
            return left[0] >= 0
        s.windows, s.front = windows, lambda h, pid=None: front.append(h) or True
        s.host = Fake(desktop=Fake(starting=busy), terppilot=Fake(halted=False))
        s.starts = None
        quick = lambda test, wait, every=.04, was=system.until: was(test, wait / 10, .005)
        path = str(Path(SCRATCH) / "notes.txt")
        with patch.object(system.os, "startfile", lambda p: began.__setitem__(0, time.perf_counter())), patch.object(system, "starts", lambda p: False), patch.object(system, "until", quick), \
                patch.object(system, "SETTLES", .12, create=True), patch.object(native, "passing", lambda h, t="": "looks so" if t == "" or "start" in t else ""), \
                patch.object(native, "kind", lambda h: ""), patch.object(system.Opening, "launched", lambda self, pid: False), \
                patch.object(system.u, "GetForegroundWindow", lambda: front[-1] if front else 0):
            return s.open(path), front

    def test_not_what_comes_up_meanwhile(self):
        chat, own = (8, 2, "slack.exe", "Sam: hello"), (9, 3, "Code.exe", "notes.txt - Visual Studio Code")
        self.assertEqual(self.opened((.01, [chat]), (.05, [own])), (None, [9]))

    def test_an_editor_that_starts_slowly(self):
        own = (9, 3, "Code.exe", "notes.txt - Visual Studio Code")
        self.assertEqual(self.opened((.75, [own]), starting=20), (None, [9]))
        self.assertIn("no window has come up", self.opened()[0])

    def test_windows_drops_the_file(self):
        """After a program was installed Windows asks which one should open a text file, or drops it. It has a program for it all the same."""
        done, own = [], (9, 3, "notepad.exe", "notes.txt - Notepad")
        chooser = Fake(kill=lambda: done.append("asked no more"))
        born = lambda name, since: [chooser] if name == "openwith.exe" and "asked no more" not in done else []
        there = lambda: [own] if "notes.txt" in done else []
        with patch.object(system, "born", born), patch.object(system, "registered", lambda p: "C:/Windows/notepad.exe"), patch.object(system.subprocess, "Popen", lambda argv: done.append(Path(argv[1]).name)):
            self.assertEqual(self.opened(later=there), (None, [9]))
            self.assertEqual(done, ["asked no more", "notes.txt"])
        with patch.object(system, "born", lambda name, since: [chooser] if name == "openwith.exe" else []):
            said, front = self.opened()
            self.assertIn("asks which program", said)
            self.assertEqual(front, [])

    def test_a_program_that_has_begun_is_not_started_twice(self):
        own, twice = (9, 3, "notepad.exe", "notes.txt - Notepad"), []
        with patch.object(system, "born", lambda name, since: [1] if name == "notepad.exe" else []), patch.object(system, "registered", lambda p: "C:/Windows/notepad.exe"), patch.object(system.subprocess, "Popen", twice.append):
            self.assertEqual(self.opened((.4, [own])), (None, [9]))
            with patch.object(system, "registered", lambda p: "C:/Office/WINWORD.EXE"), patch.object(system, "born", lambda name, since: [1] if name == "WINWORD.EXE" and not since else []):          # it has run for hours
                self.assertEqual(self.opened((.4, [(9, 3, "WINWORD.EXE", "notes.txt - Word")])), (None, [9]))
        self.assertEqual(twice, [])

    def test_a_window_that_names_no_file(self):
        """Nothing shows that it has this file: it is not claimed, and that window is not pulled in front of his."""
        for row in ((9, 3, "viewer.exe", "Viewer"), (9, 3, "OpenWith.exe", "How do you want to open this file?")):
            said, front = self.opened((.01, [row]))
            self.assertEqual((said.status, front), ("unsure", []))
            self.assertIn("Do not open it again", said)


if __name__ == "__main__":
    unittest.main()
