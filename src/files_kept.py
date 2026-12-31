"""Is the file there that he asked for? "Saved" is said by the disk and by nothing else: the file has its name, it was written since he asked,
it opens again, and what was written into it for him stands in it. Nothing here writes, and no program is asked.
"""
import json
import os
from pathlib import Path
import re
import time
from xml.etree import ElementTree
import zipfile

import psutil

ZIPS = "docx docm dotx xlsx xlsm xltx pptx pptm odt ods odp odg ott epub".split()
TEXTS = "txt md csv tsv json html htm xml yaml yml toml ini cfg log py js ts jsx tsx css lua luau gd cs cpp c h rs go java kt rb php sql sh ps1 bat tex rtf srt svg fods fodt".split()
PICTURES = "png jpg jpeg bmp gif webp tif tiff".split()
OTHERS = "pdf doc xls ppt wav mp3 ogg flac mp4 mkv mov avi blend tscn tres rbxl rbxlx fbx obj glb gltf stl zip psd xcf kra aup3".split()
ENDS = "|".join(sorted({*ZIPS, *TEXTS, *PICTURES, *OTHERS}, key=len, reverse=True))
NAME = re.compile(rf"(?i)[\"“']?((?:[a-z]:[\\/])?[^\"“”'<>|?*:,;\n]*?[^\s\"“”'<>|?*:,;\n]\.(?:{ENDS}))(?![\w])")
KEEPS = re.compile(r"(?i)\b(?:sav(?:e|ing)|export|convert|store)\b")
NOT = re.compile(r"(?i)\b(?:don['’]?t|do not|never|without|not)\s+(?:\w+\s+){0,2}(?:sav(?:e|ing)|export\w*)\b")
SMALL = re.compile(r"(?i)^(?:(?:it|this|that|the|my|a|an|all|file|files|document|sheet|table|slides?|presentation|picture|image|project|as|to|in|into|under|called|named|name|pdf|and|then|save|export|convert|of|on|both|here|there|please|desktop|documents|downloads|folder)\s+)+")
DEEP, MOST = 3, 6000                            # how far down a usual folder is looked, and at how many entries


def named(goal):
    """The files that are to be there in the end, by the words of the order: what stands behind "save", "export" or "convert"."""
    import onejob
    goal, out = str(goal or ""), []
    if NOT.search(goal):
        return []
    for deed in onejob.deeds(goal):             # "save the file, then move report.pdf": only the part that saves is held against its own file
        if not (m := KEEPS.search(deed)):
            continue
        rest = deed[m.end():]
        names = [x[1].strip() for x in NAME.finditer(rest)]
        # "convert notes.docx to notes.pdf": the first one is where it comes from. Not so in "export the drawing as a.svg and b.png"
        if m[0].casefold() in ("convert", "export") and len(names) > 1 and re.search(r"(?i)\b(?:to|as|into)\b", rest) and not re.search(r"(?i)\b(?:to|as|into)\b", names[0]):
            names = names[1:]
        for name in names:
            # he says a sentence and not a path, so words of it can stand before the name, and the end of the sentence before
            name = re.split(r"(?<=[^\W\d_]{3}[.!?])\s+(?=[A-Z])", name)[-1]
            parts = re.split(r"(?i)\b(?:as|called|named|to|into|under(?: the name)?)\s+(?=\S)", name)
            name = parts[-1] if len(parts) > 1 else SMALL.sub("", name)
            if name and name not in out:
                out.append(name)
    return out


def shorter(name):
    """The name as he may have meant it: "my budget.xlsx" can be budget.xlsx."""
    bits = name.split(" ")
    return [" ".join(bits[n:]) for n in range(len(bits))][:6] if not re.match(r"[A-Za-z]:[\\/]", name) else [name]


def usual():
    import system
    try:
        return [p for ps in system.places().values() for p in ps if os.path.isdir(p)]
    except OSError:
        return []


def beside(pid):
    """The folders that a program was told of when it was started."""
    out = []
    try:
        p = psutil.Process(pid)
        for a in p.cmdline()[1:]:
            a = a.strip('"')
            if re.match(r"[A-Za-z]:[\\/]", a):
                out.append(a if os.path.isdir(a) else os.path.dirname(a))
        out.append(p.cwd())
    except (psutil.Error, OSError):
        pass
    return [Path(x) for x in dict.fromkeys(out) if x and os.path.isdir(x) and not tidy_root(x)]


