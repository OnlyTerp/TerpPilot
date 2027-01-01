"""Edit the focused VS Code buffer. Monaco's UIA value is only an IME buffer.
Read the actual selection before typing, and the entire result afterwards.
"""
import collections
import hashlib
import os
import re
import subprocess

import activity
import borrow
import codepatch
import codevalue
import letgo
import openfile
from letgo import clock as time
import pc
import saves
import small
import undo


def perform(me, window, desktop, action):
    if action == 'folder':
        return folder(me, window, desktop)
    if action == 'terminal':
        return terminal(me, window)
    previous, me.last_number = getattr(me, 'last_number', None), None
    window.read()
    editor = Editor(me, window)
    return editor.save() if action == 'save' else editor.noted(editor.edit(*action, previous))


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
        try:
            result = editor.change(discard=discard)
        except Outside:
            if discard or not editor.afresh():
                raise
            result = editor.change()
    except small.Which as e:
        if was and editor.moved:
            editor.back_to(was)
        if editor.mended is not None and editor.inputs() != editor.mended:         # he typed on after the file was right again, and that stays
            raise small.Which(str(e) + AFTER) from e
        raise
    except Outside as e:
        raise small.Which(f'Another program changed {os.path.basename(editor.path)} at the same moment, so I left my change out. Its work is not lost. Say it again when that program is done.') from e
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
    return editor.noted(result, discard)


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
ROWS = 25               # up to so many lines are marked line by line, which leaves the rest of the file alone. For more it is all of it
READS = frozenset({'ctrl+a', 'ctrl+c', 'left', 'ctrl+z', 'ctrl+y'})
UNDOS = 60              # so many steps back are looked at for the text from before
# He is told these whole only up to 160 letters, see plain.failed
TYPED = 'You typed while I was writing. Your file is as before; type that again.'
BEFORE = 'You used the window meanwhile, so I stopped. Your file is as before.'
USED = BEFORE + ' If you typed, type it again.'
PARTED = ' What you typed is partly in the file, and the rest went into the Go to Line box: look at the top of the file and type it again.'
BOXED = ' What you typed went into the Go to Line box, so type it again.'
STAYED = 'You typed meanwhile, so I left my change out. Nothing of your file is gone. Look whether all you typed is there, and in its place.'
PARTLY = 'You typed while I was reading, so I stopped. Look whether all you typed is there. Nothing else is changed.'
OTHER = 'Your file is NOT as it was: something came in while I was writing. Press Ctrl+Z in VS Code until it is right, before you save.'
UNKNOWN = 'I could not look at your file again after writing. It may not be as it was: look at it, and Ctrl+Z takes back what is wrong.'
SAVED = ' The saved copy on disk differs from it.'
AFTER = ' You used the window just then, so look whether what you typed is there.'
ALSO = ' Another program wrote this file at the same moment, so look whether its work is there.'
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
    target = finish = None      # what is to stand there in the end, and what is told then
    either = False              # taking back: then both texts are fine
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
            raise pc.Trouble('I could not read the text back from VS Code.')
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
        ready()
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
        self.loose = self.pasted = self.sure = False
        self.target = self.finish = self.start = None
        end = time.monotonic() + 2.5
        while time.monotonic() < end:
            time.sleep(.3)
            file = openfile.of(self.window.read())
            if not file or not file.saved or file.path != self.path or not file.whole:
                continue
            self.known = self.base = file.text
            with borrow.Clip(self.window) as self.clip:
                if self.safely(self.buffer) == file.text:
                    return True
        return False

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
                result = self.finish()
                more = (WITHOUT if undone else AFTER if not self.boxed else PARTED if self.parted else BOXED) + self.on_disk(self.base, self.known, self.target) if his else ''
                if result and more:
                    result = result[0], result[1] + more, *result[2:]
                elif more:
                    self.me.emit('note', text=more.strip())
                return result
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
        el = self.root.FindFirst(4, self.focus)
        return self.path == self.file() and (not el or el.CurrentClassName in ('native-edit-context', 'inputarea monaco-mouse-cursor-text'))

    def wiped(self, text):
        """The text from before was never read in the editor. Did what he typed take its place? Else all of it is there."""
        typed = self.inputs() - self.seen
        best = self.known if self.known.strip() else self.got if len(self.got.strip()) > 3 * typed else ''        # what was copied meanwhile can also be a line that he had just put there
        rows = {x.strip() for x in best.split('\n') if len(x.strip()) > 3}
        return typed > 0 and (not any(x.strip() in rows for x in text.split('\n')) if rows else len(text.strip()) <= 3 * typed)

    def mend(self, back=False):
        """(what stands there now, how many steps were taken back). 'old': the text from before. 'new': the one that was ordered. 'kept': all of his, with what he typed. Nothing: neither can be proven.
        back: the ordered one is not wanted any more."""
        end, undone, first, last, misses = time.monotonic() + (10 if back else 60), 0, None, None, 0
        self.unproven, self.mended, taken = UNKNOWN, None, False
        self.cleared |= {'escape'}
        if not self.sure and '\n' in self.got.strip('\n') and len(self.got.strip()) > 3 * (self.inputs() - self.seen):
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
                    if (text, self.inputs()) == last:           # there is nothing left to take back
                        undone -= 1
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
        if self.stored is None:
            return ''
        end = time.monotonic() + 2
        while (now := openfile.on_disk(self.path)) not in (None, *fine) and not any(x and grown(now, x) for x in fine):
            if time.monotonic() > end:
                return SAVED
            time.sleep(.05)
        return ''

    boxed = parted = False      # did his letters go into the Go to Line box, and some of them into the file as well
    mended = None               # how often he had used the window when the file was found right again
    stored = None               # the saved copy, if it was the same as what stood in the editor

    def selection(self):
        text = self.clip.copied(lambda: self.key('ctrl+c'), wait=1)
        if self.clip.owed or text is None:
            raise pc.Trouble('I could not read the selection back from VS Code.')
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
        until(lambda: self.at(line, 1) and not self.box())
        self.loose = had

    def back_to(self, line):
        """Only for his eyes and his next words: what was done stands without it. Gives what he has to hear if he used the window meanwhile."""
        from pilot import Stop                  # it imports this
        was = self.inputs()
        if line > 1:
            try:
                self.go(line)
                self.moved = False
            except (pc.Trouble, Stop, letgo.Halt):
                try:
                    with letgo.through():
                        if self.box():
                            self.boxed = True
                            self.cleared |= {'escape'}
                            self.key('escape', self.free)
                except Exception:
                    pass
            self.loose = False
        return '' if self.inputs() == was else BOXED if self.boxed else AFTER

    def at(self, line, column, marked=0):
        """The status bar says so, in the language of this VS Code. Some versions write a line as 3804 and others as 3,804."""
        import page
        from codeput import PLACE
        more = f' ({marked} selected)' if marked else ''
        for x in dict.fromkeys((f'Ln {line}, Col {column}{more}', f'Ln {line:,}, Col {column:,}{more}')):
            if self.root.FindFirst(4, self.uia.CreatePropertyCondition(page.NAME, x)):
                return True
        found = self.root.FindAll(4, self.uia.CreatePropertyCondition(page.KIND, 50000))
        said = next(filter(None, (PLACE.fullmatch(e.CurrentName or '') for e in map(found.GetElement, range(found.Length)))), None)
        return bool(said) and [int(re.sub(r'\D', '', x)) for x in re.findall(r"\d[\d.,\u202f\xa0' ]*", said[0])] == [line, column, *[marked] * bool(marked)]

    def replace(self, text, start, end, value):
        import page
        line = text.count('\n', 0, start) + 1
        column = text.rfind('\n', 0, start) + 1
        prefix = text[column:start]
        self.known, self.target = text, text[:start] + value + text[end:]
        self.key('ctrl+home')
        self.seen = self.inputs()
        if far := line > 200:
            self.go(line)
        # Right skips groups of spaces in Monaco's indentation. Home from
        # column one lands after the indent, independent of the tab size.
        for key, count in [('down', 0 if far else line-1), ('home', int(prefix != prefix.lstrip())), ('right', len(prefix.lstrip())), ('shift+right', end-start)]:
            for i in range(count):
                if i % 32 == 0:
                    self.guard()
                self.me.check()
                self.loose = key == 'shift+right'
                self.window.chord(key, stay=self.me.check)
        if self.selection() != text[start:end]:
            raise pc.Trouble('The number under the cursor changed. I did not type.')
        # Verify the position too. Two numbers can have the same old value.
        column = page.units(prefix) + end-start + 1
        def selected():
            return self.at(line, column, end-start)
        def still_selected():
            self.guard()
            if not selected():
                raise pc.Trouble('I could not verify the selected line and column. I did not type.')
            if self.clip.text() != value:
                raise pc.Trouble('The clipboard changed. I did not paste.')
            self.still()
            self.pasted = True
        self.await_selection(selected)
        self.clip.put(value)
        self.key('ctrl+v', still_selected)
        return self.written() == self.target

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
            self.known = openfile.on_disk(self.path) or ''
            with borrow.Clip(window) as self.clip:
                text = self.safely(self.buffer)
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
            self.known, self.stored, self.base = file.text, file.text if file.saved and file.whole else None, openfile.on_disk(self.path)
            if file.blind and (file.marks or not file.whole):
                with borrow.Clip(window) as self.clip:
                    if file.marks:
                        picked_by_him = self.selection()
                    if not file.whole:
                        file.text, file.whole = self.safely(self.buffer), True
                        if self.back_to(file.line or 1):        # the brain takes seconds, and what he types meanwhile belongs where he was
                            raise small.Which('You used the window while I was reading, so I stopped.' + AFTER)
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

        document, far, whole = text if discard else file.shown, False, discard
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
                if discard and (self.disk() != disk or save and self.indexed() != new):
                    raise pc.Trouble('The saved version changed, so I left the editor alone.')
                if not window.holds_cursor(r) or new and (not self.clip.ours() or self.clip.text() != new):
                    raise pc.Trouble('The editor or the clipboard changed. I did not paste.')
                return
            unchanged()
            if not selected() or new and (not self.clip.ours() or self.clip.text() != new):
                raise pc.Trouble('The selection or clipboard changed. I did not paste.')
            self.goes()

        def finish():
            self.changed = self.known, self.target
            return 'done', playtest.clean(say), calls

        def work():
            nonlocal document, far, whole, old, new, text
            rows = 0
            if not blind and not discard:
                unchanged()
            full = self.buffer()
            if discard and full != text:
                return 'fail', 'The editor changed. I did not paste.', calls
            if not discard:
                if self.foreign():
                    raise Outside()
                if full != text and (file.whole or text.strip('\n') not in full):
                    return 'fail', 'I could not verify the entire file, so I did not paste.', calls
                text = full
                if text.count(old) != 1:            # only a part of it was known until now
                    return 'ask', 'That text occurs more than once in this file. Which one do you mean?', calls
                line = text.count('\n', 0, text.index(old)) + 1
            raw = None if discard else saves.raw_bytes(self.path)          # before the paste: VS Code may save by itself right after it
            self.target, self.finish = text.replace(old, new, 1), finish
            at = text.index(old)
            top, end = text.rfind('\n', 0, at) + 1, text.find('\n', at + len(old) - 1) + 1 or len(text)
            self.piece = text[top:end], text[top:at] + new + text[at + len(old):end]
            if not discard:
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
                    self.still()
                    self.loose = True           # his next letter takes the place of what is marked
                    match.Select()
                    self.await_selection(selected)
                    if self.selection() != old:
                        return False
                    # Marked down to the end, the text has one more line for Windows than before.
                    document = pattern.DocumentRange.GetText(-1)
                    return document in (text, text + '\n') or same(document)
                self.guard()
                self.seen = self.inputs()
                for _ in range(0 if blind else TRIES):
                    try:
                        if picked():
                            break
                    except pc.Trouble:          # late, or cut off by a page of the file: the check below looks at all of it again
                        pass
                    self.key('left')            # the same selection once more would be no news to the editor
                else:
                    whole, rows = True, self.piece[0].count('\n') + (self.piece[0][-1:] != '\n')
                    old, new = self.piece
                    if rows <= ROWS:
                        self.go(line)
                    if rows > ROWS or not self.write(new, ready, rows):
                        old, new, rows = text, self.target, 0
            if whole:
                if not rows:
                    self.write(new, ready)
            elif new:
                self.clip.put(new)
                self.key('ctrl+v', ready)
            else:
                window.chord('backspace', stay=ready)       # it takes out just what he told it to: that needs no second question, as this key does elsewhere
            now = self.written()
            came = None if discard else openfile.on_disk(self.path)
            if came is not None and came != self.base and came.count(self.piece[0]) == 1 and now == came.replace(*self.piece, 1):
                self.known, self.target, self.loose = came, now, False         # the other program's lines came in, and ours stand beside them
            elif not discard and self.foreign():
                self.loose = True
                raise Outside()
            if now != self.target:
                self.pasted = now != self.known
                raise pc.Trouble('VS Code did not take the edit exactly. The file is as it was.')        # with a formatter that takes part in a paste, one step back is what was ordered: safely() finds that
            if not discard:
                self.expects(raw, text)
            result = finish()
            if not discard:
                if self.back_to(line) and not self.stopped():           # reading it all back went to the top. He used the window on the way: what stands there now?
                    self.loose = True
                    raise Broken()
                if self.foreign():
                    self.loose = True
                    raise Outside()
                if self.base is not None and (now := openfile.on_disk(self.path)) not in (None, self.base, self.known, self.target) and self.buffer() != now:
                    result = 'done', result[1] + ALSO, calls        # VS Code saved in the very moment in which the other one wrote
            if save:
                def current():
                    self.guard()
                    if (not window.holds_cursor(r) or not blind and pattern.DocumentRange.GetText(-1) != new
                            or self.disk() != disk or self.indexed() != new):
                        raise pc.Trouble('The file changed before I could save the restored copy.')
                self.key('ctrl+s', current)
                if not self.saved(new):
                    return 'unproven', 'I could not verify the restored file on disk.', 0
            return result

        with borrow.Clip(window) as self.clip:
            return self.safely(work)

    def expects(self, raw, text):
        """Keep what the file has to be on disk once it is saved, if every byte of it is known. raw: the file before this change. text: what stood in the editor then. With something of his that was not saved the two differ."""
        key, edits = os.path.normcase(self.path), self.me.__dict__.setdefault('file_edits', {})
        before, base, _ = edits.pop(key, (None, None, None))
        if saves.plain(base) != text or base is None:
            before = base = raw
        want = saves.apply_lines(base, *self.piece) if base is not None and saves.plain(base) == text else None
        if want is not None:
            edits[key] = before, want, self.inputs()

    def noted(self, result, discard=False):
        """For "undo that", whichever way his order came. Without this it would take back something older of his."""
        if result and result[0] == 'done' and (self.changed or discard):
            if discard:
                undo.note(self.me.host, 'other', f'I discarded your changes in {self.path}')
            else:
                undo.note(self.me.host, 'other', f'the edit in {self.path}', self.back)
        return result

    def back(self):
        """The last edit made here goes back, unless something else changed since."""
        was, now = self.changed
        getattr(self.me, 'file_edits', {}).pop(os.path.normcase(self.path), None)

        def work():
            if self.buffer() != now:
                raise undo.Left('The file changed since, so I left it.')
            self.target, self.finish, self.either = was, lambda: None, True
            self.begin()
            self.key('ctrl+z', self.opening)
            if self.written() != was:
                raise pc.Trouble('I could not verify that the edit is gone. Look at the file.')
        self.known, self.sure, self.loose, self.pasted = now, False, False, False
        self.boxed = False
        self.stored = self.base = self.start = self.mended = None           # that was another request, and he may have saved since
        try:
            with borrow.Clip(self.window) as self.clip:
                self.safely(work)
        finally:
            self.either = False

    def edit(self, name, value, previous):
        ext = os.path.splitext(self.path)[1].casefold()[1:]
        file = openfile.of(self.window)
        if name and file and file.path == self.path and file.whole and (ext not in codevalue.LEX or not codevalue.find(file.text, ext, name)):
            return None                         # "Make the tax rate 15 percent instead of 13": no name that stands there, so it takes a model
        if ext not in codevalue.LEX:
            return 'ask', 'Which JSON, Python, Lua, C# or INI file should I edit?'
        self.guard()
        self.known = file.text if file and file.path == self.path else ''

        def work():
            nonlocal name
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

            def finish():
                self.changed = text, self.target
                self.me.last_number = self.hwnd, self.path, fingerprint(text[:start] + value + text[end:]), name, time.monotonic() + 120, self.me.past.job
                return 'done', f'{name} is {value} in {os.path.basename(self.path)}.'
            self.finish = finish
            if text[start:end] != value and not self.replace(text, start, end, value):
                raise pc.Trouble('VS Code did not take the change exactly. The file is as it was.')
            result = finish()
            if text[start:end] == value:
                self.changed = None
            return result
        with borrow.Clip(self.window) as self.clip:
            return self.safely(work)

    def save(self):
        if not self.path:
            return 'ask', 'Which file should I save?'
        self.known = openfile.on_disk(self.path) or ''
        key = os.path.normcase(self.path)
        old, want, _ = getattr(self.me, 'file_edits', {}).pop(key, (None, None, None))
        with borrow.Clip(self.window) as self.clip:
            before = self.safely(self.buffer)
            self.key('ctrl+s')
        saved = self.saved(before)
        more = saves.besides(self.path, old, want) if want is not None and saves.plain(want) == before else ''        # else he went on writing
        return ('done', f'Saved {os.path.basename(self.path)}.{more}') if saved else ('unproven', 'I asked VS Code to save but could not verify the file on disk.' + more)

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
