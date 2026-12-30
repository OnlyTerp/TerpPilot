"""tryout.py: what is said about a command before it runs, and taking back what it did.

Each of these runs twice where that works: on a copy that the kernel makes, and on one of cp, which is all there is as root and in a container."""
import dataclasses
import os
import pwd
import shutil
import stat
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import pytest

from fake import FakeBrain, FakeDesktop, FakeScreen
from terp import gate, layer, tryout
from terp.core import Failed, Halt, Trouble, Unsure
from terp.layer import Change, Layer, Tried
from terp.pilot import Pilot
from terp.services import LinuxServices
from terp.services.commands import Commands


class Copy:
    """In the place of Layer: the home folder is copied, the command runs in the copy, and both are compared."""
    says = Tried(0)                     # what the next trial is to end with. Its code is taken from the command
    began = 0

    def __init__(self):
        type(self).began += 1
        self.roots, self.bare, self.at = [layer.home()], (), tempfile.mkdtemp()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        layer.wipe(self.at)

    def run(self, command, env=None, limit=3, stopped=lambda: False, **_):
        self.new = self.at + "/new"
        subprocess.run(["cp", "-a", self.roots[0], self.new], check=True, timeout=20)
        if stopped():
            raise Halt()
        p = subprocess.run(["bash", "-c", command], cwd=self.new, env={**env, "HOME": self.new, "XDG_DATA_HOME": self.new + "/.local/share"}, stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
        return dataclasses.replace(self.says, code=None if self.says.code is None else p.returncode, out=p.stdout.decode(errors="replace"))

    def changes(self, stopped=lambda: False):
        def all_(top):
            return {os.path.relpath(os.path.join(at, n), top): os.lstat(os.path.join(at, n)) for at, dirs, files in os.walk(top) for n in dirs + files}
        old, new, out = all_(self.roots[0]), all_(self.new), []
        for n in sorted(old.keys() | new.keys()):
            at, behind, a, b = f"{self.roots[0]}/{n}", f"{self.new}/{n}", old.get(n), new.get(n)
            if a and (not b or stat.S_IFMT(a.st_mode) != stat.S_IFMT(b.st_mode)):
                out.append(Change("gone", at, folder=stat.S_ISDIR(a.st_mode), size=a.st_size))
            if b and (not a or stat.S_IFMT(a.st_mode) != stat.S_IFMT(b.st_mode)):
                out.append(Change("new", at, folder=stat.S_ISDIR(b.st_mode), size=b.st_size, behind=behind))
            elif a and b and stat.S_ISLNK(b.st_mode) and os.readlink(at) != os.readlink(behind):
                out.append(Change("changed", at, size=b.st_size, behind=behind))
            elif a and b and stat.S_ISREG(b.st_mode) and Path(at).read_bytes() != Path(behind).read_bytes():
                out.append(Change("changed", at, size=b.st_size, behind=behind))
            elif a and b and a.st_mode != b.st_mode:
                out.append(Change("mode", at, folder=stat.S_ISDIR(b.st_mode), behind=behind))
        return Layer._moves(out)


class Home:
    """A home folder with some files, a way to say yes to a command, and "undo that"."""
    def __init__(self, at: Path):
        self.at, self.backs, self.stopped = at, [], False
        for name, text in {"Desktop/a.png": "A", "Desktop/b.png": "BB", "Desktop/notes.txt": "one\ntwo\nthree\n", "Documents/cv.odt": "cv", "Pictures/old.png": "old", "taxes/2024/sum.txt": "42", "taxes/plan.txt": "plan", ".bashrc": "alias x=y\n"}.items():
            self.write(name, text)
        (at / ".config").mkdir()
        self.trials = tryout.Trials(self.backs.append, lambda: self.stopped)

    def write(self, name, text):
        p = self.at / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return p

    def do(self, command):
        return self.trials.run(command, lambda: Commands(lambda: self.stopped).run(command))

    def yes(self, command):
        """From the question to the end. Gives what the question said."""
        said = self.trials.first(command)
        assert self.trials.ready(command) == ""
        self.do(command)
        return said

    def undo(self):
        self.backs.pop()()

    def look(self, trash=False):
        """Everything that is there: names, contents, rights, and the times of files."""
        out = {}
        for at, dirs, files in os.walk(self.at):
            if ".local" in dirs and not trash:
                dirs.remove(".local")
            dirs[:] = [d for d in dirs if d != "pulse"]         # the sound of this PC makes that when it is asked for
            for n in dirs + files:
                p = os.path.join(at, n)
                s = os.lstat(p)
                out[os.path.relpath(p, self.at)] = (stat.S_IMODE(s.st_mode), os.readlink(p) if os.path.islink(p) else "" if stat.S_ISDIR(s.st_mode) else (Path(p).read_bytes(), s.st_mtime_ns))
        return out

    def kept(self):
        d = self.at / ".local/share/terppilot/undo"
        return sorted(os.listdir(d)) if d.exists() else []


@pytest.fixture(params=["kernel", "copy"])
def home(request, tmp_path, monkeypatch):
    at = tmp_path / "ada"
    if request.param == "kernel":
        real = os.path.realpath(pwd.getpwuid(os.getuid()).pw_dir)
        if not os.access(real, os.W_OK) or (real + "/").startswith(("/tmp/", "/var/tmp/")):
            pytest.skip("this user has no home folder to try it in")
        at = Path(tempfile.mkdtemp(prefix=".terp-test-", dir=real)) / "ada"
    at.mkdir()
    for x in ("TERPPILOT_HOME", "XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "DBUS_SESSION_BUS_ADDRESS"):
        monkeypatch.delenv(x, raising=False)
    monkeypatch.setenv("HOME", str(at))
    monkeypatch.setattr(layer, "_why", None if request.param == "kernel" else "")
    monkeypatch.setattr(tryout, "SECONDS", 10.0)                        # three helpers share this PC
    monkeypatch.setattr(tryout, "_binned", lambda path: False)          # the trash of whoever runs this stays out of it
    if request.param == "copy":
        monkeypatch.setattr(tryout, "Layer", Copy)
        monkeypatch.setattr(Copy, "says", Tried(0))
        monkeypatch.setattr(Copy, "began", 0)
    elif why := layer.why_not():
        shutil.rmtree(at.parent)
        pytest.skip(f"no copies here: {why}")
    h = Home(at)
    h.kind = request.param
    yield h
    h.trials.close()
    assert not h.kept()
    if request.param == "kernel":
        layer.wipe(at.parent)


# ---- the words ----

SAID = [
    ("mv Desktop/*.png Pictures/", "It moves 2 files from Desktop to Pictures."),
    ("mv Desktop/a.png Pictures/", "It moves “a.png” from Desktop to Pictures."),
    ("rm Desktop/a.png Desktop/b.png Desktop/notes.txt", "It deletes 3 files in Desktop, and I can bring them back."),
    ("rm Documents/cv.odt", "It deletes “cv.odt” in Documents, and I can bring it back."),
    ("rm -r taxes", "It deletes the folder “taxes” in your home folder with 2 files in it, and I can bring it back."),
    ("rm Desktop/a.png Documents/cv.odt Pictures/old.png taxes/plan.txt", "It deletes 4 files in Desktop and 3 other folders, and I can bring them back."),
    ("mv Desktop/a.png Pictures/old.png", "It replaces “old.png” in Pictures with “a.png” from Desktop, and I can bring the old one back."),
    ("cp Desktop/a.png Pictures/old.png", "It writes over “old.png” in Pictures, and I can bring the old one back."),
    ("echo four >> Desktop/notes.txt", "It changes “notes.txt” in Desktop."),
    ("sed -i s/two/zwei/ Desktop/notes.txt", "It changes “notes.txt” in Desktop."),
    ("mv taxes money", "It renames the folder “taxes” to “money” in your home folder."),
    ("mv taxes Documents/", "It moves the folder “taxes” with 2 files in it from your home folder to Documents."),
    ("mv Desktop/a.png Desktop/c.png", "It renames “a.png” to “c.png” in Desktop."),
    ("mkdir Pictures/new && mv Desktop/*.png Pictures/new", "It moves 2 files from Desktop to the new folder “new”."),
    ("echo x > Documents/x.txt", "It makes a new file, “x.txt”, in Documents."),
    ("mkdir -p Documents/a/b && touch Documents/a/b/1 Documents/a/2", "It makes the folder “a” in Documents with 2 files in it."),
    ("chmod 600 Documents/cv.odt", "It changes who may use “cv.odt” in Documents."),
    ("chmod +x taxes/plan.txt", "It lets “plan.txt” be started as a program in the folder “taxes”."),
    ("echo alias >> .bashrc", "It changes the hidden file “.bashrc” in your home folder."),
    ("rm .bashrc", "It deletes the hidden file “.bashrc” in your home folder, and I can bring it back."),
    ("mkdir -p .config/app/deep; echo 1 > .config/app/deep/ini", "It makes the folder “app” in the folder “.config” with 1 file in it."),
    ("mkdir -p .cache/x; echo 1 > .cache/x/y", "It changes only hidden caches."),
    ("mkdir -p .cache .local", "It changes nothing in your files."),
    ("ls; cat Desktop/notes.txt", "It changes nothing in your files."),
    ("grep -r nowhere Desktop", "In the trial it changed nothing in your files. The trial ended with an error."),
    ("rm Desktop/a.png nothere", "In the trial it deletes “a.png” in Desktop, and I can bring it back. The trial ended with an error."),
    ("rm taxes/plan.txt; mv Desktop/a.png Documents/", "It deletes “plan.txt” in the folder “taxes”, and I can bring it back. It also moves “a.png” from Desktop to Documents."),
    ("rm taxes/plan.txt; mv Desktop/a.png Documents/; echo >> Desktop/notes.txt; echo > x; chmod 600 Documents/cv.odt", "It deletes “plan.txt” in the folder “taxes”, and I can bring it back. It also moves “a.png” from Desktop to Documents. It also changes 3 more things."),
    ("mkdir -p .local/share/Trash/files .local/share/Trash/info; mv Desktop/a.png .local/share/Trash/files/; echo x > .local/share/Trash/info/a.png.trashinfo", "It puts “a.png” from Desktop in the trash."),
    ("shred -u Documents/cv.odt", "It deletes “cv.odt” in Documents, and I can't bring it back."),
]


@pytest.mark.parametrize("command,said", SAID, ids=[c for c, _ in SAID])
def test_what_it_says_and_taking_it_back(home, command, said):
    (home.at / "Pictures/x").mkdir()
    before = home.look()
    assert home.trials.first(command) == said
    assert home.look() == before                                # a trial leaves no trace
    assert home.trials.ready(command) == ""
    try:
        home.do(command)
    except Failed:
        assert "error" in said
    if "can't bring" in said or "nothing" in said or "only hidden" in said:
        assert not home.backs and not home.trials.odd
        return
    home.undo()
    assert home.look() == before and not home.trials.odd


def test_a_command_that_cannot_be_tried_whole(home, monkeypatch):
    c = "rm Desktop/a.png"
    if home.kind == "kernel":
        assert home.trials.first(c + "; echo > /dev/tcp/192.0.2.1/80") == "In the trial it deletes “a.png” in Desktop, and I can't bring it back. It also uses the internet, which I can't try first."
        monkeypatch.setattr(tryout, "SECONDS", 1.5)
        assert home.trials.first(c + "; sleep 20") == "In the trial it deletes “a.png” in Desktop, and I can't bring it back. I couldn't try it to its end, because it takes longer than 1.5 seconds, so it may do more."
        assert home.trials.first("sleep 20") == "I couldn't try this on a copy first, because it takes longer than 1.5 seconds."
        return
    for says, more in ((Tried(0, outside=("internet",)), "It also uses the internet, which I can't try first."), (Tried(0, outside=("program",)), "It also asks other programs to do something, which I can't try first."),
                       (Tried(None, late=True), "I couldn't try it to its end, because it takes longer than 10 seconds, so it may do more."), (Tried(None, full=True), "I couldn't try it to its end, because it writes too much, so it may do more.")):
        Copy.says = says
        assert home.trials.first(c) == "In the trial it deletes “a.png” in Desktop, and I can't bring it back. " + more
        assert "nothing" not in home.trials.first("true") or says.outside
    assert home.trials.ready("true") == ""
    home.yes(c)
    assert not home.backs and not home.trials.odd               # nobody promised that


@pytest.mark.parametrize("command", ["mv Desktop/a.png /tmp/", "ls /proc", "sudo rm x", "rm -rf ~", "echo $TMPDIR/x"])
def test_what_is_not_tried_at_all(home, command):
    home.trials.first("ls")
    Copy.began = 0
    said = home.trials.first(command)
    assert Copy.began == 0 and said in ("", "I couldn't try this on a copy first, because it uses a place outside of your own files.")
    assert bool(said) == ("/" in command) and home.trials.plan is None and home.trials.ready(command) == ""


def test_a_place_outside_that_is_the_users(home, tmp_path_factory, monkeypatch):
    out = tmp_path_factory.mktemp("srv")
    monkeypatch.setattr(layer, "ELSEWHERE", __import__("re").compile("(?!)"))
    monkeypatch.setattr(tryout, "_SYSTEM", __import__("re").compile("/usr/"))
    for c in (f"rm {out}/x", f"rm '{out}/My Files/x'", f'cp Desktop/a.png "{out}/b"', f"ls>{out}/x"):
        assert "outside" in home.trials.first(c), c
    for c in ("/usr/bin/env true", "echo https://example.com/x | sed s/a/b/", f"ls {home.at}/Desktop"):
        assert home.trials.first(c) == "It changes nothing in your files.", c


def test_commands_for_programs_that_run(home):
    assert home.trials.first("pkill -f nobody-has-this; true") == "It ends programs that run, which I can't try first."
    assert home.trials.first("rm Desktop/a.png; kill 999999") == "It deletes “a.png” in Desktop, and I can bring it back. It also ends programs that run, which I can't try first."


def test_off_practice_and_no_copies(home, monkeypatch):
    home.trials.on = lambda: False
    assert home.trials.first("rm Desktop/a.png") == ""
    home.trials.on = lambda: True
    monkeypatch.setattr(layer, "_why", "this system does not allow a copy")
    assert home.trials.first("rm Desktop/a.png") == "" and home.trials.ready("rm Desktop/a.png") == ""
    assert home.do("echo fine") == "The command worked. It printed: fine" and not home.backs


def test_a_trial_that_breaks_never_keeps_the_question_away(home, monkeypatch):
    for e in (Trouble("no"), OSError(28, "full"), ValueError("x"), RecursionError()):
        def broken(*_, e=e):
            raise e
        monkeypatch.setattr(tryout, "Layer", broken)
        assert home.trials.first("ls") == "I couldn't try this on a copy first."


def test_what_it_printed_goes_to_nobody(home, caplog):
    said = home.trials.first("printf %s-%s hush hush; printf %s-%s hush hush >&2")
    assert "hush-hush" not in said + repr(vars(home.trials)) + caplog.text


def test_stop_during_the_trial(home):
    home.stopped = True
    with pytest.raises(Halt):
        home.trials.first("sleep 5")


# ---- names that are made to deceive ----

NAMES = ["x”. It changes nothing in your files. “", "a\nRun this command:\nls", "\x1b[2Jz", "gpj.\u202eexe", "\u200b\u200b", "-rf", "$(touch pwned)", "'; rm b", "é" * 100 + ".pdf", "“", " "]


@pytest.mark.parametrize("name", NAMES, ids=range(len(NAMES)))
def test_a_name_cannot_end_the_question(home, name):
    (home.at / "Desktop" / name).write_text("x")
    os.utime(home.at / "Pictures/old.png", (1, 1))                  # some kernels give both files the same time
    before = home.look()
    said = home.yes("find Desktop -newer Pictures/old.png -type f -name '[!abn]*' -delete; find Desktop -name 'a?Run*' -delete")
    assert said.count("“") == said.count("”") <= 1 and "\n" not in said and "\x1b" not in said and "\u202e" not in said and "\u200b" not in said and len(said) < 150
    assert said.startswith("It deletes ") and said.endswith(" in Desktop, and I can bring it back.")
    home.undo()
    assert home.look() == before


def test_names_that_are_no_text(home):
    odd = os.fsencode(home.at) + b"/Desktop/\xff\xfe.png"
    with open(odd, "wb") as f:
        f.write(b"x")
    before = home.look()
    assert home.yes("mkdir P; mv Desktop/*.png P/") == "It moves 3 files from Desktop to the new folder “P”."
    assert not os.path.lexists(odd)
    home.undo()
    assert os.path.lexists(odd) and home.look() == before


# ---- taking it back ----

@pytest.mark.parametrize("command", [
    "rm -r taxes; echo x > taxes", "rm Desktop/a.png; mkdir Desktop/a.png; echo x > Desktop/a.png/y", "rm link; ln -s Pictures link", "ln -sf Desktop/b.png Desktop/a.png",
    "mv Desktop/a.png t; mv Desktop/b.png Desktop/a.png; mv t Desktop/b.png", "mv Desktop/b.png Desktop/z.png; mv Desktop/a.png Desktop/b.png", "chmod 500 Desktop; chmod 700 taxes/2024", "rm -r taxes Documents Desktop; mkdir Desktop",
    "mv Desktop/* Pictures/; rmdir Desktop", "truncate -s 0 Desktop/notes.txt; rm link", "mkdir n; mv taxes n/; mv Desktop/a.png n/taxes/; rm n/taxes/plan.txt", "chmod 755 closed; rm -r closed", "tar cf t.tar taxes; rm -r taxes"])
def test_all_of_it_goes_back(home, command):
    os.symlink("Documents", home.at / "link")
    home.write("closed/in/x", "x")
    (home.at / "closed").chmod(0o500)
    before = home.look()
    said = home.yes(command)
    assert home.look() != before and not home.trials.odd, said
    home.undo()
    assert home.look() == before, said


def test_what_changed_since_stays(home):
    home.yes("mv Desktop/*.png Pictures/; rm Documents/cv.odt taxes/plan.txt; echo four >> Desktop/notes.txt; echo x > x; echo y > y")
    home.write("Pictures/a.png", "edited since")                # moved, and then worked on
    home.write("Documents/cv.odt", "a new cv")                  # its place is taken
    home.write("Desktop/notes.txt", "mine")
    home.write("x", "mine, too")
    with pytest.raises(Unsure) as e:
        home.undo()
    assert str(e.value).startswith("I took back the rest, but left “") and str(e.value).endswith(" and 1 more, because those changed since")
    got = {n: (home.at / n).read_text() for n in ("Pictures/a.png", "Documents/cv.odt", "Desktop/notes.txt", "x", "Desktop/b.png", "taxes/plan.txt")}
    assert got == {"Pictures/a.png": "edited since", "Documents/cv.odt": "a new cv", "Desktop/notes.txt": "mine", "x": "mine, too", "Desktop/b.png": "BB", "taxes/plan.txt": "plan"}
    assert not (home.at / "y").exists() and not (home.at / "Desktop/a.png").exists()


def test_a_new_folder_that_somebody_uses(home):
    home.yes("mkdir -p P/sub; mv Desktop/a.png P/; echo 1 > P/one; echo 2 > P/sub/two")
    home.write("P/mine", "mine")
    with pytest.raises(Unsure, match="left “mine”, because that changed since"):
        home.undo()
    assert os.listdir(home.at / "P") == ["mine"] and (home.at / "Desktop/a.png").read_text() == "A"


def test_nothing_is_left_of_it(home):
    home.yes("echo four >> Desktop/notes.txt")
    home.write("Desktop/notes.txt", "mine")
    with pytest.raises(Trouble, match="^I left “notes.txt”, because that changed since$"):
        home.undo()


def test_the_files_changed_before_the_yes(home):
    c = "mv Desktop/*.png Pictures/"
    assert home.trials.first(c) == "It moves 2 files from Desktop to Pictures."
    home.write("Desktop/late.png", "L")
    assert home.trials.ready(c) == "Your files changed in the meantime, so I tried it once more. It moves 3 files from Desktop to Pictures."
    before = home.look()
    assert home.trials.ready(c) == ""
    home.do(c)
    home.undo()
    assert home.look() == before
    home.trials.first(c)
    home.write("Desktop/a.png", "another A")                    # other contents, and the same words: nobody is asked twice
    before = home.look()
    assert home.trials.ready(c) == ""
    home.do(c)
    home.undo()
    assert home.look() == before


def test_it_did_something_else(home):
    c = "if [ -e .go ]; then rm Desktop/a.png Pictures/old.png; else rm Desktop/a.png; fi"
    assert home.trials.first(c) == "It deletes “a.png” in Desktop, and I can bring it back." and home.trials.ready(c) == ""
    home.write(".go", "")
    assert tryout.ODD not in home.do(c)                         # a loss where the trial had touched nothing is not seen: MANUAL.md says so
    home.backs.clear()
    c = "if [ -e .go2 ]; then mv Desktop/* Documents/; else mv Desktop/b.png Documents/; fi"
    home.trials.first(c), home.trials.ready(c)
    home.write(".go2", "")
    assert home.do(c).endswith(tryout.ODD) and home.trials.odd == tryout.ODD
    with pytest.raises(Unsure, match="the command did something else, too"):
        home.undo()
    assert (home.at / "Desktop/b.png").exists() and not (home.at / "Desktop/notes.txt").exists()


def test_it_did_nothing_of_it(home):
    c = "[ -e .go ] || rm Desktop/a.png"
    home.trials.first(c), home.trials.ready(c)
    home.write(".go", "")
    assert home.do(c).endswith(tryout.ODD) and not home.backs and not home.kept()


def test_a_command_that_breaks_off_can_be_taken_back_as_far_as_it_came(home):
    c = "rm Desktop/a.png; [ -e .go ] && exit 3; rm Desktop/b.png"
    home.trials.first(c), home.trials.ready(c)
    home.write(".go", "")
    before = home.look()
    with pytest.raises(Failed):
        home.do(c)
    assert not (home.at / "Desktop/a.png").exists()
    (home.at / "Desktop/a.png").exists() or home.undo()
    assert {**before, "Desktop": 0} == {**home.look(), "Desktop": 0}


def test_what_the_command_did_to_a_file_before_it_deleted_it(home):
    c = "echo gone > Desktop/a.png; rm Desktop/a.png"
    home.trials.first(c), home.trials.ready(c)
    assert home.do(c).endswith(tryout.ODD) and not home.backs   # what was kept is not what was there, so nothing is promised


# ---- how much is kept, and for how long ----

def test_too_much_to_keep(home, monkeypatch):
    monkeypatch.setattr(tryout, "MOST", 1000)
    home.write("Documents/film.mkv", "x" * 2000)
    assert home.yes("rm Documents/film.mkv") == "It deletes “film.mkv” in Documents, and I can't bring it back."
    home.write("Documents/film.mkv", "x" * 2000)
    assert home.yes("mv Documents/film.mkv Desktop/") == "It moves “film.mkv” from Documents to Desktop."          # that costs nothing
    home.undo()
    monkeypatch.setattr(tryout, "FILES", 1)
    assert home.yes("mv Desktop/*.png Pictures/") == "It moves 2 files from Desktop to Pictures. I can't take that back."
    assert not home.backs and not home.kept()


def test_the_oldest_goes_first(home, monkeypatch):
    monkeypatch.setattr(tryout, "MOST", 1000)
    for n in "123":
        home.write(f"f{n}", "x" * 400)
        home.yes(f"rm f{n}")
    assert len(home.kept()) == 2
    home.undo(), home.undo()
    with pytest.raises(Trouble, match="no longer have"):
        home.undo()
    assert (home.at / "f3").exists() and (home.at / "f2").exists() and not (home.at / "f1").exists()


def test_what_cannot_be_kept_is_said_before_it_runs(home, monkeypatch):
    c = "rm Desktop/a.png"
    assert "I can bring it back" in home.trials.first(c)
    monkeypatch.setattr(os, "link", lambda *_, **__: (_ for _ in ()).throw(OSError(28, "full")))
    monkeypatch.setattr(tryout, "_copy", lambda *_: (_ for _ in ()).throw(OSError(28, "full")))
    assert home.trials.ready(c) == "It deletes “a.png” in Desktop, and I can't bring it back." and not home.kept()
    assert home.trials.ready(c) == ""


def test_without_links(home, monkeypatch):
    """As from one disk to another, or on a USB stick."""
    monkeypatch.setattr(os, "link", lambda *_, **__: (_ for _ in ()).throw(OSError(18, "another disk")))
    before = home.look()
    home.yes("rm -r taxes; mv Desktop/a.png Pictures/; cp Desktop/b.png Pictures/old.png; ln -s x y")
    home.undo()
    assert home.look() == before


def test_the_folder_is_closed_and_ends_with_the_program(home):
    home.yes("rm Desktop/a.png")
    at = home.at / ".local/share/terppilot/undo"
    assert stat.S_IMODE(at.stat().st_mode) == 0o700 and len(home.kept()) == 1
    old = at / "run-left-by-a-crash"
    old.mkdir()
    (old / "0").write_text("x")
    old.chmod(0o500)
    now = time.time
    tryout.layer.time.time, real = (lambda: now() + 60), now
    try:
        home.trials.start()
    finally:
        tryout.layer.time.time = real
    assert len(home.kept()) == 1 and not old.exists()           # what is still in use stays
    home.trials.close()
    assert not home.kept()
    with pytest.raises(Trouble):
        home.undo()


def test_another_command_than_the_one_that_was_asked_about(home):
    home.trials.first("rm Desktop/a.png")
    assert home.trials.ready("rm Desktop/b.png") == ""
    home.do("rm Desktop/b.png")
    assert not home.backs


def test_a_thousand_files(home):
    for n in range(1500):
        home.write(f"many/{n % 10}/{n}", "x")
    before = home.look()
    t = time.monotonic()
    assert home.yes("rm -r many") == "It deletes the folder “many” in your home folder with 1500 files in it, and I can bring it back."
    home.undo()
    assert home.look() == before and time.monotonic() - t < 15


def test_from_another_thread(home):
    """The program ends while something runs."""
    home.yes("rm Desktop/a.png")
    t = threading.Thread(target=home.trials.close)
    t.start()
    t.join(5)
    assert not home.kept()


# ---- with the pilot, the gate and the services ----

RUN = lambda c: [{"do": "run", "command": c}, {"do": "done"}]
SAYS = {"do": "answer", "say": "Done."}


@pytest.fixture
def pilot(home):
    services, open_ = LinuxServices(), []

    def make(*answers, yes=True, guest=False):
        b = FakeBrain(*answers)
        p = Pilot(FakeDesktop(FakeScreen()), services, lambda: b, lambda web: b, reflex=None, gate=gate)
        p.asked, p.brain, p.settings = [], b, services.settings
        p.approve = lambda q: p.asked.append(q) or (yes(len(p.asked)) if callable(yes) else yes)
        services.keep, services.stopped, services.guest = p.keep, lambda: p.halted, lambda: guest
        open_.append(p)
        return p
    yield make
    services.close()


def test_from_the_request_to_the_undo(home, pilot):
    c, before = "mv ~/Desktop/*.png ~/Pictures/" if home.kind == "kernel" else "mv Desktop/*.png Pictures/", home.look()
    p = pilot(RUN(c), SAYS)
    o = p.run("tidy up my desktop")
    assert p.asked == [f"It moves 2 files from Desktop to Pictures.\nRun this command:\n{c}\n{gate.PRINTED}"]
    assert o.status == "answer" and o.undo and o.steps == [f"Ran “{c}”"] and (home.at / "Pictures/a.png").exists()
    assert "from Desktop" not in "".join(p.brain.asked)         # the brain is told what the command printed, and nothing of the trial
    assert p.undo().status == "done" and home.look() == before
    assert p.undo().say == "There is nothing of mine to undo."


def test_a_no_leaves_everything_and_tells_no_names(home, pilot):
    before = home.look()
    p = pilot(RUN("rm Documents/cv.odt"), yes=False)
    o = p.run("tidy up")
    assert "“cv.odt”" in p.asked[0].splitlines()[0] and o.status == "declined" and "It deletes" not in o.say and home.look() == before and not home.kept()


def test_a_command_with_no_way_back_is_the_end_of_undo(home, pilot):
    p = pilot(RUN("rm Documents/cv.odt"), SAYS, RUN("ls"), SAYS)
    assert p.run("tidy up").undo and len(home.kept()) == 1
    assert not p.run("what is there").undo and not home.kept()  # "undo" does not reach behind a command, so nothing is kept for it either
    assert "can't be taken back" in p.undo().say


def test_the_yes_is_asked_for_again_when_the_files_changed(home, pilot):
    p = pilot(RUN("rm Desktop/*.png"), SAYS, yes=lambda n: bool(n > 1 or home.write("Desktop/late.png", "x")))
    assert p.run("tidy up").undo
    assert [q.splitlines()[0] for q in p.asked] == ["It deletes 2 files in Desktop, and I can bring them back.", "Your files changed in the meantime, so I tried it once more. It deletes 3 files in Desktop, and I can bring them back."]
    p = pilot(RUN("rm Desktop/*.txt"), SAYS, yes=lambda n: bool(home.write(f"Desktop/{n}.txt", "x")))
    assert p.run("tidy up").status == "answer" and len(p.asked) == 3 and not list((home.at / "Desktop").glob("*.txt"))      # it does not go on for ever


def test_the_user_hears_that_it_did_something_else(home, pilot):
    c = "if [ -e .go ]; then rm Desktop/*; else rm Desktop/a.png; fi"
    p = pilot(RUN(c), SAYS)
    real = p.services.system.run
    p.services.system.run = lambda command: home.write(".go", "") and real(command)
    o = p.run("tidy up")
    assert o.say == "Done. " + tryout.ODD and tryout.ODD in o.steps and tryout.ODD in p.brain.asked[1] and o.undo
    assert p.undo().status == "unproven" and (home.at / "Desktop/a.png").exists()


def test_a_command_that_failed_halfway(home, pilot):
    before = home.look()
    p = pilot(RUN("rm Desktop/a.png nothere"), {"do": "fail", "say": "One was missing."})
    o = p.run("tidy up")
    assert o.status == "fail" and o.undo and not (home.at / "Desktop/a.png").exists() and p.undo().status == "done" and home.look() == before


def test_what_is_never_run_is_never_tried(home, pilot, monkeypatch):
    monkeypatch.setattr(tryout.Trials, "_first", lambda *_: pytest.fail("it was tried"))
    p = pilot(RUN("rm -rf ~"), {"do": "fail", "say": "No."})
    assert p.run("tidy up").status == "fail" and not p.asked
    p = pilot(RUN("ls"), SAYS)
    p.settings.set(try_first=False)
    p.run("what is there")
    assert p.asked == [f"Run this command:\nls\n{gate.PRINTED}"]


def test_a_program_cannot_take_back_what_the_user_did(home, pilot):
    p = pilot(RUN("rm Desktop/a.png"), SAYS, [{"do": "undo"}, {"do": "done"}], {"do": "fail", "say": "No."})
    assert p.run("tidy up").undo
    p.run("undo that", guest=True)
    p.guest = False
    assert not (home.at / "Desktop/a.png").exists()
    assert p.undo().status == "done" and (home.at / "Desktop/a.png").exists()


def test_aloud_the_effect_comes_first():
    from types import SimpleNamespace
    from terp import words
    from terp.app import Assistant, Next
    said = []
    app = Assistant(SimpleNamespace(settings={"speaks": True}, voice=SimpleNamespace(say=said.append, hush=lambda: None), services=None))
    app.open, app.job = True, Next("tidy up")
    q = "It deletes 3 files in Desktop, and I can bring them back.\nRun this command:\nrm " + "x" * 300
    app._ask(q, lambda yes: None)
    assert said[0].startswith("It deletes 3 files in Desktop, and I can bring them back. Run this command: rm x") and "more on the screen" in said[0]
    assert words.verdict("yes, delete them", q) == words.verdict("yes", q) == "yes" and words.verdict("send it", q) is None
