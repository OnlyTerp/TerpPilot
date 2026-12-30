"""Native editor buffers. No guessed shortcuts, Java keymaps or writes to a stale disk copy."""
import os
import re

import borrow
import chords
import codeapps
import codepatch
from codewindow import Editor
import knobs
import native
import openfile
import pc
import playtest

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
        if (not self.path or not re.match(r'^[a-zA-Z]:[\\/]', self.path) or playtest.SECRET.search(self.path)
                or not os.path.isfile(self.path)):
            raise pc.Trouble(self.cannot)
        self.guard()

    def guard(self):
        self.me.check()
        self.me.person_working(self.window)
        if not native.u.IsWindowEnabled(self.hwnd) or self.file() != self.path:
            raise pc.Trouble(CHANGED)

    def select_literal(self, literal):
        with borrow.Clip(self.window) as self.clip:
            text = self.buffer()
            if literal not in text or text.find(literal) != text.rfind(literal):
                return 'ask', 'I need text that occurs once in this file. Which passage?'
            start = text.index(literal)
            self.select(text, start, start + len(literal))
        return 'done', 'Selected the text in ' + os.path.basename(self.path) + '.'

    def write_buffer(self, before, after):
        with borrow.Clip(self.window) as self.clip:
            return self.replace(before, 0, len(before), after)

    def replace(self, text, start, end, value, *, discard=False):
        if self.me.more_to_come(dict(do='type')) or self.me.risk(dict(do='set', id=None, value=value), self.window):
            raise pc.Trouble('I left the file alone because this change needs confirmation.')
        if self.buffer() != text:
            raise pc.Trouble(CHANGED)
        self.select(text, start, end)
        if discard and self.disk() != value:
            raise pc.Trouble('The saved version changed. I left the file alone.')
        self.paste(value)
        return self.buffer() == text[:start] + value + text[end:]

    def change(self, *, discard, unsaved_only=False):
        import codeintent
        self.me.host.private()
        text = self.read_buffer()
        if discard:
            disk = self.disk()
            if text == disk:
                if unsaved_only or re.search(r'\bunsaved\b', self.me.goal, re.I):
                    return 'answer', 'There are no unsaved changes in this file.', 0
                return 'fail', 'There are no unsaved changes. I cannot safely restore the Git index in this editor.', 0
            if disk is None or len(disk) > 48000 or '\0' in disk:
                return 'fail', 'I could not verify the saved version of this file.', 0
            if not codeintent.approve(self, text, disk, 'Discard unsaved changes and restore the version on disk'):
                return 'declined', 'I left the file alone.', 0
            if self.disk() != disk:
                raise pc.Trouble('The saved version changed. I left the file alone.')
            old, new, say = text, disk, 'Restored the saved text in ' + os.path.basename(self.path) + '.'
        else:
            edit = codepatch.plan(self.me.host, self.me.goal, os.path.basename(self.path), text, self.guard, **self.cursor(text))
            if not edit:
                return None
            if isinstance(edit, str):
                return 'ask', edit, 1
            old, new, say = edit
            if not codeintent.approve(self, text, text.replace(old, new, 1)):
                return 'declined', 'I left the file alone.', 1
        start = text.index(old)
        with borrow.Clip(self.window) as self.clip:
            if not self.replace(text, start, start + len(old), new, discard=discard):
                return 'unproven', 'I could not verify the change. Check the file before saving.', int(not discard)
        return 'done', playtest.clean(say), int(not discard)

    def save(self):
        before = self.read_buffer()
        if self.me.risk(dict(do='key', keys='ctrl+s'), self.window):
            raise pc.Trouble('I left the file alone because saving needs confirmation.')
        self.guard()
        self.store()
        if self.saved(before):
            return 'done', 'Saved ' + os.path.basename(self.path) + '.'
        return 'unproven', 'I could not verify the saved file on disk.'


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
        if not 0 < size <= openfile.MOST:
            raise pc.Trouble('I need a nonempty UTF-8 file under 3 MB.')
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

    def paste(self, value):
        if value:
            self.clip.put(value)
        self.guard()
        if (self.offsets() != self.span or knobs.send(self.at, 2140)
                or value and (not self.clip.ours() or self.clip.text() != value)):
            raise pc.Trouble(CHANGED)
        knobs.send(self.at, 2179 if value else 2180)  # SCI_PASTE / SCI_CLEAR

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

    def paste(self, value):
        self.guard()
        s = self.document.Selection
        if self.document.ReadOnly or not self.selected(s):
            raise pc.Trouble(CHANGED)
        # TextSelection.Text treats the input as typing and can strip LF.
        # Replace exactly the proved range without formatting or key handling.
        s.TopPoint.CreateEditPoint().ReplaceText(s.BottomPoint, value.replace('\n', self.newline), 0)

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

    change = edit = save = write_buffer = refuse
