"""A command that only looks, read as data: what it would show is worked out here, and nothing is typed or run in his terminal.

A brain writes such lines in many forms: git log --format=%an -1, Get-ChildItem docs -Name, Select-String -Path *.py -Pattern TODO, git branch; git status.
All of a line has to be known, word for word, or the line is no reading at all and the terminal's own question stands. There is no shell in between, so no
alias, profile, variable, redirection or second program can come in. Git runs the way addons/repo runs it: no pager, hook, helper or network.
"""
import fnmatch
import re
import stat
import time

import termflow
from termflow import PRIVATE, contents, local, private

MOST_FILES, MOST_ROWS = 2000, 400
NUMBER = r"[1-9][0-9]{0,4}"
WORD = re.compile(r"""[ \t\r]*(?:"([^"`$\n]*)"|'([^'\n]*)'|(\|\||&&|[|;\n])|([^\s"'|;&<>`$(){}@#]+))""")

# ---- git --------------------------------------------------------------------------------------
REVISION = r"(?:HEAD|@|[A-Za-z0-9_][\w./-]*)(?:[~^]\d{0,3})*"
RANGE = re.compile(rf"{REVISION}(?:\.\.\.?(?:{REVISION})?)?")
TEXT = r"[^\n]{1,200}"
SHOWN = (r"--(?:stat|shortstat|numstat|name-only|name-status|summary|oneline|graph|decorate(?:=\w+)?|no-decorate|all|branches|remotes|tags|no-merges|merges|first-parent|reverse|patch|no-patch|"
         r"abbrev-commit|follow|word-diff|minimal|cached|staged|date-order|topo-order|relative-date|no-color|ignore-space-change|ignore-all-space|"
         rf"unified=\d+|date=[\w:%-]+|(?:pretty|format)=(?!.*%\+?GG){TEXT}|(?:author|committer|grep|since|until|after|before)={TEXT}|max-count={NUMBER}|abbrev=\d+|diff-filter=[A-Za-z]+|skip=\d+)"
         rf"|-(?:p|s|w|b|i|n ?{NUMBER}|{NUMBER}|U\d+)")
FLAGS = {
    "status": r"-(?:s|b|sb|bs|v|uno|unormal|uall)|--(?:short|branch|long|show-stash|porcelain(?:=v[12])?|untracked-files(?:=(?:no|normal|all))?|ahead-behind)",
    "branch": rf"-(?:a|r|v|vv|av|avv|rv|va|l)|--(?:all|remotes|list|show-current|verbose|merged|no-merged|contains|no-color|sort=[\w:-]+|format={TEXT}|column|points-at)",
    "log": SHOWN + "|--not", "show": SHOWN, "diff": SHOWN, "shortlog": r"-(?:s|n|e|sn|ns|sne|nse)|--(?:summary|numbered|email|all|no-merges)",
    "blame": r"-(?:L ?\d+,\+?\d+|w|s|e|f|l|t)|--(?:date=[\w:-]+|show-name|show-email)", "reflog": rf"-(?:n ?{NUMBER}|{NUMBER})|--(?:date=[\w:-]+|all|max-count={NUMBER}|oneline|format={TEXT}|pretty={TEXT})",
    "describe": r"--(?:tags|all|always|long|dirty|abbrev=\d+|exact-match|contains)", "rev-parse": r"--(?:short(?:=\d+)?|abbrev-ref|show-toplevel|show-prefix|is-inside-work-tree|verify|symbolic-full-name)",
    "rev-list": rf"--(?:count|all|no-merges|merges|left-right|first-parent|max-count={NUMBER}|since={TEXT}|until={TEXT}|author={TEXT}|branches|remotes)|-(?:n ?{NUMBER}|{NUMBER})",
    "ls-files": r"-(?:m|o|d|c|s|t|u)|--(?:modified|others|deleted|cached|stage|exclude-standard|unmerged|full-name)", "ls-tree": r"-(?:r|l|d|t)|--(?:name-only|full-tree|long)",
    "tag": rf"-(?:l|n\d*)|--(?:list|sort=[\w:-]+|merged|no-merged|contains|points-at|format={TEXT})", "count-objects": r"-(?:v|H|vH)|--(?:verbose|human-readable)",
    "grep": rf"-(?:n|i|l|c|w|E|F|in|ni|nw|h|A ?\d+|B ?\d+|C ?\d+)|--(?:line-number|ignore-case|name-only|files-with-matches|count|word-regexp|fixed-strings|heading|break|cached)",
    "cherry": "-v", "merge-base": "--all", "whatchanged": SHOWN, "show-ref": r"--(?:heads|tags|head|abbrev)", "name-rev": "--name-only",
}
FLAGS = {verb: re.compile(rule) for verb, rule in FLAGS.items()}
TAKES = re.compile(r"-(?:n|L|A|B|C|U)|--(?:author|grep|since|until|after|before|max-count|date|sort|format|pretty|skip)")       # the value may stand behind it as a word of its own
PATCH = {"log", "show", "diff", "whatchanged"}
# With these a word is a branch, a commit or a range of them. git reflog expire is none
NAMED = {"log", "show", "diff", "shortlog", "blame", "reflog", "describe", "rev-parse", "rev-list", "ls-tree", "merge-base", "name-rev", "cherry", "whatchanged", "grep"}
DEEDS = {"expire", "delete", "exists", "drop", "write"}
# With a name behind it these make, change or drop something
LISTED = {"branch": r"--(?:merged|no-merged|contains|list|points-at)|-l", "tag": r"--(?:merged|no-merged|contains|list|points-at)|-l"}
SETTING = r"user\.(?:name|email)|init\.defaultbranch|core\.(?:autocrlf|editor|ignorecase|filemode|bare)|remote\.[\w-]+\.url|branch\.[\w./-]+\.(?:remote|merge)|pull\.rebase|push\.default"


