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
import openfile
from letgo import clock as time
import pc
import undo


BACK = 2                # seconds for the keyboard to come back from the bar, where he typed his request


def returned(me, window):
    """The editor has to be in front again before anything asks where its cursor is."""
    import native
    until = time.monotonic() + BACK
    while (front := native.u.GetForegroundWindow()) and front != window.at['window_id'] and time.monotonic() < until:
        me.check()
        time.sleep(.03)


def opened(me, window, *, refreshed=False):
    """Process first, then the editor's own proof of the file. No title-based dispatch."""
    app = window.app.casefold()
    returned(me, window)
    if app in codeapps.MONACO:
        if not refreshed:
            window.read()
        if not codeapps.workbench(app, getattr(window, 'url', '')):
            raise pc.Trouble('I need a local editor window, not a preview, chat or browser.')
        return Editor(me, window)
    from codecontrol import active
    return active(me, window)


def unhinted(me, window, client, root, focus):
    """While he types, a list of words and snippets can hang at the cursor. The keyboard counts as in that list then, and enter would take one of them: escape puts only the list away."""
    el = root.FindFirst(4, focus)
    if not el or el.CurrentClassName in openfile.BOXES:
        return False
    up = el
    for _ in range(12):
        if 'suggest-widget' in (up.CurrentClassName or '').split():
            break
        if not (up := client.RawViewWalker.GetParentElement(up)):
            return False
    else:
        return False
    window.chord('esc', stay=me.check)
    until = time.monotonic() + .8
    while time.monotonic() < until and not ((el := root.FindFirst(4, focus)) and el.CurrentClassName in openfile.BOXES):
        me.check()
        time.sleep(.03)
    return True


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
    from desktop import command, program_of
    target = target or codeapps.APPS['code.exe']

    def matches(app):
        return codeapps.APPS.get(app.casefold()) == target
    apps = [a for a in desktop.installed().values() if matches(program_of(a))]
    if len(apps) != 1:
        return 'ask', f'Which installation of {target.name} should I use?'
    exe, _ = command(apps[0])
    if not os.path.isabs(exe) or not matches(os.path.basename(exe)) or not os.path.isfile(exe):
        return 'fail', f'I could not find the {target.name} program.'
    if apps[0].get('ambiguous'):
        # Cua also lists a running program as an app beside its Start entry.
        import psutil
        try:
            paths = {os.path.normcase(psutil.Process(x['pid']).exe()) for x in desktop.windows() if matches(x['app_name'])}
        except psutil.Error:
            paths = set()
        listed = {os.path.normcase(os.path.normpath(command(dict(launch_path=x))[0])) for x in apps[0].get('commands', ())}
        if paths != {os.path.normcase(exe)} and listed != {os.path.normcase(os.path.normpath(exe))}:         # one program that is listed twice is no question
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
            try:
                me.window.read()
            except (pc.Trouble, OSError, RuntimeError):
                time.sleep(.15)                 # it is there before its page can be read
                continue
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
        for again in (True, True, False):
            try:
                if hasattr(window, 'chord') and unhinted(me, window, a, self.root, self.focus):
                    window.read()
                break
            except page.comtypes.COMError:      # the list was drawn anew just then
                if not again:
                    raise
                time.sleep(.06)
        until = time.monotonic() + BACK
        while not self.root.FindFirst(4, self.focus) and time.monotonic() < until:
            me.check()                          # in front, and the cursor follows a moment later
            time.sleep(.03)
        self.path = self.file()

    def file(self):
        path, dirty = openfile.tab(self.root, self.root.FindFirst(4, self.focus), self.uia, self.window.title)
        self.dirty = dirty is not False or bool(re.match(r'^[●•*]', self.window.title))
        return path

    def focused(self):
        # After scrolling, the focused Monaco input can be outside Page's visible rows.
        el = self.root.FindFirst(4, self.focus)
        if (not el or el.CurrentIsPassword or el.CurrentControlType != 50004 or el.CurrentClassName not in openfile.BOXES
                or not self.path):
            return None
        if ((el.CurrentName or '') + ',').startswith(os.path.basename(self.path) + ','):
            return el
        known = getattr(self, 'silent', None)
        if known and self.uia.CompareElements(known, el):
            return el                           # its place was looked at; file() watches the tab
        if openfile.silent(el, self.uia, self.window.title, self.path):
            self.silent = el
            return el

    def guard(self):
        self.me.check()
        self.me.person_working(self.window)
        if (not self.path or openfile.private(self.path) or not codeapps.workbench(self.window.app, self.window.url)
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

    def read_buffer(self):
        self.guard()
        with borrow.Clip(self.window) as self.clip:
            return self.buffer()

    def write_buffer(self, before, after, *, restore=False):
        """Keep unsaved changes in Monaco. Never type into the terminal or save over disk."""
        self.guard()
        with borrow.Clip(self.window) as self.clip:
            self.key('ctrl+a')
            if self.selection() != before:
                raise pc.Trouble('The editor changed. I did not paste.')
            if after:
                self.clip.put(after)
            def selected():
                self.guard()
                if restore:
                    restore()
                if after and (not self.clip.ours() or self.clip.text() != after):
                    raise pc.Trouble('The clipboard changed. I did not paste.')
            if after:
                self.key('ctrl+v', selected)
            else:
                self.window.chord('backspace', stay=selected)       # he said yes to just that, so this key asks nothing more
            time.sleep(.08)
            if not after:
                import page
                # Copy with no selection can return a whole line, and page.written
                # reports an unreadable control as empty. Only accept an actual empty range.
                self.guard()
                if getattr(self, 'silent', None):
                    self.key('ctrl+a')          # with text in it this says how much is selected
                    try:
                        self.await_selection(lambda: self.at('Ln 1, Col 1'))
                    except pc.Trouble:
                        return False
                    return True
                pattern = self.focused().GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern)
                if pattern.DocumentRange.GetText(-1) == '':
                    return True
            return self.verify(before, after)

    def verify(self, before, after):
        """One undo only for a changed, stable buffer in the same focused document."""
        actual = self.buffer()
        if actual == after:
            return True
        if actual != before and self.buffer() == actual:
            self.guard()
            self.undo_change()
            now = self.buffer()
            if now == after:                    # it formatted what was pasted, and that alone is taken back
                return True
            if now == before:
                raise pc.Trouble('The editor changed the paste. I restored the previous text.')
        return False

    def undo_change(self):
        self.key('ctrl+z')
        time.sleep(.08)

    def apply(self, before, after, title=None, restore=None):
        if self.me.more_to_come(dict(do='type')) or self.me.risk(dict(do='set', id=None, value=after), self.window):
            return 'fail', 'I left the file alone.'
        if restore:
            def write(old, new):
                restore()
                return self.write_buffer(old, new, restore=restore)
        else:
            write = self.write_buffer
        name = os.path.basename(self.path)
        result = codepatch.apply(self.me.host, self.path, before, after, self.guard, write, title or f'Change {name}?')
        if result[0] == 'done':
            self.changed = before, after
            if restore is None:                 # he sees the place, and not the end or the top of the file
                same = len(os.path.commonprefix((before, after)))
                self.show(after.count('\n', 0, same) + 1)
        return result

    def show(self, line):
        try:
            self.go(line)
        except pc.Trouble:
            self.me.check()                     # the text stands, and only the cursor is somewhere else

    def marked(self):
        """What is selected in an editor that shows nothing: its status bar says whether there is something."""
        if not any(re.match(r'Ln \d.*\([\d.,]+ [^\W\d]+\)', r.get('label') or '') for r in self.window.body if r.get('role') != 'Edit'):
            return ''
        with borrow.Clip(self.window) as self.clip:
            text = self.selection()
        return text if len(text) <= 4000 else ''

    def mark(self, literal):
        if not self.path or openfile.private(self.path):
            return 'fail', 'I need a non-private file in the editor.'
        self.guard()
        return self.select_literal(literal)

    def select_literal(self, literal):
        with borrow.Clip(self.window) as self.clip:
            text = self.buffer()
            start = text.find(literal)
            if len(text) > openfile.MOST or start < 0 or start != text.rfind(literal):
                return 'ask', 'I need text that occurs once in this file. Which passage?'
            self.select(text, start, start + len(literal))
        return 'done', 'Selected the text in ' + os.path.basename(self.path) + '.'

    def go(self, line):
        """The cursor to the start of this line, however long the file is. Its own box for that is the only one that opens with a colon in it."""
        import page
        edits = self.uia.CreatePropertyCondition(page.KIND, 50004)

        def box():
            found = self.root.FindAll(4, edits)
            return next((e for e in map(found.GetElement, range(found.Length)) if (e.GetCurrentPropertyValue(page.VALUE) or '').startswith(':')), None)

        def holds(value):
            def check():
                self.me.check()
                self.me.person_working(self.window)
                at, el = box(), self.root.FindFirst(4, self.focus)
                if not at or at.GetCurrentPropertyValue(page.VALUE) != value or not el or el.CurrentControlType not in (50004, 50007):
                    raise pc.Trouble('I could not go to that line in VS Code, so I left the file alone.')
            return check

        def until(ready, wait=1.5):
            end = time.monotonic() + wait
            while not (got := ready()):
                self.me.check()
                if time.monotonic() >= end:
                    raise pc.Trouble('I could not go to that line in VS Code, so I left the file alone.')
                time.sleep(.02)
            return got
        self.key('ctrl+g')
        until(box)
        said = ':'
        for sign in str(line):
            self.key(sign, holds(said))
            said += sign
            until(lambda: (at := box()) and at.GetCurrentPropertyValue(page.VALUE) == said)
        self.key('enter', holds(said))
        until(lambda: not box() and self.at(f'Ln {line}, Col 1', f'Ln {line:,}, Col 1'))
        self.guard()

    def at(self, *labels):
        """The status bar says so. Some versions write a line as 3804 and others as 3,804."""
        import page
        return next(filter(None, (self.root.FindFirst(4, self.uia.CreatePropertyCondition(page.NAME, x)) for x in dict.fromkeys(labels))), None)

    def select(self, text, start, end):
        import page
        line = text.count('\n', 0, start) + 1
        column = text.rfind('\n', 0, start) + 1
        prefix = text[column:start]
        self.key('ctrl+home')
        if far := line > 200:
            self.go(line)
        # Right skips groups of spaces in Monaco's indentation. Home from
        # column one lands after the indent, independent of the tab size.
        for key, count in [('down', 0 if far else line-1), ('home', int(prefix != prefix.lstrip())), ('right', len(prefix.lstrip())), ('shift+right', end-start)]:
            for i in range(count):
                if i % 32 == 0:
                    self.guard()
                self.me.check()
                self.key(key, self.me.check)
        if self.selection() != text[start:end]:
            raise pc.Trouble('The selected text differs from the request. I did not type.')
        # Verify the position too. Two numbers can have the same old value.
        length = page.units(text[start:end])
        column = page.units(prefix) + length + 1
        def selected():
            return self.at(f'Ln {line}, Col {column} ({length} selected)', f'Ln {line:,}, Col {column:,} ({length} selected)')
        self.await_selection(selected)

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
                return f.read(openfile.MOST + 1)
        except (OSError, UnicodeError):
            return None

    def indexed(self):
        """Discard only unstaged edits. Never run filters or write the index."""
        import deeds
        folder, name = os.path.split(self.path)
        source = ':./' + name
        size = deeds.git(folder, 'cat-file', '-s', source)
        if size and size.strip().isdigit() and int(size) <= openfile.MOST:
            text = deeds.git(folder, 'cat-file', 'blob', source)
            if text is not None and not text.startswith('version https://git-lfs.github.com/spec/'):
                return text.removeprefix('\ufeff').replace('\r\n', '\n')

    def change(self, *, discard=False, unsaved_only=False):
        """A single reversible paste. Only an approved Git discard writes to disk."""
        import codeintent
        if not discard:
            import deskwork
            action = deskwork.intent(self.window.app.casefold(), self.me.goal)
            if codeintent.owns(self.window, self.me.goal, action):
                return codeintent.resolve(self, action, edit_only=True)
            return None
        if not openfile.focused(self):
            return 'fail', 'I need the cursor in the file.', 0
        self.me.host.private()
        text = self.read_buffer()
        disk = self.disk()
        if disk is None or not text or max(len(text), len(disk)) > openfile.MOST:
            return 'fail', 'I could not safely compare this file with its saved copy.', 0
        save = text == disk
        if save and (unsaved_only or re.search(r'\b(?:unsaved|saved)\b', self.me.goal, re.I)):
            return 'answer', 'There are no unsaved changes in this file.', 0
        if save and not openfile.fits(self.window):
            return 'fail', 'I cannot safely restore the Git index in this editor.', 0
        new = self.indexed() if save else disk
        if new is None or '\0' in new or '\ufffd' in new or '\r' in new:
            return 'fail', 'I could not find a safe version to restore for this file.', 0
        if text == new:
            return 'answer', 'There are no unstaged changes in this file.', 0
        title = ('Discard unstaged changes and save the version from the Git index' if save else
                 'Discard unsaved changes and restore the version on disk')

        def current():
            self.guard()
            if self.disk() != disk or save and self.indexed() != new:
                raise pc.Trouble('The saved version changed, so I left the editor alone.')

        status, say = self.apply(text, new, title, current)
        if status != 'done':
            return status, say, 0
        if save:
            def ready():
                current()
                if self.read_buffer() != new:
                    raise pc.Trouble('The file changed before I could save the restored copy.')
            self.key('ctrl+s', ready)
            if not self.saved(new):
                return 'unproven', 'I could not verify the restored file on disk.', 0
        return 'done', f'Discarded {"unstaged" if save else "unsaved"} changes in {os.path.basename(self.path)}.', 0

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
        if len(before) > openfile.MOST:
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
            status, say = self.apply(before, after)
            if status != 'done':
                return status, say
        return 'done', ' and '.join(f'{name} is {value}' for name, value in changes) + '.'

    def back(self):
        """The last edit made here goes back, unless something else changed since."""
        was, now = self.changed
        with borrow.Clip(self.window) as self.clip:
            if self.buffer() != now:
                raise undo.Left('The file changed since, so I left it.')
            self.undo_change()
            if self.buffer() != was:
                raise pc.Trouble('I could not verify that the edit is gone. Look at the file.')

    def edit(self, name, value, previous):
        ext = os.path.splitext(self.path)[1].casefold()[1:]
        if ext not in codevalue.LEX:
            return 'ask', 'Which JSON, Python, Lua, C# or INI file should I edit?'
        text = self.read_buffer()
        if not name:
            if not previous or previous[:3] != (self.hwnd, self.path, fingerprint(text)) or time.monotonic() > previous[4] or previous[5] != self.me.past.job - 1:
                return 'ask', 'Which value should I change? The editor has changed.'
            name = previous[3]
        return self.number(text, name, value, codevalue.find(text, ext, name))

    def number(self, text, name, value, hits):
        if not hits:
            return 'ask', f'I could not find a number named {name} here. Which field do you mean?'
        if len(hits) > 1:
            lines = ', '.join(str(text.count('\n', 0, at) + 1) for at, _ in hits[:4])
            return 'ask', f'I found {len(hits)} matches for {name}, on lines {lines}. Which one?'
        start, end = hits[0]
        after = text[:start] + value + text[end:]
        if text != after:
            status, say = self.apply(text, after)
            if status != 'done':
                return status, say
        self.me.last_number = self.hwnd, self.path, fingerprint(after), name, time.monotonic() + 120, self.me.past.job
        return 'done', f'{name} is {value} in {os.path.basename(self.path)}.'

    def save(self):
        if not self.path:
            return 'ask', 'Which file should I save?'
        return self.stored(lambda: self.key('ctrl+s'))

    def stored(self, store):
        """Saved, and on disk is what the editor shows. One that formats the file on the way shows something else than before."""
        try:
            stamp = os.stat(self.path).st_mtime_ns
        except OSError:
            stamp = None
        with borrow.Clip(self.window) as self.clip:
            before = self.buffer()
            store()
            done = self.saved(before, stamp)
            if done is None:
                done = self.saved(self.buffer())
        if done:
            return 'done', f'Saved {os.path.basename(self.path)}.'
        return 'unproven', 'I asked the editor to save but could not verify the file on disk.'

    def saved(self, before, stamp=None):
        """stamp: when the file was written before. None as an answer: it was written since, with something else in it."""
        until = time.monotonic() + 3
        while time.monotonic() < until:
            self.me.check()
            try:
                with open(self.path, encoding='utf-8-sig') as saved:
                    if saved.read(len(before)+1) == before and self.file() == self.path:
                        return True
                if stamp and os.stat(self.path).st_mtime_ns != stamp:
                    return None
            except (OSError, UnicodeError):
                break
            time.sleep(.08)
        return False
