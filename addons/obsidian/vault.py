"""A vault on the disk: which notes there are, an index of what stands in them, and writing at the end of one.

A note is never written anew. What is added goes behind its last byte, so its properties, links, lists and line ends cannot come out different.
The index is a copy for searching, in the add-on's own folder. Before each question it reads again what changed since, by the time and size of each file.
"""
import hashlib
import json
import os
import queue
import re
import sqlite3
import threading
import time
import unicodedata

CLOUD = 0x1000 | 0x40000 | 0x400000             # Windows' marks for a file that is only in the cloud: reading it would fetch it
LINKS = (0xA0000003, 0xA000000C)                # a junction and a link
HANDS = 8                                       # that open notes side by side: a virus scanner looks at each one first, and that is what takes the time
LONG = 2_000_000                                # bytes of one note that are read for the index
VERSION = 1
FRONT = re.compile(r"\A---[ \t]*\r?\n(.*?)^(?:---|\.\.\.)[ \t]*(?:\r?\n|\Z)", re.S | re.M)
SOLID = re.compile(r"[\u0e00-\u0eff\u1100-\u11ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7ff\uf900-\ufaff]")       # writing without spaces, or with endings on its words: looked for as it stands
HIDDEN = re.compile(r"(?i)\b(?:pass ?word|pass ?code|pass ?phrase|passwort|kennwort|contraseña|pwd|(?:seed|recovery|secret) (?:phrase|words|key)|(?:api|access|private|client|recovery)[ _-]?(?:key|token|secret|code)|pin|cvv)s?\b[^\n:=]{0,30}?(?:[:=]| is | ist )\s*\S"
                    r"|-----BEGIN [\w ]*PRIVATE KEY|\b(?:sk|pk|rk)[-_][\w-]{16,}|\bgh[pousr]_\w{20,}|\bgithub_pat_\w{20,}|\bA(?:KIA|SIA)[A-Z0-9]{16}\b|\bxox[a-z]-[\w-]{10,}|\bAIza[\w-]{30,}|\beyJ[\w-]{8,}\.[\w-]{8,}")
BAD = re.compile(r'[\x00-\x1f*"\\/<>:|?#^\[\]]')
DEVICE = re.compile(r"(?i)(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?")


def flat(text):
    """Only the words: "Garden-Plan" and "garden plan" are the same."""
    text = unicodedata.normalize("NFKC", str(text or "")).casefold()
    return " ".join(re.findall(r"[^\W_]+", text))


def stem(path):
    return path.rpartition("/")[2][:-3]


def shown(text, most=300):
    """Somebody's text as it can be quoted: one line, no signs that nobody sees, and no quotation mark that would end the quote."""
    text = re.sub(r"[\x00-\x1f\x7f-\x9f\u061c\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]|[\U000e0000-\U000e007f]", " ", str(text))
    text = " ".join(re.sub(r"[\"\u201c\u201d\u201e]", "'", text).split())
    return text if len(text) <= most else text[:most - 1].rstrip() + "…"


def plain(text):
    """What a person would read out of Markdown."""
    text = re.sub(r"(?s)%%.*?%%|<!--.*?-->", "", text)
    text = re.sub(r"!?\[\[([^\[\]|\n]*)(?:\|([^\[\]\n]*))?\]\]", lambda m: (m[2] or m[1].replace("#", " ")).strip(), text)
    text = re.sub(r"!?\[([^\[\]\n]*)\]\([^()\n]*\)", r"\1", text)
    text = re.sub(r"\[\[|\]\]|\*\*|__|~~|==|`+", "", text)
    out = []
    for line in re.split(r"\r?\n", text):
        line = re.sub(r"^\s*(?:(?:>+|#{1,6}(?=\s)|[-*+](?=\s)|\[.\](?=\s)|\|)\s*)*", "", line).strip()
        if line and not re.fullmatch(r"[\s|:=*_-]+", line):
            out.append(line if re.search(r"[.!?:;,…]$", line) else line + ",")
    return " ".join(out).rstrip(",")


