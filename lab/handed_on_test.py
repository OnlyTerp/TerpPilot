"""What a quick path cannot match goes to the brain: it neither ends the request nor does a part of it. No window and no model."""
from here import LAB, ROOT
import contextlib
import os
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path[:0] = [ROOT, LAB]
import injection_test as I
import system


class HandedOn(unittest.TestCase):
    """A quick path that does not know what he named gives the request to the brain. It never ends it, and it never does a part of it."""
    FILES = ("clip.mp4", "clip (1).mp4", "plan.txt", "plan (1).txt")

    def folder(self, goal, *plan, step=None):
        with tempfile.TemporaryDirectory() as d:
            d = os.path.realpath(d)
            for name in self.FILES:
                Path(d, name).write_text(name)
            w = I.Native(I.item("clip"), app="explorer.exe", title="Folder")
            r = I.Rig(w, [], "hello")
            step = step or system.ExplorerFiles.request(7, goal)
            r.host.quick = lambda text, window: step
            r.L.brain.steps = [dict(x) for x in plan]
            r.L.brain.heard = ""
            sys_ = r.host.system
            sys_.do_explorer = lambda s, window: sys_.delete_files(s, s.resolve())
            sys_.noting = lambda *a, **k: contextlib.nullcontext([])
            desk = Fake(describe=lambda w: "", current=lambda: w, known=lambda n: w, windows=list, rolling=lambda: False)
            with patch.object(system.carry, "shows", lambda *a, **k: (d, [])), patch.object(system.carry, "renaming", lambda h: False), \
                    patch.object(system.u, "IsWindowEnabled", lambda h: True), patch.object(system, "bin_takes", lambda p: None), patch.object(system, "recycle", side_effect=AssertionError("deleted")):
                got = r.L.run(goal, w, 4, desk, ())
            return got, bool(r.L.brain.heard), r.asked, sorted(os.listdir(d))

    def test_the_copies(self):
        for goal in ("delete the copies, keep the originals", "delete clip, plan and notes", "delete the older ones"):
            with self.subTest(goal=goal):
                got, brain, asked, left = self.folder(goal, dict(do="answer", say="Which ones?"))
                self.assertTrue(brain, got)
                self.assertEqual((asked, left, got["say"]), ([], sorted(self.FILES), "Which ones?"))

    def test_a_plain_name_stays_quick_and_asks(self):
        got, brain, asked, left = self.folder("delete plan (1).txt")
        self.assertFalse(brain)
        self.assertEqual((len(asked), left, got["status"]), (1, sorted(self.FILES), "declined"))
        self.assertIn("plan (1).txt", asked[0][0])


if __name__ == "__main__":
    unittest.main()
