"""Which file is open in VS Code, and what of it is read: the saved copy only where it surely is that file. No window and no network."""
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import Mock, patch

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

    def test_an_editor_that_shows_other_programs_nothing(self):
        """VS Code as it comes: its box says only how to switch its screen reader mode on. The saved file is read, and unsaved changes are told."""
        says = 'The editor is not accessible at this time. To enable screen reader optimized mode, use Shift+Alt+F1'
        with tempfile.TemporaryDirectory() as d:
            for name, dirty, whole in (('orders.py', False, True), ('orders.py', True, False), ('.env', False, False)):
                (Path(d) / name).write_text('fee = 18\ntotal = 3\n')
                el = Mock()
                el.GetCurrentPattern.return_value.QueryInterface.return_value.DocumentRange.GetText.return_value = ''
                window = Box(app='Code.exe', url=openfile.INSIDE + 'x', monaco=lambda r: True, title='\u25cf ' * dirty + name + ' - shop - Visual Studio Code', at=dict(window_id=7),
                             body=[dict(role='Edit', label=says, focused=True, el=el), dict(role='Button', label='Ln 2, Col 1')])
                with patch.object(page, 'client', Mock()), patch.object(openfile, 'tab', lambda *a: (str(Path(d) / name), dirty)):
                    file, note = openfile.of(window), openfile.note(window)
                self.assertEqual((file.name, file.whole, file.private), (name, whole, name == '.env'))
                self.assertEqual(file.text, '' if file.private else 'fee = 18\ntotal = 3\n')
                if not file.private:
                    self.assertEqual('unsaved' in file.missing(), dirty)
                self.assertNotIn('fee', note)
                if whole:
                    self.assertEqual(file.line, 2)
                    self.assertIn('2: total = 3', self.read(file))

    def read(self, file):
        got = reader.Read('orders.py - shop', 'Explorer\nOutline')
        with patch.object(openfile, 'of', return_value=file):
            reader.Reader.code(got, None)
        return got.text

    def test_what_git_says_behind_the_path_is_no_part_of_it(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / 'orders.py'
            file.write_text('x = 1\n')
            self.assertEqual(openfile.there(f'{file} \u2022 Modified'), str(file))
            self.assertEqual(openfile.there(str(file)), str(file))
        for label in ('orders.py', r'\\server\shop\orders.py \u2022 Modified', '//server/shop/orders.py', '', None):
            self.assertEqual(openfile.there(label), '')

    def test_private_files(self):
        for name in ('.env', '.env.local', 'id_rsa', 'server.pem', 'credentials.json'):
            self.assertTrue(openfile.private(name), name)
            window = Box(app='Code.exe', url=openfile.INSIDE + 'x', monaco=lambda r: True)
            self.assertTrue(openfile.hides(window, dict(role='Edit', label=name + ', Editor Group 1')))
        for name in ('.env.example', 'environment.py', 'keys.py', ''):
            self.assertFalse(openfile.private(name), name)
        for title, shut in (('.env - shop - Visual Studio Code', True), ('\u25cf id_rsa - Visual Studio Code', True), ('.env - shop - Cursor', True), ('.env - shop - Visual Studio Code - Modified', True),
                            ('prices.py - .env - Visual Studio Code', False), ('.env - Google Chrome', False), ('', False)):
            self.assertEqual(openfile.shows_private(title), shut, title)
        row, words = dict(role='Edit', label='.env', el=None), dict(role='Text', label='MODE=on\nDB_PASSWORD=plum-Kettle')
        near = dict(role='Text', label='Terminal: it broke')
        with patch.object(page, 'written', lambda el, most=0: 'MODE=on\nDB_PASSWORD=plum-Kettle\n'):
            self.assertEqual(openfile.without(Box(app='Code.exe', url=openfile.INSIDE + 'x', monaco=lambda r: True), [row, words, near]), [row, near])
        self.assertFalse(openfile.hides(Box(app='chrome.exe', url='https://x.example'), dict(role='Edit', label='.env')))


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


if __name__ == '__main__':
    unittest.main()
