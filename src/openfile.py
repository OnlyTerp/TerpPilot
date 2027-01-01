"""The file that is open in VS Code or an editor made from it: which one it is, and all that stands in it.

VS Code shows other programs only 500 lines at a time, those of the page the cursor is in: lines 1 to 500, 501 to 1000 and so on. The rest is read from the
saved file on disk. That is done only when the tab says which file it is, with its whole path, and what the window shows stands in that very file. A name alone is
never enough: a project has many files called helpers.py. What is not saved yet is only in the window, and then he is told what was read.
A private file, such as .env, is never read for a model.

As it is installed, without its mode for screen readers, VS Code shows other programs none of the code, and its box is not even called after the file. Which file
it is then says the tab of the very group of editors that the box stands in, together with the title. Its text comes from the disk, or by copying all of it.
"""
import os
import re

import codeapps
import privacy
import small

INSIDE = "vscode-file://vscode-app/"
PAGE = 500                                  # lines of it that VS Code shows to other programs at a time
MOST = 3_000_000                            # letters. A longer file is a log or a dump
BOXES = ('native-edit-context', 'inputarea monaco-mouse-cursor-text')

EDIT = ('nothing was changed: the code in this editor takes no set. Use {"do":"openfile"} for a change in it, which finds the place in all of the file, writes it and checks it. '
        'In an empty or new file type at the cursor instead')
INNER = re.compile(r"(?i)chat|notebook|diff|merge|zone|output|repl|comment|interactive|peek")     # an editor in the editor: not the file
DOT = "\u25cf"                                # in the title of a window whose file is not saved
AT = re.compile(r"Ln ([\d.,\u202f\xa0' ]+), Col ")


class File:
    """path: "" when it is not surely known. text: all of it as far as it is known. shown: what the window shows of it right now. saved: is what stands in the editor also on disk;
    None when that cannot be told. whole: is text all that stands in the editor, with what is not saved."""
    def __init__(self, name, path, shown, row):
        self.name, self.path, self.shown, self.row = name, path, shown, row
        self.language = os.path.splitext(path or name)[1][1:].casefold()
        self.selection, self.silent = '', False         # silent: the window shows nothing of the code
        self.text, self.saved, self.whole, self.line, self.private = shown, None, False, None, private(path or name)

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
            return f"{self.name} has unsaved changes, and VS Code shows me only the part around the cursor, so the rest is from the saved copy."
        return f"I could only read the part of {self.name} around the cursor."

    def numbered(self, first=1, last=None):
        rows = privacy.sure(self.text).split("\n")
        return "\n".join(f"{n}: {x}" for n, x in enumerate(rows[first - 1:last], first))


# termflow.PRIVATE, but .env as a whole word (and .envrc with it): "settings.environment.ts" is no secret file.
PRIVATE_FILE = re.compile(r'(?i)secret|passw(?:or)?d|passphrase|credential|token|api[-_ ]?key|private[-_ ]?key|access[-_ ]?key|'
                          r'\.env(?:rc)?(?!\w)|\.ssh|\.aws|id_(?:rsa|dsa|ed25519|ecdsa)|\.netrc|\.npmrc|\.pypirc|\.git(?:/|\\|$)|\.(?:pem|key|pfx|p12|kdbx|jks|crt|cer|ovpn|der|keystore|gpg|ppk)\b')


def private(name):
    from playtest import SECRET
    # Example files are deliberately readable; a private directory anywhere above one is not.
    public = re.sub(r'(?i)(^|[/\\])\.env\.(?:example|sample|template)$', r'\1', name or '')
    return bool(SECRET.search(name or '') or PRIVATE_FILE.search(public))


def fits(window):
    return codeapps.workbench(getattr(window, "app", "") or "", getattr(window, "url", ""))


def its_name(row):
    """The box is called "prices.py" or "prices.py, Editor Group 2"."""
    return re.split(r", (?=[^,]*$)", row.get("label") or "")[0]


