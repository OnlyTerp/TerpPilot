"""A tentative request about code must not swallow an unrelated order. No window or network."""
import os
import sys
import tempfile
from contextlib import nullcontext
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import codecontrol
import codeintent
import codepatch
import codewindow
import daywords
import deskwork
import native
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

    def test_a_file_that_is_formatted_while_it_is_saved_counts_only_when_the_editor_shows_it(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(codewindow.borrow, 'Clip', return_value=nullcontext()):
            for shown, status in (('a = 1\n', 'done'), ('a  =1', 'unproven')):
                path = Path(folder, 'price.py')
                path.write_text('old')
                os.utime(path, (1, 1))
                ed = self.editor(Path(folder, 'other.txt'), path, 'price.py')
                texts = iter(['a  =1', shown])
                ed.buffer = lambda: next(texts)
                ed.key = lambda keys: path.write_text('a = 1\n')
                clock = iter(range(99))
                with patch.object(codewindow.time, 'monotonic', lambda: next(clock)), patch.object(codewindow.time, 'sleep'):
                    self.assertEqual(ed.save()[0], status)

    def test_duplicate_basenames_or_disagreeing_focus_are_not_enough(self):
        one = Path.cwd() / 'a' / 'price.py'
        for other in ('price.py', 'total.py'):
            ed = self.editor(one, Path.cwd() / 'b' / other, 'price.py')
            if other != 'price.py':
                ed.window.title = 'total.py - Project - Visual Studio Code'
            self.assertFalse(ed.file())


class ComingBack(unittest.TestCase):
    def test_an_order_typed_in_the_bar_waits_for_the_editor_and_not_for_ever(self):
        for bar, there, waited in ([1, 1, 8, 8], True, 2), ([1] * 999, False, 0), ([8], True, 0):
            fronts, now, sleeps = iter(bar), [0.0], []
            def sleep(s):
                now[0] += s
                sleeps.append(s)
            window = Box(app='notepad++.exe', at=dict(window_id=8))
            with patch.object(native.u, 'GetForegroundWindow', lambda: next(fronts)), patch.object(codewindow.time, 'monotonic', lambda: now[0]), \
                    patch.object(codewindow.time, 'sleep', sleep), patch.object(codecontrol, 'active', lambda me, w: 'editor'):
                self.assertEqual(codewindow.opened(Box(check=lambda: None), window), 'editor')
            if there:
                self.assertEqual(len(sleeps), waited)
            else:
                self.assertLess(now[0], codewindow.BACK + .1)


    def test_only_the_list_of_suggestions_is_put_away(self):
        box = Box(CurrentClassName='native-edit-context')
        for names, closed in ((('monaco-list-row focused', 'monaco-list', 'editor-widget suggest-widget visible'), True), (('monaco-list-row', 'monaco-list', 'part sidebar'), False), (('native-edit-context',), False)):
            nodes = [Box(CurrentClassName=n) for n in names]
            front, keys = [nodes[0]], []
            def chord(key, stay):
                stay()
                keys.append(key)
                front[0] = box
            client = Box(RawViewWalker=Box(GetParentElement=lambda e: nodes[nodes.index(e) + 1] if e in nodes[:-1] else None))
            self.assertEqual(codewindow.unhinted(Box(check=lambda: None), Box(chord=chord), client, Box(FindFirst=lambda *a: front[0]), None), closed)
            self.assertEqual(keys, ['esc'] * closed)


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
        writes, lines = [], []
        editor.path, editor.window = 'settings.py', Box()
        editor.me = Box(risk=lambda *a: False, more_to_come=lambda *a: False, host=Box(approve=lambda *a: True))
        editor.guard = lambda: None
        editor.read_buffer = lambda: text
        editor.write_buffer = lambda before, after: writes.append((before, after)) is None
        editor.show = lines.append
        changes = (('delay', '30'), ('retries', '1'))
        for text in ('delay = 3\n', 'delay = 3\nretries = 4\nretries = 2\n'):
            self.assertEqual(editor.edit_pair(changes)[0], 'ask')
            self.assertFalse(writes)
        text = 'retries = 10\n# delay = 42\ndelay = 4\n'
        self.assertEqual(editor.edit_pair(changes)[0], 'done')
        self.assertEqual(writes, [(text, 'retries = 1\n# delay = 42\ndelay = 30\n')])
        self.assertEqual(lines, [1])            # the view goes to the first of them


    def test_question_uses_the_unsaved_buffer_and_cannot_become_a_write(self):
        prompts = []
        responses = iter(('{"kind":"answer","target":"size"}', '{"answer":"The number of items."}'))
        def ask(prompt, before):
            before()
            prompts.append(prompt)
            return dict(final=next(responses))
        host = Box(private=lambda: None, approve=self.fail,
                   brain=lambda *a, **kw: Box(ask=ask), forget=lambda *a, **kw: None)
        file = openfile.File('size.py', 'size.py', 'unrelated page', {})
        file.saved, file.text = False, 'def size(items): return 42'
        row = dict(label='size.py')
        window = Box(app='code.exe', url=openfile.INSIDE, cursor=lambda: row,
                     monaco=lambda r: True, marked=lambda r: None)
        editor = Box(path='size.py', window=window, guard=lambda: None, write_buffer=self.fail,
                     me=Box(host=host, goal='What does the size function do here?'),
                     read_buffer=lambda: 'def size(items): return len(items)')
        with patch.object(openfile, 'of', return_value=file):
            self.assertEqual(codeintent.resolve(editor, None)[:2], ('answer', 'The number of items.'))
        self.assertIn('return len(items)', prompts[-1])
        self.assertNotIn('return 42', prompts[-1])

    def test_private_files_and_terminals_are_not_an_editor_request(self):
        window = Box(app='Antigravity IDE.exe', url=openfile.INSIDE, title='Antigravity IDE - sheet.py',
                     rows={1:dict(focused=True, label='Terminal 1, PowerShell')})
        self.assertFalse(codeintent.source(window, 'Set the width here to 6'))
        self.assertTrue(openfile.shows_private('Antigravity IDE - .env'))
        self.assertTrue(openfile.shows_private('credentials.json - Grok Build'))
        private = Box(me=Box(host=Box(private=self.fail)), path='credentials.json', read_buffer=self.fail)
        self.assertIsNone(codeintent.resolve(private, None))

    def test_discard_rechecks_disk_after_selecting(self):
        editor = object.__new__(codecontrol.Native)
        editor.me = Box(risk=lambda *a: False, more_to_come=lambda *a: False)
        editor.window = Box()
        editor.buffer = lambda: 'before'
        editor.disk = lambda: 'approved'
        def select(*args):
            editor.disk = lambda: 'saved by another program'
        editor.select, editor.paste = select, self.fail
        def current():
            if editor.disk() != 'approved':
                raise pc.Trouble('The saved version changed.')
        with patch.object(codewindow.borrow, 'Clip', return_value=nullcontext()), self.assertRaisesRegex(pc.Trouble, 'saved version changed'):
            editor.write_buffer('before', 'approved', restore=current)

    def test_inexact_paste_is_undone_but_a_refused_paste_is_not(self):
        editor = object.__new__(codewindow.Editor)
        editor.window, editor.guard = Box(), lambda: None
        clip = Box(put=lambda text: None, ours=lambda: True, text=lambda: 'new')
        for pasted, reread, undo in [('ne', 'ne', True), ('old', 'old', False), ('ne', 'user work', False)]:
            with self.subTest(pasted=pasted, reread=reread):
                keys = []
                def key(name, stay=None):
                    if stay:
                        stay()
                    keys.append(name)
                editor.key, editor.selection = key, lambda: 'old'
                readbacks = iter([pasted, reread, 'old'])
                editor.buffer = lambda: next(readbacks)
                with patch.object(codewindow.borrow, 'Clip', return_value=nullcontext(clip)):
                    if undo:
                        with self.assertRaisesRegex(pc.Trouble, 'restored'):
                            editor.write_buffer('old', 'new')
                        self.assertIsNone(next(readbacks, None))
                    else:
                        self.assertFalse(editor.write_buffer('old', 'new'))
                self.assertEqual(keys, ['ctrl+a', 'ctrl+v'] + ['ctrl+z'] * undo)

    def test_only_the_formatting_of_the_paste_is_taken_back(self):
        editor = object.__new__(codewindow.Editor)
        editor.window, editor.guard = Box(), lambda: None
        clip = Box(put=lambda text: None, ours=lambda: True, text=lambda: 'b=2')
        keys = []
        def key(name, stay=None):
            if stay:
                stay()
            keys.append(name)
        readbacks = iter(['b = 2', 'b = 2', 'b=2'])
        editor.key, editor.selection, editor.buffer = key, lambda: 'b=1', lambda: next(readbacks)
        with patch.object(codewindow.borrow, 'Clip', return_value=nullcontext(clip)):
            self.assertTrue(editor.write_buffer('b=1', 'b=2'))
        self.assertEqual(keys, ['ctrl+a', 'ctrl+v', 'ctrl+z'])

    def test_discard_to_empty_needs_a_real_empty_readback(self):
        editor = object.__new__(codewindow.Editor)
        editor.window, editor.guard = Box(), lambda: None
        editor.selection, editor.buffer = lambda: 'old', lambda: 'old'
        editor.key = editor.window.chord = lambda key, stay=None: stay() if stay else None
        editor.focused = lambda: Box(GetCurrentPattern=lambda _: Box(QueryInterface=lambda _: pattern))
        with patch.object(codewindow.borrow, 'Clip', return_value=nullcontext()):
            for readback in (None, ' ', ''):
                pattern = Box(DocumentRange=Box(GetText=lambda n: readback))
                self.assertIs(editor.write_buffer('old', ''), readback == '')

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
    def run_order(self, goal, *, focused=True, disk=None, shown=None, line=1, answer='{}', intent='{"kind":"one","target":"change"}', reads=None, approve=None, write=None):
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
        replies = iter((intent, answer))
        def reason(q, before):
            before()
            if reads is not None:
                reads.append(q)
            return dict(final=next(replies, answer))
        me.host = Box(owner=lambda do: None, quick=lambda text, window: daywords.quick(me.host, text, window), private=lambda: None,
                      s=Box(terppilot=me, pending=None), addons={}, desktop=None,
                      brain=lambda *a, **kw: Box(ask=reason), forget=lambda *a, **kw: None)
        me.pointed = lambda g: ''
        editor = object.__new__(codewindow.Editor)
        editor.me, editor.window, editor.path = me, window, str(Path('demo') / 'price.py')
        editor.guard, editor.buffer, editor.key, editor.disk = me.check, self.fail, self.fail, lambda: disk
        me.host.approve = approve or self.fail
        editor.write_buffer = write or self.fail
        editor.show = lambda line: None
        file = openfile.File('price.py', editor.path, text, box)
        file.line = line
        openfile.fill(file, disk or text, False)
        with patch.object(codewindow, 'Editor', return_value=editor), patch.object(openfile, 'of', return_value=file), patch.object(openfile, 'note', return_value=''), \
                patch('gaming.closed', return_value=False), patch('handover.above', return_value=False):
            result = me.run(goal, window, 1, Box(describe=lambda w: '', current=lambda: window), [])
        return planned, result

    def test_scope_is_decided_from_the_request_and_file_before_a_paste(self):
        text = 'header = "quiet"\nnotes = "quiet"\n'
        changes, cards = [], []
        def approve(question, detail):
            cards.append(detail)
            return True
        def write(before, after):
            self.assertEqual(len(cards), 1)
            changes.append((before, after))
            return True
        reply = '{"old":"quiet","new":"busy"}'
        _, result = self.run_order('I need busy wherever it says quiet in this file, in both places.',
                                   intent='{"kind":"all","target":"quiet to busy","scope":"both places"}',
                                   shown=text, answer=reply, approve=approve, write=write)
        self.assertEqual(result['status'], 'done')
        self.assertEqual(changes, [(text, text.replace('quiet', 'busy'))])
        for snippet in ('@@', '-header = "quiet"', '+notes = "busy"'):
            self.assertIn(snippet, cards[0])
        _, result = self.run_order('Here in this file I need quiet to say busy.',
                                   shown=text, answer=reply)
        self.assertEqual(result['status'], 'ask')
        self.assertIn('line 1', result['say'])
        self.assertIn('line 2', result['say'])

    def test_scope_comes_from_the_words_not_a_substring_or_a_quoted_value(self):
        text = 'small = "all"\nother = "all"\n'
        answer = r'{"old":"\"all\"","new":"\"none\""}'
        intent = '{"kind":"all","target":"all to none","scope":"all"}'
        for goal in ('Change small to none.', 'Change "all" to "none".'):
            _, result = self.run_order(goal, intent=intent, shown=text, answer=answer)
            self.assertEqual(result['status'], 'ask')
        for goal in ('Replace every occurrence of "all" with "none".', 'In this file, every spot that says all needs to say none instead, yeah.', 'Wherever it says all, put none.',
                     'Anywhere it says all, swap it to none, all of them please.'):
            writes = []
            _, result = self.run_order(goal, intent=intent.replace('"scope":"all"', '"scope":"the word"'), shown=text, answer=answer, approve=lambda *a: True,
                                       write=lambda a, b: writes.append(b) is None)
            self.assertEqual(result['status'], 'done')
            self.assertEqual(writes, [text.replace('"all"', '"none"')])

    def test_explicit_global_pair_needs_no_second_model_guess(self):
        text = 'key = "sunset"\nother = "sunset"\n'
        reads, changes = [], []
        _, result = self.run_order('Replace every occurrence of sunset with dusk in this file.',
                                   intent='{"kind":"all","target":"sunset with dusk","scope":"sunset"}',
                                   shown=text, reads=reads, approve=lambda *a: True,
                                   write=lambda a, b: changes.append(b) is None)
        self.assertEqual(result['status'], 'done')
        self.assertEqual(changes, [text.replace('sunset', 'dusk')])
        self.assertFalse(any('other = ' in prompt for prompt in reads))
        _, result = self.run_order('Replace every occurrence of sunset with dusky in this file.',
                                   intent='{"kind":"all","target":"sunset with dusk","scope":"every occurrence"}',
                                   shown=text)
        self.assertNotEqual(result['status'], 'done')

    def test_numeric_change_does_not_realign_the_comment(self):
        before = 'gap = 6       # border spacing\n'
        writes = []
        _, result = self.run_order('Set the border spacing to 12, only change the number.',
                                   shown=before, approve=lambda *a: True,
                                   answer='{"old":"gap = 6       # border spacing","new":"gap = 12      # border spacing"}',
                                   write=lambda a, b: writes.append(b) is None)
        self.assertEqual(result['status'], 'done')
        self.assertEqual(writes, [before.replace('6', '12')])
        for old, new, right in (('gap = 6       ', 'gap = 12      ', 'gap = 12       '), ('# x\ngap = 6       # border', '# x\ngap = 12      # border', '# x\ngap = 12       # border'),
                                ('gap = 6', 'gap = 12', 'gap = 12'), ('gap = 6 # px', 'gap = 6 # em', 'gap = 6 # em')):
            self.assertEqual(codeintent.replacement(old, new), right)

    def test_truncated_call_does_not_replace_parseable_code(self):
        writes = []
        _, result = self.run_order('Please update the amount function to call total.',
                                   answer='{"old":"return 42","new":"return total())"}',
                                   approve=lambda *a: True, write=lambda a, b: writes.append(b) is None)
        self.assertEqual(writes, [])
        self.assertEqual(result['status'], 'fail')

    def test_a_line_that_is_still_being_typed_does_not_stop_a_change_elsewhere(self):
        text = 'width = 4\nprint('
        writes = []
        _, result = self.run_order('Set the width here to 6.', shown=text, answer='{"old":"width = 4","new":"width = 6"}',
                                   approve=lambda *a: True, write=lambda a, b: writes.append(b) is None)
        self.assertEqual((result['status'], writes), ('done', ['width = 6\nprint(']))

    def test_target_name_is_not_a_scope_for_replacing_every_match(self):
        text = 'heading = "Ready"\n\ndef echo():\n    return "Ready"\n'
        _, result = self.run_order('Update the heading from Ready to Sent. Leave the function alone.',
                                   intent='{"kind":"all","target":"Ready to Sent","scope":"heading"}',
                                   shown=text, answer='{"old":"Ready","new":"Sent"}')
        self.assertEqual(result['status'], 'ask')

    def test_named_literal_changes_only_its_assignment_or_asks(self):
        text = 'def read():\n    return "Cold"\nstate = "Cold"\n'
        goal = 'Update the state from Cold to Hot. Leave the function alone.'
        intent = '{"kind":"all","target":"Cold to Hot","scope":"state"}'
        answer = r'{"old":"\"Cold\"","new":"\"Hot\""}'
        writes = []
        _, result = self.run_order(goal, intent=intent, shown=text, answer=answer, approve=lambda *a: True,
                                   write=lambda a, b: writes.append(b) is None)
        self.assertEqual(result['status'], 'done')
        self.assertEqual(writes, [text.replace('state = "Cold"', 'state = "Hot"')])
        for ambiguous in (text + 'state = "Cold"\n', '"""\nstate = "Cold"\n"""\nprint("Cold")\n'):
            _, result = self.run_order(goal, intent=intent, shown=ambiguous, answer=answer)
            self.assertEqual(result['status'], 'ask')

    def test_a_second_clause_does_not_send_an_order_for_the_open_file_elsewhere(self):
        for goal in ('Set the width to 6 in this file, and nothing else.', 'Leave the rest alone and set the width to 6 here.',
                     'Change the width here to 6 because the old one is too narrow.'):
            reads, writes = [], []
            _, result = self.run_order(goal, shown='width = 4\nheight = 4\n', intent='{"kind":"one","target":"width to 6"}',
                                       answer='{"old":"width = 4","new":"width = 6"}', reads=reads, approve=lambda *a: True,
                                       write=lambda a, b: writes.append(b) is None)
            self.assertEqual((result['status'], writes), ('done', ['width = 6\nheight = 4\n']), goal)
        reads = []
        self.run_order('When the text is done, what does this function return in this file?', reads=reads)
        self.assertTrue(reads)

    def test_the_mark_that_ends_his_sentence_is_not_written(self):
        for goal, new, right in (('So um, the hint, could it just say Look around? Perfect.', 'hint = "Look around?"', 'hint = "Look around"'),
                                 ('Can the hint be "Look around?"', 'hint = "Look around?"', 'hint = "Look around?"'),
                                 ('The hint should say Are you sure?', 'hint = "Are you sure?"', 'hint = "Are you sure?"'),
                                 ('The hint should be Look around.', "hint = 'Look around.'", "hint = 'Look around'"),
                                 ('Make the hint Look around, I like that.', 'hint = "Look around,"', 'hint = "Look around"'),
                                 ('Change the hint so it says Look around, would you?', 'hint = "Look around, would you?"', 'hint = "Look around"'),
                                 ('It should say Here we go, I think that sounds right for the intro.', 'hint = "Here we go, I think that sounds right for the intro."', 'hint = "Here we go"'),
                                 ('The hint must be "Come in, would you?"', 'hint = "Come in, would you?"', 'hint = "Come in, would you?"'),
                                 ('The hint should say Hello, traveler.', 'hint = "Hello, traveler"', 'hint = "Hello, traveler"')):
            self.assertEqual(codeintent.spoken_end(goal, 'hint = "Find the keys"', new), right, goal)
        goal = 'Reword only the comment above c = TextCalendar() to say Legacy module interface.'
        for old, new, right in (('# Support for old module', '# Legacy module interface.', '# Legacy module interface'), ('# Support.', '# Legacy module interface.', '# Legacy module interface.')):
            self.assertEqual(codeintent.spoken_end(goal, old, new), right)
        self.assertEqual(codeintent.spoken_end('Could the hint say Really? Thanks.', 'hint = "Sure?"', 'hint = "Really?"'), 'hint = "Really?"')

    def test_the_setting_he_named_is_no_question_and_two_that_fit_are(self):
        text = 'header = "Initial"\nother = "Initial"\n'
        exactly = '{"old":"header = \\"Initial\\"","new":"header = \\"Online\\""}'
        for goal, last, status, changed in (('Can you change the header from Initial to Online here, not in other places?', exactly, 'done', [text.replace('header = "Initial"', 'header = "Online"')]),
                                            ('Can you change the header from Initial to Online here, not in other places?', '{"old":"other","new":"another"}', 'ask', []),
                                            ('Change Initial to Online here.', exactly, 'ask', [])):
            for first in ('{"lines":[1,2]}', '{"old":"\\"Initial\\"","new":"\\"Online\\""}'):
                if status != 'done' and first[2] == 'o' and 'header' in goal:
                    continue                    # that one is settled without a second question
                writes, replies = [], iter(('{"kind":"one","target":"Initial to Online"}', first, last))
                with patch.object(codepatch, 'ask', lambda *a, **kw: (next(replies), 1)):
                    _, result = self.run_order(goal, shown=text, approve=lambda *a: True, write=lambda a, b: writes.append(b) is None)
                self.assertEqual((result['status'], writes), (status, changed), (goal, first, result))

    def test_a_value_without_a_verb_is_never_done_by_going_to_the_place(self):
        go = '{"kind":"go","target":"the width"}'
        for goal, asked in (('Width 6 here, that is all.', 1), ('Take me to the width in this file.', 2)):
            reads = []
            _, result = self.run_order(goal, shown='width = 4\n', intent=go, answer='{}', reads=reads)
            self.assertEqual(len(reads), asked, goal)
            self.assertNotEqual(result['status'], 'done')

    def test_a_question_about_a_line_is_answered_and_not_gone_to(self):
        go = '{"kind":"go","target":"line 2"}'
        _, result = self.run_order('What does line 2 do?', intent=go, answer='{"answer":"It returns 42."}')
        self.assertEqual((result['status'], result['say']), ('answer', 'It returns 42.'))

    def test_a_question_with_an_if_is_still_about_the_open_file(self):
        reads = []
        _, result = self.run_order('What does amount return if the list is empty because nobody bought anything?', reads=reads,
                                   intent='{"kind":"answer","target":"amount for an empty list"}', answer='{"answer":"It returns 42."}')
        self.assertEqual((result['status'], result['say']), ('answer', 'It returns 42.'))

    def test_declining_a_proposal_never_types_or_claims_a_change(self):
        cards = []
        _, result = self.run_order('This file should round the amount to 40, please.',
                                   answer='{"old":"return 42","new":"return 40"}',
                                   approve=lambda *args: cards.append(args) or False)
        self.assertIn('+    return 40', cards[0][1])
        self.assertEqual(result['status'], 'declined')

    def test_finding_the_function_is_not_limited_to_the_window(self):
        shown = ''.join(f'# comment {n}\n' for n in range(500))
        disk = shown + 'def freight_cost(items):\n    return sum(x.weight for x in items)\n'
        reads = []
        _, result = self.run_order('How is freight cost figured in the open file?', shown=shown, disk=disk,
                                   reads=reads, intent='{"kind":"answer","target":"freight cost"}',
                                   answer='{"answer":"It sums item weights."}')
        self.assertEqual((result['status'], result['say']), ('answer', 'It sums item weights.'))
        self.assertNotIn('sum(x.weight', reads[0])
        self.assertIn('sum(x.weight', reads[1])

    def test_equal_numeric_settings_ask_with_both_real_lines(self):
        text = 'def up():\n    speed = 6\n\ndef down():\n    speed = 7\n'
        _, result = self.run_order('The speed should really be 9 in this file.', shown=text,
                                   intent='{"kind":"one","target":"use 9","field":"speed"}',
                                   answer='{"old":"speed = 6","new":"speed = 9"}')
        self.assertEqual(result['status'], 'ask')
        self.assertIn('line 2', result['say'])
        self.assertIn('line 5', result['say'])

    def test_unquoted_selection_is_grounded_in_the_complete_file(self):
        actual = []
        with patch.object(codewindow.Editor, 'mark', side_effect=lambda value: (actual.append(value) or 'done', 'Selected.')):
            _, result = self.run_order('Find and highlight return foo(x) + scale in the open file for me.',
                                       shown='def price(x):\n    return foo(x) + scale\n',
                                       intent='{"kind":"select","target":"return foo(x) + scale"}')
            self.assertEqual(result['status'], 'done')
            self.assertEqual(actual, ['return foo(x) + scale'])

    def test_a_prefaced_answer_is_read_only(self):
        intent = '{"kind":"answer","target":"return value"}'
        _, result = self.run_order('What does amount return in this file?', intent=intent,
                                   answer='The function has a constant return.\n\n{"answer":"It returns 42."}')
        self.assertEqual((result['status'], result['say']), ('answer', 'It returns 42.'))
        _, result = self.run_order('Change the return value in amount to 12.',
                                   answer='The request is unclear.\n{"old":"42","new":"12"}')
        self.assertNotEqual(result['status'], 'done')

    def test_an_answer_with_talk_around_it_is_asked_for_again_and_never_cut_out(self):
        for second, status, changed in (('{"old":"return 42","new":"return 12"}', 'done', ['return 12']), ('Sure: {"old":"return 42","new":"return 12"}', None, [])):
            replies = iter(('{"kind":"one","target":"return 12"}', 'Thinking.\n{"old":"return 42","new":"return 99"}', second))
            writes = []
            with patch.object(codepatch, 'ask', lambda *a, **kw: (next(replies), 1)):
                _, result = self.run_order('Change the return value in amount to 12.', approve=lambda *a: True,
                                           write=lambda a, b: writes.append(b.split('\n')[1].strip()) is None)
            self.assertEqual(writes, changed)
            self.assertEqual(result['status'] == 'done', status == 'done')

    def test_source_cannot_turn_a_question_into_an_edit_or_discard(self):
        for response in ('{"old":"42","new":"12"}', '{"discard":true}'):
            with self.subTest(response=response):
                _, result = self.run_order('How does amount work in this file?',
                                           intent='{"kind":"answer","target":"amount"}', answer=response)
                self.assertEqual(result['status'], 'fail')

    def test_wrong_editor_guess_reaches_planner(self):
        for goal in ('Add a comment to the issue that we ship Friday', 'Change the branch to main',
                     'Set the label of my timer to pizza', 'Change the text of the meeting invitation',
                     'Add a comment to the design review', 'Update the heading on the open web page',
                     'Change the label of my alarm to lunch', 'Add a check to my packing list',
                     'Edit the text of the reminder', 'Replace the issue title with Budget'):
            with self.subTest(goal=goal):
                planned, result = self.run_order(goal, intent='{}')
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
        self.assertEqual(len(reads), 2)
        self.assertIn('return days > 90', reads[1])     # far below what shows
        self.assertLess(len(reads[1]), 60000)
        # What shows is not that file: another folder has one of the same name. Then its text goes nowhere.
        reads.clear()
        self.run_order('Change the days in this function archive_entries to 45', disk=disk.replace('line_3 =', 'other_3 ='), shown=shown, reads=reads)
        self.assertNotIn('return days > 90', reads[1])

    def test_a_long_script_goes_out_in_numbered_parts_and_is_changed_exactly(self):
        text = ''.join(f'func spare_{n}(value):\n\treturn value + {n}\n\n' for n in range(1500)) + 'var fee = 2\n'
        prompts = []
        def ask(prompt, before):
            before()
            prompts.append(prompt)
            return dict(final='{"old":"var fee = 2","new":"var fee = 3","say":"Set the fee to 3."}')
        host = Box(brain=lambda *a, **kw: Box(ask=ask), forget=lambda *a, **kw: None)
        got = codepatch.plan(host, 'Set the fee variable to 3 in this script', 'res://bill.gd', text, lambda: None, line=1, selection='')
        self.assertEqual(text.replace(*got[:2]), text.replace('fee = 2', 'fee = 3'))
        self.assertIn('4501: var fee = 2', prompts[0])
        self.assertLess(len(prompts[0]), 60000)

    def test_a_script_order_that_was_not_understood_at_first_is_asked_for_by_place(self):
        text = 'var caption = "Waiting"\nfunc banner():\n\treturn "Waiting"\npri'
        for second, got in (('{"old":"var caption = \\"Waiting\\"","new":"var caption = \\"Opened\\""}', text.replace('Waiting', 'Opened', 1)), ('{"old":"\\"Waiting\\"","new":"\\"Opened\\""}', 'ask'), ('{}', None)):
            replies, prompts = iter(('{}', second)), []
            host = Box(brain=lambda *a, **kw: Box(ask=lambda q, before: prompts.append(q) or dict(final=next(replies))), forget=lambda *a, **kw: None)
            edit = codepatch.plan(host, 'Change just the caption variable in this script from Waiting to Opened.', 'res://a.gd', text, lambda: None, line=4, selection='')
            self.assertEqual('ask' if isinstance(edit, str) else edit and text.replace(*edit[:2]), got)
            self.assertIn('4: pri', prompts[1])

    def test_every_occurrence_in_a_script_is_one_reviewed_span(self):
        text = 'var a = "Waiting"\nvar b = 1\n# Waiting\n'
        reply = '{"old":"Waiting","new":"Paused","all":true,"say":"Replaced Waiting with Paused."}'
        host = Box(brain=lambda *a, **kw: Box(ask=lambda q, before: before() or dict(final=reply)), forget=lambda *a, **kw: None)
        got = codepatch.plan(host, 'Replace every occurrence of Waiting in this script with Paused, would you?', 'res://a.gd', text, lambda: None)
        self.assertEqual(text.count(got[0]), 1)
        self.assertEqual(text.replace(*got[:2]), text.replace('Waiting', 'Paused'))
        self.assertIsNone(codepatch.plan(host, 'Change Waiting to Paused in this script.', 'res://a.gd', text, lambda: None))
        for goal in ('Could you change just the upload limit variable in this script to 61? Nothing else, please.', 'Replace every occurrence of Waiting in this script with Paused, would you?',
                     'Hey, could you change only the refresh interval variable in this script to 64?', 'Okay so rename this function to shorten.'):
            self.assertTrue(codepatch.script(goal), goal)
        self.assertFalse(codepatch.script('Could you change this script? What would it do?'))

    def test_script_card_shows_the_actual_hunk_and_stale_text_is_not_overwritten(self):
        doc = dict(file='bill.gd', document=1, text='var fee = 2\n', line=1, selection='')
        cards = []
        def approve(title, detail):
            cards.append(detail)
            doc['text'] += '# new work\n'
            return True
        def read(act, **kwargs):
            self.assertEqual(act, 'buffer')
            return doc.copy()
        host = Box(goal='Set fee to 3', approve=approve)
        with patch.object(codepatch, 'plan', return_value=('2', '3', 'Changed the fee.')):
            with self.assertRaises(pc.Trouble):
                codepatch.edit_script(host, lambda: None, read)
        self.assertIn('@@', cards[0])
        self.assertIn('-var fee = 2', cards[0])
        self.assertIn('+var fee = 3', cards[0])

    def test_question_cannot_become_an_edit_even_if_the_classifier_says_edit(self):
        _, result = self.run_order('What does this function return?', answer='{"old":"42","new":"99"}')
        self.assertNotEqual(result['status'], 'done')

    def test_no_automatic_source_typing_in_a_script(self):
        window = Box(app='Godot.exe', title='Main.gd - Garden - Godot Engine')
        actor = pilot.TerpPilot(Box(), None, self.fail)
        actor.check = lambda: None
        actor.person_working = lambda w: None
        with self.assertRaisesRegex(pilot.Stop, 'reviewed'):
            actor.act(dict(do='type', text='print(1)'), window)

    def test_model_cannot_decide_to_discard_for_an_unrelated_change(self):
        changes = []
        editor = Box(path='order.py', window=Box(app='notepad++.exe'), guard=lambda: None,
                     change=lambda **kw: changes.append(kw) or ('done', 'discarded', 0))
        host = Box(private=lambda: None, forget=lambda *a, **kw: None, approve=self.fail,
                   brain=lambda *a, **kw: Box(ask=lambda *a, **kw: dict(final='{"kind":"discard"}')))
        editor.me = Box(host=host, goal='Update the copyright comment.')
        codeintent.resolve(editor, None)
        self.assertEqual(changes, [])
        for goal, asked in (('Drop everything I typed in this file since I last saved.', True), ('Lose what I haven’t saved in this file.', True),
                            ('Drop the last line in this file.', False), ('Don’t drop my unsaved work in this file.', False)):
            changes.clear()
            editor.me.goal = goal
            codeintent.resolve(editor, None)
            self.assertEqual(bool(changes), asked, goal)

    def test_planner_cannot_use_the_change_step_to_discard_unsaved_text(self):
        editor = object.__new__(codewindow.Editor)
        editor.path = 'order.py'
        editor.window = Box(app='notepad++.exe', title='*order.py - Notepad++', rows={})
        host = Box(private=lambda: None, forget=lambda *a, **kw: None, approve=self.fail,
                   brain=lambda *a, **kw: Box(ask=lambda *a, **kw: dict(final='{"kind":"discard"}')))
        editor.me = Box(host=host, goal='Please update this function.')
        editor.guard, editor.read_buffer = lambda: None, self.fail
        self.assertNotEqual((editor.change() or ('fail',))[0], 'done')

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
