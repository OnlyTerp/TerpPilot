"""Ordinary cursor orders on .py files: ten VS Code and five Notepad++ orders from the public desktop comparison."""
import unittest
from unittest.mock import patch

from injection_test import Driver, Native, Page
import deaf
import openfile
import pilot


ORDERS = (
    ('type x here', 'x'), ('write this line: red_fox', 'red_fox'), ('type tax = 3', 'tax = 3'),
    ('write name = total at the cursor', 'name = total'), ('Type "BlueFlag"', 'BlueFlag'),
    ('type 0.9 here', '0.9'), ('write this line: return total', 'return total'), ('type new_count', 'new_count'),
    ('write fee + 3 at the cursor', 'fee + 3'), ('Type "SkipThis"', 'SkipThis'),
    ('type y here', 'y'), ('write this line: day = 2', 'day = 2'), ('type score', 'score'),
    ('write green = 1 at the cursor', 'green = 1'), ('Type "ABC"', 'ABC'),
)


class Orders(unittest.TestCase):
    def type_at(self, goal, text, page, *, title='lines.py', guest=False, previous=''):
        if page:
            window = Page(title=title+' - Visual Studio Code', app='Code.exe', url=openfile.INSIDE+'workbench')
            window.typing = lambda: True
            window.write = lambda value, many: window.did.append(value)
        else:
            window = Native(title=title+' - Notepad++', app='notepad++.exe', url='')
            window.heard = window.did.append
        actor = pilot.TerpPilot(Driver(window), None, self.fail)
        actor.goal, actor.spoken, actor.order = goal, previous or goal, previous or goal
        actor.guest = guest
        actor.check = lambda: None
        actor.person_working = lambda w: None
        with patch.object(openfile, 'unlisted', return_value=dict(focused=True, role='Edit', label='lines.py')), \
                patch.object(pilot.codeput, 'put', lambda me, window, text: window.did.append(text) or dict(ok=True, ms=1, text='')), \
                patch.object(deaf, 'box', return_value=0), patch.object(deaf, 'way', return_value=''):
            actor.act(dict(do='type', text=text), window)
        return window.did

    def test_ordinary_orders_need_no_card(self):
        for i, (goal, text) in enumerate(ORDERS):
            with self.subTest(goal):
                self.assertEqual(self.type_at(goal, text, i < 10), [text])

    def test_requested_print_call(self):
        for page in (False, True):
            for text in ('print("hello")', "print('hello')", 'print("Hello")'):
                with self.subTest(page=page, text=text):
                    self.assertEqual(self.type_at('write a print hello line', text, page), [text])

    def test_no_unrequested_code(self):
        for goal, text in [('type x here', 'X'), ('type x here', 'x()'), ('do not type x', 'x'),
                           ('read me this file', 'x'), ('type x, not y', 'y'), ('type "Hi"', 'hi'),
                           ('write a print hello line', 'print(hello())'), ('write a print hello line', 'print("hello"); go()')]:
            with self.subTest(goal, text=text), self.assertRaisesRegex(pilot.Stop, 'reviewed change'):
                self.type_at(goal, text, True, previous='type '+text)
        for options in (dict(guest=True), dict(title='.env')):
            with self.subTest(options), self.assertRaisesRegex(pilot.Stop, 'reviewed change'):
                self.type_at('type x', 'x', True, **options)

    def test_a_file_that_steers_agents_shows_what_is_typed_first(self):
        for title in ('AGENTS.md', 'CLAUDE.md', '.cursorrules'):
            with self.subTest(title):
                cards = []
                self.fail = lambda *a, **k: cards.append(a) or False
                with self.assertRaises(PermissionError):
                    self.type_at('type x here', 'x', True, title=title)
                self.assertIn(f'{title}, which tells agents and tools what to do: "x"', str(cards))
                self.assertEqual(len(cards), 1)

    def test_a_new_file_takes_what_he_ordered_after_a_card_with_all_of_it(self):
        code, goal = 'def add(a, b):\n    return a + b\n', 'write a function that adds two numbers'
        for yes in (True, False):
            cards = []
            self.fail = lambda *a, **k: cards.append(a) or yes
            try:
                did = self.type_at(goal, code, True, title='Untitled-1')
            except PermissionError:
                did = []
            self.assertEqual(did, [code] * yes)
            self.assertIn(code, cards[0][0])
        for title in ('\u25cf Untitled-1', 'lines.py'):          # there is something in it already
            with self.assertRaisesRegex(pilot.Stop, 'reviewed change'):
                self.type_at(goal, code, True, title=title)
        with self.assertRaisesRegex(pilot.Stop, 'reviewed change'):
            self.type_at(goal, code, True, title='Untitled-1', guest=True)


if __name__ == '__main__':
    unittest.main()
