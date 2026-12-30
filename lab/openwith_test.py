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
        ("windsurf", "Windsurf", "Windsurf.exe"), ("jetbrains rider 2025 1", "JetBrains Rider 2025.1", "rider64.exe"), ("godot", "Godot", "godot.exe"), ("blender 4 5", "Blender 4.5", "blender.exe"), ("terminal", "Terminal", "wt.exe"), ("vlc media player", "VLC media player", "vlc.exe"))}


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
        with patch.object(os, "startfile", lambda *a: got.append(a)):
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

    def test_a_program_with_more_behind_it(self):
        """Chrome's entry in the Start menu ended in "chrome.exe" --source-shortcut-location=start-menu, and Windows found no such file."""
        for launch, exe in (('"C:\\Program Files\\Google\\chrome.exe" --source-shortcut-location=start-menu', "C:\\Program Files\\Google\\chrome.exe"), ("C:\\Program Files\\X\\x.exe --a", "C:\\Program Files\\X\\x.exe"),
                            ('"C:\\Apps\\Code.exe"', "C:\\Apps\\Code.exe"), ('"C:\\D\\Update.exe" --processStart Discord.exe', "")):
            self.assertEqual(system.System.program(dict(launch_path=launch)), exe)

    def test_an_address_with_a_name(self):
        import mailstore
        self.assertEqual(mailstore.the_one("Nordlicht GmbH <office@nordlicht.example>", []).mail, "office@nordlicht.example")
        self.assertRaises(mailstore.Trouble, mailstore.the_one, "Nordlicht GmbH", [])

    def test_godot_wants_a_project(self):
        self.assertEqual(self.ran(self.game, "Godot"), ("godot.exe", f"--path {self.game} -e"))
        self.assertEqual(self.ran(self.game / "project.godot", "Godot"), ("godot.exe", f"--path {self.game} -e"))
        self.assertIsNone(self.ran(self.shop, "Godot"))
        self.assertEqual(self.ran(self.game / "crate.blend", "Blender"), ("blender.exe", str(self.game / "crate.blend")))

    def test_a_terminal_there_is_asked_for(self):
        self.assertEqual(self.ran(self.shop, "terminal"), ("wt.exe", f'-d "{self.shop}"', str(self.shop)))
        self.assertEqual(self.cards, ["Open a terminal in shop page"])
        self.yes = False
        with self.assertRaises(Declined):
            self.ran(self.shop, "terminal")
        self.assertIsNone(self.ran(self.game / "crate.blend", "terminal"))      # a file is never handed to one


if __name__ == "__main__":
    unittest.main()
