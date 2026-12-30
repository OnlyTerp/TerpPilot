"""Edit the focused VS Code buffer. Monaco's UIA value is only an IME buffer.
Read the actual selection before typing, and the entire result afterwards.
"""
import hashlib
import os
import re
import subprocess

import borrow
import codevalue
from letgo import clock as time
import pc

APPS = {'code.exe', 'code - insiders.exe', 'vscodium.exe', 'cursor.exe', 'windsurf.exe'}


def perform(me, window, desktop, action):
    if action == 'folder':
        return folder(me, window, desktop)
    if action == 'terminal':
        return terminal(me, window)
    previous, me.last_number = getattr(me, 'last_number', None), None
    window.read()
    editor = Editor(me, window)
    return editor.save() if action == 'save' else editor.edit(*action, previous)


def folder(me, window, desktop):
    import carry
    from desktop import program_of
    hwnd = window.at['window_id']
    path = carry.shows(hwnd, '')[0]
    if not path or not os.path.isabs(path) or path.startswith('\\\\') or not os.path.isdir(path):
        return 'ask', 'Which local folder should I open in VS Code?'
    apps = [a for a in desktop.installed().values() if program_of(a) == 'code.exe']
    if len(apps) != 1:
        return 'ask', 'Which installation of Visual Studio Code should I use?'
    exe = apps[0]['launch_path'].strip('"')
    if apps[0].get('ambiguous'):
        # Cua also lists a running program as an app beside its Start entry.
        import psutil
        try:
            paths = {os.path.normcase(psutil.Process(x['pid']).exe()) for x in desktop.windows() if x['app_name'].casefold() == 'code.exe'}
        except psutil.Error:
            paths = set()
        if paths != {os.path.normcase(exe)}:
            return 'ask', 'Which installation of Visual Studio Code should I use?'
    if not os.path.isabs(exe) or os.path.basename(exe).casefold() != 'code.exe' or not os.path.isfile(exe):
        return 'fail', 'I could not find the VS Code program.'
    me.check()
    if carry.shows(hwnd, '')[0] != path:
        return 'ask', 'The folder changed. Which one should I open?'
    before = {x['window_id'] for x in desktop.windows(0)}
    desktop.start(subprocess.list2cmdline([exe, '--new-window', path]))
    name = os.path.basename(path).casefold()
    # Code can reuse an existing workspace even with --new-window. In
    # that case require the full folder path, not just its display name.
    def workspace(x):
        import page
        if x['app_name'].casefold() != 'code.exe' or not x['title'].casefold().endswith(name + ' - visual studio code'):
            return False
        if x['window_id'] not in before:
            return True
        a = page.client()
        q = a.CreateCacheRequest()
        q.AddProperty(page.NAME)
        nodes = a.ElementFromHandle(x['window_id']).FindAllBuildCache(4, a.CreateTrueCondition(), q)
        prefix = os.path.normcase(path) + os.sep
        return any(os.path.normcase(nodes.GetElement(i).CachedName or '').startswith(prefix) for i in range(nodes.Length))
    until = time.monotonic() + 14
    while time.monotonic() < until:
        me.check()
        found = [x for x in desktop.windows() if workspace(x)]
        if len(found) == 1:
            me.window = desktop.front_of(found[0])
            return 'done', f'Opened {os.path.basename(path)} in VS Code.'
        time.sleep(.15)
    return 'unproven', 'I started VS Code but could not verify the folder.'


def terminal(me, window):
    def terminals():
        return [r for r in window.read().rows.values() if r['role'] == 'Edit' and re.match(r'Terminal \d+\b', r.get('label') or '')]
    before = terminals()
    buttons = [i for i, r in window.rows.items() if r['role'] == 'Button' and r.get('label') == 'Kill Terminal' and r.get('enabled') is not False]
    if len(buttons) != 1 or len(before) != 1:
        return 'ask', 'Which VS Code terminal should I close? Bring it into view first.'
    me.act(dict(do='click', id=buttons[0]), window)
    end = time.monotonic() + 2
    while time.monotonic() < end:
        me.check()
        if not terminals() and not any(r.get('label') == 'Kill Terminal' for r in window.rows.values()):
            return 'done', 'Closed the terminal in VS Code.'
        time.sleep(.08)
    return 'unproven', 'The VS Code terminal still appears to be open. Check for a running process.'


