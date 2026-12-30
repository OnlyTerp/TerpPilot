"""A tentative request about code must not swallow an unrelated order. No window or network."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import codepatch
import deskwork
import pc
import codewindow
import openfile
import pilot


class Fallback(unittest.TestCase):
    def run_order(self, goal, *, focused=True, disk=None, shown=None, line=1, answer='{}', reads=None):
        planned = []
        def ask(text, on_text=None, picture=None):
            planned.append(text)
            on_text('{"do":"ask","say":"Which one?"}\n')
            return dict(final='', text='')

        text = shown or 'def amount():\n    return 42\n'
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
                      brain=lambda *a, **kw: Box(ask=lambda q, **kw: (reads is not None and reads.append(q), dict(final=answer))[1]), forget=lambda *a, **kw: None)
        me.pointed = lambda g: ''
        editor = object.__new__(codewindow.Editor)
        editor.me, editor.window, editor.path = me, window, r'C:\demo\price.py'
        editor.guard, editor.buffer, editor.key, editor.disk = me.check, self.fail, self.fail, lambda: disk
        file = openfile.File('price.py', editor.path, text, box)
        file.line = line
        openfile.fill(file, disk or text, False)
        with patch.object(codewindow, 'Editor', return_value=editor), patch.object(openfile, 'of', return_value=file), patch.object(openfile, 'note', return_value=''), \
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

    def test_a_long_file_is_planned_from_all_of_it(self):
        rows = [f'line_{n} = {n}' for n in range(1, 5001)]
        rows[3999:4001] = ['def archive_entries(days):', '    return days > 90']
        disk, shown = '\n'.join(rows) + '\n', '\n'.join(rows[:500]) + '\n'
        reads = []
        self.run_order('Change the days in this function archive_entries to 45', disk=disk, shown=shown, reads=reads)
        self.assertEqual(len(reads), 1)
        self.assertIn('return days > 90', reads[0])     # far below what shows
        self.assertLess(len(reads[0]), 60000)
        # What shows is not that file: another folder has one of the same name. Then its text goes nowhere.
        reads.clear()
        self.run_order('Change the days in this function archive_entries to 45', disk=disk.replace('line_3 =', 'other_3 ='), shown=shown, reads=reads)
        self.assertNotIn('return days > 90', reads[0])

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