# ---- which notes there are -------------------------------------------------------
class Look:
    """What one look through the folders found."""

    def __init__(self):
        self.notes, self.away, self.shut = {}, 0, 0          # {path in the vault, with "/": (when it changed, its size)}, how many are only in the cloud, folders that did not open


def look(root, leave, halt):
    """leave(path): is that one to be left alone?"""
    out, todo = Look(), [("", root)]
    while todo:
        if halt.is_set():
            raise RuntimeError("Stopped")
        under, folder = todo.pop()
        try:
            with os.scandir(folder) as there:
                for x in there:
                    if x.name[0] == ".":        # .obsidian, .trash, .git
                        continue
                    s, path = x.stat(follow_symlinks=False), under + x.name
                    if x.is_symlink() or getattr(s, "st_reparse_tag", 0) in LINKS:
                        continue                # what lies behind it is not in the vault
                    if x.is_dir(follow_symlinks=False):
                        if not leave(path + "/"):
                            todo.append((path + "/", x.path))
                    elif x.name[-3:].casefold() == ".md" and len(x.name) > 3 and not leave(path):
                        if getattr(s, "st_file_attributes", 0) & CLOUD:
                            out.away += 1
                        else:
                            out.notes[path] = s.st_mtime_ns, s.st_size
        except OSError:
            if not under:
                raise RuntimeError("I cannot open the folder of your vault just now")
            out.shut += 1
    return out


def note(raw):
    """(its properties, its text) of a note's bytes, without the lines that look like a password or a key."""
    text = raw.decode("utf-16", "replace") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig", "replace")
    text = unicodedata.normalize("NFC", text)   # a Mac writes an accent as a sign of its own
    m = FRONT.match(text)
    head, text = (m[1], text[m.end():]) if m else ("", text)
    return tuple("\n".join("(left out)" if HIDDEN.search(line) else line for line in x.split("\n")) if HIDDEN.search(x) else x for x in (head, text))


def read_all(root, paths, over):
    """(path, note() of it or None) for each, in any order. over: an event that ends it early."""
    todo, out = iter(list(paths)), queue.Queue(64)
    lock = threading.Lock()

    def work():
        try:
            while not over.is_set():
                with lock:
                    path = next(todo, None)
                if path is None:
                    break
                try:
                    with open(os.path.join(root, path), "rb") as f:
                        got = note(f.read(LONG))
                except OSError:
                    got = None
                out.put((path, got))
        finally:                                # else the one below waits for ever
            out.put(None)
    hands = [threading.Thread(target=work, daemon=True) for _ in range(min(HANDS, len(paths)))]
    for x in hands:
        x.start()
    working = len(hands)
    try:
        while working:
            x = out.get()
            if x is None:
                working -= 1
            else:
                yield x
    finally:
        over.set()
        while working:                          # one that waits for room in the queue would wait for ever
            working -= out.get() is None


