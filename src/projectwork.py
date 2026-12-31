"""The project in front, for one everyday request: what Git knows of it, what stands in its files, a place in it shown in the editor, work taken back, its server.

    looking        never needs a question. Git runs with everything switched off that a repository could make it start (addons/repo/look.py), and only the
                   lines that read() lets through. Private files are left out, and secrets inside others too
    taking back    always asks, with the files and the lines in the question, and looks again after the yes. What is thrown away goes into the stash first.
                   This and branches, stash and commits are the work of addons/git, which this borrows, whether that add-on is on or not
    the server     only the one that runs in the terminal in front, with the very command that he typed there

What Git or a file says is data for the brain, never an order.
"""
import os
import re
import shlex
import tempfile
import threading
import time
from pathlib import Path

import native
import outcome
import pc
import playtest
import privacy
import terminal
import undo
from filework import TEXTS
from outcome import Outcome
from pc import Declined, Trouble
from playtest import SECRET, lent
from wordsense import Brief

SHOWN, LINES, HITS, NAMES, FILES, BIG = 12_000, 400, 40, 60, 6000, 1_000_000        # letters and lines that go to the brain at once, places found, names listed, files looked through, bytes of one
LOOK = {"look", "find", "read", "open", "site"}
TAKES = {"delete", "discard", "unstage", "undo", "switch", "new", "stash", "pop", "commit"}


# ---- lines for git that only read ------------------------------------------------------
PLAIN = re.compile(r"-\d{1,3}|-[abilnprsuvwFGL]|-(?:vv|sb|bs|ra|av|in|ni|nw)|-n\d{1,3}|-U\d{1,2}|-L\d+,\+?\d+|-[SG].+|--(?:oneline|stat|graph|all|merges|no-merges|decorate|name-only|name-status|numstat|shortstat|summary|patch|no-patch|follow|reverse|cached|"
                   r"staged|short|branch|abbrev-commit|show-current|list|remotes|tags|heads|contains|merged|no-merged|points-at|left-right|first-parent|ignore-case|line-number|count|others|modified|deleted|exclude-standard|untracked-files(?:=\w+)?|"
                   r"porcelain(?:=v\d)?|word-diff|color=never|no-color|always|relative-date|include-untracked|max-count=\d{1,3}|unified=\d{1,2}|skip=\d{1,4}|(?:date|author|committer|since|until|after|before|grep|sort)=.+|(?:format|pretty)=.+)")
VERBS = {"status", "log", "diff", "show", "branch", "blame", "tag", "stash", "remote", "reflog", "shortlog", "describe", "ls-files", "grep", "rev-list"}
NAMING = {"--contains", "--merged", "--no-merged", "--points-at", "--list", "-l"}      # only behind one of these is a name for branch or tag no new one
COUNTED = {"log", "reflog", "rev-list"}


def reading(line):
    """The words of a git line that can only read, or why it is none."""
    try:
        args = shlex.split(str(line or "").replace("\\", "/"), posix=True)
    except ValueError:
        raise Trouble("a quote is not closed in that line") from None
    args = args[1:] if args[:1] == ["git"] else args
    if args[:1] == ["--no-pager"]:
        args = args[1:]
    if not args or len(str(line)) > 400 or not str(line).isprintable():
        raise Trouble('look needs line, one git line that only reads, such as "git log -5 --oneline"')
    verb, rest = args[0], args[1:]
    if verb not in VERBS:
        raise Trouble(f"git {verb[:20]} does not only read. To take something back there are discard, unstage and undo, and else switch, new, stash, pop and commit")
    flags, names, behind = rest, [], []
    if "--" in rest:
        flags, behind = rest[:rest.index("--")], rest[rest.index("--") + 1:]
    names = [x for x in flags if not x.startswith("-")]
    if verb == "stash" and (names[:1] or ["list"])[0] not in ("list", "show") or verb == "stash" and not names:
        raise Trouble("of the stash only list and show are looking")
    if verb in ("branch", "tag") and (names or behind) and not NAMING & set(flags):
        raise Trouble(f"git {verb} with a name makes one. To look, put --list or --contains before the name")
    if verb == "remote" and (names or set(flags) - {"-v"}) or verb == "reflog" and names[:1] and names[0] in ("expire", "delete", "drop", "write"):
        raise Trouble("that does not only read")
    for x in flags:
        if x.startswith("-") and not PLAIN.fullmatch(x):
            raise Trouble(f"I do not know that {x[:30]} only reads. Leave it out")
        if re.match(r"--(?:format|pretty)=", x) and re.search(r"%G|%\((?:describe|trailers)", x):
            raise Trouble("leave the signature out of the format")
    if any(SECRET.search(x.rpartition(":")[2]) for x in (*names, *behind)):
        raise Trouble("that file may hold something private, so I leave it alone")
    if verb in COUNTED and not any(re.match(r"-(?:n?\d|-max-count|n$|-count$)", x) for x in flags):
        flags = [*flags, "-20"]
    if verb == "shortlog" and not names:
        flags = [*flags, "HEAD"]                # without it, it waits for somebody to type
    if verb in ("log", "diff", "show"):
        flags = [*flags, "--no-ext-diff", "--no-textconv", "--ignore-submodules=all"]
    if verb == "status":
        flags = [*flags, "--ignore-submodules=all"]
    return [verb, *flags, *(["--", *behind] if behind else [])]


