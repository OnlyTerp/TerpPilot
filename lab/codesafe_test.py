"""He types, says stop, clicks, or an agent writes the same file, at every single moment of one change in VS Code. Nothing of his file may be gone, and what he is told has to be true.

The editor is made up: it marks, copies, pastes, takes back and reloads like Monaco, and it shows its text to nobody, which is VS Code as it comes. No window, no network.
"""
import collections
import contextlib
import inspect
import sys
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import activity
import borrow
import codepatch
import codewindow
import letgo
import openfile
import page
import pilot
import small
import undo

PATH = r'C:\demo\steps.py'
OLD = ''.join(f'def step_{n}(value):\n    return value + {n}\n\n' for n in range(1, 13))
LINE = '    return value + 7\n', '    return value + 700\n'
MANY = ''.join(f'    return value + {n}\n' for n in range(1, 13))
AGENT = 'step_12(value):\n', 'step_12(value):  # the agent\n'


class Me(Box):
    halted = property(lambda self: self.code.halted)
    activity = property(lambda self: self.code.watch)


class Patches(contextlib.ExitStack):
    def __init__(self, *them):
        super().__init__()
        for x in them:
            self.enter_context(x)


class Code:
    """One tab of VS Code. moment: counts each time before and after a key and each pause."""
    past_of_all = None

    def __init__(self, text=OLD, saved=True, autosave=0, spoils='', readable=False):
        self.text, self.a, self.b, self.disk, self.dirty = text, 60, 60, text if saved else text.replace('+ 3', '+ 33'), not saved
        self.past, self.future, self.typing, self.quick, self.board, self.other = [], [], False, None, None, 0
        self.synced = self.disk                 # what VS Code read or wrote last: it never saves over anything newer
        self.autosave, self.spoils, self.now, self.saves, self.moment, self.due, self.reloads = autosave, spoils, 100.0, None, 0, [], None
        self.watch, self.halted, self.keys, self.last = activity.Watch(), False, [], -9

    # ---- the editor itself
    hinting = hints = False     # does a list of words open when he types, and is it open
    ate = False                 # did a letter of his take the place of something, or go into the box for lines

    def put(self, new, typing=False):
        self.ate = self.ate or typing and self.a != self.b
        if not (typing and self.typing and self.a == self.b):
            self.past.append((self.text, self.a, self.b))
        self.future.clear()
        a, b = sorted((self.a, self.b))
        self.text = self.text[:a] + new + self.text[b:]
        self.a = self.b = a + len(new)
        self.typing = typing
        self.touched()

    def touched(self):
        self.dirty = self.text != self.synced
        self.saves = self.now + self.autosave if self.autosave and self.dirty else None

    def press(self, keys):
        self.keys.append(keys)
        if self.quick is not None:
            if len(keys) == 1:
                self.quick += keys
            elif keys == 'enter' and self.quick[1:].isdigit():
                rows = self.text.split('\n')
                self.a = self.b = len('\n'.join(rows[:int(self.quick[1:]) - 1])) + (int(self.quick[1:]) > 1)
                self.quick = None
            elif keys == 'escape':
                self.quick = None
            return
        if keys not in ('ctrl+c', 'escape'):
            self.typing = False
        if keys not in ('ctrl+c', 'ctrl+z'):
            self.hints = False
        if keys == 'ctrl+a':
            self.a, self.b = 0, len(self.text)
        elif keys == 'left':
            self.a = self.b = min(self.a, self.b) if self.a != self.b else max(0, self.a - 1)
        elif keys == 'shift+down':
            end = self.text.find('\n', self.b)
            self.b = end + 1 if end >= 0 else len(self.text)
        elif keys == 'ctrl+c':
            a, b = sorted((self.a, self.b))
            row = self.text.rfind('\n', 0, a) + 1
            self.board, self.other = self.text[a:b] or self.text[row:].split('\n')[0] + '\n', self.other + 1
        elif keys == 'ctrl+v':
            self.put(self.board)
            if self.spoils:                     # a formatter, as a step of its own
                self.past.append((self.text, self.a, self.b))
                self.text = self.text.replace('700', self.spoils)
                self.touched()
        elif keys == 'backspace':
            self.put('')
        elif keys == 'ctrl+z' and self.past:
            self.future.append((self.text, self.a, self.b))
            self.text, self.a, self.b = self.past.pop()
            self.touched()
        elif keys == 'ctrl+y' and self.future:
            self.past.append((self.text, self.a, self.b))
            self.text, self.a, self.b = self.future.pop()
            self.touched()
        elif keys == 'ctrl+g':
            self.quick = ':'

    def rests(self):
        """Until he has typed nothing for a while."""
        while self.moment - self.last < 6:
            self.tick(.1)
        return True

    def types(self, letter):
        self.last = self.moment
        self.watch.record(1)
        self.hints = self.hinting and self.quick is None
        if self.quick is not None:
            self.quick += letter
            self.ate = True
        else:
            self.put(letter, True)

    def agent(self):
        """It takes the file as it is on disk and puts its own words into it."""
        self.disk = self.disk.replace(*AGENT)
        self.reloads = self.now + .05 if not self.dirty else None

    def tick(self, seconds=0.0):
        if threading.current_thread() is not threading.main_thread():
            return                              # letgo.Halt keeps a frame alive on a hand, which waits with the same pause
        self.moment += 1
        self.now += seconds
        while self.due and self.due[0][0] <= self.moment:
            self.due.pop(0)[1]()
        if self.reloads and self.now >= self.reloads and not self.dirty:
            self.reloads = None
            self.past.append((self.text, self.a, self.b))
            grown = len(self.disk) - len(self.text)
            at = self.text.find('step_12')
            self.a, self.b = (x + grown * (x > at) for x in (self.a, self.b))         # what was marked stays marked
            self.text = self.synced = self.disk
        if self.saves and self.now >= self.saves:
            self.saves = None
            if self.disk == self.synced:
                self.disk, self.synced, self.dirty = self.text, self.text, False

    # ---- what the program sees of it
    def label(self):
        line = self.text.count('\n', 0, self.a) + 1
        return f'Ln {line}, Col {self.a - self.text.rfind(chr(10), 0, self.a)}'

    def change(self, edit=LINE, step=None, path=PATH, yes=True):
        """How it ends, or what it raises. step: his words, when it is the planner's openfile step that brings them."""
        code, row = self, dict(id=1, label='The editor is not accessible at this time.', role='Edit', focused=True, unseen=True,
                               el=Box(GetCurrentPattern=lambda _: Box(QueryInterface=lambda _: Box(DocumentRange=Box(GetText=lambda n: '')))))

        def chord(keys, stay=None):
            code.tick(.01)
            stay and stay()
            code.tick()                         # between the last look and the key
            code.press(keys)
            code.tick(.01)
        window = Box(cursor=lambda: None, body=[], monaco=lambda r: True, marked=lambda r: None, url=openfile.INSIDE, app='Code.exe', at=dict(window_id=1), holds_cursor=lambda r: True, chord=chord)
        window.read = lambda: window
        marks = {}

        def person_working(w):
            if code.watch.mark(1)[0] > marks.get(1, 0):
                code.rests()
                check()
                marks[1] = code.watch.mark(1)[0]
                raise pilot.UserInput('You used this window. I looked again and kept your text.')

        def check():
            if code.halted:
                raise letgo.Halt()
        me = Me(emit=lambda *a, **k: None, goal=step or 'Change it', check=check, person_working=person_working, more_to_come=lambda s: False, risk=lambda *a: None, report='', gone=lambda: False,
                 host=Box(private=lambda: None, approve=lambda *a, **k: self.cards.append(a) or yes))
        me.code, self.cards = code, []
        focus = Box(CurrentClassName='native-edit-context', CurrentIsPassword=False, CurrentName='')
        quick = Box(CurrentClassName='input', CurrentIsPassword=False, CurrentControlType=50004, GetCurrentPropertyValue=lambda k: code.quick)
        it = object.__new__(codewindow.Editor)
        it.me, it.window, it.hwnd, it.path, it.focus = me, window, 1, path, 'focus'
        shown = Box(CurrentClassName='editor-widget suggest-widget visible')
        listed = Box(CurrentClassName='monaco-list-row show-file-icons string-label focused', CurrentIsPassword=False, CurrentControlType=50007, up=shown)
        it.uia = Box(CreatePropertyCondition=lambda kind, value: value, RawViewWalker=Box(GetParentElement=lambda el: getattr(el, 'up', None)))
        it.root = Box(FindFirst=lambda n, what: (quick if code.quick is not None else listed if code.hints else focus) if what == 'focus' else what if what == code.label() else None,
                      FindAll=lambda n, what: Box(Length=int(code.quick is not None), GetElement=lambda i: quick))
        it.file = lambda: path
        it.base, it.dirty, it.focused = code.disk, code.dirty, lambda: None if code.hints else focus
        it.marked = lambda: ''

        def of(w, **kw):
            file = openfile.File(path.replace('\\', '/').rpartition('/')[2], path, '', row)
            file.line, file.silent = 20, True
            return openfile.fill(file, code.disk, code.dirty)

        def order():
            """What codeintent.resolve does around the brain: it reads the file, thinks for a while, and gives the whole new text to the editor."""
            if step:
                with patch.object(codewindow, 'opened', lambda *a: it), patch.object(codepatch, 'plan', lambda *a, **k: code.tick(.5) or (*edit, 'Changed it.')):
                    done = codewindow.change(me, window, discard=False)
                    return done and done[:2]
            file = openfile.snapshot(it)
            code.tick(.5)
            return it.apply(file.text, file.text.replace(*edit, 1))

        class Clip:
            owed = 0
            __init__ = lambda s, w: None
            __enter__ = lambda s: s
            __exit__ = lambda s, *a: None
            ours = lambda s: True
            text = lambda s: code.board
            put = lambda s, t: setattr(code, 'board', t)

            def copied(s, go, wait=1):
                had = code.other
                go()
                code.tick(.02)
                return code.board if code.other != had else None
        sleep, clock = code.tick, lambda: code.now
        fake = Box(monotonic=clock, perf_counter=clock, sleep=sleep, time=clock)
        me.host.terppilot = Box(past=self.past_of_all)
        self.world = lambda: Patches(patch.object(borrow, 'Clip', Clip), patch.object(openfile, 'box', lambda w: row), patch.object(openfile, 'of', of), patch.object(openfile, 'on_disk', lambda p: code.disk), \
                patch.object(codewindow, 'time', fake), patch.object(letgo, 'pause', sleep), patch.object(openfile, 'protected', lambda w: False), \
                patch.object(codewindow.Editor, 'quiet', lambda s, end: code.rests(), create=True))
        with self.world():
            try:
                return order(), me
            except letgo.Halt:
                return ('stopped', me.report), me
            except (small.Which, pilot.Stop, codewindow.pc.Trouble) as e:
                return ('fail', str(e)), me


