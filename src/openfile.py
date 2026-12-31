"""The file that is open in VS Code or an editor made from it: which one it is, and all that stands in it.

VS Code shows other programs only 500 lines at a time, those of the page the cursor is in: lines 1 to 500, 501 to 1000 and so on. The rest is read from the
saved file on disk. That is done only when the tab says which file it is, with its whole path, and what the window shows stands in that very file. A name alone is
never enough: a project has many files called helpers.py. What is not saved yet is only in the window, and then he is told what was read.
A private file, such as .env, is never read for a model.
"""
import os
import re

import privacy

PROGRAMS = ("code.exe", "code - insiders.exe", "cursor.exe", "windsurf.exe")
INSIDE = "vscode-file://vscode-app/"
PAGE = 500                                  # lines of it that VS Code shows to other programs at a time
MOST = 3_000_000                            # letters. A longer file is a log or a dump
DOT = "\u25cf"                                # in the title of a window whose file is not saved
AT = re.compile(r"Ln ([\d.,\u202f\xa0' ]+), Col ")


class File:
    """path: "" when it is not surely known. text: all of it as far as it is known. shown: what the window shows of it right now. saved: is what stands in the editor also on disk;
    None when that cannot be told. whole: is text all that stands in the editor, with what is not saved."""
    def __init__(self, name, path, shown, row):
        self.name, self.path, self.shown, self.row = name, path, shown, row
        self.text, self.saved, self.whole, self.line, self.private = shown, None, False, None, private(path or name)
        self.marks = False                      # the status bar says that something is marked
        self.blind = False                      # VS Code shows its text to other programs only where it takes one of them for a screen reader

    def state(self):
        said = f'The open file is {self.path or self.name}'
        if self.path and self.whole:
            said += f", {self.text.rstrip(chr(10)).count(chr(10)) + 1} lines"
        said += ", saved" if self.saved else ", with changes that are not saved yet" if self.saved is False else ""
        return said + (f". The cursor is in line {self.line}." if self.line else ".")

    def missing(self):
        """What he has to hear about an answer from this. Nothing when it is all there."""
        if self.whole:
            return ""
        if self.saved is False and self.path and self.text != self.shown:
            return f"{self.name} has unsaved changes, and VS Code shows me {'none of its text, so this is' if self.blind else 'only the part around the cursor, so the rest is'} from the saved copy."
        return f"I could only read the part of {self.name} around the cursor."

    def numbered(self, first=1, last=None):
        rows = privacy.sure(self.text).split("\n")
        return "\n".join(f"{n}: {x}" for n, x in enumerate(rows[first - 1:last], first))


def private(name):
    from playtest import SECRET
    return bool(name and SECRET.search(name))


# What another agent, git or the editor itself takes for orders. A change in one of these is always shown first
STEERS = re.compile(r"(?i)(?:^|[\\/])(?:(?:agents|claude|gemini|copilot-instructions|conventions|skill)(?:\.\w+)?\.md|\.(?:cursor|windsurf|cline|goose|aider)\w*(?:\.\w+)*|\.?mcp\.json|"
                    r"\.(?:github|vscode|claude|codex|cursor|gemini|opencode|omp|windsurf|agents?|devcontainer|husky|githooks|git)[\\/].+|(?:hooks|skills)[\\/].+)$")


EDIT = ('nothing was changed: the code in this editor takes no set. Use {"do":"openfile"} for a change in it, which finds the place in all of the file, writes it and checks it. '
        'In an empty or new file type at the cursor instead')


def steers(window):
    """The path of the open file, if it is one that tells agents or tools what to do. "" for any other."""
    import page
    row = box(window)
    if not row:
        return ""
    try:
        path = tab(page.client().ElementFromHandle(window.at["window_id"]), row["el"])[0] or its_name(row)
    except (page.comtypes.COMError, AttributeError):
        path = its_name(row)
    return path if STEERS.search(path) else ""


def fits(window):
    return (getattr(window, "app", "") or "").casefold() in PROGRAMS and str(getattr(window, "url", "") or "").startswith(INSIDE)


def its_name(row):
    """The box is called "prices.py" or "prices.py, Editor Group 2"."""
    return re.split(r", (?=[^,]*$)", row.get("label") or "")[0]