def git(args, folder):
    """The words for git, or nothing when one of them is not known to only look."""
    if args and args[0] == "--no-pager":
        args = args[1:]
    if not args:
        return None
    verb, *rest = args
    if args in (["--version"], ["version"]):
        return ["--version"]
    if verb == "remote":
        known = (rest in ([], ["-v"], ["--verbose"], ["show"]) or len(rest) == 2 and rest[0] == "get-url" and re.fullmatch(r"\w[\w.-]*", rest[1]))
        return ["remote", *([] if rest == ["show"] else rest)] if known else None
    if verb == "stash":
        if rest and rest[0] == "list" and all(FLAGS["log"].fullmatch(x) for x in rest[1:]):
            return ["stash", *rest]
        return ["stash", *rest] if rest and rest[0] == "show" and all(re.fullmatch(r"-p|--stat|--name-only|--patch|stash@?\{\d+\}|\d{1,3}", x) for x in rest[1:]) else None
    if verb == "config":
        if len(rest) == 2 and rest[0] in ("--get", "get"):
            rest = rest[1:]
        return ["config", "--get", rest[0]] if len(rest) == 1 and re.fullmatch(SETTING, rest[0], re.I) else None
    if verb == "worktree":
        return args if rest == ["list"] else None
    if verb == "reflog" and rest[:1] == ["show"]:
        rest = rest[1:]
    rule, out, paths, names, wants = FLAGS.get(verb), [verb], [], 0, ""
    if not rule:
        return None
    pattern = verb == "grep"
    while rest:
        word = rest.pop(0)
        if word == "--":
            if any(not inside(folder, x) for x in rest):
                return None
            paths, rest = paths + rest, []
        elif word.startswith("-"):
            if TAKES.fullmatch(word) and rest and not rest[0].startswith("-") and not rule.fullmatch(word):
                word += ("=" if word.startswith("--") else "") + rest.pop(0)
            if not rule.fullmatch(word):
                return None
            wants = word if verb in LISTED and re.fullmatch(LISTED[verb], word) else wants
            out.append(word)
        elif pattern:
            out += ["-e", word]
            pattern = False
        elif verb in ("ls-files", "blame", "grep") and inside(folder, word) or verb not in LISTED and exists(folder, word):
            paths.append(word)
        elif verb in LISTED and not wants:
            return None                         # git branch NAME makes one
        elif verb in NAMED and RANGE.fullmatch(word) and word not in DEEDS and not PRIVATE.search(word) and names < 2 or verb in LISTED and re.fullmatch(r"[\w./*-]+", word):
            out.append(word)
            names += 1
        else:
            return None
    if pattern or verb == "shortlog" and not names and "--all" not in out:
        out.append("HEAD") if verb == "shortlog" else None
        if pattern:
            return None
    if verb == "tag" and len(out) == 1:
        out.append("--list")
    if verb in PATCH:
        out[1:1] = ["--no-ext-diff", "--no-textconv", "--ignore-submodules=all"]
    if verb in ("log", "whatchanged") and not any(re.match(r"-(?:n|\d|-max-count)", x) for x in out[1:]):
        out.insert(1, "-20")
    if verb == "reflog":
        out[1:1] = ["show"] + ([] if any(re.match(r"-(?:n|\d|-max-count)", x) for x in out[1:]) else ["-20"])
    if verb == "status":
        out.append("--ignore-submodules=all")
    if verb == "blame" and len(paths) != 1:
        return None
    return out + (["--", *paths] if paths or verb in PATCH else [])


