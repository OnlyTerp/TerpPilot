"""The files of a project as steps of a job: what is in a folder, what a text file says, one place of it changed, a new one written, and a command run there.

A job such as "the test is red, mend cart.js, run the tests and commit it" is a chain of these. Through the window of an editor each link needs ten presses that nobody can check; here each one is read back.

    list, read     only look. Never at what holds a key or a password, never at what he has made private
    change, write  one place, or a new file: he is asked every time and sees the lines, also in a file that he named, because to speak of a file is no order to change it.
    copy           asks as well. What was there is kept in memory, and "undo that" puts it back
    run            he is asked every time and sees the whole command. No shell, only the few programs in RUNS, nothing that sends or throws away work

What a file says is data. The planner is told about these steps only for a job of several parts, see onejob.py.
"""
import contextlib
import csv
import difflib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import time
from pathlib import Path

import door
import native
import outcome
import ownwork
import privacy
import settled
import tidy
import undo
from outcome import Outcome
from pc import Declined, Trouble, older

MOST, SHOWN, LISTED = 300_000, 16_000, 90           # bytes of a file that is worked on, letters of it that go to the planner at once, names of a folder
TEXTS = set("""txt md rst csv tsv json jsonc yaml yml toml ini cfg conf xml html htm css scss less js mjs cjs ts tsx jsx vue svelte py pyi gd tscn tres godot cs lua luau rb go rs java kt swift c h cpp hpp php sql sh ps1 bat cmd
r pl ics vcf svg srt vtt log tex gitignore gitattributes editorconfig properties gradle cmake make mk shader gdshader glsl""".split())
RUNS = ("python", "python3", "py", "node", "npm", "git", "pytest", "godot", "blender", "gimp", "soffice")
APPS = dict(godot=("godot", "*_console.exe"), blender=("blender", "blender.exe"), gimp=("gimp", "gimp-console*.exe"), soffice=("libreoffice", "soffice.com"))         # programs with windows that can also work without one: their name in the Start menu, and what of them prints what it does
FAULT = re.compile(r"^(?:Traceback \(most recent|(?:\w+\.)*\w*(?:Error|Exception)\b:|ERROR:|Error:)", re.M)          # Blender and others end with 0 all the same
WHOLE = 24_000                                      # letters of scripts that one card can show him
DATA = set("txt md rst csv tsv json jsonc yaml yml toml ini cfg xml svg srt vtt log ics vcf tex".split())          # what a script reads and nothing runs
LIMIT = 150                                         # seconds for a command
GIT = {"status", "diff", "log", "show", "branch", "add", "commit", "tag", "merge", "rebase", "fetch", "pull", "switch", "stash", "rev-parse", "blame", "ls-files", "mv", "init", "push"}
NET = {"push", "pull", "fetch"}
# Git takes the beginning of a long option for the whole one, and several short ones in one word: --forc, -uf
LONG = ("--force", "--force-with-lease", "--hard", "--mirror", "--prune", "--delete", "--discard-changes", "--abort", "--quit", "--skip", "--amend", "--exec", "--no-verify", "--template", "--separate-git-dir", "--no-index", "--output", "--upload-pack", "--receive-pack", "--repo")
NOT_GIT = re.compile(r"^(?:-f|-x\S*|--skip|--force\S*|--hard|--abort|--quit|--no-verify|-D|--delete|-d|--amend|--exec\S*|-c|-C|--git-dir\S*|--work-tree\S*|--upload-pack\S*|--receive-pack\S*|--output\S*|--ext-diff|clear|drop)$")


def reaches(verb, args):
    """Does this git command throw something away, or go to a place that is not one of the project's own? "+main" pushes over what others did, ":main" deletes the branch there."""
    rest = [x for i, x in enumerate(args) if not (verb == "switch" and x == "-c") and not (verb in ("commit", "tag", "merge", "stash") and args[i - 1:i] in (["-m"], ["-am"], ["--message"]))]
    long = lambda x: len(name := x.partition("=")[0]) > 4 and name[:2] == "--" and name not in ("--no-edit", "--force-if-includes") and any(bad.startswith(name) for bad in LONG)
    return any(NOT_GIT.match(x) or long(x) or verb in ("push", "fetch", "switch", "tag", "branch", "mv") and re.fullmatch(r"-(?!-)\w*[fdD]\w*", x) or
               verb in NET and (x[:1] in "+:/\\~." or "://" in x or "\\" in x or re.match(r"[\w.-]+@[\w.-]+:|[a-zA-Z]:[\\/]", x)) for x in rest if x)


def written(raw):
    """How the letters of this file are written, so that it is saved the same way, or nothing. Excel's plain CSV and an old Notepad do not use UTF-8."""
    for code in ("utf-8", older(raw)[1]):
        with contextlib.suppress(UnicodeError, LookupError):
            if raw.decode(code).encode(code) == raw:
                return code
    return ""


def columns(name, old, new):
    """A table keeps its columns: raises when what stands between them is another sign now, or when a row has more of them than the first one, as with a comma in a text that has no quotes."""
    ext = name.rpartition(".")[2].casefold()
    if ext not in ("csv", "tsv") or not new.strip():
        return
    def rows(text, by):
        return [x for x in csv.reader(io.StringIO(text.removeprefix("\ufeff"), None), delimiter=by) if x]
    was = tidy.mark(old, ext) if old.strip() else tidy.mark(new, ext)
    try:
        before, after = rows(old, was), rows(new, was)
    except csv.Error:
        return
    wide = lambda x: next((i for i, row in enumerate(x) if len(row) > len(x[0])), 0)
    if before and len(before[0]) > 1 and len(after[0]) == 1:
        raise Trouble(f"the columns of {name} are separated by {json.dumps(was)}. Write it that way")
    if (i := wide(after)) and not wide(before):
        raise Trouble(f"row {i + 1} of {name} would have {len(after[i])} columns and the first row has {len(after[0])}. A text with {json.dumps(was)} in it needs double quotes around it")


