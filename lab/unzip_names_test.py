"""Unpacking on Windows keeps every file, even when several names become one."""
import sys
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import tidy


class UnzipNames(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "downloads"
        self.folder.mkdir()
        self.archive = self.folder / "pack.zip"
        self.output = self.folder / "pack"

    def pack(self, *names):
        with warnings.catch_warnings(), zipfile.ZipFile(self.archive, "w") as z:
            warnings.filterwarnings("ignore", "Duplicate name:", UserWarning)
            for i, name in enumerate(names):
                z.writestr(name, b"" if name.endswith("/") else f"entry-{i}".encode())

    def unpack(self, expected):
        renamed = []
        folder, count = tidy.unzip(str(self.archive), renamed=renamed)
        self.assertEqual(Path(folder), self.output)
        files = {p.relative_to(self.output).as_posix(): p.read_bytes()
                 for p in self.output.rglob("*") if p.is_file()}
        self.assertEqual(files, {name: f"entry-{i}".encode() for name, i in expected.items()})
        self.assertEqual(count, len(files))
        return renamed

    def test_case_and_internet_mark(self):
        self.pack("Readme.txt", "README.txt")
        mark = b"[ZoneTransfer]\r\nZoneId=3\r\n"
        Path(str(self.archive) + ":Zone.Identifier").write_bytes(mark)
        names = {"Readme.txt": 0, "README (2).txt": 1}
        self.assertEqual(self.unpack(names), [("README.txt", "README (2).txt")])
        for name in names:
            self.assertEqual((self.output / (name + ":Zone.Identifier")).read_bytes(), mark)

    def test_forbidden_character(self):
        self.pack("q/a?.txt", "q/a_.txt")
        self.unpack({"q/a_.txt": 0, "q/a_ (2).txt": 1})

    def test_trailing_dot_in_folder(self):
        self.pack("n./x.txt", "n/x.txt")
        self.unpack({"n/x.txt": 0, "n/x (2).txt": 1})

    def test_duplicate_entries(self):
        self.pack("same.txt", "same.txt", "same.txt")
        self.unpack({"same.txt": 0, "same (2).txt": 1, "same (3).txt": 2})

    def test_casefold_and_number_already_taken(self):
        self.pack("straße.txt", "STRASSE.txt", "STRASSE (2).txt")
        self.unpack({"straße.txt": 0, "STRASSE (3).txt": 1, "STRASSE (2).txt": 2})

    def test_files_and_folders_in_either_order(self):
        self.pack("pack/doc", "pack/doc/chapter", "pack/empty/", "pack/empty", "pack/doc (2)")
        self.unpack({"doc (3)": 0, "doc/chapter": 1, "empty (2)": 3, "doc (2)": 4})
        self.assertTrue((self.output / "empty").is_dir())

    def test_corrupt_entry_after_collision(self):
        self.pack("one", "ONE", "bad")
        self.archive.write_bytes(self.archive.read_bytes().replace(b"entry-2", b"broken!", 1))
        renamed = []
        with self.assertRaisesRegex(tidy.Trouble, "damaged"):
            tidy.unzip(str(self.archive), renamed=renamed)
        self.assertFalse(self.output.exists())
        self.assertEqual(renamed, [])

    def test_traversal(self):
        self.pack("one", "ONE", "../../out.txt")
        with self.assertRaisesRegex(tidy.Trouble, "somewhere else"):
            tidy.unzip(str(self.archive))
        self.assertFalse(self.output.exists())
        self.assertFalse((self.folder.parent / "out.txt").exists())

    def test_new_name_is_checked_too(self):
        self.pack("one", "ONE")
        realpath = tidy.os.path.realpath
        def resolve(path):
            return str(self.folder / "out") if Path(path).name == "ONE (2)" else realpath(path)
        with patch.object(tidy.os.path, "realpath", resolve), self.assertRaisesRegex(tidy.Trouble, "somewhere else"):
            tidy.unzip(str(self.archive))
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
