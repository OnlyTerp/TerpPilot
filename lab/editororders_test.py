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

    def test_type_uses_the_cursor_not_a_planner_supplied_id(self):
        editor = dict(role='Edit', focused=True, label='lines.py')
        window = Page(editor, dict(role='Edit', label='Find'), title='lines.py - Visual Studio Code',
                      app='Code.exe', url=openfile.INSIDE+'workbench')
        window.monaco = lambda row: row['label'] == 'lines.py'
        actor = pilot.TerpPilot(Driver(window), None, self.fail)
        actor.goal = 'read the file'
        actor.check = lambda: None
        actor.person_working = lambda w: None
        with self.assertRaisesRegex(pilot.Stop, 'reviewed change'):
            actor.act(dict(do='type', text='run()', id=2), window)
        self.assertEqual(window.cursor()['value'], '')

    def test_no_unrequested_code(self):
        for goal, text in [('type x here', 'X'), ('type x here', 'x()'), ('do not type x', 'x'),
                           ('read me this file', 'x'), ('type x, not y', 'y'), ('type "Hi"', 'hi'),
                           ('write a print hello line', 'print(hello())'), ('write a print hello line', 'print("hello"); go()')]:
            with self.subTest(goal, text=text), self.assertRaisesRegex(pilot.Stop, 'reviewed change'):
                self.type_at(goal, text, True, previous='type '+text)
        for options in (dict(guest=True), dict(title='.env')):
            with self.subTest(options), self.assertRaisesRegex(pilot.Stop, 'reviewed change'):
                self.type_at('type x', 'x', True, **options)


if __name__ == '__main__':
    unittest.main()