def fingerprint(text):
    return hashlib.sha256(text.encode('utf-8')).digest()


class Editor:
    def __init__(self, me, window):
        import page
        self.me, self.window = me, window
        self.hwnd = window.at['window_id']
        self.uia = a = page.client()
        self.root = a.ElementFromHandle(self.hwnd)
        self.focus = a.CreatePropertyCondition(page.FOCUS, True)
        self.tab = a.CreatePropertyCondition(page.KIND, 50019)
        self.path = self.file()

    def file(self):
        tabs = self.root.FindAll(4, self.tab)
        active = ''
        for i in range(tabs.Length):
            tab = tabs.GetElement(i)
            if not {'tab', 'active', 'selected'} <= set((tab.CurrentClassName or '').split()):
                continue
            label = tab.FindFirst(4, self.uia.CreatePropertyCondition(30003, 50026))
            path = label and label.CurrentName
            if path and os.path.isabs(path) and not path.startswith('\\\\'):
                if active:
                    return ''
                active = path
        return active

    def guard(self):
        self.me.check()
        self.me.person_working(self.window)
        el = self.root.FindFirst(4, self.focus)
        if not el or el.CurrentClassName not in ('native-edit-context', 'inputarea monaco-mouse-cursor-text') or el.CurrentIsPassword or self.path != self.file():
            raise pc.Trouble('The same file must still have the cursor in the VS Code editor.')
        self.me.check()

    def key(self, keys, stay=None):
        step = dict(do='key', keys=keys)
        if self.me.risk(step, self.window):
            raise pc.Trouble('I left the editor alone because that key needs confirmation.')
        self.window.chord(keys, stay=stay or self.guard)

    def selection(self):
        text = self.clip.copied(lambda: self.key('ctrl+c'), wait=1)
        if self.clip.owed or text is None:
            raise pc.Trouble('I could not read the selection back from VS Code.')
        return text.replace('\r\n', '\n')

    def buffer(self):
        self.key('ctrl+a')
        try:
            return self.selection()
        finally:
            self.key('left')

    def replace(self, text, start, end, value):
        import page
        line = text.count('\n', 0, start) + 1
        column = text.rfind('\n', 0, start) + 1
        prefix = text[column:start]
        self.key('ctrl+home')
        # Right skips groups of spaces in Monaco's indentation. Home from
        # column one lands after the indent, independent of the tab size.
        for key, count in [('down', line-1), ('home', int(prefix != prefix.lstrip())), ('right', len(prefix.lstrip())), ('shift+right', end-start)]:
            for i in range(count):
                if i % 32 == 0:
                    self.guard()
                self.me.check()
                self.window.chord(key, stay=self.me.check)
        if self.selection() != text[start:end]:
            raise pc.Trouble('The number under the cursor changed. I did not type.')
        # Verify the position too. Two numbers can have the same old value.
        label = f'Ln {line:,}, Col {page.units(prefix) + end-start + 1:,} ({end-start} selected)'
        def still_selected():
            self.guard()
            if not self.root.FindFirst(4, self.uia.CreatePropertyCondition(page.NAME, label)):
                raise pc.Trouble('I could not verify the selected line and column. I did not type.')
            if self.clip.text() != value:
                raise pc.Trouble('The clipboard changed. I did not paste.')
        self.clip.put(value)
        self.key('ctrl+v', still_selected)
        time.sleep(.08)
        return self.buffer() == text[:start] + value + text[end:]

    def edit(self, name, value, previous):
        ext = os.path.splitext(self.path)[1].casefold()[1:]
        if ext not in codevalue.LEX:
            return 'ask', 'Which JSON, Python, Lua, C# or INI file should I edit?'
        self.guard()
        with borrow.Clip(self.window) as self.clip:
            text = self.buffer()
            if not name:
                if not previous or previous[:3] != (self.hwnd, self.path, fingerprint(text)) or time.monotonic() > previous[4] or previous[5] != self.me.past.job - 1:
                    return 'ask', 'Which value should I change? The editor has changed.'
                name = previous[3]
            hits = codevalue.find(text, ext, name)
            if not hits:
                return 'ask', f'I could not find a number named {name} here. Which field do you mean?'
            if len(hits) > 1:
                lines = ', '.join(str(text.count('\n', 0, at) + 1) for at, _ in hits[:4])
                return 'ask', f'I found {len(hits)} matches for {name}, on lines {lines}. Which one?'
            start, end = hits[0]
            if text[start:end] != value and not self.replace(text, start, end, value):
                return 'unproven', 'I could not verify the change in the editor. Please check before saving.'
            self.me.last_number = self.hwnd, self.path, fingerprint(text[:start] + value + text[end:]), name, time.monotonic() + 120, self.me.past.job
            return 'done', f'{name} is {value} in {os.path.basename(self.path)}.'

    def save(self):
        if not self.path:
            return 'ask', 'Which file should I save?'
        with borrow.Clip(self.window) as self.clip:
            before = self.buffer()
            self.key('ctrl+s')
        until = time.monotonic() + 3
        while time.monotonic() < until:
            self.me.check()
            try:
                with open(self.path, encoding='utf-8-sig') as saved:
                    if saved.read(len(before)+1) == before and self.file() == self.path:
                        return 'done', f'Saved {os.path.basename(self.path)}.'
            except (OSError, UnicodeError):
                break
            time.sleep(.08)
        return 'unproven', 'I asked VS Code to save but could not verify the file on disk.'

    def back(self):
        """The cursor is in the file again, a moment after a small box of the editor has closed."""
        from page import comtypes
        until = time.monotonic() + 2
        while True:
            try:
                return self.guard()
            except (pc.Trouble, comtypes.COMError):       # the second: what had the cursor is gone while it is asked
                if time.monotonic() > until:
                    raise
                time.sleep(.04)

    def half(self):
        """Between the two keys of one command the editor keeps the cursor in a box of its own, so that no letter is written."""
        until = time.monotonic() + 1
        while True:
            self.me.check()
            if 'ime-text-area' in self.holder() and self.path == self.file():
                return
            if time.monotonic() > until:
                raise pc.Trouble('VS Code did not take the first key of a command.')
            time.sleep(.03)

    def go(self, text, at):
        import page
        line, prefix = text.count('\n', 0, at) + 1, text[text.rfind('\n', 0, at) + 1:at]
        self.key('ctrl+g', self.back)
        end = time.monotonic() + 2
        while not self.asks():
            if time.monotonic() > end:
                raise pc.Trouble('VS Code did not open its Go to Line box.')
            time.sleep(.04)
        done = False
        try:
            for sign in f'{line}:{page.units(prefix) + 1}':
                self.window.chord(sign, stay=self.me.check)
            self.window.chord('enter', stay=self.me.check)
            self.back()
            done = True
        finally:
            if not done and self.asks():
                self.window.chord('escape')

    def asks(self):
        """Is the cursor in the box at the top? Windows is told of the line below it instead, which says what to type."""
        return bool({'input', 'monaco-list-row'} & self.holder())

    def holder(self):
        """What kind of thing has the cursor. Nothing while it is on its way from one to another."""
        from page import comtypes
        try:
            el = self.root.FindFirst(4, self.focus)
            return set((el.CurrentClassName or '').split()) if el else set()
        except comtypes.COMError:
            return set()

    def mark(self, what, to=None):
        """By the editor's own commands: the cursor goes to the end, that is kept as an anchor, and from the beginning it marks back to there."""
        import farmark
        self.back()
        with borrow.Clip(self.window) as self.clip:
            text = self.buffer()
            a, b = farmark.span(text, what, to, code=True)
            for at, keys in ((b, ('ctrl+k', 'ctrl+b')), (a, ('ctrl+k', 'ctrl+k'))):
                self.go(text, at)
                self.key(keys[0], self.back)            # Windows hears of the cursor a moment later than the editor has it
                self.key(keys[1], self.half)
            time.sleep(.08)
            self.back()
            if self.selection() != text[a:b]:
                self.key('left')
                raise pc.Trouble('I could not mark that text here, so nothing is marked')