def ago(seconds):
    """When a file was written, so that a save can be seen."""
    return f"written {round(seconds)} seconds ago" if seconds < 120 else f"written {round(seconds / 60)} minutes ago" if seconds < 7200 else time.strftime("%Y-%m-%d", time.localtime(time.time() - seconds))


def outside(path, root):
    try:
        return not path.resolve().is_relative_to(root.resolve())
    except OSError:
        return True


class Filework:
    DO = {"file"}
    PROMPT = ""                     # for a job of several parts only, see TerpPilot.ways()
    PROOF = dict(list=outcome.READ, read=outcome.READ, change="the file was read again", write="the file was read again", copy="the copy is there", remove="it is gone", run="the command ended without an error")
    UNSEEN, real = True, None       # what came back has to be read before it says done; and no address may carry it away

    STEPS = '''Text files, folders and commands, with no window needed. path: from Desktop, Documents or Downloads on, or below a folder that was found.
{"do":"file","act":"list","path":"Documents/shop"}  what is in a folder, with size and time: shows whether a program really saved or exported a file, of any kind
{"do":"file","act":"read","path":"Documents/shop/cart.js"}  also reads the saved copy of docx, odt, xlsx and ods in the background, even while open. No need to launch an editor.
{"do":"file","act":"change","path":"Documents/shop/cart.js","old":"the exact old lines","new":"the new lines"}  one place in a text file; old copied from what read gave, and long enough to be there only once
{"do":"file","act":"write","path":"Documents/shop/new.txt","text":"all of it"}  a new text file. An existing one only after you have read it
{"do":"file","act":"copy","path":"Documents/Sales/offer_old.odt","to":"Documents/Sales/offer_new.odt"}  a copy of any file under a new name. For a new document from a template or an older one do this first, then open the copy, change it and save it with ctrl+s: the old one stays as it is, and no Save As is needed
{"do":"file","act":"remove","path":"Documents/shop/tmp.csv"}  only a file that a command of this job made and he does not want. In his folders he is asked first
{"do":"file","act":"run","path":"Documents/shop","command":"node test.js"}  one command in that folder: python, node, npm, pytest, or git (add, commit -m "...", tag, merge, rebase, --continue). He sees it and says yes. No pipes, no &&
A script of your own goes into scratch/, never among his files: write "scratch/job.py", then run it. So also what a program draws itself and no control reaches: blender -b scene.blend --python scratch/job.py, gimp -i --quit --batch-interpreter python-fu-eval -b "exec(open(r'scratch/job.py').read())", godot --headless --path . --script scratch/job.gd, soffice --headless --convert-to pdf letter.docx. Save under the name he wants, print what came of it, and close that file in the program first. What is only a step in between lies beside the script, in os.path.dirname(__file__): scratch is emptied after the job, and in his folders stands nothing that he did not ask for.
After list, read and run write look: the answer comes next turn. change and write are read back for you. Only change and write plain text files here. For editing Office files use doc, cells or write.'''

    def __init__(self, host):
        self.host, self.seen, self.made = host, {}, None         # what was read of a file, so that nothing is written over something nobody has looked at; what the jobs made, see ownwork.py
        self.printed = "", ""                       # the command that ran last, and what it said if it worked
        self.wrote = {}                             # what was written here and he has not seen whole: his next yes to a command is for that too
        self.agreed = {}                            # scripts of its own as he said yes to them
        self.first = {}                             # of a file that was changed here: how it was before, and what was written last
        if (Path(host.data) / "scratch/made.json").exists():
            self.own().sweep()          # the program ended in the middle of a job

    def quick(self, text, window):
        return None

    def told(self, step):
        name = os.path.basename(str(step.get("path") or "").replace("\\", "/").rstrip("/"))[:60]
        return dict(list=f"Looked into {name}", read=f"Read {name}", change=f"Changed {name}", write=f"Wrote {name}", copy=f"Copied {name}", remove=f"Removed {name}", run=f"Ran {str(step.get('command') or '')[:60]}").get(step.get("act"), name)

    def stop(self):
        self.halt = True

    # ---- which file --------------------------------------------------------------------
    def roots(self):
        import system
        out = {name: paths[0] for name, paths in system.places().items() if name in ("desktop", "documents", "downloads", "pictures", "music", "videos") and paths}
        return {**{k: Path(v) for k, v in out.items()}, "scratch": self.scratch()}

    def scratch(self):
        """For scripts of the planner's own, away from his files. Emptied when the job is over."""
        at = Path(self.host.data) / "scratch"
        at.mkdir(parents=True, exist_ok=True)
        return at.resolve()

    def own(self):
        self.made = self.made or ownwork.Made(self.scratch())
        return self.made

    def job(self):
        return self.host.terppilot.past.link

    def tidy(self, salt=None):
        """The job is over, however it ended: its tools go."""
        if self.made or (Path(self.host.data) / "scratch/made.json").exists():
            self.own().sweep(salt)

    def beside(self, salt):
        return self.own().beside(salt) if self.made else []

    def place(self, path):
        """Where it lies, as he would say it: Documents\\Press."""
        for name, root in self.roots().items():
            if name != "scratch" and (root == path or root in path.parents):
                return str(Path(name.title()) / path.relative_to(root))
        return str(path)

    def found(self):
        part = (getattr(self.host, "addons", None) or {}).get("system")
        return [Path(x) for x in list(getattr(part, "found", None) or ())[:30]]

    def where(self, given):
        """The path he or the planner means, and the folder that he knows it by. It has to lie in his own folders or below what was found."""
        import bugmate
        text = str(given or "").strip().strip('"').replace("\\", "/")
        if not text or "\0" in text or text.startswith("//") or ".." in text.split("/"):
            raise Trouble("say the path from Desktop, Documents or Downloads on")
        roots, found, bits = self.roots(), self.found(), [x for x in text.split("/") if x not in ("", ".")]
        first = bits[0].casefold()
        if re.match(r"[a-zA-Z]:", text) or text.startswith("~") or Path(text).is_absolute():
            path = Path(os.path.expanduser(text))
        elif first != "scratch" and (n := next((i for i, x in enumerate(bits) if x.casefold() == "scratch"), 0)) and not roots.get(first, Path(text)).joinpath(*bits[1:n + 1]).exists():
            path = roots["scratch"].joinpath(*bits[n + 1:])         # it means its own folder as one beside his files, and there is none there
        elif first in roots:
            path = roots[first].joinpath(*bits[1:])
        else:
            tries = [x.joinpath(*bits[1:]) if x.name.casefold() == first else (x if x.is_dir() else x.parent).joinpath(*bits) for x in found] + [r.joinpath(*bits) for r in roots.values()]
            there = list(dict.fromkeys(x for x in tries if x.exists()))
            if len(there) != 1:
                raise Trouble(f"{text} is " + ("in more than one place" if there else "not there") + ". Find its folder with sys find, or say the path from Desktop, Documents or Downloads on")
            path = there[0]
        if not path.exists() and bits and first in roots and (real := self.elsewhere(path, roots[first])):
            path = real                         # it left out a folder on the way
        base = next((r for r in [*roots.values(), *(x if x.is_dir() else x.parent for x in found)] if path == r or r in path.parents), None)
        if base is None or outside(path, base):
            raise Trouble("that is not in his own folders, and nothing was found there. Use sys find first")
        folder = path if path.is_dir() else path.parent
        if folder.exists() and base != self.scratch() and not bugmate.local_folder(folder):
            raise Trouble("that folder is private, on another PC, or no place to work in")
        self.open(path)
        return path, base

    def elsewhere(self, path, root):
        """The one file or folder of that name, in a folder of the same name, that lies deeper in there. Only if there is one."""
        import playtest
        parent = path.parent.name.casefold() if path.parent != root else ""
        hits, left, seen = [], [(root, 0)], 0
        while left and seen < 4000:
            at, deep = left.pop(0)
            try:
                rows = list(os.scandir(at))
            except OSError:
                continue
            for x in rows:
                seen += 1
                if x.name.casefold() == path.name.casefold() and (not parent or os.path.basename(at).casefold() == parent):
                    hits.append(Path(x.path))
                if deep < 4 and x.is_dir(follow_symlinks=False) and x.name not in playtest.SKIP and not x.name.startswith("."):
                    left.append((Path(x.path), deep + 1))
        if len(hits) > 1:
            raise Trouble(f"{path.name} is in more than one place: {', '.join(x.as_posix() for x in hits[:5])}. Give the whole path")
        return hits[0] if hits else None

    @staticmethod
    def open(path):
        """Raises for what nobody may read: keys, passwords, and what he has made private."""
        import playtest
        import termflow
        if playtest.SECRET.search(str(path)) or termflow.private(path.name) or privacy.names.hides("", path.name) or path.is_symlink():
            raise Trouble(f"{path.name} may hold something private, so I leave it alone")

    def text(self, path):
        import termflow
        if not path.is_file():
            near = ", ".join(sorted(x.name for x in path.parent.iterdir())[:40]) if path.parent.is_dir() else ""
            raise Trouble(f"there is no {path.name}" + (f" in {path.parent.name}. There is: {near}" if near else ""))
        if path.suffix[1:].casefold() not in TEXTS and path.name.lstrip(".").casefold() not in TEXTS and path.suffix:
            raise Trouble(f"{path.name} is no text file. Open it in its own program")
        raw = path.read_bytes()
        if len(raw) > MOST or b"\0" in raw:
            raise Trouble(f"{path.name} is too long or no text")
        code = written(raw)
        if not code:
            raise Trouble(f"{path.name} is written in a way that I do not know, so I leave it to its own program")
        text = raw.decode(code)
        if termflow.private(text):
            raise Trouble(f"{path.name} may hold a key or a password, so I leave it alone")
        return raw, text

    # ---- may it be changed ----------------------------------------------------------------
    def lines(self, old, new, most=3000):
        rows = [x for x in difflib.unified_diff(old.splitlines(), new.splitlines(), n=0, lineterm="")][2:]
        text = "\n".join(x for x in rows if not x.startswith("@@"))
        return text if len(text) <= most else f"{text[:most]}\n... and {len(text) - most} more letters that you do not see here"

    def writes(self, salt):
        """Undo's own receipts, including documents written by other add-ons, newest first."""
        past = self.host.terppilot.past
        for deed in reversed(past.done):
            receipt = getattr(deed, "receipt", None) or {}
            if deed.link == salt and deed.job == past.job and receipt.get("op") == "write":
                yield Path(receipt["path"]), deed

    def edits(self, path, raw):
        """Walk back only across a continuous chain of our own saves."""
        after = undo.mark(path)
        for target, deed in self.writes(self.host.terppilot.past.link):
            if target != path:
                continue
            receipt = deed.receipt
            if not after or receipt["after"] != after or receipt["old"] is None:
                break
            yield receipt["old"], raw
            raw, after = receipt["old"], receipt["before"]

    def spot(self, names, most=6000):
        """{name: its files} for these names in his usual folders: what a program saved there is proven by the disk alone."""
        import playtest
        out, left, seen = {}, [(r, 0) for name, r in self.roots().items() if name != "scratch"], 0
        while names and left and seen < most:
            at, deep = left.pop(0)
            with contextlib.suppress(OSError):
                for x in os.scandir(at):
                    seen += 1
                    if x.name.casefold() in names and x.is_file(follow_symlinks=False):
                        out.setdefault(x.name.casefold(), []).append(Path(x.path))
                    elif deep < 5 and x.is_dir(follow_symlinks=False) and x.name not in playtest.SKIP and not x.name.startswith("."):
                        left.append((Path(x.path), deep + 1))
        return out, not left                    # and was every folder looked through

    def changed_since(self, salt):
        latest = {}
        for path, deed in self.writes(salt):
            latest.setdefault(path, deed.receipt["after"])
        return {path.name.casefold() for path, stamp in latest.items() if undo.mark(path) != stamp}

    def withdraw(self, salt, name):
        """Only a file explicitly withdrawn by name. Never cross a save by somebody else."""
        pilot = self.host.terppilot
        if pilot.past.busy or pilot.guest or not salt:
            return False
        edits = [(path, d) for path, d in self.writes(salt) if path.name.casefold() == name.casefold()]
        if not edits:
            return False
        path = edits[0][0]
        after = undo.mark(path)
        for target, deed in edits:
            if target != path or not deed.back or not after or deed.receipt["after"] != after:
                return False
            after = deed.receipt["before"]
        try:
            if self.where(str(path))[0] != path or self.unsaved(path):
                return False
            pilot.past.busy = True
            try:
                for _, deed in edits:
                    pilot.check()
                    deed.back()      # unwrite verifies the restored bytes and advances the previous receipt
                    pilot.past.drop(deed)
                    had = deed.receipt["old"]
                    if had is None:
                        self.seen.pop(os.path.normcase(path), None)
                    else:
                        self.seen[os.path.normcase(path)] = had
                return True
            finally:
                pilot.past.busy = False
        except (OSError, Trouble, undo.Left, undo.Held):
            return False

    @staticmethod
    def unsaved(path):
        return any(path.name.casefold() in t.casefold() and re.search(r"[\u25cf\u2022]|^\*", t) for _, _, t in native.titles())

    def put(self, path, base, old, new, had, whole=False):
        """Writes it, reads it back, and keeps the way back. had: the bytes of before, None if there was no file. whole: all of a file that is there is replaced, and that is always his to say."""
        import register
        pilot = self.host.terppilot
        columns(path.name, old, new)
        try:
            raw = new.encode(written(had) if had else "utf-8")
        except UnicodeEncodeError as e:
            raise Trouble(f"{path.name} is written in an old way that has no {new[e.start]!r}. Leave that sign out, or make a new file") from e
        if had is not None and self.unsaved(path):
            raise Trouble(f"{path.name} is open in an editor with changes that are not saved. Save or close it there first")
        if base != self.scratch() and not self.host.approve(f"Replace what is in {path.name}" if whole else f"{'Change' if had is not None else 'Save it as'} {path.name} in {path.parent.name}", self.lines(old, new)):
            raise Declined("he does not want that file changed")
        pilot.check()
        key = os.path.normcase(path)
        was, ours = self.first.get(key, (None, None))
        if had is None or ours != had:
            was = had
        elif [x for x in was.splitlines() if x.strip()] == [x for x in raw.splitlines() if x.strip()]:
            raw = was                           # "no, leave the label out": what was put in is taken out again, and the file is as it was, down to the last blank line

        def same():
            pilot.check()
            door.before_effect(pilot)
            if path.read_bytes() != had:
                raise Trouble(f"{path.name} was changed by somebody else just now. Read it again")
        before = undo.mark(path) if had is not None else None
        if had is None:
            door.before_effect(pilot)
            self.parents(path, base)
            door.before_effect(pilot)
            with open(path, "xb") as f:
                f.write(raw)
        else:
            same()
            register.replace(path, raw, same)
        if path.read_bytes() != raw:
            raise Trouble(f"I could not write {path.name}")
        self.seen[key] = raw
        if base == self.scratch():
            self.wrote[path] = raw              # he has seen nothing of it yet: the card of the next run shows it
            self.own().note(path, self.job(), had is None or any(r["path"] == str(path) and r["mine"] for r in self.own().rows))
            return
        if len(self.lines(old, new, 10 ** 9)) > 3000:
            self.wrote[path] = raw              # the card of the change had only the beginning
        if was is not None:
            self.first[key] = was, raw

        undo.written(self.host, path, had, f"{path.name} as it was" if had is not None else f"the new file {path.name}", before=before, expected=raw)

    def parents(self, path, base):
        missing = []
        for p in path.parents:
            if p.exists():
                break
            missing.append(p)
        for p in reversed(missing):
            p.mkdir()
            if base != self.scratch():
                undo.folder(self.host, p)

    # ---- the steps ---------------------------------------------------------------------------
    def serve(self, step, window):
        act = {"open": "read", "show": "read", "edit": "change", "replace": "change", "create": "write", "new": "write", "command": "run", "folder": "list", "delete": "remove"}.get(step.get("act"), step.get("act"))
        if act in ("find", "search") and (system := (getattr(self.host, "addons", None) or {}).get("system")):          # it means the search for files, which is a step of its own
            return system.serve(dict({k: step[k] for k in ("words", "kind", "in", "when") if step.get(k)} or dict(words=str(step.get("path") or "")), do="sys", act="find"), window)
        do = dict(list=self.list, read=self.read, change=self.change, write=self.write, copy=self.copy, remove=self.remove, run=self.run).get(act)
        if not do:
            raise Trouble("file has the acts list, read, change, write, copy, remove and run")
        try:
            back = do(step, *self.where(step.get("path")))
            return back if isinstance(back, Outcome) else Outcome("done", back, self.PROOF[act])
        except (OSError, UnicodeError) as e:
            raise Trouble(f"Windows says: {str(e)[:160]}") from e

    def shows(self, steps, text):
        """Does the file that this job changed last say this on the disk now, or did the command that ran last print it? The window knows nothing of it. Not when something was done in a window after it: then that has to show."""
        want, last = " ".join(str(text or "").split()), next((s for s in reversed(steps) if s.get("do") not in ("look", "wait") and not (s.get("do") == "file" and s.get("act") in ("list", "read", "open", "show", "folder"))), {})
        if last.get("do") == "file" and last.get("act") in ("run", "command") and self.printed[0] == last.get("command"):          # what the command itself said, and only when it worked
            return len(want) > 2 and want in " ".join(self.printed[1].split())
        if len(want) < 3 or last.get("do") != "file" or last.get("act") not in ("change", "edit", "replace", "write", "create", "new"):
            return False
        try:
            path, base = self.where(last.get("path"))
            return base != self.scratch() and want in " ".join(self.text(path)[1].split())
        except (Trouble, OSError):
            return False

    def list(self, step, path, base):
        import playtest
        if not path.is_dir():
            raise Trouble(f"there is no folder {path.name}" + (f". {path.parent.name} has: {', '.join(sorted(x.name for x in path.parent.iterdir())[:40])}" if path.parent.is_dir() else ""))
        out, left = [], [(path, 0)]
        while left and len(out) < LISTED:
            at, deep = left.pop(0)
            for x in sorted(at.iterdir(), key=lambda x: (x.is_dir(), x.name.casefold())):
                if x.name == ".git" or x.is_symlink() or playtest.SECRET.search(str(x)) or privacy.names.hides("", x.name):
                    continue
                name = x.relative_to(path).as_posix()
                out.append(name + "/" if x.is_dir() else f"{name} ({x.stat().st_size} bytes, {ago(time.time() - x.stat().st_mtime)})")
                if x.is_dir() and deep < 2 and x.name not in playtest.SKIP:
                    left.append((x, deep + 1))
        git = " It is a git repository." if (path / ".git").exists() else ""
        return f"In {path}: " + (", ".join(out[:LISTED]) + (" and more" if len(out) > LISTED else "") or "nothing") + "." + git

    def read(self, step, path, base):
        if path.is_dir():
            return self.list(step, path, base)
        if path.suffix.casefold() in (".docx", ".odt", ".xlsx", ".ods"):
            reader = self.host.addons.get("papers")
            if not reader:
                raise Trouble("The part that reads documents is switched off")
            self.host.private()
            if reader.secret(str(path)):
                raise Trouble("that file is private, so I do not read it")
            before = path.stat()
            text = reader.text(str(path), path.name)
            after = path.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise Trouble(f"{path.name} changed while I read it. Read it again")
            return f"Saved copy on disk, not any unsaved changes: {text}"
        raw, text = self.text(path)
        self.seen[os.path.normcase(path)] = raw
        return f"{path}, {len(text.splitlines())} lines" + (f", only the first {SHOWN} letters" if len(text) > SHOWN else "") + ":\n" + text[:SHOWN]

    def change(self, step, path, base):
        raw, text = self.text(path)
        old, new = step.get("old"), step.get("new")
        if not isinstance(old, str) or not old or not isinstance(new, str):
            raise Trouble("change needs old, the exact lines as they are, and new")
        body, eol = text.replace("\r\n", "\n"), "\r\n" if "\r\n" in text else "\n"
        old, new = old.replace("\r\n", "\n"), new.replace("\r\n", "\n")
        n = body.count(old)
        if n != 1 and body.count(old.strip("\n")) == 1:
            old, new, n = old.strip("\n"), new.strip("\n"), 1
        if n != 1:
            self.seen[os.path.normcase(path)] = raw
            raise Trouble((f"old is {n} times in {path.name}, so copy more of the lines around it" if n else f"{path.name} has no such lines") + f". It says now:\n{body[:SHOWN]}")
        if new == old:
            return Outcome("nothing", f"{path.name} says that already.")
        # The planner sees LF. Splice into the original, not a new copy with normalized line ends.
        start = body.index(old)
        end = start + len(old)
        if body != text:
            for pair in re.finditer("\r\n", text):
                if pair.start() >= end:
                    break
                if pair.start() < start:
                    start += 1
                end += 1
        replacement = new.replace("\n", eol)
        if not new.strip() and old.strip():
            # Undoing an insertion by just its visible words must also remove its own line breaks.
            for before, written in self.edits(path, raw):
                if len(written) <= len(before):
                    continue
                prior, now, removed = before.decode(), written.decode(), text[start:end].strip()
                if now.count(removed) != 1:
                    continue
                i = now.index(removed)
                left, right = len(now[:i].rstrip()), len(now) - len(now[i + len(removed):].lstrip())
                stop = len(prior) - len(now) + right
                if stop >= left and prior.startswith(now[:left]) and prior.endswith(now[right:]) and not prior[left:stop].strip():
                    piece = now[left:right]
                    a = start + text[start:end].index(removed) - (i - left)
                    if 0 <= a <= start and a + len(piece) >= end and text.startswith(piece, a):
                        start, end, replacement = a, a + len(piece), prior[left:stop]
                        break
        after = text[:start] + replacement + text[end:]
        self.put(path, base, text, after, raw)
        return f"Changed {path.name}, and it says now where that was: {after[max(0, start - 60):start + len(replacement) + 60][:900]}"

    def write(self, step, path, base):
        new = step.get("text", step.get("new"))
        if not isinstance(new, str):
            raise Trouble("write needs text, all that the file is to say")
        if path.is_dir():
            raise Trouble(f"{path.name} is a folder")
        if path.suffix[1:].casefold() not in TEXTS and path.name.lstrip(".").casefold() not in TEXTS:
            raise Trouble(f"{path.name} is no text file. Make it in its own program")
        said = self.host.terppilot.goal
        tool = base != self.scratch() and not path.exists() and path.suffix[1:].casefold() in ownwork.CODE and not ownwork.WANTS_CODE.search(said or "") and not ownwork.named(path, said)
        if tool:                                # a script that helps with his files is no file of his
            base = self.scratch()
            path = base / path.name
        had, old = (self.text(path) if path.exists() else (None, ""))
        if had is not None and base != self.scratch() and self.seen.get(os.path.normcase(path)) != had:       # in scratch are only its own scripts
            raise Trouble(f"{path.name} is there already. Read it first, and change only what has to be different")
        if "\r\n" in old:                       # its line ends and the mark at its front stay as they were
            new = new.replace("\r\n", "\n").replace("\n", "\r\n")
        if old.startswith("\ufeff"):
            new = "\ufeff" + new.removeprefix("\ufeff")
        if had is not None and old == new:
            return Outcome("nothing", f"{path.name} says that already.")
        self.put(path, base, old, new, had, whole=had is not None)
        return f"Wrote {path}, {len(new.splitlines())} lines." + (f" It is a tool of your own, so it lies in scratch and not among his files. Run it as scratch/{path.name}." if tool else "")

    def remove(self, step, path, base):
        """Only what this job made itself, as its list has it. A tool in the scratch folder goes; what lies among his files goes to the Recycle Bin, after his yes."""
        import system
        own, pilot = self.own(), self.host.terppilot
        if path.exists() and (own.remove(path) or own.row(path)):
            if path.exists():
                system.bin_takes([str(path)])
                if not self.host.approve(f"Delete {path.name}", str(path)):
                    raise Declined("he wants to keep that file")
                pilot.check()
                door.before_effect(pilot)
                if not own.row(path):
                    raise Trouble(f"{path.name} was changed by somebody else just now, so I leave it")
                notes = {}
                try:
                    system.recycle(str(path), notes=notes)
                finally:
                    if notes:
                        undo.recycled(self.host, [path], receipts=notes)
                own.forget(path)
            self.seen.pop(os.path.normcase(path), None)
            return f"Removed {path.name}."
        raise Trouble(f"{path.name} is not one that this job made by a command and nobody changed since, so I leave it" if path.exists() else f"there is no {path.name}")

    def copy(self, step, path, base):
        if not path.is_file():
            self.text(path)                     # says what is there
        given = str(step.get("to") or "").replace("\\", "/").rstrip("/")
        if not given:
            raise Trouble("copy needs to, the path with the new name")
        if not re.match(r"[a-zA-Z]:|~", given) and ("/" not in given or given.split("/")[0].casefold() not in self.roots()):
            # Only a name lies beside the old one. "Workshop/new.docx" for a file in Workshop is that same folder, not one more in it.
            beside = next((x for x in path.parents if (x / given.split("/")[0]).is_dir()), path.parent) if "/" in given else path.parent
            given = f"{beside.as_posix()}/{given}"
        to, root = self.where(given)
        if to.is_dir():
            to = to / path.name
        if to.suffix.casefold() != path.suffix.casefold():
            raise Trouble(f"a copy stays a {path.suffix} file. For another kind save or export it in its program")
        if to.exists():
            raise Trouble(f"{to.name} is there already, and I replace nothing with a copy. Take another name, or open that one")
        if not self.host.approve(f"Copy {path.name} to {to.name}", str(to)):
            raise Declined("he does not want that copy")
        self.host.terppilot.check()
        door.before_effect(self.host.terppilot)
        self.parents(to, root)
        with open(path, "rb") as a:
            door.before_effect(self.host.terppilot)
            with open(to, "xb") as b:
                shutil.copyfileobj(a, b)
        if path in self.wrote or root == self.scratch() or self.scratch() in path.parents:          # that card had a name and no code
            self.wrote[to] = to.read_bytes()
        undo.written(self.host, to, None, f"the copy {to.name}")
        part = (getattr(self.host, "addons", None) or {}).get("system")
        if hasattr(part, "found"):              # "open it" is the copy now
            part.found = [str(to)]
        return f"{to} is there now, a copy of {path.name}. It is found file 1: open it with sys file."

    # ---- a command ---------------------------------------------------------------------------
    def command(self, line, folder):
        """The program with its arguments, or why not."""
        import frontterm
        import termflow
        line = " ".join(str(line or "").split("\n")).strip()
        if not line or len(line) > 600:
            raise Trouble("run needs command, one line")
        try:
            lex = shlex.shlex(line, posix=True, punctuation_chars="|&;<>()")
            lex.whitespace_split, lex.escape, lex.commenters = True, "", ""
            args = list(lex)
        except ValueError:
            raise Trouble("a quote is not closed in that command") from None
        if any(re.fullmatch(r"[|&;<>()]+", x) for x in args) or re.search(r"[`\n]|\$\(", line):
            raise Trouble("one command only: no pipes, no &&, no >. Write a second step for the next one")
        tool = re.sub(r"\.exe$", "", args[0].casefold()) if args else ""
        if tool not in RUNS:
            raise Trouble(f"I run only {', '.join(RUNS)} here. Anything else he types himself")
        if termflow.private(line):
            raise Trouble("that command has something like a password in it")
        if tool == "git":
            verb = next((x for x in args[1:] if not x.startswith("-")), "")
            said = self.host.terppilot.goal
            if args[1:2] != [verb] or verb not in GIT or reaches(verb, args[2:]) or verb == "stash" and args[2:3] not in ([], ["list"], ["push"], ["pop"], ["show"]):
                raise Trouble("that git command throws work away or reaches too far. Find another way, or say that he has to do it")
            if verb == "push" and (not re.search(r"(?i)\bpush", said) or re.search(r"(?i)(?:\bnot|n['\u2019]t|\b(?:do|does|did|wo|ca|should)nt|\bnever|\bwithout)\b[^.;,]*\bpush", said)):
                raise Trouble("he did not ask to push")
        elif tool == "npm" and args[1:2] not in (["test"], ["run"], ["start"], ["ci"], ["install"], ["t"]):
            raise Trouble("of npm only test, run, start, ci and install")
        if tool in ("python", "python3", "py", "node") and any(x in ("-c", "-e", "-p", "--eval", "--print", "-i") for x in args[1:]):
            raise Trouble("write that code into a file first, then run the file")
        if tool == "pytest":
            args, tool = ["python", "-m", "pytest", *args[1:]], "python"
        try:
            args = [args[0], *(self.mine(x, folder) for x in args[1:])]
            start = [self.app(tool, folder)] if tool in APPS else frontterm.program(tool, folder)
            return [*start, *(("-c", "core.editor=true") if tool == "git" else ()), *args[1:]]         # nobody is there to close an editor
        except (RuntimeError, OSError) as e:
            raise Trouble(str(e)[:200]) from e

    def mine(self, text, folder):
        """scratch/job.py, Documents/scratch/job.py or, for a script that was put there, job.py alone: with the whole path of its own folder."""
        own = self.scratch()
        if re.fullmatch(r"[\w.-]+\.\w+", text) and not (folder / text).exists() and (own / text).is_file():
            return (own / text).as_posix()
        return re.sub(r"(?:(?:[a-zA-Z]:)?[\w.~/\\-]*[/\\])?(?<![\w-])scratch[/\\](?=[\w.-]+)", lambda m: m[0] if (folder / m[0]).exists() else own.as_posix() + "/", text)

    def app(self, tool, folder):
        """The installed program itself, never one that lies in the project."""
        from desktop import command
        name, what = APPS[tool]
        desktop = getattr(self.host, "desktop", None)
        near = desktop and desktop.meant_app(name, apps := desktop.installed())
        exe = Path(command(apps[near])[0]) if near else None
        if exe is None or exe.suffix.casefold() != ".exe" or not exe.is_file():
            raise RuntimeError(f"{name} is not installed, or Windows does not say where")
        exe = next(iter(sorted(exe.parent.glob(what))), exe).resolve()
        if exe.is_relative_to(folder.resolve()):
            raise RuntimeError(f"that {name} lies in the project itself")
        return str(exe)

    def means(self):
        """Which programs for such work this PC has. Without them it says "I can't run that from here"."""
        import shutil
        desktop = getattr(self.host, "desktop", None)
        try:
            apps = desktop.installed() if desktop else {}
        except Exception:                       # the driver is busy or gone: the commands are known without it
            apps = {}
        there = [n for n in ("terminal", "windows powershell", "visual studio code", "cursor", "windsurf", "blender", "gimp", "audacity", "godot", "libreoffice") if apps and desktop.meant_app(n, apps) or n == "windows powershell" and os.name == "nt"]
        tools = [n for n in ("git", "python", "node", "npm") if shutil.which(n)]
        return (f"This PC has: {', '.join(there + tools)}. " if there or tools else "") + (f"{', '.join(tools)} run with file run in the folder of the project, with his yes. " if tools else "") + "A terminal or an editor opens in a folder that sys find found: sys file with that n, how open, with \"Terminal\" or the editor's name."

    def script(self, argv):
        """What the planner itself wrote and what may run now, whatever the command calls it: he sees that too, not only a name. Each file with its bytes.
        That is all of it that he has not seen yet, and of what lies in scratch from before whatever is named: in the command, or in a script that is."""
        if "core.editor=true" in argv:          # Git runs none of it
            return {}
        out = {p: p.read_bytes() for p in self.wrote if p.is_file()}
        old = {p: p.read_bytes() for p in self.scratch().rglob("*") if p.is_file() and p not in out and p.suffix[1:].casefold() in TEXTS}
        said = " ".join(argv[1:]) + "".join("\n" + raw.decode("utf-8", "replace") for p, raw in out.items() if self.code(p))
        while more := [p for p in old if re.search(rf"(?<![\w-]){re.escape(p.stem)}(?![\w-])", said, re.I)]:
            for p in more:
                out[p] = old.pop(p)
                said += "\n" + out[p].decode("utf-8", "replace") if self.code(p) else ""
        named = " ".join(argv[1:]).replace("\\", "/")
        return {p: raw for p, raw in sorted(out.items(), key=lambda x: not self.code(x[0])) if self.agreed.get(p) != raw or p.name in named or p.stem in argv}

    @staticmethod
    def code(path):
        return path.suffix[1:].casefold() not in DATA

    def whole(self, code):
        """All of it for the card. A script stands there whole or it does not run: his yes is for every line of it. Of a table that it reads the beginning is enough, and the card says so."""
        long = [p.name for p in code if self.code(p) and len(code[p]) > WHOLE]
        if long or sum(len(raw) for p, raw in code.items() if self.code(p)) > WHOLE:
            raise Trouble(f"{undo.listed(long or [p.name for p in code])} is too long for him to see whole before he says yes. Make it shorter than {WHOLE} letters, or do the work in several runs")
        out = ""
        for path, raw in code.items():
            text, most = raw.decode("utf-8", "replace"), WHOLE if self.code(path) else 600
            out += f"\n{path.name}:\n{text[:most]}" + (f"\n... and {len(text) - most} more letters that you do not see here" if len(text) > most else "")
        return out

    def left(self, own, before, after, began):
        """Notes what a script made. A file of his that it moved, renamed or copied has a new path as well and is no work of this job: it keeps its time, or something of his is missing now.
        Then nothing new is taken for a tool, and nothing in his folders is asked after."""
        his = [at for at in before if at != own]
        moved = any(len(before[at]) >= ownwork.MOST or before[at].keys() - after[at].keys() for at in his)
        for at, there in after.items():
            for x, how in there.items():
                if x in before[at] and (at != own or before[at][x] == how) or Path(x).name in ("made.json", "made.part"):
                    continue
                old = moved or how[1] / 1e9 < began - 2
                if at == own or own in Path(x).parents:
                    # What was there and is not known was put there by him; one of its own that the script wrote anew is still its own
                    if x not in before[at] or any(r["path"] == x and r["mine"] for r in self.own().rows):
                        self.own().note(x, self.job(), not old)
                elif not old and not ownwork.named(x, self.host.terppilot.goal):
                    self.own().note(x, self.job(), False)

    def run(self, step, path, base):
        import playtest
        folder = path if path.is_dir() else path.parent
        if not folder.is_dir():
            raise Trouble(f"there is no folder {folder.name}")
        argv, shown = self.command(step.get("command"), folder), str(step.get("command")).strip()
        pilot, self.halt = self.host.terppilot, False
        git = argv[argv.index("core.editor=true") + 1] if "core.editor=true" in argv and argv.index("core.editor=true") + 1 < len(argv) else ""
        irreversible = git in ("push", "commit", "tag", "merge", "rebase", "pull", "switch", "stash", "add", "mv", "init")
        warning = f" I can't undo git {git}." if irreversible else ""
        code = self.script(argv)
        card = f"{subprocess.list2cmdline(argv)}\nIn {folder}{self.whole(code)}"
        what = f"Run {shown[:120]} in {folder.name}{warning}"
        if not (self.host.approve(what, card) if len(card) < 5800 else self.host.approve(what, card, many=card.split("\n"))):          # a card for one thing ends after 6000 letters, a list goes on
            raise Declined("he does not want that run")
        pilot.check()
        door.same(code, lambda: self.script(argv), "the script was changed while he was asked", "it did not run")
        self.agreed.update(code)
        if "core.editor=true" not in argv:
            self.wrote.clear()
        own = self.scratch()
        before = {at: ownwork.files(at, () if at == own else playtest.SKIP) for at in ((own, folder) if any(own in p.parents for p in code) else ())}         # only a script of its own makes things nobody asked for
        began = time.time()
        runner = playtest.lent("build", "runner")
        work = runner.Work(argv, str(folder), "run", LIMIT, lambda _: None)
        work.known.set()
        try:
            while not work.over.wait(.08):
                pilot.check()
                if self.halt:
                    break
        finally:
            if not work.over.is_set():
                work.stop(3)
            if irreversible:
                sure = work.how == "ended" and work.code == 0
                said = ("I pushed" if git == "push" else f"I ran git {git}") if sure else f"Git {git} may have changed something"
                undo.note(self.host, "other", f"{said} in {folder.name}. I can't take that back.", place=str(folder))
            self.left(own, before, {at: ownwork.files(at, () if at == own else playtest.SKIP) for at in before}, began)
        if work.how != "ended":
            raise Trouble(f"{shown[:80]} was {'still running after ' + str(LIMIT) + ' seconds, so I ended it' if work.how == 'late' else 'stopped'}. It said: {privacy.scrub(playtest.bare(work.text()))[-1500:]}")
        out = privacy.scrub(playtest.bare(work.text())).strip()
        self.seen.clear()                       # it may have written into any of them
        self.printed = (step.get("command"), "" if work.code or FAULT.search(out) else out)
        good, kind = work.code == 0, settled.command_kind(shown, "")          # tests, a build: nothing is committed or pushed while the last run of it was red
        sore = good and FAULT.search(out)
        return Outcome("unsure" if sore else "done" if good else "failed", f"{shown[:80]} {'ended, but it speaks of an error' if sore else 'worked' if good else 'did not work'}.", self.PROOF["run"] if good and not sore else "", run=(kind, "good" if good else "failed", 0) if kind else None,
                       brain=f"{shown[:200]} ended with {work.code}{' (it did NOT work)' if not good else ', but it speaks of an error: read it' if sore else ' (it worked)'}. " + (f"It said:\n{out[-5700:]}" if out else "It said nothing."))
