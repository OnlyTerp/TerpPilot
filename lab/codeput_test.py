"""No desktop: a script gets a new text whole, or it stays as it was. The editor is made up and behaves like VS Code."""
import contextlib
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import activity
import codeput
import pilot
import small

SCRIPT = 'extends Node\n\nfunc _ready():\n\tprint("hi")\n\t\n\nfunc stop():\n\tpass\n'


class Editor:
    """mark: where the selection began. Copying without one takes the line, and nothing on an empty one. It fetches the clipboard by itself: the text comes `slow` moments after ctrl+v, in the place of
    whatever is marked by then. never: it does not come at all. tells: does it say at the bottom right where the cursor is?"""
    def __init__(self, text, at, *, loses='', stuck=False, words=True, slow=3, never=False, tells=True):
        self.text, self.at, self.mark, self.loses, self.stuck, self.words, self.slow, self.never, self.coming = text, at, at, loses, stuck, words, slow, never, None
        place = type('Place', (), dict(CurrentName=property(lambda _: self.place())))()
        self.window = Box(app='Code.exe', at=dict(window_id=7), title='a.py', url='', body=[dict(role='Button', label=self.place(), el=place)] if tells else [], chord=self.key)
        self.board, self.past, self.typing, self.moment, self.due, self.last, self.keys = None, [], False, 0, [], -9, []
        self.watch = activity.Watch()

    def put_in(self, new, typing=False):
        if not (typing and self.typing and self.at == self.mark):
            self.past.append((self.text, self.at, self.mark))
        self.future = []
        here = self.cut()
        self.text, self.typing = self.text[:here.start] + new + self.text[here.stop:], typing
        self.at = self.mark = here.start + len(new)

    def place(self):
        marked = f' ({abs(self.at - self.mark)} selected)' * (self.at != self.mark)
        return f'Ln {self.text.count(chr(10), 0, self.at) + 1}, Col {self.at - self.text.rfind(chr(10), 0, self.at)}{marked}'

    def tick(self, *_):
        self.moment += 1
        if self.coming and self.moment >= self.coming[0]:
            text, self.coming = self.coming[1], None
            self.put_in(text)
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
            self.coming = None if self.never else (self.moment + self.slow, self.board.replace(self.loses, '', 1) if self.loses else self.board)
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
        me = Box(activity=self.watch, halted=False, check=lambda: None, person_working=self.working)

        def copied(press, wait=0):
            self.board = None
            press()
            self.tick()
            return self.board
        clip = Box(copied=copied, put=lambda text: setattr(self, 'board', text))
        with patch.object(codeput.borrow, 'Clip', lambda w: contextlib.nullcontext(clip)), patch.object(codeput.activity, 'QUIET', 0), patch.object(codeput.letgo, 'pause', self.tick), \
                patch.object(codeput, 'time', Box(monotonic=lambda: self.moment / 20, perf_counter=time.perf_counter)):
            return codeput.put(me, self.window, text)


