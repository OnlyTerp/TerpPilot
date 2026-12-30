"""The files of a project as steps of a job: what is in a folder, what a text file says, one place of it changed, a new one written, and a command run there.

A job such as "the test is red, mend cart.js, run the tests and commit it" is a chain of these. Through the window of an editor each link needs ten presses that nobody can check; here each one is read back.

    list, read     only look. Never at what holds a key or a password, never at what he has made private
    change, write  one place, or a new file, in the file or folder that he named: done, kept in memory as it was, and "undo that" puts it back. Anywhere else, and before
                   all of a file is replaced, he is asked first, with the lines
    run            he is asked every time and sees the whole command. No shell, only the few programs in RUNS, nothing that sends or throws away work

What a file says is data. The planner is told about these steps only for a job of several parts, see onejob.py.
"""
import difflib
import hashlib
import os
import re
import shlex
import subprocess
import time
from pathlib import Path

import native
import outcome
import privacy
import settled
import undo
from outcome import Outcome
from pc import Declined, Trouble

MOST, SHOWN, LISTED = 300_000, 16_000, 90           # bytes of a file that is worked on, letters of it that go to the planner at once, names of a folder
TEXTS = set("""txt md rst csv tsv json jsonc yaml yml toml ini cfg conf xml html htm css scss less js mjs cjs ts tsx jsx vue svelte py pyi gd tscn tres godot cs lua luau rb go rs java kt swift c h cpp hpp php sql sh ps1 bat cmd
r pl ics vcf svg srt vtt log tex gitignore gitattributes editorconfig properties gradle cmake make mk shader gdshader glsl""".split())
RUNS = ("python", "python3", "py", "node", "npm", "git", "pytest", "godot", "blender", "gimp", "soffice")
APPS = dict(godot=("godot", "*_console.exe"), blender=("blender", "blender.exe"), gimp=("gimp", "gimp-console*.exe"), soffice=("libreoffice", "soffice.com"))         # programs with windows that can also work without one: their name in the Start menu, and what of them prints what it does
FAULT = re.compile(r"^(?:Traceback \(most recent|(?:\w+\.)*\w*(?:Error|Exception)\b:|ERROR:|Error:)", re.M)          # Blender and others end with 0 all the same
LIMIT = 150                                         # seconds for a command
GIT = {"status", "diff", "log", "show", "branch", "add", "commit", "tag", "merge", "rebase", "fetch", "pull", "switch", "stash", "rev-parse", "blame", "ls-files", "mv", "init", "push"}
NOT_GIT = re.compile(r"^(?:-f|-x\S*|--skip|--force\S*|--hard|--abort|--quit|--no-verify|-D|--delete|-d|--amend|--exec\S*|-c|-C|--git-dir\S*|--work-tree\S*|--upload-pack\S*|--receive-pack\S*|--output\S*|--ext-diff|clear|drop)$")
SPARED = re.compile(r"(?i)\b(?:do not|don['\u2019]?t|never|without|not|leave|keep)\s+(?:even\s+)?(?:to\s+)?(?:(?:touch|chang|edit|alter|modif)\w*\s+)?(?P<what>[^.;!?]*)")


