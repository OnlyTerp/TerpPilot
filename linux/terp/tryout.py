"""A terminal command is tried on a copy of the user's files before anybody is asked about it, so that the question can say what it does and not only how it is written.

    Trials(keep, stopped, on)       one for the program. `keep` is where a way back goes, as in pilot.py
      .first(command)               tries it. Gives the words that stand in front of the question, or "" if there is nothing to say
      .ready(command)               right after the yes: "" if it may run now. Else other words, and the question has to be asked again with them
      .run(command, do)             do() runs it for real. What it changed as in the trial can be taken back afterwards
      .odd                          a sentence for the user, if it did something else than in the trial

The trial decides nothing. Whether a command is allowed at all is settled before (gate.refuse), it is always asked about, and the yes is for the command as it stands there.
What it printed in the trial goes to nobody. Names of files come from the disk and can be anything: they are only ever shown short, in quotes, and without what cannot be seen.
"""
from __future__ import annotations

import errno
import fcntl
import logging
import os
import re
import shutil
import stat
import tempfile
import threading
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

from . import layer
from .core import Halt, Trouble, Unsure, folder
from .layer import Change, Layer

log = logging.getLogger("terp")

SECONDS = 3.0                                   # the question waits no longer than this for the trial
MOST, FILES = 500_000_000, 20_000               # what is kept for "undo", of all commands together
LARGE = 100_000_000                             # a size worth telling
ODD = "The command did something other than in the trial, so look at it."
AGAIN = "Your files changed in the meantime, so I tried it once more. "
NOT = "I couldn't try this on a copy first"
# These work on programs that run. In the copy there are none.
_ENDS = re.compile(r"(?:^|[\s;&|(`/])(?:kill|pkill|killall5?|skill|snice|renice|xkill|fuser\s+-\w*k\w*)(?=$|[\s;&|)`])")
_SHREDS = re.compile(r"(?:^|[\s;&|(`/])(?:shred|srm|wipe)(?=$|[\s;&|)`])")          # whoever uses these wants nothing kept
_SYSTEM = re.compile(r"/(?:usr|bin|sbin|lib\w*|etc|boot|proc|sys|dev|run|tmp|var/tmp)(?:/|$)")
_PATHS = re.compile(r"(?<![\w.~:/$}-])/[^\s'\"`;|&<>(){}$*?\[\]\\]+|(?<=')/[^'$*?\[\]]+(?=')|(?<=\")/[^\"$`*?\[\]\\]+(?=\")")
_TOP = {"DESKTOP": "Desktop", "DOWNLOAD": "Downloads", "DOCUMENTS": "Documents", "PICTURES": "Pictures", "MUSIC": "Music", "VIDEOS": "Videos", "TEMPLATES": "Templates", "PUBLICSHARE": "Public"}


# ---- how a file is known again ----

def sign(path: str) -> tuple | None:
    """The same as long as nobody touches it. None: there is nothing. A folder stays the same whatever is put into it."""
    try:
        s = os.lstat(path)
    except (OSError, ValueError):
        return None
    return (s.st_dev, s.st_ino, s.st_mode) if stat.S_ISDIR(s.st_mode) else (s.st_dev, s.st_ino, s.st_mode, s.st_size, s.st_mtime_ns)


def names(path: str) -> set[str] | None:
    """What is in a folder. Hidden things come and go there all the time without anybody's doing."""
    try:
        return {n for n in os.listdir(path) if not n.startswith(".")}
    except OSError:
        return None


# ---- what a trial did, in words ----

def called(path: str) -> str:
    """The name of a file for a sentence: one line, short, nothing in it that is not seen, and no quote that could end it."""
    from .gate import _CONTROL, _name
    n = os.fsencode(os.path.basename(path)).decode("utf-8", "replace")
    n = _name(_CONTROL.sub("�", n), 300)
    return f"“{n if len(n) <= 40 else n[:24].rstrip() + '…' + n[-14:].lstrip()}”" if re.search(r"\w", n) else "one whose name cannot be read"


