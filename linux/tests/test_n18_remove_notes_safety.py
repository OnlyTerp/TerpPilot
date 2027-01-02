"""Regression tests for symlink and malformed-line safety in linux/remove.sh."""
import shutil
import subprocess
from pathlib import Path

TOP = Path(__file__).resolve().parent.parent


def _run_remove(tmp_path: Path, *args: str, home: Path) -> subprocess.CompletedProcess:
    # Copy remove.sh with LF endings so bash runs identically on Windows/WSL CRLF clones and Linux.
    script = tmp_path / "remove.sh"
    script.write_bytes((TOP / "remove.sh").read_bytes().replace(b"\r\n", b"\n"))
    script.chmod(0o755)
    # Minimal stand-in bin so desktop tools never touch the host session.
    bin_ = tmp_path / "bin"
    bin_.mkdir(exist_ok=True)
    for cmd in "bash sh sed grep head tail cat tr sort uname readlink dirname basename timeout mkdir chmod cp rm ln mv env id printf diff touch find sleep".split():
        if at := shutil.which(cmd):
            dst = bin_ / cmd
            if not dst.exists():
                dst.symlink_to(at)
    env = {
        "PATH": str(bin_),
        "HOME": str(home),
        "LANG": "C.UTF-8",
    }
    return subprocess.run(
        [str(bin_ / "bash"), str(script), *args],
        env=env,
        input="",
        capture_output=True,
        text=True,
        timeout=30,
    )


def test_remove_does_not_overwrite_symlinked_installed_notes(tmp_path):
    home = tmp_path / "home"
    mine = home / ".local/share/terppilot"
    mine.mkdir(parents=True)
    victim = tmp_path / "victim.txt"
    original = "\nextension nonexistent@example\nkeep me intact\n"
    victim.write_text(original, encoding="utf-8")
    notes = mine / "installed"
    notes.symlink_to(victim)

    r = _run_remove(tmp_path, "--yes", home=home)
    assert r.returncode == 0, r.stderr
    assert notes.is_symlink() and notes.readlink() == victim
    assert victim.read_text(encoding="utf-8") == original


def test_remove_handles_whitespace_and_truncated_notes_lines(tmp_path):
    home = tmp_path / "home"
    mine = home / ".local/share/terppilot"
    mine.mkdir(parents=True)
    notes = mine / "installed"
    notes.write_text("   \nextension\npackages apt grim\n", encoding="utf-8")

    r = _run_remove(tmp_path, "--yes", home=home)
    assert r.returncode == 0, r.stderr
    assert "unbound variable" not in r.stderr
    assert "TerpPilot is off this PC" in r.stdout


def test_remove_does_not_follow_symlinked_extension_or_dotdot(tmp_path):
    home = tmp_path / "home"
    mine = home / ".local/share/terppilot"
    exts = home / ".local/share/gnome-shell/extensions"
    mine.mkdir(parents=True)
    exts.mkdir(parents=True)

    # Symlinked extension directory pointing to an unrelated directory with metadata.json.
    target = tmp_path / "foreign-ext"
    target.mkdir()
    (target / "metadata.json").write_text("{}", encoding="utf-8")
    link = exts / "terppilot@onlyterp.github.io"
    link.symlink_to(target)

    # Also put metadata.json in parent dir so "extension .." would match the old regex check.
    (exts.parent / "metadata.json").write_text("{}", encoding="utf-8")
    (mine / "installed").write_text(
        "extension terppilot@onlyterp.github.io\nextension ..\n",
        encoding="utf-8",
    )

    r = _run_remove(tmp_path, "--yes", home=home)
    assert r.returncode == 0, r.stderr
    assert link.is_symlink() and target.is_dir() and (target / "metadata.json").is_file()
    assert (exts.parent / "metadata.json").is_file()


def test_remove_still_deletes_real_extension_directory(tmp_path):
    home = tmp_path / "home"
    mine = home / ".local/share/terppilot"
    ext = home / ".local/share/gnome-shell/extensions/terppilot@onlyterp.github.io"
    mine.mkdir(parents=True)
    ext.mkdir(parents=True)
    (ext / "metadata.json").write_text("{}", encoding="utf-8")
    (mine / "installed").write_text("extension terppilot@onlyterp.github.io\n", encoding="utf-8")

    r = _run_remove(tmp_path, "--yes", home=home)
    assert r.returncode == 0, r.stderr
    assert not ext.exists()
    assert not (mine / "installed").exists()