# A part that is this by itself is a private file, wherever it stands in the title: nobody calls a project folder ".env" or "id_rsa".
# A folder can well be called like a word, "secrets" or "passwords", so those count only where the file name starts.
NAMED = re.compile(r"(?i)\.env(?:rc)?(?!\w)(?!\.(?:example|sample|template))|\.ssh|\.aws|id_(?:rsa|dsa|ed25519|ecdsa)|\.netrc|\.npmrc|\.pypirc|\.git(?:/|\\|$)|\.(?:pem|key|pfx|p12|kdbx|jks|crt|cer|ovpn|der|keystore|gpg|ppk)\b")


def parts_of(text):
    """The pieces of a title around its " - ", without the marks for unsaved changes."""
    return [x.strip("* " + DOT) for x in str(text or "").split(" - ")]


def beginnings(parts):
    """Every start of the parts that could be the file name: a file can itself have " - " in its name, so the cut is never after the first part.
    The last part is the project folder, and the whole of it is not a beginning either."""
    return [" - ".join(parts[:n]) for n in range(1, len(parts))] or parts[:1]


def private_part(parts):
    """Is one of them itself the name of a private file? Then it is the file however deep it stands: "app - .env" is no app in a folder called .env."""
    return any(NAMED.search(x) for x in parts)


def shows_private(title):
    """Is a private file open in this window of a code editor? Then no model gets its picture either."""
    if m := re.search(rf"[\s{DOT}]*(\S.*)\s+- (?:Notepad\+\+|Microsoft Visual Studio)(?: - .*)?$", title or ""):
        parts = parts_of(m[1])
        return any(private(x) for x in beginnings(parts)) or private_part(parts)
    if (title or "").startswith("Antigravity IDE - "):
        parts = parts_of((title or "").split(" - ", 1)[1])
        return any(private(x) for x in beginnings(parts)) or private_part(parts)
    m = re.fullmatch(rf"[\s{DOT}]*(\S.*)(?: - .*)? - (?:Visual Studio Code|Cursor|Grok Build|Windsurf|Antigravity(?: IDE)?|VSCodium)(?: - .*)?", title or "")
    return bool(m) and (any(private(x) for x in beginnings(parts_of(m[1]))) or private_part(parts_of(m[1])))


def unsaved(window):
    """Disk operations must also respect changes in an inactive tab."""
    if re.search(r'[●•]|^\*', getattr(window, 'title', '') or ''):
        return True
    return fits(window) and any(
        row.get('role') == 'TabItem' and 'dirty' in (getattr(row.get('el'), 'CurrentClassName', '') or '').split()
        for row in getattr(window, 'body', ()))


def protected(window):
    """A second editor group can contain private text even with a public tab in focus."""
    return shows_private(getattr(window, "title", "")) or (fits(window) and any(
        hides(window, row) if row.get("role") == "Edit" else row.get("role") == "TabItem" and opened(row.get("el")) and private((row.get("label") or "").split(",")[0])
        for row in getattr(window, "body", ())))


def dictated(goal, text):
    """A cursor insertion, not permission to generate a change. Match the current order, never earlier dialogue or words from the screen."""
    if not text or re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', text):
        return False
    command = re.match(r'(?i)^(?:please |(?:could|can|would) you )?(?:type|write|insert|paste)(?: (?:this|the following)(?: (?:line|text|code))?:|:)?(?: |\r?\n)', goal)
    if not command:
        return False
    rest = goal[command.end():]
    for suffix in ('', ' here', ' at the cursor'):
        if suffix and not rest.lower().endswith(suffix):
            continue
        value = rest[:len(rest) - len(suffix)]
        if value == text or len(value) == len(text) + 2 and value[0] + value[-1] in ('""', "''", '“”', '``') and value[1:-1] == text:
            return True
    # "Write a print hello line" supplies the string; only the syntax of the print call may come from the planner.
    line = re.fullmatch(r'(?i)(?:a )?print ([\w .!?,:-]+) line', rest)
    return bool(line and any(text in (f'print("{s}")', f"print('{s}')") for s in (line[1], line[1].capitalize())))


def place(window):
    """The path of the open file, or only its name if the tab tells no path."""
    import page
    row = box(window)
    try:
        path = row and tab(page.client().ElementFromHandle(window.at["window_id"]), row["el"], page.client(), window.title)[0]
    except (page.comtypes.COMError, ValueError, AttributeError, KeyError):
        path = ""
    return path or (window.title or "").removeprefix("Antigravity IDE - ").partition(" - ")[0].strip(f" *{DOT}")


