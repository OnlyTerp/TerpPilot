"""Rows of keys for Blender: what is pressed, what is asked and what never goes. Pure: no window and no keyboard. The rows of the note were each pressed in a Blender 4.5.3 on a test machine by hand."""
from pathlib import Path
import re
import sys
from types import SimpleNamespace as Box
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import pc
import scenekeys


class Rows(unittest.TestCase):
    def test_read(self):
        self.assertEqual(scenekeys.read('s z 2 enter')[2], ('text', '2'))
        self.assertEqual(scenekeys.read('f2 "Crate A" enter')[1], ('text', 'Crate A'))
        self.assertEqual(scenekeys.read('numpad7'), [('pad', 103)])
        self.assertEqual(scenekeys.read('shift+d x -3.5 enter')[2], ('text', '-3.5'))

    def test_every_row_of_the_note_can_be_pressed(self):
        with patch.object(scenekeys, 'fits', return_value=True):
            note = scenekeys.note(None)
        rows = re.findall(r'"keys":"((?:\\"|[^"])*)"', note) + ['shift+a "cone" enter', 'f3 "shade smooth" enter', 'ctrl+a s', 'shift+left', 'alt+h', 'ctrl+2']
        self.assertGreater(len(rows), 7)
        for row in rows:
            self.assertTrue(scenekeys.read(row.replace('\\"', '"')), row)

    def test_never(self):
        for row in ('alt+p', 'shift+f4', 'ctrl+v', 'ctrl+q', 'ctrl+o', 'ctrl+s', 'shift+ctrl+s', 'alt+f4', 'win+r', '', 'nonsense', 'f3 "\u0430" enter', 'a ' * 50):
            with self.assertRaises(pc.Trouble, msg=row):
                scenekeys.read(row)

    def test_what_asks(self):
        asks = lambda row, order: scenekeys.asks(scenekeys.read(row), order)
        self.assertFalse(asks('s 2 enter', 'make it bigger'))
        self.assertFalse(asks('x enter', 'delete the lamp'))
        self.assertFalse(asks('x enter', 'tidy up by getting rid of that lamp'))
        self.assertTrue(asks('x enter', 'make it bigger'))
        self.assertTrue(asks('delete', 'make it red'))
        self.assertTrue(asks('f3 "delete" enter', 'what is this?'))
        self.assertFalse(asks('g x 3 enter', 'move it'))                       # there x is a direction
        for name in ('save as', 'run script', 'install from disk', 'quit blender', 'Revert'):
            self.assertTrue(asks(f'f3 "{name}" enter', 'do something nice'), name)

    def test_a_picture_that_is_pressed(self):
        self.assertFalse(scenekeys.asks([], 'open the modifiers', 'the wrench tab'))
        self.assertTrue(scenekeys.asks([], 'make it red', 'the cross that removes the modifier'))
        self.assertFalse(scenekeys.asks([], 'get rid of that modifier', 'the cross that removes the modifier'))
        self.assertTrue(scenekeys.asks([], 'make it red', 'the red box Save Preferences'))              # what stands there counts too
        window = Box(at=dict(window_id=1), painted={3: dict(label='')})
        host = Box(order='show the modifiers', goal='', terppilot=None, approve=lambda *a: self.fail('asked'))
        with patch.object(scenekeys, 'fits', return_value=True):
            for step, title in ((dict(click='the wrench tab'), '(Unsaved) - Blender 4.5.3 LTS'), (dict(click='the box', id=3), 'Blender Preferences'), (dict(click='Open', id=3), 'Blender File View')):
                with patch.object(scenekeys.native, 'title', return_value=title), self.assertRaises(pc.Trouble):
                    scenekeys.serve(host, step, window)

    def test_giving_up_on_clicks(self):
        for said in ("I can't click the Material tab in the Properties panel.", "I can't set that from here: the window doesn't take my clicks", "I can't reliably pick the bottom face", "I can't reach that control from here"):
            self.assertTrue(scenekeys.UNABLE.search(said), said)
        for said in ('The cube is now half its size.', 'Which box do you mean?', 'The camera is selected.'):
            self.assertFalse(scenekeys.UNABLE.search(said), said)

    def test_what_only_shows(self):
        for row in ('shift+z', 'numpad7', 'numpad0', 'n', 'space'):
            self.assertTrue(scenekeys.only_shows(dict(keys=row)), row)
        self.assertTrue(scenekeys.only_shows(dict(click='the world tab', at=[1070, 500])))
        for click in ('the camera icon in the row of Light', 'the tab that deletes it', 'Save tab'):
            self.assertFalse(scenekeys.only_shows(dict(click=click, at=[1, 1])), click)
        self.assertFalse(scenekeys.only_shows(dict(click='the material tab', at=[1, 1], keys='x enter')))
        for row in ('', 's 2 enter', 'x enter', 'shift+z x enter', 'tab', 'h', 'f3 "delete" enter'):
            self.assertFalse(scenekeys.only_shows(dict(keys=row)), row)

    def test_only_blender(self):
        self.assertEqual(scenekeys.note(Box(at=dict(window_id=0))), '')
        with self.assertRaises(pc.Trouble):
            scenekeys.serve(Box(), dict(keys='a'), Box(at=dict(window_id=0)))

    def test_his_no_presses_nothing(self):
        host = Box(order='make it red', goal='', terppilot=None, approve=lambda *a: False)
        with patch.object(scenekeys, 'fits', return_value=True), self.assertRaises(pc.Declined):
            scenekeys.serve(host, dict(keys='x enter'), Box(at=dict(window_id=1)))


if __name__ == '__main__':
    unittest.main()
