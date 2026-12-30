"""No desktop: a visible viewer is different from an Explorer selection."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import system
import space


class Pictures(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.host = Box(terppilot=Box(goal=''), said='', desktop=Box(starting=lambda _: False), approve=self.fail)
        self.s = s = object.__new__(system.System)
        s.host, s.layouts = self.host, []
        self.host.addons = {'system': s}
        s.files = Box(places={'pictures': [self.root]}, roots=[self.root])
        self.starts, self.selected, self.up = [], [], []
        s.windows = lambda: self.up
        s.show = self.selected.append
        s.front = lambda h: setattr(self, 'front', h)
        self.front = 0
        self.enterContext(patch.object(system, 'u', Box(GetForegroundWindow=lambda: self.front, IsIconic=lambda h: False)))
        self.enterContext(patch.object(system, 'until', lambda check, *args: check()))
        self.enterContext(patch.object(system, 'starts', return_value=False))

    def show(self, goal, name, app='Photos.exe', caption=None, how='show'):
        self.host.said = self.host.terppilot.goal = goal
        path = self.root / name
        path.write_bytes(b'fixture')
        self.s.found = [str(path)]
        def launch(file):
            self.starts.append(file)
            self.up.append((7, 19, app, caption or f'{name} - Photos'))
        step = dict(do='sys', act='file', how=how)
        with patch.object(os, 'startfile', launch, create=True):
            self.s.serve(step, None)
        return self.s.told(step)

    def test_show_picture(self):
        for goal, name in (('Show me the lighthouse photo in Downloads', 'lighthouse.jpg'),
                           ('Show me River.PNG in the folder called Travel', 'River.PNG'),
                           ('Please show me that image', 'bike.webp'),
                           ('Show me the newest screenshot from yesterday', 'shot.png'),
                           ('Let me see the first picture', 'stone - church.jpeg')):
            with self.subTest(goal=goal):
                self.starts.clear(); self.up.clear(); self.front = 0
                told = self.show(goal, name)
                self.assertEqual((self.starts, self.front, told), ([str(self.root / name)], 7, 'Opened the file'))

    def test_location_is_not_viewing(self):
        for goal in ('Show me where the picture is', 'Show me this photo in Explorer',
                     'Show me this image in its folder', 'Do not open it, just show me the location'):
            self.assertEqual(self.show(goal, 'hill.jpg'), 'Showed it in its folder')
        self.assertEqual(len(self.selected), 4)
        self.assertFalse(self.starts)

    def test_unproven(self):
        for app, title in (('explorer.exe', 'lake.jpg'), ('Photos.exe', 'other-lake.jpg - Photos'),
                           ('Photos.exe', 'lake.jpg.bak'), ('OpenWith.exe', 'Choose a program'),
                           ('notepad.exe', 'lake.jpg - Notepad')):
            with self.subTest(title=title), self.assertRaises(system.Trouble):
                self.up.clear()
                self.show('Show me lake.jpg', 'lake.jpg', app, title, how='open')
        self.s.front = lambda h: None
        self.up.clear()
        with self.assertRaises(system.Trouble):
            self.show('Show me lake.jpg', 'lake.jpg')

    def test_ready_files_are_really_compared(self):
        part = space.Space(self.host, startup=Box())
        self.host.said = 'Are any of my photos the same?'
        self.host.approve = lambda *args, **kwargs: False
        left, right = self.root / 'a.jpg', self.root / 'b.jpg'
        left.write_bytes(b'abc')
        right.write_bytes(b'xyz')
        with patch.object(space.time, 'time', return_value=left.stat().st_ctime + 300), \
                patch.object(system, 'past_bin', return_value='would skip the bin'):
            ask = lambda: part.serve(dict(do='space', act='copies'), None)
            self.assertIn('none is there twice', ask())
            right.write_bytes(b'abc')
            os.utime(right, (left.stat().st_mtime + 1,) * 2)
            self.assertIn('1 copy', ask())
            self.assertEqual(right.read_bytes(), left.read_bytes())

    def test_nothing_to_compare(self):
        part = space.Space(self.host, startup=Box())
        for goal in ('Are any of these pictures the same?', 'Do I have any photos twice?',
                     'Find duplicate images', 'Which pictures do I have more than once?',
                     'Show me copies of my photos'):
            with self.subTest(goal=goal):
                self.host.said = goal
                self.host.terppilot.report = ''
                answer = part.serve(dict(do='space', act='copies'), None)
                self.assertIn('0 pictures in', answer)
                self.assertNotIn('none', answer)
                self.assertIn('could not compare', self.host.terppilot.report)


if __name__ == '__main__':
    unittest.main()
