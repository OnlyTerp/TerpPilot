"""Every step that writes a file stands in the undo: the folder before the job and the folder after "undo that" are the same, byte for byte.
A part that writes and does not say so fails here. Real files in a folder of its own, stand-ins for the windows and for Office."""
import json
import os
from pathlib import Path
import subprocess
import types
from types import SimpleNamespace as Fake
import unittest
from unittest.mock import patch
import zipfile

from here import ROOT  # noqa: F401
import file_arrival_test as arrival
import native
import office
import register
import saves
import system
import undo


def tree(root):
    return {str(p.relative_to(root)): p.read_bytes() if p.is_file() else None for p in sorted(root.rglob("*")) if ".git" not in p.parts}


class Writes(unittest.TestCase):
    def setUp(self):
        rig = arrival.Arrival()
        rig.setUp()
        self.addCleanup(rig.doCleanups)
        self.rig, self.s, self.w, self.host = rig, rig.s, rig.w, rig.r.host
        self.me, self.root = rig.r.L, rig.source.parent
        self.host.approve = lambda *a, **k: True

        def recycle(*paths):
            for p in paths:
                (__import__("shutil").rmtree if os.path.isdir(p) else os.unlink)(p)
        for p in (patch.object(system, "recycle", recycle), patch.object(system, "bin_takes", lambda paths: None)):
            p.start()
            self.addCleanup(p.stop)
        self.me.past.begin()

    def back(self, was, wrote):
        """What the step wrote, and that all of it goes back."""
        self.assertNotEqual(tree(self.root), was, "the step wrote nothing, so this shows nothing")
        self.assertTrue([d for d in self.me.past.done if d.back], f"{wrote} is not in the undo")
        self.me.goal = self.me.order = "undo that"
        ok, said = undo.take(self.me, undo.asked("undo that"))
        self.assertTrue(ok, said)
        self.assertEqual(tree(self.root), was, said)

    def file(self, order, **step):
        self.me.order = self.me.spoken = self.me.goal = order
        self.s.do_file(step, self.w)

    def test_copy(self):
        was = tree(self.root)
        self.file("Copy pines.txt to my desktop", how="copy", to="desktop")
        self.back(was, "the copy")

    def test_move(self):
        was = tree(self.root)
        self.file("Move pines.txt to my desktop", how="move", to="desktop")
        self.back(was, "the move")

    def test_rename(self):
        was = tree(self.root)
        self.file("Rename pines.txt to cedars.txt", how="rename", to="cedars.txt")
        self.back(was, "the new name")

    def test_unzip(self):
        with zipfile.ZipFile(self.rig.source / "kit.zip", "w") as z:
            z.writestr("one.txt", "1")
            z.writestr("deep/two.txt", "2")
        self.s.found = [str(self.rig.source / "kit.zip")]
        was = tree(self.root)
        self.file("Unzip kit.zip to my desktop", how="unzip", to="desktop")
        self.assertEqual((self.rig.desktop / "kit/deep/two.txt").read_bytes(), b"2")
        self.back(was, "the unpacked folder")

    def test_unzip_that_he_worked_in_stays(self):
        with zipfile.ZipFile(self.rig.source / "kit.zip", "w") as z:
            z.writestr("one.txt", "1")
        self.s.found = [str(self.rig.source / "kit.zip")]
        self.file("Unzip kit.zip to my desktop", how="unzip", to="desktop")
        (self.rig.desktop / "kit/mine.txt").write_bytes(b"his")
        ok, _ = undo.take(self.me, undo.asked("undo that"))
        self.assertFalse(ok)
        self.assertEqual((self.rig.desktop / "kit/mine.txt").read_bytes(), b"his")

    def test_folder_into_folder(self):
        (self.rig.source / "Drafts").mkdir()
        (self.rig.source / "Archive").mkdir()
        (self.rig.source / "Drafts/a.txt").write_bytes(b"a")
        was, order = tree(self.root), "Move the folder Drafts into Archive"
        self.me.order = self.me.spoken = self.me.goal = order
        step = system.ExplorerFiles.request(7, order)
        self.assertTrue(step and step.folder)
        self.s.do_explorer(step, self.w)
        self.back(was, "the moved folder")

    def saving(self, path, order="Save it"):
        """The step that saves, with a stand-in for the open document."""
        app = Fake(text=lambda: ["new"], on_disk=lambda: path, store=lambda: (path.write_bytes(b"new"), path.name)[1])
        part = office.Office.__new__(office.Office)
        part.host, part.count, part.fits = self.host, iter(range(9)), lambda window: True
        part.ask = lambda window, work, *a, **k: work(app)
        self.me.order = self.me.goal = order
        self.assertTrue(saves.requested(order))
        with patch.object(native, "kind", lambda h: "SALFRAME"):
            part.serve(dict(do="doc", save=True), self.w)

    def test_office_save(self):
        path = self.rig.source / "letter.odt"
        path.write_bytes(b"old")
        was = tree(self.root)
        self.saving(path)
        self.back(was, "the saved document")

    def test_office_save_while_the_file_is_held(self):
        path = self.rig.source / "letter.odt"
        path.write_bytes(b"old")
        self.saving(path)
        with patch.object(register, "replace", side_effect=system.Trouble("held")):
            ok, said = undo.take(self.me, undo.asked("undo that"))
        self.assertFalse(ok)
        self.assertIn("Close it there", said)
        self.assertEqual(path.read_bytes(), b"new")
        self.assertTrue(undo.take(self.me, undo.asked("undo that"))[0])      # once it is closed, it still goes back
        self.assertEqual(path.read_bytes(), b"old")

    def release(self):
        import importlib.util
        import sys
        folder = Path(ROOT).parent / "addons/git" if not (Path(ROOT) / "addons/git").is_dir() else Path(ROOT) / "addons/git"
        if "undowrites_git" not in sys.modules:
            pack = types.ModuleType("undowrites_git")
            pack.__path__ = [str(folder)]
            sys.modules["undowrites_git"] = pack
        return importlib.import_module("undowrites_git.release")

    def owner(self, root):
        def look(repo, *words):
            return Fake(text=subprocess.run(["git", "-C", str(root), *words], capture_output=True, text=True, encoding="utf-8").stdout.strip())
        self.host.marked = undo.mark             # as extras.py lends them to the add-ons that come with it
        self.host.made = lambda path, old, said, before=None, expected=None: undo.written(self.host, path, old, said, before=before, expected=expected)
        return Fake(host=self.host, git=Fake(halted=False), ask=lambda *a: True, alike=lambda repo: None, look=look,
                    ready=lambda repo: Fake(head="HEAD"), still=lambda repo, state: None)

    def test_release_files(self):
        release, root = self.release(), self.rig.source / "game"
        (root / "dist").mkdir(parents=True)
        (root / "dist/index.html").write_text("<p>hi</p>", "utf-8")
        (root / "package.json").write_text(json.dumps(dict(name="game", version="1.3.0")), "utf-8")
        git = lambda *words: subprocess.run(["git", "-C", str(root), "-c", "user.name=lab", "-c", "user.email=lab@example.invalid", "-c", "commit.gpgsign=false", *words], check=True, capture_output=True)
        git("init", "-q")
        git("add", "-A")
        git("commit", "-qm", "First")
        git("tag", "v1.3.0")
        (root / "more.txt").write_text("more", "utf-8")
        git("add", "-A")
        git("commit", "-qm", "Add a level")
        was, repo = tree(self.root), Fake(top=str(root), name="game")
        release.version(self.owner(root), repo, dict(file="package.json", version="1.4.0"))
        release.pack(self.owner(root), repo, dict(folder="dist", name="game.zip"))
        self.assertTrue((root / "game.zip").is_file() and (root / "RELEASE-1.4.0.md").is_file())
        self.back(was, "the archive, the version and the notes")


if __name__ == "__main__":
    unittest.main()
