"""Edit the focused file. Monaco's UIA value is only an IME buffer.
Read the actual selection before typing, and the entire result afterwards.
"""
import hashlib
import os
import re
import subprocess

import borrow
import codeapps
import codepatch
import codevalue
from letgo import clock as time
import pc


def opened(me, window, *, refreshed=False):
    """Process first, then the editor's own proof of the file. No title-based dispatch."""
    app = window.app.casefold()
    if app in codeapps.MONACO:
        if not refreshed:
            window.read()
        if not codeapps.workbench(app, getattr(window, 'url', '')):
            raise pc.Trouble('I need a local editor window, not a preview, chat or browser.')
        return Editor(me, window)
    from codecontrol import active
    return active(me, window)


def change(me, window, *, discard):
    return opened(me, window).change(discard=discard)


def perform(me, window, desktop, action):
    if action == 'folder':
        return folder(me, window, desktop)
    if action == 'terminal':
        return terminal(me, window)
    previous, me.last_number = getattr(me, 'last_number', None), None
    editor = opened(me, window)
    if action == 'save':
        return editor.save()
    if action[0] is None:
        return editor.mark(action[1])
    if action[1] is None:
        return editor.assignment(action[0])
    if isinstance(action[0], tuple):
        return editor.edit_pair(action)
    return editor.edit(*action, previous)


def folder(me, window, desktop):
    import carry
    target = codeapps.destination(me.goal)
    if not target:
        return 'ask', 'Which editor should I use?'
    hwnd = window.at['window_id']
    path = carry.shows(hwnd, '')[0]
    if not path or not os.path.isabs(path) or path.startswith('\\\\') or not os.path.isdir(path):
        return 'ask', f'Which local folder should I open in {target.name}?'
    return open_project(me, desktop, path, lambda: carry.shows(hwnd, '')[0] == path, target)


def open_project(me, desktop, path, same, target=None):
    from desktop import program_of
    target = target or codeapps.APPS['code.exe']

    def matches(app):
        return codeapps.APPS.get(app.casefold()) == target
    apps = [a for a in desktop.installed().values() if matches(program_of(a))]
    if len(apps) != 1:
        return 'ask', f'Which installation of {target.name} should I use?'
    exe = apps[0]['launch_path'].strip('"')
    if not os.path.isabs(exe) or not matches(os.path.basename(exe)) or not os.path.isfile(exe):
        return 'fail', f'I could not find the {target.name} program.'
    if apps[0].get('ambiguous'):
        # Cua also lists a running program as an app beside its Start entry.
        import psutil
        try:
            paths = {os.path.normcase(psutil.Process(x['pid']).exe()) for x in desktop.windows() if matches(x['app_name'])}
        except psutil.Error:
            paths = set()
        if paths != {os.path.normcase(exe)}:
            # A Store alias and a Start shortcut can share the same name.
            # Don't guess they're the same executable or use an answer as a path.
            before = os.stat(exe)
            if not me.approve(f'Several shortcuts say {target.name}. Open this folder with this program', exe + '\n' + path):
                return 'declined', 'I did not open that project.'
            me.check()
            if os.stat(exe) != before:
                return 'fail', f'The {target.name} program changed before I could open the project.'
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
        if not matches(x['app_name']) or name not in x['title'].casefold().split(' - '):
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
            return 'done', f'Opened {os.path.basename(path)} in {target.name}.'
        time.sleep(.15)
    return 'unproven', f'I started {target.name} but could not verify the folder.'


