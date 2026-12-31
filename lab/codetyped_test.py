"""A native editor can accept a paste key and never put the text in. Undo would then take back the user's last edit."""
import contextlib
import unittest
from types import SimpleNamespace as Box
from unittest.mock import patch

from injection_test import Driver, Native
import borrow
import deaf
import pilot


class Typed(unittest.TestCase):
    def test_his_last_edit_stays_even_if_paste_does_nothing(self):
        for app in ('idea64.exe', 'Godot_v4.5-stable_win64.exe', 'RobloxStudioBeta.exe', 'devenv.exe', 'sublime_text.exe', 'zed.exe'):
            with self.subTest(app):
                window = Native(dict(role='Edit', focused=True, label='Search', value='his edit'), title='Search', app=app, url='')
                box = window.cursor()
                window.heard = lambda text: box.update(value=box['value'] + text)
                actor = pilot.TerpPilot(Driver(window), None, self.fail)
                actor.goal = 'Type garden'
                actor.check = lambda: None
                actor.person_working = lambda w: None

                def shortcut(keys, w):
                    window.did.append(keys)
                    if keys == 'ctrl+z':
                        box['value'] = ''
                    return dict(ok=True, ms=1)

                def copied(press, wait):
                    press()
                    return box['value']

                actor.shortcut = shortcut
                clip = Box(copied=copied, put=lambda text: None)
                with patch.object(borrow, 'Clip', lambda w: contextlib.nullcontext(clip)), patch.object(deaf, 'box', return_value=0), patch.object(deaf, 'way', return_value=''):
                    try:
                        actor.act(dict(do='type', text='garden'), window)
                    finally:
                        self.assertEqual((box['value'], window.did), ('his editgarden', []))


if __name__ == '__main__':
    unittest.main()
