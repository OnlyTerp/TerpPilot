"""Edit the focused VS Code buffer. Monaco's UIA value is only an IME buffer.
Read the actual selection before typing, and the entire result afterwards.
"""
import hashlib
import json
import os
import re
import subprocess

import borrow
import codepatch
import codevalue
from letgo import clock as time
import pc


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
        position = self.uia.CreatePropertyCondition(page.NAME, label)
        def selected():
            return self.root.FindFirst(4, position)
        def still_selected():
            self.guard()
            if not selected():
                raise pc.Trouble('I could not verify the selected line and column. I did not type.')
            if self.clip.text() != value:
                raise pc.Trouble('The clipboard changed. I did not paste.')
        self.await_selection(selected)
        self.clip.put(value)
        self.key('ctrl+v', still_selected)
        time.sleep(.08)
        return self.buffer() == text[:start] + value + text[end:]

    def await_selection(self, selected):
        # Copy can finish before Electron exposes the new range or line and
        # column. Wait before putting anything on the clipboard for Paste.
        until = time.monotonic() + .6
        while not selected():
            self.guard()
            if time.monotonic() >= until:
                raise pc.Trouble('I could not verify the selection in VS Code. I did not type.')
            time.sleep(.02)

    def change(self):
        """A single reversible paste, never a save or a project handoff."""
        import page
        import playtest
        me, window = self.me, self.window
        r = window.cursor()
        if (not self.path or playtest.SECRET.search(self.path) or not r or not window.monaco(r)
                or not window.url.startswith('vscode-file://vscode-app/')
                or not (r['label'] + ',').startswith(os.path.basename(self.path) + ',')):
            return 'fail', 'I need the cursor in an open VS Code file to edit it.', 0
        self.guard()
        me.host.private()
        pattern = r['el'].GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern)
        mark = window.marked(r)
        with borrow.Clip(window) as self.clip:
            text = self.buffer()
        if not text.strip() or len(text) > 48000 or playtest.clean(text) != text or playtest.clean(me.goal) != me.goal:
            return 'fail', 'I could not safely send that buffer for editing.', 0
        data = dict(request=me.goal, file=os.path.basename(self.path), buffer=text)
        if mark and text.endswith(mark[0] + mark[1]):
            data.update(selection=mark[0], line=text.count('\n', 0, len(text) - len(mark[0]) - len(mark[1])) + 1)
        # The next edit (possibly in a different project) must not inherit this buffer.
        mind = me.host.brain('fast', whose=self)
        try:
            answer = mind.ask(codepatch.PROMPT + '\n' + json.dumps(data, ensure_ascii=False), before=self.guard)
        finally:
            me.host.forget(self, finished=True)
        self.guard()
        edit = codepatch.proposal(text, answer['final'])
        if not edit:
            return 'fail', 'I could not match a small edit to that file.', 1
        if isinstance(edit, str):
            return 'ask', edit, 1
        old, new, say = edit
        if me.more_to_come(dict(do='type')) or me.risk(dict(do='set', id=r['id'], value=new), window):
            return 'fail', 'I left the file alone.', 1

        def unchanged():
            self.guard()
            if not window.holds_cursor(r) or pattern.DocumentRange.GetText(-1) != text:
                raise pc.Trouble('The editor changed. I did not paste.')

        def selected():
            selection = pattern.GetSelection()
            return selection.Length == 1 and selection.GetElement(0).GetText(-1) == old

        def ready():
            unchanged()
            if not selected() or not self.clip.ours() or self.clip.text() != new:
                raise pc.Trouble('The selection or clipboard changed. I did not paste.')

        with borrow.Clip(window) as self.clip:
            unchanged()
            match = pattern.DocumentRange.FindText(old, False, False)
            if not match or match.GetText(-1) != old:
                return 'fail', 'I could not select the exact text in VS Code.', 1
            match.Select()
            self.await_selection(selected)
            if self.selection() != old:
                return 'fail', 'The selection changed. I did not paste.', 1
            self.clip.put(new)
            self.key('ctrl+v', ready)
            time.sleep(.08)
            if self.buffer() != text.replace(old, new, 1):
                return 'unproven', 'I could not verify the edit in VS Code.', 1
        return 'done', playtest.clean(say), 1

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