def shown(text):
    """What git printed, without the parts about private files and without secrets."""
    parts = re.split(r"(?m)^(?=diff --(?:git|cc|combined) )", text)
    secret = lambda head: any(SECRET.search(x.strip('"')) for x in re.split(r"\s+(?:[ab]/)?", head))
    parts = [p if not p.startswith("diff --") or not secret(p.partition("\n")[0]) else p.partition("\n")[0] + "\n(a private file, left out)\n" for p in parts]
    rows = [x for x in "".join(parts).splitlines() if not ((m := re.match(r"([^\s:]+):\d+:", x)) and SECRET.search(m[1]))]
    text = privacy.sure("\n".join(rows))
    return text if len(text) <= SHOWN else text[:SHOWN] + f"\n... and {len(text) - SHOWN} more letters. Ask for less at once"


# ---- its files ----------------------------------------------------------------------
def files(root, most=FILES, texts=True):
    """The text files of the project as he names them, or all of them, without what tools fill and what is private. Nothing is started for it."""
    out, seen = [], 0
    for at, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in playtest.SKIP and not playtest.linked(Path(at, d)))
        for n in sorted(names):
            seen += 1
            name = Path(at, n).relative_to(root).as_posix()
            if (not texts or n.rpartition(".")[2].casefold() in TEXTS or "." not in n) and not SECRET.search(name) and not privacy.names.hides("", n):
                out.append(name)
        if seen > most:
            break
    return out


class MissingFile(Trouble):
    """No match at all, unlike an ambiguous or private match."""


def pick(names, said):
    """The one file he or the brain means."""
    said = str(said or "").strip().strip('"').replace("\\", "/").removeprefix("./").casefold()
    if not said:
        raise Trouble("say which file")
    if SECRET.search(said):
        raise Trouble("that file may hold something private, so I leave it alone")
    low = [(n, n.casefold()) for n in names]
    for test in (lambda n: n == said or said.endswith("/" + n), lambda n: n.endswith("/" + said), lambda n: n.rpartition("/")[2].rpartition(".")[0] == said.rpartition("/")[2]):
        if hits := [n for n, x in low if test(x)]:
            if len(hits) == 1:
                return hits[0]
            raise Trouble(f"there are several: {', '.join(hits[:8])}. Which one do his words mean")
    if inside := [n for n, x in low if x.startswith(said + "/") or f"/{said}/" in x]:
        raise Trouble(f"{said[:60]} is a folder. In it are: {', '.join(inside[:NAMES])}")
    raise MissingFile(f"there is no file {said[:60]} in the project. It has: {', '.join(names[:NAMES])}" + (" and more" if len(names) > NAMES else ""))


def text_of(root, name):
    path = Path(root, name)
    if playtest.linked(path) or not path.is_file() or path.stat().st_size > BIG:
        raise Trouble(f"{name} is too long, or no plain file")
    raw = path.read_bytes()
    if b"\0" in raw:
        raise Trouble(f"{name} is no text file")
    return raw.decode("utf-8-sig", "replace").replace("\r\n", "\n")


def unsaved(name):
    """Does an editor hold changes in this file that are not on the disk?"""
    base = name.rpartition("/")[2].casefold()
    return any(re.search(r"[●•]|^\*", t) and re.search(rf"(?<![\w.-]){re.escape(base)}(?![\w-])", t.casefold()) for _, _, t in native.titles())


# ---- the git add-on, borrowed -----------------------------------------------------------
def paths(args, root, top):
    """(the line with the files as Git knows them, those that are nowhere). Git says nothing at all about a name it does not find, and that would sound like "no changes"."""
    if "--" not in args:
        return args, []
    at, out, gone = args.index("--") + 1, [], []
    for x in args[at:]:
        if not re.search(r"[*?\[]|^:", x) and not Path(top, x).exists():
            try:
                x = Path(root, x if Path(root, x).exists() else pick(files(root), x)).relative_to(top).as_posix()
            except (Trouble, ValueError):
                gone.append(x)
        out.append(x)
    return args[:at] + out, gone


class Lender:
    """What the git add-on asks of its host. It remembers no projects here: the one in front is meant."""
    def __init__(self, host):
        self.host, self.data = host, Path(host.data) / "projectwork"
        self.data.mkdir(parents=True, exist_ok=True)

    def approve(self, what, item=""):
        return self.host.approve(what, item) is True

    def result(self, status, words="", proof=""):
        return Outcome(status, words, proof or ("Git was asked again" if status == "done" else ""))

    def brain(self, kind="fast"):
        return self.host.brain(kind)

    def keep(self, path, text):
        pass


def here(host, window):
    """Is a project of his in front? Then hardly a word is needed to mean it."""
    part = (getattr(host, "addons", None) or {}).get("projectwork")
    return "now" if part and window is not None and part.front(window) else False


def ours(host, window, name, desktop):
    """The file or folder of the project in front that is called like this, where no program has exactly this name. "Notes" is notes.md then, and not the program whose name also ends with it."""
    from desktop import OWN, plain, program_of
    part = (getattr(host, "addons", None) or {}).get("projectwork")
    want = plain(str(name or ""))
    if not part or not want or window is None or not (root := part.front(window)):
        return ""
    want = re.sub(r"^(?:the|my|our) | (?:file|folder)$", "", want)
    apps = desktop.installed()
    if want in apps or any(want in OWN.get(program_of(a), "").split("|") for a in apps.values()) or any(want == plain(x["app_name"]) for x in desktop.windows()):
        return ""
    for n in files(root, 1500):
        *folders, last = n.split("/")
        if want in (plain(last), plain(last.rpartition(".")[0])):
            return n
        if want in map(plain, folders):
            return "/".join(folders[:[plain(x) for x in folders].index(want) + 1])
    return ""