def tidy_root(folder):
    """The whole disk, or Windows' own folder: nobody looks through that."""
    p = Path(folder)
    return p == p.parent or p == Path(os.environ.get("SystemRoot", "C:/Windows")) or "program files" in str(p).casefold() or "system32" in str(p).casefold()


def lately(name):
    """Where Windows last saw a file of this name opened or saved."""
    link = Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Recent" / (name + ".lnk")
    if not link.is_file():
        return []
    try:
        import pythoncom
        from win32com.shell import shell
        item = pythoncom.CoCreateInstance(shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER, shell.IID_IShellLink)
        item.QueryInterface(pythoncom.IID_IPersistFile).Load(str(link))
        path = item.GetPath(0)[0]
        return [Path(path)] if path and os.path.isfile(path) else []
    except (ImportError, pythoncom.com_error, OSError):
        return []


def find(name, pids=(), folders=None, seconds=.6):
    """Every file of this name in the places where his files are, the newest first."""
    if re.match(r"[A-Za-z]:[\\/]", name):
        return [Path(name)] if os.path.isfile(name) else []
    want, tail = os.path.basename(name.replace("\\", "/")).casefold(), name.replace("\\", "/").casefold()
    out, end, left = lately(os.path.basename(name)), time.perf_counter() + seconds, MOST
    first = [x for pid in pids for x in beside(pid)]
    for top in dict.fromkeys([*(folders or ()), *first, *usual()]):
        level = [str(top)]
        for deep in range(DEEP):
            below = []
            for folder in level:
                if left <= 0 or time.perf_counter() > end:
                    break
                try:
                    with os.scandir(folder) as found:
                        for x in found:
                            left -= 1
                            if x.name.casefold() == want and x.is_file():
                                out.append(Path(x.path))
                            elif deep + 1 < DEEP and not x.name.startswith((".", "$", "node_modules", "__pycache__")) and x.is_dir(follow_symlinks=False):
                                below.append(x.path)
                except OSError:
                    continue
            level = below
    seen = {}
    for p in out:
        try:
            seen.setdefault(os.path.normcase(os.path.realpath(p)), (p.stat().st_mtime, p))
        except OSError:
            continue
    here = [x for x in sorted(seen.values(), key=lambda x: -x[0]) if "/" not in tail or str(x[1]).replace("\\", "/").casefold().endswith(tail)]
    return [p for _, p in here]


def ending(path):
    return Path(path).suffix.lstrip(".").casefold()


def words(path):
    """The text in a file, or None if nobody here can read this kind."""
    end = ending(path)
    if end in ZIPS:
        out = []
        with zipfile.ZipFile(path) as z:
            for part in z.namelist():
                if re.fullmatch(r"content\.xml|styles\.xml|word/(?:document|header\d*|footer\d*)\.xml|xl/(?:sharedStrings|workbook)\.xml|xl/worksheets/\w+\.xml|ppt/(?:slides|notesSlides|charts)/[^/]+\.xml|xl/charts/[^/]+\.xml", part):
                    out.append(plain(z.read(part)))
        return "\n".join(out)
    if end in TEXTS:
        raw = Path(path).read_bytes()[:4_000_000]
        code = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
        return raw.decode(code, "replace")
    return None


def plain(xml):
    """The words of a part, each paragraph and cell on a line of its own. A word can be cut into pieces inside a paragraph, so nothing is put between those."""
    out = []

    def walk(e):
        tag = e.tag.rpartition("}")[2] if isinstance(e.tag, str) else ""
        own = tag in ("p", "h", "si", "c", "table-cell", "tab", "br", "sheet", "title")
        out.append("\n" * own + (e.text or ""))
        if tag == "sheet":
            out.append(e.get("name") or "")
        if tag in ("table-cell", "table"):
            out.extend("\n" + v for k, v in e.items() if k.rpartition("}")[2] in ("value", "name", "date-value"))
        if tag == "s":                          # a run of spaces
            out.append(" ")
        for x in e:
            walk(x)
            out.append(x.tail or "")
        out.append("\n" * own)
    walk(ElementTree.fromstring(xml))
    return "".join(out)


