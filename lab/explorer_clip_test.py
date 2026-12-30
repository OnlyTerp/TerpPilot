"""A sidebar selection is not proof of the folder in front. No desktop or real clipboard."""
import sys
from pathlib import Path
from types import SimpleNamespace as Fake
import unittest
from unittest.mock import patch

from here import ROOT, LAB
sys.path[:0] = [ROOT, LAB]
import injection_test as I
import carry
import native
import pilot
import system


class Clipboard(unittest.TestCase):
    def setUp(self):
        self.w = I.Native(I.button('Copy'), I.button('Cut'), I.button('Paste'), app='explorer.exe')
        self.r = I.Rig(self.w, [], 'hello', files=[__file__])
        self.s, self.L = self.r.host.system, self.r.L
        self.s.clip = Fake(look=lambda: ('files', __file__), past=[], files=lambda ps: self.w.did.append('clipboard'))
        self.s.files = system.Files.__new__(system.Files)
        self.s.files.places = {'desktop': [Path('C:/Redirected/Desktop')]}
        self.s.files.dirs = {}
        self.L.shortcut = lambda k, *a: self.w.did.append(k) or {'ok': True, 'ms': 1, 'text': ''}
        self.front = 'C:/Downloads/Desktop'
        for p in (patch.object(native, 'kind', lambda h: 'CabinetWClass'),
                  patch.object(system.u, 'GetForegroundWindow', lambda: 7),
                  patch.object(carry, 'shows', lambda *a, **k: (self.front, [])),
                  patch.object(native.u, 'IsClipboardFormatAvailable', lambda fmt: fmt == 15)):
            p.start()
            self.addCleanup(p.stop)

    def test_transfer_does_not_use_explorer_clipboard(self):
        for goal in ('Copy pines.txt to my desktop.', 'Please move these files into Album'):
            self.L.order = self.L.goal = goal
            for step in (I.click(1), I.click(2), I.click(3), I.key('ctrl+c'), I.key('ctrl+x'), I.key('ctrl+v'),
                         I.key('shift+insert'), dict(do='menu', path=['Edit', 'Copy']), dict(do='menu', path=['Paste'])):
                with self.subTest(goal=goal, step=step), self.assertRaisesRegex(pilot.Stop, 'sys.*file'):
                    self.L.act(step, self.w)
            for step in (I.sys_('paste'), I.sys_('file', how='copy'), dict(do='drag', **{'from': 1, 'to': 2})):
                with self.subTest(goal=goal, step=step), self.assertRaisesRegex(pilot.Stop, 'sys.*file'):
                    self.L.serve(step, self.w)
        self.assertEqual(self.w.did, [])

    def test_paste_matches_the_active_path_not_the_label(self):
        self.L.order = self.L.goal = 'Paste these files on the desktop.'
        with self.assertRaises(system.Trouble):
            self.s.do_paste({}, self.w)
        self.assertEqual(self.w.did, [])
        self.front = 'C:/Redirected/Desktop'
        with patch.object(system.u, 'GetForegroundWindow', lambda: 8), self.assertRaises(system.Trouble):
            self.s.do_paste({}, self.w)
        self.s.do_paste({}, self.w)
        self.assertEqual(self.w.did, ['ctrl+v'])
        self.assertEqual(self.r.asked, [])

    def test_clipboard_only_copy_keeps_working(self):
        self.L.order = self.L.goal = 'Copy pines.txt to the clipboard'
        self.L.serve(I.sys_('file', how='copy'), self.w)
        self.assertEqual(self.w.did, ['clipboard'])


if __name__ == '__main__':
    unittest.main()
