"""A project folder in VS Code, Godot, a terminal: the installed program is started with it, where Windows has no "Open with" for a folder. No window opens: the start itself is a stand-in."""
from here import LAB, ROOT, SCRATCH
import atexit
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path[:0] = [ROOT, LAB]
import desktop
import system
from pc import Declined

HOME = Path(tempfile.mkdtemp(prefix="openwith", dir=SCRATCH))
atexit.register(shutil.rmtree, HOME, ignore_errors=True)
APPS = {k: dict(name=n, launch_path=f'"C:\\Apps\\{x}"', bundle_id="") for k, n, x in (("visual studio code", "Visual Studio Code", "Code.exe"), ("visual studio code insiders", "Visual Studio Code - Insiders", "Code - Insiders.exe"), ("cursor", "Cursor", "Cursor.exe"),
        ("windsurf", "Windsurf", "Windsurf.exe"), ("jetbrains rider 2025 1", "JetBrains Rider 2025.1", "rider64.exe"), ("godot", "Godot", "godot.exe"), ("blender 4 5", "Blender 4.5", "blender.exe"), ("terminal", "Terminal", "wt.exe"), ("google chrome", "Google Chrome", 'chrome.exe" --source-shortcut-location="start-menu'), ("discord", "Discord", 'Update.exe" --processStart "Discord.exe'), ("vlc media player", "VLC media player", "vlc.exe"))}


class Opens(unittest.TestCase):
    def setUp(self):
        self.shop, self.game = HOME / "shop page", HOME / "hopper"
        for d in (self.shop, self.game):
            d.mkdir(exist_ok=True)
        (self.game / "project.godot").write_text("", "utf-8")
        (self.game / "crate.blend").write_bytes(b"")
        self.yes, self.cards = True, []
        d = desktop.Desktop.__new__(desktop.Desktop)
        d.installed = lambda *a, **k: APPS
        self.s = system.System.__new__(system.System)
        self.s.host = Fake(desktop=d, approve=lambda what, item="": self.cards.append(what) or self.yes)

    def ran(self, path, name):
        got = []
        with patch.object(os, "startfile", lambda *a: got.append(a)), patch("gameplay.last_input", return_value=7), \
                patch.object(system.subprocess, "Popen", side_effect=lambda args: got.append((args[0], "open", system.subprocess.list2cmdline(args[1:])))):
            start = self.s.by_app(str(path), name)
            start and start()
        return got and (got[0][0].rpartition("\\")[2], *got[0][2:]) or None

    def test_a_folder_in_an_editor(self):
        quoted = f'"{self.shop}"'
        for name, exe in (("VS Code", "Code.exe"), ("Visual Studio Code", "Code.exe"), ("Cursor", "Cursor.exe"), ("Windsurf", "Windsurf.exe"), ("Rider", "rider64.exe")):
            self.assertEqual(self.ran(self.shop, name), (exe, quoted), name)
        for name in ("File Explorer", "explorer"):
            self.assertEqual(self.ran(self.shop, name), ("shop page",))
        self.assertIsNone(self.ran(self.shop, "VLC"))                       # it would take the folder for a file
        self.assertIsNone(self.ran(self.shop, "Photoshop"))

    def test_an_editor_that_exits_while_the_first_scene_loads(self):
        scene = self.game / "first.tscn"
        scene.touch()
        exe = self.game / "Godot.exe"
        exe.touch()
        first = Fake(pid=42, poll=lambda: None)
        again = Fake(pid=43, poll=lambda: None)
        for code, touched, should_restart in ((0, False, False), (1, True, False), (1, False, True)):
            with patch("gameplay.last_input", return_value=1) as hands, patch.object(system.subprocess, "Popen", side_effect=[first, again]) as launch, \
                    patch.object(system.time, "monotonic", return_value=1) as now:
                first.poll = lambda: None
                start = system.SceneLaunch([str(exe), "--path", str(self.game), "-e", str(scene)])
                start()
                self.assertFalse(start.ready((1, 42)))
                hands.return_value += touched
                first.poll = lambda: code
                self.assertFalse(start.ready(None))
                self.assertEqual(launch.call_count, 1 + should_restart)
                if should_restart:
                    self.assertFalse(start.ready((1, 43)))
                    now.return_value = 4
                    self.assertTrue(start.ready((1, 43)))
                    again.poll = lambda: code
                    self.assertFalse(start.ready(None))
                    self.assertEqual(launch.call_count, 2)

    def test_godot_wants_a_project(self):
        self.assertEqual(self.ran(self.game, "Godot"), ("godot.exe", f"--path {self.game} -e"))
        self.assertEqual(self.ran(self.game / "project.godot", "Godot"), ("godot.exe", f"--path {self.game} -e"))
        self.assertIsNone(self.ran(self.shop, "Godot"))
        (self.game / "levels").mkdir(exist_ok=True)
        for scene in (self.game / "main.tscn", self.game / "levels" / "forest.tscn"):
            scene.write_text("", "utf-8")
            self.assertEqual(self.ran(scene, "Godot"), ("godot.exe", f"--path {self.game} -e {scene}"))
        (self.shop / "lone.tscn").write_text("", "utf-8")
        self.assertIsNone(self.ran(self.shop / "lone.tscn", "Godot"))
        levels = self.game / "levels"
        levels.mkdir(exist_ok=True)
        self.assertEqual(self.ran(levels / "forest.tscn", "Godot"), ("godot.exe", f"--path {self.game} -e {levels / 'forest.tscn'}"))
        self.assertIsNone(self.ran(levels, "Godot"))                        # a folder in it is no project of its own
        self.assertIsNone(self.ran(self.shop / "lost.tscn", "Godot"))

    def test_godot_without_a_word_of_it(self):
        project = str(self.game / "project.godot")
        with patch.object(system, "registered", lambda path: ""):
            self.assertTrue(self.s.orphan(project))
            self.assertIsNone(self.s.orphan(str(self.game / "crate.blend")))
        with patch.object(system, "registered", lambda path: "C:\\Apps\\other.exe"):
            self.assertIsNone(self.s.orphan(project))                       # he chose a program for it himself
        self.assertEqual(self.ran(self.game / "crate.blend", "Blender"), ("blender.exe", str(self.game / "crate.blend")))

    def test_a_godot_project_opens_without_a_name_of_the_app(self):
        class Started(Exception):
            pass
        got = []

        def start(*a):
            got.append(a)
            raise Started
        self.s.windows = lambda: []
        with patch.object(os, "startfile", start), self.assertRaises(Started):
            self.s.open(str(self.game / "project.godot"))
        self.assertEqual(got[0][2:], (f"--path {self.game} -e",))

    def test_a_shortcut_with_an_argument_of_its_own(self):
        page = self.shop / "index.html"
        page.write_text("", "utf-8")
        self.assertEqual(self.ran(page, "Chrome"), ("chrome.exe", f'--source-shortcut-location="start-menu" "{page}"'))
        self.assertIsNone(self.ran(page, "Discord"))        # it starts another program, which never sees the file

    def test_a_terminal_there_is_asked_for(self):
        self.assertEqual(self.ran(self.shop, "terminal"), ("wt.exe", f'-d "{self.shop}"', str(self.shop)))
        self.assertEqual(self.cards, ["Open a terminal in shop page"])
        self.yes = False
        with self.assertRaises(Declined):
            self.ran(self.shop, "terminal")
        self.assertIsNone(self.ran(self.game / "crate.blend", "terminal"))      # a file is never handed to one


if __name__ == "__main__":
    unittest.main()
