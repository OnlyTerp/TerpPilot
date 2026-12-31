"""Edit the focused file. Monaco's UIA value is only an IME buffer.
Read the actual selection before typing, and the entire result afterwards.
"""
import collections
import hashlib
import os
import re
import subprocess

import activity
import borrow
import codeapps
import codepatch
import codevalue
import letgo
import mandate
import openfile
from letgo import clock as time
import pc
import saves
import small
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


def hints(client, root, focus):
    """While he types, a list of words and snippets can hang at the cursor. For UI Automation the keyboard is in that list then, and not in the file."""
    el = root.FindFirst(4, focus)
    if not el or el.CurrentClassName in openfile.BOXES:
        return False
    up = el
    for _ in range(12):
        if 'suggest-widget' in (up.CurrentClassName or '').split():
            return True
        if not (up := client.RawViewWalker.GetParentElement(up)):
            return False
    return False


def unhinted(me, window, client, root, focus):
    """Enter would take one of that list: escape puts only the list away."""
    if not hints(client, root, focus):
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


def before(me):
    """What was said until now, and what the last page or file was found to say: that answer is spoken by the reader itself and stands in no talk."""
    import playtest
    said = [str(x)[:1500] for x in getattr(me, 'said_before', ())[-5:]]
    at, found = getattr((getattr(me.host, 'addons', None) or {}).get('reader'), 'answered', (0, ''))
    if found and time.monotonic() - at < 180 and not any(found[:300] in x for x in said):
        said.append(f'assistant: {found[:1500]}')
    return [x for x in said if playtest.clean(x) == x]


def fingerprint(text):
    return hashlib.sha256(text.encode('utf-8')).digest()


ROWS = 25               # up to so many lines are marked line by line, which leaves the rest of the file alone. For more it is all of it
READS = frozenset({'ctrl+a', 'ctrl+c', 'left', 'ctrl+z', 'ctrl+y'})
UNDOS = 60              # so many steps back are looked at for the text from before
# He is told these whole only up to 160 letters, see plain.failed
TYPED = 'You typed while I was writing. Your file is as before; type that again.'
BEFORE = 'You used the window meanwhile, so I stopped. Your file is as before.'
HELD = 'You used the window meanwhile, so I left my change out. Nothing of your file is gone. Say it again when you are done.'
USED = BEFORE + ' If you typed, type it again.'
PARTED = ' What you typed is partly in the file, and the rest went into the Go to Line box: look at the top of the file and type it again.'
ASTRAY = ' What you typed just then can be in the file or went into the Go to Line box: look, and type it again if it is missing.'
BOXED = ' What you typed went into the Go to Line box, so type it again.'
STAYED = 'You typed meanwhile, so I left my change out. Nothing of your file is gone. Look whether all you typed is there, and in its place.'
PARTLY = 'You typed while I was reading, so I stopped. Look whether all you typed is there. Nothing else is changed.'
OTHER = 'Your file is NOT as it was: something came in while I was writing. Press Ctrl+Z until it is right, before you save.'
UNKNOWN = 'I could not look at your file again after writing. It may not be as it was: look at it, and Ctrl+Z takes back what is wrong.'
SAVED = ' The saved copy on disk differs from it.'
AFTER = ' You used the window just then, so look whether what you typed is there.'
ALSO = ' Another program wrote this file at the same moment, so look whether its work is there.'
OLDER = 'The editor shows another text than the file on disk. I did not paste.'
WITHOUT = ' What you typed meanwhile is gone, so type that again.'


def grown(text, was):
    """What stands there besides that text, if all of that is still there and what came to it is in one or two places. Else nothing."""
    if len(text) <= len(was):
        return ''
    first = len(os.path.commonprefix((text, was)))
    last = len(os.path.commonprefix((text[first:][::-1], was[first:][::-1])))
    before, there, after = text[first:len(text) - last].partition(was[first:len(was) - last]) if first + last < len(was) else ('', True, text[first:len(text) - last])
    return before + after if there else ''


