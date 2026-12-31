"""Native editor buffers. No guessed shortcuts, Java keymaps or writes to a stale disk copy."""
import os
import re

import borrow
import chords
import codeapps
from codewindow import AFTER, Editor, Outside, STAYED, TYPED, UNDOS, UNKNOWN, apart, grown, rows_of
import knobs
import letgo
from letgo import clock as time
import native
import openfile
import pc
import small
import undo

CHANGED = 'The focused document changed. I stopped before typing.'


def active(me, window):
    app = codeapps.APPS.get(window.app.casefold())
    if not app:
        raise pc.Trouble('I cannot identify this editor.')
    adapter = {'scintilla': Scintilla, 'wpf': Studio}.get(app.kind, Accessible)
    return adapter(me, window, app.name)


class Native(Editor):
    def __init__(self, me, window, name):
        self.me, self.window, self.name = me, window, name
        self.hwnd = window.at['window_id']
        self.cannot = f'I cannot verify the focused file and selection in {name}. Focus its code pane or open the file in a supported editor.'
        self.path = self.attach()
        if (not self.path or not re.match(r'^[a-zA-Z]:[\\/]', self.path) or openfile.private(self.path)
                or not os.path.isfile(self.path)):
            raise pc.Trouble(self.cannot)
        self.base = openfile.on_disk(self.path)
        self.guard()

    def guard(self):
        self.me.check()
        self.me.person_working(self.window)
        if not native.u.IsWindowEnabled(self.hwnd) or self.file() != self.path:
            raise pc.Trouble(CHANGED)

    def safely(self, work):
        """Only a change can go wrong halfway, and exchange() looks after itself."""
        return work()

    def show(self, line):
        try:
            self.go(line)
        except pc.Trouble:
            self.me.check()                     # the text stands, and only the cursor is somewhere else
        return ''

    def foreign(self):
        now = openfile.on_disk(self.path)
        return None not in (now, self.base) and now not in (self.base, self.known, self.target)

    def afresh(self):
        """Does the editor show by now what the other program wrote?"""
        end = time.monotonic() + 2.5
        while time.monotonic() < end:
            time.sleep(.3)
            now = openfile.on_disk(self.path)
            try:
                with borrow.Clip(self.window) as self.clip:
                    if now is not None and self.buffer() == now:
                        self.known = self.base = now
                        return True
            except pc.Trouble:                  # it asks him what to do about it
                pass
        return False

    def exchange(self, before, after, restore):
        """The new lines go in and the old ones out within one breath of the program, and nothing is marked in between: a letter of his takes the place of nothing."""
        if self.me.more_to_come(dict(do='type')) or self.me.risk(dict(do='set', id=None, value=after), self.window):
            raise pc.Trouble('I left the file alone because this change needs confirmation.')
        text, self.target, self.restoring = self.buffer(), after, bool(restore)
        if not restore and self.foreign():
            raise Outside()
        if text != before:
            raise pc.Trouble(CHANGED)
        line, *self.piece = apart(before, after)
        start, seen = len(''.join(rows_of(before)[:line - 1])), self.inputs()
        if restore:
            restore()
        try:
            self.swap(before, start, *self.piece)
        except Exception:
            if self.pasted and self.content() != before:
                self.take_back(before)
                if self.inputs() != seen:
                    raise small.Which(TYPED)
            elif self.inputs() != seen and not self.pasted:
                from pilot import UserInput     # it imports this
                raise UserInput(STAYED)         # nothing was written yet: write_buffer() begins once more
            raise
        now = self.content()
        if now not in (before, after):          # a formatter can still be at it
            time.sleep(.08)
            now = self.content()
        his = self.inputs() != seen
        if now == before:
            return False
        if now != after and not (his and grown(now, after)):
            self.take_back(before)
            raise small.Which(TYPED) if his else pc.Trouble('The editor changed what I put in. I restored the previous text.')
        self.target, self.moved = now, True
        self.more += AFTER * his
        if not restore and self.foreign():
            self.take_back(before)
            raise small.Which(TYPED) if his else Outside()
        return True

    def content(self):
        """All of it, once he has stopped typing."""
        from pilot import UserInput             # it imports this
        try:
            while True:
                try:
                    return self.buffer()
                except UserInput:
                    pass
        except letgo.Halt:
            self.me.report = 'You stopped me while I was writing, so look at the file. Undo takes my change back.'
            raise

    def take_back(self, before):
        """One step after the other, and never further than the text from before."""
        last, steps = None, 0
        while (now := self.content()) not in (before, last) and steps < UNDOS:
            last, steps = now, steps + 1
            self.undo_change()
            time.sleep(.08)
        if now == before:
            return
        for _ in range(steps):                  # what is older than this change is his and comes back
            self.redo_change()
        raise small.Which(UNKNOWN)

    def back(self):
        was, now = self.changed
        with borrow.Clip(self.window) as self.clip:
            if self.buffer() != now:
                raise undo.Left('The file changed since, so I left it.')
            self.undo_change()
            time.sleep(.08)
            if self.buffer() != was:
                raise pc.Trouble('I could not verify that the edit is gone. Look at the file.')

    def save(self):
        if self.me.risk(dict(do='key', keys='ctrl+s'), self.window):
            raise pc.Trouble('I left the file alone because saving needs confirmation.')

        def store():
            self.guard()
            self.store()
        return self.stored(store)


