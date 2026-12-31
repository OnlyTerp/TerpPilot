"""A delayed editor, with a clipboard that belongs to somebody else. Exercise the public type action."""
import contextlib
import unittest
from types import SimpleNamespace as Box
from unittest.mock import patch

from injection_test import Driver, Native, Page
import borrow
import codetyped
import deaf
import openfile
import page
import pilot
import small


TEXT = 'price = ["Grüße", {"oil": 9}]\n\tprint(price)'
HIS = 'his previous line\n'


class Paste(unittest.TestCase):
    def insert(self, how='visible', delay=0):
        state = self.state = Box(now=0, due=None, text=HIS, keys=[], restored=None, seq=1)
        saved = [(13, 'unrelated\0'.encode('utf-16-le')), (8, b'image'), (15, b'files')]
        state.board = saved
        window = Page(title='line.py - Visual Studio Code', app='Code.exe', url=openfile.INSIDE+'workbench')
        window.typing = lambda: True
        window.write = lambda text, many: state.keys.append('typed')
        window.monaco = lambda r: True
        row = dict(focused=True, role='Edit', el=7, label='line.py')
        window.rows[1] = dict(role='Button', focused=False, label='Ln 2, Col 1', value='')
        if how == 'tabs':
            state.text += '\t# hi '
            window.rows[1]['label'] = 'Ln 2, Col 10'
            window.rows[2] = dict(role='Button', focused=False, label='Spaces: 4', value='')
        window.marked = lambda box: ('his' if how == 'marked' else '', '')
        actor = pilot.TerpPilot(Driver(window), None, self.fail)
        actor.goal = actor.order = actor.spoken = 'type '+TEXT
        actor.person_working = lambda w: None
        actor.check = lambda: None

        class Clipboard(borrow.Clip):
            def open(self, *a): return contextlib.nullcontext()
            def read(self): return state.board
            def fill(self, pairs):
                state.board = pairs
                state.seq += 1
                self.seen, self.used = state.seq, True
                if pairs == saved:
                    state.restored = state.now

        def read(*args, **kwargs):
            if state.keys and how == 'read failure':
                raise page.Deaf('cannot read it now')
            return Box(path='C:/line.py', private=False, silent=how == 'silent', saved=True,
                       shown='' if how == 'silent' else state.text, text=state.text, row=row)

        def tick(seconds):
            state.now += seconds
            if state.due is not None and state.now >= state.due:
                state.due = None
                text = dict(state.board)[13].decode('utf-16-le').rstrip('\0')
                if how == 'wrong position':
                    state.text = text + state.text
                elif how != 'no paste':
                    state.text += text.replace('\t', '    ') if how == 'indented' else text
                if how == 'typing':
                    state.text += 'ZQX'
                if how == 'new copy':
                    state.board, state.seq = [(8, b'new image')], 3

        def chord(keys, stay):
            if how == 'copy before':
                state.board, state.seq = [(8, b'new image')], 3
            stay()
            state.keys.append(keys)
            state.due = state.now + delay
            if how == 'stop':
                raise pilot.Stop('stopped')
            if how == 'lost reply':
                raise page.Deaf('no answer')

        window.chord = chord
        clock = Box(monotonic=lambda: state.now, sleep=tick)
        with patch.object(borrow, 'Clip', Clipboard), patch.object(borrow, 'turn', lambda: state.seq), \
                patch.object(openfile, 'unlisted', return_value=row), patch.object(openfile, 'of', read), \
                patch.object(openfile, 'group', return_value=(object(), None)), patch.object(page, 'client', return_value=None), \
                patch.object(openfile, 'on_disk', return_value=HIS), patch.object(codetyped, 'time', clock):
            try:
                actor.act(dict(do='type', text=TEXT), window)
            finally:
                tick(3)
                self.assertEqual(state.board, [(8, b'new image')] if how in ('new copy', 'copy before') else saved)

    def test_late_read_consumes_the_right_text(self):
        for delay in (0, .2, 2.3):
            with self.subTest(delay=delay):
                self.insert(delay=delay)
                self.assertEqual((self.state.keys, self.state.text), (['ctrl+v'], HIS + TEXT))
                self.assertGreaterEqual(self.state.restored, delay)

    def test_visual_columns_do_not_count_as_characters(self):
        self.insert('tabs')
        self.assertEqual(self.state.text, HIS + '\t# hi ' + TEXT)

    def test_no_retry_on_missing_or_inexact_receipt(self):
        for how in ('silent', 'read failure', 'no paste', 'typing', 'indented', 'lost reply', 'stop', 'wrong position'):
            with self.subTest(how):
                with self.assertRaises((small.Left, pilot.Stop)):
                    self.insert(how, 2.3)
                self.assertEqual(self.state.keys, ['ctrl+v'])
                self.assertGreaterEqual(self.state.restored, 2.3)
                expected = {'no paste': '', 'typing': TEXT + 'ZQX', 'indented': TEXT.replace('\t', '    ')}
                self.assertEqual(self.state.text, TEXT + HIS if how == 'wrong position' else HIS + expected.get(how, TEXT))

    def test_no_replacement_or_unrelated_clipboard(self):
        for how in ('marked', 'copy before'):
            with self.subTest(how):
                with self.assertRaises(small.Left): self.insert(how)
                self.assertEqual((self.state.keys, self.state.text), ([], HIS))
        self.insert('new copy')
        self.assertEqual(self.state.text, HIS + TEXT)

    def test_other_controls_still_get_ordinary_typing(self):
        for app in ('idea64.exe', 'Godot_v4.5-stable_win64.exe', 'RobloxStudioBeta.exe', 'devenv.exe', 'sublime_text.exe', 'zed.exe'):
            with self.subTest(app):
                window = Native(dict(role='Edit', focused=True, label='Search', value='his edit'), title='Search', app=app, url='')
                box = window.cursor()
                window.heard = lambda text: box.update(value=box['value'] + text)
                actor = pilot.TerpPilot(Driver(window), None, self.fail)
                actor.goal = 'Type garden'
                actor.check = lambda: None
                actor.person_working = lambda w: None
                actor.shortcut = lambda keys, w: self.fail(keys)
                with patch.object(borrow, 'Clip', side_effect=AssertionError('not a script')), \
                        patch.object(deaf, 'box', return_value=0), patch.object(deaf, 'way', return_value=''):
                    actor.act(dict(do='type', text='garden'), window)
                self.assertEqual((box['value'], window.did), ('his editgarden', []))


if __name__ == '__main__':
    unittest.main()
