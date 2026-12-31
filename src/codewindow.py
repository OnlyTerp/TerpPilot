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
import openfile
from letgo import clock as time
import pc
import undo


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


def change(me, editor, *, discard=False):
    """The change he asked for, or nothing when this cannot make it and the file is as it was: then the brain does it with the keys, as in any other program."""
    was = None if discard else getattr(openfile.of(editor.window), 'line', None)
    try:
        result = editor.change(discard=discard)
    except pc.Trouble as e:
        if discard or editor.pasted:
            raise
        result = 'fail', str(e)
    if was and editor.moved and not (result and result[0] == 'done'):
        editor.back_to(was)                     # reading all of it went to the top, and "this function" is where he was
    if result and result[0] == 'fail' and not discard:
        me.emit('repair', why=f'openfile: {result[1]}')
        me.by_hand = me.goal
        return None
    return result


def before(me):
    """What was said until now, and what the last page or file was found to say: that answer is spoken by the reader itself and stands in no talk."""
    said = [str(x)[:1500] for x in getattr(me, 'said_before', ())[-5:]]
    at, found = getattr((getattr(me.host, 'addons', None) or {}).get('reader'), 'answered', (0, ''))
    if found and time.monotonic() - at < 180 and not any(found[:300] in x for x in said):
        said.append(f'assistant: {found[:1500]}')
    return said


def fingerprint(text):
    return hashlib.sha256(text.encode('utf-8')).digest()


SETTLES = .15           # seconds after it moved its own cursor in which VS Code passes over a selection that comes from outside; it is 0.1 in its source
TRIES = 3               # so often the old words alone are marked, then all of the file


