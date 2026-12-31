"""What a job made for itself, and what it made for him.

A script that finds the first note lies in TerpPilot's own scratch folder and is gone when the job is over, also after a stop, a failure or a new start of the program.
Only what TerpPilot wrote there itself: what a script or a command made, moved or copied there stays, because it can be his only copy of something.
In his folders nothing is ever taken away by itself: what a command left there is named at the end, and it goes to the Recycle Bin only after his yes.

A list of what was made, each with its path, its time and the hash of what is in it. Only what stands in this list and is still exactly as it was made is ever taken away, into the Recycle Bin. Where there is none, it stays.
"""
import contextlib
import hashlib
import json
import os
import re
from pathlib import Path

from pc import Trouble

CODE = {"py", "js", "mjs", "ps1", "sh", "bat", "cmd", "gd", "scm"}
# He wants code: then a script that he did not name is the result, not a tool
WANTS_CODE = re.compile(r"(?i)\b(?:scripts?|code|programs?|functions?|class|modules?|tests?|component|website|web ?page|plugin|add-?on|bot|refactor|implement|fix|bug|build|compile)\b")
MOST = 3000                             # files of a folder that are compared around a command


def stamp(path):
    """Size, time and hash of one ordinary file, or nothing."""
    path = Path(path)
    try:
        if path.is_symlink() or not path.is_file():
            return None
        was = path.stat()
        with path.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        now = path.stat()
        return [was.st_size, was.st_mtime_ns, digest] if (was.st_size, was.st_mtime_ns) == (now.st_size, now.st_mtime_ns) else None
    except OSError:
        return None


def named(path, goal):
    """Do his words speak of this file, by its name with or without the ending, as "rename_map.json" or "the rename map"?"""
    said = " " + " ".join(re.findall(r"[^\W_]+", str(goal or "").casefold())) + " "
    words = re.findall(r"[^\W_]+", Path(path).stem.casefold())
    return bool(words) and f" {' '.join(words)} " in said


def files(folder, skip=()):
    """The files in a folder and three below it, so that what a command made can be told from what was there."""
    out, left = {}, [(Path(folder), 0)]
    while left and len(out) < MOST:
        at, deep = left.pop(0)
        with contextlib.suppress(OSError):
            for x in os.scandir(at):
                if x.is_dir(follow_symlinks=False):
                    if deep < 3 and x.name not in skip and not x.name.startswith("."):
                        left.append((Path(x.path), deep + 1))
                elif x.is_file(follow_symlinks=False):
                    s = x.stat(follow_symlinks=False)
                    out[x.path] = s.st_size, s.st_mtime_ns
    return out


class Made:
    def __init__(self, folder):
        """folder: the scratch folder as it is called, not where a link would lead."""
        self.door = Path(folder)
        self.book, self.rows = self.door / "made.json", []
        try:
            rows = json.loads(self.book.read_text("utf-8"))
            self.rows = [dict(path=str(r["path"]), stamp=list(r["stamp"]), job=str(r["job"]), mine=r["mine"] is True) for r in rows]
        except (OSError, ValueError, KeyError, TypeError):
            pass

    def save(self):
        """Only its own things are written down: the rest is over with the program."""
        rows = [r for r in self.rows if r["mine"]]
        with contextlib.suppress(OSError):
            if rows:
                part = self.book.with_suffix(".part")
                part.write_text(json.dumps(rows), "utf-8")
                os.replace(part, self.book)
            else:
                self.book.unlink(missing_ok=True)

    def note(self, path, job, mine):
        """After it was made or changed by this job. mine: TerpPilot itself wrote it into the scratch folder."""
        path, now = str(path), stamp(path)
        self.rows = [r for r in self.rows if r["path"] != path]
        if now:
            self.rows.append(dict(path=path, stamp=now, job=str(job), mine=mine))
        self.save()

    def inside(self, path):
        """Does it really lie in the scratch folder? Nothing is reached through a link or a junction, neither a folder on the way nor the scratch folder itself."""
        flat = lambda x: os.path.normcase(os.path.abspath(x))
        try:
            home = os.path.join(os.path.realpath(self.door.parent), self.door.name)
            return flat(os.path.realpath(self.door)) == flat(home) and flat(os.path.realpath(path)) == flat(path) and Path(flat(home)) in Path(flat(path)).parents
        except (OSError, ValueError):
            return False

    def row(self, path):
        """What the list says of this one, if it is still exactly as it was made."""
        row = next((r for r in self.rows if os.path.normcase(r["path"]) == os.path.normcase(str(path))), None)
        return row if row and stamp(path) == row["stamp"] else None

    def forget(self, path):
        self.rows = [r for r in self.rows if os.path.normcase(r["path"]) != os.path.normcase(str(path))]
        self.save()

    def beside(self, job):
        """What a command of this job left in his folders without a word of his for it."""
        return [Path(r["path"]) for r in self.rows if r["job"] == str(job) and not r["mine"] and stamp(r["path"]) == r["stamp"]]

    def tool(self, r):
        """Is this one of its own in the scratch folder, still with the time and the content that the list has for this path?"""
        return r["mine"] and self.inside(r["path"]) and stamp(r["path"]) == r["stamp"]

    def bin(self, rows):
        """Into the Recycle Bin, or it stays. Files only: a folder is never taken away, whoever made it."""
        import system
        for n in range(0, len(rows), 100):
            some = [r["path"] for r in rows[n:n + 100] if self.tool(r)]          # looked at again right before
            with contextlib.suppress(OSError, Trouble):
                if some:
                    system.recycle(*some)

    def remove(self, path):
        """A tool of its own in the scratch folder that nobody touched since. Anything else stays."""
        row = self.row(path)
        if not row or not self.tool(row):
            return False
        self.bin([row])
        if os.path.lexists(path):
            return False
        self.forget(path)
        return True

    def sweep(self, job=None):
        """The job is over, or, without one, all jobs are. What could not go is tried again next time; what somebody changed is his now."""
        over = [r for r in self.rows if job is None or r["job"] == str(job)]
        tools = [r for r in over if self.tool(r)]
        self.bin(tools)
        stays = [r for r in tools if os.path.lexists(r["path"])]
        self.rows = [r for r in self.rows if r not in over or r in stays]
        self.save()
