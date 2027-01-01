"""Taking something back out of the trash of another disk. The disk and GIO are made up here, and GIO writes the place down as the real one does: from the top of the disk, without links."""
import os
import sys
import types
from pathlib import Path
from urllib.parse import quote

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from terp.core import Trouble                       # noqa: E402
from terp.services import files                     # noqa: E402


@pytest.fixture
def disk(tmp_path, monkeypatch):
    disk, home = tmp_path / "disk", tmp_path / "home"
    (disk / "Documents").mkdir(parents=True)
    home.mkdir()
    bin_ = disk / f".Trash-{os.getuid()}"

    class File:
        def __init__(self, path):
            self.path = Path(path)

        def trash(self, _stop):
            for kind in ("files", "info"):
                (bin_ / kind).mkdir(parents=True, exist_ok=True, mode=0o700)
            real = self.path.parent.resolve() / self.path.name
            (bin_ / "info" / (real.name + ".trashinfo")).write_text(f"[Trash Info]\nPath={quote(str(real.relative_to(disk)))}\nDeletionDate=2026-01-01T00:00:00\n")
            os.rename(real, bin_ / "files" / real.name)
    gi, lib = types.ModuleType("gi"), types.ModuleType("gi.repository")
    lib.Gio = types.SimpleNamespace(File=types.SimpleNamespace(new_for_path=File))
    lib.GLib = types.SimpleNamespace(Error=type("Error", (Exception,), {}))
    gi.repository = lib
    monkeypatch.setitem(sys.modules, "gi", gi)
    monkeypatch.setitem(sys.modules, "gi.repository", lib)
    monkeypatch.setattr(files, "_home_trash", lambda: home / "Trash")
    monkeypatch.setattr(files, "mounts", lambda: [str(disk)])
    monkeypatch.setattr(os.path, "ismount", lambda p: str(p) in ("/", str(disk)))
    return disk


def test_a_folder_that_is_a_link_to_another_disk(disk, tmp_path):
    (tmp_path / "home" / "Documents").symlink_to(disk / "Documents")
    f = tmp_path / "home" / "Documents" / "tax 2025.txt"
    f.write_text("keep me")
    back = files.trash(f)
    assert not f.exists()
    back()
    assert f.read_text() == "keep me" and files.trashed() == 0
    assert not list((disk / f".Trash-{os.getuid()}" / "info").iterdir())


def test_a_disk_that_is_mounted_somewhere_else(disk, monkeypatch):
    monkeypatch.setattr(files, "mounts", lambda: [])        # such as /data: it is not one of the usual places
    f = disk / "Documents" / "plan.txt"
    f.write_text("keep me")
    back = files.trash(f)
    assert not f.exists()
    back()
    assert f.read_text() == "keep me"


def test_what_has_that_name_now_stays(disk):
    f = disk / "Documents" / "plan.txt"
    f.write_text("old")
    back = files.trash(f)
    f.write_text("new")
    with pytest.raises(Trouble, match="has that name now"):
        back()
    assert f.read_text() == "new"