class Editor:
    pasted = moved = False  # did something of ours go in, and is his cursor somewhere else

    def __init__(self, me, window):
        import page
        self.me, self.window = me, window
        self.hwnd = window.at['window_id']
        self.uia = a = page.client()
        self.root = a.ElementFromHandle(self.hwnd)
        self.focus = a.CreatePropertyCondition(page.FOCUS, True)
        self.path = self.file()

    def file(self):
        return openfile.tab(self.root, self.root.FindFirst(4, self.focus))[0]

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
        self.moved = True
        self.key('ctrl+a')
        try:
            return self.selection()
        finally:
            self.key('left')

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
            self.window.chord(sign, stay=holds(said))
            said += sign
            until(lambda: (at := box()) and at.GetCurrentPropertyValue(page.VALUE) == said)
        self.window.chord('enter', stay=holds(said))
        until(lambda: not box() and self.at(f'Ln {line}, Col 1', f'Ln {line:,}, Col 1'))
        self.guard()

    def back_to(self, line):
        """Only for his eyes and his next words: what was done stands without it."""
        if line > 1:
            try:
                self.go(line)
            except pc.Trouble:
                pass

    def at(self, *labels):
        """The status bar says so. Some versions write a line as 3804 and others as 3,804."""
        import page
        return next(filter(None, (self.root.FindFirst(4, self.uia.CreatePropertyCondition(page.NAME, x)) for x in dict.fromkeys(labels))), None)

    def replace(self, text, start, end, value):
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
                self.window.chord(key, stay=self.me.check)
        if self.selection() != text[start:end]:
            raise pc.Trouble('The number under the cursor changed. I did not type.')
        # Verify the position too. Two numbers can have the same old value.
        column = page.units(prefix) + end-start + 1
        def selected():
            return self.at(f'Ln {line}, Col {column} ({end-start} selected)', f'Ln {line:,}, Col {column:,} ({end-start} selected)')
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
        if (box := openfile.box(window)) and box.get('unseen') and box['focused']:
            r = box
        if (not self.path or playtest.SECRET.search(self.path) or not r or not window.monaco(r)
                or not window.url.startswith('vscode-file://vscode-app/')
                or not r.get('unseen') and not (r['label'] + ',').startswith(os.path.basename(self.path) + ',')):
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
            file = openfile.of(window)
            if not file or file.path != self.path or not (file.text.strip() or file.blind):
                return None
            picked_by_him = ''
            if file.blind and (file.marks or not file.whole):
                with borrow.Clip(window) as self.clip:
                    if file.marks:
                        picked_by_him = self.selection()
                    if not file.whole:
                        file.text, file.whole = self.buffer(), True
            # Only a part of a long file shows. The saved copy has the rest, if nothing in it is changed.
            text = file.text if file.whole else file.shown
            mark = window.marked(r)
            cursor = {}
            if file.blind:
                cursor.update(selection=picked_by_him, line=file.line)
            elif mark:
                cursor.update(selection=mark[0], line=file.line)
                if file.shown.endswith(mark[0] + mark[1]) and text == file.shown:
                    cursor.update(line=text.count('\n', 0, len(text) - len(mark[0]) - len(mark[1])) + 1)
            part = {}
            if len(text) > codepatch.MOST or not file.whole:
                rows, at = text.split('\n'), file.line if file.whole and file.line else 0
                near = '\n'.join(rows[max(0, at - 40):at + 40]) if at else file.shown if len(file.shown) < 12000 else ''
                part = dict(part=codepatch.passages(text, me.goal, near), near=near)
            if codepatch.LEANS.search(me.goal) and (said := before(me)):
                cursor.update(said_before=said, line=file.line)
            edit = codepatch.plan(me.host, me.goal, os.path.basename(self.path), text, self.guard, **part, **cursor)
            if not edit:
                return None
            if isinstance(edit, str):
                return 'ask', edit, 1
            old, new, say = edit
        calls = int(not discard)
        steers = not discard and openfile.STEERS.search(self.path)
        if me.more_to_come(dict(do='type')) or not steers and me.risk(dict(do='set', id=r['id'], value=new), window):
            return 'fail', 'I left the file alone.', calls
        if steers:
            if me.host.approve(f'Change {os.path.basename(self.path)}, which tells agents and tools what to do', f'Replace:\n{old}\nWith:\n{new}') is not True:
                return 'declined', 'I left the file alone.', calls

        document, far, whole = text if discard else file.shown, False, False
        blind = bool(r.get('unseen')) or not discard and file.blind      # Windows cannot tell what stands or is marked there. What the editor copies can

        def same(now):
            # Of a long file there is one page, and its last line break comes and goes.
            return now == document or far and now.count(old) == 1 and now.rstrip('\n') in text

        def unchanged():
            self.guard()
            if not window.holds_cursor(r) or not same(pattern.DocumentRange.GetText(-1)):
                raise pc.Trouble('The editor changed. I did not paste.')

        def selected():
            selection = pattern.GetSelection()
            return selection.Length == 1 and selection.GetElement(0).GetText(-1) == old

        def ready():
            if whole:                           # what is marked was all of it a moment ago, and of a long file Windows only sees one page
                self.guard()
                if discard and (self.disk() != disk or save and self.indexed() != new):
                    raise pc.Trouble('The saved version changed, so I left the editor alone.')
                if not window.holds_cursor(r) or new and (not self.clip.ours() or self.clip.text() != new):
                    raise pc.Trouble('The editor or the clipboard changed. I did not paste.')
                self.pasted = True
                return
            unchanged()
            if discard and (self.disk() != disk or save and self.indexed() != new):
                raise pc.Trouble('The saved version changed, so I left the editor alone.')
            if not selected() or new and (not self.clip.ours() or self.clip.text() != new):
                raise pc.Trouble('The selection or clipboard changed. I did not paste.')
            self.pasted = True

        with borrow.Clip(window) as self.clip:
            if not blind:
                unchanged()
            if discard:
                # Monaco's UIA Select on DocumentRange can omit the final line break.
                self.key('ctrl+a')
            else:
                full = self.buffer()
                if full != text and (file.whole or text.strip('\n') not in full):
                    return 'fail', 'I could not verify the entire file, so I did not paste.', calls
                text = full
                if text.count(old) != 1:            # only a part of it was known until now
                    return 'ask', 'That text occurs more than once in this file. Which one do you mean?', calls
                line = text.count('\n', 0, text.index(old)) + 1
                if far := not blind and text.count('\n') >= openfile.PAGE - 1:
                    self.go(line)

                def picked():
                    """Mark the old words the way a screen reader does. Did the editor itself take that? What it copies tells, not what Windows says is marked."""
                    nonlocal document
                    # Reading all of it marked everything. VS Code tells later that it is unmarked
                    # again, and until then that would undo the selection made here.
                    self.await_selection(lambda: not (window.marked(r) or ('?',))[0])
                    if far:                     # the page of that line comes a moment after the line number
                        self.await_selection(lambda: same(pattern.DocumentRange.GetText(-1)))
                    time.sleep(SETTLES)
                    document = pattern.DocumentRange.GetText(-1)
                    if document not in (text, text + '\n') and not same(document):
                        raise pc.Trouble('The editor changed. I did not paste.')
                    match = pattern.DocumentRange.FindText(old, False, False)
                    if not match or match.GetText(-1) != old:
                        return False
                    match.Select()
                    self.await_selection(selected)
                    if self.selection() != old:
                        return False
                    # Marked down to the end, the text has one more line for Windows than before.
                    document = pattern.DocumentRange.GetText(-1)
                    return document in (text, text + '\n') or same(document)
                for _ in range(0 if blind else TRIES):
                    try:
                        if picked():
                            break
                    except pc.Trouble:          # late, or cut off by a page of the file: the check below looks at all of it again
                        pass
                    self.key('left')            # the same selection once more would be no news to the editor
                else:
                    whole, old, new = True, text, text.replace(old, new, 1)
                    self.key('ctrl+a')
                    if self.selection() != text:
                        return 'fail', 'The editor changed. I did not paste.', calls
            if discard and blind:
                whole = True
                if self.selection() != old:
                    return 'fail', 'The editor changed. I did not paste.', calls
            elif discard:
                self.await_selection(selected)
                if self.selection() != old:
                    return 'fail', 'The selection changed. I did not paste.', calls
                # Ctrl+A exposes a virtual last line in the UIA document, not in
                # the selection. Pin that representation until the paste.
                document = pattern.DocumentRange.GetText(-1)
                if document not in (text, text + '\n'):
                    return 'fail', 'The editor changed. I did not paste.', 0
            if new:
                self.clip.put(new)
            if new:
                self.key('ctrl+v', ready)
            else:
                window.chord('backspace', stay=ready)       # it takes out just what he told it to: that needs no second question, as this key does elsewhere
            time.sleep(.08)
            result = text.replace(old, new, 1)
            now = self.buffer() if new or not discard or blind else pattern.DocumentRange.GetText(-1)
            if now != result:
                if discard:
                    return 'unproven', 'I could not verify the edit in VS Code.', calls
                if now != text:                 # a formatter took part, for example
                    self.key('ctrl+z')
                    time.sleep(.08)
                    if self.buffer() != text:
                        return 'unproven', 'VS Code did not take the edit exactly, and I could not make sure that it is out again. Look at the file.', calls
                self.pasted = False
                return 'fail', 'VS Code did not take the edit exactly. The file is as it was.', calls
            self.changed = text, result
            if not discard:
                self.back_to(line)              # reading it all back went to the top
            if save:
                def current():
                    self.guard()
                    if (not window.holds_cursor(r) or not blind and pattern.DocumentRange.GetText(-1) != new
                            or self.disk() != disk or self.indexed() != new):
                        raise pc.Trouble('The file changed before I could save the restored copy.')
                self.key('ctrl+s', current)
                if not self.saved(new):
                    return 'unproven', 'I could not verify the restored file on disk.', 0
        return 'done', playtest.clean(say), calls

    def back(self):
        """The last edit made here goes back, unless something else changed since."""
        was, now = self.changed
        with borrow.Clip(self.window) as self.clip:
            if self.buffer() != now:
                raise undo.Left('The file changed since, so I left it.')
            self.key('ctrl+z')
            time.sleep(.08)
            if self.buffer() != was:
                raise pc.Trouble('I could not verify that the edit is gone. Look at the file.')

    def edit(self, name, value, previous):
        ext = os.path.splitext(self.path)[1].casefold()[1:]
        file = openfile.of(self.window)
        if name and file and file.path == self.path and file.whole and (ext not in codevalue.LEX or not codevalue.find(file.text, ext, name)):
            return None                         # "Make the tax rate 15 percent instead of 13": no name that stands there, so it takes a model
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