def astray(text, known, target, piece):
    """Did his click send ours to another place than the marked one? Then all from before stands there and ours as well, or still nearly all of what was to go."""
    letters = lambda x: collections.Counter(''.join(x.split()))
    old, new = map(letters, piece)
    more = letters(grown(text, target))         # with only a word of it marked by him, that word is missing
    return (bool(all_ := grown(text, known)) and not new - letters(all_) if new else (old - more).total() <= max(1, old.total() // 5)) or (
        (old - more).total() <= min(5, old.total() // 2) and (more - old).total() <= 6)


def rows_of(text):
    """Its lines with their ends, the way the editor counts them."""
    return re.findall(r'[^\n]*\n|[^\n]+', text)


def apart(before, after):
    """(the line in which they begin to differ, the lines that differ, what stands there instead). There is always something to mark: a new line comes with the one above it."""
    old, new = rows_of(before), rows_of(after)
    first = last = 0
    while first < min(len(old), len(new)) and old[first] == new[first]:
        first += 1
    while last < min(len(old), len(new)) - first and old[-1 - last] == new[-1 - last]:
        last += 1
    if first == len(old) - last and old:
        first, last = (first - 1, last) if first else (first, last - 1)
    return first + 1, ''.join(old[first:len(old) - last]), ''.join(new[first:len(new) - last])


def carried(before, after, now):
    """The same change in a text that another program has changed meanwhile, or nothing: his yes was for these lines, so they and the three around them have to stand there as they did, once.
    If they stood in two places before, the one that is left can be the other one."""
    line, old, new = apart(before, after)
    rows, count = rows_of(before), len(rows_of(old))
    above, below = ''.join(rows[max(0, line - 4):line - 1]), ''.join(rows[line - 1 + count:line + 2 + count])
    whole = '\n' + above + old + below
    at = ('\n' + now).find(whole)
    if not old or at < 0 or ('\n' + before).count(whole) != 1 or ('\n' + now).find(whole, at + 1) >= 0 or whole[-1:] != '\n' and at + len(whole) <= len(now):
        return None
    at += len(above)
    return now[:at] + new + now[at + len(old):]


class Broken(Exception):
    """His key, his mouse or his stop came while something of ours was marked or on its way. Only safely() may see this."""


class Outside(Exception):
    """Another program, such as an agent or git, wrote this file while it was being changed here."""


class Editor:
    """While all of the file is marked, his next letter takes its place. So it is marked only between two or three keys of ours that follow each other at once,
    in look() and write(), and it is known whether he touched anything meanwhile. loose: something is marked or written and not looked at yet. Whatever
    happens then, his typing, his stop, a lost focus, an error, goes through safely(), which looks at the file and takes back what is wrong before anybody is told anything."""
    pasted = moved = False  # did something of ours go in, and is his cursor somewhere else
    changed = None              # (the text before, the text after) of the edit that was made
    loose = had = False
    known, sure = '', False     # the text from before, and was it read in the editor itself or only on disk
    got = ''                    # what the last look before any trouble copied
    target = line = None        # what is to stand there in the end, and the line he was in
    more = ''                   # what he has to hear besides: where his letters went
    either = False              # taking back: then both texts are fine
    restoring = False           # his changes are thrown away for the saved copy
    base = None                 # the saved copy when this began, whatever stands in the editor
    piece = '', ''              # the lines that change, and what they become
    start, seen, cleared = None, 0, frozenset()         # how often he had used the window when this began, and before the last keys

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
        self.base = openfile.on_disk(self.path) if self.path and not openfile.private(self.path) else None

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
        if keys not in self.cleared:
            self.may(keys)
        self.window.chord(keys, stay=stay or self.guard)

    def may(self, keys):
        if self.me.risk(dict(do='key', keys=keys), self.window):
            raise pc.Trouble('I left the editor alone because that key needs confirmation.')

    # ---- marking all of it
    def inputs(self):
        """How often he has used this window so far."""
        watch = getattr(self.me, 'activity', None)
        return watch.mark(self.hwnd)[0] if watch else 0

    def stopped(self):
        return bool(getattr(self.me, 'halted', False) or getattr(self.me, 'gone', bool)())

    def begin(self, *keys):
        """All that takes time or can say no, before the first key."""
        self.seen, self.had = self.inputs(), self.loose
        self.start = self.seen if self.start is None else self.start
        once = self.cleared & READS             # asking takes 40 ms for each, and in this box the answer for these stays the same
        for x in (*READS - once, *keys):
            self.may(x)
        self.guard()
        self.cleared = READS | set(keys)

    def opening(self):
        """Right before the first key: until here nothing of his was touched."""
        self.loose = self.had
        if self.inputs() != self.seen:
            self.me.person_working(self.window)
            raise Broken()
        if self.stopped():
            raise letgo.Halt()
        self.loose = True

    def still(self):
        if self.inputs() != self.seen or self.stopped():
            raise Broken()

    @staticmethod
    def free():
        """These keys harm nothing, and without them all of it would stay marked."""

    def look(self, first=None):
        """(all that stands in the editor, or nothing; did he leave the window alone meanwhile). Nothing is marked afterwards."""
        self.moved, seen, text = True, self.inputs(), None
        try:
            self.key('ctrl+a', first or self.free)
            text = self.clip.copied(lambda: self.key('ctrl+c', self.free), wait=1)
        finally:
            if self.loose:
                self.key('left', self.free)
        if self.clip.owed or text is None:
            return None, False
        text = text.replace('\r\n', '\n')
        if first:
            self.got = text
        return text, self.inputs() == seen

    def buffer(self):
        self.begin()
        with letgo.through():
            text, clean = self.look(self.opening)
        if text is None:
            raise pc.Trouble('I could not read the text back from the editor.')
        if not clean:
            raise Broken()
        self.loose = self.had
        if not self.loose:
            self.known, self.sure = text, True
        return text

    def goes(self):
        """Right before what is marked gets its new text."""
        self.still()
        if self.foreign():
            raise Outside()
        self.pasted = True

    def write(self, new, ready, rows=0):
        """What is marked now becomes this text. rows: so many lines from the cursor on, and only if they are the ones that are to change. Else it is all of the file. False: other lines stand there.
        ready: the last look at everything else."""
        last = 'ctrl+v' if new else 'backspace'
        if new:
            self.clip.put(new)
        self.begin(*[last] * bool(new), *['shift+down'] * bool(rows))
        if ready:
            ready()
        if new and (not self.clip.ours() or self.clip.text() != new):
            raise pc.Trouble('The clipboard changed. I did not paste.')
        with letgo.through():
            for n in range(rows or 1):
                self.key('shift+down' if rows else 'ctrl+a', self.free if n else self.opening)
            for _ in range(2 * ROWS if rows else 0):
                marked = self.clip.copied(lambda: self.key('ctrl+c', self.free), wait=1)
                marked = (marked or '').replace('\r\n', '\n')
                if marked == self.piece[0]:
                    break
                if not marked or not self.piece[0].startswith(marked):
                    self.key('left', self.free)
                    return False
                self.key('shift+down', self.free)       # a long line goes over several on the screen
            if rows and marked != self.piece[0]:
                self.key('left', self.free)
                return False
            if new and rows:
                self.clip.put(new)              # copying took its place on the clipboard
            if new:
                self.key(last, self.goes)
            else:
                self.window.chord(last, stay=self.goes)     # it takes out just what he told it to: that needs no second question, as this key does elsewhere
        return True

    def foreign(self):
        """Did another program write the file since? What VS Code saves by itself has our change in it, perhaps in another form."""
        if self.base is None or self.inputs() != self.start:         # what he typed can have been saved by itself
            return False
        now, flat = openfile.on_disk(self.path), lambda x: re.sub(r'\s+', '', x)
        if now is None or now in (self.base, self.known, self.target):
            return False
        old, new = map(flat, self.piece)
        return not self.pasted or not (new in flat(now) if new else old not in flat(now))

    def afresh(self):
        """Another program wrote the file: does VS Code show that text by now, with nothing of ours and nothing of his that is not saved?"""
        import page
        self.loose = self.pasted = self.sure = False
        self.target = self.start = None
        end = time.monotonic() + 2.5
        while time.monotonic() < end:
            time.sleep(.3)
            self.me.check()
            try:
                file = openfile.of(self.window.read())
            except (pc.Trouble, page.comtypes.COMError):        # it is drawn anew just then
                continue
            if not file or not file.saved or file.path != self.path or not file.whole:
                continue
            self.known = self.base = file.text
            with borrow.Clip(self.window) as self.clip:
                if self.safely(self.buffer) == file.text:
                    return True
        return False

    def again(self, e, before):
        """What stands there after another program or he came in between, for one more try. Nothing if that cannot be told."""
        from pilot import UserInput             # it imports this
        try:
            return self.afresh() and self.known if isinstance(e, Outside) else self.read_buffer(before)
        except UserInput as x:                  # what the brain is told then is no sentence for him
            raise small.Which(HELD) from x

    def written(self):
        """What stands there after a paste. That can come a moment after its key."""
        end = time.monotonic() + 1.2
        while True:
            time.sleep(.08)
            now = self.buffer()
            if now != self.known or time.monotonic() > end:
                self.loose = now not in (self.known, self.target)
                return now

    def safely(self, work):
        """The one place for everything that can come in between. The clipboard is ours meanwhile."""
        try:
            return work()
        except BaseException as e:
            if not self.loose:
                raise
            stop, was = self.stopped() or isinstance(e, letgo.Halt), self.seen
            how, undone = self.mend(stop or isinstance(e, Outside))
            from pilot import UserInput         # it imports this
            his = isinstance(e, UserInput) or self.inputs() != was
            if stop:
                if not how:
                    self.me.report = self.unproven
                if isinstance(e, letgo.Halt):
                    raise
                raise letgo.Halt() from e
            if how == 'new':
                self.more += (WITHOUT if undone else AFTER if not self.boxed else PARTED if self.parted else BOXED) + self.on_disk(self.base, self.known, self.target) if his else ''
                return True
            if how == 'grown':
                raise small.Which(STAYED) from e
            if how == 'partly':
                raise small.Which(PARTLY) from e
            if how == 'kept':
                self.me.person_working(self.window)
                raise small.Which('You used the window while I was reading, so I stopped. Nothing was changed.') from e
            if not how:
                raise small.Which(self.unproven) from e
            if his:
                raise small.Which(BEFORE + BOXED if self.boxed and not undone else (TYPED if undone else USED) + self.on_disk(self.known)) from e
            if isinstance(e, Broken):
                raise pc.Trouble('Something came in between while I was writing. The file is as it was.') from e
            raise

    def quiet(self, end):
        """He has stopped using this window."""
        watch = getattr(self.me, 'activity', None)
        while watch and time.perf_counter() - watch.mark(self.hwnd)[1] < activity.QUIET:
            if time.monotonic() > end:
                return False
            letgo.pause(.03)
        return True

    def here(self):
        """Do our keys still go into this file? With another program in front no box has the cursor, and VS Code keeps to the one that had it."""
        if self.box():
            self.boxed = True
            self.key('escape', self.free)
            letgo.pause(.1)
        elif hints(self.uia, self.root, self.focus):
            self.key('escape', self.free)
            letgo.pause(.1)
        el = self.root.FindFirst(4, self.focus)
        return self.path == self.file() and (not el or el.CurrentClassName in ('native-edit-context', 'inputarea monaco-mouse-cursor-text'))

    def wiped(self, text):
        """The text from before was never read in the editor. Did what he typed take its place? Else all of it is there."""
        typed = self.inputs() - self.seen
        best = self.known if self.known.strip() else self.got if len(self.got.strip()) > 3 * typed else ''        # what was copied meanwhile can also be a line that he had just put there
        lines = lambda x: collections.Counter(y.strip() for y in x.split('\n') if len(y.strip()) > 3)
        rows = lines(best)                      # he can have pasted lines that stood there as well
        left = rows & lines(text)
        return typed > 0 and (2 * left.total() < rows.total() or 2 * len(left) < len(rows) if rows else len(text.strip()) <= 3 * typed)

    def mend(self, back=False):
        """(what stands there now, how many steps were taken back). 'old': the text from before. 'new': the one that was ordered. 'kept': all of his, with what he typed. Nothing: neither can be proven.
        back: the ordered one is not wanted any more."""
        end, undone, first, last, misses, same = time.monotonic() + (10 if back else 60), 0, None, None, 0, 0
        self.unproven, self.mended, taken = UNKNOWN, None, False
        self.cleared |= {'escape'}
        if not self.sure and '\n' in self.got.strip('\n') and len(self.got.strip()) > 3 * (self.inputs() - self.seen) and not self.wiped(self.got):
            self.known, self.sure, taken = self.got, True, True         # it was copied whole while he typed, and his first letters can be in it already
        with letgo.through():
            while undone <= UNDOS and misses < 40 and time.monotonic() < end:
                try:
                    if not self.quiet(end):
                        break
                    if not self.here():
                        misses += 1
                        letgo.pause(.1)
                        continue
                    marked = self.clip.copied(lambda: self.key('ctrl+c', self.free), wait=.6) if undone and not self.sure else None
                    text, clean = self.look()
                    if text is None or not clean:
                        misses += text is None
                        continue
                    whole = marked is not None and '\n' in text.strip('\n') and marked.replace('\r\n', '\n') == text and not self.wiped(text)        # taking back marks again what was marked: all of it, so this is what stood there before his letter
                    theirs = self.base is not None and text != self.base and text == openfile.on_disk(self.path) and self.foreign()
                    self.mended = self.inputs()
                    self.parted = text != self.target
                    if text == self.known or whole or theirs:
                        taken = taken or bool(whole) and text != self.known         # his first letters stood there already when it was marked
                        self.loose, self.known, self.pasted = False, text, False
                        return ('partly' if undone else 'kept') if taken else 'old', undone
                    if text == self.target and (self.either or not back):
                        self.loose = False
                        return 'new', undone
                    if self.sure and self.inputs() != self.start:       # he typed, and nothing that stood there had to go for it
                        ordered = self.piece[1].strip()         # his letter can stand within it, and then it is not what was ordered
                        whole = self.either or self.pasted and text.count(ordered) >= self.target.count(ordered) and not astray(text, self.known, self.target, self.piece)
                        # After a paste the text from before cannot stand there whole, unless ours went to another place by his click. That is no letter of his, so it goes out.
                        both = [x for x in (None if self.pasted else self.known, self.target if whole else None) if x is not None and grown(text, x)]
                        if both:
                            ours = max(both, key=len) is self.target        # the longer one: the change itself can look like something more in the other
                            self.loose = False
                            if back and ours:
                                self.me.report = 'My change is in the file, and so is what you typed.'
                            return 'new' if ours else 'grown', undone
                    if first is None:
                        first = text
                        if not self.sure and not self.wiped(text):
                            self.loose = False
                            return 'kept', 0
                    self.unproven = OTHER if self.sure else UNKNOWN
                    same = same + 1 if (text, self.inputs()) == last else 0
                    if same > 2:                # there is nothing left to take back. Once or twice it can be the same text that he pasted again
                        undone -= same
                        break
                    last = text, self.inputs()
                    self.key('ctrl+z', self.free)
                    undone += 1
                except Exception:               # it did not answer, or something lies over it
                    misses += 1
                    letgo.pause(.25)
            try:
                for _ in range(undone):         # what is older than this job is his and comes back
                    self.key('ctrl+y', self.free)
                if undone:
                    self.look()
            except Exception:
                pass
        return None, undone

    def on_disk(self, *fine):
        """What he typed over his file can have been saved, by VS Code itself or by him."""
        if self.disk_was is None:
            return ''
        end = time.monotonic() + 2
        while (now := openfile.on_disk(self.path)) not in (None, *fine) and not any(x and grown(now, x) for x in fine):
            if time.monotonic() > end:
                return SAVED
            time.sleep(.05)
        return ''

    boxed = parted = False      # did his letters go into the Go to Line box, and some of them into the file as well
    mended = None               # how often he had used the window when the file was found right again
    disk_was = None             # the saved copy, if it was the same as what stood in the editor

    def selection(self):
        text = self.clip.copied(lambda: self.key('ctrl+c'), wait=1)
        if self.clip.owed or text is None:
            raise pc.Trouble('I could not read the selection back from the editor.')
        return text.replace('\r\n', '\n')

    def box(self):
        """The box of Go to Line, while it is open."""
        import page
        found = self.root.FindAll(4, self.uia.CreatePropertyCondition(page.KIND, 50004))
        return next((e for e in map(found.GetElement, range(found.Length)) if (e.GetCurrentPropertyValue(page.VALUE) or '').startswith(':')), None)

    def go(self, line):
        """The cursor to the start of this line, however long the file is. Its own box for that is the only one that opens with a colon in it."""
        import page
        box, had = None, self.loose

        def shows():
            """What stands in that box, which is looked for only once. Nothing when it is closed."""
            try:
                return box.GetCurrentPropertyValue(page.VALUE) or ''
            except page.comtypes.COMError:
                return ''

        def opens():
            self.loose = had
            self.guard()
            self.seen = self.inputs()
            self.loose = had or self.sure       # what he types now goes into that box and not into his file

        def holds(value):
            def check():
                self.me.check()
                self.me.person_working(self.window)
                if shows() == value and value != said:
                    return                      # the next digit. Before Enter it is also looked up what has the cursor
                el = self.root.FindFirst(4, self.focus)
                if shows() != value or not el or el.CurrentControlType not in (50004, 50007):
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
        self.key('ctrl+g', opens)
        box = until(self.box)
        said, now = f':{line}', ':'
        for sign in str(line):
            self.window.chord(sign, stay=holds(now))
            now += sign
            until(lambda: shows() == now)
        self.window.chord('enter', stay=holds(said))
        until(lambda: self.at(f'Ln {line}, Col 1', f'Ln {line:,}, Col 1') and not self.box())
        self.loose = had

    def show(self, line):
        """The cursor there, only for his eyes and his next words: what was done stands without it. Gives what he has to hear if he used the window meanwhile."""
        from pilot import Stop                  # it imports this
        was = self.inputs()
        if line > 1:
            try:
                self.go(line)
                self.moved = False
            except (pc.Trouble, Stop, letgo.Halt):
                try:
                    with letgo.through():
                        self.boxed = self.close_box()
                except Exception:
                    pass
            self.loose = False
        return '' if self.inputs() == was else ASTRAY if self.boxed else AFTER

    def at(self, *labels):
        """The status bar says so. Some versions write a line as 3804 and others as 3,804."""
        import page
        return next(filter(None, (self.root.FindFirst(4, self.uia.CreatePropertyCondition(page.NAME, x)) for x in dict.fromkeys(labels))), None)

    def await_selection(self, selected):
        # Copy can finish before Electron exposes the new range or line and
        # column. Wait before putting anything on the clipboard for Paste.
        until = time.monotonic() + .6
        while not selected():
            self.guard()
            if time.monotonic() >= until:
                raise pc.Trouble('I could not verify the selection in the editor. I did not type.')
            time.sleep(.02)

    # ---- reading and writing it
    def fresh(self, known, sure=False):
        """Another look or change begins. known: the text as far as it can be told without asking the editor itself. sure: it was read there just now."""
        self.known, self.sure, self.got, self.piece = known, sure, '', ('', '')
        self.loose = self.had = self.pasted = self.either = False
        self.target = self.start = self.mended = None
        self.disk_was = known if known and openfile.on_disk(self.path) == known else None

    def read_buffer(self, known=None):
        """known: what stood there a moment ago, if that is known better than from the disk."""
        self.guard()
        self.fresh(known or openfile.on_disk(self.path) or '')
        typed = self.inputs() > 0               # in this request, before
        try:
            with borrow.Clip(self.window) as self.clip:
                return self.safely(self.buffer)
        except small.Which as e:
            if typed and AFTER not in str(e):
                raise small.Which(str(e) + AFTER) from e
            raise

    def write_buffer(self, before, after, *, restore=False):
        """The one way in which a text gets into the editor: only the lines that differ are written over, or all of it where these cannot be marked.
        What is not saved stays so. restore: the last look before his changes are thrown away for the saved copy."""
        from pilot import UserInput             # it imports this
        self.more, typed, read = '', self.inputs() > 0, False          # in this request, also before
        for again in (not restore, False):
            if not restore:
                mandate.steered(self.me.host, self.path, after)
            self.fresh(before, read)
            try:
                self.guard()
                with borrow.Clip(self.window) as self.clip:
                    done = self.safely(lambda: self.exchange(before, after, restore))
                break
            except Outside as e:                # an agent, git or a formatter: its lines come first, and the same lines are changed in what it wrote
                fresh = again and self.again(e, before)
                if not fresh and e.args:        # a file in another encoding never becomes equal, and nobody else wrote it
                    raise pc.Trouble(str(e)) from e
                if not fresh or not (after := after if fresh == before else carried(before, after, fresh)):
                    self.show_again()
                    raise small.Which(f'Another program changed {os.path.basename(self.path)} at the same moment, so I left my change out. Its work is not lost. Say it again when that program is done.') from e
                before, read = fresh, self.sure
            except UserInput as e:              # he typed before anything was done, and has stopped since. The same lines are changed in what stands there now
                fresh = again and self.again(e, before)
                if not fresh or not (after := after if fresh == before else carried(before, after, fresh)):
                    raise small.Which(HELD) from e
                before, typed, read = fresh, True, self.sure
            except small.Which as e:
                self.show_again()
                if typed or self.mended is not None and self.inputs() != self.mended:          # he typed on after the file was right again, or before we wrote, and that stays
                    raise small.Which(str(e) + AFTER) from e
                raise
            except pc.Trouble:
                if not self.pasted:
                    self.show_again()
                raise
        if done:
            self.changed = self.known, self.target
            if self.moved:
                self.more = self.show(self.place()) or self.more
            if not restore and self.foreign():
                self.more += ALSO               # it wrote after the last look at the text
        return done

    def place(self):
        """The line he is to see: where the text differs from before, or the one he was in."""
        if self.restoring:
            return min(self.line or 1, self.target.count('\n') + 1)
        return self.target.count('\n', 0, len(os.path.commonprefix((self.known, self.target)))) + 1

    def show_again(self):
        """Reading all of it went to the top, and "this function" is where he was."""
        if self.moved and self.line:
            self.show(self.line)

    def exchange(self, before, after, restore):
        """Within safely(). True when exactly that stands there, False when nobody can tell."""
        text = self.buffer()
        if not restore and self.foreign():
            raise Outside()
        if text != before:
            if not restore and not self.inputs():
                disk = openfile.on_disk(self.path)
                if before == self.base == disk:
                    raise Outside(OLDER)        # it was written before the first look, and VS Code has not loaded that yet
                if text == disk:
                    raise Outside()             # it has loaded what another program wrote
            raise pc.Trouble('The editor changed. I did not paste.')
        line, *self.piece = apart(before, after)
        self.target, self.restoring = after, bool(restore)
        if restore:
            getattr(self.me, 'file_edits', {}).pop(os.path.normcase(self.path), None)
        raw = None if restore else saves.raw_bytes(self.path)          # before the paste: the editor may save by itself right after it
        rows = len(rows_of(self.piece[0]))
        if not (0 < rows <= ROWS and self.goes_to(line) and self.write(self.piece[1], restore, rows)):
            self.write(after, restore)
        if not after:
            self.loose = False
            getattr(self.me, 'file_edits', {}).pop(os.path.normcase(self.path), None)
            return self.emptied()
        now, came = self.written(), None if restore else openfile.on_disk(self.path)
        if came is not None and came != self.base and came.count(self.piece[0]) == 1 and now == came.replace(*self.piece, 1):
            self.known, self.target, self.loose = came, now, False         # the other program's lines came in, and ours stand beside them
        elif not restore and self.foreign():
            self.loose = True
            raise Outside()
        if now != self.target:
            self.pasted = now != self.known
            raise pc.Trouble('The editor did not take the change exactly. The file is as it was.')        # with a formatter that takes part in a paste, one step back is what was ordered: safely() finds that
        self.more = self.show(self.place()) or self.more          # he sees that, and not the end or the top of the file
        if not restore and self.foreign():
            self.loose = True
            raise Outside()
        if not restore:
            self.expects(raw, text)
        return True

    def expects(self, raw, text):
        """Keep what the file has to be on disk once it is saved, if every byte of it is known. raw: the file before this change. text: what stood in the editor then.
        With something of his that was not saved the two differ, and then nobody knows it."""
        key, edits = os.path.normcase(self.path), self.me.__dict__.setdefault('file_edits', {})
        before, base, _ = edits.pop(key, (None, None, None))
        if base is None or saves.plain(base) != text:
            before = base = raw
        want = saves.apply_lines(base, *self.piece) if base is not None and saves.plain(base) == text else None
        if want is not None:
            edits[key] = before, want, self.inputs()

    def emptied(self):
        """Copy with no selection can return a whole line, and an unreadable control says nothing as well. Only an actual empty range counts."""
        import page
        self.guard()
        if getattr(self, 'silent', None):
            self.key('ctrl+a')                  # with text in it this says how much is selected
            try:
                self.await_selection(lambda: self.at('Ln 1, Col 1'))
            except pc.Trouble:
                return False
            return True
        pattern = self.focused().GetCurrentPattern(10014).QueryInterface(page.U.IUIAutomationTextPattern)
        return pattern.DocumentRange.GetText(-1) == ''

    def goes_to(self, line):
        """Is the cursor at the start of that line? If its box does not work here, all of the file is marked instead."""
        try:
            self.go(line)
            return True
        except pc.Trouble:
            if self.inputs() != self.seen or self.stopped():
                raise
            self.close_box()
            return False

    def close_box(self):
        if box := self.box():
            self.cleared |= {'escape'}
            self.key('escape', self.free)
        return bool(box)

    def apply(self, before, after, title=None, restore=None):
        """The one place for a change of the open file: his yes to the lines, the writing, and what "undo that" means afterwards."""
        if self.me.more_to_come(dict(do='type')) or self.me.risk(dict(do='set', id=None, value=after), self.window):
            return 'fail', 'I left the file alone.'
        if restore:
            def write(old, new):
                restore()
                return self.write_buffer(old, new, restore=restore)
        else:
            write = self.write_buffer
        name = os.path.basename(self.path)
        # What he typed while the card was up is looked at right before the writing.
        status, say = codepatch.apply(self.me.host, self.path, before, after, self.me.check, write, title or f'Change {name}?')
        if status != 'done':
            return status, say
        if restore:                             # noted without a way back, so that "undo that" does not take something older of his
            undo.note(self.me.host, 'other', f'I discarded your changes in {self.path}')
        else:
            undo.note(self.me.host, 'other', f'the edit in {self.path}', self.back)
        return status, f'Changed {name} in the editor.{self.more}'

    def marked(self):
        """What is selected in an editor that shows nothing: its status bar says whether there is something."""
        if not any(re.match(r'Ln \d.*\([\d.,]+ [^\W\d]+\)', r.get('label') or '') for r in self.window.body if r.get('role') != 'Edit'):
            return ''
        self.fresh('')
        with borrow.Clip(self.window) as self.clip:
            text = self.selection()
        return text if len(text) <= 4000 else ''

    def mark(self, literal):
        if not self.path or openfile.private(self.path):
            return 'fail', 'I need a non-private file in the editor.'
        self.guard()
        return self.select_literal(literal)

    def select_literal(self, literal):
        def work():
            text = self.buffer()
            start = text.find(literal)
            if len(text) > openfile.MOST or start < 0 or start != text.rfind(literal):
                return 'ask', 'I need text that occurs once in this file. Which passage?'
            self.select(text, start, start + len(literal))
            self.loose = False                  # that it is marked is what he wanted
            return 'done', 'Selected the text in ' + os.path.basename(self.path) + '.'
        self.fresh(openfile.on_disk(self.path) or '')
        with borrow.Clip(self.window) as self.clip:
            return self.safely(work)

    def select(self, text, start, end):
        import page
        line, last = text.count('\n', 0, start) + 1, text.count('\n', 0, end) + 1
        prefix, literal = text[text.rfind('\n', 0, start) + 1:start], text[start:end]
        self.key('ctrl+home')
        if far := line > 200:
            self.go(line)
        self.seen = self.inputs()
        # Right skips groups of spaces in Monaco's indentation. Home from
        # column one lands after the indent, independent of the tab size.
        begin = [('down', 0 if far else line-1), ('home', int(prefix != prefix.lstrip())), ('right', len(prefix.lstrip()))]
        rows = [('shift+down', last - line), ('shift+end', 1)]          # whole lines at once, where it ends with one
        for way in (rows, None) if last > line and text[end:end + 1] in ('\n', '') else (None,):
            for key, count in [*begin, *(way or [('shift+right', len(literal))])]:
                self.loose = self.loose or key.startswith('shift')
                for i in range(count):
                    if i % 32 == 0:
                        self.guard()
                    self.me.check()
                    self.key(key, self.me.check)
            if self.selection() == literal:
                break
            if way is None:
                raise pc.Trouble('The selected text differs from the request. I did not type.')
            self.key('ctrl+home')
            if far:
                self.go(line)
        # Verify the position too. Two numbers can have the same old value.
        length = page.units(literal)
        before = text[text.rfind('\n', 0, end) + 1:end]
        column = page.units(before) + 1
        plain = re.fullmatch('[ -~]*', before)              # a tab or an emoji takes more than one column there, how many is his setting. The text itself stands there once
        status = re.compile(rf'Ln (?:{last}|{last:,}), Col [\d.,]+ \((?:{length}|{length:,}) [^\W\d]+\)')

        def selected():
            if not plain:
                return any(status.fullmatch(r.get('label') or '') for r in self.window.read().body if r.get('role') != 'Edit')
            return self.at(f'Ln {last}, Col {column} ({length} selected)', f'Ln {last:,}, Col {column:,} ({length} selected)', f'Ln {last:,}, Col {column:,} ({length:,} selected)')
        self.await_selection(selected)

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
        if not discard:
            import codeintent
            import deskwork
            import onejob
            goal, said = self.me.goal, before(self.me)
            action = deskwork.intent(self.window.app.casefold(), goal)
            if codeintent.owns(self.window, goal, action) and not onejob.besides(goal) and not (said and codepatch.LEANS.search(goal)):
                if result := codeintent.resolve(self, action, edit_only=True):
                    return result
            return self.planned(said)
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
        return 'done', f'Discarded {"unstaged" if save else "unsaved"} changes in {os.path.basename(self.path)}.{self.more}', 0

    def planned(self, said=()):
        """The change for this file out of all that he ordered. said: the talk before it, for "fix it"."""
        import codeintent
        if not openfile.fits(self.window) or not self.path or openfile.private(self.path) or not openfile.focused(self) or codeintent.asks(self.me.goal):
            return None
        self.me.host.private()
        file = openfile.snapshot(self)
        if not file.whole or not file.text.strip() or len(file.text) > openfile.MOST:
            return None
        cursor = dict(line=file.line, selection=file.selection)
        if said and codepatch.LEANS.search(self.me.goal):
            cursor['said_before'] = said
        edit = codepatch.plan(self.me.host, self.me.goal, file.name, file.text, self.guard, **cursor)
        if not edit:
            return None
        if isinstance(edit, str):
            return 'ask', edit, 1
        old, new, _ = edit
        return *self.apply(file.text, file.text.replace(old, new, 1)), 1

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
        return 'done', ' and '.join(f'{name} is {value}' for name, value in changes) + '.' + self.more

    def back(self):
        """The last edit made here goes back, unless something else changed since."""
        was, now = self.changed
        getattr(self.me, 'file_edits', {}).pop(os.path.normcase(self.path), None)

        def work():
            if self.buffer() != now:
                raise undo.Left('The file changed since, so I left it.')
            self.target, self.either = was, True
            self.begin()
            self.key('ctrl+z', self.opening)
            if self.written() != was:
                raise pc.Trouble('I could not verify that the edit is gone. Look at the file.')
        self.fresh(now)
        self.base, self.more = None, ''         # that was another request, and he may have saved since
        with borrow.Clip(self.window) as self.clip:
            self.safely(work)
        if self.more:
            self.me.emit('note', text=self.more.strip())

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
        return 'done', f'{name} is {value} in {os.path.basename(self.path)}.{self.more}'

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
        self.fresh(openfile.on_disk(self.path) or '')
        old, want, _ = getattr(self.me, 'file_edits', {}).pop(os.path.normcase(self.path), (None, None, None))
        with borrow.Clip(self.window) as self.clip:
            before = self.safely(self.buffer)
            store()
            done = self.saved(before, stamp)
            if done is None:
                done = self.saved(self.safely(self.buffer))
        more = saves.besides(self.path, old, want) if want is not None and saves.plain(want) == before else ''        # else he went on writing
        if done:
            return 'done', f'Saved {os.path.basename(self.path)}.{more}'
        return 'unproven', 'I asked the editor to save but could not verify the file on disk.' + more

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