def blank(window):
    """Is this a new or empty file in VS Code? Then there is no place in it for the reviewed change to find, and what he orders is typed at the cursor, after a card that shows all of it."""
    if not fits(window) or DOT in (window.title or ""):
        return False                            # with anything in it that is not saved, it is marked
    path = place(window)
    disk = on_disk(path) if os.path.isabs(path) else None
    return bool(re.fullmatch(r"Untitled-\d+", path)) or disk is not None and not disk.strip()


def script_input(window, step):
    """Do not let a generic planner paste or type past the reviewed editor writer."""
    app = (getattr(window, "app", "") or "").casefold()
    if app.startswith("godot"):
        return bool(re.search(r"(?i)\.(?:gd|cs)\b", window.title))
    if app not in codeapps.APPS:
        return False
    if app in codeapps.MONACO:
        if not fits(window):
            return False
        target = getattr(window, "rows", {}).get(step.get("id")) or window.cursor()
        if target:
            return window.monaco(target)
        if unlisted(window):
            return True
    from bugmate import PROJECT_SOURCE
    title = window.title.removeprefix("Antigravity IDE - ").partition(" - ")[0].rstrip("* ")
    return os.path.splitext(title)[1].casefold() in PROJECT_SOURCE


def hides(window, row):
    """Is this the box of a private file? Its text goes to no model, however it is asked for."""
    return bool(row) and fits(window) and private(its_name(row)) and window.monaco(row)


def without(window, rows):
    """The rows of a window, with the lines of a private file taken out: they stand there as plain words too, beside its box."""
    import page
    mine = [r for r in rows if r.get("role") == "Edit" and private(its_name(r))] if fits(window) else []
    for r in [r for r in mine if window.monaco(r)]:
        r["value"] = ""
        inside = {" ".join(x.split()) for x in page.written(r["el"], -1).split("\n")}
        rows = [x for x in rows if x.get("role") != "Text" or not any(" ".join(y.split()) in inside for y in (x.get("label") or "").split("\n") if y.strip())]
    return rows


def box(window):
    """The box of the code that he is in. When the cursor is in the terminal or the list of files, it is the only one there is."""
    if not fits(window):
        return None
    boxes = [r for r in window.body if r.get("role") == "Edit" and window.monaco(r)]
    return next((r for r in boxes if r.get("focused")), None) or unlisted(window) or (boxes[0] if len(boxes) == 1 else None)


def unlisted(window):
    """Without the mode for screen readers the box of the code is a point on the screen, so it is on no list of what the window shows. The keyboard is in it all the same."""
    import page
    if not (getattr(window, "at", None) or {}).get("window_id") or any(r.get("focused") for r in window.body):
        return None
    try:
        client = page.client()
        el = client.ElementFromHandle(window.at["window_id"]).FindFirst(4, client.CreatePropertyCondition(page.FOCUS, True))
        if el and not el.CurrentIsPassword and el.CurrentClassName in BOXES:
            return dict(role="Edit", label=el.CurrentName or "", el=el, id=None, value="", focused=True, unseen=el.CurrentClassName == 'native-edit-context')
    except (page.comtypes.COMError, ValueError, AttributeError):
        pass


def there(label):
    """The path in what a tab tells about its file. Behind it stands what git or a checker says: "C:\\shop\\orders.py \u2022 Modified"."""
    path = label or ""
    if " \u2022 " in path and not os.path.isfile(path):
        path = path.split(" \u2022 ")[0]
    return path if os.path.isabs(path) and not path.startswith(("\\\\", "//")) else ""


def opened(tab):
    return {"tab", "active", "selected"} <= set((getattr(tab, "CurrentClassName", "") or "").split())