# ---- files ------------------------------------------------------------------------------------
PLAIN = {".gitignore", ".gitattributes", ".editorconfig", ".prettierrc", ".eslintrc.json", ".python-version", ".nvmrc"}         # these begin with a point and hold no secrets


def inside(folder, name):
    """A file or folder of the open one: no link, nothing hidden and nothing private. Also one with a space in its name."""
    name = name.replace("\\", "/")
    if name in (".", "./"):
        return folder
    if name.removeprefix("./") in PLAIN:
        return folder / name.removeprefix("./")
    if not re.fullmatch(r"(?:\./)?[\w][\w. +/-]*/?", name) or PRIVATE.search(name):
        return None
    path = folder
    try:
        for part in name.removeprefix("./").rstrip("/").split("/"):
            if not part or part.startswith(".") or part.endswith((".", " ")) or not local(path / part):
                return None
            path /= part
    except OSError:
        return None
    return path


def exists(folder, name):
    path = inside(folder, name)
    return path if path and path.exists() else None


def several(folder, name):
    """The files that src/*.py means."""
    where, _, last = name.replace("\\", "/").rpartition("/")
    top = inside(folder, where) if where else folder
    if not top or not top.is_dir() or not re.fullmatch(r"[\w.*? +-]+", last):
        return None
    return [p for p in listed(top) if fnmatch.fnmatch(p.name.casefold(), last.casefold())]


def listed(top, deep=False, hidden=False):
    out, open_ = [], [top]
    while open_ and len(out) < MOST_FILES:
        for p in sorted(open_.pop(0).iterdir(), key=lambda p: p.name.casefold()):
            info = p.lstat()
            if not hidden and (p.name.startswith(".") or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_HIDDEN):
                continue
            out.append(p)
            if deep and stat.S_ISDIR(info.st_mode) and not p.name.startswith(".git") and local(p):
                open_.append(p)
    return out


class Files(list):
    """Files that were listed, as long as nothing made plain rows of them."""
    top = None
    long = names = False
    kept = 0                    # so many are there and are not told: .git, .env and such

    def rows(self):
        name = lambda p: str(p.relative_to(self.top)) if self.top else p.name
        if not self.long:
            return [name(p) + ("" if self.names or not p.is_dir() else "\\") for p in self]
        info = [(p, p.lstat()) for p in self]
        return [f"{name(p)}  {'folder' if stat.S_ISDIR(i.st_mode) else f'{i.st_size} bytes'}  {time.strftime('%Y-%m-%d %H:%M', time.localtime(i.st_mtime))}" for p, i in info]


def options(words, takes, bare):
    """PowerShell takes the beginning of a switch's name for it, in any case. Gives (what stands alone, the switches), or nothing."""
    alone, got, words = [], {}, list(words)
    while words:
        word = words.pop(0)
        if not word.startswith(("-", "/")) or word == "-":
            alone += [x for x in word.split(",") if x]
            while word.endswith(",") and words:
                word = words.pop(0)
                alone += [x for x in word.split(",") if x]
            continue
        key, colon, value = word[1:].casefold().partition(":")
        full = [x for x in (*takes, *bare) if x == key] or [x for x in (*takes, *bare) if len(key) > 1 and x.startswith(key) or key == x[0] and key in "rfn"]
        if len(full) != 1:
            return None
        if full[0] in bare and not colon:
            got[full[0]] = True
        elif value or words:
            got[full[0]] = value or words.pop(0)
        else:
            return None
    return alone, got