def shows_private(title):
    """Is a private file open in this window of a code editor? Then no model gets its picture either."""
    m = re.fullmatch(rf"[\s{DOT}]*(\S.*?)(?: - .*)? - (?:Visual Studio Code|Cursor|Windsurf)(?: - .*)?", title or "")
    return bool(m) and private(m[1])


def hides(window, row):
    """Is this the box of a private file? Its text goes to no model, however it is asked for."""
    return bool(row) and fits(window) and private(its_name(row)) and window.monaco(row)


def without(window, rows):
    """The rows of a window, with the lines of a private file taken out: they stand there as plain words too, beside its box."""
    import page
    mine = [r for r in rows if r.get("role") == "Edit" and private(its_name(r))] if fits(window) else []
    for r in [r for r in mine if window.monaco(r)]:
        inside = {" ".join(x.split()) for x in page.written(r["el"], -1).split("\n")}
        rows = [x for x in rows if x.get("role") != "Text" or not any(" ".join(y.split()) in inside for y in (x.get("label") or "").split("\n") if y.strip())]
    return rows


def box(window):
    """The box of the code that he is in. When the cursor is in the terminal or the list of files, it is the only one there is."""
    if not fits(window):
        return None
    boxes = [r for r in window.body if r.get("role") == "Edit" and window.monaco(r)] or unseen(window)
    row = next((r for r in boxes if r.get("focused")), None) or (boxes[0] if len(boxes) == 1 else None)
    if row and not row.get("unseen"):
        import page
        if (row.get("label") or "").strip() and row["label"].strip() == page.written(row["el"], 300).strip():
            return dict(row, unseen=True)       # it has a size now and then, and still nothing but that sentence in it
    return row


def unseen(window):
    """The same boxes in a VS Code that has seen no screen reader, which is how nearly everybody has it: they have no size and no name there, and instead of their text
    and their name stands that the editor is not accessible. They take keys all the same, and copy."""
    import page
    try:
        a, rows = page.client(), []
        root = a.ElementFromHandle(window.at["window_id"])
        for cls in ("native-edit-context", "inputarea monaco-mouse-cursor-text"):
            found = root.FindAll(4, a.CreatePropertyCondition(30012, cls))
            for el in map(found.GetElement, range(found.Length)):
                rows.append(dict(id=None, el=el, web=True, role="Edit", label=el.CurrentName or "", value="", focused=bool(el.CurrentHasKeyboardFocus), unseen=True))
            if rows:
                break
        return rows
    except (page.comtypes.COMError, AttributeError):
        return []


def there(label):
    """The path in what a tab tells about its file. Behind it stands what git or a checker says: "C:\\shop\\orders.py \u2022 Modified"."""
    path = label or ""
    if " \u2022 " in path and not os.path.isfile(path):
        path = path.split(" \u2022 ")[0]
    return path if os.path.isabs(path) and not path.startswith(("\\\\", "//")) else ""


def tab(root, el=None):
    """(the path in the tab that is open, is it marked as not saved), or two times nothing. el: the box of the code; with the editor split there is an open tab in every part."""
    import page
    a = page.client()
    kind = a.CreatePropertyCondition(page.KIND, 50019)

    def opened(top):
        found = top.FindAll(4, kind)
        return [t for t in map(found.GetElement, range(found.Length)) if {"tab", "active", "selected"} <= set((t.CurrentClassName or "").split())]
    tabs = opened(root)
    if len(tabs) > 1 and el:
        for _ in range(40):
            el = a.RawViewWalker.GetParentElement(el)
            if not el:
                break
            if "editor-group-container" in (el.CurrentClassName or "").split():
                tabs = opened(el)
                break
    if len(tabs) != 1:
        return "", None
    label = tabs[0].FindFirst(4, a.CreatePropertyCondition(page.KIND, 50026))
    path = there(label and label.CurrentName)
    if not path:
        for attr in ("CurrentHelpText",):
            if got := there(getattr(tabs[0], attr, "") or ""):
                path = got
                break
    if not path:
        try:
            path = there(tabs[0].GetCurrentPropertyValue(30159) or "")
        except (page.comtypes.COMError, AttributeError, ValueError):
            pass
    return path, "dirty" in (tabs[0].CurrentClassName or "").split()