def group(el, client):
    """(the editor this box belongs to, the group of editors around it), if the box is the code itself and not that of a chat, a comment or a comparison.
    The group is nothing where VS Code does not tell it: then what lies above what has to say which tab is its own."""
    walker, own, instance = getattr(client, 'RawViewWalker', None), None, False
    for _ in range(60 if walker and el else 0):
        el = walker.GetParentElement(el)
        names = (el.CurrentClassName or "").split() if el else ["part"]
        if "part" in names:
            return (own, None) if instance else (None, None)
        if "editor-group-container" in names:
            return own, el if own else None
        if any(map(INNER.search, names)) or own and "monaco-editor" in names:
            break
        if "monaco-editor" in names:
            own = el
        instance = instance or "editor-instance" in names
    return None, None


def over(editor, tabs):
    """Of the open tabs of a split window, the one right above this editor."""
    r = editor.CurrentBoundingRectangle
    found = sorted(((t, x) for t, x in ((t, t.CurrentBoundingRectangle) for t in tabs) if r.left <= (x.left + x.right) / 2 <= r.right and x.bottom <= r.top + 4), key=lambda p: -p[1].bottom)
    return [found[0][0]] if found and (len(found) == 1 or found[0][1].bottom > found[1][1].bottom) else []


def caption(title):
    return title.removeprefix('Antigravity IDE - ').lstrip('●*• ')


def silent(el, client, title, path):
    """Is this the box of that file in an editor that keeps its code to itself? Its name says nothing then, so its place and the title have to."""
    name = os.path.basename(path or '')
    return bool(name and el and not el.CurrentIsPassword and el.CurrentClassName in BOXES
                and re.match(re.escape(name) + r'(?:\s[-—–]\s|$)', caption(title or '')) and group(el, client)[0])


def tab(root, el, client, title):
    """(the path in the tab that is open, is it marked as not saved), or two times nothing. el: the box of the code; with the editor split there is an open tab in every part."""
    import page
    kind = client.CreatePropertyCondition(page.KIND, 50019)

    def selected(top):
        found = top.FindAll(4, kind)
        return [t for t in map(found.GetElement, range(found.Length)) if opened(t)]
    tabs = selected(root)
    def identify(tab):
        label = tab.FindFirst(4, client.CreatePropertyCondition(page.KIND, 50026))
        return there(label and label.CurrentName), "dirty" in (tab.CurrentClassName or "").split()

    if len(tabs) > 1 and el:
        if el.CurrentIsPassword or el.CurrentClassName not in BOXES:
            return "", None
        own, home = group(el, client)
        if own:
            tabs = selected(home) if home else over(own, tabs)
        found = [item for item in map(identify, tabs) if item[0]]
        name = (el.CurrentName or '').partition(',')[0]
        if own and len(found) == 1 and silent(el, client, title, found[0][0]):
            return found[0]
        if not re.match(re.escape(name) + r'\s[-—–]\s', caption(title)):
            return "", None
        matches = [item for item in found if os.path.basename(item[0]) == name]
        return matches[0] if len(matches) == 1 else ("", None)
    return identify(tabs[0]) if len(tabs) == 1 else ("", None)


def path_of(window):
    """The confirmed local path of the file that is open in the editor, or None."""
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


def of(window, *, saved_only=False):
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
    name, mute = its_name(row), False
    try:
        if row.get("unseen") and path and silent(row["el"], client, window.title, path):
            name, shown, mute = os.path.basename(path), "", True          # what stands in the box is the sentence about screen readers, not the file
        if path and os.path.basename(path).casefold() != name.casefold():
            mute = silent(row["el"], client, window.title, path)
            name, path, shown = (os.path.basename(path), path, "") if mute else (name, "", shown)         # else a comparison, or a tab that has just changed
    except page.comtypes.COMError:
        return None
    if not path and shown.strip() == (row.get("label") or "").strip():
        return None                             # the box of the chat, which keeps what is in it to itself just the same
    file = File(name, path, shown, row)
    file.silent = mute
    if m := next(filter(None, (AT.match(r.get("label") or "") for r in window.body if r.get("role") != "Edit")), None):
        file.line = int(re.sub(r"\D", "", m[1]))
    if file.private:
        file.text = file.shown = ""
        return file
    dirty = bool(dirty) or DOT in (window.title or "")
    return fill(file, on_disk(path) if path and not (saved_only and dirty) else None, dirty)


