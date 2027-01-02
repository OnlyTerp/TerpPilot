"""Only exact shipped OMP installs survive a change of the bundled receiver."""
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from here import ROOT, SCRATCH

sys.path.insert(0, ROOT)
from agent_connect import omp_tools
from agent_connect.adapters import omp


class Upgrade(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH))).resolve()
        self.enterContext(patch.object(omp, "agent_dir", return_value=str(folder)))
        self.enterContext(patch.object(omp, "program", return_value="fixture"))
        self.ext = folder / "extensions" / "terppilot.ts"
        self.ext.parent.mkdir()
        self.adapter = omp.OmpAdapter()
        self.current = omp_tools.BRIDGE.read_text("utf-8")
        # Reconstruct the exact previous receivers; an edited copy must never be accepted.
        hasty = self.current[:(start := self.current.index('\t\t// Windows refuses this while'))] + '\t\trenameSync(`${file}.tmp`, file);\n' + self.current[self.current.index('\t};\n', start):]
        start = hasty.index('\t\ttry {\n\t\t\tput(card(), row);')
        hasty = hasty[:start] + '\t\tput(card(), row);\n' + hasty[hasty.index('\t\tshown = text;', start):]
        self.assertEqual(hashlib.sha256(hasty.encode()).hexdigest(), omp_tools._NO_WAIT)
        before = ''.join(line for line in hasty.splitlines(True) if 'activeRef' not in line)
        start = before.index('\t\tif (!mine(ctx) || msg?.role')
        before = (before[:start] + '\t\tif (!pending.size || !mine(ctx) || msg?.role !== "user" || msg.attribution !== "agent") return;\n'
                  + before[before.index('\t\tconst text = Array', start):])
        start = before.index('\t\tconst ref = msg.attribution')
        before = before[:start] + '\t\tconst ref = typeof text === "string" && reference(text);\n' + before[before.index('\t\tif (ref) for', start):]
        before = before[:before.index('\t\t\t\tif ("abort" in m)')] + before[before.index('\t\t\t\tif (typeof m.text'):]
        self.assertEqual(hashlib.sha256(before.encode()).hexdigest(), omp_tools._BEFORE_ABORT)
        sign_in = before.index('\t// Signed out and no model on this PC.')
        unsigned = before[:sign_in] + before[before.index('\tconst fresh = ', sign_in):]
        unsigned = unsigned.replace('\t' * 3 + 'noModel: noModel(ctx),\n', '').replace('(waiting.size || noModel(ctx))', 'waiting.size')
        self.assertEqual(hashlib.sha256(unsigned.encode()).hexdigest(),
                         '28c98cd2d8331bc4c17bc1e95845273b3c86731d4c14274517697e1bb5784bdd')
        previous = unsigned.replace('\t' * 3 + 'checksReady: true,\n', '')
        self.assertEqual(hashlib.sha256(previous.encode()).hexdigest(),
                         'c29cfa6bbba9d097cb667bf8f744c9896eead6d7e527f35473c0f609697a34a1')
        old = previous.replace('\t' * 4 + 'if (m.requireReady && waiting.size) throw new Error("waiting for input");\n', '')
        old = old.replace('(m.requireReady && waiting.size) ||\n' + '\t' * 5 + '(m.now', '(m.now')
        self.assertEqual(hashlib.sha256(old.encode()).hexdigest(),
                         '9eeea800d41bb3a77e7bf606111bdbb0f178b6fc58ec8d75017dbf656f08e04d')
        self.key = "1234abcd" * 4
        self.hasty = hasty.replace(omp_tools._PLACEHOLDER, self.key)
        self.before = before.replace(omp_tools._PLACEHOLDER, self.key)
        self.previous = previous.replace(omp_tools._PLACEHOLDER, self.key)
        self.old = old.replace(omp_tools._PLACEHOLDER, self.key)
        self.unsigned = unsigned.replace(omp_tools._PLACEHOLDER, self.key)

    def test_existing_release_still_connects_without_modification(self):
        self.ext.write_bytes(self.old.encode())
        old_id = self.ext.stat().st_ino
        self.adapter.ensure_outbound(lambda: False)
        self.assertEqual(self.adapter.connection(), self.key)
        self.assertEqual(self.ext.read_bytes(), self.old.encode())
        self.assertEqual(self.ext.stat().st_ino, old_id)

    def test_previous_receiver_kept_byte_exact(self):
        for text in (self.previous, self.unsigned, self.before, self.hasty):
            self.ext.write_bytes(text.encode())
            self.adapter.ensure_outbound(lambda: False)
            self.assertEqual(self.adapter.connection(), self.key)
            self.assertEqual(self.ext.read_bytes(), text.encode())

    def test_fresh_uses_current_receiver_and_reuses_key(self):
        self.adapter.ensure_outbound(lambda: False)
        key = self.adapter.connection()
        self.assertTrue(key)
        self.assertEqual(self.ext.read_bytes(), self.current.replace(omp_tools._PLACEHOLDER, key).encode())
        self.adapter.ensure_outbound(lambda: False)
        self.assertEqual(self.adapter.connection(), key)

    def test_modified_copies_preserved_and_refused(self):
        for text in (self.old, self.previous, self.unsigned, self.before, self.current.replace(omp_tools._PLACEHOLDER, self.key)):
            for other in (text + "// local edit", text.replace("const DIR", "let DIR"),
                          text.replace(self.key, self.key.upper()), text.replace("\n", "\r\n")):
                self.ext.write_bytes(other.encode())
                self.assertFalse(self.adapter.connection())
                with self.assertRaises(omp.ConnectError):
                    self.adapter.ensure_outbound(lambda: False)
                self.assertEqual(self.ext.read_bytes(), other.encode())


class CodefindSlashName(unittest.TestCase):
    def test_slash_in_name_does_not_abort_valid_symbol_match(self):
        sys.path.append(str(Path(ROOT).parent / "kit"))
        import practice
        addon, _ = practice.load(Path(ROOT).parent / "addons" / "codefind")
        with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
            proj = Path(tmp) / "shop"
            (proj / "src").mkdir(parents=True)
            (proj / "src" / "io.py").write_text("def read_write():\n    pass\n", "utf-8")
            addon.serve(dict(do="codefind", act="project", folder=str(proj)), None)
            got = addon.serve(dict(do="codefind", act="find", name="read/write"), None)
            self.assertIn("read_write is a function in io.py", got)
            with self.assertRaisesRegex(RuntimeError, "no folder that sounds like zebra"):
                addon.serve(dict(do="codefind", act="find", name="read_write", **{"in": "zebra"}), None)


if __name__ == "__main__":
    unittest.main()