# ---- the index ---------------------------------------------------------------------
class Index:
    def __init__(self, file):
        self.file = file

    def open(self, root):
        """The index of this vault. One of another vault, or a damaged one, is thrown away: it can be made again."""
        for last in (False, True):
            db = None
            try:
                db = sqlite3.connect(self.file, timeout=5, isolation_level=None)
                db.execute("pragma journal_mode=memory")
                db.execute("pragma synchronous=off")          # a copy. Broken, it is made anew
                db.execute("create table if not exists about(version, root)")
                was = db.execute("select version, root from about").fetchone()
                if was == (VERSION, root):
                    db.execute("select count(*) from words where words match 'a'").fetchone()
                    return db
                if was is None:
                    db.execute("create table notes(id integer primary key, path text unique, stamp text)")
                    db.execute("create virtual table words using fts5(name, head, text, tokenize='porter unicode61 remove_diacritics 2')")
                    db.execute("insert into about values(?, ?)", (VERSION, root))
                    return db
            except sqlite3.Error:
                if last:
                    raise RuntimeError("I cannot use my index of your notes. Look whether the disk is full")
            db and db.close()
            self.drop()

    def drop(self):
        for end in ("", "-journal"):
            try:
                os.remove(str(self.file) + end)
            except FileNotFoundError:
                pass
            except OSError:
                raise RuntimeError("I could not delete my index of your notes, because something still uses it")

    def refresh(self, db, root, notes, halt, seconds):
        """Reads what is new or changed and drops what is gone. Gives (how many it did not get to, how many could not be read)."""
        had = {path: (n, stamp) for n, path, stamp in db.execute("select id, path, stamp from notes")}
        gone = [n for path, (n, _) in had.items() if path not in notes]
        todo = {path: f"{at} {size}" for path, (at, size) in notes.items() if had.get(path, (0, ""))[1] != f"{at} {size}"}
        if not gone and not todo:
            return 0, 0
        first = sorted(todo, key=lambda x: notes[x][0], reverse=True)          # what he wrote last is what he asks about
        end, shut, done, over = time.monotonic() + seconds, 0, 0, threading.Event()
        db.execute("begin")
        try:
            for n in gone:
                db.execute("delete from words where rowid = ?", (n,))
                db.execute("delete from notes where id = ?", (n,))
            for path, got in read_all(root, first, over):
                if halt.is_set() or time.monotonic() > end:
                    over.set()
                    continue
                done += 1
                n = had.get(path, (None,))[0]
                if n is not None:               # also when it cannot be read now: what stood there is not true any more
                    db.execute("delete from words where rowid = ?", (n,))
                    db.execute("delete from notes where id = ?", (n,))
                if got is None:
                    shut += 1
                    continue
                n = db.execute("insert into notes(path, stamp) values(?, ?)", (path, todo[path])).lastrowid
                db.execute("insert into words(rowid, name, head, text) values(?, ?, ?, ?)", (n, unicodedata.normalize("NFC", stem(path)), *got))
        finally:
            db.execute("commit")                # also after a stop: the next time goes on from there
        if halt.is_set():
            raise RuntimeError("Stopped")
        return len(todo) - done, shut

    @staticmethod
    def find(db, words, most):
        """(all of the words or only some, how many notes, the best of them as (path, a piece of its text))."""
        solid = [w for w in words if SOLID.search(w)]
        usual = [f'"{w}"' for w in words if w not in solid]
        cut = "substr(w.text, max(1, instr(w.text, ?) - 60), 240)" if solid else "snippet(words, 2, '', '', '…', 40)"

        def ask(match, each):
            """match: for the index. each: what has to stand in it word for word."""
            where = " and ".join((["words match ?"] if match else []) + ["(instr(w.text, ?) or instr(w.name, ?) or instr(w.head, ?))"] * len(each))
            values = ([match] if match else []) + [x for w in each for x in (w, w, w)]
            order = "bm25(words, 8, 3, 1)" if match else "instr(w.name, ?) = 0, n.stamp desc"
            n = db.execute(f"select count(*) from words w where {where}", values).fetchone()[0]
            return n, n and db.execute(f"select n.path, {cut} from words w join notes n on n.id = w.rowid where {where} order by {order} limit {int(most)}",
                                       solid[:1] + values + ([] if match else each[:1])).fetchall()
        n, best = ask(" ".join(usual), solid)
        if n and len(usual) > 1:                # side by side they mean more than apart
            _, near = ask('"' + " ".join(w.strip('"') for w in usual) + '"', solid)
            first = dict(near or [])
            best = [*first.items(), *((path, piece) for path, piece in best if path not in first)][:most]
        if n:
            return True, n, best
        if len(usual) > 1:
            n, best = ask(" OR ".join(usual), [])
            return False, n, best or []
        return True, 0, []