def listed(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def size(n: int) -> str:
    from .services.files import size as of
    return of(n) if n >= LARGE else ""


class Places:
    """What people call the folders."""
    def __init__(self, home: str, new: Iterable[str] = ()):
        self.home, self.new, self.known = home, set(new), {}
        at = {k: f"{home}/{v}" for k, v in _TOP.items()}
        try:
            text = (Path(os.environ.get("XDG_CONFIG_HOME") or f"{home}/.config") / "user-dirs.dirs").read_text("utf-8", "replace")
        except OSError:
            text = ""
        for m in re.finditer(r'^XDG_(\w+)_DIR="(\$HOME)?/?(.*?)/?"', text, re.M):
            if m[1] in at and m[3]:
                at[m[1]] = f"{home}/{m[3]}" if m[2] else "/" + m[3]
        for p in at.values():
            if os.path.dirname(p) == home:                      # as it is called on this PC, such as Schreibtisch
                self.known[os.path.realpath(p)] = os.path.basename(p)
        self.trash = os.path.realpath(os.environ.get("XDG_DATA_HOME") or f"{home}/.local/share") + "/Trash"

    def hidden(self, path: str) -> bool:
        return any(p.startswith(".") for p in self.inside(path).split("/"))

    def inside(self, path: str) -> str:
        return path[len(self.home) + 1:] if path.startswith(self.home + "/") else path

    def of(self, d: str) -> str:
        """In what folder, for a sentence."""
        if d == self.home:
            return "your home folder"
        if d in self.known:
            return self.known[d]
        if re.search(r"/(?:Trash|\.Trash-\d+)(?:/|$)", d):
            return "the trash"
        if os.path.ismount(d):
            return f"the disk {called(d)}"
        parts = d.split("/")
        for n, p in enumerate(parts):                           # deep in a hidden folder nobody knows the names
            if p.startswith(".") and n > self.home.count("/"):
                d = "/".join(parts[:n + 1])
                break
        return f"the {'new ' if d in self.new else ''}folder {called(d)}"

    def where(self, dirs: Iterable[str]) -> str:
        n = Counter(map(self.of, dirs)).most_common()
        if len(n) <= 2:
            return listed([x for x, _ in n])
        return f"{n[0][0]} and {len(n) - 1} other folders"


@dataclass
class Thing:
    """A file, or a folder with all that is in it."""
    path: str
    folder: bool = False
    files: int = 1
    size: int = 0


def things(all_: list[Thing], at: Places) -> str:
    """ "3 files", "the folder “taxes” with 12 files in it"."""
    f, d = [x for x in all_ if not x.folder], [x for x in all_ if x.folder]
    out, inside = [], sum(x.files for x in d)
    if len(d) == 1:
        out.append(f"the folder {called(d[0].path)} with {inside} file{'s' * (inside != 1)} in it" if inside else f"the empty folder {called(d[0].path)}")
    elif d:
        out.append(f"{len(d)} folders with {inside} file{'s' * (inside != 1)} in them" if inside else f"{len(d)} empty folders")
    secret = sum(at.hidden(x.path) for x in f)
    if len(f) == 1:
        out.append(f"the hidden file {called(f[0].path)}" if secret else f"{called(f[0].path)}")
    elif f:
        out.append(f"{len(f)} hidden files" if secret == len(f) else f"{len(f)} files")
    more = [f"{secret} of them hidden"] * (0 < secret < len(f)) + [size(sum(x.size for x in all_))]
    return listed(out) + (f" ({', '.join(filter(None, more))})" if any(more) else "")


def placed(all_: list[Thing], at: Places, dirs: list[str], within: str = "in") -> str:
    """The same, and where they are."""
    where = f"{within} {at.where(dirs)}"
    s = things(all_, at)
    if len(all_) == 1 and all_[0].folder and all_[0].files:
        i = s.rindex(" with ")                                  # behind the name, whatever that is
        return f"{s[:i]} {where}{s[i:]}"
    return f"{s} {where}"


def _lines(path: str, most: int = 2_000_000) -> bytes | None:
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode) or os.path.getsize(path) > most:
            return None
        with open(path, "rb") as f:
            return f.read()
    except OSError:
        return None


def loses(old: str, new: str) -> bool:
    """Is what was in the file gone, as after a copy over it? Or was it only worked on?"""
    try:
        if not os.lstat(old).st_size:
            return False
    except OSError:
        return True
    a, b = _lines(old), _lines(new)
    if a is None or b is None:                                  # a large one: how it begins has to do
        try:
            with open(old, "rb") as f, open(new, "rb") as g:
                return f.read(65536) != g.read(65536)
        except OSError:
            return True
    if b.startswith(a):
        return False
    was, now = set(a.splitlines()), set(b.splitlines())
    return len(was & now) * 2 < len(was)


def noise(c: Change, at: Places) -> bool:
    """What programs keep for themselves, and nobody means: there only a loss is worth a word. And the usual folders for settings, which any program makes that finds none."""
    n = at.inside(c.path)
    return (c.kind in ("new", "changed", "mode") and bool(re.match(r"\.cache(?:/|$)|\.local/share/(?:recently-used\.xbel|gvfs-metadata/)|(?:.*/)?__pycache__(?:/|$)", n))
            or c.kind == "new" and c.folder and n in (".config", ".local", ".local/share", ".local/state", ".dbus", ".pki"))