def broken(path):
    """Why this file does not open again, or nothing."""
    end = ending(path)
    try:
        if not os.path.getsize(path):
            return "it is empty" if end not in TEXTS else ""
        if end in ZIPS or end == "zip":
            with zipfile.ZipFile(path) as z:
                if z.testzip():
                    return "it does not open again"
                main = next((x for x in z.namelist() if x in ("content.xml", "word/document.xml", "xl/workbook.xml", "ppt/presentation.xml")), None)
                if main:
                    ElementTree.fromstring(z.read(main))
                elif end not in ("epub", "zip"):
                    return "it does not open again"
        elif end == "pdf":
            with open(path, "rb") as f:
                if not f.read(1024).lstrip().startswith(b"%PDF"):
                    return "it is no PDF"
                f.seek(max(0, os.path.getsize(path) - 2048))
                if b"%%EOF" not in f.read():
                    return "it is not complete"
        elif end in PICTURES:
            from PIL import Image
            with Image.open(path) as im:
                im.verify()
        return ""
    except (OSError, zipfile.BadZipFile, ElementTree.ParseError, ValueError, SyntaxError, EOFError, RuntimeError):
        return "it does not open again"


flat = lambda t: re.sub(r"\s+", " ", str(t)).strip().casefold()
BOXES = re.compile(r"(?i)file name|dateiname|nom du fichier|nombre|name box|\b(?:search|find|replace|folder|address|location|path|zoom|size)\b")


def put_in(s):
    """The words that a step put into a sheet or a document. Each such step has read them back where they stand."""
    if s.get("do") == "cells" and s.get("put") is not None:
        put = s["put"] if isinstance(s["put"], list) else [s["put"]]
        return [str(v) for row in put for v in (row if isinstance(row, list) else [row]) if isinstance(v, (str, int, float)) and not isinstance(v, bool)]
    if s.get("do") == "cells" and isinstance(s.get("set"), dict):
        return [str(v) for v in s["set"].values() if isinstance(v, (str, int, float)) and not isinstance(v, bool)]
    if s.get("do") == "doc" and isinstance(s.get("row"), list):
        return [str(v) for v in s["row"]]
    if s.get("do") in ("cells", "doc"):
        return [t for t in (s.get("add"), s.get("to"), *(s.get("order") or ())) if isinstance(t, str)]
    return []


