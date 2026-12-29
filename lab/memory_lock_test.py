"""Windows startup and save locks. Only temporary invented files and a local host sink."""
import contextlib
import json
import msvcrt
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import memory
import pc


@contextlib.contextmanager
def locked(path, *, transient=False):
    """Withhold one byte until the first real read fails, or until the end of the block."""
    with path.open("rb+") as f:
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        original = Path.read_bytes
        failures = []

        def read(target):
            try:
                return original(target)
            except OSError as e:
                if target == path:
                    failures.append(e)
                    if transient:
                        f.close()
                raise

        with patch.object(Path, "read_bytes", read):
            yield failures


class MemoryLocks(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.notes = self.data / "memory.md"
        self.notes.write_text("# Plans\n- Amber\n- Moss\n", encoding="utf-8")
        self.learned = self.data / "memory" / "learned.json"
        self.learned.parent.mkdir()
        self.meant = [dict(said="apricot", then="peach", at=3), dict(said="purple", then="red", at=7)]
        self.learned.write_text(json.dumps(dict(meant=self.meant, ways={})), encoding="utf-8")
        self.known = []
        self.host = SimpleNamespace(data=self.data, push=lambda **kw: None, know=self.known.append,
                                    said="Forget everything", approve=lambda *a: True)

    def test_startup_notes(self):
        with locked(self.notes, transient=True) as failures:
            fitted = memory.Memory(self.host).notes.fit()
        self.assertEqual(len(failures), 1)
        self.assertEqual(fitted, ["Amber", "Moss"])

    def test_locked_notes_and_explicit_retry(self):
        before = self.notes.read_bytes()
        with locked(self.notes) as failures:
            m = memory.Memory(self.host)
            with self.assertRaises(pc.Busy):
                m.clicked(dict(do="change", note="Moss", to="Gold"))
            self.assertEqual(len(failures), 10)
        self.assertEqual(self.notes.read_bytes(), before)
        self.assertEqual(self.known, [])
        m.clicked(dict(do="change", note="Moss", to="Gold"))
        self.assertEqual(self.notes.read_text("utf-8"), "# Plans\n- Amber\n- Gold\n")
        self.assertEqual(memory.Memory(self.host).notes.all(), ["Amber", "Gold"])

    def test_locked_notes_not_reported_empty(self):
        with locked(self.notes):
            with self.assertRaises(pc.Busy):
                memory.Memory(self.host).tell()

    def test_learned_transient(self):
        with locked(self.learned, transient=True) as failures:
            m = memory.Memory(self.host)
        self.assertEqual(len(failures), 1)
        self.assertEqual(m.meant, self.meant)
        self.assertFalse(m.unread)

    def test_learned_startup_keeps_original_until_restart(self):
        before = self.learned.read_bytes()
        with locked(self.learned) as failures:
            m = memory.Memory(self.host)
        self.assertEqual(len(failures), 10)
        self.assertTrue(m.unread)
        m.meant.append(dict(said="sun", then="moon", at=9))
        m.save()
        m.close()
        self.assertTrue(m.stuck)
        self.assertEqual(self.learned.read_bytes(), before)
        restored = memory.Memory(self.host)
        self.assertEqual(restored.meant, self.meant)
        self.assertEqual(restored.lately(6), [])
        self.assertEqual(memory.Memory(self.host).meant, self.meant[:1])

    def test_unread_learned_does_not_claim_forgot_everything(self):
        before = self.notes.read_bytes(), self.learned.read_bytes()
        with locked(self.learned):
            m = memory.Memory(self.host)
        with self.assertRaisesRegex(pc.Trouble, "learned.json"):
            m.drop(dict(all=True))
        self.assertEqual((self.notes.read_bytes(), self.learned.read_bytes()), before)
        self.assertEqual(self.known, [])

    def test_panel_forget_rechecks_its_selection(self):
        m = memory.Memory(self.host)
        real = m.notes.all

        def read(*args):
            result = real(*args)
            with self.notes.open("a", encoding="utf-8") as f:
                f.write("- Fern\n")
            return result

        event = dict(do="forget all", what="notes", ids=["Moss"])
        with patch.object(m.notes, "all", read):
            with self.assertRaises(pc.Trouble):
                m.clicked(event)
        self.assertEqual(m.notes.all(), ["Amber", "Moss", "Fern"])
        self.assertEqual(self.known, [])
        m.clicked(event)
        self.assertEqual(m.notes.all(), ["Amber", "Fern"])

    def test_undo_after_an_editor_save(self):
        m = memory.Memory(self.host)
        step = dict(all=True)
        m.drop(step)
        m.close()
        self.assertEqual(self.notes.read_bytes(), b"")
        replace = Path.replace

        def rename(path, target):
            if target == self.notes and not self.notes.read_bytes():
                self.notes.write_text("- Fern\n", encoding="utf-8")
                raise PermissionError("Editor saved during Undo")
            return replace(path, target)

        with patch.object(Path, "replace", rename):
            with self.assertRaises(pc.Trouble):
                m.back(step)
        self.assertEqual(m.notes.all(), ["Fern"])
        self.assertTrue(m.back(step))
        m.close()
        self.assertEqual(m.notes.all(), ["Fern", "Amber", "Moss"])
        self.assertEqual(memory.Memory(self.host).meant, self.meant)

    def test_two_programs_save_at_once(self):
        import subprocess
        gate = self.data / "gate"
        gate.mkdir()
        script = r'''
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[4])
import pc
path, me, gate = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
other = "B" if me == "A" else "A"
original = Path.replace
def replace(self, target):
    if self.name.endswith(".new"):
        (gate / f"{me}.wrote").write_text("1")
        deadline = time.time() + 10
        while not (gate / f"{other}.wrote").exists() and time.time() < deadline:
            time.sleep(0.01)
    return original(self, target)
Path.replace = replace
try:
    pc.keep(path, me * 200_000)
except Exception as e:
    print(type(e).__name__, e)
    sys.exit(1)
'''
        src = str(Path(__file__).resolve().parents[1] / "src")
        runs = [subprocess.Popen([sys.executable, "-c", script, str(self.notes), who, str(gate), src], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for who in "AB"]
        outs = [(p.communicate(timeout=30)[0], p.returncode) for p in runs]
        self.assertEqual(outs, [("", 0), ("", 0)])
        self.assertIn(self.notes.read_bytes(), (b"A" * 200_000, b"B" * 200_000))

    def test_edit_while_replace_was_blocked(self):
        m = memory.Memory(self.host)
        replace = Path.replace
        attempts = []

        def rename(path, target):
            if target == self.notes and not attempts:
                attempts.append(target)
                with self.notes.open("a", encoding="utf-8") as f:
                    f.write("- Fern\n")
                raise PermissionError("Synthetic sharing error after the editor saved")
            return replace(path, target)

        with patch.object(Path, "replace", rename):
            with self.assertRaises(pc.Trouble):
                m.clicked(dict(do="change", note="Moss", to="Gold"))
        self.assertEqual(attempts, [self.notes])
        self.assertEqual(self.known, [])
        self.assertFalse(self.notes.with_name("memory.md.new").exists())
        self.assertEqual(m.notes.all(), ["Amber", "Moss", "Fern"])
        m.clicked(dict(do="change", note="Moss", to="Gold"))
        self.assertEqual(m.notes.all(), ["Amber", "Gold", "Fern"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
