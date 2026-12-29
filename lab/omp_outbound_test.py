"""Direct OMP setup in disposable Windows folders. No live OMP, MCP or sessions."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from here import ROOT, SCRATCH

sys.path.insert(0, ROOT)
from agent_connect import link_files, mailbox
from agent_connect.adapters import omp


class Outbound(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory(dir=SCRATCH))).resolve()
        self.enterContext(patch.object(omp, "agent_dir", return_value=str(home)))
        self.enterContext(patch.object(omp, "program", return_value="fake-omp"))
        self.config = home / "mcp.json"
        self.config.write_bytes(b"unrelated configuration")
        self.ext = home / "extensions" / "terppilot.ts"
        self.adapter = omp.OmpAdapter()
        self.stopped = False

    def tearDown(self):
        self.assertEqual(self.config.read_bytes(), b"unrelated configuration")
        self.assertEqual(list(self.ext.parent.glob("*.tmp")), [])

    def install(self):
        self.adapter.ensure_outbound(lambda: self.stopped)

    def test_partial_write_never_published_and_retry_is_idempotent(self):
        write = link_files.files.WriteFile

        def partial(handle, data):
            return write(handle, data[:17])

        def interrupted(handle, data):
            partial(handle, data)
            raise OSError("interrupted")

        for fault in (partial, interrupted):
            with patch.object(link_files.files, "WriteFile", fault), self.assertRaises(omp.ConnectError):
                self.install()
            self.assertFalse(self.ext.exists())
        self.install()
        key = self.adapter.connection()
        self.assertTrue(key)
        self.install()
        self.assertEqual(self.adapter.connection(), key)

    def test_stop_before_or_during_write(self):
        self.stopped = True
        with self.assertRaisesRegex(omp.ConnectError, "Stopped"):
            self.install()
        self.assertFalse(self.ext.parent.exists())
        self.stopped = False
        flush = link_files.files.FlushFileBuffers

        def stop(handle):
            flush(handle)
            self.stopped = True

        with patch.object(link_files.files, "FlushFileBuffers", stop), self.assertRaises(omp.ConnectError) as error:
            self.install()
        self.assertEqual(str(error.exception), mailbox.STOPPED)
        self.assertFalse(self.ext.exists())
        self.stopped = False
        self.install()
        self.assertTrue(self.adapter.connected())

    def test_never_replace_user_file_even_if_added_just_before_rename(self):
        rename = link_files.files.SetFileInformationByHandle

        def insert(handle, operation, info):
            if operation == link_files.files.FileRenameInfo:
                self.ext.write_bytes(b"mine")
            return rename(handle, operation, info)

        with patch.object(link_files.files, "SetFileInformationByHandle", insert), self.assertRaises(omp.ConnectError):
            self.install()
        self.assertEqual(self.ext.read_bytes(), b"mine")
        with self.assertRaises(omp.ConnectError):
            self.install()
        self.assertEqual(self.ext.read_bytes(), b"mine")


if __name__ == "__main__":
    unittest.main()
