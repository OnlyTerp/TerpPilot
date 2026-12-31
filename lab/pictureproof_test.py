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
        self.enterContext(patch.object(space.tidy, 'off_limits', return_value=None))        # the scratch folder can lie in a project

    def show(self, goal, name, app='Photos.exe', caption=None, how='show', foreground=False):
        self.host.said = self.host.terppilot.goal = goal
        self.host.terppilot.steps = [dict(do='sys', act='find')]      # that is where the list comes from. For the newest one no older list is taken, see changed_files_test.py
        path = self.root / name
        path.write_bytes(b'fixture')
        self.s.found = [str(path)]
        def launch(file):
            self.starts.append(file)
            self.up.append((7, 19, app, caption or f'{name} - Photos'))
            if foreground:
                self.front = 7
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
        for app, title in (('Photos.exe', 'other-lake.jpg - Photos'), ('mspaint.exe', 'hill.png - Paint')):
            with self.subTest(title=title), self.assertRaises(system.Trouble):
                self.up.clear()
                self.show('Show me lake.jpg', 'lake.jpg', app, title, how='open')

    def test_titles_of_real_viewers(self):
        for app, title in (('chrome.exe', 'lake.jpg (1920\u00d71080) - Google Chrome'), ('firefox.exe', 'lake.jpg (JPEG Image, 1920 \u00d7 1080 pixels) \u2014 Mozilla Firefox'),
                           ('Photoshop.exe', 'lake.jpg @ 50% (RGB/8)'), ('gimp-3.0.exe', '[lake] (imported)-1.0 (RGB color 8-bit) \u2013 GIMP'), ('ImageGlass.exe', 'lake.jpg  |  2/9 files  |  1920 x 1080'),
                           ('Honeyview.exe', '[2/9] lake.jpg - Honeyview'), ('Photos.exe', '\u200elake.jpg \u200e- Photos')):
            with self.subTest(title=title):
                self.up.clear(); self.front = 0
                self.assertEqual(self.show('Open lake.jpg', 'lake.jpg', app, title, how='open', foreground=True), 'Opened the file')

    def test_extensions_shown_and_hidden(self):
        for exe in ('Photos.exe', 'Microsoft.Photos.exe', 'mspaint.exe', 'i_view64.exe', 'i_view32.exe',
                    'xnview.exe', 'xnviewmp.exe', 'ImageGlass.exe', 'chrome.exe', 'msedge.exe', 'firefox.exe',
                    'gimp-3.0.exe', 'Photoshop.exe', 'Gallery.exe', 'PaintDotNet.exe', 'brave.exe',
                    'FSViewer.exe', 'gimp-2.10.exe', 'LocalViewer.exe', 'photos.exe'):
            for shown in (True, False):
                with self.subTest(exe=exe, shown=shown):
                    self.up.clear()
                    self.front = 0
                    caption = 'Holiday - Lake' + ('.png' if shown else '') + ' - Viewer'
                    self.assertEqual(self.show('Show me the picture', 'Holiday - Lake.png', exe, caption, foreground=True), 'Opened the file')
                    self.assertEqual(self.front, 7)

    def test_collision_needs_the_file_itself(self):
        for name in ('plate.png', 'plate.jpg'):
            (self.root / name).write_bytes(b'fixture')
        for handles in ([], ['plate.jpg'], ['plate.png', 'plate.jpg'], ['plate.png']):
            with self.subTest(handles=handles), patch.object(system.psutil, 'Process') as process:
                self.front = 7          # the window was there before, with a title that fits both
                self.up[:] = [(7, 19, 'Photos.exe', 'plate - Photos')]
                process.return_value.open_files.return_value = [Box(path=str(self.root / file)) for file in handles]
                if handles == ['plate.png']:
                    self.assertEqual(self.show('Show me plate.png', 'plate.png', caption='plate - Photos'), 'Opened the file')
                else:
                    with self.assertRaisesRegex(system.Trouble, r'plate\.jpg'):
                        self.show('Show me plate.png', 'plate.png', caption='plate - Photos')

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