class Scintilla(Native):
    """Only scalar Scintilla messages. Positions are UTF-8 bytes, including both bytes of CRLF."""
    def attach(self):
        self.at = chords.focus(self.hwnd)
        if not self.at or native.kind(self.at) != 'Scintilla' or native.kind(self.hwnd) != 'Notepad++':
            raise pc.Trouble(self.cannot)
        self.doc = knobs.send(self.at, 2357)  # SCI_GETDOCPOINTER identifies the tab even when the control is reused
        return self.file()

    def file(self):
        title = native.title(self.hwnd)
        if (self.doc and chords.focus(self.hwnd) == self.at and knobs.send(self.at, 2357) == self.doc
                and knobs.send(self.at, 2137) == 65001 and knobs.send(self.at, 2570) == 1
                and title.endswith(' - Notepad++')):
            self.dirty = bool(knobs.send(self.at, 2159))
            return title.removeprefix('*').removesuffix(' - Notepad++')

    def buffer(self):
        self.guard()
        size = knobs.send(self.at, 2006)
        if not size:
            self.raw = ''
            return ''
        if size > openfile.MOST:
            raise pc.Trouble('I need a UTF-8 file under 3 MB.')
        raw = self.clip.copied(lambda: knobs.send(self.at, 2419, 0, size))  # SCI_COPYRANGE preserves his selection
        self.guard()
        if (self.clip.owed or raw is None or len(raw.encode('utf-8')) != size
                or '\r' in raw.replace('\r\n', '') or '\r\n' in raw and raw.count('\r') != raw.count('\n')):
            raise pc.Trouble('I could not verify the complete text in Notepad++.')
        self.raw = raw
        return raw.replace('\r\n', '\n')

    def offsets(self):
        return knobs.send(self.at, 2143), knobs.send(self.at, 2145)

    def cursor(self, text):
        start, end = self.offsets()
        data = self.raw.encode('utf-8')
        return dict(line=data.count(b'\n', 0, start) + 1, selection=data[start:end].decode('utf-8').replace('\r\n', '\n'))

    def select(self, text, start, end):
        self.guard()
        def offset(i):
            return len(text[:i].encode('utf-8')) + (text.count('\n', 0, i) if '\r\n' in self.raw else 0)
        self.span = offset(start), offset(end)
        knobs.send(self.at, 2160, *self.span)  # SCI_SETSEL scrolls to the caret
        self.guard()
        if self.offsets() != self.span or knobs.send(self.at, 2006) != len(self.raw.encode('utf-8')):
            raise pc.Trouble('Notepad++ did not select the exact range.')
        selected = self.clip.copied(lambda: knobs.send(self.at, 2178))  # SCI_COPY
        if self.clip.owed or selected is None or selected.replace('\r\n', '\n') != text[start:end]:
            raise pc.Trouble('I could not verify the selected text in Notepad++.')

    def swap(self, text, start, old, new):
        size = lambda x: len(x.encode('utf-8')) + (x.count('\n') if '\r\n' in self.raw else 0)
        at, out, into, total = size(text[:start]), size(old), size(new), size(text)
        length = lambda: knobs.send(self.at, 2006)
        if new:
            self.clip.put(new)
        self.guard()
        if knobs.send(self.at, 2140) or length() != total or new and (not self.clip.ours() or self.clip.text() != new):
            raise pc.Trouble(CHANGED)
        knobs.send(self.at, 2078)  # SCI_BEGINUNDOACTION: one step back takes all of it
        try:
            knobs.send(self.at, 2025, at)  # SCI_GOTOPOS marks nothing
            if self.offsets() != (at, at) or length() != total:
                raise pc.Trouble(CHANGED)
            self.pasted = True
            if new:
                knobs.send(self.at, 2179)  # SCI_PASTE
            if length() != total + into:
                raise pc.Trouble('Notepad++ did not take the text exactly.')
            knobs.send(self.at, 2645, at + into, out)  # SCI_DELETERANGE
            if length() != total + into - out:  # a letter of his came right before it, and the range was not the old lines any more
                raise pc.Trouble(CHANGED)
        finally:
            knobs.send(self.at, 2079)  # SCI_ENDUNDOACTION

    def undo_change(self):
        knobs.send(self.at, 2176)  # SCI_UNDO

    def redo_change(self):
        knobs.send(self.at, 2011)  # SCI_REDO

    def go(self, line):
        self.guard()
        knobs.send(self.at, 2024, line - 1)  # SCI_GOTOLINE

    def store(self):
        knobs.send(self.hwnd, 0x111, 41006, wait=3000)  # WM_COMMAND, IDM_FILE_SAVE, never Save All or Save As