# ---- writing ------------------------------------------------------------------------
def mark(data):
    return hashlib.sha256(data).hexdigest()


def fits(name):
    """Why a note cannot have this name, or nothing. The same signs that Obsidian refuses, because links to such a note would break."""
    if bad := BAD.search(name):
        return f"The name of a note cannot have {bad[0]} in it" if bad[0].isprintable() else "The name of a note has to be one line"
    if not flat(name) or name[0] == "." or name[-1] in ". " or len(name) > 120 or DEVICE.fullmatch(name):
        return "Windows does not take that as the name of a file"
    return ""


def inside(root, path):
    """The whole path of a file in the vault. Settings can come with a vault from somebody else, and a link can lead anywhere, so it is looked at where it really ends."""
    if re.search(r'[\x00-\x1f*"<>:|?]', path):    # with a colon Windows would write into a hidden part of another file
        raise RuntimeError("Your vault's settings give a note a name that Windows does not take, so I changed nothing")
    whole, top = os.path.normpath(os.path.join(root, path)), os.path.normcase(os.path.realpath(root))
    if not os.path.normcase(os.path.realpath(whole)).startswith(top.rstrip(os.sep) + os.sep):
        raise RuntimeError("That note would lie outside your vault, so I did not touch it")
    return whole


def behind(data, text):
    """The bytes that have to follow what stands there, so that the text is a line of its own: the next entry when the note ends in a list, else a new paragraph."""
    try:
        there = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise RuntimeError("That note is not written in UTF-8, as Obsidian does it, so I did not touch it")
    ends = "\r\n" if 2 * data.count(b"\r\n") > data.count(b"\n") else "\n"
    lines = [x.rstrip("\r") for x in there.split("\n")]
    if closed := halfway(lines):
        raise RuntimeError(f"That note ends in the middle of {closed}, so what I add would be part of it. Nothing was changed")
    text = re.sub(r"\r\n|\r|\n", ends, text)
    if not there.strip():
        return (ends * bool(there and lines[-1]) + text + ends).encode()
    last = next(x for x in reversed(lines) if x.strip())
    m = re.match(r"(?:([-*+])|(\d{1,9})([.)]))( {1,4}|\t)(\[.\](?: |$))?", last + " " * (not last.endswith(" ")))
    if m and not re.fullmatch(r"([-*_])(?:[ \t]*\1){2,}[ \t]*", last):
        sign = (m[1] or f"{int(m[2]) + 1}{m[3]}") + m[4] + "[ ] " * bool(m[5])
        begin = ends * bool(lines[-1]) + sign
        text = text.replace(ends, ends + " " * len(m[1] or m[2] + m[3]) + " ")
    else:
        empty = 0                               # lines at the end with nothing in them
        while not lines[-1 - empty].strip():
            empty += 1
        begin = ends * (bool(lines[-1]) + (empty < 1 + (not lines[-1])))
    return (begin + text + ends * there.endswith("\n")).encode()


def halfway(lines):
    """What a note is in the middle of at its end, or nothing."""
    fence, remark, clash = "", False, False
    for line in lines:
        m = re.match(r" {0,3}(`{3,}|~{3,})(.*)", line)
        if fence:
            if m and m[1][0] == fence[0] and len(m[1]) >= len(fence) and not m[2].strip():
                fence = ""
        elif m and not (m[1][0] == "`" and "`" in m[2]):
            fence = m[1]
        else:
            remark ^= line.count("%%") % 2 == 1
            clash = line.startswith("<<<<<<< ") or clash and not line.startswith(">>>>>>> ")
    return "a block of code" if fence else "two versions of a sync conflict" if clash else "a hidden remark" if remark else ""


