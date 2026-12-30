"""A copy of the user's files that costs nothing: a program in it sees everything as it is, and what it changes goes into a folder on the side.

    why_not()               "" if this PC can do that, or else why not
    Layer()                 one such copy
      .run(command, ...)    a command that is only tried: it reaches no network and no other program, and has seconds. Gives Tried
      .open(args, ...)      a program that works in the copy for longer, with the network. Gives a Popen
      .changes()            what is different in the copy now
      .keep(changes)        takes these over into the real files
      .drop()               throws the copy away

The kernel does it, with namespaces and overlayfs, and without any rights that the user does not have. Some distributions forbid that: then there is no copy, and why_not says so.
"""
from __future__ import annotations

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

from .core import Halt, Trouble, Unsure

INSIDE = Path(__file__).with_name("layer_inside.py")
SECONDS, ROOM = 10, 2 << 30             # what a trial may take: longer, or more on the disk, and it is given up
EMPTY = ("/tmp", "/var/tmp", "/dev/shm")
# A command that speaks of these places means something that is not in the copy.
ELSEWHERE = re.compile(r"(?<![\w.~-])/(?:tmp|var/tmp|run|dev/(?!null\b|zero\b|u?random\b|full\b|std(?:in|out|err)\b|fd\b)|proc|sys)(?![\w.-])|\$\{?(?:TMPDIR|XDG_RUNTIME_DIR)\b")
KINDS = ("new", "changed", "gone", "moved", "mode")
_why: str | None = None


@dataclass(frozen=True)
class Change:
    kind: str                           # one of KINDS
    path: str                           # where it is now, or where it was if it is gone
    was: str = ""                       # where it came from, if it was moved
    folder: bool = False
    size: int = 0                       # of the file that is there now, or of the one that is gone
    behind: str = field(default="", repr=False, compare=False)      # the file in the layer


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


def _disks() -> list[str]:
    """USB sticks and other disks that the user can write on."""
    out = []
    with open("/proc/self/mountinfo", encoding="utf-8", errors="surrogateescape") as f:
        for line in f:
            part = line.split(" ")
            at = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), part[4])
            if re.match(r"/(?:run/media|media|mnt)/", at) and "rw" in part[5].split(",") and os.access(at, os.W_OK):
                out.append(at)
    return [a for a in dict.fromkeys(out) if not any(a.startswith(b + "/") for b in out)]


def why_not() -> str:
    """Asked of the kernel itself, once: what a distribution allows is written down nowhere that all of them share."""
    global _why
    if _why is None:
        with tempfile.TemporaryDirectory(prefix="terppilot-", dir=home()) as d:
            open(f"{d}/a", "w").close()
            try:
                with Layer([d]) as lay:
                    got = lay.run("rm a && : > b", cwd=d, limit=5)
                    fine = got.whole and {(c.kind, os.path.basename(c.path)) for c in lay.changes()} == {("gone", "a"), ("new", "b")}
                    _why = "" if fine else "a copy of your files does not work right here"
            except Trouble as e:
                _why = str(e)
            except OSError as e:
                _why = f"there is no room for a copy ({e.strerror})"
    return _why


