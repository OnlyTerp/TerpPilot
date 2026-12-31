"""No desktop: a script gets a new line whole, or it stays as it was. The editor is made up and behaves like Godot's."""
import contextlib
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import activity
import codetyped
import pilot
import small

SCRIPT = 'extends Node\n\nfunc _ready():\n\tprint("hi")\n\t\n\nfunc stop():\n\tpass\n'


class Editor:
    """mark: where the selection began. Copying without one takes the line, and nothing on an empty one."""
    def __init__(self, text, at, *, loses='', stuck=False, words=True, app='Godot_v4.5-stable_win64.exe'):
        self.text, self.at, self.mark, self.loses, self.stuck, self.words, self.app = text, at, at, loses, stuck, words, app
        self.window = Box(app=app, at=dict(window_id=7))
        self.board, self.past, self.typing, self.moment, self.due, self.last, self.keys = None, [], False, 0, [], -9, []
        self.watch = activity.Watch()

    def put_in(self, new, typing=False):
        if not (typing and self.typing and self.at == self.mark):
            self.past.append((self.text, self.at, self.mark))
        self.future = []
        here = self.cut()
        self.text, self.typing = self.text[:here.start] + new + self.text[here.stop:], typing
        self.at = self.mark = here.start + len(new)

    def tick(self, *_):
        self.moment += 1
        while self.due and self.due[0][0] <= self.moment:
            self.last = self.moment
            self.watch.record(7)
            what = self.due.pop(0)[1]
            if isinstance(what, int):           # a click there
                self.at = self.mark = what
                self.typing = False
            else:
                self.put_in(what, True)

    def cut(self):
        return slice(*sorted((self.at, self.mark)))

    def key(self, keys):
        self.tick()
        self.press(keys)
        self.tick()

    def press(self, keys):
        self.keys.append(keys)
        if not self.words:
            return
        if keys != 'ctrl+c':
            self.typing = False
        if keys == 'ctrl+shift+home':
            self.at = 0
        elif keys == 'ctrl+shift+end':
            self.at = len(self.text)
        elif keys == 'left':
            self.at = self.mark = min(self.at, self.mark) if self.at != self.mark else max(0, self.at - 1)
        elif keys == 'shift+left':
            self.at = max(0, self.at - 1)
        elif keys == 'right':
            self.at = self.mark = max(self.at, self.mark) if self.at != self.mark else self.at + 1
        elif keys == 'ctrl+c':
            row = self.text.rfind('\n', 0, self.at) + 1
            self.board = self.text[self.cut()] if self.at != self.mark else self.text[row:self.text.find('\n', self.at)] or None
        elif keys == 'ctrl+v':
            self.put_in(self.board.replace(self.loses, '', 1) if self.loses else self.board)
        elif keys == 'ctrl+z' and not self.stuck and self.past:
            self.future.append((self.text, self.at, self.mark))
            self.text, self.at, self.mark = self.past.pop()
        elif keys == 'ctrl+y' and self.future:
            self.past.append((self.text, self.at, self.mark))
            self.text, self.at, self.mark = self.future.pop()

    def working(self, window):
        if self.watch.mark(7)[0] > self.seen:
            while self.moment - self.last < 6:
                self.tick()
            self.seen = self.watch.mark(7)[0]
            raise pilot.UserInput('I kept your text.')
    seen = 0

    def put(self, text):
        me = Box(activity=self.watch, halted=False, check=lambda: None, person_working=self.working, shortcut=lambda keys, w: self.key(keys) or dict(ok=True, ms=1),
                 send=lambda w, tool, **a: self.key(a['key']) or dict(ok=True, ms=1))

        def copied(press, wait=0):
            self.board = None
            press()
            self.tick()
            return self.board
        clip = Box(copied=copied, put=lambda text: setattr(self, 'board', text))
        with patch.object(codetyped.borrow, 'Clip', lambda w: contextlib.nullcontext(clip)), patch.object(codetyped.deaf, 'box', lambda h: 0), \
                patch.object(codetyped.activity, 'QUIET', 0), patch.object(codetyped.letgo, 'pause', self.tick):
            self.fits = codetyped.fits(self.window)
            return codetyped.put(me, self.window, text)