def written(me):
    """What was written for him in this request, as far as it can be read in a file: the last text of each box, what went into cells and paragraphs."""
    out = [text for (_, text, label) in getattr(me, "filled", {}).values() if not BOXES.search(str(label or ""))]
    for s in me.steps:
        if s.get("do") == "type":
            out.append(s.get("text"))
        out += put_in(s)
    lines = [x for t in out if isinstance(t, (str, int, float)) and not isinstance(t, bool) for x in str(t).splitlines()]
    # a formula stands in the file in the words of that program, a date in its numbers
    return [x for x in dict.fromkeys(map(flat, lines)) if len(x) > 2 and not x.startswith("=") and not re.fullmatch(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}|\d\d?:\d\d", x)]


def lacks(path, wants):
    """What should be in this file and is not."""
    try:
        has = words(path) if wants else None
    except (OSError, zipfile.BadZipFile, ElementTree.ParseError, RuntimeError):
        return []
    if has is None:
        return []
    has = flat(has)
    near = has.replace("’", "'").replace("“", '"').replace("”", '"').replace("–", "-").replace("—", "-")
    return [x for x in wants if x not in has and x.replace("’", "'").replace("“", '"').replace("”", '"').replace("–", "-").replace("—", "-") not in near]


def judge(paths, name, since, wants=()):
    """What is wrong with the file he asked for, or nothing."""
    base = os.path.basename(name.replace("\\", "/"))
    if not paths:
        return f"I cannot find {base} on the disk, so I cannot say that it is saved."
    new = [p for p in paths if p.stat().st_mtime >= since - 2]
    if not new:
        return f"{base} on the disk is still the old one. It was not saved."
    if why := broken(new[0]):
        return f"{base} was written, but {why}."
    gone = lacks(new[0], wants)
    if gone and 2 * len(gone) > len(wants):
        return f"{base} is on the disk, but it does not have {gone[0][:60]!r} in it."
    return ""


def gap(me, since):
    """Why "done" would be too much to say, or nothing. Only where he wanted a file kept, or where something was saved in a program that shows its name."""
    window, goal = me.window, me.goal or ""
    if window is not None and hasattr(window, "tap") or me.bars.barred({"save"}):
        return ""
    pids, wants = {s.pid for s in me.saves.values() if s.pid} | ({window.at.get("pid")} if window is not None else set()), None
    for name in named(goal):
        wants = written(me) if wants is None else wants
        paths = next(filter(None, (find(x, pids) for x in shorter(name))), [])
        if no := judge(paths, name, since, wants):
            return no
    if named(goal):
        return ""
    for s in me.saves.values():
        if s.page or s.state != "yes" or s.star or s.how == "the file" and s.text is not None:
            continue                            # an editor that marks what is not saved knows best, and a text was compared to the letter
        if name := shown(s):
            if no := judge([s.file] if isinstance(s.file, Path) else [Path(s.file)] if s.file else find(name, {s.pid}), name, since, written(me)):
                return no
    return ""


CLOSE_TOO = re.compile(r"(?i)(?:,|\band\b|\bthen\b)\s*(?:(?:and|then|also|please)\s+)*(?:close|quit|exit)\b(?!.*\b(?:tabs?|others?|all)\b)")
CHANGES = {"cells", "doc", "set", "type"}


def changes(step):
    """Does this step write something into a window? To read and to count do not."""
    return step.get("do") in CHANGES and not (step["do"] in ("cells", "doc") and any(step.get(k) is not None for k in ("read", "tally")))


def at(save):
    """Where the file of this saving is, if it was written by it."""
    paths = [Path(save.file)] if save.file else find(name, {save.pid}) if (name := shown(save)) else []
    return next((p for p in paths if p.is_file() and p.stat().st_mtime >= save.since - 2), None)


def shows(save, check):
    """Does the file that was just saved show what the brain wants to see? Cells and pages are painted, so the window cannot say it."""
    x = dict(shows=check) if isinstance(check, str) else check if isinstance(check, dict) else {}
    text = str(x.get("shows") or x.get("value") or "")
    if save.page or save.state != "yes" or len(flat(text)) < 2 or not (path := at(save)):
        return False
    try:
        has = words(path)
    except (OSError, zipfile.BadZipFile, ElementTree.ParseError, RuntimeError):
        return False
    return has is not None and (flat(text) in flat(has) or bool(re.fullmatch(r"[\d.,]+", text.strip())) and flat(text).replace(",", "") in flat(has))


def unsaved(me):
    """The files that this job opened itself and changed in their windows, and that still have the old text on the disk."""
    out = []
    for path, changed in (getattr(me, "fetched", None) or {}).items():
        try:
            if changed and os.stat(path).st_mtime < changed - .1:
                out.append(path)
        except OSError:
            continue
    return out


ALONE = re.compile(r"(?i)\bleave\b.{0,80}?\b(?:alone|untouched|unchanged|as (?:it|they) (?:is|are|was|were))\b|\b(?:don['\u2019]?t|do not|never|without) (?:\w+ ){0,2}?(?:touch|chang|modify|overwrit|alter)\w*|\bkeep\b.{0,60}?\b(?:original|unchanged|untouched|as (?:it|they) (?:is|are))\b")


def another(goal, name):
    """Is the file in front not the one he wants kept? "Save the summary as summary.docx and leave the invoices alone": the invoices may be in front, and nobody saves those."""
    if wanted := named(goal):
        return not any(name.casefold() in (x.casefold() for x in shorter(os.path.basename(w.replace("\\", "/")))) for w in wanted)
    return bool(ALONE.search(goal))


SHEETS, PAPERS, DECKS = {"xlsx", "ods", "csv", "xlsm"}, {"docx", "odt"}, {"pptx", "odp"}
# "Save it as Budget", "call it March costs": a name without an ending gets the one of the program
CALLED = re.compile(r"(?i)\b(?:save\b[^.;!?]{0,60}?\b(?:as|under)|(?:call|name|title) (?:it|this|that|the \w+)|(?:called|named|titled))\s+[\"\u201c]?([^\W_][\w&' -]{0,60}?)[\"\u201d]?(?=\s+(?:in|on|to|into|under|and|then|with|please)\b|\s*[.,;!?]|\s*$)")
PLACE = re.compile(r"(?i)\b(?:in|on|to|into|under)\s+(?:the |my |our )?(?:folder (?:called |named )?([\w &'-]{2,40}?)(?=\s*[.,;!?]|\s+and\b|\s*$)|([\w &'-]{2,40}?) folder\b|(desktop|documents|downloads))")


def wanted(goal):
    """The files that his order means, whether it says "save" or not: "put these into costs.xlsx", "make a table called budget.ods". Nothing when his words speak against saving."""
    import onejob
    import saves
    goal = str(goal or "")
    if saves.held(goal) or NOT.search(goal):
        return []
    return named(goal) or [x.partition(" ")[2] for x in onejob.named_files(goal) if x.startswith("write ")]


CHANGES_IT = re.compile(r"(?i)\b(?:updat|chang|correct|fix|mend|repair|adjust|amend|edit|revis|set|put|add|append|insert|enter|fill|write|type|note|record|mark|tick|replac|renam|sort|swap|mov|delet|remov|clear|cross|rais|lower|increas|decreas|reduc|round|complet|insert|bring|highlight)\w*\b")
IT_SHOULD = re.compile(r"(?i)\b(?:should|has to|have to|must|needs to|ought to|shall)\b(?! i\b)")
ONLY_FROM = re.compile(r"(?i)\b(?:from|using|like|as in|based on|according to|against|(?:compared?|agrees?|matches|same as) (?:to |with |in )?|with (?:the |all )?(?:\w+ ){1,2}(?:of|in|from)|look (?:at|in)|open|read|see|check|mail|send|attach|print|close|show me)\s+(?:the |my |our )?(?:file |sheet |workbook |document )?[\"'\u201c]?$")
IT_IS_ONE = r"(?:file|sheet|spreadsheet|workbook|table|document|doc|letter|list|deck|presentation)"


def changed(goal, path):
    """Does he say that this very file is to be changed: "update rooms_2024 so that Ann has room 5", "correct the rent in budget.ods"? By its name with or without the ending. One plain word is a name
    only with "file" or "sheet" beside it: the rent is a cell, and rent.xlsx may stand open by chance."""
    import onejob
    flat_ = lambda x: " ".join(re.sub(r"[_\-\u2013\s]+", " ", str(x)).split()).casefold()
    base = os.path.basename(str(path or "").replace("\\", "/"))
    whole, stem = flat_(base), flat_(os.path.splitext(base)[0])
    if len(stem) < 3 or re.fullmatch(r"(?:untitled|unnamed|book|document|sheet|presentation|new)(?: ?\d+)?", stem):
        return False
    alone = re.fullmatch(r"[^\W\d]+", stem)
    name = rf"(?<![\w.]){re.escape(whole)}(?!\w)" + (rf"|(?<![\w.]){re.escape(stem)}(?= {IT_IS_ONE}\b)|(?<=\bfile ){re.escape(stem)}(?![\w.])" if alone else rf"|(?<![\w.]){re.escape(stem)}(?!\w|\.\w)")
    for deed in onejob.deeds(goal):
        if ALONE.search(deed) or onejob.ASKS.match(deed):
            continue
        said = flat_(deed)
        for m in re.finditer(name, said):
            before = said[:m.start()]
            if re.search(r"^[^.;]*?\b(?:into|to|as) (?:a |the |my |our )?(?:new )?(?:file )?[\w -]*\.[a-z][a-z0-9]{1,4}\b", said[m.end():]):
                continue                        # "copy the numbers of rent.xlsx into plan.xlsx": that one is read
            taken = re.search(r"\b(?:remove|delete|take|cut|cross)\b[^.;]*\b(?:out of|from) (?:the |my |our )?$", before)
            if (taken or not ONLY_FROM.search(before)) and (CHANGES_IT.search(before) or IT_SHOULD.search(said) or re.search(r"^ up to date\b|^ (?:so|:)", said[m.end():]) and CHANGES_IT.search(said)):
                return True
    return False


def ordered(goal, path):
    """Does his order name this very file as the one that is to be changed?"""
    import saves
    name = os.path.basename(str(path or "")).casefold()
    if not name or saves.held(goal) or NOT.search(goal) or another(goal, name):
        return False
    return name in (os.path.basename(x.replace("\\", "/")).casefold() for x in wanted(goal)) or changed(goal, path)


def unkept(me, since, window):
    """What was put into this office window and is on no disk, though his order means a file: (words for him, words for the brain, the step that saves it), or nothing."""
    import saves
    goal, part = me.goal or "", getattr(getattr(me, "host", None), "office", None)
    if not part or not part.fits(window) or saves.held(goal):
        return None
    now = part.ask(window, lambda app: app and ("cells" if hasattr(app, "sheet") else "doc" if hasattr(app, "text") else "slides", str(app.on_disk() or "") if hasattr(app, "on_disk") else "", app.app), 1, True)
    if not isinstance(now, tuple):
        return None
    do, path, app = now
    if path:
        base = os.path.basename(path)
        if do == "slides" or os.path.getmtime(path) >= since - 2 or path in getattr(me, "kept_off", ()) or another(goal, base) or not (saves.requested(goal) or ordered(goal, path)):
            return None
        step = dict(do=do, save=True)
        return f"{base} on the disk is still the old one. It was not saved.", f"his order means the file {base}, and on the disk it is still the old one. Save it now with {json.dumps(step)}, and do what else he asked", step
    ends = SHEETS if do == "cells" else PAPERS if do == "doc" else DECKS
    names = [x for x in wanted(goal) if ending(x) in ends]
    if not names and saves.requested(goal) | bool(CALLED.search(goal)) and (m := CALLED.search(goal)) and not ending(m[1]):
        names = [f"{m[1].strip()}.{dict(cells=('ods', 'xlsx'), doc=('odt', 'docx'), slides=('odp', 'pptx'))[do][app in ('Excel', 'Word', 'PowerPoint')]}"]
    names = [x for x in names if not any(p.stat().st_mtime >= since - 2 for p in find(x, {window.at.get("pid")}))]
    if not names and not (saves.requested(goal) and not wanted(goal)):
        return None
    folder = (m := PLACE.search(goal)) and next(filter(None, m.groups()))
    step = dict(do="write", file=names[0] if names else "", **({"in": folder.strip()} if folder else {}))
    return (f"{names[0] if names else 'What I filled in'} is only on the screen. It was not saved.",
            f"what you put into this window is only on the screen and in no file yet, and his order means a file. Write {json.dumps(step if names else dict(step, file='a fitting name with its ending'), ensure_ascii=False)} now, with \"in\" for the folder he named, and do what else he asked", step if names else None)


def owed(me, since):
    """What he asked for beside the change and nobody has done: the change is only on the screen, or the document is still open. Gives (words for him, words for the brain), or nothing."""
    gap = missing(me, since)
    return gap and gap[:2]


def missing(me, since):
    """The same, with the step that would do it where there is one."""
    import native
    import saves
    window, goal = me.window, me.goal or ""
    if me.guest or me.bars.barred({"save"}):
        return None
    if (left := [p for p in unsaved(me) if p not in getattr(me, "kept_off", ())]) and not saves.held(goal):
        names = " and ".join(os.path.basename(p) for p in left)
        return f"{names} {'is' if len(left) == 1 else 'are'} changed in the window, but not saved.", (f"you opened and changed {names} for this job, and the disk still has the old " +
                f"{'one' if len(left) == 1 else 'ones'}. Bring each to the front and save it there with \"save\":true, and do what else he asked"), None
    if window is None or hasattr(window, "tap") or not any(changes(s) for s in me.steps):
        return None
    name = of_title(native.title(window.at["window_id"]))
    if not (done := any(s.get("do") in ("write", "pick") for s in me.steps)) and not me.saves and (gap := unkept(me, since, window)):
        return gap
    if not name or another(goal, name):
        return None
    # A press that saves is followed by its own part, see saves.py
    if saves.requested(goal) and not me.saves and not done:
        paths = find(name, {window.at.get("pid")})
        if paths and not any(p.stat().st_mtime >= since - 2 for p in paths):
            return f"{name} on the disk is still the old one. It was not saved.", f"he also asked to save it, and {name} on the disk is still the old one. Save it now with ctrl+s, and do what else he asked", None
    if CLOSE_TOO.search(goal) and native.u.IsWindowVisible(native.w.HWND(window.at["window_id"])):
        return f"{name} is still open.", f"he also asked to close it, and {name} is still open. Close that window now", None
    return None


def left_open(me):
    """What he hears at the end when his own words kept a changed file from being saved."""
    import saves
    left = [] if me.guest else unsaved(me)
    if not (me.bars.barred({"save"}) or saves.held(me.goal or "")):
        left = [p for p in left if p in getattr(me, "kept_off", ())]
    if not left:
        return ""
    names = " and ".join(os.path.basename(p) for p in left)
    return f"I did not save {names}: the change is only in the window."


def shown(save):
    """The file a window names in its title."""
    import native
    return of_title(native.title(save.top) or save.title)


def of_title(title):
    return next((x.strip(" *●•") for x in re.split(r"\s+[-–—|]\s+", title) if re.fullmatch(rf"(?i)[^\\/:*?\"<>|]+\.(?:{ENDS})", x.strip(" *●•"))), None)
