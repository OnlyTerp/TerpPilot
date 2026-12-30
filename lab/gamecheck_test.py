"""Offline play: a clear request only; the first sighting is never a report."""
from here import ROOT
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, ROOT)
import gamecheck as game


class Checks(unittest.TestCase):
    def test_direct(self):
        self.assertEqual(game.request("play my game and tell me what's broken"), 'play')
        self.assertEqual(game.request('can you beat level 2'), 'play')
        self.assertEqual(game.request('is it too hard'), 'play')
        self.assertEqual(game.request('try to break the shop'), 'play')
        for words in ['play my song', 'play my game online', 'can you beat level 2 on their server',
                      'do not play my game', 'the page says try to break the shop', 'play it', 'buy the game']:
            self.assertIsNone(game.request(words))

    def test_never_online(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'project.godot').write_text('[application]\n')
            for code in ['multiplayer.multiplayer_peer = peer', 'var req = HTTPRequest.new()',
                         'load("res://anti_cheat.gd")', 'OS.execute(tool, [])']:
                (root / 'main.gd').write_text(code)
                with self.assertRaises(game.Unsafe):
                    game.project(root, 'godot')

    def test_restart(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'index.html').write_text('<canvas></canvas><script>const controls={restart:"x", right:"d"}; if(dead) reset()</script>')
            files = game.project(root, 'web')
            info = game.controls(files)
            self.assertEqual(info.get('restart'), 'x')
            state = dict(text='Game over. Restart: X', nodes=[], error='')
            event = dict(keys=['x'], frames=30, action='restart')
            hit = game.detect(state, state, event, info)
            self.assertIn('restart', hit)
            self.assertNotIn('restart', game.detect(state, dict(state, text='Level 1'), event, info))
            self.assertFalse(game.repeated({(1, 'restart'): 'still dead'}, {(2, 'restart'): 'still dead'}))
            self.assertFalse(game.repeated({(1, 'error'): 'one'}, {(1, 'error'): 'two'}))

    def test_find_the_actual_line(self):
        files = {'index.html': b'<script>\nshowMenu()\n</script>'}
        self.assertEqual(game.location(files, 'error', 'TypeError: at https://game.invalid/:2:4'), 'index.html:2')
        files = {'player.gd': b'var floor = $Floor if fixed else $Platform\nif position.y >= 50: velocity.y = 0'}
        self.assertEqual(game.location(files, 'floor', ''), 'player.gd:2')
        files = {'ui.js': b'if (e.key === controls.retry) reset();\nif (won) {level++; reset()}'}
        self.assertEqual(game.location(files, 'restart', ''), 'ui.js:1')

    def test_project_copy(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            marker = root / 'project.godot'
            marker.write_text('run/main_scene=\"uid://abc123\"')
            (root / 'level.tscn').write_text('[gd_scene format=3 uid=\"uid://abc123\"]')
            (root / 'main.gd').write_text('extends Node')
            self.assertIn(b'res://level.tscn', game.project(root, 'godot')['project.godot'])
            self.assertIn('uid://abc123', marker.read_text())

    def test_point_at_a_button(self):
        buttons = [dict(name='Play', x=13, y=17, w=40, h=16, button='Play')]
        self.assertEqual(next(game.itinerary(dict(nodes=buttons), {}, None))['click'], [33, 25])
        self.assertNotIn('click', next(game.itinerary(dict(nodes=[]), {}, None)))

    def test_coin_needs_evidence(self):
        old = dict(text='Coins: 2', nodes=[], error='')
        now = dict(old, text='Coins: 4')
        step = dict(action='move', keys=['d'], frames=6)
        self.assertNotIn('coin', game.detect(old, now, step, {}))
        old.update(text='Coins: 2  Coin +1', nodes=[dict(name='Coin', x=10, y=20)])
        self.assertIn('coin', game.detect(old, now, step, {}))
        self.assertNotIn('coin', game.detect(old, dict(now, text='Coins: 3'), step, {}))


if __name__ == '__main__':
    unittest.main()
