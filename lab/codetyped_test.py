"""No desktop: a script gets a new line whole, or it stays as it was. The editor is made up and behaves like Godot's."""
import contextlib
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import codetyped

SCRIPT = 'extends Node\n\nfunc _ready():\n\tprint("hi")\n\t\n\nfunc stop():\n\tpass\n'


class Editor:
    """mark: where the selection began. Copying without one takes the line, and nothing on an empty one."""
    def __init__(self, text, at, *, loses='', stuck=False, words=True, app='Godot_v4.5-stable_win64.exe'):
        self.text, self.at, self.mark, self.loses, self.stuck, self.words, self.app = text, at, at, loses, stuck, words, app
        self.window = Box(app=app, at=dict(window_id=7))
        self.board, self.old, self.letters = None, None, []

    def cut(self):
        return slice(*sorted((self.at, self.mark)))

    def key(self, keys):
        if not self.words:
            return
        if keys == 'ctrl+shift+home':
            self.at = 0
        elif keys == 'right':
            self.at = self.mark = max(self.at, self.mark) if self.at != self.mark else self.at + 1
        elif keys == 'ctrl+c':
            row = self.text.rfind('\n', 0, self.at) + 1
            self.board = self.text[self.cut()] if self.at != self.mark else self.text[row:self.text.find('\n', self.at)] or None
        elif keys == 'ctrl+v':
            self.old = self.text, self.at, self.mark
            new = self.board.replace(self.loses, '', 1) if self.loses else self.board
            here = self.cut()
            self.text = self.text[:here.start] + new + self.text[here.stop:]
            self.at = self.mark = here.start + len(new)
        elif keys == 'ctrl+z' and not self.stuck:
            self.text, self.at, self.mark = self.old

    def put(self, text):
        me = Box(check=lambda: None, person_working=lambda w: None, shortcut=lambda keys, w: self.key(keys) or dict(ok=True, ms=1),
                 send=lambda w, tool, **a: self.key(a['key']) or dict(ok=True, ms=1))

        def copied(press, wait=0):
            self.board = None
            press()
            return self.board
        clip = Box(copied=copied, put=lambda text: setattr(self, 'board', text))
        with patch.object(codetyped.borrow, 'Clip', lambda w: contextlib.nullcontext(clip)), patch.object(codetyped.deaf, 'box', lambda h: 0):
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

    def test_what_stays_in_is_not_called_undone(self):
        e = Editor(SCRIPT, 13, loses='v', stuck=True)
        r = e.put(self.NEW)
        self.assertEqual((r['ok'], r['text']), (False, codetyped.LEFT))

    def test_no_text_there(self):
        e = Editor(SCRIPT, 13, words=False)
        self.assertIsNone(e.put(self.NEW))
        self.assertEqual(e.text, SCRIPT)

    def test_indent_of_the_place(self):
        has = 'class A:\n    def b(self):\n        x = 1\n        y = 2'
        self.assertTrue(codetyped.same(has, 'x = 1\ny = 2', 'pycharm64.exe'))
        self.assertFalse(codetyped.same(has, 'x = 1\ny = 2', 'Godot_v4.5.exe'))
        self.assertFalse(codetyped.same(has, 'x = 1\ny = 3', 'pycharm64.exe'))


if __name__ == '__main__':
    unittest.main()