@dataclass
class Tale:
    """The sentences about what is different, each beginning with "It ", and what would have to be brought back after it: "it", "the old ones", or "" if nothing is lost."""
    said: list[tuple[str, str]] = field(default_factory=list)
    only_noise: bool = False

    def text(self, back: bool) -> str:
        """`back`: all of it can be taken back."""
        out = [(s if not i else s.replace("It ", "It also ", 1)) + (f", and I {'can' if back else 'cannot'} bring {what} back" if what else "") + "." for i, (s, what) in enumerate(self.said)]
        if self.said and not back and not any(what for _, what in self.said):
            out.append("I cannot take that back.")
        return " ".join(out).replace("cannot", "can't")


def tale(changes: list[Change], home: str) -> Tale:
    """Puts together what belongs together. The files of the trial have to be there still."""
    at = Places(home, (c.path for c in changes if c.kind == "new" and c.folder))
    told = [c for c in changes if not noise(c, at)]
    at.new &= {c.path for c in told}
    out = Tale(only_noise=not told and any(not c.folder for c in changes))
    in_trash = lambda p: p.startswith(at.trash + "/") or bool(re.search(r"/\.Trash-\d+/", p))
    gone = {c.path: c for c in told if c.kind == "gone"}
    new = {c.path: c for c in told if c.kind == "new" and not in_trash(c.path)}
    moved = {c.was: c for c in told if c.kind == "moved"}
    changed = [c for c in told if c.kind == "changed" and not in_trash(c.path)]
    mode = [c for c in told if c.kind == "mode" and not in_trash(c.path)]
    moves: list[tuple[str, str, bool]] = []

    # A folder that is gone here and there again with the same things in it was moved
    under: dict[str, list[str]] = {}
    for p in [*gone, *moved]:
        d = os.path.dirname(p)
        while d in gone and gone[d].folder:
            under.setdefault(d, []).append(p)
            d = os.path.dirname(d)
    for d in [p for p, c in gone.items() if c.folder and os.path.dirname(p) not in gone]:
        inner = under.get(d, [])
        files = [p for p in inner if p in moved]
        if any(p in gone and not gone[p].folder for p in inner):
            continue
        ends = {moved[p].path[:-len(p[len(d):])] if moved[p].path.endswith(p[len(d):]) else "" for p in files}
        if not files:
            ends = {n for n, c in new.items() if c.folder and os.path.basename(n) == os.path.basename(d) and not any(x.startswith(n + "/") and x[len(n):] not in {p[len(d):] for p in inner} for x in new)} if d not in new else set()
        to = ends.pop() if len(ends) == 1 else ""
        if to and to in at.new:
            moves.append((d, to, True))
            for p in [d, *inner]:
                gone.pop(p, None)
                moved.pop(p, None)
                new.pop(to + p[len(d):], None)
    moves += [(w, c.path, False) for w, c in moved.items()]

    # What lay under the name to which something was moved
    replaced = []
    for c in list(changed):
        try:
            s = os.lstat(c.behind)
        except OSError:
            continue
        was = next((g for g in gone if not gone[g].folder and (x := sign(g)) and x[3:] == (s.st_size, s.st_mtime_ns)), "")
        if was:
            replaced.append((was, c))
            gone.pop(was)
            changed.remove(c)

    def tops(some: dict[str, Change]) -> list[Thing]:
        """The folders and files that do not lie in another one of them."""
        up: dict[str, Thing] = {}
        for p in sorted(some, key=lambda p: p.count("/")):
            c, t = some[p], up.get(os.path.dirname(p))
            if t is None:
                up[p] = Thing(p, c.folder, 0 if c.folder else 1, c.size)
                continue
            up[p] = t
            if not c.folder:
                t.files, t.size = t.files + 1, t.size + c.size
        return list({id(t): t for t in up.values()}.values())
    dirs = lambda all_: [os.path.dirname(t.path) for t in all_]

    def say(s: str, lost: str = "") -> None:
        out.said.append((s, lost))
    count = []                                                  # of the things in each sentence
    if t := tops(gone):
        say(f"It deletes {placed(t, at, dirs(t), 'from' if at.where(dirs(t)) == 'the trash' else 'in')}", "it" if len(t) == 1 else "them")
        count.append(len(t))
    over = [c for c in changed if loses(c.path, c.behind)]
    if len(replaced) == 1:
        was, c = replaced[0]
        say(f"It replaces {called(c.path)} in {at.of(os.path.dirname(c.path))} with {called(was)}" + (f" from {at.of(os.path.dirname(was))}" if os.path.dirname(was) != os.path.dirname(c.path) else ""), "the old one")
        count.append(1)
    elif replaced:
        over += [c for _, c in replaced]
    if over:
        t = [Thing(c.path, size=0) for c in over]
        say(f"It writes over {placed(t, at, dirs(t))}", "the old one" if len(t) == 1 else "the old ones")
        count.append(len(t))
    binned = [m for m in moves if in_trash(m[1])]
    if binned:
        t = [Thing(w, d, sum(1 for c in changes if c.kind == "moved" and c.was.startswith(w + "/")) if d else 1) for w, _, d in binned]
        say(f"It puts {things(t, at)} from {at.where(dirs(t))} in the trash")
        count.append(len(t))
    for same in (False, True):
        some = [m for m in moves if m not in binned and (os.path.dirname(m[0]) == os.path.dirname(m[1])) == same]
        if some:
            t = [Thing(w, d, sum(1 for c in changes if c.kind == "moved" and c.was.startswith(w + "/")) if d else 1) for w, _, d in some]
            if not same:
                say(f"It moves {things(t, at)} from {at.where(dirs(t))} to {at.where(os.path.dirname(m[1]) for m in some)}")
            elif len(some) == 1:
                say(f"It renames {'the folder ' if some[0][2] else ''}{called(some[0][0])} to {called(some[0][1])} in {at.of(os.path.dirname(some[0][0]))}")
            else:
                say(f"It renames {placed(t, at, dirs(t))}")
            count.append(len(t))
    if edits := [c for c in changed if c not in over]:
        t = [Thing(c.path) for c in edits]
        say(f"It changes {placed(t, at, dirs(t))}")
        count.append(len(t))
    # A new folder that only takes in what was moved is told with the move
    takes = {d for _, to, _ in moves for d in _above(to)}
    if t := [t for t in tops(new) if not (t.folder and not t.files and t.path in takes)]:
        big = f" ({n})" if (n := size(sum(x.size for x in t))) else ""
        say(f"It makes {placed(t, at, dirs(t))}" if any(x.folder for x in t) else f"It makes a new file, {called(t[0].path)}, in {at.where(dirs(t))}" + big if len(t) == 1 else f"It makes {len(t)} new files in {at.where(dirs(t))}" + big)
        count.append(len(t))
    if mode:
        t = [Thing(c.path) for c in mode]
        runs = all(not c.folder and (now := _mode(c.behind)) is not None and (was := _mode(c.path)) is not None and now & ~was and not (now ^ was) & ~0o111 for c in mode)
        what = f"{called(t[0].path)}" if len(t) == 1 else f"{len(t)} files or folders"
        say((f"It lets {what} be started as {'a program' if len(t) == 1 else 'programs'}" if runs else f"It changes who may use {what}") + f" in {at.where(dirs(t))}")
        count.append(len(t))
    first = max(2, sum(bool(what) for _, what in out.said))     # what is lost is always told, and stands before the rest
    if len(out.said) > max(3, first):
        n = sum(count[first:])
        out.said[first:] = [(f"It changes {n} more thing{'s' * (n != 1)}", "")]
    return out


