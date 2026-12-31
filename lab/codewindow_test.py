"""A tentative request about code must not swallow an unrelated order. No window or network."""
import sys
import tempfile
from contextlib import nullcontext
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import codecontrol
import codepatch
import codewindow
import daywords
import deskwork
import pc
import openfile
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


    def test_a_panel_can_give_the_cursor_back_only_to_the_verified_tab(self):
        import reader
        import small
        path = str(Path.cwd() / 'price.py')
        panel = Box(CurrentName='Problems', CurrentClassName='tree', CurrentControlType=50023, CurrentIsPassword=False)
        active = [panel]
        box = Box(CurrentName='price.py, editor', CurrentClassName='native-edit-context',
                  CurrentControlType=50004, CurrentIsPassword=False, SetFocus=lambda: active.__setitem__(0, box))
        row = dict(role='Edit', label=box.CurrentName, el=box, id=7)
        w = Box(app='Code.exe', url=openfile.INSIDE + 'x', title='price.py - shop - Visual Studio Code',
                body=[row], read=lambda: w, chord=self.fail, at=dict(window_id=7), monaco=lambda r: r['el'] is box,
                cursor=lambda: row if active[0] is box else None, holds_cursor=lambda r: active[0] is r['el'])
        e = object.__new__(codewindow.Editor)
        e.root = Box(FindFirst=lambda *a: active[0])
        e.path, e.focus, e.window, e.hwnd = path, 1, w, 7
        e.me = Box(check=lambda: None, person_working=lambda w: None)
        e.file = lambda: path
        e.change = lambda: ('done', 'Fixed price.', 1) if e.focused() else None
        part = object.__new__(reader.Reader)
        part.host = Box(terppilot=e.me)
        with patch.object(codewindow, 'Editor', return_value=e), patch.object(reader.undo, 'note'), \
                patch('native.u.GetForegroundWindow', return_value=7):
            self.assertEqual(part.change_code(w), 'Fixed price.')
            self.assertIs(active[0], box)
            active[0] = panel
            w.title = 'other.py - shop - Visual Studio Code'
            self.assertRaisesRegex(small.Which, 'Which open file', part.change_code, w)
            self.assertIs(active[0], panel)
            w.title = 'price.py - shop - Visual Studio Code'
            w.body = [row, dict(row)]
            self.assertRaisesRegex(small.Which, 'Which open file', part.change_code, w)
            self.assertIs(active[0], panel)


    def test_repair_the_selected_problem_without_a_visible_monaco_row(self):
        import reader
        import small
        path = str(Path.cwd() / 'price.py')
        panel = Box(CurrentControlType=50024, CurrentIsPassword=False)
        active = [panel]
        box = Box(CurrentName='The editor is not accessible at this time.', CurrentClassName='native-edit-context',
                  CurrentControlType=50004, CurrentIsPassword=False, SetFocus=lambda: active.__setitem__(0, box))
        group = dict(role='Group', label=path)
        error = dict(role='TreeItem', label='Error: Unterminated string literal. at line 2 and character 26. generated by ts', focused=True)
        w = Box(app='Code.exe', url=openfile.INSIDE + 'x', title='price.py - shop - Visual Studio Code',
                body=[group, error], read=lambda: w, chord=self.fail, at=dict(window_id=7), monaco=lambda r: False,
                holds_cursor=lambda r: active[0] is r['el'])
        e = object.__new__(codewindow.Editor)
        e.root = Box(FindFirst=lambda *a: active[0], FindAll=lambda *a: Box(Length=1, GetElement=lambda i: box))
        e.uia = Box(CreatePropertyCondition=lambda *args: args)
        e.path, e.focus, e.window, e.hwnd = path, 1, w, 7
        e.file, e.disk = lambda: path, lambda: 'total = 0\ncurrency = "USD\n'
        e.dirty = False
        e.change = lambda: ('done', 'Fixed price.', 1) if e.focused() else None
        part = object.__new__(reader.Reader)
        part.host = Box(terppilot=Box(check=lambda: None, person_working=lambda w: None), said='repair it')
        e.me = part.host.terppilot
        with patch.object(codewindow, 'Editor', return_value=e), patch.object(reader.undo, 'note'), \
                patch('native.u.GetForegroundWindow', return_value=7):
            step = dict(do='openfile')
            group['label'] = str(Path.cwd() / 'cost.py')
            self.assertRaises(small.Which, part.serve, step, w)
            self.assertIs(active[0], panel)
            group['label'] = path
            self.assertEqual(part.serve(step, w), 'Fixed price.')
            self.assertIs(active[0], box)

    def test_hidden_editor_requires_both_the_live_buffer_and_the_saved_copy(self):
        import reader
        import small
        path = str(Path.cwd() / 'price.py')
        before, after = 'price = 12\n', 'price = 15\n'
        active = [Box(CurrentControlType=50024, CurrentIsPassword=False)]
        box = Box(CurrentName='The editor is not accessible at this time.', CurrentClassName='native-edit-context',
                  CurrentControlType=50004, CurrentIsPassword=False, SetFocus=lambda: active.__setitem__(0, box))
        row = dict(role='Edit', label=box.CurrentName, el=box, id=7)
        w = Box(app='Code.exe', url=openfile.INSIDE + 'x', title='price.py - shop - Visual Studio Code',
                body=[row], read=lambda: w, chord=self.fail, at=dict(window_id=7), monaco=lambda r: r is row,
                cursor=lambda: row if active[0] is box else None, holds_cursor=lambda r: active[0] is r['el'])
        file = openfile.File('price.py', path, '', row)
        file.off = True
        openfile.fill(file, before, False)
        e = object.__new__(codewindow.Editor)
        e.root = Box(FindFirst=lambda *a: active[0])
        e.path, e.focus, e.window, e.hwnd = path, 1, w, 7
        e.file, e.disk = lambda: path, lambda: before
        host = Box(private=lambda: None)
        host.terppilot = e.me = Box(check=lambda: None, person_working=lambda w: None, host=host, goal='make price 15',
                                   more_to_come=lambda step: False, risk=lambda step, w: False)
        part = object.__new__(reader.Reader)
        part.host = host
        writes = []
        e.read_buffer = lambda: before
        e.write_buffer = lambda a, b: writes.append((a, b)) is None
        with patch.object(codewindow, 'Editor', return_value=e), patch.object(reader.undo, 'note'), \
                patch.object(codewindow.mandate, 'steered'), patch.object(openfile, 'of', return_value=file), \
                patch.object(codepatch, 'plan', return_value=('12', '15', 'Set the price.')), patch('native.u.GetForegroundWindow', return_value=7):
            self.assertEqual(part.change_code(w), 'Set the price.')
            self.assertEqual(writes, [(before, after)])
            e.read_buffer = lambda: 'different tab'
            self.assertRaises((pc.Trouble, small.Which), part.change_code, w)
            self.assertEqual(writes, [(before, after)])