def listing(command, words, folder):
    if command == "tree":
        words = ["-recurse", "-name", *(x for x in words if x.casefold() != "/f")]
    elif command == "ls" and all(re.fullmatch(r"-[1lahRrt]+", x) for x in words if x.startswith("-")):
        flags = "".join(x[1:] for x in words if x.startswith("-"))
        words = [x for x in words if not x.startswith("-")] + ["-force"] * ("a" in flags) + ["-recurse"] * ("R" in flags)
    elif command == "dir":
        known = {"/b": ["-name"], "/a": ["-force"], "/s": ["-recurse"], "/w": [], "/ad": ["-directory"], "/a-d": ["-file"], "/a:d": ["-directory"]}
        words = [y for x in words for y in known.get(x.casefold(), [x])]
    found = options(words, ("path", "filter", "include", "literalpath", "depth"), ("recurse", "name", "file", "directory", "force", "hidden"))
    if not found:
        return None
    alone, got = found
    names = alone + [got[x] for x in ("path", "literalpath") if x in got] or ["."]
    kind, out = got.get("filter") or got.get("include"), Files()
    if kind and not re.fullmatch(r"[\w.*? +-]+", kind) or got.get("depth", "1") not in tuple("123456789") or len(names) > 5:
        return None
    for name in names:
        name = name.rstrip("\\/") or "."
        if re.fullmatch(r"[^*?]*[\\/]\*", name):
            name = name[:-2]
        if "*" in name or "?" in name:
            where, _, last = name.replace("\\", "/").rpartition("/")
            kind, name = kind or last, where or "."
            if not re.fullmatch(r"[\w.*? +-]+", kind):
                return None
        top = inside(folder, name)
        if not top or not top.exists():
            return None
        out.top = out.top or (top if len(names) == 1 and top.is_dir() else folder)
        out += listed(top, bool(got.get("recurse")), bool(got.get("force") or got.get("hidden"))) if top.is_dir() else [top]
    out.kept = sum(bool(PRIVATE.search(p.name)) for p in out) if not kind and "depth" not in got else 0
    out[:] = [p for p in out if (not kind or fnmatch.fnmatch(p.name.casefold(), kind.casefold())) and not ("file" in got and p.is_dir()) and not ("directory" in got and not p.is_dir())
              and not PRIVATE.search(p.name)]
    if "depth" in got:
        out[:] = [p for p in out if len(p.relative_to(out.top).parts) <= int(got["depth"]) + 1]
    out.names = "name" in got
    out.long = not out.names and command != "tree" and not (command == "ls" and "recurse" in got) and len(out) <= 60          # sizes and times stand there too when he types it
    return out


def lines_of(path):
    text = contents(path)
    if not text and path.lstat().st_size or private(text):
        raise RuntimeError("That file is too large, or may include private information, so I did not read it out.")
    return text.splitlines()


def reading(command, words, folder):
    if command in ("head", "tail"):
        words = [y for x in words for y in (["-" + command, x[1:]] if re.fullmatch(rf"-{NUMBER}", x) else ["-" + command] if x == "-n" else [x])]
    found = options(words, ("path", "literalpath", "totalcount", "head", "first", "tail", "last", "encoding"), ("raw", "n"))
    if not found:
        return None
    alone, got = found
    names = alone + [got[x] for x in ("path", "literalpath") if x in got]
    first, last = (next((got[x] for x in some if x in got), None) for some in (("totalcount", "head", "first"), ("tail", "last")))
    if command in ("head", "tail") and not (first or last):
        first, last = ("10", None) if command == "head" else (None, "10")
    if not names or len(names) > 5 or any(x and not re.fullmatch(NUMBER, x) for x in (first, last)):
        return None
    files = [p for name in names for p in ((several(folder, name) or [None]) if "*" in name else [exists(folder, name)])]
    if any(not p or not p.is_file() for p in files):
        return None

    def rows():
        out = [y for p in files for y in lines_of(p)]
        return out[:int(first)] if first else out[-int(last):] if last else out
    return rows


# A repeat within a repeat can take for ever, and nobody would be asked first
SLOW = re.compile(r"[*+}]\)?[*+{]|\([^)]*[*+{|][^)]*\)[*+{?]|\\[1-9]|\(\?")