def _above(path: str) -> list[str]:
    out = []
    while (d := os.path.dirname(path)) != path:
        out.append(d)
        path = d
    return out


def _mode(path: str) -> int | None:
    try:
        return stat.S_IMODE(os.lstat(path).st_mode)
    except OSError:
        return None


# ---- the way back ----

@dataclass
class Item:
    """One change, with what is needed to take it back."""
    kind: str
    path: str
    was: str = ""
    folder: bool = False
    old: tuple | None = None                    # sign() of the file before the command: at `was` if it was moved, else at `path`
    new: tuple | None = None                    # and right after it, at `path`
    kept: str = ""                              # the old file, in our folder
    times: tuple[int, int] = (0, 0)
    mode: int = 0                               # what the trial made of it, if only that is different
    empty: bool = False                         # there was nothing in it, in the trial

    @property
    def came(self) -> str:
        return self.was or self.path


def _put(src: str, dst: str) -> None:
    """Moves a file, and never over something that is there: then it raises FileExistsError."""
    try:
        os.link(src, dst, follow_symlinks=False)
    except FileExistsError:
        raise
    except OSError:                             # another disk, or one without such links
        s = os.lstat(src)
        if stat.S_ISLNK(s.st_mode):
            os.symlink(os.readlink(src), dst)
            shutil.copystat(src, dst, follow_symlinks=False)
        else:
            f = os.open(dst, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(f)
            try:
                shutil.copy2(src, dst, follow_symlinks=False)
            except BaseException:
                os.unlink(dst)
                raise
    os.unlink(src)


def _copy(src: str, dst: str) -> None:
    """At no cost where the file system can share it."""
    if stat.S_ISLNK(os.lstat(src).st_mode):
        os.symlink(os.readlink(src), dst)
    else:
        with open(src, "rb") as f, open(dst, "xb") as g:
            try:
                fcntl.ioctl(g.fileno(), 0x40049409, f.fileno())
            except OSError:
                shutil.copyfileobj(f, g, 1 << 20)
    shutil.copystat(src, dst, follow_symlinks=False)


class Undo:
    """Takes back what a command did, where everything is still as it left it. What somebody changed since stays, and is named."""
    def __init__(self, at: str, items: list[Item]):
        self.at, self.items, self.more = at, items, False       # more: it did something else, too
        self.held = layer.claim(at)
        self.bytes = 0
        self.lock = threading.Lock()

    def drop(self) -> None:
        """Nobody can ask for it any more."""
        with self.lock:
            at, self.at = self.at, ""
        if at:
            layer.wipe(at)
            os.close(self.held)

    def __call__(self) -> None:
        if not self.at:
            raise Trouble("I no longer have what I would need for that")
        self.left: list[str] = []
        self.done, self.made = 0, []
        taken = os.path.join(self.at, "taken")                  # what is taken away lies here, if there is no trash for it
        os.chmod(self.at, 0o700)
        os.makedirs(taken, exist_ok=True)
        by = {k: [i for i in self.items if i.kind == k] for k in layer.KINDS}
        dirs = sorted((i for i in by["gone"] if i.folder), key=lambda i: i.path.count("/"))
        modes = [i for i in by["mode"] if self._try(self._mode, i)]
        moves = by["moved"]
        for last in (False, True):                              # twice: the place may be taken by something new
            dirs = [i for i in dirs if not self._folder(i, last)]
            moves = [i for i in moves if not self._back(i, last)]
            if not last:
                self._away({i.path: i for i in by["new"]}, taken)
        for i in by["gone"]:
            if not i.folder:
                self._try(self._restore, i)
        for i in by["changed"]:
            self._try(self._as_before, i, taken)
        for i in reversed(self.made):                           # the insides first: they change the time of what they are in
            try:
                os.chmod(i.path, stat.S_IMODE(i.old[2]))
                os.utime(i.path, ns=i.times)
            except OSError:
                pass
        for i in modes:
            if i.folder:
                os.chmod(i.path, stat.S_IMODE(i.old[2]))
        empty = not os.listdir(taken)
        left = list(dict.fromkeys(self.left))
        if empty:
            self.drop()
        if left:
            some = listed([called(p) for p in left[:3]] + ([f"{len(left) - 3} more"] if len(left) > 3 else []))
            why = f"{some}, because {'that' if len(left) == 1 else 'those'} changed since"
            if not self.done:
                raise Trouble(f"I left {why}")
            raise Unsure(f"I took back the rest, but left {why}")
        if self.more:
            raise Unsure("I took back what I had seen in the trial, but the command did something else, too")

    def _try(self, do: Callable, i: Item, *more: str) -> bool:
        try:
            fine = do(i, *more)
        except OSError:
            fine = False
        if fine:
            self.done += 1
        else:
            self.left.append(i.path)
        return fine

    def _mode(self, i: Item) -> bool:
        if sign(i.path) != i.new:
            return False
        os.chmod(i.path, stat.S_IMODE(i.old[2]) | (0o700 if i.folder else 0))       # the rights that a folder had come last: it may be written in until then
        return True

    def _folder(self, i: Item, last: bool) -> bool:
        now = sign(i.path)
        if now and stat.S_ISDIR(now[2]) and not any(n.kind == "new" and n.path == i.path for n in self.items):
            return True                                         # somebody made it again
        try:
            os.makedirs(i.path, 0o700)
            self.made.append(i)
            self.done += 1
            return True
        except OSError:
            if last:
                self.left.append(i.path)
            return False

    def _back(self, i: Item, last: bool) -> bool:
        if sign(i.path) != i.new:
            self.left.append(i.path)
            return True
        try:
            os.makedirs(os.path.dirname(i.was), exist_ok=True)
            if i.new[:2] == i.old[:2]:
                _put(i.path, i.was)
            else:                                               # it went to another disk, so the one that was here is not the one that is there
                _put(i.kept, i.was)
                os.unlink(i.path)
        except OSError:
            if last:
                self.left.append(i.path)
            return False
        self.done += 1
        return True

    def _restore(self, i: Item) -> bool:
        os.makedirs(os.path.dirname(i.path), exist_ok=True)
        _put(i.kept, i.path)
        return True

    def _as_before(self, i: Item, taken: str) -> bool:
        if sign(i.path) != i.new:
            return False
        aside = os.path.join(taken, os.path.basename(i.kept) + ".after")
        try:
            os.rename(i.path, aside)
        except OSError:                                         # another disk, or a folder in which nothing may be moved
            if stat.S_ISLNK(i.new[2]) or stat.S_ISLNK(i.old[2]):
                return False
            shutil.copyfile(i.kept, i.path)
            shutil.copystat(i.kept, i.path)
            return True
        if sign(aside) != i.new:                                # changed in this very moment
            _put(aside, i.path)
            return False
        try:
            _put(i.kept, i.path)
        except OSError:
            _put(aside, i.path)
            return False
        os.unlink(aside)
        return True

    def _away(self, new: dict[str, Item], taken: str) -> None:
        """New files go to the trash, a new folder as a whole if all of it is still as the command left it."""
        def ours(p: str) -> tuple[bool, int]:
            i = new.get(p)
            if i is None or sign(p) != i.new:
                return False, 0
            if not i.folder:
                return True, 1
            try:
                got = [ours(os.path.join(p, n)) for n in os.listdir(p)]
            except OSError:
                return False, 0
            return all(a for a, _ in got), sum(b for _, b in got)

        def go(p: str) -> None:
            i = new[p]
            if not sign(p):
                return                                          # the user has taken it away already
            fine, n = ours(p)
            if fine and n:
                self.done += 1
                if not _binned(p):
                    try:
                        os.rename(p, os.path.join(taken, f"new{self.done}"))
                    except OSError:
                        self.done -= 1
                        self.left.append(p)
            elif i.folder and sign(p) == i.new:
                for x in sorted(os.listdir(p)):
                    x = os.path.join(p, x)
                    go(x) if x in new else self.left.append(x)
                try:
                    os.rmdir(p)
                    self.done += 1
                except OSError:
                    pass                                        # what is still in there has been named
            else:
                self.left.append(p)
        for p in sorted(new):
            if os.path.dirname(p) not in new:
                go(p)


def _binned(path: str) -> bool:
    if re.search(r"/(?:Trash|\.Trash-\d+)/", path):             # a note of the trash about something that is not in it any more
        return False
    try:
        from gi.repository import Gio, GLib
    except ImportError:
        return False
    try:
        return bool(Gio.File.new_for_path(path).trash(None)) and not os.path.lexists(path)
    except (GLib.Error, TypeError, ValueError, UnicodeError):
        return False


# ---- one trial ----

@dataclass
class Plan:
    command: str
    changes: list[Change]
    said: dict[bool, str]                       # the words: if it can be taken back, and if not
    back: bool                                  # can it?
    whole: bool                                 # did the trial get to its end with everything it wanted?
    before: dict[str, tuple | None]
    lists: dict[str, set[str] | None]
    items: list[Item]
    undo: Undo | None = None

    @property
    def text(self) -> str:
        return self.said[self.back]

    def same(self) -> bool:
        """Are the files that it is about still as they were in the trial?"""
        return all(sign(p) == s for p, s in self.before.items()) and all(names(d) == n for d, n in self.lists.items())


def elsewhere(command: str, roots: Iterable[str]) -> bool:
    """Does it speak of a place that the copy does not have, and that the user could change?"""
    if layer.ELSEWHERE.search(command):
        return True
    for p in _PATHS.findall(command):
        p = os.path.normpath(p)
        while not os.path.lexists(p) and p != "/":
            p = os.path.dirname(p)
        p = os.path.realpath(p)
        if p != "/" and not _SYSTEM.match(p) and not any((p + "/").startswith(r.rstrip("/") + "/") for r in roots) and os.access(p, os.W_OK):
            return True
    return False


class Trials:
    def __init__(self, keep: Callable[[Callable[[], None]], None] = lambda do: None, stopped: Callable[[], bool] = lambda: False, on: Callable[[], bool] = lambda: True):
        self.keep, self.stopped, self.on = keep, stopped, on
        self.plan: Plan | None = None
        self.odd = ""
        self.live: list[Undo] = []
        self.lock = threading.RLock()

    # ---- before the question ----

    def first(self, command: str) -> str:
        from .gate import refuse
        from .services.commands import Commands
        self._forget()
        self.odd = ""
        try:
            command = Commands.check(command)
        except Trouble:
            return ""                                           # it never runs, and whoever asks for it hears that
        if not self.on() or refuse(command) or layer.why_not():
            return ""
        end = time.monotonic() + SECONDS
        try:
            if elsewhere(command, layer.covered()):
                return f"{NOT}, because it uses a place outside of your own files."
            return self._first(command, end)
        except Halt:
            if self.stopped():
                raise
            return f"{NOT}: there is too much to look through in {SECONDS:g} seconds."
        except Exception as e:                                  # a trial that fails is no reason to be silent about the command, or to keep it from the user
            log.info("trial: %s", type(e).__name__)
            return f"{NOT}."

    def _first(self, command: str, end: float) -> str:
        from .services.commands import surroundings
        with Layer() as lay:
            got = lay.run(command, env=surroundings(), limit=max(.5, end - time.monotonic() - .4), stopped=self.stopped)
            got.out = ""                                        # nobody has said yes to it yet
            if lay.bare and elsewhere(command, [r for r in lay.roots if r not in lay.bare]):
                return f"{NOT}, because it uses a disk that can't be copied that way."
            changes = lay.changes(lambda: self.stopped() or time.monotonic() > end)
            home = layer.home()
            told = tale(changes, home)
            at = Places(home)
            real = [c for c in changes if not noise(c, at)] if told.said else []
            fine = got.code is not None and not got.outside and not got.late and not got.full
            plan = Plan(command, real, {b: _question(got, told, b, command) for b in (True, False)}, fine and not _SHREDS.search(command) and _keeps(real), fine,
                        {p: sign(p) for c in real for p in (c.path, c.was) if p},
                        {d: names(d) for d in {os.path.dirname(p) for c in real for p in (c.path, c.was) if p} | {c.path for c in real if c.folder and c.kind == "gone"}}, [])
            plan.items = [_item(c, plan.before) for c in real]
        self.plan = plan
        return plan.text

    # ---- after the yes ----

    def ready(self, command: str) -> str:
        plan = self.plan
        if plan is None or plan.command != command.strip():
            return ""
        said, again = plan.text, False
        for _ in range(3):
            if not plan.same():
                now, again = self.first(command), True
                if self.plan is None:                           # it cannot be tried any more
                    return "" if now == said else now
                plan = self.plan
                continue
            if plan.back and plan.undo is None and not self._hold(plan):
                continue
            if plan.same():
                return "" if plan.text == said else (AGAIN if again else "") + plan.text
        plan.back = False
        self._let_go(plan)
        return "" if plan.text == said else AGAIN + plan.text

    def _hold(self, plan: Plan) -> bool:
        """Keeps what is needed for the way back. False if that does not work: then the words are others."""
        if not plan.items:
            return True
        undo = None
        try:
            store = folder() / "undo"
            store.mkdir(mode=0o700, exist_ok=True)
            undo = Undo(tempfile.mkdtemp(prefix="run-", dir=store), plan.items)
            room = shutil.disk_usage(store).free
            for n, i in enumerate(plan.items):
                if self.stopped():
                    raise Halt()
                if i.old is not None:
                    s = os.lstat(i.came)
                    i.times = s.st_atime_ns, s.st_mtime_ns
                if i.folder or i.kind in ("new", "mode"):
                    continue
                i.kept = os.path.join(undo.at, str(n))
                if i.kind != "changed":
                    undo.bytes += i.old[3] if i.kind == "gone" else 0
                    try:
                        os.link(i.came, i.kept, follow_symlinks=False)
                        continue
                    except OSError as e:
                        if e.errno == errno.ENOENT:
                            raise
                if not (stat.S_ISREG(i.old[2]) or stat.S_ISLNK(i.old[2])):
                    raise OSError(errno.EINVAL, "no file")
                undo.bytes += i.old[3] if i.kind != "gone" else 0
                if i.old[3] * 2 > room:
                    raise OSError(errno.ENOSPC, "full")
                _copy(i.came, i.kept)
            os.chmod(undo.at, 0o500)                            # the command itself may go through all of the user's files, and shall leave these
        except (OSError, Halt) as e:
            if undo:
                undo.drop()
            if isinstance(e, Halt):
                raise
            plan.back = False
            return False
        plan.undo = undo
        with self.lock:
            self.live = [u for u in self.live if u.at]
            while self.live and (sum(u.bytes for u in self.live) + undo.bytes > MOST or sum(len(u.items) for u in self.live) + len(undo.items) > FILES):
                self.live.pop(0).drop()                         # the oldest goes first
            self.live.append(undo)
        return True

    def run(self, command: str, do: Callable[[], str]) -> str:
        plan, self.plan = self.plan, None
        if plan is None or plan.command != command.strip():
            return do()
        try:
            said = do()
        except Trouble:                                         # it never started
            self._let_go(plan)
            raise
        except BaseException:                                   # a part of it may be done, and that part can be taken back
            self._compare(plan)
            raise
        if self._compare(plan):
            self.odd = ODD
            said += " " + ODD
        return said

    def _compare(self, plan: Plan) -> bool:
        try:
            return self._after(plan)
        except Exception as e:                                  # the command has run, whatever goes wrong here
            log.error("trials: %s", type(e).__name__)
            self._let_go(plan)
            return False

    def _after(self, plan: Plan) -> bool:
        """Compares with the trial, and keeps the way back of what is the same. True if something is not."""
        if not plan.whole:
            return False
        done, odd, more = [], False, False
        fresh = {i.path for i in plan.items if i.kind == "new"}
        for i in plan.items:
            i.new = sign(i.path)
            fine = _as_tried(i, fresh)
            if fine and i.kept and i.kind != "changed" and (s := sign(i.kept)) and s[1] == i.old[1] and s != i.old:
                fine, more = False, True                        # it was written to before it was deleted
            if fine:
                done.append(i)
            else:
                odd = True
                more = more or i.new != plan.before.get(i.path) or i.kind == "moved" and sign(i.was) != i.old
        about: dict[str, set[str]] = {}
        for p in plan.before:
            about.setdefault(os.path.dirname(p), set()).add(os.path.basename(p))
        for d, was in plan.lists.items():
            now = names(d)
            if now is not None and was is not None and (now ^ was) - about.get(d, set()):
                odd = more = True
        undo = plan.undo
        if undo is None:
            return odd
        undo.items, undo.more = done, more
        if any(i.kept and not os.path.lexists(i.kept) for i in done) or not done:
            self._let_go(plan)
        else:
            self.keep(undo)
        return odd

    # ---- the end ----

    def _let_go(self, plan: Plan) -> None:
        if plan.undo is not None:
            plan.undo.drop()
            plan.undo = None

    def _forget(self) -> None:
        plan, self.plan = self.plan, None
        if plan is not None:
            self._let_go(plan)

    def start(self) -> None:
        """This is the program that runs: what an earlier one left behind goes, and the kernel is asked once whether there can be a copy."""
        for do in (layer.sweep, lambda: layer.sweep(folder() / "undo", "run-"), layer.why_not):
            try:
                do()
            except Exception as e:
                log.info("trials: %s", type(e).__name__)

    def close(self) -> None:
        self._forget()
        with self.lock:
            live, self.live = self.live, []
        for u in live:
            u.drop()


def _as_tried(i: Item, fresh: set[str]) -> bool:
    """Is that what the trial had made of it? `fresh`: where something new was made."""
    if i.kind == "gone":
        return i.new is None or i.path in fresh and i.new != i.old
    if i.new is None:
        return False
    if i.kind == "moved":
        return i.new[3:] == i.old[3:] and (sign(i.was) is None or i.was in fresh)
    if i.kind == "mode":
        return i.new[:2] == i.old[:2] and stat.S_IMODE(i.new[2]) == i.mode
    is_folder = stat.S_ISDIR(i.new[2])
    return is_folder and i.folder or is_folder == i.folder and (i.kind == "changed" and i.new != i.old or i.kind == "new" and bool(i.new[3]) != i.empty)


def _item(c: Change, before: dict[str, tuple | None]) -> Item:
    s = os.lstat(c.behind) if c.behind else None
    return Item(c.kind, c.path, c.was, c.folder, before[c.was or c.path], mode=stat.S_IMODE(s.st_mode) if s else 0, empty=bool(s) and not s.st_size)


def _keeps(changes: list[Change]) -> bool:
    """Is it little enough to be kept, and may it be?"""
    if len(changes) > FILES:
        return False
    total, me, ours = 0, os.getuid(), os.stat(folder()).st_dev
    for c in changes:
        if c.folder or c.kind in ("new", "mode"):
            continue
        s = os.lstat(c.was or c.path)
        if s.st_uid != me and not stat.S_ISLNK(s.st_mode):
            return False
        if not (stat.S_ISREG(s.st_mode) or stat.S_ISLNK(s.st_mode)) and (c.kind == "changed" or s.st_dev != ours):
            return False
        if c.kind != "gone" and s.st_dev == ours and c.kind == "moved":
            continue
        if stat.S_ISREG(s.st_mode) and (c.kind == "changed" or s.st_dev != ours) and not os.access(c.was or c.path, os.R_OK):
            return False
        total += s.st_size
    return total <= MOST


def _question(got: layer.Tried, told: Tale, back: bool, command: str) -> str:
    """What stands in front of the command."""
    ends = bool(_ENDS.search(command))
    whole = got.whole or ends and got.code is not None and not got.outside
    if told.said:
        text = told.text(back)
        text = text if whole else "In the trial it" + text[2:]
    elif got.late or got.full or got.code is None:
        text = ""
    elif ends:
        text = ""
    else:
        text = ("It changes only hidden caches." if told.only_noise else "It changes nothing in your files.") if whole else "In the trial it changed nothing in your files."
    more = []
    if got.late:
        more.append(f"I couldn't try it to its end, because it takes longer than {SECONDS:g} seconds, so it may do more." if text else f"{NOT}, because it takes longer than {SECONDS:g} seconds.")
    elif got.full:
        more.append("I couldn't try it to its end, because it writes too much, so it may do more." if text else f"{NOT}, because it writes too much.")
    if "internet" in got.outside:
        more.append("It also uses the internet, which I can't try first.")
    elif "program" in got.outside:
        more.append("It also asks other programs to do something, which I can't try first.")
    if ends:
        more.append(f"It {'also ' if text else ''}ends programs that run, which I can't try first.")
    elif got.code is None and not got.late and not got.full:
        more.append(f"{NOT}: it broke off.")
    elif got.code and not got.outside:
        more.append("The trial ended with an error.")
    return " ".join(x for x in (text, *more) if x)