class Typed(unittest.TestCase):
    NEW = 'var speed = 12.5\n\tprint("speed: %s" % [speed])'

    def test_whole_and_nothing_else(self):
        for at, name in ((SCRIPT.index('\t\n') + 1, 'after an indent'), (SCRIPT.index('\n\nfunc') + 1, 'on an empty line'), (len(SCRIPT), 'at the end')):
            with self.subTest(name):
                e = Editor(SCRIPT, at)
                self.assertTrue(e.put(self.NEW)['ok'])
                self.assertEqual((e.text, e.at), (SCRIPT[:at] + self.NEW + SCRIPT[at:], at + len(self.NEW)))

    def test_a_paste_that_comes_late(self):
        """Marking the text in front of the cursor before it is there would lose all of that."""
        at = SCRIPT.index('print')
        for slow in (0, 1, 9, 90):
            e = Editor(SCRIPT, at, slow=slow)
            self.assertTrue(e.put(self.NEW)['ok'])
            self.assertEqual(e.text, SCRIPT[:at] + self.NEW + SCRIPT[at:])

    def test_an_editor_that_does_not_tell_the_place(self):
        e = Editor(SCRIPT, 13, tells=False, slow=1)
        self.assertTrue(e.put(self.NEW)['ok'])
        e = Editor(SCRIPT, 13, tells=False, never=True)
        e.past.append((SCRIPT[5:], 0, 0))                   # his own last change
        self.assertEqual((e.put(self.NEW)['text'], e.text), (codeput.LEFT, SCRIPT))

    def test_the_place_that_the_editor_tells(self):
        for was, now, text, want in (('Ln 3, Col 1', 'Ln 5, Col 4', 'a\nb\n  c', True), ('Ln 3, Col 1', 'Ln 4, Col 4', 'a\nb\n  c', False), ('Ln 3, Col 1', 'Ln 5, Col 3', 'a\nb\n  c', False),
                                     ('Ln 12, Col 1 (90 selected)', 'Ln 2, Col 3', 'a\nbc', True), ('Ln 1, Col 1', 'Ln 12, Col 1 (90 selected)', 'a\nbc', False), ('Zeile 1.204, Spalte 7', 'Zeile 1.205, Spalte 2', 'x\ny', True),
                                     ('Ln 3, Col 5', 'Ln 3, Col 9', '(ab)', True), ('Ln 3, Col 5', 'Ln 3, Col 8', '(ab)', False), ('Ln 1, Col 1', 'Ln 14, Col 5', '(ab)', False), ('Ln 3, Col 5', '3 selections', '(ab)', False)):
            self.assertEqual(codeput.moved(was, now, text), want, (was, now, text))

    # as VS Code's own language packs have them: one place, and one with something marked
    TOLD = {'ja': ('\u884c {0}\u3001\u5217 {1}', ' ({2} \u500b\u9078\u629e)'), 'zh-hans': ('\u884c {0}\uff0c\u5217 {1}', ' (\u5df2\u9009\u62e9{2})'), 'zh-hant': ('\u7b2c {0} \u884c\uff0c\u7b2c {1} \u6b04', ' (\u5df2\u9078\u53d6 {2})'),
            'ko': ('\uc904 {0}, \uc5f4 {1}', '({2} \uc120\ud0dd\ub428)'), 'de': ('Zeile {0}, Spalte {1}', ' ({2} ausgew\xe4hlt)')}

    def test_a_late_paste_in_other_languages(self):
        """An editor whose place is not understood counts as one that tells none, and then the text in front of the cursor is marked while the paste is still on its way."""
        at = SCRIPT.index('print')
        for name, (place, marked) in self.TOLD.items():
            class Translated(Editor):
                def place(self):
                    line, col = self.text.count('\n', 0, self.at) + 1, self.at - self.text.rfind('\n', 0, self.at)
                    return (place + marked * (self.at != self.mark)).format(line, col, abs(self.at - self.mark))
            for slow in (1, 5, 90):             # at 5 it comes just when the text in front of the cursor is marked
                with self.subTest(language=name, slow=slow):
                    e = Translated(SCRIPT, at, slow=slow)
                    answer = e.put(self.NEW)
                    self.assertEqual(e.text, SCRIPT[:at] + self.NEW + SCRIPT[at:])
                    self.assertTrue(answer['ok'], answer)

    def test_a_place_with_its_numbers_first(self):
        self.assertTrue(codeput.moved('3. Sat\u0131r, 1. S\xfctun (9 se\xe7ildi)', 'Sat\u0131r 4, S\xfctun 2', 'a\nb'))
        for other in ('3 selections', 'Spaces: 4', 'UTF-8', 'Python 3.13, 64 bit', '12, 14', '\u7b2c 3 \u884c'):
            self.assertIsNone(codeput.PLACE.fullmatch(other), other)

    def test_a_paste_that_never_comes(self):
        e = Editor(SCRIPT, 13, never=True)
        r = e.put(self.NEW)
        self.assertEqual((r['ok'], e.text), (False, SCRIPT))
        self.assertNotIn('ctrl+shift+home', e.keys)

    def test_a_marked_text_is_replaced(self):
        e = Editor(SCRIPT, SCRIPT.index('"hi"'))
        e.mark = e.at + 4
        self.assertTrue(e.put('"ho"')['ok'])
        self.assertEqual(e.text, SCRIPT.replace('hi', 'ho'))

    def test_lost_letters_go_out_again(self):
        for lost in ('v', '"', '\t', '12.5'):
            with self.subTest(lost=lost):
                e = Editor(SCRIPT, SCRIPT.index('\t\n') + 1, loses=lost)
                r = e.put(self.NEW)
                self.assertEqual((r['ok'], r['text'], e.text), (False, codeput.UNDONE, SCRIPT))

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
                            self.assertRegex(said, 'type that again', (start, gap, e.keys))
                        text = text.replace(x, '', 1)
                    if said in (codeput.INEXACT, codeput.TYPED_OUT):        # the editor lost letters and he typed: he is told to look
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
        self.assertEqual((r['ok'], r['text']), (False, codeput.LEFT))

    def test_a_refused_key_is_told_as_that(self):
        e = Editor(SCRIPT, len(SCRIPT))

        def held(keys):
            raise pilot.Stop('he is holding shift, ctrl or alt in this browser right now, so this was not pressed')
        e.window.chord = held
        r = e.put('a = (1)')
        self.assertFalse(r['ok'])
        self.assertIn('he is holding', r['text'])
        self.assertEqual(e.text, SCRIPT)

    def test_no_text_there(self):
        e = Editor(SCRIPT, 13, words=False)
        self.assertIsNone(e.put(self.NEW))
        self.assertEqual(e.text, SCRIPT)


if __name__ == '__main__':
    unittest.main()