def matcher(pattern, plainly, case):
    if not pattern or len(pattern) > 200:
        return None
    if plainly or not re.search(r"[\\.^$*+?{}\[\]|()]", pattern):
        want = pattern if case else pattern.casefold()
        return lambda row: want in (row if case else row.casefold())
    if SLOW.search(pattern):
        return None
    try:
        rule = re.compile(pattern, 0 if case else re.I)
    except re.error:
        return None
    return lambda row: bool(rule.search(row[:2000]))


def searching(command, words, folder, before=None):
    """Select-String and findstr. before: the rows or files of what stands in front of the |."""
    if command == "findstr":
        flags, words = [x.casefold() for x in words if x.startswith("/")], [x for x in words if not x.startswith("/")]
        if any(not re.fullmatch(r"/[insmpl]+", x) for x in flags) or not words:
            return None
        switches = "".join(flags)
        got, alone, deep = dict(simplematch="l" in switches, casesensitive="i" not in switches), [words[0], *words[1:]], "s" in switches
    else:
        found = options(words, ("path", "pattern", "literalpath", "context"), ("simplematch", "casesensitive", "list", "quiet", "allmatches"))
        if not found or "quiet" in found[1]:
            return None
        (alone, got), deep = found, False
    pattern = got.get("pattern") or (alone.pop(0) if alone else None)
    names = alone + [got[x] for x in ("path", "literalpath") if x in got]
    hits = matcher(pattern, got.get("simplematch"), got.get("casesensitive"))
    if not hits or bool(names) == (before is not None):
        return None
    if before is not None and not isinstance(before, Files):
        return lambda: [x for x in before() if hits(x)]
    files = before
    if files is None:
        files = Files()
        files.top = folder
        for name in names:
            if deep:
                some = listing("dir", [name, "-recurse"], folder)
            else:
                some = several(folder, name) if "*" in name else [exists(folder, name)]
            if some is None or None in some:
                return None
            files += some

    def rows():
        out = []
        for p in files:
            if not p.is_file() or not local(p) or PRIVATE.search(p.name) or p.lstat().st_size > 64000:
                continue
            try:
                text = contents(p)
            except (UnicodeError, OSError):
                continue
            if "\0" in text:
                continue
            name = p.relative_to(files.top) if files.top else p.name
            out += [f"{name}:{n}: {x.strip()[:300]}" for n, x in enumerate(text.splitlines(), 1) if hits(x)]
            if len(out) >= MOST_ROWS:
                break
        return out or ["No line has that in it."]
    return rows


COUNTS = {x: what for what, some in dict(lines="-line -lines -l", words="-word -words -w", characters="-character -characters -c -m").items() for x in some.split()}

# ---- a whole line -----------------------------------------------------------------------------
LIST, READ, FIND = {"ls", "dir", "gci", "get-childitem", "tree"}, {"cat", "type", "gc", "get-content", "head", "tail"}, {"select-string", "sls", "findstr"}
SORTS = dict(length=lambda p: p.lstat().st_size, lastwritetime=lambda p: p.lstat().st_mtime, name=lambda p: p.name.casefold())


# "ForEach-Object { $_.Line }" only names a part of each row. No other braces are read
EACH = re.compile(r"\|\s*(?:foreach-object|foreach|%)\s+(?:\{\s*\$(?:_|psitem)\.(line|name|fullname)(?:\.trim\(\))?\s*\}|-membername\s+(line|name|fullname))\s*(?=\||;|\n|$)", re.I)


FORMED = re.compile(r"""\|\s*(?:foreach-object|foreach|%)\s+\{\s*"(?:\$\(\$_\.(?:path|filename|linenumber|line)(?:\.trim\(\))?\)|[\s:,|()\-])+"\s*\}""", re.I)          # a match written out his way: file, line and text


def words_of(line):
    """[[["git", "log"], ["measure-object", "-line"]], [["git", "status"]]]: commands after each other, each with what it is piped into. Nothing for anything that only a shell knows."""
    out, at = [[[]]], 0
    while at < len(line := line.rstrip()):
        if not (m := WORD.match(line, at)):
            return None
        at = m.end()
        if m[3] == "|":
            out[-1].append([])
        elif m[3] == "||":
            return None
        elif m[3]:
            out.append([[]])
        else:
            word = next(x for x in (m[1], m[2], m[4]) if x is not None)
            if at < len(line) and line[at] not in " \t\r\n|;&":           # --format="%an" is one word
                if not (more := re.match(r"""[^\s"'|;&<>`$(){}@#]*(?:"([^"`$\n]*)"|'([^'\n]*)')""", line[at:])) or m[4] is None:
                    return None
                word += line[at:at + more.end()].replace('"', "").replace("'", "")
                at += more.end()
            out[-1][-1].append(word)
    out = [x for x in out if x != [[]]]
    return out if out and all(all(y for y in x) for x in out) else None


