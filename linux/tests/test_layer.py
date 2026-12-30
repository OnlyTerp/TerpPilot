"""layer.py on the kernel that is here: a command in the copy changes nothing outside, reaches nobody, and leaves nothing behind.

Everything is asked of both ways to a copy: the one that TerpPilot makes itself, and the one of bubblewrap, for Ubuntu. Needs an ordinary user whose system allows namespaces, or bubblewrap 0.11.
As root, and in most containers, it is left out, and says why."""
import os
import pwd
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import pytest

from terp import layer
from terp.core import Halt, Trouble
from terp.layer import Layer


@pytest.fixture(params=["itself", "bubblewrap"])
def home(request, monkeypatch):
    real = os.path.realpath(pwd.getpwuid(os.getuid()).pw_dir)
    if not os.access(real, os.W_OK) or (real + "/").startswith(("/tmp/", "/var/tmp/")):
        pytest.skip("this user has no home folder to try it in")
    top = Path(tempfile.mkdtemp(prefix=".terp-test-", dir=real))
    at = top / "ada"
    (at / "doc/sub").mkdir(parents=True)
    for n in ("doc/t", "doc/sub/u", "x.png"):
        (at / n).write_text(n)
    for x in ("TERPPILOT_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME"):
        monkeypatch.delenv(x, raising=False)
    monkeypatch.setenv("HOME", str(at))
    by = request.param == "bubblewrap"
    if by and not layer.bubblewrap():
        pytest.skip("no bubblewrap here that can do it")
    monkeypatch.setattr(layer, "_by_bwrap", by)
    monkeypatch.setattr(layer, "_bare", {})
    try:
        if why := layer._try():
            assert not os.environ.get("TERP_COPIES") and any(x in why for x in ("EPERM", "EACCES", "as root", "did not answer")), why
            pytest.skip(f"no copies here: {why}")
        monkeypatch.setattr(layer, "_why", "")
        yield at
    finally:
        layer.wipe(top)


def tried(command, **more):
    lay = Layer()
    try:
        got = lay.run(command, **{"limit": 10, **more})
        return got, [(c.kind, os.path.relpath(c.path, layer.home()), os.path.relpath(c.was, layer.home()) if c.was else "") for c in lay.changes()]
    finally:
        lay.drop()
        assert not lay.at.exists()                              # nothing is left behind, whatever happened


@pytest.mark.parametrize("command,changes", [
    ("mv x.png doc/", [("moved", "doc/x.png", "x.png")]),
    ("rm -r doc", [("gone", "doc", ""), ("gone", "doc/sub", ""), ("gone", "doc/sub/u", ""), ("gone", "doc/t", "")]),
    ("rm -r doc; mkdir doc; echo new > doc/n", [("new", "doc/n", ""), ("gone", "doc/sub", ""), ("gone", "doc/sub/u", ""), ("gone", "doc/t", "")]),
    ("echo more >> doc/t", [("changed", "doc/t", "")]), ("chmod 600 doc/t", [("mode", "doc/t", "")]), ("touch doc/t; cat doc/t > y; mv y doc/t", []),
    ("rm doc/t; mkdir doc/t", [("gone", "doc/t", ""), ("new", "doc/t", "")]), ("rm -r doc/sub; ln -s x.png doc/sub", [("gone", "doc/sub", ""), ("new", "doc/sub", ""), ("gone", "doc/sub/u", "")]),
    ("ls -lR; cat x.png; id", [])])
def test_what_is_different_and_that_nothing_is(home, command, changes):
    look = lambda: sorted((str(p), p.lstat().st_mtime_ns, p.lstat().st_mode, p.lstat().st_ino) for p in home.rglob("*"))
    before = look()
    got, found = tried(command)
    assert got.whole and sorted(found) == sorted(changes)
    assert look() == before


def test_it_is_the_same_user_in_the_same_place(home):
    got, _ = tried("id -u; pwd; echo $HOME; cat x.png")
    assert got.out == f"{os.getuid()}\n{home}\n{home}\nx.png"


@pytest.mark.parametrize("command,whom", [
    ("exec 3<>/dev/tcp/127.0.0.1/{port}", "internet"), ("python3 -c 'import socket; socket.create_connection((\"127.0.0.1\", {port}), 2)'", "internet"),
    ("python3 -c 'import socket; socket.socket(1).connect(\"{sock}\")'", "program"), ("python3 -c 'import socket; socket.socket(1).connect(\"\\0terp-{port}\")'", "program")])