class Typed(unittest.TestCase):
    NEW = 'var speed = 12.5\n\tprint("speed: %s" % [speed])'

    def test_whole_and_nothing_else(self):
        for at, name in ((SCRIPT.index('\t\n') + 1, 'after an indent'), (SCRIPT.index('\n\nfunc') + 1, 'on an empty line'), (len(SCRIPT), 'at the end')):
            with self.subTest(name):
                e = Editor(SCRIPT, at)
                self.assertTrue(e.put(self.NEW)['ok'])
                self.assertEqual((e.text, e.at), (SCRIPT[:at] + self.NEW + SCRIPT[at:], at + len(self.NEW)))
                self.assertTrue(e.fits)

    def test_a_marked_text_is_replaced(self):
        e = Editor(SCRIPT, SCRIPT.index('"hi"'))
        e.mark = e.at + 4
        self.assertTrue(e.put('"ho"')['ok'])
        self.assertEqual(e.text, SCRIPT.replace('hi', 'ho'))

    def test_lost_letters_go_out_again(self):
        for lost in ('v', '"', '\t', '\n', '12.5'):
            with self.subTest(lost=lost):
                e = Editor(SCRIPT, SCRIPT.index('\t\n') + 1, loses=lost)
                r = e.put(self.NEW)
                self.assertEqual((r['ok'], r['text'], e.text), (False, codetyped.UNDONE, SCRIPT))

    def test_he_types_at_any_moment(self):
        """All that stands in front of the cursor is marked for a moment to look at it, and his letter would take its place."""
        at = SCRIPT.index('\t\n') + 1
        for loses in ('', 'v'):
            e = Editor(SCRIPT, at, loses=loses)
            e.put(self.NEW)
            most, lost = e.moment, 0
            for start in range(1, most + 1):
                for gap in (0, 1, 2, None):     # the last one: he pastes a line of his own
                    e = Editor(SCRIPT, at, loses=loses)
                    e.due = [(start + n * gap, x) for n, x in enumerate('ZQX')] if gap is not None else [(start, 'ZQX = 1234567')]
                    try:
                        r = e.put(self.NEW)
                        said, ok = r['text'], r['ok']
                    except (small.Which, pilot.UserInput) as x:
                        said, ok = str(x), None
                    text, lost_now = e.text, 0
                    for x in 'ZQX'[:3 - len(e.due)] if gap is not None else ['ZQX = 1234567'][len(e.due):]:
                        lost, lost_now = lost + (x not in text), lost_now + (x not in text)
                        if x not in text:
                            self.assertRegex(said, 'type that again|type again what is missing', (start, gap, e.keys))
                        text = text.replace(x, '', 1)
                    if said in (codetyped.INEXACT, codetyped.TYPED_OUT):        # the editor lost letters and he typed: he is told to look
                        self.assertTrue(loses, (start, gap, e.keys))
                        self.assertGreater(len(text), len(SCRIPT) - 1)
                        continue
                    with self.subTest(loses=loses, start=start, gap=gap, said=said, keys=e.keys):
                        new = SCRIPT[:at] + self.NEW.replace(loses, '', 1) + SCRIPT[at:]
                        self.assertIn(text, (SCRIPT, new))
                        if ok:
                            self.assertEqual(text, new)
            self.assertGreater(lost, 0)

    def test_he_clicks_and_his_older_change_stays(self):
        """His last change was a new first line. Taking back must never go as far as that."""
        first = 'import os\n'
        for loses in ('', 'v'):
            for where in (0, 14, 30, len(SCRIPT)):
                for start in range(1, 40):
                    e = Editor(SCRIPT, 0, loses=loses)
                    e.put_in(first)
                    text = e.text
                    e.at = e.mark = text.index('\t\n') + 1
                    at, e.due = e.at, [(start, where)]
                    try:
                        r = e.put(self.NEW)
                        said, ok = r['text'], r['ok']
                    except (small.Which, pilot.UserInput) as x:
                        said, ok = str(x), None
                    with self.subTest(loses=loses, where=where, start=start, said=said, keys=e.keys):
                        self.assertIn(first, e.text)
                        if 'as before' in said or 'as it was' in said and 'NOT' not in said or 'I kept' in said:
                            self.assertEqual(e.text, text)
                        if ok:
                            self.assertIn(self.NEW, e.text)

    def test_what_stays_in_is_not_called_undone(self):
        e = Editor(SCRIPT, 13, loses='v', stuck=True)
        r = e.put(self.NEW)
        self.assertEqual((r['ok'], r['text']), (False, codetyped.LEFT))

    def test_no_text_there(self):
        e = Editor(SCRIPT, 13, words=False)
        self.assertIsNone(e.put(self.NEW))
        self.assertEqual(e.text, SCRIPT)

    def test_indent_of_the_place(self):
        has = 'class Cat:\n    def b(self):\n        x = 1\n        y = 2'
        self.assertTrue(codetyped.same(has, 'x = 1\ny = 2', 'idea64.exe'))
        self.assertFalse(codetyped.same(has, 'x = 1\ny = 2', 'Godot_v4.5.exe'))
        self.assertFalse(codetyped.same(has, 'x = 1\ny = 3', 'idea64.exe'))


if __name__ == '__main__':
    unittest.main()