def source(words, folder):
    """What the first command gives: files, or something to call for its rows. Nothing if it is not known."""
    import frontterm
    command, *rest = words
    command = command.casefold().removesuffix(".exe")
    if command == "git":
        return (lambda: frontterm.look(folder, args)) if (args := git(rest, folder)) else None
    if command in LIST:
        return listing(command, rest, folder)
    if command in READ:
        return reading(command, rest, folder)
    if command in FIND:
        return searching(command, rest, folder)
    if command in ("get-command", "gcm", "where", "which") and (names := [x for x in rest if x.casefold() != "-name"]) and len(names) == 1 and re.fullmatch(r"[A-Za-z][\w+-]*(?:\.exe)?", names[0]) and not PRIVATE.search(names[0]):
        return lambda: [frontterm.inspect(folder, ("where", names[0]))]
    if command == "test-path" and len(rest) == 1 and (rest[0] in PLAIN or re.fullmatch(r"[\w][\w./\\ -]*", rest[0])) and not PRIVATE.search(rest[0]) and ".." not in rest[0]:
        return lambda: ["True" if exists(folder, rest[0]) else "False"]
    if re.fullmatch(r"[\w./=~ \\-]{1,240}", " ".join(words)) and (known := termflow.read_plan(" ".join(words), folder)) and known.kind == "read":
        return lambda: frontterm.inspect(folder, known.args).splitlines()
    return None


def stage(words, before, folder):
    """What stands behind a |: it only leaves out, counts or sorts."""
    command, *rest = [x.casefold() if n == 0 else x for n, x in enumerate(words)]
    rows = before.rows if isinstance(before, Files) else before
    if command in ("select-object", "select", "head", "tail", "more", "out-string", "format-table", "format-list", "ft", "fl", "out-host"):
        if command in ("head", "tail"):
            rest = [("-first" if command == "head" else "-last") if x == "-n" else x for x in rest] or ["-first" if command == "head" else "-last", "10"]
            rest = ["-first" if command == "head" else "-last", rest[0][1:]] if re.fullmatch(rf"-{NUMBER}", rest[0]) else rest
        found = options(rest, ("first", "last", "skip", "expandproperty", "property"), ("autosize", "wrap", "stream", "hidetableheaders", "paging"))
        if not found or any(not re.fullmatch(NUMBER, found[1][x]) for x in ("first", "last", "skip") if x in found[1]):
            return None
        first, last, skip = (int(found[1].get(x, 0)) for x in ("first", "last", "skip"))
        if isinstance(before, Files):
            out = Files(before[skip:][:first or None][-last if last else None:])
            out.top, out.names = before.top, before.names
            out.long = before.long or bool({"length", "lastwritetime"} & {str(x).casefold() for x in found[0]})
            return out
        return lambda: rows()[skip:][:first or None][-last if last else None:]
    if command == "each-one":
        return rows if rest == ["line"] else before if isinstance(before, Files) else None
    if command in READ and isinstance(before, Files):
        if found := options(rest, ("totalcount", "head", "first", "tail", "last"), ("raw",)):
            return None if found[0] or found[1] else lambda: [y for p in before if p.is_file() and not PRIVATE.search(p.name) for y in lines_of(p)]
        return None
    if command in ("measure-object", "measure", "wc"):
        what = {COUNTS.get(x.casefold()) for x in rest} or {"in all"}
        if None in what:
            return None
        count = {"in all": len, "lines": len, "words": lambda out: sum(len(x.split()) for x in out), "characters": lambda out: sum(map(len, out))}
        return lambda: [", ".join(f"{count[x](rows())} {x}" for x in sorted(what))]
    if command in ("sort-object", "sort") and (found := options([x for x in rest], ("property",), ("descending", "unique"))) and "unique" not in found[1]:
        by = (found[0] or [found[1].get("property", "name")])[0].casefold()
        if isinstance(before, Files) and by in SORTS:
            out = Files(sorted(before, key=SORTS[by], reverse="descending" in found[1]))
            out.top, out.names, out.long = before.top, before.names, by != "name"
            return out
        return (lambda: sorted(rows(), key=str.casefold, reverse="descending" in found[1])) if not isinstance(before, Files) and not found[0] and "property" not in found[1] else None
    if command in FIND:
        return searching(command, rest, folder, before)
    return None


