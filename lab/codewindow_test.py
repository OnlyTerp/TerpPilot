"""A tentative request about code must not swallow an unrelated order. No window or network."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import codewindow
import pilot


class Fallback(unittest.TestCase):
    def run_order(self, goal, *, focused=True):
        planned = []
        def ask(text, on_text=None, picture=None):
            planned.append(text)
            on_text('{"do":"ask","say":"Which one?"}\n')
            return dict(final='', text='')

        text = 'def amount():\n    return 42\n'
        pattern = Box(DocumentRange=Box(GetText=lambda n: text))
        el = Box(GetCurrentPattern=lambda _: Box(QueryInterface=lambda _: pattern))
        box = dict(el=el, label='price.py, editor', role='Edit', value=text, id=1)
        window = Box(app='Code.exe', title='price.py - Visual Studio Code', at=dict(window_id=0, pid=0),
                     url='vscode-file://vscode-app/workbench.html', cursor=lambda: box if focused else None,
                     monaco=lambda r: True, marked=lambda r: ('', text), tap=self.fail,
                     read=lambda: window, glance=lambda: window, rows={1: box}, text=text, body=[box],
                     describe=lambda: text, tabs=[], snapshot=None, blind=False)
        brain = Box(long=10 ** 9, name='planner', drop=lambda: True, gone=lambda: False, ask=ask)
        me = pilot.TerpPilot(Box(call=lambda *a, **kw: dict(ok=True, data={}, image=None)), brain, self.fail)
        me.host = Box(owner=lambda do: None, quick=lambda *a: None, private=lambda: None,
                      brain=lambda *a, **kw: Box(ask=lambda *a, **kw: dict(final='{}')), forget=lambda *a, **kw: None)
        me.pointed = lambda g: ''
        editor = object.__new__(codewindow.Editor)
        editor.me, editor.window, editor.path = me, window, r'C:\demo\price.py'
        editor.guard, editor.buffer, editor.key = me.check, self.fail, self.fail
        with patch.object(codewindow, 'Editor', return_value=editor), \
                patch('gaming.closed', return_value=False), patch('handover.above', return_value=False):
            result = me.run(goal, window, 1, Box(describe=lambda w: '', current=lambda: window), [])
        return planned, result

    def test_wrong_editor_guess_reaches_planner(self):
        for goal in ('Add a comment to the issue that we ship Friday', 'Change the branch to main',
                     'Set the label of my timer to pizza', 'Change the text of the meeting invitation',
                     'Add a comment to the design review', 'Update the heading on the open web page',
                     'Change the label of my alarm to lunch', 'Add a check to my packing list',
                     'Edit the text of the reminder', 'Replace the issue title with Budget'):
            with self.subTest(goal=goal):
                planned, result = self.run_order(goal)
                self.assertTrue(planned, result)

    def test_not_an_editor(self):
        planned, result = self.run_order('Change the text on the page', focused=False)
        self.assertTrue(planned, result)
        planned, result = self.run_order('Throw away my changes in this file', focused=False)
        self.assertFalse(planned, result)
        self.assertNotEqual(result['status'], 'done')


if __name__ == '__main__':
    unittest.main()