class NativeProof(unittest.TestCase):
    def test_prose_in_an_editor_stays_with_the_text_tools(self):
        for app, suffix in [('notepad++.exe', ' - Notepad++'), ('devenv.exe', ' - Microsoft Visual Studio')]:
            window = Box(app=app, at={}, title='*Shopping list.md' + suffix)
            for goal in ('Replace bread with bagels', 'Set the price to 12', 'Rewrite the selected text'):
                self.assertIsNone(deskwork.match(None, window, goal), goal)
            window.title = 'prices.py' + suffix
            self.assertEqual(deskwork.match(None, window, 'Set the price to 12'), ('price', '12'))
            self.assertEqual(deskwork.match(None, window, 'Replace bread with bagels'), 'edit')

    def test_two_numbers_need_two_distinct_matches_before_one_write(self):
        editor = object.__new__(codewindow.Editor)
        writes = []
        editor.path, editor.window = 'settings.py', Box()
        editor.me = Box(risk=lambda *a: False, more_to_come=lambda *a: False)
        editor.read_buffer = lambda: text
        editor.write_buffer = lambda before, after: writes.append((before, after)) is None
        changes = (('delay', '30'), ('retries', '1'))
        for text in ('delay = 3\n', 'delay = 3\nretries = 4\nretries = 2\n'):
            self.assertEqual(editor.edit_pair(changes)[0], 'ask')
            self.assertFalse(writes)
        text = 'retries = 10\n# delay = 42\ndelay = 4\n'
        self.assertEqual(editor.edit_pair(changes)[0], 'done')
        self.assertEqual(writes, [(text, 'retries = 1\n# delay = 42\ndelay = 30\n')])

    def test_question_reads_the_unsaved_function_but_cannot_edit_it(self):
        editor = object.__new__(codewindow.Editor)
        editor.path = 'count.py'
        calls = []
        def ask(prompt, before):
            before()
            calls.append(prompt)
            return dict(final='Returns the length of the list.')
        host = Box(private=lambda: None, brain=lambda *a, **kw: Box(ask=ask), forget=lambda *a, **kw: None)
        editor.me = Box(host=host, goal='What does the size function do here?')
        editor.guard = lambda: None
        editor.read_buffer = lambda: 'def size(items):\n    return len(items)\n'
        editor.write_buffer = self.fail
        self.assertEqual(deskwork.intent('cursor.exe', editor.me.goal), 'explain')
        self.assertEqual(editor.explain(), ('answer', 'Returns the length of the list.', len(calls)))
        self.assertIn('return len(items)', calls[0])
        editor.read_buffer = lambda: '   '
        self.assertEqual(editor.explain()[2], 0)
        self.assertEqual(len(calls), 1)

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
        me.host = Box(owner=lambda do: None, quick=lambda text, window: daywords.quick(me.host, text, window), private=lambda: None,
                      s=Box(terppilot=me, pending=None), addons={}, desktop=None,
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