BRACKETS = re.compile(r"\((.+)\)\.(count|length|path|source|name|lines|words|characters)", re.I)


def plan(line, folder):
    """Something to call that gives what this line would show, as (line, rows) for each command in it, or nothing."""
    line = line.strip()
    if not folder or not line or len(line) > 500 or not line.isprintable() and not re.fullmatch(r"[^\x00-\x09\x0b-\x1f\x7f]*", line):
        return None
    if m := BRACKETS.fullmatch(line):
        inner = plan(m[1], folder)
        if not inner or len(inner) != 1:
            return None
        show, what = inner[0][1], m[2].casefold()
        if re.search(r"(?i)\| *(?:measure-object|measure)\b[^|]*$", m[1]):
            return inner
        return [(line, (lambda: [str(len(show()))]) if what in ("count", "length") else show)] if what in ("count", "length") or re.match(r"(?i)(?:get-command|gcm|get-location) ?", m[1]) else None
    line = FORMED.sub(r"| each-one line ", line)
    commands, out = words_of(EACH.sub(lambda m: f"| each-one {(m[1] or m[2]).casefold()} ", line)), []
    if not commands or len(commands) > 5:
        return None
    try:
        for command in commands:
            got = source(command[0], folder)
            for words in command[1:]:
                got = None if got is None else stage(words, got, folder)
            if got is None:
                return None
            out.append((" | ".join(" ".join(x) for x in command) + (f"\nHidden and not listed here: {got.kept} more, such as the folder of Git itself" if isinstance(got, Files) and got.kept else ""), got.rows if isinstance(got, Files) else got))
    except (OSError, ValueError):
        return None
    return out


# It wants to know something, and only the way it is written keeps it from being looked up
WISH = re.compile(r"(?i)^\s*(?:if\s*\(|\(|\$\w+\s*=\s*)?\s*(?:get-|select-|test-path|measure-|where-object|git\s+(?:status|log|diff|show|branch|remote|stash\s+list|blame|ls-|rev-|config\s+--get|describe|reflog|tag\s+-l)|cat\b|type\b|dir\b|ls\b|findstr|tree\b|head\b|tail\b|grep\b|rg\b)")
DEEDS_TOO = re.compile(r"(?i)[>]|(?:^|[\s;|{(&])(?:remove|set|new|add|clear|move|copy|rename|out|export|invoke|start|stop|restart|install|uninstall|update|enable|disable|register|write|tee|send|connect|enter|import)-|\b(?:rm|del|rd|rmdir|mv|move|cp|copy|ren|erase|iex|iwr|irm|curl|wget|npm|pnpm|yarn|pip|push|pull|fetch|clone|commit|merge|rebase|reset|checkout|switch|restore|clean|pop|drop|apply)\b")
PLAINER = ("That line needs his yes, because it is more than plain reading commands. If it only looks: write it as plain ones, with no { }, if or variables, one line each, and it is worked out at once without asking him: git status, log, diff, show, branch, "
           "remote -v, blame, ls-files; Get-Content (-TotalCount, -Tail), Get-ChildItem (-Recurse, -Filter, -Name), Select-String -Path x -Pattern y, Test-Path, Get-Command; behind them | Select-Object -First n, | Sort-Object LastWriteTime, | Measure-Object -Line")


def could_be_plain(line):
    return bool(WISH.search(line)) and not DEEDS_TOO.search(line) and len(line) < 500


def say(got):
    """What the lines show, in words that can be read out or given to the brain."""
    out = []
    for line, show in got:
        line, _, kept = line.partition("\n")
        rows = show()
        text = "\n".join(rows[:MOST_ROWS]).strip() + (f"\n... and {len(rows) - MOST_ROWS} more lines" if len(rows) > MOST_ROWS else "")
        out.append((line, f"{text}\n{kept}".strip() or "Nothing."))
    return out
