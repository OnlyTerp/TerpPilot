"""A tentative request about code must not swallow an unrelated order. No window or network."""
import json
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
import small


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
        writes = []
        editor.path, editor.window = 'settings.py', Box()
        editor.me = Box(check=lambda: None, risk=lambda *a: False, more_to_come=lambda *a: False, host=Box(approve=lambda *a: True))
        editor.guard = lambda: None
        editor.read_buffer = lambda: text
        editor.write_buffer = lambda before, after: writes.append((before, after)) is None
        changes = (('delay', '30'), ('retries', '1'))
        for text in ('delay = 3\n', 'delay = 3\nretries = 4\nretries = 2\n'):
            self.assertEqual(editor.edit_pair(changes)[0], 'ask')
            self.assertFalse(writes)
        text = 'retries = 10\n# delay = 42\ndelay = 4\n'
        self.assertEqual(editor.edit_pair(changes)[0], 'done')
        self.assertEqual(writes, [(text, 'retries = 1\n# delay = 42\ndelay = 30\n')])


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

    def native(self, text='a = 1\nb = 2\nc = 3\n', at=0):
        """Notepad++ as far as its messages go. his: what he types, at which message."""
        doc = Box(text=text, at=at, end=at, past=[], group=None, his={}, count=0, typed=0, board='', disk=text, spoils=None)

        def put(start, end, new):
            if doc.group is None or not doc.group:
                doc.past.append(doc.text)
                doc.group = doc.group is not None
            doc.text = doc.text[:start] + new + doc.text[end:]

        def send(hwnd, message, w=0, l=0, **k):
            doc.count += 1
            if letter := doc.his.pop(doc.count, ''):
                put(*sorted((doc.at, doc.end)), letter)
                doc.at = doc.end = min(doc.at, doc.end) + len(letter)
                doc.typed += 1
            if message in (2006, 2143, 2145, 2140):
                return dict(((2006, len(doc.text)), (2143, min(doc.at, doc.end)), (2145, max(doc.at, doc.end)), (2140, 0)))[message]
            if message == 2025:
                doc.at = doc.end = w
            elif message == 2078:
                doc.group = False
            elif message == 2079:
                doc.group = None
            elif message == 2179:
                put(*sorted((doc.at, doc.end)), doc.board if doc.spoils is None else doc.board.replace(*doc.spoils))
                doc.at = doc.end = min(doc.at, doc.end) + len(doc.board)
            elif message == 2645:
                put(w, w + l, '')
            elif message == 2176 and doc.past:
                doc.text = doc.past.pop()
            elif message == 2419:
                doc.copied = doc.text[w:l]
        ed = object.__new__(codecontrol.Scintilla)
        ed.me = Box(host=Box(approve=self.fail), risk=lambda *a: False, more_to_come=lambda *a: False, check=lambda: None,
                    activity=Box(mark=lambda h: (doc.typed, 0)), report='')
        ed.window, ed.path, ed.hwnd, ed.at, ed.base = Box(), 'a.py', 1, 1, text
        ed.guard, ed.go = lambda: None, lambda line: None
        clip = Box(owed=0, ours=lambda: True, text=lambda: doc.board, put=lambda x: setattr(doc, 'board', x), copied=lambda go: go() or doc.copied)
        self.enterContext(patch('knobs.send', send))
        self.enterContext(patch.object(codewindow.borrow, 'Clip', lambda w: nullcontext(clip)))
        self.enterContext(patch.object(openfile, 'on_disk', lambda p: doc.disk))
        self.enterContext(patch.object(codecontrol, 'time', Box(monotonic=iter(range(9 ** 9)).__next__, sleep=lambda s: None)))
        return ed, doc

    def test_what_he_types_at_any_moment_in_notepad_is_never_written_over(self):
        old, new = 'a = 1\nb = 2\nc = 3\n', 'a = 1\nb = 25\nc = 3\n'
        ends = {}
        for start in range(1, 40):
            for at in (0, 7, len(old)):
                ed, doc = self.native(at=at)
                doc.his = {start: 'Z'}
                try:
                    done = ed.write_buffer(old, new)
                    said = ed.more
                except (small.Which, pc.Trouble) as e:
                    done, said = None, str(e)
                with self.subTest(start=start, at=at, said=said):
                    self.assertIn(doc.text.replace('Z', ''), (old, new))
                    self.assertEqual(bool(done), 'b = 25' in doc.text.replace('Z', ''))
                    if doc.typed and 'Z' not in doc.text:
                        self.assertIn('type that again', said)
                ends[done] = ends.get(done, 0) + 1
        self.assertGreater(ends[True], 5)
        self.assertGreater(ends[None], 5)

    def test_an_agent_that_writes_the_same_file_is_not_written_over_in_notepad(self):
        old, new = 'a = 1\nb = 2\nc = 3\n', 'a = 1\nb = 25\nc = 3\n'
        ed, doc = self.native()
        doc.disk = old + 'd = 4\n'
        with patch.object(codecontrol.Native, 'afresh', lambda s: False), self.assertRaisesRegex(small.Which, 'Another program changed a.py'):
            ed.write_buffer(old, new)
        self.assertEqual(doc.text, old)
        ed, doc = self.native()                 # it shows the new version by now
        doc.text = doc.disk = old + 'd = 4\n'
        self.assertTrue(ed.write_buffer(old, new))
        self.assertEqual((doc.text, ed.changed), (new + 'd = 4\n', (old + 'd = 4\n', new + 'd = 4\n')))
        ed, doc = self.native()                 # and it changed the very line
        doc.text = doc.disk = old.replace('b = 2', 'b = 7')
        with self.assertRaisesRegex(small.Which, 'Another program changed a.py'):
            ed.write_buffer(old, new)
        self.assertEqual(doc.text, doc.disk)

    def test_an_inexact_paste_is_taken_back_and_his_last_look_stops_a_discard(self):
        old, new = 'a = 1\nb = 2\nc = 3\n', 'a = 1\nb = 25\nc = 3\n'
        ed, doc = self.native()
        doc.spoils = ('5', '6')
        with self.assertRaisesRegex(pc.Trouble, 'restored'):
            ed.write_buffer(old, new)
        self.assertEqual(doc.text, old)
        ed, doc = self.native()

        def current():
            raise pc.Trouble('The saved version changed.')
        with self.assertRaisesRegex(pc.Trouble, 'saved version changed'):
            ed.write_buffer(old, new, restore=current)
        self.assertEqual((doc.text, doc.past), (old, []))

    def test_the_same_change_in_a_text_that_moved_on(self):
        rows = [f'row {n}\n' for n in range(20)]
        old = ''.join(rows)
        new = old.replace('row 9\n', 'row nine\n')
        self.assertEqual(codewindow.carried(old, new, 'top\n' + old + 'end'), 'top\n' + new + 'end')
        for now in (old.replace('row 9\n', 'row 99\n'), old.replace('row 11\n', 'row 1l\n'), old + old, ''):
            self.assertIsNone(codewindow.carried(old, new, now), now)
        for a, b in ((old, old + 'more\n'), (old, 'more\n' + old), (old, old.replace('row 9\n', '')), ('x', 'y'), ('a\nb', 'a\nb\nc')):
            line, was, now = codewindow.apart(a, b)
            start = len(''.join(codewindow.rows_of(a)[:line - 1]))
            self.assertTrue(was)
            self.assertEqual(a[:start] + now + a[start + len(was):], b)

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
    def run_order(self, goal, *, focused=True, disk=None, shown=None, line=1, answer='{}', intent='{"kind":"one","target":"change"}', reads=None, approve=None, write=None, then=None):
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
            if then:
                result = result, me.run(then, window, 1, Box(describe=lambda w: '', current=lambda: window), [])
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

    def test_his_answer_to_the_question_makes_the_change(self):
        """He is asked once, and what he says then is enough."""
        text = 'hint = "Old words"\nname = "Old words"\n'
        for goal, new, said, right in (('The hint here should say Come in please', 'Come in please', 'without the please', 'Come in'), ('The hint here should say Come in please', 'Come in', 'Come in please', 'Come in please')):
            writes = []
            editor = Box(path='price.py', window=Box(app='notepad++.exe', title='price.py - Notepad++'), guard=lambda: None,
                         apply=lambda before, after: (writes.append((before, after)), ('done', 'Changed.'))[1])
            editor.me = me = Box(goal=goal, past=Box(job=4), host=Box(private=lambda: None))
            file = Box(text=text, whole=True, language='py', line=1, selection='')
            replies = iter((json.dumps(dict(kind='one', target=goal)), json.dumps(dict(old='hint = "Old words"', new=f'hint = "{new}"'))))
            with patch.object(codepatch, 'ask', lambda *a, **k: (next(replies), 1)), patch.object(openfile, 'snapshot', lambda e: file), patch.object(codewindow, 'opened', lambda *a: editor):
                status, say, _ = codeintent.resolve(editor, None)
                self.assertEqual((status, writes), ('ask', []), say)
                me.past.job = 5
                asked = me.code_question
                self.assertEqual(codeintent.reply(me, editor.window, said)[0], 'done')
                self.assertEqual(writes, [(text, text.replace('Old words', right, 1))])
                self.assertIsNone(codeintent.reply(me, editor.window, said))         # one answer, one change
                me.code_question, file.text = asked, text + 'x = 1\n'
                self.assertEqual(codeintent.reply(me, editor.window, said)[0], 'fail')
                me.code_question, me.past.job = asked, 7
                self.assertIsNone(codeintent.reply(me, editor.window, said))         # he went on to something else
            self.assertEqual(len(writes), 1)

    def test_the_whole_way_of_a_question_and_its_answer(self):
        text = 'hint = "Old words"\nname = "Old words"\n'
        for then, right in (('without', 'Come in'), ('Come in please.', 'Come in please'), ('The second one', 'Come in please')):
            writes = []
            _, (asked, done) = self.run_order('The hint here should say Come in please', shown=text, intent='{"kind":"one","target":"the hint"}', answer='{"old":"hint = \\"Old words\\"","new":"hint = \\"Come in\\""}',
                                              approve=lambda *a: True, write=lambda a, b: writes.append(b) is None, then=then)
            self.assertEqual((asked['status'], asked['say']), ('ask', 'Should it say “Come in”, or “Come in please”?'))
            self.assertEqual((done['status'], writes), ('done', [text.replace('Old words', right, 1)]), then)

    def test_a_request_that_shares_words_with_the_file_gets_a_second_look(self):
        text = 'EVERY_MINUTES = 20\nKEEP_DAYS = 7\n'
        reads = []
        with patch.object(codepatch, 'ask', lambda host, prompt, goal, file, body, guard, **k: (reads.append(body), ('{}', 1))[1]):
            for goal, looks in (('Make sure a copy is made every 45 minutes.', [None, '1: EVERY_MINUTES = 20']), ('What is the weather in Rome?', [None])):
                reads.clear()
                self.run_order(goal, shown=text)
                self.assertEqual(reads, looks)

    def test_the_end_of_a_marked_line_with_a_tab_or_an_emoji(self):
        """The status bar counts columns as they are drawn."""
        for text, literal, shown, right in (('a = 1\n\tb = 2\n', 'b = 2', 'Ln 2, Col 10 (5 selected)', True), ('a = 1\n\tb = 2\n', 'b = 2', 'Ln 1, Col 10 (5 selected)', False),
                                            ('a = 1\n\tb = 2\n', 'b = 2', 'Ln 2, Col 10', False), ('x = "\U0001f600 ok"\n', 'ok', 'Ln 1, Col 11 (2 selected)', True)):
            keys, editor = [], object.__new__(codewindow.Editor)
            editor.loose, editor.inputs, editor.guard, editor.me = False, lambda: 0, lambda: None, Box(check=lambda: None)
            editor.key, editor.selection, editor.at = lambda key, stay=None: keys.append(key), lambda: literal, lambda *names: None
            editor.window = Box(read=lambda: Box(body=[dict(role='Button', label=shown)]))
            start = text.index(literal)
            with self.subTest(text=text, shown=shown):
                if right:
                    editor.select(text, start, start + len(literal))
                else:
                    with self.assertRaisesRegex(codewindow.pc.Trouble, 'could not verify the selection'):
                        editor.select(text, start, start + len(literal))

    def test_a_text_that_does_not_stand_there_is_no_question(self):
        self.assertIsNone(codeintent.question('a = 1\n', 'b = 2'))

    def test_of_two_places_alike_the_other_one_is_never_changed(self):
        block = '  a\n  b\n  c\n  speed = 5\n  d\n  e\n  f\n'
        before = 'A {\n' + block + '}\nB {\n' + block + '}\n'
        at = before.rindex('speed = 5')
        after = before[:at] + 'speed = 9' + before[at + 9:]
        for now in ('// new\n' + before, before[:at] + 'speed = 7' + before[at + 9:], before[:before.index('B {')], before[:at] + before[at:].replace('  d\n', '  dd\n')):
            self.assertIsNone(codewindow.carried(before, after, now))
        self.assertEqual(codewindow.carried(block, block.replace('= 5', '= 9'), '// new\n' + block), '// new\n' + block.replace('= 5', '= 9'))

    def test_have_the_hint_say_is_an_order(self):
        for goal, question in (('Have the hint say Hold the line, because it reads better.', False), ('Have the changes been saved?', True), ('Have you changed the hint?', True), ('What does the hint say?', True)):
            self.assertEqual(bool(codeintent.asks(goal)), question, goal)

    def test_words_against_throwing_changes_away(self):
        for goal, keeps in (("Undo what is not saved here, I don't want any of it.", False), ("Don't reload this file.", True), ('Never drop my unsaved work.', True), ('Throw away what is not saved and reload.', False),
                            ("I don't want to lose my edits, go back to the top.", True), ('Discard my edits unless they are saved.', True)):
            self.assertEqual(bool(codeintent.KEEPS.search(goal)), keeps, goal)

    def test_the_words_to_mark_are_found_without_a_model(self):
        text = '// the bars on the start page\nlet bars = 4;\n// bars\n'
        for goal, want in (('Could you select exactly the text the bars on the start page in this file.', 'the bars on the start page'), ('Highlight the words let bars, please', 'let bars'), ('Select the text in the header', None),
                           ('Select the word bars', None), ('What does select the text let bars do?', None)):
            self.assertEqual(codeintent.marked_words(goal, text), want, goal)

    def test_a_new_name_goes_to_whole_names_and_in_one_function_only(self):
        text = 'def load(rows):\n    total = rows\n    return total + subtotal\n\n\ndef other(total):\n    return total\n'
        self.assertEqual(codepatch.swapped(text, 'total', 'amount').count('subtotal'), 1)
        old, new = codepatch.inside('Could you rename total to amount in load?', text, 7)
        self.assertEqual(text.replace(old, new), text.replace('    total', '    amount').replace('return total + ', 'return amount + '))
        self.assertEqual(codepatch.inside('Rename total to amount in this function', text, 4), codepatch.BOUNDS if codepatch.head_of(text, True, 4) is None else (old, new))
        self.assertIsNone(codepatch.inside('Rename total to amount', text, 2))
        self.assertIsNone(codepatch.renamed('def load(', 'def fetch(', 'Rename total to amount', text))
        self.assertEqual(text.replace(*codepatch.renamed('total = rows', 'amount = rows', 'Rename total to amount', text)), text.replace(old, new))

    def test_a_new_name_is_all_that_a_rename_brings(self):
        text = 'import math\n\nFEE = 6\n\n\ndef total(items):\n    amount = sum(items)\n    return amount + FEE\n\n\ndef subtotal(items):\n    amount = 0\n    return amount\n'
        whole = text.replace('amount = sum(items)\n    return amount + FEE', 'summe = sum(items)\n    return summe + FEE')
        part, half = ('amount = sum(items)', 'summe = sum(items)'), ('return amount + FEE', 'summe = amount\n    return summe + FEE')
        for said in ('In the function total call amount summe instead', 'Could you call amount summe in this function?', 'Change the name of amount in this function to summe', 'Call it summe instead in this function',
                     'Within total rename amount to summe', 'Please, in total, rename amount to summe'):
            self.assertEqual(text.replace(*codepatch.renamed(*part, said, text, 7)), whole, said)
            if ' it ' not in said:
                self.assertEqual(text.replace(*codepatch.inside(said, text, 7)), whole, said)
        for said in ('In the function total call amount summe instead', 'Call it summe instead', 'Rename amount to summe', 'Change the name of amount to summe'):
            for wrong in (half, ('amount = sum(items)', 'total = sum(items)')):
                self.assertIsNone(codepatch.renamed(*wrong, said, text, 7), said)
        self.assertIsNone(codepatch.renamed(*part, 'Rename the sum to summe', text, 7))
        self.assertEqual(codepatch.renamed('def total(', 'def whole_sum(', 'Rename total to whole sum', text)[1][:14], 'def whole_sum(')
        for said in ('Call total again', 'Add a rename button', 'Call save after the push', 'Make total call subtotal', 'Replace all FEE with COST', 'Set the fee to 8'):
            self.assertEqual(codepatch.renamed(*half, said, text, 7), half, said)

    def test_a_new_name_without_a_place_goes_where_the_name_belongs(self):
        text = 'FEE = 6\n\n\ndef total(items):\n    # FEE is added\n    amount = sum(items)\n    return amount + FEE\n\n\ndef subtotal(items):\n    amount = total(items)\n    print("amount")\n    return amount\n'
        for said, edit, want in (('Rename amount to summe', ('amount = sum(items)', 'summe = sum(items)'), text.replace('amount = sum(items)\n    return amount', 'summe = sum(items)\n    return summe')),
                                 ('Rename amount to summe', ('amount = total(items)', 'summe = total(items)'), text.replace('amount = total', 'summe = total').replace('return amount\n', 'return summe\n')),
                                 ('Rename FEE to COST', ('FEE = 6', 'COST = 6'), text.replace('FEE = 6', 'COST = 6').replace('+ FEE', '+ COST')),
                                 ('Rename total to whole', ('def total(items)', 'def whole(items)'), text.replace('def total(', 'def whole(').replace('= total(', '= whole('))):
            old, new = codepatch.renamed(*edit, said, text, 1)
            self.assertEqual(text.count(old), 1)
            self.assertEqual(text.replace(old, new), want, said)
        self.assertIsNone(codepatch.renamed('size: 1', 'width: 1', 'Rename size to width', 'one:\n  size: 1\ntwo:\n  size: 2\n', 1))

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
