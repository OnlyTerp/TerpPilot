"""Bulk media renaming keeps words ending in "one" or trailing digits intact, strips only a separate trailing 1/one/#, and undoes cleanly. No ffmpeg, no window.

    python lab/media_rename_test.py
"""
import os
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
import media


def make_env(root, *names):
    """Create a Media addon with isolated temp files ordered by timestamp."""
    data, obs = root / "data", root / "obs"
    data.mkdir(exist_ok=True)
    obs.mkdir(exist_ok=True)
    now = time.time()
    files = []
    for i, name in enumerate(names):
        p = obs / f"{name}.mp4"
        p.write_text(name, encoding="utf-8")
        t = now - 60 + i * 5
        os.utime(p, (t, t))
        files.append(p)
    found = [str(p) for p in files]
    files_index = types.SimpleNamespace(dirty=set(), places={}, find=lambda *a, **k: ([], 0, []))
    system = types.SimpleNamespace(found=found, every=list(found), fresh=0, files=files_index)
    system.whole = lambda: system.found
    host = types.SimpleNamespace(
        data=data,
        said="rename all these",
        order="",
        system=system,
        push=lambda *a, **k: None,
        log=lambda *a, **k: None,
        say=lambda *a, **k: None,
        approve=lambda *a: True,
    )
    m = media.Media(host, obs)
    m.marked = lambda w: ([], None)
    return m, host, obs


class MediaRenameTests(unittest.TestCase):
    def test_words_ending_in_one_stay_whole(self):
        for name in ("drone", "iPhone", "milestone"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                m, _, obs = make_env(Path(tmp), "first", "second")
                m.serve(dict(act="rename", to=name, file="all"))
                self.assertEqual(sorted(p.name for p in obs.iterdir()), [f"{name} 1.mp4", f"{name} 2.mp4"])
                self.assertEqual((obs / f"{name} 1.mp4").read_text(encoding="utf-8"), "first")
                self.assertEqual((obs / f"{name} 2.mp4").read_text(encoding="utf-8"), "second")

    def test_episode_11_keeps_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            m, _, obs = make_env(Path(tmp), "first", "second")
            m.serve(dict(act="rename", to="Episode 11", file="all"))
            self.assertEqual(sorted(p.name for p in obs.iterdir()), ["Episode 11 1.mp4", "Episode 11 2.mp4"])

    def test_clip_trailing_markers_strip_cleanly(self):
        for to in ("clip 1", "clip one", "clip #"):
            with self.subTest(to=to), tempfile.TemporaryDirectory() as tmp:
                m, _, obs = make_env(Path(tmp), "first", "second")
                m.serve(dict(act="rename", to=to, file="all"))
                self.assertEqual(sorted(p.name for p in obs.iterdir()), ["clip 1.mp4", "clip 2.mp4"])

    def test_bare_one_is_not_stripped(self):
        for to in ("one", "1"):
            with self.subTest(to=to), tempfile.TemporaryDirectory() as tmp:
                m, _, obs = make_env(Path(tmp), "first", "second")
                m.serve(dict(act="rename", to=to, file="all"))
                self.assertEqual(sorted(p.name for p in obs.iterdir()), [f"{to} 1.mp4", f"{to} 2.mp4"])

    def test_single_file_keeps_exact_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            m, host, obs = make_env(Path(tmp), "only")
            host.said = "rename it to drone 1"
            out = m.serve(dict(act="rename", to="drone 1"))
            self.assertEqual(out, "Renamed it to drone 1")
            self.assertEqual([p.name for p in obs.iterdir()], ["drone 1.mp4"])
            self.assertEqual((obs / "drone 1.mp4").read_text(encoding="utf-8"), "only")

    def test_undo_restores_old_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            m, _, obs = make_env(Path(tmp), "alpha", "beta")
            m.serve(dict(act="rename", to="drone", file="all"))
            self.assertEqual(sorted(p.name for p in obs.iterdir()), ["drone 1.mp4", "drone 2.mp4"])
            out = m.serve(dict(act="undo"))
            self.assertTrue(out.startswith("2 files have their old names back"), out)
            self.assertEqual(sorted(p.name for p in obs.iterdir()), ["alpha.mp4", "beta.mp4"])
            self.assertEqual((obs / "alpha.mp4").read_text(encoding="utf-8"), "alpha")
            self.assertEqual((obs / "beta.mp4").read_text(encoding="utf-8"), "beta")


if __name__ == "__main__":
    unittest.main(verbosity=2)