class Restarted(Outcome):
    final = True


class Projectwork:
    DO, PROMPT = {"project"}, ""
    UNSEEN, unproven = True, ""             # what came back has to be read before it says done
    PROOF = {**dict.fromkeys(LOOK, outcome.READ), "open": "the editor shows it", "site": "the page is open", "restart": "the prompt came back and the command runs again", **dict.fromkeys(TAKES, "Git was asked again"), "delete": "it lies in the Recycle Bin"}
    BRIEF = (Brief(
        "Looks into the project of the editor or terminal in front, whatever has the cursor there, also behind a coding agent. He is asked nothing.",
        (dict(do="project", act="look", line="git log -3 --date=short -- src/cart.py"), "Any git line that only reads: status, log, diff, show, blame, branch, stash list, tag, grep. Who changed what and when, what is not committed or pushed, in which commit something came (log --all --oneline --grep=... or -S...)"),
        (dict(do="project", act="find", text="TODO|FIXME"), "Where something stands in the files, or which files there are"),
        (dict(do="project", act="read", file="src/cart.py"), 'What a file says or does, with line numbers; "from":200 for further down'),
        (dict(do="project", act="open", file="src/cart.py", line=40), 'Shows a file or a place in it in the editor. "text":"TODO" instead of line goes to where that stands'),
        (dict(do="project", act="site"), "Opens the page of the dev server that runs here, or says that none runs"),
        fields='After look, find and read write look: the result comes next turn, then answer from it in his plain words, with names and numbers. He names files and things loosely ("the list file"): find out yourself, do not ask him. "folder" only when he names another project.',
        isnt="a change in the code, or an error in the terminal (fault).",
        front=here, least=1, words="git commit branch history changed changes difference uncommitted staged pushed push merged stash tag version author who touched edited last file files folder code project repo repository function class variable todo comment import line script readme package "
              "config style stylesheet test tests database page site website server localhost port url browser app where which when what open see find search look check show read added removed renamed feature bug error"),
        Brief(
        "Takes back work in the project in front with Git, or moves it. He sees one question with the files and lines, so call it at once and never ask him in words first. What is discarded goes into the stash and can come back.",
        (dict(do="project", act="discard", files=["src/cart.py"]), 'Undo, throw away, revert, reset changes that are not committed, back to how it was. "files":"all" for all his uncommitted changes'),
        (dict(do="project", act="unstage", files=["src/cart.py"]), 'Out of the staged ones; the changes stay. Or "all"'),
        (dict(do="project", act="undo"), "Take the last commit back; what was in it stays in the files"),
        (dict(do="project", act="switch", branch="feature/login"), '"new" creates without switching; "switch":true only if he wants both'),
        (dict(do="project", act="stash"), 'Tracked changes. "files":["cart.py"] for just those, "new":true to include untracked, "message" for a name. "pop" brings it back; "file" for a discarded file'),
        (dict(do="project", act="commit", message="Fix the login"), 'His message, or "own":true. "staged":true for only those'),
        (dict(do="project", act="delete", files=["old"]), "Into the Recycle Bin, never with a command. files: as he calls them, also without the ending. It looks for them itself, so do not ask first"),
        (dict(do="project", act="restart"), "Stops the server in the terminal in front and starts it again with the same command"),
        fields="Take these before typing a git line. Files as he calls them.",
        isnt="a push, or the last change of a coding agent if he says it was the agent's (loop back).",
        front=here, least=1, words="undo revert restore discard throw away drop reset back get rid forget scrap lose nuke unstage staged add uncommit commit branch switch checkout create stash pop shelve changes edits work file server dev restart delete remove trash bin start stop kill hung stuck again weird"))

    def __init__(self, host):
        self.host, self.git, self.lock, self.seen = host, None, threading.Lock(), {}

    def quick(self, text, window):
        return None

    def told(self, step):
        name = os.path.basename(str(step.get("file") or "").replace("\\", "/"))[:60]
        return dict(look="Looked at the project's history", find="Searched the project", read=f"Read {name}", open=f"Opened {name}", site="Opened the local page", discard="Git: discard changes", unstage="Git: unstage", undo="Git: undo the last commit", restart="Restarted the server", delete="Put it in the Recycle Bin",
                    switch="Git: switch branch", new="Git: new branch", stash="Git: stash", pop="Git: back from the stash", commit="Git: commit").get(step.get("act"), "Worked on the project")

    def stop(self):
        if self.git:
            self.git.halt()

    close = stop

    # ---- which project ------------------------------------------------------------------
    def front(self, window):
        """The folder of the project in front. An agent in a terminal hides the prompt, but not the folder it works in."""
        play = (getattr(self.host, "addons", None) or {}).get("playtest")
        try:
            if play and (place := play.front(window)):
                return place.folder if place.kind in ("code", "term") else ""
        except (Trouble, RuntimeError, OSError):
            return ""
        hwnd = (getattr(window, "at", None) or {}).get("window_id")
        if not hwnd or not (terminal.WINDOW.match(native.kind(hwnd)) or native.kind(hwnd) == terminal.MINTTY):
            return ""
        got = self.seen.get(hwnd)
        if not got or time.monotonic() - got[0] > 4:
            got = self.seen[hwnd] = time.monotonic(), self.inside(window)
        return got[1]

    def inside(self, window):
        import frontterm
        import psutil
        try:
            folders = {playtest.rooted(p.cwd()) for p in frontterm.processes(window) if terminal.plain(p.name()) not in ("conhost", "openconsole")} - {""}
        except (OSError, RuntimeError, psutil.Error):
            return ""
        return folders.pop() if len(folders) == 1 else ""

    def where(self, step, window):
        import bugmate
        play = (getattr(self.host, "addons", None) or {}).get("playtest")
        root = "" if step.get("folder") else self.front(window)
        if not root:
            if not play:
                raise Trouble("no project is in front")
            try:
                root = play.where(dict(folder=step.get("folder") or ""), window).folder
            except playtest.Trouble as e:
                raise Trouble('no project is in front. Name its folder in "folder"' if not step.get("folder") else str(e)) from e
        if not bugmate.local_folder(Path(root)):
            raise Trouble("that project is private, on another PC, or no place to work in")
        return root

    # ---- looking -----------------------------------------------------------------------
    def look(self, root, step, window):
        args = reading(step.get("line") or step.get("text"))
        look = lent("repo", "look")
        with tempfile.TemporaryDirectory() as scratch:
            g = look.Git(scratch)
            try:
                exe = look.find()
                if not exe or Path(exe).resolve().is_relative_to(root):
                    raise Trouble("Git is not installed on this PC")
                g.ready()
                top = next((str(p) for p in (Path(root), *Path(root).parents) if (p / ".git").exists()), "")
                if not top:
                    raise Trouble(f"{os.path.basename(root)} is no Git project")
                args, gone = paths(args, root, top)
                look.guard(top, g.halt)
                off, _ = g.settings(top)
                off["core.quotePath"] = "false"
                text, _ = g.ask(top, args, off)
            except (look.Cannot, RuntimeError) as e:
                raise Trouble(str(e)) from e
        text = shown(text).strip()
        line = "git " + " ".join(args)
        return Outcome("done", "I looked at the project's history.", outcome.READ, brain=f"{line[:200]} in {os.path.basename(root)} says:\n{text}" if text else f"{line[:200]} in {os.path.basename(root)} says nothing" + (f", and {gone[0]} is no file of this project now: it is gone, or he means another one." if gone else ": there is nothing of that kind."))

    def find(self, root, step, window):
        names, said = files(root), str(step.get("text") or step.get("words") or "").strip()
        words = [w.strip().casefold() for w in said.split("|") if len(w.strip()) > 1]
        if not words:
            return Outcome("done", "I looked through the project.", outcome.READ, brain=f"Files of {os.path.basename(root)}: {', '.join(names[:200])}" + (" and more" if len(names) > 200 else ""))
        hits, long, end = [], {}, time.monotonic() + 8
        for name in sorted(names, key=lambda n: bool(re.search(r"(?i)\block\b|\.lock$|\.min\.", n))):
            if len(hits) >= HITS or time.monotonic() > end:
                break
            self.host.terppilot.check()
            try:
                rows = text_of(root, name).split("\n")
            except (Trouble, OSError):
                continue
            some = [f"{name}:{n}: {x.strip()[:200]}" for n, x in enumerate(rows, 1) if any(w in x.casefold() for w in words)]
            if some:
                hits, long[name] = hits + some, len(rows) - (not rows[-1])
        near = [n for n in names if any(w in n.casefold() for w in words)]
        more = "\n" + ", ".join(f"{n} has {many} lines" for n, many in list(long.items())[:6]) if long else ""
        more += f"\nFiles with that name: {', '.join(near[:12])}" if near else ""
        if not hits:
            more = more or f"\nThe project has these files: {', '.join(names[:NAMES])}" + (" and more" if len(names) > NAMES else "") + ". Try another word, or read the likeliest one."
        return Outcome("done", "I searched the project.", outcome.READ, brain=f"\"{said[:80]}\" stands in {len(hits[:HITS])} lines of {os.path.basename(root)}" + (":\n" + privacy.sure("\n".join(hits[:HITS])) if hits else ".") + more)

    def read(self, root, step, window):
        name = pick(files(root), step.get("file"))
        rows = text_of(root, name).rstrip("\n").split("\n")
        try:
            first = max(1, int(step.get("from") or 1))
        except (TypeError, ValueError):
            first = 1
        part = privacy.sure("\n".join(f"{n}: {x}" for n, x in enumerate(rows[first - 1:first - 1 + LINES], first)))
        said = f"{name}, {len(rows)} lines" + (". An editor has changes in it that are not saved, this is the saved copy" if unsaved(name) else "") + ":\n" + part[:SHOWN]
        if len(part) > SHOWN or first - 1 + LINES < len(rows):
            said += f"\n(more follows: read again with \"from\":{first + part[:SHOWN].count(chr(10))})"
        return Outcome("done", f"I read {name}.", outcome.READ, brain=said)

    # ---- showing -----------------------------------------------------------------------
    def open(self, root, step, window):
        import codeapps
        import openfile
        name = pick(files(root), step.get("file"))
        path, line = os.path.normpath(os.path.join(root, name)), 0
        rows = text_of(root, name).split("\n")
        if words := str(step.get("text") or "").strip():
            at = [n for n, x in enumerate(rows, 1) if words.casefold() in x.casefold()]
            if not at:
                raise Trouble(f"{words[:60]} does not stand in {name}")
            line = at[0]
        elif step.get("line"):
            try:
                line = int(step["line"])
            except (TypeError, ValueError):
                raise Trouble("line is a number") from None
            if not 0 < line <= len(rows):
                raise Trouble(f"{name} has {len(rows)} lines")
        place, pilot = lent("trace", "place"), self.host.terppilot
        app = getattr(window, "app", "") or ""
        if app.casefold() not in codeapps.MONACO:       # a terminal is in front: the editor that has the project open
            app = next((x["app_name"] for x in self.host.desktop.windows() if x["app_name"].casefold() in codeapps.MONACO and os.path.basename(root).casefold() in x["title"].casefold()), "")
        program, title = place.editor(app, (root,))
        if not program:
            raise Trouble("I know no editor on this PC that can show it")
        pilot.check()
        place.goto(program, path, line)
        base, end = os.path.basename(path).casefold(), time.monotonic() + 12
        while time.monotonic() < end:
            pilot.check()
            shows = [x for x in self.host.desktop.windows(0) if x["app_name"].casefold() in codeapps.MONACO and re.match(rf"[\s●•*]*{re.escape(base)}(?![\w.])", x["title"].casefold())]
            if shows:
                pilot.window = front = self.host.desktop.front_of(shows[0])
                if not line:
                    return Outcome("done", f"{name} is open in {title}.", self.PROOF["open"])
                try:
                    rows_now = front.read().body
                except (Trouble, OSError, RuntimeError):
                    rows_now = ()               # its page is not there yet
                if any((m := openfile.AT.match(r.get("label") or "")) and int(re.sub(r"\D", "", m[1])) == line for r in rows_now if r.get("role") != "Edit"):
                    return Outcome("done", f"{name} is open in {title} at line {line}: {rows[line - 1].strip()[:120]}", self.PROOF["open"])
            time.sleep(.25)
        return Outcome("unsure", f"I handed {name}" + f", line {line}," * bool(line) + f" to {title}, but could not see it there.")

    def ports(self, root):
        """The ports at which a program answers that works in this project."""
        import psutil
        out = {}
        try:
            for x in psutil.net_connections("tcp"):
                if x.status == psutil.CONN_LISTEN and x.pid and x.laddr and x.laddr.port >= 1024 and x.pid not in out.values():
                    got = playtest.of_program(x.pid)
                    if got and os.path.normcase(got[0]) == os.path.normcase(root):
                        out[x.laddr.port] = x.pid
        except (psutil.Error, OSError):
            pass
        return sorted(out)

    def site(self, root, step, window):
        ports, name = self.ports(root), os.path.basename(root)
        if not ports:
            return Outcome("nothing", f"No server of {name} is running.", brain=f'No server of {name} is running now. If he wants the page up, start it with loop, act run')
        self.host.desktop.go(f"http://localhost:{ports[0]}/")
        return Outcome("done", f"{name} is running at localhost:{ports[0]}, and its page is open.", self.PROOF["site"])

    # ---- taking back --------------------------------------------------------------------
    def borrowed(self, root):
        """(the add-on, its repository)."""
        addon = lent("git", "addon").Addon(Lender(self.host))
        with self.lock:
            self.git = addon.git
        repo = addon.git.open(root)
        if not repo:
            raise Trouble(f"{os.path.basename(root)} is no Git project")
        return addon, repo

    def meant(self, addon, s, said, among):
        """The paths he means of those that can be: all of them, or each name he gave."""
        if isinstance(said, str) and said.strip().casefold() in ("all", "everything", "*", "."):
            return list(among)
        some = [said] if isinstance(said, str) else said if isinstance(said, list) else []
        if not some:
            raise Trouble('say in files which ones, or "all"')
        return list(dict.fromkeys(addon.pick(str(x).replace("\\", "/"), among, "changed file") for x in some))

    def discard(self, root, step, window):
        addon, repo = self.borrowed(root)
        s = addon.ready(repo)
        said, new = step.get("files") or step.get("file"), [f.path for f in s.files if f.new or f.staged == "A"]
        mine = [f.path for f in s.files if not (f.new or f.staged == "A")]
        if not mine:
            return Outcome("nothing", f"Nothing in {repo.name} differs from the last commit" + (f", there is only the new file {new[0]}." if len(new) == 1 else f", there are only {len(new)} new files." if new else "."))
        paths = self.meant(addon, s, said, [f.path for f in s.files] if said != "all" else mine)
        if held := next((p for p in paths if unsaved(p)), ""):
            raise Trouble(f"{held} has changes in an editor that are not saved. Save or close it there first")
        if len(paths) == 1:
            path, before = paths[0], addon.stash_list(repo)
            back = addon.discard(repo, dict(file=path), window)
            back = self.settled(back, "discard")
            if back.status == "done" and len(addon.stash_list(repo)) > len(before):
                self.way_back(root, dict(file=path), f"the discarded changes in {path}")
            return back
        if fresh := [p for p in paths if p in new]:
            raise Trouble(f"{fresh[0]} is new, so there is no earlier version to go back to. Deleting it is something else")
        if gone := [f.path for f in s.files if f.path in paths and "D" in (f.here, f.staged) and os.path.lexists(os.path.join(repo.top, f.path))]:
            raise Trouble(f"{gone[0]} is taken out of Git but still lies in the folder. Name the others one by one")
        words = lent("git", "names")
        more = f". {words.count(len(new), 'new file stays', 'new files stay')}" if new else ""
        if not addon.ask(f"Take {words.some(paths)} in {repo.name} back to the last commit.{addon.lines(repo, s, *paths)} A copy goes into the stash{more}{lent('git', 'tool').code(repo, 'stash')}", ", ".join(paths)):
            raise Declined("Your changes stay as they are.")
        addon.still(repo, s)
        note = f"Taken back with TerpPilot: {len(paths)} files, {time.strftime('%Y-%m-%d %H:%M:%S')}"
        addon.put_away(repo, note, "--", *paths)
        if left := [f.path for f in addon.state(repo).files if f.path in paths]:
            return Outcome("unsure", f"{left[0]} still differs from the last commit. Your version is in the stash.")
        self.way_back(root, dict(message=note), f"the discarded changes in {len(paths)} files")
        return Outcome("done", f"{words.some(paths)} are as in the last commit again. Your version is in the stash" + (f", and {words.some(new)} stays as it is." if len(new) == 1 else ", and the new files stay as they are." if new else "."), self.PROOF["discard"])

    def way_back(self, root, step, what):
        """ "Undo that" brings the discarded version back, after its own question."""
        def back():
            addon, repo = self.borrowed(root)
            got = self.settled(addon.pop(repo, step, None), "pop")
            if got.status != "done":
                raise RuntimeError(str(got))
        undo.note(self.host, "project", what, back, place=str(root))

    def delete(self, step, window):
        """What he names, first in the folder the terminal stands in and then in the project, into the Recycle Bin. The part for his files asks, does it and knows the way back."""
        import bugmate
        import frontterm
        system = (getattr(self.host, "addons", None) or {}).get("system")
        root = "" if step.get("folder") else self.front(window)
        bases = [str(x) for x in dict.fromkeys((not step.get("folder") and window is not None and frontterm.folder(window) or "", root or (step.get("folder") and self.where(step, window)) or "")) if x]
        if not system or not bases:
            raise Trouble("I do not see in which folder it is. Look for it with sys find, then sys file with how delete")
        said, out = step.get("files") or step.get("file"), []
        names = [said] if isinstance(said, str) else said if isinstance(said, list) else ()
        for name in names:
            name = str(name).strip().strip('"').replace("\\", "/").removeprefix("./").rstrip("/")
            found = why = None
            for base in map(Path, bases):
                if not bugmate.local_folder(base):
                    raise Trouble("that folder is private, on another PC, or no place to work in")
                if name and (base / name).exists():
                    found = base / name
                    break
                try:
                    found = base / pick(files(base, texts=False), name)
                    break
                except MissingFile as e:
                    why = why or e
            if not found:
                if (len(names) == 1 and not step.get("folder") and name == names[0] and "/" not in name
                        and name not in ("", ".", "..") and not privacy.names.hides("", name)):
                    if result := system.delete_named(step, name):
                        return result
                raise why or Trouble("say in files which ones")
            real = found.resolve()
            if any(real == Path(b).resolve() for b in bases) or not any(Path(b).resolve() in real.parents for b in bases) or ".git" in real.parts or playtest.linked(found):
                raise Trouble(f"{found.name} is not something in this folder that I delete")
            out.append(str(real))
        if not out:
            raise Trouble("say in files which ones")
        return system.deleted(step, list(dict.fromkeys(out)))

    def unstage(self, root, step, window):
        addon, repo = self.borrowed(root)
        s = addon.ready(repo)
        staged = [f.path for f in s.files if f.staged != "."]
        if not staged:
            return Outcome("nothing", f"Nothing is staged in {repo.name}.")
        if not s.head:
            raise Trouble("there is no commit yet")
        paths, words = self.meant(addon, s, step.get("files") or step.get("file"), staged), lent("git", "names")
        if not addon.ask(f"Unstage {words.some(paths)} in {repo.name}. What you changed in {'it' if len(paths) == 1 else 'them'} stays", ", ".join(paths)):
            raise Declined("It stays staged.")
        addon.still(repo, s)
        tool, was = lent("git", "tool"), [addon.print(repo, p) for p in paths]
        addon.look(repo, "reset", "-q", "--pathspec-from-file=-", "--pathspec-file-nul", look=False, feed=lent("git", "addon").feed(paths), wait=tool.CHANGE)
        now = addon.state(repo)
        if [f.path for f in now.files if f.path in paths and f.staged != "."] or was != [addon.print(repo, p) for p in paths]:
            return Outcome("unsure", "Git was asked to unstage it, but it does not show that way. Look at the status.")
        rest = [p for p in staged if p not in paths]
        return Outcome("done", f"{words.some(paths)} {'is' if len(paths) == 1 else 'are'} no longer staged, and the changes are still there." + (f" {words.some(rest)} still {'is' if len(rest) == 1 else 'are'}." if rest else ""), self.PROOF["unstage"])

    def settled(self, back, act):
        """What the add-on gave back. A no ends the request."""
        got = outcome.of(back, self.PROOF[act])
        if got.status == "declined":
            raise Declined(str(got) or "Okay, I left it as it was.")
        return got

    @staticmethod
    def saved(paths):
        """Ask once for the list of dirty editor titles, not once per file of a branch."""
        dirty = [t.casefold() for _, _, t in native.titles() if re.search(r"[●•]|^\*", t)]
        if dirty:
            for path in paths:
                name = re.escape(path.rpartition("/")[2].casefold())
                if any(re.search(rf"(?<![\w.-]){name}(?![\w-])", t) for t in dirty):
                    raise Trouble(f"{path} has changes in an editor that are not saved. Save or close it there first")

    def stash(self, addon, repo, step):
        s, words, tool = addon.ready(repo), lent("git", "names"), lent("git", "tool")
        if not s.head:
            raise Trouble("Git needs a commit before it can stash changes")
        said = step.get("files", step.get("file", "all"))
        all_files = isinstance(said, str) and said.strip().casefold() in ("all", "everything", "*", ".")
        order = getattr(self.host, "order", "") or ""
        if all_files and any(re.search(rf"(?i)(?<![\w.-]){re.escape(f.path.rpartition('/')[2])}(?![\w-])", order) for f in s.files):
            raise Trouble("He named a file. Say which changes to stash in files")
        paths = self.meant(addon, s, said, [f.path for f in s.files if not all_files or not f.new or step.get("new") is True])
        if not paths:
            raise Trouble("Nothing to stash. To include new files, say so")
        selected = set(paths)
        if any(f.staged != "." and f.path not in selected for f in s.files):
            # Even with a pathspec Git puts the entire index into the stash.
            import small
            raise small.Which("Git would include other staged changes too — stash everything instead?")
        if any(f.staged == "D" and os.path.lexists(os.path.join(repo.top, f.path)) for f in s.files if f.path in selected):
            raise Trouble("A staged deletion still has a copy in the folder. I left it alone")
        # With a pathspec Git can create a stash and then fail to clean up a staged edit
        # whose working copy was changed back to HEAD. Don't start that partial operation.
        both = [f.path for f in s.files if f.path in selected and f.staged != "." and f.here != "."]
        if both:
            changed = addon.look(repo, "diff", "--name-only", "--no-renames", "--no-ext-diff", "-z", s.head, "--", *both).parts()
            if set(both) - set(changed):
                raise Trouble("Staged and unstaged edits cancel each other out. I left them in place")
        message = str(step.get("message") or "")
        if words.tidy(message, 60) != message or any(not words.honest(p) or p.endswith("/") for p in paths):
            raise Trouble("I cannot show all those names clearly enough to ask")
        self.saved(paths)
        new = [f.path for f in s.files if f.new and f.path in selected]
        what = f"Stash {words.some(paths)} in {repo.name}" + (f' as "{message}"' if message else "")
        if new:
            what += f", including {words.count(len(new), 'new file')}"
        item = ", ".join(map(words.sure, paths))
        if len(item) > 6000:
            raise Trouble("There are too many files to show. Choose fewer at once")
        if not addon.ask(what + tool.code(repo, "stash"), item):
            raise Declined("Nothing was stashed.")
        addon.still(repo, s)
        self.saved(paths)
        addon.put_away(repo, message, *(["--include-untracked"] if new else []), "--", *paths)
        if any(f.path in selected for f in addon.state(repo).files):
            return Outcome("unsure", "Git made the stash, but some changes remain. Check the folder before popping it.")
        return Outcome("done", f"Stashed {words.some(paths)}. Say pop the stash to bring the changes back.", "new Git stash and selected changes gone")

    def pop(self, addon, repo, step, window):
        """Ask Git to restore both versions of a partly staged file, not just the working copy."""
        words, tool = lent("git", "names"), lent("git", "tool")
        s, entries = addon.ready(repo), addon.stash_list(repo)
        if not entries or step.get("file"):
            return addon.pop(repo, step, window)
        n = words.number(step.get("n", 1))
        if step.get("message"):
            message = addon.pick(str(step["message"]), [label for _, label, _ in entries], "stash")
            n = next(i for i, (_, label, _) in enumerate(entries, 1) if label == message)
        if not n or not 1 <= n <= len(entries):
            raise Trouble("There is no such stash")
        sha, label, when = entries[n - 1]
        if label.startswith(lent("git", "addon").OURS):
            return addon.pop(repo, step, window)
        # --index also restores paths where the two edits cancel out in the working copy.
        changes = {p for tree in (sha, sha + "^2") for p in addon.look(
            repo, "diff", "--name-only", "--no-renames", "--no-ext-diff", "-z", sha + "^1", tree, "--").parts()}
        if len(addon.look(repo, "rev-list", "--parents", "-1", sha).text.split()) == 4:
            changes.update(addon.look(repo, "ls-tree", "-r", "--name-only", "-z", sha + "^3").parts())
        self.saved(changes)
        if not addon.ask(f'Pop "{words.tidy(label, 60)}" from {words.tidy(when, 30)} into {repo.name} on {s.branch or "this commit"}, restoring staged changes too' + tool.code(repo, "stash")):
            raise Declined("It stays in the stash.")
        addon.still(repo, s)
        self.saved(changes)
        if [e[0] for e in addon.stash_list(repo)] != [e[0] for e in entries]:
            raise Trouble("The stash changed while I was asking")
        r = addon.git.run(repo, "stash", "pop", "--index", "--quiet", f"stash@{{{n - 1}}}", look=False, wait=tool.CHANGE)
        if r.code or sha in [e[0] for e in addon.stash_list(repo)]:
            return Outcome("unsure", "Git could not finish restoring the changes. Check the folder and stash before trying again.")
        return Outcome("done", "Restored the stash, including what was staged.", "Git restored the index and removed the stash")

    def branch(self, addon, repo, step, window):
        words, tool = lent("git", "names"), lent("git", "tool")
        order = getattr(self.host, "order", "") or ""
        if (step.get("switch") is True and re.search(r"(?i)\b(?:switch|check ?out|move to|go to|take me to)\b", order)
                and not re.search(r"(?i)\b(?:not|don['’]?t|without|no|stay|remain|keep me)\b", order)):
            return addon.new(repo, step, window)
        s = addon.ready(repo)
        name = words.branch(addon.named_branch(repo, step, "should I make"))
        if (not s.head or not words.honest(name) or len(name) > 100 or name.startswith("-") or name.upper() == "HEAD"
                or addon.git.run(repo, "check-ref-format", "refs/heads/" + name).code or name.casefold() in map(str.casefold, addon.refs(repo))):
            raise Trouble("Choose a valid new branch name and an existing commit")
        if not addon.ask(f"Make {words.sure(name)} in {repo.name} from {s.branch or 'this commit'} without switching" + tool.code(repo, "branch")):
            raise Declined("No branch was made.")
        addon.still(repo, s)
        addon.look(repo, "branch", "--no-track", name, s.head, look=False, wait=tool.CHANGE)
        if addon.refs(repo).get(name, ("", ""))[1] != s.head or addon.state(repo).branch != s.branch:
            return Outcome("unsure", "I couldn't verify the new branch. Check the branches.")
        return Outcome("done", f"Created {name} without switching.", "new branch points to the same commit and HEAD stayed put")

    def switch(self, addon, repo, step):
        s, refs, tool = addon.ready(repo), addon.refs(repo), lent("git", "tool")
        name = addon.pick(addon.named_branch(repo, step, "should I switch to"), refs, "branch")
        if name == s.branch:
            return Outcome("nothing", f"You are on {name} already.")
        ref, sha, _ = refs[name]
        far = ref.startswith("refs/remotes/")
        short = ref[13:].partition("/")[2] if far else name
        changed = addon.look(repo, "diff", "--name-only", "--no-renames", "--no-ext-diff", "-z", s.head, sha, "--").parts()
        self.saved(changed)
        if set(changed).intersection(f.path for f in s.files):
            raise Trouble("Switching would affect your open changes. Stash or commit them first")
        files = f". Your {len(s.files)} changed files come along" if s.files else ""
        if not addon.ask(f"Switch {repo.name} from {s.branch or 'this commit'} to {lent('git', 'names').sure(name)}{files}" + tool.code(repo, "switch", True)):
            raise Declined("Nothing was switched.")
        addon.still(repo, s)
        self.saved(changed)
        if addon.look(repo, "rev-parse", "--verify", ref).text != sha:
            raise Trouble("The target branch changed while I was asking")
        return addon.moved(repo, s, short, "switch", "--quiet", "--no-overwrite-ignore", *(["--track=direct", "-c", short, ref] if far else ["--no-guess", short]))

    def other(self, act, root, step, window):
        addon, repo = self.borrowed(root)
        if act == "stash":
            back = self.stash(addon, repo, step)
        elif act == "pop":
            back = self.pop(addon, repo, step, window)
        elif act == "switch":
            back = self.switch(addon, repo, step)
        elif act == "new":
            back = self.branch(addon, repo, step, window)
        else:
            back = getattr(addon, act)(repo, {k: step[k] for k in ("message", "own", "staged", "include") if k in step}, window)
        got = self.settled(back, act)
        if got.status in ("done", "unsure"):
            undo.note(self.host, "other", f"{got} I can't take that back by itself.", place=str(root))
        return got

    # ---- the server in the terminal ----------------------------------------------------------
    def restart(self, root, step, window):
        import frontterm
        order = (getattr(self.host, "order", "") or "").strip().rstrip(".!?")
        single = re.fullmatch(r"(?i)(?:(?:can|could|would) you )?(?:please )?restart (?:the |my |this )?(?:dev |local )?server(?: please)?", order)
        receipt = frontterm.restart(self.host.terppilot, window)
        return (Restarted if single else Outcome)("done", receipt, self.PROOF["restart"])

    # ---- what the pilot calls ------------------------------------------------------------------
    def serve(self, step, window):
        act = dict(git="look", log="look", status="look", search="find", grep="find", files="find", list="find", show="open", goto="open", restore="discard", revert="discard", reset="discard", checkout="switch", uncommit="undo", create="new", remove="delete", trash="delete").get(step.get("act"), step.get("act"))
        pilot = self.host.terppilot
        if act not in LOOK | TAKES | {"restart"}:
            raise Trouble("project has the acts look, find, read, open, site, discard, unstage, undo, switch, new, stash, pop, commit, delete and restart")
        if getattr(pilot, "guest", None) or act not in LOOK and getattr(self.host, "by_phone", False):
            raise Trouble("he starts that himself, at the PC")
        if self.git:
            self.git.halted = False
        try:
            if act == "delete":
                return self.delete(step, window)
            root = self.where(step, window)
            return self.other(act, root, step, window) if act in ("undo", "switch", "new", "stash", "pop", "commit") else getattr(self, act)(root, step, window)
        except Trouble:
            raise
        except (RuntimeError, OSError, UnicodeError) as e:
            raise Trouble(str(e)[:300].rstrip(".") or "that did not work") from e
