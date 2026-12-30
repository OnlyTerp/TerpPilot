"""Edit the focused VS Code buffer. Monaco's UIA value is only an IME buffer.
Read the actual selection before typing, and the entire result afterwards.
"""
import hashlib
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
    hwnd = window.at['window_id']
    path = carry.shows(hwnd, '')[0]
    if not path or not os.path.isabs(path) or path.startswith('\\\\') or not os.path.isdir(path):
        return 'ask', 'Which local folder should I open in VS Code?'
    return open_project(me, desktop, path, lambda: carry.shows(hwnd, '')[0] == path)


def open_project(me, desktop, path, same):
    from desktop import program_of
    apps = [a for a in desktop.installed().values() if program_of(a) == 'code.exe']
    if len(apps) != 1:
        return 'ask', 'Which installation of Visual Studio Code should I use?'
    exe = apps[0]['launch_path'].strip('"')
    if not os.path.isabs(exe) or os.path.basename(exe).casefold() != 'code.exe' or not os.path.isfile(exe):
        return 'fail', 'I could not find the VS Code program.'
    if apps[0].get('ambiguous'):
        # Cua also lists a running program as an app beside its Start entry.
        import psutil
        try:
            paths = {os.path.normcase(psutil.Process(x['pid']).exe()) for x in desktop.windows() if x['app_name'].casefold() == 'code.exe'}
        except psutil.Error:
            paths = set()
        if paths != {os.path.normcase(exe)}:
            # A Store alias and a Start shortcut can share the same name.
            # Don't guess they're the same executable or use an answer as a path.
            before = os.stat(exe)
            if not me.approve('Several shortcuts say VS Code. Open this folder with this program', exe + '\n' + path):
                return 'declined', 'I did not open that project.'
            me.check()
            if os.stat(exe) != before:
                return 'fail', 'The VS Code program changed before I could open the project.'
    me.check()
    if not same():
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
        self.dirty = False
        self.path = self.file()

    def file(self):
        tabs = self.root.FindAll(4, self.tab)
        active = []
        for i in range(tabs.Length):
            tab = tabs.GetElement(i)
            if not {'tab', 'active', 'selected'} <= set((tab.CurrentClassName or '').split()):
                continue
            label = tab.FindFirst(4, self.uia.CreatePropertyCondition(30003, 50026))
            path = label and label.CurrentName
            if not path or not os.path.isabs(path) or path.startswith('\\\\'):
                return ''
            active.append((path, 'dirty' in (tab.CurrentClassName or '').split() or bool(re.match(r'^[●•*]', self.window.title))))
        if len(active) < 2:
            if not active:
                return ''
            path, self.dirty = active[0]
            return path
        # Split groups each have a selected tab. Both pieces of live UI must
        # identify the same unique tab; a caption by itself is not a path.
        el = self.root.FindFirst(4, self.focus)
        if not el or el.CurrentIsPassword or el.CurrentClassName not in ('native-edit-context', 'inputarea monaco-mouse-cursor-text'):
            return ''
        title = re.sub(r'^[●*•]\s*', '', self.window.title)
        name = (el.CurrentName or '').partition(',')[0]
        if not re.match(re.escape(name) + r'\s[-—–]\s', title):
            return ''
        matches = [x for x in active if os.path.basename(x[0]) == name]
        if len(matches) != 1:
            return ''
        path, self.dirty = matches[0]
        return path

    def guard(self):
        self.me.check()
        self.me.person_working(self.window)
        el = self.root.FindFirst(4, self.focus)
        if not hasattr(self.window, 'chord') or not el or el.CurrentClassName not in ('native-edit-context', 'inputarea monaco-mouse-cursor-text') or el.CurrentIsPassword or self.path != self.file():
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

    def read_buffer(self):
        self.guard()
        with borrow.Clip(self.window) as self.clip:
            return self.buffer()

    def write_buffer(self, before, after):
        """Keep unsaved changes in Monaco. Never type into the terminal or save over disk."""
        self.guard()
        with borrow.Clip(self.window) as self.clip:
            self.key('ctrl+a')
            if self.selection() != before:
                raise pc.Trouble('The editor changed. I did not paste.')
            self.clip.put(after)
            def selected():
                self.guard()
                if self.clip.text() != after:
                    raise pc.Trouble('The clipboard changed. I did not paste.')
            self.key('ctrl+v', selected)
            time.sleep(.08)
            return self.buffer() == after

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

    def disk(self):
        try:
            with open(self.path, encoding='utf-8-sig') as f:
                return f.read(48001)
        except (OSError, UnicodeError):
            return None

    def indexed(self):
        """Discard only unstaged edits. Never run filters or write the index."""
        import deeds
        folder, name = os.path.split(self.path)
        source = ':./' + name
        size = deeds.git(folder, 'cat-file', '-s', source)
        if size and size.strip().isdigit() and int(size) <= 48000:
            text = deeds.git(folder, 'cat-file', 'blob', source)
            if text is not None and not text.startswith('version https://git-lfs.github.com/spec/'):
                return text.removeprefix('\ufeff').replace('\r\n', '\n')

    def change(self, *, discard=False):
        """A single reversible paste. Only an approved Git discard writes to disk."""
        import page
        import playtest
        me, window = self.me, self.window
        r = window.cursor()
        if (not self.path or playtest.SECRET.search(self.path) or not r or not window.monaco(r)
                or not window.url.startswith('vscode-file://vscode-app/')
                or not (r['label'] + ',').startswith(os.path.basename(self.path) + ',')):
            if discard:
                return 'fail', 'I need the cursor in an open VS Code file to edit it.', 0
            return None
        self.guard()
        me.host.private()
        pattern = r['el'].GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern)
        save = False
        if discard:
            with borrow.Clip(window) as self.clip:
                text = self.buffer()
            disk = self.disk()
            if disk is None or not text or len(text) > 48000 or len(disk) > 48000:
                return 'fail', 'I could not safely compare this file with its saved copy.', 0
            save = text == disk
            if save and re.search(r'\bunsaved\b', me.goal, re.I):
                return 'answer', 'There are no unsaved changes in this file.', 0
            old, new = text, self.indexed() if save else disk
            if new is None or '\0' in new or '\ufffd' in new or '\r' in new:
                return 'fail', 'I could not find a safe version to restore for this file.', 0
            if old == new:
                return 'answer', 'There are no unstaged changes in this file.', 0
            what = ('Discard unstaged changes and save the version from the Git index' if save else
                    'Discard unsaved changes and restore the version on disk')
            if me.host.approve(what, self.path) is not True:
                return 'declined', 'I left the file alone.', 0
            say = f'Discarded {"unstaged" if save else "unsaved"} changes in {os.path.basename(self.path)}.'
        else:
            # A tentative match may concern another app. Do not touch the cursor
            # or clipboard until there is an actual replacement to verify.
            text = pattern.DocumentRange.GetText(-1)
            # VS Code shows other programs only 500 lines of a file at a time, those
            # around the cursor. Such a file is not one that can be edited here.
            if max(text.count('\n'), (self.disk() or '').count('\n') - 40) >= 490:
                return None
            mark = window.marked(r)
            cursor = {}
            if mark and text.endswith(mark[0] + mark[1]):
                cursor.update(selection=mark[0], line=text.count('\n', 0, len(text) - len(mark[0]) - len(mark[1])) + 1)
            edit = codepatch.plan(me.host, me.goal, os.path.basename(self.path), text, self.guard, **cursor)
            if not edit:
                return None
            if isinstance(edit, str):
                return 'ask', edit, 1
            old, new, say = edit
        calls = int(not discard)
        if me.more_to_come(dict(do='type')) or me.risk(dict(do='set', id=r['id'], value=new), window):
            return 'fail', 'I left the file alone.', calls

        document = text

        def unchanged():
            self.guard()
            if not window.holds_cursor(r) or pattern.DocumentRange.GetText(-1) != document:
                raise pc.Trouble('The editor changed. I did not paste.')

        def selected():
            selection = pattern.GetSelection()
            return selection.Length == 1 and selection.GetElement(0).GetText(-1) == old

        def ready():
            unchanged()
            if discard and (self.disk() != disk or save and self.indexed() != new):
                raise pc.Trouble('The saved version changed, so I left the editor alone.')
            if not selected() or new and (not self.clip.ours() or self.clip.text() != new):
                raise pc.Trouble('The selection or clipboard changed. I did not paste.')

        with borrow.Clip(window) as self.clip:
            unchanged()
            if discard:
                # Monaco's UIA Select on DocumentRange can omit the final line break.
                self.key('ctrl+a')
            else:
                if self.buffer() != text:
                    return 'fail', 'I could not verify the entire file, so I did not paste.', calls
                # Reading all of it marked everything. VS Code tells later that it is unmarked
                # again, and until then that would undo the selection made here.
                self.await_selection(lambda: not (window.marked(r) or ('?',))[0])
                document = pattern.DocumentRange.GetText(-1)
                if document not in (text, text + '\n'):
                    return 'fail', 'The editor changed. I did not paste.', calls
                match = pattern.DocumentRange.FindText(old, False, False)
                if not match or match.GetText(-1) != old:
                    return 'fail', 'I could not select the exact text in VS Code.', calls
                match.Select()
            self.await_selection(selected)
            if self.selection() != old:
                return 'fail', 'The selection changed. I did not paste.', calls
            if discard:
                # Ctrl+A exposes a virtual last line in the UIA document, not in
                # the selection. Pin that representation until the paste.
                document = pattern.DocumentRange.GetText(-1)
                if document not in (text, text + '\n'):
                    return 'fail', 'The editor changed. I did not paste.', 0
            if new:
                self.clip.put(new)
            self.key('ctrl+v' if new else 'backspace', ready)
            time.sleep(.08)
            if (self.buffer() if new else pattern.DocumentRange.GetText(-1)) != text.replace(old, new, 1):
                return 'unproven', 'I could not verify the edit in VS Code.', calls
            if save:
                def current():
                    self.guard()
                    if (not window.holds_cursor(r) or pattern.DocumentRange.GetText(-1) != new
                            or self.disk() != disk or self.indexed() != new):
                        raise pc.Trouble('The file changed before I could save the restored copy.')
                self.key('ctrl+s', current)
                if not self.saved(new):
                    return 'unproven', 'I could not verify the restored file on disk.', 0
        return 'done', playtest.clean(say), calls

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
        if self.saved(before):
            return 'done', f'Saved {os.path.basename(self.path)}.'
        return 'unproven', 'I asked VS Code to save but could not verify the file on disk.'

    def saved(self, before):
        until = time.monotonic() + 3
        while time.monotonic() < until:
            self.me.check()
            try:
                with open(self.path, encoding='utf-8-sig') as saved:
                    if saved.read(len(before)+1) == before and self.file() == self.path:
                        return True
            except (OSError, UnicodeError):
                break
            time.sleep(.08)
        return False