class Layer:
    def __init__(self, roots: Iterable[str | Path] | None = None):
        self.roots = [os.path.realpath(r) for r in roots] if roots is not None else [home(), *_disks()]
        self.at = Path(tempfile.mkdtemp(prefix=f"terppilot-{os.getuid()}-", dir=self._where()))
        self.layers = []
        for n, _ in enumerate(self.roots):
            pair = [str(self.at / f"{n}{x}") for x in ("up", "work")]
            for p in pair:
                os.mkdir(p, 0o700)
            self.layers.append(pair)
        self.p: subprocess.Popen | None = None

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

    def _start(self, args: list[str], cwd: str | Path, env: dict[str, str], trial: bool, share: list[tuple[str, str]], limits: dict[str, int], out: int) -> int:
        if self.p is not None and self.p.poll() is None:
            raise Trouble("something runs in that copy already")
        hold = tempfile.mkdtemp(prefix="hold", dir=self.at)
        run = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
        job = dict(trial=trial, at=str(self.at), hold=hold, roots=self.roots, layers=self.layers, empty=[*EMPTY, run], share=share, limits=limits, cwd=str(cwd), args=args, env=env)
        tell, says = os.pipe()
        try:
            self.p = subprocess.Popen([sys.executable, "-I", "-S", str(INSIDE), str(says)], stdin=subprocess.PIPE, stdout=out, stderr=subprocess.STDOUT if out == subprocess.PIPE else out, pass_fds=[says], start_new_session=True, env={"PATH": os.defpath, "LC_ALL": "C.UTF-8"})
        except OSError as e:
            os.close(tell)
            raise Trouble(f"the copy could not be made ({e.strerror})") from None
        finally:
            os.close(says)
        try:
            self.p.stdin.write(json.dumps(job).encode())
            self.p.stdin.close()
        except OSError:
            pass                        # it has said why on the other pipe
        first = b""
        while not first.endswith(b"\n") and select.select([tell], [], [], 10)[0] and (c := os.read(tell, 1)):
            first += c
        said = json.loads(first) if first.endswith(b"\n") else {"why": "it did not answer"}
        if not said.get("up"):
            self._end()
            os.close(tell)
            raise Trouble(f"this system does not allow a copy ({said.get('why')})")
        return tell

    def _end(self) -> None:
        p = self.p
        if p is None:
            return
        for how, wait in ((signal.SIGTERM, 1), (signal.SIGKILL, 2)):
            if p.poll() is None:
                try:
                    p.send_signal(how)
                    p.wait(wait)
                except (OSError, subprocess.TimeoutExpired):
                    pass

    def run(self, command: str, cwd: str | Path | None = None, env: dict[str, str] | None = None, limit: float = SECONDS, room: int = ROOM, stopped: Callable[[], bool] = lambda: False) -> Tried:
        """Tries it. Raises Trouble if there is no copy to try it on, and Halt."""
        shell = shutil.which("bash")
        args = [shell, "--noprofile", "--norc", "-c", command] if shell else ["/bin/sh", "-c", command]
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

    def open(self, args: list[str], cwd: str | Path | None = None, env: dict[str, str] | None = None, share: Iterable[tuple[str, str]] = ()) -> subprocess.Popen:
        """A program that works in the copy until it ends or is ended, with the network and with processes of its own. `share`: folders (outside, inside) that both sides see."""
        env = dict(os.environ if env is None else env)
        os.close(self._start([shutil.which(args[0], path=env.get("PATH")) or args[0], *args[1:]], cwd or home(), env, False, [(str(a), str(b)) for a, b in share], {}, subprocess.DEVNULL))
        return self.p

    # ---- what is different ----

    def changes(self) -> list[Change]:
        out: list[Change] = []
        for root, (up, _) in zip(self.roots, self.layers):
            self._walk(root, up, out)
        return sorted(self._moves(out), key=lambda c: c.path)

    def _walk(self, real: str, up: str, out: list[Change]) -> None:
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

    @staticmethod
    def _same(a: str, x: os.stat_result, b: str, y: os.stat_result) -> bool:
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
        return False

    def _lost(self, at: str, old: os.stat_result, out: list[Change]) -> None:
        if not stat.S_ISDIR(old.st_mode):
            out.append(Change("gone", at, size=old.st_size))
            return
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

    def keep(self, changes: Iterable[Change]) -> None:
        raise NotImplementedError

    def drop(self) -> None:
        self._end()
        for _, work in self.layers:                                                 # the kernel leaves a folder in there that nobody may open
            for d in (work, f"{work}/work"):
                try:
                    os.chmod(d, 0o700)
                except OSError:
                    pass

        def again(fn, path, _):
            try:
                os.chmod(os.path.dirname(path), 0o700)
                if not os.path.islink(path):
                    os.chmod(path, 0o700)
                fn(path)
            except OSError:
                pass
        shutil.rmtree(self.at, onerror=again)
