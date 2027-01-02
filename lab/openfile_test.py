"""Which file is open in VS Code, and what of it is read: the saved copy only where it surely is that file. No window and no network."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import openfile
import page
import pc
import reader

LONG = ''.join(f'row_{n} = {n}\n' for n in range(1, 2001))
part = lambda text, first, last: '\n'.join(text.split('\n')[first - 1:last])


def known(shown, disk, dirty=False, line=1, name='orders.py'):
    file = openfile.File(name, r'C:\shop' + '\\' + name, shown, dict(role='Edit', label=name, focused=True, value=shown[:4000]))
    file.line = line
    return openfile.fill(file, disk, dirty)


class Known(unittest.TestCase):
    def test_the_saved_copy_is_read_where_it_is_that_file(self):
        file = known(part(LONG, 501, 1000), LONG, line=700)
        self.assertEqual((file.text, file.saved, file.whole, file.missing()), (LONG, True, True, ''))
        self.assertIn('1999: row_1999 = 1999', file.numbered())
        self.assertIn('2000 lines, saved. The cursor is in line 700', file.state())

    def test_a_file_of_the_same_name_is_not_that_file(self):
        file = known('TIMEOUT = 14\n', 'TIMEOUT = 90\n')
        self.assertEqual((file.text, file.saved), ('TIMEOUT = 14\n', None))
        self.assertNotIn('saved', file.state())

    def test_unsaved_changes_are_live_or_said(self):
        file = known('fee = 23\n', 'fee = 18\n', dirty=True)
        self.assertEqual((file.text, file.whole, file.missing()), ('fee = 23\n', True, ''))
        shown = part(LONG, 1, 500).replace('row_3 = 3', 'row_3 = 7')
        file = known(shown, LONG, dirty=True)
        self.assertFalse(file.whole)
        self.assertIn('unsaved changes', file.missing())
        file = known(shown, None, dirty=True)           # never saved, or not to be read
        self.assertEqual(file.text, shown)
        self.assertIn('only read the part', file.missing())
        # Unsaved, on the last page of it, where few lines show: that is not all of the file.
        self.assertFalse(known(part(LONG, 1501, 1700), LONG, dirty=True, line=1600).whole)

    def test_what_git_says_behind_the_path_is_no_part_of_it(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / 'orders.py'
            file.write_text('x = 1\n')
            self.assertEqual(openfile.there(f'{file} \u2022 Modified'), str(file))
            self.assertEqual(openfile.there(str(file)), str(file))
        for label in ('orders.py', r'\\server\shop\orders.py \u2022 Modified', '//server/shop/orders.py', '', None):
            self.assertEqual(openfile.there(label), '')

    def test_split_private_editor_never_enters_window_text_or_the_reader(self):
        private = dict(role='Edit', label='credentials.json', value='plum-Kettle', el=None)
        public = dict(role='Edit', label='cart.py', value='total = 1', focused=True)
        w = Box(app='code.exe', title='cart.py - Project - Visual Studio Code',
                url=openfile.INSIDE, monaco=lambda row: True, body=[public, private])
        with patch.object(page, 'written', return_value='plum-Kettle'):
            rows = openfile.without(w, w.body)
            self.assertNotIn('plum-Kettle', str(rows))
            got = reader.Read(text='total = 1\nplum-Kettle')
            with patch.object(openfile, 'of', return_value=known('total = 1', 'total = 1')):
                with self.assertRaises(pc.Trouble):
                    reader.Reader.code(got, w)

    def test_private_native_file_does_not_go_in_a_picture(self):
        for title in ('*C:\\work\\.env - Notepad++', 'credentials.json* - Microsoft Visual Studio'):
            self.assertTrue(openfile.shows_private(title))

    def test_private_files(self):
        for name in ('.env', '.env.local', 'id_rsa', 'server.pem', 'credentials.json', '.npmrc', 'api_key.py', r'C:\.ssh\config'):
            self.assertTrue(openfile.private(name), name)
            window = Box(app='Code.exe', url=openfile.INSIDE + 'x', monaco=lambda r: True)
            self.assertTrue(openfile.hides(window, dict(role='Edit', label=name + ', Editor Group 1')))
        for name in ('.env.example', 'environment.py', 'keys.py', ''):
            self.assertFalse(openfile.private(name), name)
        for title, shut in (('.env - shop - Visual Studio Code', True), ('\u25cf id_rsa - Visual Studio Code', True), ('.env - shop - Cursor', True), ('.env - shop - Visual Studio Code - Modified', True),
                            ('notes - copy.env - myproj - Visual Studio Code', True), ('app - .env - Visual Studio Code', True), ('prices.py - .env - Visual Studio Code', True), ('x - id_rsa - Visual Studio Code', True),
                            ('x - server.pem - myproj - Visual Studio Code', True), ('*C:\\work\\.env - Notepad++', True), ('credentials.json* - Microsoft Visual Studio', True),
                            ('prices.py - secrets - Visual Studio Code', False), ('x - passwords - Visual Studio Code', False), ('x - credentials - Visual Studio Code', False), ('x - .env.example - Visual Studio Code', False),
                            ('x - prod.env - Visual Studio Code', True), ('app - .envrc - Visual Studio Code', True), ('.env.local - shop - Visual Studio Code', True),
                            ('settings.environment.ts - shop - Visual Studio Code', False), ('orders.py - shop - Visual Studio Code', False), ('cart.py - Project - Visual Studio Code', False), ('.env - Google Chrome', False), ('', False)):
            self.assertEqual(openfile.shows_private(title), shut, title)
        row, words = dict(role='Edit', label='.env', el=None), dict(role='Text', label='MODE=on\nDB_PASSWORD=plum-Kettle')
        near = dict(role='Text', label='Terminal: it broke')
        with patch.object(page, 'written', lambda el, most=0: 'MODE=on\nDB_PASSWORD=plum-Kettle\n'):
            self.assertEqual(openfile.without(Box(app='Code.exe', url=openfile.INSIDE + 'x', monaco=lambda r: True), [row, words, near]), [row, near])
        self.assertFalse(openfile.hides(Box(app='chrome.exe', url='https://x.example'), dict(role='Edit', label='.env')))


class Silent(unittest.TestCase):
    """VS Code as it is installed: no code for other programs, and the box says that it is not accessible."""
    def tree(self, path, title, *between, dirty=False, group=True):
        def node(name, kind, up=None):
            return Box(CurrentName=name, CurrentClassName=kind, CurrentIsPassword=False, up=up)
        el = None
        for kind in ('workbench', 'part editor', *(('editor-group-container active',) if group else ()), 'split-view-view visible', 'editor-instance', *(between or ('monaco-editor no-user-select',)), 'overflow-guard', 'native-edit-context'):
            el = node('The editor is not accessible at this time. To enable screen reader optimized mode, use Shift+Alt+F1', kind, el)
        tab = node('', 'tab tab-actions-right active selected' + (' dirty' if dirty else ''))
        tab.FindFirst = lambda *a: Box(CurrentName=str(path))
        root = Box(FindAll=lambda *a: Box(Length=1, GetElement=lambda i: tab), FindFirst=lambda *a: el)
        client = Box(CreatePropertyCondition=lambda *a: a, RawViewWalker=Box(GetParentElement=lambda e: e.up), ElementFromHandle=lambda h: root,
                     CompareElements=lambda a, b: a is b)
        pattern = Box(DocumentRange=Box(GetText=lambda n: el.CurrentName))
        el.GetCurrentPattern = lambda n: Box(QueryInterface=lambda t: pattern)
        row = dict(role='Edit', label=el.CurrentName, focused=True, el=el, value='')
        return Box(app='Code.exe', title=title, url=openfile.INSIDE, at=dict(window_id=1), body=[row, dict(role='Button', label='Ln 3, Col 1')],
                   monaco=lambda r: True, cursor=lambda: row, marked=lambda r: ('',)), client

    def test_the_place_of_the_box_and_the_title_name_the_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'orders.py'
            path.write_text('fee = 23\n')
            for title, between, known_ in (('orders.py - shop - Visual Studio Code', (), True), ('orders.py (Working Tree) - shop - Visual Studio Code', (), False),
                                           ('bills.py - shop - Visual Studio Code', (), False), ('orders.py - shop - Visual Studio Code', ('monaco-editor', 'zone-widget', 'monaco-editor'), False),
                                           ('orders.py - shop - Visual Studio Code', ('monaco-diff-editor', 'monaco-editor'), False)):
                w, client = self.tree(path, title, *between)
                with patch.object(page, 'client', lambda: client), self.subTest(title=title, between=between):
                    file = openfile.of(w)
                    self.assertEqual(file and (file.path, file.silent), (str(path), True) if known_ else None)
                    if known_:
                        self.assertEqual((file.text, file.whole, file.line), ('fee = 23\n', True, 3))

    def test_its_box_is_too_small_for_the_list_and_is_found_by_the_keyboard(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'orders.py'
            path.write_text('fee = 23\n')
            w, client = self.tree(path, 'orders.py - shop - Visual Studio Code', group=False)     # as 1.151 tells it
            chat = dict(w.body[0], focused=False, el=Box(CurrentClassName='native-edit-context', CurrentIsPassword=False, up=None, GetCurrentPattern=w.body[0]['el'].GetCurrentPattern))
            w.body, w.cursor = [chat, *w.body[1:]], lambda: None        # the only one that is listed is that of the chat
            with patch.object(page, 'client', lambda: client):
                self.assertEqual((openfile.of(w).path, openfile.of(w).text), (str(path), 'fee = 23\n'))
                self.assertTrue(openfile.script_input(w, dict(do='type', text='fee = 1')))
                self.assertTrue(openfile.script_input(w, dict(do='set', id=1, value='fee = 1')))
                w.body.append(dict(role='Button', label='Run', focused=True))
                self.assertIsNone(openfile.of(w))

    def test_a_page_never_writes_into_a_code_file_by_itself(self):
        w, keys = object.__new__(type('Editor', (page.Page,), dict(fox=False))), []
        w.app, w.url, w.options, w.body, w.rows, w.at = 'Code.exe', openfile.INSIDE, {}, [], {}, dict(window_id=1)
        w.monaco, w.lines, w.apart, w.chord = lambda r: True, lambda r: True, lambda: False, lambda *a, **k: keys.append(a)
        with patch.object(page.knobs, 'page_put', lambda *a: False), self.assertRaises(page.Stop) as stopped:
            page.Page.set.__wrapped__.__wrapped__(w, dict(id=1, role='Edit', label='orders.py', web=True, value='fee = 23'), 'fee = 1')
        self.assertEqual(str(stopped.exception), openfile.EDIT)
        self.assertEqual(keys, [])

    def test_in_a_split_window_the_tab_above_the_editor_is_its_own(self):
        rect = lambda *r: Box(CurrentBoundingRectangle=Box(**dict(zip(('left', 'top', 'right', 'bottom'), r))))
        left, right, below = rect(0, 30, 120, 60), rect(500, 30, 620, 60), rect(500, 400, 620, 430)
        self.assertEqual(openfile.over(rect(0, 60, 499, 800), [left, right, below]), [left])
        self.assertEqual(openfile.over(rect(500, 60, 999, 399), [left, right, below]), [right])
        self.assertEqual(openfile.over(rect(500, 430, 999, 800), [left, right, below]), [below])
        self.assertEqual(openfile.over(rect(1000, 60, 1400, 800), [left, right, below]), [])

    def test_what_is_not_saved_is_copied_and_never_taken_from_the_disk(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'orders.py'
            path.write_text('fee = 23\n')
            w, client = self.tree(path, '\u25cf orders.py - shop - Visual Studio Code', dirty=True)
            shown = []
            editor = Box(window=w, path=str(path), dirty=True, guard=lambda: None, read_buffer=lambda: 'fee = 99\n', marked=lambda: 'fee', show=shown.append)
            with patch.object(page, 'client', lambda: client):
                self.assertFalse(openfile.of(w).whole)
                file = openfile.snapshot(editor)
            self.assertEqual((file.text, file.saved, file.whole, file.selection, shown), ('fee = 99\n', False, True, 'fee', [3]))

    def test_the_writer_holds_on_to_that_box(self):
        import codewindow
        path = Path.cwd() / 'shop' / 'orders.py'
        w, client = self.tree(path, 'orders.py - shop - Visual Studio Code')
        ed = object.__new__(codewindow.Editor)
        ed.window, ed.uia, ed.root, ed.focus, ed.path = w, client, client.ElementFromHandle(1), None, str(path)
        w.body[0]['el'].CurrentControlType = 50004
        self.assertIs(ed.focused(), w.body[0]['el'])
        ed.silent, w.title = None, 'chat.py - shop - Visual Studio Code'
        self.assertIsNone(ed.focused())


class Asked(unittest.TestCase):
    """The question goes to a model with all of the file, and with the place he is in."""
    def ask(self, file, window_text='Explorer\nOutline', focused=True):
        got = reader.Read('orders.py - shop', window_text + '\n' + reader.tidy(file.shown))
        with patch.object(page, 'written', lambda el, most=0: file.row['value']), patch.object(openfile, 'of', return_value=file):
            file.row.update(el=None, focused=focused)
            reader.Reader.code(got, None)
        return got

    def test_all_of_it_with_line_numbers(self):
        got = self.ask(known(part(LONG, 1, 500), LONG, line=1))
        self.assertIn('1777: row_1777 = 1777', got.text)
        self.assertIn('Outline', got.text)
        self.assertEqual((got.note, got.thin), ('', False))

    def test_a_part_of_unsaved_text_is_told(self):
        got = self.ask(known(part(LONG, 1, 500).replace('row_3 = 3', 'row_3 = 7'), LONG, dirty=True))
        self.assertIn('row_3 = 7', got.text)
        self.assertIn('1777: row_1777 = 1777', got.text)
        self.assertIn('unsaved', got.note)

    def test_an_order_is_not_answered_with_the_place(self):
        """"Go to the function that ..." was answered with its line number, and the cursor stayed where it was."""
        got = self.ask(known(part(LONG, 1, 500), LONG))
        part_ = object.__new__(reader.Reader)
        part_.host = Box(said='Go to row 1777', talk=lambda: [], brain=lambda kind: Box(real=None))
        part_.known, part_.room, part_.pictures = (None, ''), lambda: 128000, lambda *a: False
        told, asked = [], []
        part_.tell = lambda text, spoken='': told.append(text)
        for reply, fine in (('This is an order', False), ('It is on line 1777.', True)):
            part_.write = lambda text, *a, **kw: (asked.append(text), (reply, False, ''))[1]
            if fine:
                part_.respond(got, 'which row is it', '', '', Box(), 0)
                self.assertEqual(told, ['It is on line 1777.'])
            else:
                with self.assertRaisesRegex(pc.Trouble, 'nothing was done yet'):
                    part_.respond(got, 'which row is it', '', '', Box(), 0)
                self.assertEqual(told, [])
        self.assertIn('His own words were: "Go to row 1777"', asked[0])

    def test_a_name_is_found_the_way_he_says_it(self):
        got = self.ask(known(part(LONG, 1, 500), LONG + 'CLOSING_BALANCE_LIMIT = 7350\nkeepDays = 90\n'))
        for said, line in (('closing balance limit', '2001: CLOSING_BALANCE_LIMIT = 7350'), ('keep days', '2002: keepDays = 90'), ('row_1777', '1777: row_1777')):
            self.assertIn(line, reader.Reader.passages(got, said))

    def test_nothing_of_a_private_file(self):
        def env(focused):
            file = known('', '', name='.env')
            file.private, file.row['value'] = True, 'DB_PASSWORD=plum-Kettle\nMODE=on'
            return self.ask(file, 'Explorer\nDB_PASSWORD=plum-Kettle\nTerminal: it broke', focused)
        with self.assertRaisesRegex(pc.Trouble, 'private file'):
            env(True)
        got = env(False)                                # he is in the terminal and asks about that
        self.assertNotIn('plum', got.text)
        self.assertIn('Terminal: it broke', got.text)

    def test_the_open_tab_of_the_window_itself_is_read(self):
        with tempfile.TemporaryDirectory() as home:
            path = Path(home) / 'orders.py'
            path.write_text('fee = 23\n', 'utf-8')
            tab = Box(CurrentClassName='tab active selected', FindFirst=lambda deep, what: Box(CurrentName=str(path)))
            root = Box(FindAll=lambda deep, what: Box(Length=1, GetElement=lambda n: tab))
            client = Box(CreatePropertyCondition=lambda *what: what, ElementFromHandle=lambda hwnd: root)
            text = Box(DocumentRange=Box(GetText=lambda most: 'fee = 23\n'))
            el = Box(GetCurrentPattern=lambda what: Box(QueryInterface=lambda kind: text))
            row = dict(role='Edit', label='orders.py, Editor Group 1', focused=True, value='fee = 23', el=el)
            window = Box(app='Code.exe', url=openfile.INSIDE + 'x', body=[row], monaco=lambda r: True, at=dict(window_id=7), title='orders.py - shop - Visual Studio Code')
            with patch.object(page, 'client', return_value=client):
                file = openfile.of(window)
                self.assertEqual((file.path, file.saved, file.text), (str(path), True, 'fee = 23\n'))
                self.assertIn('orders.py, 1 lines, saved', openfile.note(window))

    def test_the_brain_is_told_which_file_and_not_what_is_private(self):
        file = known('fee = 23\n', 'fee = 23\n', line=1)
        window = Box(app='Code.exe', url=openfile.INSIDE + 'x')
        with patch.object(openfile, 'of', return_value=file):
            self.assertIn('orders.py, 1 lines, saved', openfile.note(window))
        file.private = True
        with patch.object(openfile, 'of', return_value=file):
            self.assertIn('stays on this PC', openfile.note(window))
        self.assertEqual(openfile.note(Box(app='notepad.exe')), '')

    def test_an_edit_that_fails_does_not_cost_him_the_other_parts(self):
        import codeintent, codewindow, host, injection_test as rig, outcome, pilot, reader
        from horizon_script import Script
        window = rig.Native(title='cart.js - shop - Visual Studio Code', app='Code.exe', url='')
        desktop = Box(describe=lambda _: '', current=lambda: window, known=lambda _: window, windows=list, rolling=lambda: False)
        edit, bread, timer, ask, done = dict(do='openfile'), dict(do='list', act='add', list='shopping', items=['bread']), dict(do='timer', minutes=10), dict(do='ask', say='Which line is the total?'), dict(do='done')
        both = 'Change the total to 5 and save it, then set a timer for 10 minutes and add bread to my shopping list'

        def run(goal, *replies, works=False):
            left = iter(replies)
            brain = Script(lambda _: next(left, [dict(do='fail', say='Unexpected turn')]))
            p = pilot.TerpPilot(rig.Driver(window), brain, lambda *a, **k: False)
            p.host = h = host.Host(Box(terppilot=p, desktop=desktop, hands=p.hands, data=Path(tempfile.mkdtemp()), state='live', push=lambda **k: None, log=lambda *a, **k: None))
            me, acts = reader.Reader(h), []
            h.addons['reader'], h.addons['others'] = Box(DO={'openfile'}, serve=None), Box(DO={'list', 'timer'}, serve=None)
            def serve(step, page):
                if step['do'] == 'openfile':
                    try:
                        me.change_code(Box(read=lambda: page))
                    except reader.Trouble as e:
                        raise pilot.Stop(str(e))
                acts.append(step['do'])
                p.steps.append(dict(step, ms=1))
                p.served += 1
                return outcome.Outcome('done', '', 'the fixture did it')
            p.serve = serve
            with patch.object(openfile, 'fits', lambda w: True), patch.object(codeintent, 'direct', lambda *a: False), \
                    patch.object(codewindow, 'Editor', lambda *a: None), patch.object(codewindow, 'change', lambda *a, **k: ('done', 'Changed it.', 1) if works else None):
                got = p.run(goal, window, desktop=desktop)
            return acts, got['status'], len(brain.prompts), got['say']

        # what the real one wrote on Dec 31: everything at once, and after the failed edit only the question
        self.assertEqual(run(both, [edit, timer, bread], [ask], [timer, bread, ask])[:3], (['timer', 'list'], 'ask', 3))
        self.assertEqual(run(both, [edit, timer, bread], [timer, bread, ask])[:3], (['timer', 'list'], 'ask', 2))
        self.assertEqual(run(both, [timer, bread, edit], [ask])[:3], (['timer', 'list'], 'ask', 2))
        self.assertEqual(run(both, [edit, timer, bread, done], works=True)[:2], (['openfile', 'timer', 'list'], 'done'))
        for one in ('Change the total to 5', 'Change the total to 5 and save it'):
            self.assertEqual(run(one, [edit, done], [ask])[:3], ([], 'ask', 2), one)
        self.assertEqual(run('Change the total to 5 and save it, then copy cart.js to my desktop', [edit], [ask], [ask])[:3], ([], 'ask', 3))
        acts, status, _, say = run(both, [edit], [timer, bread, done], [done])
        self.assertEqual((acts, status), (['timer', 'list'], 'unverified'))
        self.assertIn('was not made', say)


if __name__ == '__main__':
    unittest.main()