def terminal(me, window):
    def terminals():
        return [r for r in window.read().rows.values() if r['role'] == 'Edit' and re.match(r'Terminal \d+\b', r.get('label') or '')]
    before = terminals()
    if not codeapps.workbench(window.app, window.url):
        return 'fail', 'I need the terminal in a local editor window.'
    buttons = [i for i, r in window.rows.items() if r['role'] == 'Button' and r.get('label') == 'Kill Terminal' and r.get('enabled') is not False]
    if len(buttons) != 1 or len(before) != 1:
        return 'ask', 'Which editor terminal should I close? Bring it into view first.'
    me.act(dict(do='click', id=buttons[0]), window)
    end = time.monotonic() + 2
    while time.monotonic() < end:
        me.check()
        if not terminals() and not any(r.get('label') == 'Kill Terminal' for r in window.rows.values()):
            return 'done', 'Closed the terminal in the editor.'
        time.sleep(.08)
    return 'unproven', 'The editor terminal still appears to be open. Check for a running process.'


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

    def focused(self):
        # After scrolling, the focused Monaco input can be outside Page's visible rows.
        el = self.root.FindFirst(4, self.focus)
        if (el and not el.CurrentIsPassword and el.CurrentControlType == 50004
                and el.CurrentClassName in ('native-edit-context', 'inputarea monaco-mouse-cursor-text')
                and ((el.CurrentName or '') + ',').startswith(os.path.basename(self.path) + ',')):
            return el

    def guard(self):
        import playtest
        self.me.check()
        self.me.person_working(self.window)
        if (not self.path or playtest.SECRET.search(self.path) or not codeapps.workbench(self.window.app, self.window.url)
                or not hasattr(self.window, 'chord') or not self.focused() or self.path != self.file()):
            raise pc.Trouble('The same file must still have the cursor in the editor.')
        self.me.check()

    def key(self, keys, stay=None):
        step = dict(do='key', keys=keys)
        if self.me.risk(step, self.window):
            raise pc.Trouble('I left the editor alone because that key needs confirmation.')
        self.window.chord(keys, stay=stay or self.guard)

    def selection(self):
        text = self.clip.copied(lambda: self.key('ctrl+c'), wait=1)
        if self.clip.owed or text is None:
            raise pc.Trouble('I could not read the selection back from the editor.')
        return text.replace('\r\n', '\n')

    def buffer(self):
        self.key('ctrl+a')
        try:
            return self.selection()
        finally:
            self.key('left')

    def synchronized_buffer(self, pattern):
        """Wait for both motions in UIA before asking it to select a different range."""
        self.key('ctrl+a')
        text = self.selection()
        def matches(value):
            ranges = pattern.GetSelection()
            return ranges.Length == 1 and ranges.GetElement(0).GetText(-1) == value
        self.await_selection(lambda: matches(text))
        self.key('left')
        self.await_selection(lambda: matches('') and pattern.DocumentRange.GetText(-1) in (text, text + '\n'))
        return text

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

    def mark(self, literal):
        import playtest
        if not self.path or playtest.SECRET.search(self.path):
            return 'fail', 'I need a non-private file in the editor.'
        self.guard()
        return self.select_literal(literal)

    def select_literal(self, literal):
        with borrow.Clip(self.window) as self.clip:
            text = self.buffer()
            start = text.find(literal)
            if len(text) > 48000 or start < 0 or start != text.rfind(literal):
                return 'ask', 'I need text that occurs once in this file. Which passage?'
            self.navigate(text, start, start + len(literal))
        return 'done', 'Selected the text in ' + os.path.basename(self.path) + '.'

    def navigate(self, text, start, end):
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
            raise pc.Trouble('The selected text differs from the request. I did not type.')
        # Verify the position too. Two numbers can have the same old value.
        length = page.units(text[start:end])
        label = f'Ln {line:,}, Col {page.units(prefix) + length + 1:,} ({length} selected)'
        position = self.uia.CreatePropertyCondition(page.NAME, label)
        def selected():
            return self.root.FindFirst(4, position)
        self.await_selection(selected)
        return selected

    def replace(self, text, start, end, value):
        selected = self.navigate(text, start, end)
        def still_selected():
            self.guard()
            if not selected():
                raise pc.Trouble('I could not verify the selected line and column. I did not type.')
            if self.clip.text() != value:
                raise pc.Trouble('The clipboard changed. I did not paste.')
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
                raise pc.Trouble('I could not verify the selection in the editor. I did not type.')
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
        if not r and self.path and hasattr(window, 'chord') and (el := self.focused()):
            # Same UIA predicate as guard(); an off-screen edit has no Page row ID.
            r = dict(el=el, id=None, label=el.CurrentName)
        elif r and not window.monaco(r):
            r = None
        if (not self.path or playtest.SECRET.search(self.path) or not r
                or not codeapps.workbench(window.app, window.url)
                or not (r['label'] + ',').startswith(os.path.basename(self.path) + ',')):
            if discard:
                return 'fail', 'I need the cursor in an open file to edit it.', 0
            return None
        self.guard()
        me.host.private()
        pattern = r['el'].GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern)
        save = False
        if discard:
            with borrow.Clip(window) as self.clip:
                text = self.synchronized_buffer(pattern)
            disk = self.disk()
            if disk is None or not text or len(text) > 48000 or len(disk) > 48000:
                return 'fail', 'I could not safely compare this file with its saved copy.', 0
            save = text == disk
            if save and re.search(r'\b(?:unsaved|saved)\b', me.goal, re.I):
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

        # Older Electron textareas expose one virtual final newline, even
        # before Select All. Only a real full Copy establishes the file's EOF.
        document = pattern.DocumentRange.GetText(-1) if discard else text
        if discard and document not in (text, text + '\n'):
            return 'fail', 'The editor changed. I did not paste.', calls

        def unchanged():
            self.guard()
            if not window.holds_cursor(r) or pattern.DocumentRange.GetText(-1) != document:
                raise pc.Trouble('The editor changed. I did not paste.')

        position = None
        def selected():
            selection = pattern.GetSelection()
            return (selection.Length == 1 and selection.GetElement(0).GetText(-1) == old
                    and (position is None or position()))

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
                copied = self.synchronized_buffer(pattern)
                if text not in (copied, copied + '\n') or old not in copied:
                    return 'fail', 'I could not verify the entire file, so I did not paste.', calls
                text = copied
                # Let the workbench publish the collapsed selection before moving it again.
                self.await_selection(lambda: not (window.marked(r) or ('?',))[0])
                document = pattern.DocumentRange.GetText(-1)
                if document not in (text, text + '\n'):
                    return 'fail', 'The editor changed. I did not paste.', calls
                # Electron can ignore UIA Select for an off-screen match. Use
                # the same checked motion as numeric edits for small spans.
                start = text.index(old)
                if ('\n' not in old and len(old) <= 160 and text.count('\n', 0, start) < 500
                        and start - text.rfind('\n', 0, start) <= 500):
                    position = self.navigate(text, start, start + len(old))
                else:
                    match = pattern.DocumentRange.FindText(old, False, False)
                    if not match or match.GetText(-1) != old:
                        return 'fail', 'I could not select the exact text in the editor.', calls
                    match.Select()
            self.await_selection(selected)
            if position is None and self.selection() != old:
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
                return 'unproven', 'I could not verify the edit in the editor.', calls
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

    def explain(self):
        import playtest
        self.me.host.private()
        text = self.read_buffer()
        answer, calls = codepatch.ask(self.me.host, codepatch.EXPLAIN, self.me.goal,
                                      os.path.basename(self.path), text, self.guard)
        if not answer.strip():
            return 'fail', 'I could not explain that function from this file.', calls
        if self.read_buffer() != text:
            return 'fail', 'The file changed while I was reading it.', calls
        return 'answer', playtest.clean(answer.strip()), calls

    def assignment(self, name):
        ext = os.path.splitext(self.path)[1].casefold()[1:]
        if ext not in codevalue.LEX:
            return 'fail', 'I cannot search for a numeric assignment in this type of file.'
        text = self.read_buffer()
        hits = codevalue.find(text, ext, name)
        if len(hits) != 1:
            return 'ask', f'I could not identify one numeric assignment to {name}. Which one?'
        start, end = hits[0]
        line = text.count('\n', 0, start) + 1
        return 'answer', f'{name} is set to {text[start:end]} on line {line}.'

    def edit_pair(self, changes):
        """Resolve both against one snapshot before one reversible replacement."""
        ext = os.path.splitext(self.path)[1].casefold()[1:]
        if ext not in codevalue.LEX:
            return 'ask', 'Which JSON, Python, Lua, C# or INI file should I edit?'
        before = self.read_buffer()
        if len(before) > 48000:
            return 'fail', 'That file is too large for one edit.'
        spans = []
        for name, value in changes:
            hits = codevalue.find(before, ext, name)
            if len(hits) != 1:
                return 'ask', f'I need a single number named {name}. Which field do you mean?'
            spans.append((*hits[0], value))
        (a, b, first), (c, d, second) = sorted(spans)
        if b > c:
            return 'ask', 'Both names point to the same number. Which value do you want?'
        after = before[:a] + first + before[b:c] + second + before[d:]
        if after != before:
            if self.me.more_to_come(dict(do='type')) or self.me.risk(dict(do='set', id=None, value=after), self.window):
                return 'fail', 'I left the file alone.'
            if not self.write_buffer(before, after):
                return 'unproven', 'I could not verify both changes. Please check before saving.'
        return 'done', ' and '.join(f'{name} is {value}' for name, value in changes) + '.'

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
        return 'unproven', 'I asked the editor to save but could not verify the file on disk.'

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
