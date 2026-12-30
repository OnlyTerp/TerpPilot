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

    def test_reversed_motion_is_not_a_camera_pan(self):
        keys = game.controls({'game.js': b'if (e.key === "ArrowRight") player.x -= 3;'})
        old = dict(nodes=[dict(name='Player', x=50, y=40, world_x=5)], text='', error='')
        step = dict(action='probe', keys=[keys['right']], frames=12, direction='right')
        now = dict(old, nodes=[dict(name='Player', x=50, y=40, world_x=2)])
        self.assertIn('direction', game.detect(old, now, step, keys))
        now['nodes'][0].update(x=40, world_x=8)
        self.assertNotIn('direction', game.detect(old, now, step, keys))
        self.assertFalse(game.detect(old, old, step, keys))

    def test_compare_repeated_observations_only(self):
        step = dict(action='jump')
        old = game.readings(dict(nodes=[dict(name='Player', x=4, y=5)], text='Lives: 3'))
        self.assertIsNone(game.difference(old, {'score': 20}, step))
        self.assertIsNone(game.difference(old, dict(old), step))
        self.assertIn('versus 5', game.difference(old, {'player y': 2}, step))
        self.assertEqual(game.request('compare with the last playtest'), 'replay')
        self.assertIsNone(game.request('compare with a public game'))

    def test_lost_is_not_a_difficulty_verdict(self):
        report = dict(findings={}, target=2, attempts=1, route_seconds=5, deaths=[], finished=None,
                      blocked="I couldn't find out how to get past the door.")
        said = game.summary(report)
        self.assertIn('past the door', said)
        self.assertIn('1 try, 5 game seconds', said)
        self.assertNotIn('too hard', said)

    def test_paddle_input_and_pointer_tape(self):
        self.assertEqual(game.action('left_move_down'), 'down')
        keys = game.controls({'cursor.gd': b'if event is InputEventMouseMotion:\n    position = event.position'})
        state = dict(nodes=[], text='', width=400, height=200)
        points = [s['pointer'] for s in game.itinerary(state, keys, None) if 'pointer' in s]
        self.assertIn([200, 100], points)
        self.assertTrue(any(x != 200 for x, y in points))

    def test_camera_relative_forward(self):
        step = dict(action='forward', keys=['w'], frames=15)
        old = dict(nodes=[dict(name='Player', x=1, y=0, z=3)], text='', error='', forward=[1, 0])
        now = dict(old, nodes=[dict(name='Player', x=0, y=0, z=3)])
        self.assertIn('forward', game.detect(old, now, step, {}))
        self.assertFalse(game.detect(dict(old, forward=[-1, 0]), now, step, {}))

    def test_clipping_requires_whole_player_outside(self):
        step = dict(action='edge', keys=['a'], frames=2)
        old = dict(nodes=[dict(name='Player', x=8, y=5, w=4, clip=[10, 70])], text='', error='')
        self.assertFalse(game.detect(old, old, step, {}))
        now = dict(old, nodes=[dict(old['nodes'][0], x=4)])
        self.assertIn('edge', game.detect(old, now, step, {}))

    def test_credit_is_only_a_purchase_when_confirmed(self):
        step = dict(action='place purchase', keys=[], frames=6)
        old = dict(nodes=[dict(name='money', counter=100)], text='', error='')
        now = dict(old, nodes=[dict(name='money', counter=120)])
        self.assertFalse(game.detect(old, now, step, {}))
        self.assertIn('shop', game.detect(old, dict(now, text='Bought a chicken'), step, {}))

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