def fill(file, disk, dirty):
    """What of the two is the file: what the window shows, or what is on disk."""
    shown = file.shown.rstrip("\n")
    first = not file.line or file.line <= PAGE
    if disk is not None and not dirty and shown in disk:
        file.text, file.saved, file.whole = disk, True, True
    elif file.silent:                           # an empty view proves nothing
        file.text, file.saved = disk or "", False if dirty else None
    elif dirty:
        file.saved = False
        file.whole = first and shown.count("\n") < PAGE - 1
        if not file.whole and disk is not None:
            file.text = disk
    else:
        file.whole = disk is None and bool(file.line) and first and shown.count("\n") < PAGE - 1      # a new file without a name is all there; one that is not what is on disk may be another
    return file


def focused(editor):
    """Only the code pane, including the offscreen Monaco input outside Page's visible rows."""
    window = editor.window
    if not fits(window):
        return True
    row = window.cursor()
    if row:
        return window.monaco(row)
    return bool(hasattr(window, 'chord') and editor.focused())


def snapshot(editor):
    """A verified, live file for an operation. Unlike a passive read, never mix disk and unsaved text."""
    import page
    import pc
    window, path = editor.window, editor.path
    if not path or private(path) or protected(window):
        raise pc.Trouble('I need a non-private file in the editor.')
    editor.guard()
    if not fits(window):
        text = editor.read_buffer()
        file = File(os.path.basename(path), path, text, None)
        file.whole, file.saved = True, not editor.dirty
        if hasattr(editor, 'cursor'):
            cursor = editor.cursor(text)
            file.line, file.selection = cursor.get('line'), cursor.get('selection', '')
        return file
    row = window.cursor()
    if not row and hasattr(window, 'chord') and (el := editor.focused()):
        row = dict(el=el, label=el.CurrentName, id=None)
    elif not row or not window.monaco(row):
        raise pc.Trouble('I need the cursor in the file.')
    file = of(window, saved_only=True)
    if not file or file.path != path:
        pattern = row['el'].GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern)
        shown = (pattern.DocumentRange.GetText(-1) or '').replace('\r\n', '\n')
        file = File(os.path.basename(path), path, shown, row)
        client = page.client()
        if its_name(row) != file.name and silent(row['el'], client, window.title, path):
            file.shown, file.silent = '', True
        fill(file, None if editor.dirty else on_disk(path), editor.dirty)
    editor.line = file.line
    if file.silent:
        file.selection = editor.marked()
    elif (mark := window.marked(row)) and mark[0] and len(mark[0]) <= 4000:
        file.selection = mark[0]
    if file.saved is False or getattr(editor, 'dirty', False) or file.silent and not file.whole:
        file.text, file.saved, file.whole = editor.read_buffer(), False, True
        if file.line and file.line > 1 and (said := editor.show(file.line)):         # copying all of it went to the top
            raise small.Which('You used the window while I was reading, so I stopped.' + said)
    elif file.silent:
        pass                                    # saved: the text on disk, and nothing is typed before it was compared with the editor's
    elif not file.shown.strip():
        file.text, file.whole = '', False
    return file


def note(window):
    """For the brain: its list shows only the beginning of the box."""
    file = of(window) if fits(window) else None
    if not file:
        return ""
    if file.private:
        return f"\nThe open file {file.name} is a private one. What is in it stays on this PC: you do not get it, and page does not read it. Tell him so if he asks for it."
    if not (file.text if file.silent else file.shown).strip():
        return ""
    return (f"\n{file.state()} Its box above shows only the first letters or nothing, so never say that something is not in it. What he wants decides the step:\n"
            '- Something in it is to be different (set, keep, make, rename, add, remove, fix): {"do":"openfile"} at once, once for each change. It takes his own words, finds the place in all of the file, changes it and checks it. '
            "Do not look for the place first, and never type or set code yourself. Then go on with whatever else he asked for; done only when nothing is left.\n"
            '- He wants to be somewhere in it (go to, take me to, show me): its line number with {"do":"page","find":"its words"}, then {"do":"openfile","line":120}. Telling him the line is not going there.\n'
            '- He asks something about it: {"do":"page","ask":...} reads all of it, with line numbers.')