class Studio(Native):
    """Bind to the exact Visual Studio instance, not the last DTE object to register."""
    def attach(self):
        import page
        import pythoncom
        from win32com.client import Dispatch
        self.uia = page.client()
        self.root = self.uia.ElementFromHandle(self.hwnd)
        self.focus = self.uia.CreatePropertyCondition(page.FOCUS, True)
        self.box = self.root.FindFirst(4, self.focus)
        if not self.box or self.box.CurrentClassName != 'WpfTextView' or self.box.CurrentIsPassword:
            raise pc.Trouble(self.cannot)
        provider = self.box.GetCurrentPattern(10014)
        if not provider:
            raise pc.Trouble(self.cannot)
        self.pattern = provider.QueryInterface(page.U.IUIAutomationTextPattern)
        table, ctx = pythoncom.GetRunningObjectTable(), pythoncom.CreateBindCtx(0)
        for item in table:
            try:
                if not re.fullmatch(r'!VisualStudio\.DTE\.\d+\.\d+:' + str(self.window.at['pid']), item.GetDisplayName(ctx, None)):
                    continue
                self.dte = Dispatch(table.GetObject(item).QueryInterface(pythoncom.IID_IDispatch))
                if self.dte.MainWindow.HWnd == self.hwnd:
                    return self.file()
            except pythoncom.com_error:
                continue
        raise pc.Trouble(self.cannot)

    def file(self):
        # ActiveWindow can be a tool window even while the WPF text view
        # owns focus. Verify the same focused control and actual DTE document.
        now = self.root.FindFirst(4, self.focus)
        if now and self.uia.CompareElements(now, self.box) and self.dte.MainWindow.HWnd == self.hwnd:
            # DTE can return a different COM wrapper on the second query.
            # Pin the actual view and FullName, not the wrapper's address.
            self.document = self.dte.ActiveDocument
            if self.document:
                self.dirty = not self.document.Saved
                return self.document.FullName

    def buffer(self):
        self.guard()
        doc = self.document.Object('TextDocument')
        if doc.EndPoint.AbsoluteCharOffset > openfile.MOST + 1:
            raise pc.Trouble('That file is too large for one edit.')
        raw = doc.StartPoint.CreateEditPoint().GetText(doc.EndPoint)
        self.newline = '\r\n' if '\r\n' in raw else '\n'
        text = raw.replace('\r\n', '\n')
        if '\r' in text or raw.count('\n') != raw.count(self.newline):
            raise pc.Trouble('I cannot preserve this file’s mixed line endings.')
        if self.pattern.DocumentRange.GetText(-1).replace('\r\n', '\n') != text:
            raise pc.Trouble('The focused view differs from the active Visual Studio file.')
        return text

    def cursor(self, text):
        s = self.document.Selection
        return dict(line=s.TopPoint.Line, selection=s.Text.replace('\r\n', '\n'))

    def select(self, text, start, end):
        self.guard()
        s = self.document.Selection
        self.span = tuple(len(text[:i].encode('utf-16-le')) // 2 + 1 for i in (start, end))
        s.MoveToAbsoluteOffset(self.span[0], False)
        s.MoveToAbsoluteOffset(self.span[1], True)
        self.guard()
        self.chosen = text[start:end]
        self.await_selection(lambda: self.selected(s))

    def selected(self, selection):
        # WPF speaks the line number at column one. Use DTE's character
        # endpoints and source text, not that decorated accessibility string.
        return (self.pattern.GetSelection().Length == 1
                and (selection.TopPoint.AbsoluteCharOffset, selection.BottomPoint.AbsoluteCharOffset) == self.span
                and selection.Text.replace('\r\n', '\n') == self.chosen)

    def swap(self, text, start, old, new):
        # Edit points move along when he types in front of them, so the range stays the same lines.
        # TextSelection.Text treats the input as typing and can strip LF.
        first = self.document.Object('TextDocument').StartPoint.CreateEditPoint()
        last = first.CreateEditPoint()
        for point, at in (first, start), (last, start + len(old)):
            point.MoveToAbsoluteOffset(len(text[:at].encode('utf-16-le')) // 2 + 1)
        self.guard()
        if self.document.ReadOnly or first.GetText(last).replace('\r\n', '\n') != old:
            raise pc.Trouble(CHANGED)
        self.pasted = True
        first.ReplaceText(last, new.replace('\n', self.newline), 0)

    def undo_change(self):
        self.dte.ExecuteCommand('Edit.Undo')

    def redo_change(self):
        self.dte.ExecuteCommand('Edit.Redo')

    def go(self, line):
        self.guard()
        self.document.Selection.GotoLine(line)

    def store(self):
        self.document.Save()


class Accessible(Native):
    """Read/mark only when accessibility proves both the local file and its focused document."""
    def attach(self):
        import page
        self.uia = page.client()
        self.root = self.uia.ElementFromHandle(self.hwnd)
        self.focus = self.uia.CreatePropertyCondition(page.FOCUS, True)
        self.box = self.root.FindFirst(4, self.focus)
        if not self.box or self.box.CurrentIsPassword or self.box.CurrentControlType != 50030:
            raise pc.Trouble(self.cannot)
        pattern = self.box.GetCurrentPattern(10014)
        if not pattern:
            raise pc.Trouble(self.cannot)
        self.pattern = pattern.QueryInterface(page.U.IUIAutomationTextPattern)
        self.dirty = True  # never infer a clean file from a Java or Zed title
        return self.file()

    def file(self):
        now = self.root.FindFirst(4, self.focus)
        if now and not now.CurrentIsPassword and self.uia.CompareElements(now, self.box):
            return now.CurrentName

    def buffer(self):
        self.guard()
        text = self.pattern.DocumentRange.GetText(48001)
        if not text or len(text) > 48000:
            raise pc.Trouble(self.cannot)
        return text.replace('\r\n', '\n')

    def select(self, text, start, end):
        self.guard()
        literal = text[start:end]
        found = self.pattern.DocumentRange.FindText(literal, False, False)
        if not found:
            raise pc.Trouble(self.cannot)
        found.Select()
        self.guard()
        ranges = self.pattern.GetSelection()
        if ranges.Length != 1 or ranges.GetElement(0).GetText(-1) != literal:
            raise pc.Trouble(self.cannot)

    def refuse(self, *args, **kw):
        raise pc.Trouble(f'I can read this document, but cannot safely replace or save text in {self.name}.')

    change = edit = number = save = write_buffer = go = refuse