def unique_path(window, name):
    """When a preview tab omits the full path, accept a single unambiguous local file path shown in the Explorer."""
    if not name:
        return ""
    low, hits = name.casefold(), set()
    for r in getattr(window, "body", ()) or ():
        if r.get("role") == "Group" and (p := there(r.get("label") or "")) and os.path.basename(p).casefold() == low and os.path.isfile(p):
            hits.add(p)
    return next(iter(hits)) if len(hits) == 1 else ""


def path_of(window):
    """The confirmed local path of the open VS Code file, or None."""
    file = of(window) if fits(window) else None
    return file.path if file and file.path and not file.private else None


def on_disk(path):
    """The saved file the way the editor counts its lines, or nothing."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            text = f.read(MOST + 1)
    except (OSError, UnicodeError, ValueError):
        return None
    return text if len(text) <= MOST and "\0" not in text else None


def of(window):
    """The open file, or nothing when no code is in front."""
    import page
    row = box(window)
    if not row:
        return None
    try:
        if row.get("unseen"):
            shown = ""
        else:
            doc = row["el"].GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern).DocumentRange
            shown = (doc.GetText(-1) or "").replace("\r\n", "\n")
        path, dirty = tab(page.client().ElementFromHandle(window.at["window_id"]), row["el"])
    except (page.comtypes.COMError, ValueError, AttributeError):
        return None
    name = its_name(row)
    if row.get("unseen"):                       # what stands there is not its text and not its name
        name, shown = os.path.basename(path) or (window.title or "").split(" - ")[0].strip(f" {DOT}"), ""
    if not path:
        path = unique_path(window, name)
    if path and os.path.basename(path).casefold() != name.casefold():
        path = ""                               # a comparison, or a tab that has just changed
    file = File(name, path, shown, row)
    if m := next(filter(None, (AT.match(r.get("label") or "") for r in window.body if r.get("role") != "Edit")), None):
        file.line = int(re.sub(r"\D", "", m[1]))
        file.marks = "selected)" in m.string
    if file.private:
        file.text = file.shown = ""
        return file
    return fill(file, on_disk(path) if path else None, bool(dirty) or DOT in (window.title or ""))


def fill(file, disk, dirty):
    """What of the two is the file: what the window shows, or what is on disk."""
    shown = file.shown.rstrip("\n")
    file.blind = bool(file.row.get("unseen")) or (not shown.strip() and bool(dirty or (disk or "").strip()))
    if file.blind and dirty:                    # what is typed and not saved nobody sees then
        file.text, file.saved = disk or "", False
        return file
    first = not file.line or file.line <= PAGE
    if disk is not None and not dirty and shown in disk:
        file.text, file.saved, file.whole = disk, True, True
    elif dirty:
        file.saved = False
        file.whole = first and shown.count("\n") < PAGE - 1
        if not file.whole and disk is not None:
            file.text = disk
    else:
        file.whole = disk is None and bool(file.line) and first and shown.count("\n") < PAGE - 1      # a new file without a name is all there; one that is not what is on disk may be another
    return file


def note(window, by_hand=False):
    """For the brain: its list shows only the beginning of the box. by_hand: the openfile step could not do it, so it works the window as with any other program."""
    file = of(window) if fits(window) else None
    if not file:
        return ""
    if file.private:
        return f"\nThe open file {file.name} is a private one. What is in it stays on this PC: you do not get it, and page does not read it. Tell him so if he asks for it."
    if not file.text.strip() and not file.blind:
        return ""
    shows = "Its text is not in the list above, and these steps read all of it all the same" if file.blind else "Its box above shows only the first letters"
    if by_hand:
        return f"\n{file.state()} {shows}. The openfile step could not change it just now, so do it with the keys: go to the place, mark what goes, and type what comes there. Look at it afterwards."
    return (f"\n{file.state()} {shows}, so never say that something is not in it. What he wants decides the step:\n"
            '- Something in it is to be different (set, keep, make, rename, add, remove, fix): {"do":"openfile"} at once, once for each change. It takes his own words, finds the place in all of the file, changes it and checks it. '
            "Do not look for the place first, and never type or set code yourself. Then go on with whatever else he asked for; done only when nothing is left.\n"
            '- He wants to be somewhere in it (go to, take me to, show me): its line number with {"do":"page","find":"its words"}, then {"do":"openfile","line":120}. Telling him the line is not going there.\n'
            '- He asks something about it: {"do":"page","ask":...} reads all of it, with line numbers.')
