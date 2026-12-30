"""A tentative request about code must not swallow an unrelated order. No window or network."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import codecontrol
import codewindow
import pc
import pilot


class NativeProof(unittest.TestCase):
    def test_discard_rechecks_disk_after_selecting(self):
        editor = object.__new__(codecontrol.Native)
        editor.me = Box(risk=lambda *a: False, more_to_come=lambda *a: False)
        editor.window = Box()
        editor.buffer = lambda: 'before'
        editor.disk = lambda: 'approved'
        def select(*args):
            editor.disk = lambda: 'saved by another program'
        editor.select, editor.paste = select, self.fail
        with self.assertRaisesRegex(pc.Trouble, 'saved version changed'):
            editor.replace('before', 0, 6, 'approved', discard=True)

    def test_notepad_tab_reuse_and_multiple_selections(self):
        editor = object.__new__(codecontrol.Scintilla)
        editor.at, editor.doc, editor.hwnd = 4, 50, 8
        info = {2357: 50, 2137: 65001, 2570: 1, 2159: 1}
        with patch('native.title', return_value=r'*C:\demo\cost.py - Notepad++'), \
                patch('chords.focus', return_value=4), patch('knobs.send', side_effect=lambda hwnd, key: info[key]):
            self.assertEqual(editor.file(), r'C:\demo\cost.py')
            self.assertTrue(editor.dirty)
            info[2357] = 51
            self.assertIsNone(editor.file())
            info.update({2357: 50, 2570: 2})
            self.assertIsNone(editor.file())

    def test_visual_studio_verifies_exact_span_not_spoken_line_number(self):
        editor = object.__new__(codecontrol.Studio)
        editor.pattern = Box(GetSelection=lambda: Box(Length=1))
        editor.span, editor.chosen = (9, 14), 'speed'
        selection = Box(Text='speed', TopPoint=Box(AbsoluteCharOffset=9), BottomPoint=Box(AbsoluteCharOffset=14))
        self.assertTrue(editor.selected(selection))
        selection.TopPoint.AbsoluteCharOffset = 19
        selection.BottomPoint.AbsoluteCharOffset = 24
        self.assertFalse(editor.selected(selection))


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