def test_it_reaches_nobody_and_says_whom_it_wanted(home, command, whom):
    came = []
    with socket.create_server(("127.0.0.1", 0)) as a, socket.socket(socket.AF_UNIX) as b, socket.socket(socket.AF_UNIX) as c:
        port = a.getsockname()[1]
        b.bind(str(home / "s"))
        c.bind(f"\0terp-{port}")
        for s in (a, b, c):
            s.listen()
            s.settimeout(.5)
        got, _ = tried(command.format(port=port, sock=home / "s"))
        for s in (a, b, c):
            try:
                came.append(s.accept())
            except TimeoutError:
                pass
    assert whom in got.outside and not got.whole and not came


def test_programs_that_run_are_not_there(home):
    p = subprocess.Popen(["sleep", "60"])
    try:
        got, _ = tried(f"kill -9 {p.pid}; kill -9 -1; pkill -9 sleep; ls /proc | grep -c '^[0-9]'")
        assert p.poll() is None and int(got.out.split()[-1]) < 12
    finally:
        p.kill()
        p.wait()


def test_the_system_and_scratch_files_stay_as_they_are(home):
    f = Path(tempfile.mkstemp(prefix="terp-layer-")[1])
    try:
        got, found = tried(f"rm {f}; echo x > /tmp/terp-new-{os.getpid()}; echo x > /etc/terp; ls /tmp /var/tmp; unshare -Ur true; mount -t tmpfs none /mnt")
        assert f.exists() and not Path(f"/tmp/terp-new-{os.getpid()}").exists() and not found and got.code and f.name not in got.out.split("\n")
    finally:
        f.unlink()


def test_it_has_an_end(home):
    t = time.monotonic()
    got, _ = tried("rm x.png; sleep 60 & sleep 60", limit=.5)
    assert got.late and got.code is None and not got.whole and time.monotonic() - t < 5
    got, _ = tried("cat /dev/zero > big", room=20_000_000)
    assert not got.whole and not (home / "big").exists()
    with pytest.raises(Halt):
        tried("sleep 60", stopped=lambda: True)
    with Layer() as lay, pytest.raises(Halt):
        lay.run("rm -r doc")
        lay.changes(lambda: True)


def test_what_it_started_ends_with_it(home):
    mark = f"6{os.getpid()}"
    got, _ = tried(f"(setsid nohup sleep {mark} >/dev/null 2>&1 &) ; echo done")
    assert got.out == "done\n"
    time.sleep(.2)
    assert mark not in subprocess.run(["ps", "ax", "-o", "args"], capture_output=True, text=True, timeout=10).stdout


def test_a_home_folder_behind_a_link(home, monkeypatch):
    link = home.parent / "link"
    link.symlink_to(home)
    monkeypatch.setenv("HOME", str(link))
    got, found = tried('rm ~/x.png; mv "$HOME/doc/t" ~/t')
    assert got.whole and sorted(found) == [("gone", "x.png", ""), ("moved", "t", "doc/t")] and (home / "x.png").exists()


def test_a_folder_that_is_somewhere_else(home):
    """~/Videos is a link to another disk."""
    out = home.parent / "disk/Videos"
    out.mkdir(parents=True)
    (out / "v").write_text("v")
    (home / "Videos").symlink_to(out)
    assert layer.covered() == [str(home), str(out)]
    with Layer() as lay:
        assert lay.run("rm Videos/v; mv x.png Videos/", limit=10).whole and not lay.bare
        assert sorted((c.kind, c.path) for c in lay.changes()) == [("gone", f"{out}/v"), ("moved", f"{out}/x.png")]
    assert os.listdir(out) == ["v"]


def test_names_that_are_no_text(home):
    odd = os.fsdecode(b"\xff\n, :\\") + "“"
    (home / odd).mkdir()
    (home / odd / "a").write_text("a")
    with Layer([home / odd]) as lay:
        got = lay.run("rm a; echo > b", cwd=home / odd, limit=10)
        assert got.whole and sorted((c.kind, os.path.basename(c.path)) for c in lay.changes()) == [("gone", "a"), ("new", "b")]


def test_a_home_folder_among_scratch_files(home):
    with Layer(["/tmp"]) as lay, pytest.raises(Trouble, match="scratch"):
        lay.run("true", cwd="/tmp", limit=5)


def test_a_disk_that_cannot_be_copied_is_only_read(home, monkeypatch):
    """Many a USB stick has a file system that the kernel does not lay anything over. /proc is one of those, too."""
    monkeypatch.setattr(Layer, "_where", lambda self: "/var/tmp")
    with Layer([home, "/proc"]) as lay:
        assert lay.run("rm x.png", limit=10).whole and lay.bare == ("/proc",)
        assert [c.kind for c in lay.changes()] == ["gone"]


