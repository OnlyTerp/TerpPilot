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
        self.off = False                    # does VS Code show other programs nothing of it? That is so until its screen reader mode is on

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
        if self.off:
            return f"{self.name} has unsaved changes that VS Code does not show me, so this is from the saved copy."
        if self.saved is False and self.path and self.text != self.shown:
            return f"{self.name} has unsaved changes, and VS Code shows me only the part around the cursor, so the rest is from the saved copy."
        return f"I could only read the part of {self.name} around the cursor."

    def numbered(self, first=1, last=None):
        rows = privacy.sure(self.text).split("\n")
        return "\n".join(f"{n}: {x}" for n, x in enumerate(rows[first - 1:last], first))


def private(name):
    from playtest import SECRET
    return bool(name and SECRET.search(name))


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
    boxes = [r for r in window.body if r.get("role") == "Edit" and window.monaco(r)]
    return next((r for r in boxes if r.get("focused")), None) or (boxes[0] if len(boxes) == 1 else None)


def problem(window):
    """The highlighted diagnostic in VS Code's Problems tree. Its file group, not the error text, supplies the path."""
    if not fits(window):
        return
    path = ""
    for row in window.body:
        if row.get("role") == "Group":
            path = there(row.get("label"))
        if row.get("focused") and row.get("role") == "TreeItem":
            if match := re.fullmatch(r"(?:Error|Warning): .+ at line ([1-9]\d{0,6}) and character \d+\..*", row.get("label") or ""):
                return path, int(match[1])


def raw_editor(root, client):
    """Monaco's one-line input may be outside the visible page, but still in the window's UI Automation tree."""
    import page
    fields = root.FindAll(4, client.CreatePropertyCondition(page.KIND, 50004))
    matches = [el for el in map(fields.GetElement, range(fields.Length))
               if el.CurrentClassName in ("native-edit-context", "inputarea monaco-mouse-cursor-text")]
    if len(matches) == 1 and not matches[0].CurrentIsPassword:
        return dict(el=matches[0], id=None, label=matches[0].CurrentName, role="Edit")


def there(label):
    """The path in what a tab tells about its file. Behind it stands what git or a checker says: "C:\\shop\\orders.py \u2022 Modified"."""
    path = label or ""
    if " \u2022 " in path and not os.path.isfile(path):
        path = path.split(" \u2022 ")[0]
    return path if os.path.isabs(path) and not path.startswith(("\\\\", "//")) else ""


def tab(root, el, client, title):
    """(the path in the tab that is open, is it marked as not saved), or two times nothing. el: the box of the code; with the editor split there is an open tab in every part."""
    import page
    kind = client.CreatePropertyCondition(page.KIND, 50019)

    def opened(top):
        found = top.FindAll(4, kind)
        return [t for t in map(found.GetElement, range(found.Length)) if {"tab", "active", "selected"} <= set((t.CurrentClassName or "").split())]
    tabs = opened(root)
    def identify(tab):
        label = tab.FindFirst(4, client.CreatePropertyCondition(page.KIND, 50026))
        return there(label and label.CurrentName), "dirty" in (tab.CurrentClassName or "").split()

    if len(tabs) > 1 and el:
        if el.CurrentIsPassword or el.CurrentClassName not in ('native-edit-context', 'inputarea monaco-mouse-cursor-text'):
            return "", None
        name = (el.CurrentName or '').partition(',')[0]
        caption = title.removeprefix('Antigravity IDE - ').lstrip('●*• ')
        if not re.match(re.escape(name) + r'\s[-—–]\s', caption):
            return "", None
        walker = getattr(client, 'RawViewWalker', None)
        if walker:
            for _ in range(40):
                el = walker.GetParentElement(el)
                if not el:
                    break
                if "editor-group-container" in (el.CurrentClassName or "").split():
                    tabs = opened(el)
                    break
        matches = [item for item in map(identify, tabs) if os.path.basename(item[0]) == name]
        return matches[0] if len(matches) == 1 else ("", None)
    return identify(tabs[0]) if len(tabs) == 1 else ("", None)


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
        doc = row["el"].GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern).DocumentRange
        shown = (doc.GetText(-1) or "").replace("\r\n", "\n")
        client = page.client()
        path, dirty = tab(client.ElementFromHandle(window.at["window_id"]), row["el"], client, window.title or "")
    except (page.comtypes.COMError, ValueError, AttributeError):
        return None
    name, head = its_name(row), re.split(r"\s[-\u2013\u2014]\s", (window.title or "").lstrip(DOT + "* "))[0]
    off = bool(path) and os.path.basename(path).casefold() == head.casefold() != name.casefold() and "\n" not in shown.strip()          # the box says instead how to switch it on
    if off:
        name, shown = os.path.basename(path), ""
    if path and os.path.basename(path).casefold() != name.casefold():
        path = ""                               # a comparison, or a tab that has just changed
    file = File(name, path, shown, row)
    file.off = off
    if m := next(filter(None, (AT.match(r.get("label") or "") for r in window.body if r.get("role") != "Edit")), None):
        file.line = int(re.sub(r"\D", "", m[1]))
    if file.private:
        file.text = file.shown = ""
        return file
    return fill(file, on_disk(path) if path else None, bool(dirty) or DOT in (window.title or ""))


def fill(file, disk, dirty):
    """What of the two is the file: what the window shows, or what is on disk."""
    shown = file.shown.rstrip("\n")
    if file.off:
        file.text, file.saved, file.whole = disk or "", not dirty, disk is not None and not dirty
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


def note(window):
    """For the brain: its list shows only the beginning of the box."""
    file = of(window) if fits(window) else None
    if not file:
        return ""
    if file.private:
        return f"\nThe open file {file.name} is a private one. What is in it stays on this PC: you do not get it, and page does not read it. Tell him so if he asks for it."
    if not (file.shown.strip() or file.off and file.text):
        return ""
    if file.off and not (file.whole and file.saved and len(file.text) <= 48000):
        return (f"\n{file.state()} VS Code hides its text from other programs, but it can be read all the same: "
                '{"do":"page","ask":...} reads all of it, with line numbers. To a place in it: {"do":"openfile","line":120}. Never tell him that you cannot see it.')
    return (f"\n{file.state()} Its box above need not show its text. What he wants decides the step, even when the Problems panel has the cursor:\n"
            '- Something in it is to be different (set, keep, make, rename, add, remove, fix): {"do":"openfile"} at once, once for each change, then done. It takes his own words, finds the place in all of the file, changes it and checks it. '
            "Do not look for the place first, and never type or set code yourself.\n"
            '- He wants to be somewhere in it (go to, take me to, show me): its line number with {"do":"page","find":"its words"}, then {"do":"openfile","line":120}. Telling him the line is not going there.\n'
            '- He asks something about it: {"do":"page","ask":...} reads all of it, with line numbers.')
