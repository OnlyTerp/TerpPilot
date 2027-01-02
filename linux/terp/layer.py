"""A copy of the user's files that costs nothing: a program in it sees everything as it is, and what it changes goes into a folder on the side.

    why_not()               "" if this PC can do that, or else why not
    Layer()                 one such copy
      .run(command, ...)    a command that is only tried: it reaches no network and no other program, and has seconds. Gives Tried
      .open(args, ...)      a program that works in the copy for longer, with the network. Gives a Popen
      .changes()            what is different in the copy now
      .keep(changes)        takes these over into the real files. Gives Kept, with the way back
      .drop()               throws the copy away

The kernel does it, with namespaces and overlayfs, and without any rights that the user does not have. Ubuntu lets only programs that it knows do that, and one of these is bubblewrap: where TerpPilot itself
may not, it asks the bubblewrap that Ubuntu ships, which keeps the command under Ubuntu's own rules. A system that allows neither has no copy, and why_not says so.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import select
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

from .core import Halt, Trouble, Unsure, folder
from .services.commands import shell

INSIDE = Path(__file__).with_name("layer_inside.py")
BWRAP = "/usr/bin/bwrap"                # only the one of the distribution: its rules are for this file
SECONDS, ROOM = 10, 2 << 30             # what a trial may take: longer, or more on the disk, and it is given up
EMPTY = ("/tmp", "/var/tmp", "/dev/shm")
# A command that speaks of these places means something that is not in the copy.
ELSEWHERE = re.compile(r"(?<![\w.~-])/(?:tmp|var/tmp|run|dev/(?!null\b|zero\b|u?random\b|full\b|std(?:in|out|err)\b|fd\b)|proc|sys)(?![\w.-])|\$\{?(?:TMPDIR|XDG_RUNTIME_DIR)\b")
KINDS = ("new", "changed", "gone", "moved", "mode")
_why: str | None = None
_by_bwrap = False                       # which of the two ways this PC has. why_not finds out
_bare: dict[str, bool] = {}             # disks that bubblewrap can lay nothing over


@dataclass(frozen=True)
class Change:
    kind: str                           # one of KINDS
    path: str                           # where it is now, or where it was if it is gone
    was: str = ""                       # where it came from, if it was moved
    folder: bool = False
    size: int = 0                       # of the file that is there now, or of the one that is gone
    behind: str = field(default="", repr=False, compare=False)      # the file in the layer


@dataclass
class Kept:
    notes: list[str] = field(default_factory=list)      # what went another way than the changes said: a file that the user changed meanwhile
    backs: list[Callable[[], None]] = field(default_factory=list, repr=False)
    whole: bool = False                                 # all of it was done

    def back(self) -> None:
        """Takes all of it back, the last thing first. What was changed since then stays as it is, and that is said."""
        wrong, all_ = [], len(self.backs)
        while self.backs:
            try:
                self.backs.pop()()
            except (Trouble, OSError) as e:
                wrong.append(str(e) if isinstance(e, Trouble) else f"a file could not be put back ({e.strerror})")
        if wrong:
            raise (Trouble if len(wrong) == all_ else Unsure)(wrong[0] if len(wrong) == all_ else f"I took back only a part of it: {wrong[0]}")


@dataclass
class Tried:
    code: int | None = None             # what the command ended with. None: it did not get to its end
    out: str = ""
    outside: tuple[str, ...] = ()       # "internet", "program": whom it wanted to reach and could not
    late: bool = False
    full: bool = False

    @property
    def whole(self) -> bool:
        """Did all of it run, so that the changes are all there are?"""
        return self.code == 0 and not self.outside and not self.late and not self.full


def home() -> str:
    return os.path.realpath(Path.home())


def _mounted() -> list[tuple[str, bool]]:
    """Where something is mounted, and whether it can be written on."""
    with open("/proc/self/mountinfo", encoding="utf-8", errors="surrogateescape") as f:
        lines = [line.split(" ") for line in f]
    return [(re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), x[4]), "rw" in x[5].split(",")) for x in lines]


def _hangs() -> str:
    """The kernel lays nothing over a folder that has another disk mounted somewhere in it: what is under that disk would come to light."""
    top = home().rstrip("/") + "/"
    return "another disk is mounted inside of your home folder" if any(at.startswith(top) for at, _ in _mounted()) else ""


def _disks() -> list[str]:
    """USB sticks and other disks that the user can write on."""
    out = [at for at, rw in _mounted() if rw and re.match(r"/(?:run/media|media|mnt)/", at) and os.path.isdir(at) and os.access(at, os.W_OK)]
    return [a for a in dict.fromkeys(out) if not any(a.startswith(b + "/") for b in out)]


def _led_out(top: str) -> list[str]:
    """Where links in the home folder lead: many people have their Documents or Videos on another disk that way."""
    out = []
    try:
        with os.scandir(top) as all_:
            for e in all_:
                if e.is_symlink() and e.is_dir():
                    to = os.path.realpath(e.path)
                    if not (to + "/").startswith(top + "/") and not (top + "/").startswith(to.rstrip("/") + "/") and os.access(to, os.W_OK) and not any((to + "/").startswith(x + "/") for x in (*EMPTY, "/run", "/proc", "/sys", "/dev")):
                        out.append(to)
    except OSError:
        pass
    return out


def covered() -> list[str]:
    """The folders that a copy has, unless it is told otherwise: the home folder first, and nothing twice."""
    out = [home()]
    for d in sorted([*_disks(), *_led_out(out[0])], key=len):
        if not any((d + "/").startswith(o + "/") for o in out):
            out.append(d)
    return out


# ---- what a crash leaves behind ----

def claim(at: str | Path) -> int:
    """Holds a folder for as long as this process lives, so that nobody sweeps it away. Gives what to close at the end."""
    f = os.open(at, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        pass                            # a file system without locks
    return f


def sweep(where: str | Path = "", prefix: str = "") -> int:
    """Takes away folders of ours that nobody holds any more. Without `where`: the copies themselves. Gives how many."""
    n = 0
    for d in [str(where)] if where else ["/var/tmp", "/tmp"]:
        try:
            names = [x for x in os.listdir(d) if x.startswith(prefix or f"terppilot-{os.getuid()}-")]
        except OSError:
            continue
        for name in names:
            at = os.path.join(d, name)
            try:
                s = os.lstat(at)
                if not stat.S_ISDIR(s.st_mode) or s.st_uid != os.getuid() or time.time() - s.st_ctime < 5:      # one that is being made right now
                    continue
                f = os.open(at, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
            except OSError:
                continue
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                wipe(at)
                n += not os.path.lexists(at)
            except OSError:
                pass                    # somebody works in it, or nobody can tell
            finally:
                os.close(f)
    return n


def wipe(at: str | Path) -> None:
    """Deletes a folder of ours, whatever rights the things in it have. The kernel leaves some in a layer that nobody may open."""
    todo = [str(at)]
    while todo:
        d = todo.pop()
        try:
            if stat.S_ISDIR(s := os.lstat(d).st_mode):
                if s & 0o700 != 0o700:
                    os.chmod(d, 0o700)
                with os.scandir(d) as all_:
                    todo += [e.path for e in all_ if e.is_dir(follow_symlinks=False)]
        except OSError:
            pass
    shutil.rmtree(at, ignore_errors=True)


def why_not() -> str:
    """Asked of the kernel itself, and only once: what a distribution allows is written down nowhere that all of them share."""
    global _why, _by_bwrap
    if _why is None:
        _by_bwrap = False
        _why = _try()
        if _why and bubblewrap():
            _by_bwrap = True
            if _try():
                _by_bwrap = False       # what is said is why it does not go the plain way
            else:
                _why = ""
        if _why and held_back():
            _why = "this Ubuntu keeps programs from making a copy of your files, to protect your PC"
    return _why or _hangs()


def known() -> str | None:
    """Why there is no copy, as far as it was asked before. This asks nobody, so the settings can show it at once."""
    return _why


def held_back() -> bool:
    """Ubuntu since 23.10: only programs that it knows may have namespaces of their own."""
    try:
        return Path("/proc/sys/kernel/apparmor_restrict_unprivileged_userns").read_text().strip() == "1"
    except OSError:
        return False


def shut_in() -> bool:
    """Can no program in a copy make a sandbox of its own? Where Ubuntu holds them back, that is so for all that bubblewrap starts."""
    return _by_bwrap and held_back()


def bubblewrap() -> bool:
    """Is it here, and new enough to lay one folder over another? That came with 0.11, and one that is setuid must not do it."""
    try:
        return not os.stat(BWRAP).st_mode & stat.S_ISUID and "--overlay-src" in subprocess.run([BWRAP, "--help"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return False


def _try() -> str:
    """Makes a copy and changes something in it. "" if that went as it should."""
    own = str(folder("cache"))
    d = ""
    try:
        d = tempfile.mkdtemp(prefix=".terppilot-", dir=own if own.startswith(home() + "/") else home())
        os.mkdir(f"{d}/c")
        for n in ("a", "c/x"):
            open(f"{d}/{n}", "w").close()
        with Layer([d]) as lay:                 # a folder that is deleted and made again is what needs the most of the file system
            got = lay.run("rm a && : > b && rm -r c && mkdir c && : > c/y", cwd=d, limit=5)
            fine = got.whole and {(c.kind, os.path.relpath(c.path, os.path.realpath(d))) for c in lay.changes()} == {("gone", "a"), ("new", "b"), ("gone", "c/x"), ("new", "c/y")}
            return "" if fine else "a copy of your files does not work right here"
    except Trouble as e:
        return str(e)
    except OSError as e:
        return f"there is no room for a copy ({e.strerror})"
    finally:
        if d:
            shutil.rmtree(d, ignore_errors=True)


def _wrapped(job: dict) -> list[str]:
    """The same copy as layer_inside.py makes, in the words of bubblewrap. What comes later lies over what came before."""
    trial, share = job["trial"], job["share"]
    room = str(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // 4)
    out = ["--unshare-user", "--unshare-pid", "--unshare-ipc", "--unshare-uts", *["--unshare-net"] * trial, "--as-pid-1", "--die-with-parent", "--ro-bind", "/", "/"]
    if not trial:
        out += ["--dev-bind", "/dev", "/dev"]
        ask = "/sys/kernel/security/apparmor/.access"       # where a program asks what the rules allow. dbus-daemon does that for each one that calls it, and lets nobody in if it gets no answer
        out += ["--bind-try", ask, ask]
    mounts = [m for m, _ in _mounted()]
    for r, (upper, work) in zip(job["roots"], job["layers"]):
        if r not in job["bare"]:
            out += ["--overlay-src", r, "--overlay", upper, work, r]
            for m in dict.fromkeys(mounts):
                if m.startswith(r.rstrip("/") + "/") and m not in job["roots"]:
                    out += ["--ro-bind-try", m, m]
    if trial:
        out += ["--perms", "0755", "--size", "65536", "--tmpfs", "/dev"]
        for n in ("null", "zero", "full", "random", "urandom"):
            out += ["--dev-bind", f"/dev/{n}", f"/dev/{n}"]
        for n, to in (("fd", "/proc/self/fd"), ("stdin", "/proc/self/fd/0"), ("stdout", "/proc/self/fd/1"), ("stderr", "/proc/self/fd/2")):
            out += ["--symlink", to, f"/dev/{n}"]
    for m in job["empty"]:
        if os.path.isdir(m) and not os.path.islink(m):
            out += ["--perms", "0700" if m.startswith("/run/user/") else "1777", "--size", room, "--tmpfs", m]
        elif os.path.exists(m) and not os.path.islink(m):
            out += ["--dev-bind", "/dev/null", m]
    for src, at in share:
        out += ["--bind", src, at]
    return [*out, "--proc", "/proc", "--chdir", "/", "--"]


def _lays(root: str) -> bool:
    """Can a copy be laid over this disk? Many a USB stick has a file system that cannot. It is there to be read then."""
    if root not in _bare:
        with tempfile.TemporaryDirectory(prefix=f"terppilot-{os.getuid()}-", dir="/var/tmp") as d:
            for n in ("up", "work"):
                os.mkdir(f"{d}/{n}")
            try:
                _bare[root] = subprocess.run([BWRAP, "--ro-bind", "/", "/", "--overlay-src", root, "--overlay", f"{d}/up", f"{d}/work", root, "--", "/bin/true"], stdin=subprocess.DEVNULL, capture_output=True, timeout=5).returncode != 0
            except (OSError, subprocess.TimeoutExpired):
                _bare[root] = True
    return not _bare[root]


class Layer:
    def __init__(self, roots: Iterable[str | Path] | None = None):
        self.roots = [os.path.realpath(r) for r in roots] if roots is not None else covered()
        self.at = Path(tempfile.mkdtemp(prefix=f"terppilot-{os.getuid()}-", dir=self._where()))
        self.lock = claim(self.at)
        self.bare: tuple[str, ...] = ()             # of the roots, those that could not be copied after all. They can only be read
        self.layers = []
        for n, _ in enumerate(self.roots):
            pair = [str(self.at / f"{n}{x}") for x in ("up", "work")]
            for p in pair:
                os.mkdir(p, 0o700)
            self.layers.append(pair)
        self.p: subprocess.Popen | None = None
        self.first = -1                             # with bubblewrap: a handle on the first process in there. When that one ends, all of them do
        self.began = os.stat(self.at).st_ctime_ns               # by the clock of the files: whatever is younger than this was changed by somebody else

    def _where(self) -> str:
        """The layer cannot lie inside of what it covers."""
        for d in ("/var/tmp", "/tmp"):
            if os.path.isdir(d) and os.access(d, os.W_OK) and not any((d + "/").startswith(r.rstrip("/") + "/") for r in self.roots):
                return d
        raise Trouble("there is no place for a copy")

    def __enter__(self) -> "Layer":
        return self

    def __exit__(self, *_) -> None:
        self.drop()

    # ---- running something in it ----

    def _start(self, args: list[str], cwd: str | Path, env: dict[str, str], trial: bool, share: list[tuple[str, str]], limits: dict[str, int], out: int, hide: Iterable[str] = ()) -> int:
        if self.p is not None and self.p.poll() is None:
            raise Trouble("something runs in that copy already")
        if any((self.roots[0] + "/").startswith(e + "/") for e in (*EMPTY, "/run", "/dev")):
            raise Trouble("your files are in a folder for scratch files")
        hold = tempfile.mkdtemp(prefix="hold", dir=self.at)
        for _, work in self.layers:                 # after a trial the kernel leaves a mark there, so that nobody uses this once more after a power cut
            wipe(f"{work}/work")
        run = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
        job = dict(trial=trial, at=str(self.at), hold=hold, roots=self.roots, layers=self.layers, empty=[*EMPTY, run, *hide], share=share, limits=limits, cwd=str(cwd), args=args, env=env)
        tell, says = os.pipe()
        who, tells = os.pipe()
        try:
            if _by_bwrap:
                job.update(made=True, bare=[r for r in self.roots[1:] if not _lays(r)])
                start = [BWRAP, "--info-fd", str(tells), *_wrapped(job), sys.executable, "-I", "-S", "-c", INSIDE.read_text("utf-8"), str(says)]     # its text, as the file may lie where it cannot be seen from in there
            else:
                start = [sys.executable, "-I", "-S", str(INSIDE), str(says)]
            self.p = subprocess.Popen(start, stdin=subprocess.PIPE, stdout=out, stderr=subprocess.STDOUT if out == subprocess.PIPE else out, pass_fds=[says, tells], start_new_session=True, env={"PATH": os.defpath, "LC_ALL": "C.UTF-8"})
        except OSError as e:
            os.close(tell)
            os.close(who)
            raise Trouble(f"the copy could not be made ({e.strerror})") from None
        finally:
            os.close(says)
            os.close(tells)
        try:
            self.p.stdin.write(json.dumps(job).encode())
            self.p.stdin.close()
        except OSError:
            pass                        # it has said why on the other pipe
        first = b""
        while not first.endswith(b"\n") and select.select([tell], [], [], 10)[0] and (c := os.read(tell, 1)):
            first += c
        said = json.loads(first) if first.endswith(b"\n") else {"why": "it did not answer"}
        if _by_bwrap and (m := re.search(rb'"child-pid": (\d+)', os.read(who, 4096) if select.select([who], [], [], 0)[0] else b"")):
            try:
                self.first = os.pidfd_open(int(m[1]))
            except OSError:
                pass                    # it is over already
        os.close(who)
        self.bare = tuple(said.get("bare", ()))
        if not said.get("up"):
            self._end()
            os.close(tell)
            raise Trouble(f"this system does not allow a copy ({said.get('why')})")
        return tell

    def _end(self) -> None:
        p, first, self.first = self.p, self.first, -1
        if p is None:
            return
        if first >= 0:                  # bubblewrap waits until the last one in there is gone, but only if it is not ended itself
            try:
                signal.pidfd_send_signal(first, signal.SIGKILL)
                p.wait(3)
            except (OSError, subprocess.TimeoutExpired):
                pass
            os.close(first)
        for how, wait in ((signal.SIGTERM, 1), (signal.SIGKILL, 2)):
            if p.poll() is None:
                try:
                    p.send_signal(how)
                    p.wait(wait)
                except (OSError, subprocess.TimeoutExpired):
                    pass

    def run(self, command: str, cwd: str | Path | None = None, env: dict[str, str] | None = None, limit: float = SECONDS, room: int = ROOM, stopped: Callable[[], bool] = lambda: False) -> Tried:
        """Tries it. Raises Trouble if there is no copy to try it on, and Halt."""
        args = shell(command)
        free = shutil.disk_usage(self.at).free
        room = min(room, free // 3)
        t = time.monotonic()
        tell = self._start(args, cwd or home(), dict(os.environ if env is None else env), True, [], dict(FSIZE=room, CORE=0, NPROC=2000), subprocess.PIPE)
        p, got, said, full, late = self.p, bytearray(), b"", False, False
        fds = {p.stdout.fileno(): got}
        try:
            while p.poll() is None or fds:
                for fd in select.select([*fds, tell], [], [], .05)[0]:
                    d = os.read(fd, 65536)
                    if fd == tell:
                        said += d
                        if not d:
                            time.sleep(.005)
                    elif not d:
                        fds.pop(fd)
                    else:
                        got += d[:max(0, 200_000 - len(got))]
                if stopped():
                    raise Halt()
                late = time.monotonic() - t > limit
                full = free - shutil.disk_usage(self.at).free > room
                if late or full:
                    break
        finally:
            self._end()
            while select.select([tell], [], [], 0)[0] and (d := os.read(tell, 65536)):
                said += d
            os.close(tell)
            p.stdout.close()
        end = json.loads(said) if said.endswith(b"\n") else {}
        return Tried(None if late or full else end.get("code"), got.decode(errors="replace"), tuple(end.get("outside", ())), late, full)

    def open(self, args: list[str], cwd: str | Path | None = None, env: dict[str, str] | None = None, share: Iterable[tuple[str, str]] = (), hide: Iterable[str] = ()) -> subprocess.Popen:
        """A program that works in the copy until it ends or is ended, with the network and with processes of its own. `share`: folders (outside, inside) that both sides see.
        `hide`: folders and files that are empty in there. It ends with the thread that calls this, because the kernel looks after it."""
        shut = list(dict.fromkeys(os.path.realpath(h) for h in hide if os.path.exists(h)))      # a link to a folder elsewhere hides that one
        env = dict(os.environ if env is None else env)
        os.close(self._start([shutil.which(args[0], path=env.get("PATH")) or args[0], *args[1:]], cwd or home(), env, False, [(str(a), str(b)) for a, b in share], {}, subprocess.DEVNULL, shut))
        return self.p

    # ---- what is different ----

    def changes(self, stopped: Callable[[], bool] = lambda: False) -> list[Change]:
        """Raises Halt if `stopped` says so: with very many files, looking takes longer than the command did."""
        self.stopped = stopped
        out: list[Change] = []
        for root, (up, _) in zip(self.roots, self.layers):
            self._walk(root, up, out)
        return sorted(self._moves(out), key=lambda c: c.path)

    def _on(self) -> None:
        if self.stopped():
            raise Halt()

    def _walk(self, real: str, up: str, out: list[Change]) -> None:
        self._on()
        with os.scandir(up) as all_:
            for e in all_:
                at, now = os.path.join(real, e.name), e.stat(follow_symlinks=False)
                try:
                    old = os.lstat(at)
                except (FileNotFoundError, NotADirectoryError):
                    old = None
                if stat.S_ISCHR(now.st_mode) and not now.st_rdev:                   # how a layer says that something is gone
                    if old is not None:
                        self._lost(at, old, out)
                elif stat.S_ISDIR(now.st_mode):
                    if old is None or not stat.S_ISDIR(old.st_mode):
                        if old is not None:
                            self._lost(at, old, out)
                        out.append(Change("new", at, folder=True, behind=e.path))
                        self._walk(at, e.path, out)
                    else:
                        if self._opaque(e.path):                                    # deleted and made again: what was in it is gone
                            here = set(os.listdir(e.path))
                            for n in os.listdir(at):
                                if n not in here:
                                    self._lost(os.path.join(at, n), os.lstat(os.path.join(at, n)), out)
                        if stat.S_IMODE(old.st_mode) != stat.S_IMODE(now.st_mode):
                            out.append(Change("mode", at, folder=True, behind=e.path))
                        self._walk(at, e.path, out)
                elif old is None:
                    out.append(Change("new", at, size=now.st_size, behind=e.path))
                elif stat.S_ISDIR(old.st_mode):
                    self._lost(at, old, out)
                    out.append(Change("new", at, size=now.st_size, behind=e.path))
                elif not self._same(at, old, e.path, now):
                    out.append(Change("changed", at, size=now.st_size, behind=e.path))
                elif stat.S_IMODE(old.st_mode) != stat.S_IMODE(now.st_mode):
                    out.append(Change("mode", at, size=now.st_size, behind=e.path))

    @staticmethod
    def _opaque(d: str) -> bool:
        try:
            return os.getxattr(d, "user.overlay.opaque") == b"y"
        except OSError:
            return False

    def _same(self, a: str, x: os.stat_result, b: str, y: os.stat_result) -> bool:
        if stat.S_IFMT(x.st_mode) != stat.S_IFMT(y.st_mode):
            return False
        if stat.S_ISLNK(x.st_mode):
            return os.readlink(a) == os.readlink(b)
        if not stat.S_ISREG(x.st_mode):
            return True
        if x.st_size != y.st_size:
            return False
        if x.st_mtime_ns == y.st_mtime_ns:                                          # copied for a new name or new rights, and never written to
            return True
        with open(a, "rb") as f, open(b, "rb") as g:
            while (c := f.read(1 << 20)) == g.read(1 << 20):
                if not c:
                    return True
                self._on()
        return False

    def _lost(self, at: str, old: os.stat_result, out: list[Change]) -> None:
        if not stat.S_ISDIR(old.st_mode):
            out.append(Change("gone", at, size=old.st_size))
            return
        self._on()
        out.append(Change("gone", at, folder=True))
        with os.scandir(at) as all_:
            for e in all_:
                self._lost(e.path, e.stat(follow_symlinks=False), out)

    @staticmethod
    def _moves(all_: list[Change]) -> list[Change]:
        """What is gone in one place and new in another with the same content was moved. mv keeps the time of a file, and nothing else has the same one by accident."""
        gone: dict[tuple, list[Change]] = {}
        for c in all_:
            if c.kind == "gone" and not c.folder:
                try:
                    s = os.lstat(c.path)
                except OSError:
                    continue
                gone.setdefault((s.st_size, s.st_mtime_ns), []).append(c)
        taken, out = set(), []
        for c in all_:
            if c.kind == "new" and not c.folder:
                s = os.lstat(c.behind)
                fits = [g for g in gone.get((s.st_size, s.st_mtime_ns), []) if g.path not in taken]
                if fits:
                    g = min(fits, key=lambda g: os.path.basename(g.path) != os.path.basename(c.path))
                    taken.add(g.path)
                    out.append(Change("moved", c.path, g.path, size=c.size, behind=c.behind))
                    continue
            out.append(c)
        return [c for c in out if not (c.kind == "gone" and c.path in taken)]

    # ---- the end of it ----

    def keep(self, changes: Iterable[Change]) -> Kept:
        """All of these, or none: what goes wrong in the middle is taken back, and Trouble says why. A file that somebody changed since the copy was made is never written over."""
        self._end()                                                                 # nothing may write there any more
        all_, kept = sorted(changes, key=lambda c: c.path), Kept()
        most = sum(c.size for c in all_ if c.kind in ("new", "changed", "moved"))
        for root in self.roots:
            if most and any(c.path.startswith(root.rstrip("/") + "/") for c in all_) and shutil.disk_usage(root).free < most:
                raise Trouble("there is not enough room on the disk for that")
        old = Path(tempfile.mkdtemp(prefix="before-", dir=folder("cache")))         # the files as they were, for the way back
        lost = [c for c in all_ if c.kind == "gone"]
        lost = [c for c in lost if not any(o.folder and c.path.startswith(o.path + "/") for o in lost)]       # a folder goes with all that is in it
        came = {c.path for c in all_ if c.kind == "new"}
        try:
            for c in lost:
                if c.path in came:                                                  # a folder that is a file now, or the other way round
                    self._go(c, kept)
            for c in all_:
                if c.kind == "new" and c.folder:
                    self._folder(c, kept)
                elif c.kind == "moved":
                    self._move(c, kept, old)
                elif c.kind in ("new", "changed"):
                    self._write(c, kept, old)
                elif c.kind == "mode":
                    self._mode(c, kept)
            for c in lost:
                if c.path not in came:
                    self._go(c, kept)
        except (OSError, Trouble) as e:
            try:
                kept.back()
                so = "so I left everything as it was"
            except (Trouble, Unsure):
                so = "and not all of it could be put back"
            why = str(e) if isinstance(e, Trouble) else f"a file could not be saved ({e.strerror})"
            raise Trouble(f"{why}, {so}") from None
        kept.whole = True
        return kept

    def _touched(self, path: str) -> bool:
        """Did somebody change this file since the copy was made? The kernel writes down when, and no program can say otherwise."""
        return os.lstat(path).st_ctime_ns > self.began

    @staticmethod
    def _beside(path: str) -> str:
        """A free name next to it."""
        stem, dot = os.path.splitext(path)
        for n in range(1, 1000):
            if not os.path.lexists(at := f"{stem} (second desk{f' {n}' if n > 1 else ''}){dot}"):
                return at
        raise Trouble("there is no free name beside that file")

    @staticmethod
    def _gone_again(at: str, was: os.stat_result, kept: Kept) -> Callable[[], None]:
        def back() -> None:
            try:
                now = os.lstat(at)
            except FileNotFoundError:
                return
            if (now.st_ino, now.st_size, now.st_mtime_ns) != (was.st_ino, was.st_size, was.st_mtime_ns):
                raise Trouble(f"{os.path.basename(at)} was changed since then, so I left it")
            if not kept.whole:                                                      # it is still in the copy
                return os.unlink(at)
            from .services.files import trash
            trash(at)                                                               # not deleted: it was work
        return back

    def _put(self, c: Change, at: str, over: bool) -> os.stat_result:
        """The file from the copy, whole or not at all. `over`: something is there, and it goes."""
        now = os.lstat(c.behind)
        fd, tmp = tempfile.mkstemp(prefix=".", suffix=".terp", dir=os.path.dirname(at))
        os.close(fd)
        try:
            if stat.S_ISLNK(now.st_mode):
                os.unlink(tmp)
                os.symlink(os.readlink(c.behind), tmp)
            else:
                with open(os.open(c.behind, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as f, open(tmp, "wb") as g:
                    shutil.copyfileobj(f, g, 1 << 20)
                    for name in os.listxattr(f.fileno()):
                        if name.startswith("user.") and not name.startswith("user.overlay."):
                            try:
                                os.setxattr(g.fileno(), name, os.getxattr(f.fileno(), name))
                            except OSError:
                                pass
                    os.fchmod(g.fileno(), now.st_mode & 0o777)
                    g.flush()
                    os.utime(g.fileno(), ns=(now.st_atime_ns, now.st_mtime_ns))
                    os.fsync(g.fileno())
            if over:
                os.replace(tmp, at)
            else:
                try:
                    os.link(tmp, at, follow_symlinks=False)                         # says no if something has that name by now. A rename would not
                except FileExistsError:
                    raise Trouble(f"something else is called {os.path.basename(at)} now") from None
                except OSError:                                                     # a disk without links
                    if os.path.lexists(at):
                        raise Trouble(f"something else is called {os.path.basename(at)} now") from None
                    os.rename(tmp, at)
            return os.lstat(at)
        finally:
            if os.path.lexists(tmp):
                os.unlink(tmp)

    def _write(self, c: Change, kept: Kept, old: Path) -> None:
        mode = os.lstat(c.behind).st_mode
        if not stat.S_ISREG(mode) and not stat.S_ISLNK(mode):
            return                                                                  # a socket or a pipe is nothing to keep
        name = os.path.basename(c.path)
        if not os.path.lexists(c.path):
            os.makedirs(os.path.dirname(c.path), exist_ok=True)                     # the user may have removed the folder meanwhile
            kept.backs.append(self._gone_again(c.path, self._put(c, c.path, False), kept))
        elif c.kind == "new" or self._touched(c.path) or not stat.S_ISREG(os.lstat(c.path).st_mode):
            at = self._beside(c.path)
            kept.backs.append(self._gone_again(at, self._put(c, at, False), kept))
            kept.notes.append(f"{name} was changed by somebody else meanwhile, so the new one is beside it, as {os.path.basename(at)}")
        else:
            was = str(old / f"{len(kept.backs)}")
            try:
                os.link(c.path, was, follow_symlinks=False)
            except OSError:                                                         # another disk
                shutil.copy2(c.path, was)
            now = self._put(c, c.path, True)

            def back(path=c.path) -> None:
                at = os.lstat(path)
                if (at.st_ino, at.st_size, at.st_mtime_ns) != (now.st_ino, now.st_size, now.st_mtime_ns):
                    raise Trouble(f"{name} was changed since then, so I left it")
                fd, tmp = tempfile.mkstemp(prefix=".", suffix=".terp", dir=os.path.dirname(path))
                os.close(fd)
                try:
                    os.replace(was, path)
                    os.unlink(tmp)
                except OSError:
                    shutil.copy2(was, tmp)
                    os.replace(tmp, path)
            kept.backs.append(back)

    def _folder(self, c: Change, kept: Kept) -> None:
        if os.path.isdir(c.path):
            return
        os.mkdir(c.path)
        os.chmod(c.path, os.lstat(c.behind).st_mode & 0o777 | 0o700)

        def back() -> None:
            try:
                os.rmdir(c.path)
            except FileNotFoundError:
                pass
            except OSError:
                raise Trouble(f"there is something else in {os.path.basename(c.path)} now, so I left that folder") from None
        kept.backs.append(back)

    def _move(self, c: Change, kept: Kept, old: Path) -> None:
        name = os.path.basename(c.was)
        if not os.path.lexists(c.was) or self._touched(c.was):                      # the one that was moved is another one now: it stays, and the copy goes to the new place
            self._write(Change("new", c.path, size=c.size, behind=c.behind), kept, old)
            if os.path.lexists(c.was):
                kept.notes.append(f"{name} was changed by somebody else meanwhile, so it also stayed where it was")
            return
        to = c.path
        if os.path.lexists(to) and (self._touched(to) or not stat.S_ISREG(os.lstat(to).st_mode)):
            to = self._beside(to)
            kept.notes.append(f"{os.path.basename(c.path)} was changed by somebody else meanwhile, so the new one is beside it, as {os.path.basename(to)}")
        elif os.path.lexists(to):
            from .services.files import trash
            kept.backs.append(trash(to))
        try:
            os.makedirs(os.path.dirname(to), exist_ok=True)
            os.rename(c.was, to)
        except OSError:                                                             # to another disk
            self._write(Change("new", to, size=c.size, behind=c.behind), kept, old)
            self._go(Change("gone", c.was), kept)
            return

        def back() -> None:
            if os.path.lexists(c.was):
                raise Trouble(f"something else is called {name} now")
            os.rename(to, c.was)
        kept.backs.append(back)

    def _mode(self, c: Change, kept: Kept) -> None:
        if not os.path.lexists(c.path) or os.path.islink(c.path) or self._touched(c.path) and not c.folder:
            return
        was = stat.S_IMODE(os.lstat(c.path).st_mode)
        os.chmod(c.path, os.lstat(c.behind).st_mode & 0o777)
        kept.backs.append(lambda: os.chmod(c.path, was))

    def _go(self, c: Change, kept: Kept) -> None:
        """Into the trash, never deleted."""
        if not os.path.lexists(c.path):
            return
        if c.folder:
            left, new = 0, False
            for at, below, names in os.walk(c.path):
                for n in [*names, *(b for b in below if os.path.islink(os.path.join(at, b)))]:
                    left += 1
                    new = new or self._touched(os.path.join(at, n))
            if new:
                kept.notes.append(f"something in the folder {os.path.basename(c.path)} was changed by somebody else meanwhile, so it stayed")
                return
            if not left:                                                            # all that was in it has moved
                dirs = [at for at, _, _ in os.walk(c.path, topdown=False)]
                modes = [(d, stat.S_IMODE(os.lstat(d).st_mode)) for d in dirs]
                for d in dirs:
                    os.rmdir(d)

                def back() -> None:
                    for d, mode in reversed(modes):
                        os.makedirs(d, exist_ok=True)
                        os.chmod(d, mode)
                kept.backs.append(back)
                return
        elif self._touched(c.path):
            kept.notes.append(f"{os.path.basename(c.path)} was changed by somebody else meanwhile, so it stayed")
            return
        from .services.files import trash
        kept.backs.append(trash(c.path))

    def drop(self) -> None:
        self._end()
        wipe(self.at)
        if self.lock >= 0:
            os.close(self.lock)
            self.lock = -1