def add(path, text):
    """Writes behind the last byte, reads it back, and gives what is needed to take it away again."""
    try:
        with open(path, "rb") as f:
            data = f.read()
        new = behind(data, text)
        try:
            with open(path, "ab", buffering=0) as f:
                n = f.write(new)
                if n != len(new):
                    raise OSError("the disk is full")
                os.fsync(f.fileno())
        except OSError:
            with open(path, "r+b") as f:        # a part of it may be there
                now = f.read()
                if len(now) > len(data) and now.startswith(data) and new.startswith(now[len(data):]):
                    f.truncate(len(data))
            raise
        with open(path, "rb") as f:
            now = f.read()
    except OSError:
        raise RuntimeError("I could not write into that note. It is read-only, the disk is full, or another program has it. Nothing was added")
    if not now.endswith(new):
        raise RuntimeError("Another program wrote into that note at the same moment. Look at it before you say it again")
    return dict(path=path, size=len(now) - len(new), mark=mark(now), made=False, folders=[])


def make(root, name, data):
    """A new note. Never over one that is there."""
    path, folders = inside(root, name), []
    at = os.path.dirname(path)
    while not os.path.isdir(at):
        folders.append(at)
        at = os.path.dirname(at)
    try:
        for x in reversed(folders):
            os.mkdir(x)
        with open(path, "xb") as f:
            f.write(data)
        with open(path, "rb") as f:
            good = f.read() == data
    except FileExistsError:
        raise RuntimeError("There is a file of that name already, so I changed nothing")
    except OSError:
        raise RuntimeError("I could not make that note. Look whether the vault can be written to and the disk has room")
    if not good:
        raise RuntimeError("The new note does not have in it what I wrote. Look at it")
    return dict(path=path, size=0, mark=mark(data), made=True, folders=folders)


def back(done):
    """Takes it away again, if the note is still byte for byte as it was left."""
    try:
        with open(done["path"], "r+b") as f:
            data = f.read()
            if mark(data) != done["mark"]:
                raise RuntimeError("That note was changed since, so I left it as it is. Take it out in Obsidian")
            if not done["made"]:
                f.truncate(done["size"])
        if done["made"]:
            os.remove(done["path"])
            for x in done["folders"]:           # the ones made for it, the innermost first, and only when nothing else is in them
                try:
                    os.rmdir(x)
                except OSError:
                    break
            return
        with open(done["path"], "rb") as f:
            if f.read() != data[:done["size"]]:
                raise RuntimeError("I took it out, but the note is not as it was before. Look at it")
    except FileNotFoundError:
        raise RuntimeError("That note is not there any more")
    except OSError:
        raise RuntimeError("I could not write into that note, so it is still in there")


# ---- Obsidian's own list ------------------------------------------------------------
def listed():
    """The file in which Obsidian keeps where the vaults are."""
    home = os.path.expanduser("~")
    places = [os.path.join(os.environ.get("APPDATA") or os.path.join(home, "AppData", "Roaming"), "obsidian")] if os.name == "nt" else [os.path.join(home, ".config", "obsidian"), os.path.join(home, "Library", "Application Support", "obsidian")]
    return next((x for p in places if os.path.isfile(x := os.path.join(p, "obsidian.json"))), os.path.join(places[0], "obsidian.json"))


def vaults(file):
    """{name: folder}. The name is that of the folder, as Obsidian shows it."""
    try:
        with open(file, encoding="utf-8-sig") as f:
            got = json.load(f)
        paths = [os.path.normpath(x["path"]) for x in got["vaults"].values() if isinstance(x, dict) and isinstance(x.get("path"), str) and os.path.isabs(x["path"])]
    except FileNotFoundError:
        raise RuntimeError("I found no list of vaults on this PC. Open your vault in Obsidian once, and then ask again")
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        raise RuntimeError("I could not read Obsidian's list of your vaults")
    names = [os.path.basename(x) for x in paths]
    out = {n if names.count(n) == 1 else f"{n} in {os.path.basename(os.path.dirname(x))}": x for n, x in zip(names, paths)}
    if not out:
        raise RuntimeError("Obsidian has no vault on this PC yet")
    return out