def without(text, letters):
    """The text with just these letters of his taken out again, wherever they went, or nothing."""
    for some in range(len(letters), 0, -1):
        for at in range(len(letters) - some + 1):
            if text.count(letters[at:at + some]) == 1:
                rest = without(text.replace(letters[at:at + some], '', 1), letters[:at] + letters[at + some:])
                if rest:
                    return rest
    return text, letters


class Moments(unittest.TestCase):
    KINDS = (('one line', dict(), LINE), ('taking a line out', dict(), (LINE[0], '')), ('many lines', dict(), (MANY, MANY.replace('value', 'amount'))),
             ('not saved before', dict(saved=False), LINE), ('saves by itself', dict(autosave=.2), LINE), ('a formatter', dict(spoils='7_00'), LINE))

    def text(self, kind):
        return OLD if kind != 'many lines' else 'def all_steps(value):\n' + MANY + '\n' + OLD

    def moments(self, kind, more, edit):
        code = Code(self.text(kind), **more)
        (status, say), _ = code.change(edit)
        self.assertEqual((status, code.text), ('done', self.text(kind).replace(*edit, 1)), (kind, say, code.keys))
        return code.moment

    def test_he_types(self):
        """Six letters, each some moments after the last one, and sometimes three more while it is being mended."""
        for kind, more, edit in self.KINDS:
            old = self.text(kind)
            new, most, ends = old.replace(*edit, 1), self.moments(kind, more, edit), {}
            for start in range(1, most + 1):
                for gap, later in ((0, 0), (1, 0), (3, 0), (0, 7 + start % 23), (1, 9 + start % 19)):
                    code = Code(old, **more)
                    letters = 'zqxjwk' + 'QXJ' * bool(later)
                    for i, x in enumerate(letters):
                        def types(x=x):
                            code.types(x)
                        code.due.append((start + i * gap + later * (i > 5), types))
                    (status, say), _ = code.change(edit)
                    letters = letters[:len(letters) - len(code.due)]            # what comes after the answer is no matter of ours
                    with self.subTest(kind=kind, start=start, gap=gap, later=later, say=say):
                        code.types('Y')                 # his next letter must not find anything marked
                        rest, gone = without(code.text.replace('Y', '', 1), letters)
                        rest = rest.replace('7_00', '700')          # what the formatter does to a change is no matter of his
                        self.assertIn(rest, (old, new), code.keys)
                        self.assertIsNone(code.quick)
                        self.assertEqual(status == 'done', rest == new)
                        if gone and kind != 'a formatter':
                            self.assertTrue(code.ate, 'nothing had to go for what he typed, and it was taken out all the same')
                        if gone:
                            self.assertRegex(say, '(?i)type that again|type it again|look whether (?:what|all) you typed is there')
                        if codewindow.BOXED in say and status == 'done':
                            self.assertEqual(code.text.replace('Y', '', 1), new, 'some of it stands in the file, and he is not told')
                        if 'as before' in say and getattr(codewindow, 'AFTER', '-') not in say:
                            self.assertEqual(code.text.replace('Y', '', 1), old)
                        self.assertNotIn('NOT as it was', say)
                    ends[status] = ends.get(status, 0) + 1
            self.assertGreater(ends.get('fail', 0), 5, kind)

    def test_he_pastes_twice(self):
        """Several lines each time, also ones that stand in his file already. A paste is one key, however much it brings."""
        for kind, more, edit in self.KINDS[:4]:
            old = self.text(kind)
            new = old.replace(*edit, 1)
            for paste in ('total = 1\nrest = 2\nmore = 3\n', old[:old.index('def step_4')] * (kind != 'many lines') or MANY):
                for start in range(1, self.moments(kind, more, edit) + 1):
                    for gap in (3, 7, 12, 20):
                        code = Code(old, **more)

                        def pastes():
                            code.last = code.moment
                            code.watch.record(1)
                            if code.quick is None:
                                code.put(paste)
                        code.due += [(start, pastes), (start + gap, pastes)]
                        (status, say), _ = code.change(edit)
                        with self.subTest(kind=kind, start=start, gap=gap, say=say, keys=code.keys):
                            rows = lambda x: collections.Counter(y for y in x.split('\n') if y)
                            lost = min(((rows(x) - rows(code.text)).total(), len(x) - len(code.text)) for x in (old, new))
                            self.assertLessEqual(lost, (2, 0), code.text)         # a paste within a line parts it

    def test_a_list_of_words_opens_while_he_types(self):
        """In the mode for screen readers the keyboard counts as in that list. The marked line comes back all the same."""
        for start in range(1, self.moments('one line', {}, LINE) + 1):
            code = Code()
            code.hinting = True
            code.due += [(start + i, lambda x=x: code.types(x)) for i, x in enumerate('zqxj')]
            (status, say), _ = code.change()
            rest, _ = without(code.text, 'zqxj')
            with self.subTest(start=start, say=say, keys=code.keys):
                self.assertIn(rest, (OLD, OLD.replace(*LINE)))
                self.assertNotIn(codewindow.UNKNOWN, say)

    def test_he_clicks(self):
        """Somewhere else in the same file, or he drags over a word."""
        for kind, more, edit in self.KINDS:
            old = self.text(kind)
            for start in range(1, self.moments(kind, more, edit) + 1):
                for wide, to in ((0, 100), (5, 100), (0, 0), (0, old.index(edit[0]) + 9), (3, old.index(edit[0]) + 14), (0, len(old))):
                    code = Code(old, **more)

                    def clicks():
                        code.last = code.moment
                        code.watch.record(1)
                        code.quick, code.a, code.b, code.typing = None, to, min(len(code.text), to + wide), False
                    code.due.append((start, clicks))
                    (status, say), _ = code.change(edit)
                    with self.subTest(kind=kind, start=start, wide=wide, to=to, say=say, keys=code.keys):
                        self.assertEqual(code.text.replace('7_00', '700'), old.replace(*edit, 1) if status == 'done' else old)
                        self.assertNotIn('NOT as it was', say)
                        self.assertNotIn(codewindow.STAYED, say if status != 'done' and code.text != old else '')

    def test_he_says_stop(self):
        for kind, more, edit in self.KINDS:
            old = self.text(kind)
            new = old.replace(*edit, 1)
            for start in range(1, self.moments(kind, more, edit) + 1):
                code = Code(old, **more)

                def stop():
                    code.halted = True
                code.due.append((start, stop))
                (status, say), _ = code.change(edit)
                code.types('Y')
                with self.subTest(kind=kind, start=start, keys=code.keys):
                    self.assertIn(code.text.replace('Y', '', 1), (old, new))
                    self.assertEqual(status == 'done', code.text.replace('Y', '', 1) == new)

    def test_an_agent_writes_the_file(self):
        """Its line is in the file on disk and in the window, or he hears that the two are apart."""
        for kind, more, edit in self.KINDS:
            if kind in ('not saved before', 'a formatter'):
                continue
            old = self.text(kind)
            ends = {}
            for start in range(1, self.moments(kind, more, edit) + 1):
                code = Code(old, **more)
                code.due.append((start, code.agent))
                (status, say), _ = code.change(edit)
                for _ in range(20):
                    code.tick(.1)
                both, theirs = old.replace(*AGENT).replace(*edit, 1), old.replace(*AGENT)
                with self.subTest(kind=kind, start=start, status=status, say=say, keys=code.keys):
                    self.assertIn(AGENT[1], code.disk)
                    if status == 'done':
                        self.assertEqual(code.text, both)
                    else:
                        self.assertIn(code.text, (theirs, old))
                        self.assertRegex(say, r'Another program changed (?:C:\\demo\\)?steps\.py at')
                ends[status] = ends.get(status, 0) + 1
            self.assertGreater(ends['done'], 5, kind)

    def test_the_file_is_loaded_again_and_he_does_something(self):
        """An agent has written, VS Code loads its text, and just then he types, says stop, or the agent writes once more."""
        old = OLD
        both, theirs, more = old.replace(*AGENT).replace(*LINE, 1), old.replace(*AGENT), ('step_11(value):\n', 'step_11(value):  # again\n')
        for wrote in (9, 14, 20):
            plain = Code()
            plain.due.append((wrote, plain.agent))
            plain.change()
            for start in range(wrote + 1, plain.moment + 1):
                for what in ('types', 'stops', 'agent'):
                    code = Code()

                    def comes():
                        if what == 'types':
                            code.types('z')
                        elif what == 'stops':
                            code.halted = True
                        else:
                            code.disk = code.disk.replace(*more)
                            code.reloads = code.now + .05 if not code.dirty else None
                    code.due += [(wrote, code.agent), (start, comes)]
                    (status, say), _ = code.change()
                    at = code.moment
                    for _ in range(20):
                        code.tick(.1)
                    with self.subTest(wrote=wrote, start=start, what=what, status=status, say=say, keys=code.keys):
                        self.assertIn(AGENT[1], code.disk)
                        text = code.text
                        if what == 'types':
                            code.types('Y')
                            text, gone = without(code.text.replace('Y', '', 1), 'z')
                            if gone:
                                self.assertTrue(code.ate)
                                self.assertRegex(say, '(?i)type that again|type it again|look whether (?:what|all) you typed is there')
                        elif what == 'agent':
                            self.assertIn(more[1], code.disk)
                            text = text.replace(more[1], more[0])
                        else:
                            self.assertNotIn(code.keys[-1], ('ctrl+a', 'shift+down'))
                        self.assertIn(text, (both,) if status == 'done' else (theirs, old, both) if status == 'stopped' else (theirs, old))
                        if what == 'types' and status == 'fail':
                            self.assertNotIn('I looked again and kept your text', say, 'a sentence for the brain')
                        if what == 'stops' and at > start + 25:
                            self.assertNotEqual(status, 'done')
                            self.assertLess(at, start + 60, 'stop took too long')

    def test_an_agent_writes_after_the_last_look(self):
        """Ours is in the window, its work is on the disk, and he hears of both."""
        code, real = Code(), codewindow.Editor.exchange

        def exchange(editor, *a):
            done = real(editor, *a)
            code.agent()
            return done
        with patch.object(codewindow.Editor, 'exchange', exchange):
            (status, say), _ = code.change()
        self.assertEqual((status, code.text), ('done', OLD.replace(*LINE, 1)))
        self.assertIn(codewindow.ALSO, say)

    def test_an_agent_wrote_just_before(self):
        """What is read first is its text on disk, while the window still shows the one from before."""
        for later in (.1, .5, .8, 1.5, 9):
            code = Code()
            code.agent()
            code.reloads = code.now + later
            (status, say), _ = code.change()
            with self.subTest(later=later, say=say):
                if later < 9:
                    self.assertEqual((status, code.text), ('done', OLD.replace(*AGENT).replace(*LINE, 1)))
                else:
                    self.assertEqual((status, code.text, say), ('fail', OLD, codewindow.OLDER))

    def test_only_the_line_itself_is_written_over(self):
        code = Code()
        code.change()
        at = code.keys.index('ctrl+v')
        self.assertEqual(code.keys[at - 2:at], ['shift+down', 'ctrl+c'])

    def test_a_set_never_goes_into_the_code(self):
        """It would mark all of the file. It is refused before any key, and the planner hears which step is for that."""
        for app in ('Code.exe', 'Code - Insiders.exe', 'Cursor.exe', 'Windsurf.exe'):
            keys = []
            window = Box(app=app, url=openfile.INSIDE + 'x', monaco=lambda r: True, aim=keys.append, key=keys.append, chord=keys.append)
            with self.assertRaisesRegex(pilot.Stop, '^nothing was changed.*"do":"openfile"'):
                inspect.unwrap(page.Page.set)(window, dict(id=1, value=OLD), 'x')
            self.assertEqual(keys, [])

    def test_undo_that_knows_the_edit(self):
        """Whichever way the order came: the newest thing to take back is this edit, and not his timer from before. And it goes only while the text is still ours."""
        for later, left in (('', False), ('Y', True)):
            code, past = Code(), undo.Past()
            past.begin()
            past.add('timer', 'the timer', lambda: self.fail('his timer went'))
            past.begin()
            code.past_of_all = past
            code.change()
            deed = past.done[-1]
            self.assertEqual((deed.kind, deed.said, len(past.done)), ('other', f'the edit in {PATH}', 2), past.done)
            if later:
                code.types(later)
            now, code.watch = code.text, activity.Watch()          # another request, which counts from nothing
            with code.world():
                if left:
                    with self.assertRaises(undo.Left):
                        deed.back()
                else:
                    deed.back()
            self.assertEqual(code.text, now if left else OLD)

    def test_undo_by_name(self):
        """What he typed in the middle of taking the edit back."""
        for start in range(1, 40):
            code = Code()
            real = codewindow.Editor.apply

            def twice(editor, *a, **k):
                result = real(editor, *a, **k)
                begin = code.moment

                def types():
                    code.types('z')
                code.due.append((begin + start, types))
                try:
                    editor.back()
                    said = ''
                except (small.Which, pilot.Stop) as e:
                    said = str(e)
                while code.due:
                    code.tick(.1)
                rest = code.text.replace('z', '', 1)
                with self.subTest(start=start, said=said, keys=code.keys[-20:]):
                    self.assertIn(rest, (OLD, OLD.replace(*LINE)))
                    if not said:
                        self.assertEqual(rest, OLD)
                return result
            with patch.object(codewindow.Editor, 'apply', twice):
                code.change()


if __name__ == '__main__':
    unittest.main()