def test_a_disk_inside_of_the_home_folder(home, monkeypatch):
    """The kernel refuses that. It comes and goes, so it is looked at each time."""
    monkeypatch.setattr(layer, "_mounted", lambda: [("/", True), (f"{home}/cloud", True)])
    assert layer.why_not() == "another disk is mounted inside of your home folder"
    monkeypatch.setattr(layer, "_mounted", lambda: [("/", True), (f"{home}-of-somebody", True)])
    assert layer.why_not() == ""


def test_the_same_copy_twice(home):
    with Layer() as lay:
        assert lay.run("rm x.png", limit=10).whole and lay.run("ls; echo 1 > n", limit=10).out == "doc\n" and [c.kind for c in lay.changes()] == ["new", "gone"]


def test_the_kernel_says_no(home, monkeypatch, tmp_path):
    bad = tmp_path / "inside.py"
    bad.write_text("import os, sys\nos.write(int(sys.argv[1]), b'{\"why\": \"unshare: EPERM\"}\\n')")
    monkeypatch.setattr(layer, "INSIDE", bad)
    monkeypatch.setattr(layer, "held_back", lambda: False)
    monkeypatch.setattr(layer, "_why", None)
    assert layer.why_not() == "this system does not allow a copy (unshare: EPERM)"
    assert not [n for n in os.listdir(home / ".cache/terppilot") if "terppilot" in n]


@pytest.mark.parametrize("itself,there,helps,says,by", [("", True, True, "", False), ("no", True, True, "", True), ("no", True, False, "no", False), ("no", False, True, "no", False)])
def test_which_way_is_taken(itself, there, helps, says, by, monkeypatch):
    """TerpPilot itself if it may, then bubblewrap. If neither can, what is said is why it cannot itself."""
    monkeypatch.setattr(layer, "_why", None)
    monkeypatch.setattr(layer, "_by_bwrap", False)
    monkeypatch.setattr(layer, "_hangs", lambda: "")
    monkeypatch.setattr(layer, "held_back", lambda: False)
    monkeypatch.setattr(layer, "bubblewrap", lambda: there)
    monkeypatch.setattr(layer, "_try", lambda: ("" if helps else "bubblewrap cannot") if layer._by_bwrap else itself)
    assert layer.why_not() == says and layer._by_bwrap is by
    monkeypatch.setattr(layer, "held_back", lambda: True)
    assert layer.shut_in() is by
    monkeypatch.setattr(layer, "_why", None)
    assert ("this Ubuntu" in layer.why_not() and "EACCES" not in layer.why_not()) if says else layer.why_not() == ""       # in words for people


@pytest.mark.parametrize("text,mode,fine", [("--overlay-src SRC", 0o755, True), ("--overlay-src SRC", 0o4755, False), ("--ro-bind SRC DEST", 0o755, False)])
def test_a_bubblewrap_that_can_do_it(text, mode, fine, tmp_path, monkeypatch):
    at = tmp_path / "bwrap"
    at.write_text(f"#!/bin/sh\necho '{text}'\n")
    at.chmod(mode)
    monkeypatch.setattr(layer, "BWRAP", str(at))
    assert layer.bubblewrap() is fine
    monkeypatch.setattr(layer, "BWRAP", str(tmp_path / "none"))
    assert not layer.bubblewrap()


def test_leftovers_of_a_crash(home):
    dead, foreign = Path(tempfile.mkdtemp(prefix=f"terppilot-{os.getuid()}-", dir="/var/tmp")), Path(tempfile.mkdtemp(prefix="terppilot-x-", dir="/var/tmp"))
    (dead / "0work/work").mkdir(parents=True)
    (dead / "0work/work").chmod(0)
    with Layer() as lay:
        now, real = time.time, time.time
        layer.sweep()
        assert dead.exists()                                    # it may be one that is being made
        try:
            layer.time.time = lambda: now() + 60
            layer.sweep()
        finally:
            layer.time.time = real
        assert not dead.exists() and foreign.exists() and lay.at.exists() and lay.run("true", limit=10).whole
    foreign.rmdir()


def test_two_at_once(home):
    got = []
    all_ = [threading.Thread(target=lambda n=n: got.append(tried(f"echo {n} > n; sleep .2; cat n"))) for n in range(4)]
    [t.start() for t in all_], [t.join(30) for t in all_]
    assert sorted(g.out for g, _ in got) == ["0\n", "1\n", "2\n", "3\n"] and all(c == [("new", "n", "")] for _, c in got)


def test_nothing_of_ours_goes_in(home):
    with open(home / "x.png") as f:
        os.set_inheritable(f.fileno(), True)
        got, _ = tried("ls /proc/self/fd; ulimit -c; stat -c %a /dev/shm")
    assert got.whole and got.out.split()[:3] == ["0", "1", "2"] and len(got.out.split()) <= 6