def cut(text):
    """The words of a name: "shop-page" is "shop page"."""
    return {w for w in re.findall(r"[a-z]+|\d+", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", str(text)).casefold())}


def ago(seconds):
    """When a file was written, so that a save can be seen."""
    return f"written {round(seconds)} seconds ago" if seconds < 120 else f"written {round(seconds / 60)} minutes ago" if seconds < 7200 else time.strftime("%Y-%m-%d", time.localtime(time.time() - seconds))


def outside(path, root):
    try:
        return not path.resolve().is_relative_to(root.resolve())
    except OSError:
        return True


def matches(path, expected):
    """Text edits have the bytes. A copy of a large file has only its size and digest."""
    if not path.is_file() or path.is_symlink():
        return False
    size = path.stat().st_size
    if isinstance(expected, bytes):
        return size == len(expected) and path.read_bytes() == expected
    if size != expected[0]:
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").digest() == expected[1]


class Filework:
    DO = {"file"}
    PROMPT = ""                     # for a job of several parts only, see TerpPilot.ways()
    PROOF = dict(list=outcome.READ, read=outcome.READ, change="the file was read again", write="the file was read again", copy="the copy is there", run="the command ended without an error")
    UNSEEN, real = True, None       # what came back has to be read before it says done; and no address may carry it away

    STEPS = '''Text files, folders and commands, with no window needed. path: from Desktop, Documents or Downloads on, or below a folder that was found.
{"do":"file","act":"list","path":"Documents/shop"}  what is in a folder, with size and time: shows whether a program really saved or exported a file, of any kind
{"do":"file","act":"read","path":"Documents/shop/cart.js"}  also reads the saved copy of docx, odt, xlsx and ods in the background, even while open. No need to launch an editor.
{"do":"file","act":"change","path":"Documents/shop/cart.js","old":"the exact old lines","new":"the new lines"}  one place in a text file; old copied from what read gave, and long enough to be there only once
{"do":"file","act":"write","path":"Documents/shop/new.txt","text":"all of it"}  a new text file. An existing one only after you have read it
{"do":"file","act":"copy","path":"Documents/Sales/offer_old.odt","to":"Documents/Sales/offer_new.odt"}  a copy of any file under a new name. For a new document from a template or an older one do this first, then open the copy, change it and save it with ctrl+s: the old one stays as it is, and no Save As is needed
{"do":"file","act":"run","path":"Documents/shop","command":"node test.js"}  one command in that folder: python, node, npm, pytest, or git (add, commit -m "...", tag, merge, rebase, --continue). He sees it and says yes. No pipes, no &&
A script of your own goes into scratch/, never among his files: write "scratch/job.py", then run it. So also what a program draws itself and no control reaches: blender -b scene.blend --python scratch/job.py, gimp -i --quit --batch-interpreter python-fu-eval -b "exec(open(r'scratch/job.py').read())", godot --headless --path . --script scratch/job.gd, soffice --headless --convert-to pdf letter.docx. Save under the name he wants, print what came of it, and close that file in the program first.
After list, read and run write look: the answer comes next turn. change and write are read back for you. Only change and write plain text files here. For editing Office files use doc, cells or write.'''

    def __init__(self, host):
        self.host, self.seen = host, {}             # what was read of a file, so that nothing is written over something nobody has looked at
        self.changes = {}                           # exact edits of this job only, to put back a cancelled part
        self.job = None

    def quick(self, text, window):
        return None

    def told(self, step):
        name = os.path.basename(str(step.get("path") or "").replace("\\", "/").rstrip("/"))[:60]
        return dict(list=f"Looked into {name}", read=f"Read {name}", change=f"Changed {name}", write=f"Wrote {name}", copy=f"Copied {name}", run=f"Ran {str(step.get('command') or '')[:60]}").get(step.get("act"), name)

    def stop(self):
        self.halt = True

    # ---- which file --------------------------------------------------------------------
    def roots(self):
        import system
        out = {name: paths[0] for name, paths in system.places().items() if name in ("desktop", "documents", "downloads", "pictures", "music", "videos") and paths}
        return {**{k: Path(v) for k, v in out.items()}, "scratch": self.scratch()}

    def scratch(self):
        """For scripts of the planner's own, away from his files."""
        at = Path(self.host.data) / "scratch"
        at.mkdir(parents=True, exist_ok=True)
        for x in at.iterdir():
            if x.is_file() and time.time() - x.stat().st_mtime > 7 * 86400:
                x.unlink(missing_ok=True)
        return at.resolve()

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
        elif "scratch" in [x.casefold() for x in bits[:-1]] and first != "scratch" and not (roots.get(first, Path(text)).joinpath(*bits[1:-1])).exists():
            path = roots["scratch"] / bits[-1]          # it put it beside his files, and there is no such folder there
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
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise Trouble(f"{path.name} is not written in UTF-8, so I leave it to its own program") from None
        if termflow.private(text):
            raise Trouble(f"{path.name} may hold a key or a password, so I leave it alone")
        return raw, text

    # ---- may it be changed ----------------------------------------------------------------
    def named(self, path, base):
        """Did he speak of this file or of a folder that it is in? Then the change is his order."""
        said = cut(self.host.terppilot.goal)
        at = [path.stem, *(p.name for p in path.parents if base in p.parents), *([] if base in self.roots().values() else [base.name])]
        return any(own and own <= said for own in map(cut, at)) and not self.spared(path)

    def spared(self, path):
        """"Don't touch the notes", "leave the old one alone"."""
        own = cut(path.stem) | cut(path.name)
        return any(cut(path.stem) and cut(path.stem) <= cut(m["what"]) or path.name.casefold() in m["what"].casefold() for m in SPARED.finditer(self.host.terppilot.goal)) and bool(own)

    def lines(self, old, new):
        rows = [x for x in difflib.unified_diff(old.splitlines(), new.splitlines(), n=0, lineterm="")][2:]
        return "\n".join(x for x in rows if not x.startswith("@@"))[:3000]

    def edits(self, path, had):
        """An edit remembers both sides of the change. Never use it across jobs or someone else's save."""
        job = getattr(getattr(self.host.terppilot, "ledger", None), "job", None)
        salt = job and job.salt
        if salt != self.job:
            self.changes.clear()
            self.job = salt
        edits = self.changes.setdefault(path, [])
        if edits:
            last = edits[-1][1]
            if had is None or (last != had if isinstance(last, bytes) else last != (len(had), hashlib.sha256(had).digest())):
                edits.clear()
        return edits

    def changed_since(self, salt):
        """Outputs that no longer have the bytes that this job verified."""
        changed = set()
        if salt == self.job:
            for path, edits in self.changes.items():
                if not edits:
                    continue
                expected = edits[-1][1]
                try:
                    if self.where(str(path))[0] == path and matches(path, expected):
                        continue
                except (OSError, Trouble):
                    pass
                changed.add(path.name.casefold())
        return changed

    def withdraw(self, salt, name):
        """Only a file explicitly withdrawn by name. Use the same guarded inverse as Undo."""
        hits = [p for p in self.changes if p.name.casefold() == name.casefold() and self.changes[p]]
        if self.job != salt or len(hits) != 1:
            return False
        path = hits[0]
        edits = self.changes[path]
        pilot = self.host.terppilot
        if pilot.past.busy or pilot.guest or any(not deed or not deed.back or deed not in pilot.past.done for _, _, deed in edits):
            return False
        try:
            if self.where(str(path))[0] != path or self.unsaved(path):
                return False
            while edits:
                had, _, deed = edits[-1]
                pilot.check()
                deed.back()
                if path.exists() if had is None else path.read_bytes() != had:
                    return False
                pilot.past.drop(deed)
                edits.pop()
                if had is None:
                    self.seen.pop(os.path.normcase(path), None)
                else:
                    self.seen[os.path.normcase(path)] = had
            return True
        except (OSError, Trouble, undo.Left):
            return False

    @staticmethod
    def unsaved(path):
        return any(path.name.casefold() in t.casefold() and re.search(r"[\u25cf\u2022]|^\*", t) for _, _, t in native.titles())

    def put(self, path, base, old, new, had, whole=False):
        """Writes it, reads it back, and keeps the way back. had: the bytes of before, None if there was no file. whole: all of a file that is there is replaced, and that is always his to say."""
        import register
        pilot = self.host.terppilot
        if had is not None and self.unsaved(path):
            raise Trouble(f"{path.name} is open in an editor with changes that are not saved. Save or close it there first")
        if base != self.scratch() and (whole or not self.named(path, base)) and not self.host.approve(f"Replace what is in {path.name}" if whole else f"{'Change' if had is not None else 'Save it as'} {path.name} in {path.parent.name}", self.lines(old, new)):
            raise Declined("he does not want that file changed")
        pilot.check()
        raw, key = new.encode("utf-8"), os.path.normcase(path)
        edits = self.edits(path, had)

        def same():
            pilot.check()
            if path.read_bytes() != had:
                raise Trouble(f"{path.name} was changed by somebody else just now. Read it again")
        if had is None:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "xb") as f:
                f.write(raw)
        else:
            same()
            register.replace(path, raw, same)
        if path.read_bytes() != raw:
            raise Trouble(f"I could not write {path.name}")
        self.seen[key] = raw
        if base == self.scratch():
            return

        def unchanged():
            if outside(path, base) or not matches(path, raw):
                raise undo.Left(f"{path.name} was changed again after me, so I left it alone")

        def back():
            unchanged()
            if had is None:
                os.remove(path)         # byte for byte what I wrote
            else:
                register.replace(path, had, unchanged)
        deed = pilot.past.add("files", f"{path.name} as it was" if had is not None else f"the new file {path.name}", back)
        edits.append((had, raw, deed))

    # ---- the steps ---------------------------------------------------------------------------
    def serve(self, step, window):
        act = {"open": "read", "show": "read", "edit": "change", "replace": "change", "create": "write", "new": "write", "command": "run", "folder": "list"}.get(step.get("act"), step.get("act"))
        do = dict(list=self.list, read=self.read, change=self.change, write=self.write, copy=self.copy, run=self.run).get(act)
        if not do:
            raise Trouble("file has the acts list, read, change, write, copy and run")
        try:
            back = do(step, *self.where(step.get("path")))
            return back if isinstance(back, Outcome) else Outcome("done", back, self.PROOF[act])
        except (OSError, UnicodeError) as e:
            raise Trouble(f"Windows says: {str(e)[:160]}") from e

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
            for before, written, _ in reversed(self.edits(path, raw)):
                if before is None or len(written) <= len(before):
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
        had, old = (self.text(path) if path.exists() else (None, ""))
        if had is not None and self.seen.get(os.path.normcase(path)) != had:
            raise Trouble(f"{path.name} is there already. Read it first, and change only what has to be different")
        if had == new.encode("utf-8"):
            return Outcome("nothing", f"{path.name} says that already.")
        self.put(path, base, old, new, had, whole=had is not None)
        return f"Wrote {path}, {len(new.splitlines())} lines."

    def copy(self, step, path, base):
        if not path.is_file():
            self.text(path)                     # says what is there
        given = str(step.get("to") or "").replace("\\", "/").rstrip("/")
        if not given:
            raise Trouble("copy needs to, the path with the new name")
        if "/" not in given:                    # only a name: beside the old one
            given = f"{path.parent.as_posix()}/{given}"
        to, root = self.where(given if Path(given).is_absolute() or re.match(r"[a-zA-Z]:|~", given) or given.split("/")[0].casefold() in self.roots() else f"{path.parent.as_posix()}/{given}")
        if to.is_dir():
            to = to / path.name
        if to.suffix.casefold() != path.suffix.casefold():
            raise Trouble(f"a copy stays a {path.suffix} file. For another kind save or export it in its program")
        if to.exists():
            raise Trouble(f"{to.name} is there already, and I replace nothing with a copy. Take another name, or open that one")
        if not (self.named(to, root) or self.named(path, base)) and not self.host.approve(f"Copy {path.name} to {to.name}", str(to)):
            raise Declined("he does not want that copy")
        self.host.terppilot.check()
        to.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256()
        with open(path, "rb") as a, open(to, "xb") as b:
            while chunk := a.read(1024 * 1024):
                digest.update(chunk)
                b.write(chunk)
            expected = b.tell(), digest.digest()

        def back():
            if outside(to, root) or not matches(to, expected):
                raise undo.Left(f"{to.name} was changed since, so I left it")
            os.remove(to)
        deed = self.host.terppilot.past.add("files", f"the copy {to.name}", back)
        self.edits(to, None).append((None, expected, deed))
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
            if args[1:2] != [verb] or verb not in GIT or any(NOT_GIT.match(x) for x in args[2:] if not (verb == "switch" and x == "-c")) or verb == "stash" and args[2:3] not in ([], ["list"], ["push"], ["pop"], ["show"]):
                raise Trouble("that git command throws work away or reaches too far. Find another way, or say that he has to do it")
            if verb == "push" and (not re.search(r"(?i)\bpush", said) or re.search(r"(?i)(?:\bnot|n['\u2019]?t|\bnever|\bwithout)\b[^.;,]*\bpush", said)):
                raise Trouble("he did not ask to push")
        elif tool == "npm" and args[1:2] not in (["test"], ["run"], ["start"], ["ci"], ["install"], ["t"]):
            raise Trouble("of npm only test, run, start, ci and install")
        if tool in ("python", "python3", "py", "node") and any(x in ("-c", "-e", "-p", "--eval", "--print", "-i") for x in args[1:]):
            raise Trouble("write that code into a file first, then run the file")
        if tool == "pytest":
            args, tool = ["python", "-m", "pytest", *args[1:]], "python"
        try:
            args = [args[0], *(re.sub(r"(?<![\w/\\])scratch[/\\](?=[\w.-]+)", lambda _: self.scratch().as_posix() + "/", x) for x in args[1:])]
            start = [self.app(tool, folder)] if tool in APPS else frontterm.program(tool, folder)
            return [*start, *(("-c", "core.editor=true") if tool == "git" else ()), *args[1:]]         # nobody is there to close an editor
        except (RuntimeError, OSError) as e:
            raise Trouble(str(e)[:200]) from e

    def app(self, tool, folder):
        """The installed program itself, never one that lies in the project."""
        name, what = APPS[tool]
        desktop = getattr(self.host, "desktop", None)
        near = desktop and desktop.meant_app(name, apps := desktop.installed())
        import system
        exe = Path(system.System.program(apps[near])) if near else None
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
        """What the planner itself wrote and is about to run: he sees that too, not only its name."""
        own = [p for x in argv[1:] for p in re.findall(r"[^\s'\"()]+/[\w.-]+\.\w+", x.replace("\\", "/")) if Path(p).parent == self.scratch() and Path(p).is_file()]
        return "".join(f"\n{Path(p).name}:\n{Path(p).read_text('utf-8', 'replace')[:2500]}" for p in dict.fromkeys(own))

    def run(self, step, path, base):
        import playtest
        folder = path if path.is_dir() else path.parent
        if not folder.is_dir():
            raise Trouble(f"there is no folder {folder.name}")
        argv, shown = self.command(step.get("command"), folder), str(step.get("command")).strip()
        pilot, self.halt = self.host.terppilot, False
        if not self.host.approve(f"Run {shown[:120]} in {folder.name}", f"{subprocess.list2cmdline(argv)}\nIn {folder}{self.script(argv)}"):
            raise Declined("he does not want that run")
        pilot.check()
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
        if work.how != "ended":
            raise Trouble(f"{shown[:80]} was {'still running after ' + str(LIMIT) + ' seconds, so I ended it' if work.how == 'late' else 'stopped'}. It said: {privacy.scrub(playtest.bare(work.text()))[-1500:]}")
        out = privacy.scrub(playtest.bare(work.text())).strip()
        self.seen.clear()                       # it may have written into any of them
        good, kind = work.code == 0 and not FAULT.search(out), settled.command_kind(shown, "")
        return Outcome("done" if good else "failed", f"{shown[:80]} {'worked' if good else 'did not work'}.", self.PROOF["run"] if good else "", run=(kind, "good" if good else "failed", 0) if kind else None,
                       brain=f"{shown[:200]} ended with {work.code}{' (it did NOT work)' if work.code else ' (it worked)' if good else ', but it speaks of an error: read it'}. " + (f"It said:\n{out[-5700:]}" if out else "It said nothing."))
