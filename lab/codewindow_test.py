"""A tentative request about code must not swallow an unrelated order. No window or network."""
import sys
import tempfile
from contextlib import nullcontext
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import codepatch
import daywords
import deskwork
import pc
import codewindow
import pilot


class SplitEditor(unittest.TestCase):
    def editor(self, first, second, name):
        def elements(*items):
            return Box(Length=len(items), GetElement=items.__getitem__)
        def tab(path):
            label = Box(CurrentName=str(path))
            return Box(CurrentClassName='tab active selected', FindFirst=lambda *_: label)
        focused = Box(CurrentName=name + ', editor', CurrentClassName='native-edit-context', CurrentIsPassword=False)
        editor = object.__new__(codewindow.Editor)
        editor.root = Box(FindAll=lambda *_: elements(tab(first), tab(second)), FindFirst=lambda *_: focused)
        editor.tab, editor.focus = 'tab', 'focus'
        editor.window = Box(title='● ' + name + ' - Project - Visual Studio Code')
        editor.uia = Box(CreatePropertyCondition=lambda *args: args)
        editor.me = Box(check=lambda: None)
        editor.path = editor.file()
        return editor

    def test_only_the_focused_side_is_saved(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(codewindow.borrow, 'Clip', return_value=nullcontext()):
            for goal, name in (('Save this file', 'build.py'), ('Save the current document', 'rules.lua'),
                               ('Save my edits', 'Game.cs'), ('Save the active file', 'prefs.ini'),
                               ('Please save it in place', 'start.json')):
                with self.subTest(goal=goal):
                    self.assertEqual(deskwork.intent('code.exe', goal), 'save')
                    path = Path(folder, name)
                    ed = self.editor(Path(folder, 'other.txt'), path, name)
                    ed.buffer = lambda: 'fresh'
                    def write(keys):
                        self.assertEqual(keys, 'ctrl+s')
                        Path(ed.path).write_text('fresh')
                    ed.key = write
                    self.assertEqual(ed.save()[0], 'done')
                    self.assertEqual(path.read_text(), 'fresh')

    def test_duplicate_basenames_or_disagreeing_focus_are_not_enough(self):
        one = Path.cwd() / 'a' / 'price.py'
        for other in ('price.py', 'total.py'):
            ed = self.editor(one, Path.cwd() / 'b' / other, 'price.py')
            if other != 'price.py':
                ed.window.title = 'total.py - Project - Visual Studio Code'
            self.assertFalse(ed.file())


class Fallback(unittest.TestCase):
    def run_order(self, goal, *, focused=True, disk=None):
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
        me.host = Box(owner=lambda do: None, quick=lambda text, window: daywords.quick(me.host, text, window), private=lambda: None,
                      s=Box(terppilot=me, pending=None), addons={}, desktop=None,
                      brain=lambda *a, **kw: Box(ask=lambda *a, **kw: dict(final='{}')), forget=lambda *a, **kw: None)
        me.pointed = lambda g: ''
        editor = object.__new__(codewindow.Editor)
        editor.me, editor.window, editor.path = me, window, r'C:\demo\price.py'
        editor.guard, editor.buffer, editor.key, editor.disk = me.check, self.fail, self.fail, lambda: disk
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

    def test_a_quote_or_a_negative_target_is_not_an_order(self):
        for goal in ('Change this to be a warning message in the README, not the code',
                     'Fix it is what the tester wrote on the ticket, can you read that comment back?',
                     '"Add a parameter" is what the reviewer said about this function.',
                     'Rename this function: what does that mean?',
                     'Fix it in the sense of "fix" as in "fix a bug report" format, not the code',
                     'Fix it in the sense of the word function',
                     'Change it as in change a variable name',
                     'Edit this comment but leave the code alone',
                     'Change the heading, not the script',
                     'Edit this to make the heading bigger, I mean just explain why the heading is small',
                     'Add this to my list of accessibility tasks for the sprint, not a code change',
                     'Add to my list of TODOs, what makes a good TODO comment style',
                     'Add this comment to my notes',
                     'Change the label on my timer to Pizza',
                     'Add a comment on the issue to tell them we ship Friday',
                     'Change this function? Leave the file alone.',
                     'Fix it, I mean the function in yesterday’s notes',
                     'Edit this to explain why it calls that method',
                     'Change the title of my ticket about the function',
                     'Add this comment, can you tell me who wrote it?',
                     'Change the function name?'):
            with self.subTest(goal=goal):
                self.assertIsNone(deskwork.intent('code.exe', goal))
                self.assertFalse(codepatch.script(goal))
        self.assertTrue(codepatch.script('Could you rename this function to subtotal?'))
        self.assertEqual(deskwork.intent('code.exe', 'Change this text to "What now?"'), 'edit')

    def test_a_file_that_is_only_shown_in_part_is_not_touched(self):
        with patch.object(codepatch, 'plan', side_effect=AssertionError('only a part of the file')):
            planned, result = self.run_order('Rename this function to subtotal', disk='x = 1\n' * 900)
        self.assertTrue(planned, result)

    def test_no_matching_script_edit_is_not_a_failed_write(self):
        doc = dict(file='bill.gd', document=1, text='func bill(): pass', line=1, selection='')
        host = Box(goal='Add a check here', approve=self.fail)
        def read(act, **kwargs):
            self.assertEqual(act, 'buffer')
            return doc
        with patch.object(codepatch, 'plan', return_value=None):
            with self.assertRaises(pc.Unmatched):
                codepatch.edit_script(host, lambda: None, read)

    def test_not_an_editor(self):
        planned, result = self.run_order('Change the text on the page', focused=False)
        self.assertTrue(planned, result)
        planned, result = self.run_order('Throw away my changes in this file', focused=False)
        self.assertFalse(planned, result)
        self.assertNotEqual(result['status'], 'done')


if __name__ == '__main__':
    unittest.main()
