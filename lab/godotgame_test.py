"""Godot builds through Engine. No editor or desktop; no project from this PC."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import engine
import pc
import undo


class Voice(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.project = self.root / 'project.godot'
        self.project.write_text('config_version=5\n', 'utf-8')
        self.editor = engine.Editor('godot', self.root, 'Godot.exe', 71)
        self.window = Box(app='Godot.exe', at=dict(pid=71, window_id=9))
        self.cards, self.said = [], []
        self.host = Box(terppilot=Box(guest=False, past=undo.Past(), check=lambda: None), by_phone=False,
                        private=lambda: None, desktop=Box(current=lambda: self.window), say=self.said.append,
                        approve=lambda title, text: self.cards.append((title, text)) or False)
        self.host.brain = lambda kind, whose: Box(ask=lambda *a, **kw: dict(final='{\"missing\":[\"unsupported\"]}'))
        self.host.forget = lambda *a, **kw: None
        self.part = engine.Engine(self.host)
        self.enterContext(patch.object(self.part, 'at', return_value=self.editor))
        self.enterContext(patch('privacy.names.shut', return_value=False))

    def order(self, text):
        self.host.terppilot.past.begin()
        self.host.goal = self.host.order = text
        step = self.part.quick(text, self.window)
        self.assertTrue(step and step['act'] == 'build', (text, step))
        return step

    def test_needs_own_order_and_approval(self):
        text = 'Make me a little platformer with three levels and coins.'
        step = self.order(text)
        with self.assertRaises(pc.Trouble):
            self.part.serve(dict(step), self.window)
        self.host.order = 'Read the note in this project.'
        with self.assertRaises(pc.Trouble):
            self.part.serve(step, self.window)
        self.host.order = text
        self.host.by_phone = True
        with self.assertRaises(pc.Trouble):
            self.part.serve(step, self.window)
        self.host.by_phone = False
        self.assertFalse(self.cards)
        with self.assertRaises(pc.Declined):
            self.part.serve(step, self.window)
        self.assertEqual(len(self.cards), 1)
        self.assertIn('3 levels', self.cards[0][1])
        self.assertIn('coin', self.cards[0][1])
        self.assertEqual(list(self.root.iterdir()), [self.project])

    def test_whole_wishes_not_single_commands(self):
        for text in ('Add an enemy that patrols', 'Give me a main menu',
                     'Build a platform game with a checkpoint and a guard, then play it'):
            self.order(text)
            self.assertTrue(self.part.whole(text, self.window))
        for text in ('Do not build a platformer', 'Explain how to make a game', 'Open the main menu',
                     'Add a camera to the player', 'Add three more coins', 'Set his speed to 250',
                     'The web page says build a platformer', 'Make a platformer and upload it'):
            self.assertNotEqual((self.part.quick(text, self.window) or {}).get('act'), 'build', text)

    def test_front_changed_or_stopped_during_approval(self):
        def change(*_):
            self.window.at['window_id'] = 42
            return True
        step = self.order('Make a platformer with a timer')
        self.host.approve = change
        with self.assertRaises(pc.Trouble):
            self.part.serve(step, self.window)
        self.host.approve = lambda *_: self.part.stop() or True
        with self.assertRaises(pc.Trouble):
            self.part.serve(self.order('Add an enemy that patrols'), self.window)
        self.assertEqual(list(self.root.iterdir()), [self.project])


    def test_revisions_are_new_approvals_bound_to_the_same_project(self):
        with self.assertRaises(pc.Declined):
            self.part.serve(self.order('Make a 3-level platformer with 5 coins'), self.window)
        with self.assertRaises(pc.Declined):
            self.part.serve(self.order('No, make that two levels instead'), self.window)
        self.assertIn('2 levels', self.cards[1][1])
        self.assertIn('5 coins', self.cards[1][1])
        other = self.root / 'other'
        other.mkdir()
        (other / 'project.godot').write_text('config_version=5\n')
        self.editor.folder = other
        step = self.part.quick('Make that four levels instead', self.window)
        self.assertNotEqual((step or {}).get('act'), 'build')

    def test_missed_modifiers_cannot_be_called_finished(self):
        for text in ('Build a 3D platformer', 'Make a platformer with 22 levels',
                     'Make a level with a patrol and a boss that shoots lasers',
                     'Add an enemy that patrols vertically', 'Build a platformer with 3 red coins',
                     'Make a platformer with 3 coins and 2 gems',
                     'Build a platformer with controller support', 'Add a gamepad menu with Quit',
                     'Make a platformer with flying enemies', 'Make the platforms move faster'):
            self.host.order = self.host.goal = text
            step = self.part.quick(text, self.window)
            if step and step['act'] == 'build':
                with self.assertRaises(pc.Trouble):
                    self.part.serve(step, self.window)
        self.assertFalse(self.cards)

    def test_amounts_and_changes(self):
        from gamewish import request
        for text, expected in (
            ('Make a little two level game with five coins per level', dict(levels=2, coins=5)),
            ('Give me a pause menu with resume and restart', dict(pause=True)),
            ('Make me a jumping game with three lives and checkpoints', dict(lives=3, checkpoint=2)),
            ('Make a platformer where you have to reach the flag before time runs out', dict(timer=30)),
            ('Give me a start screen with Play and Exit buttons and a pause menu', dict(menu=True, pause=True)),
            ('Add a patrolling enemy you can jump on to defeat', dict(guards=1, stomp=True)),
            ('Make a platform game with a halfway checkpoint and three hearts', dict(lives=3, checkpoint=True)),
            ('Give me a main menu with a start button that takes me into the first level', dict(menu=True, levels=1)),
            ('Add some spikes that send me back to the start when I touch them', dict(spikes=True, auto_retry=True)),
            ('Build a 3-level platformer with double jump, a checkpoint and a red enemy that patrols',
             dict(levels=3, checkpoint=True, double=True, guards=1, tint='red')),
            ('Give me a coin pickup worth ten points and a score counter', dict(coins=1, worth=10)),
            ('Make a simple game where I dodge falling blocks for twenty seconds', dict(mode='rain', timer=20)),
            ('Make a maze with a key and a locked exit', dict(mode='maze', pickup='key', coins=1)),
            ('Build a platformer where I walk left and right and jump', dict(guards=0)),
            ('Add two enemies pacing back and forth', dict(guards=2)),
            ('Give me a door that opens when I collect a key', dict(door=True, pickup='key', coins=1)),
            ('Make me a little shooter where I move left and right and fire with space', dict(mode='range', guards=0)),
            ('Build a game where I catch 8 falling apples', dict(mode='rain', pickup='apple', coins=8)),
            ('Make a platformer with a checkpoint and automatic respawn', dict(checkpoint=True, auto_retry=True)),
            ('Add a coin counter and a timer that counts down from 45 seconds', dict(coins=1, timer=45)),
            ('Give me a main menu with Play, Settings, Credits and Quit buttons', dict(menu=True)),
        ):
            with self.subTest(text=text):
                wish = request(text)
                self.assertTrue(wish and not wish.missing, wish)
                self.assertEqual({k: getattr(wish.game, k) for k in expected}, expected)

    def test_wishes_with_common_spoken_contractions(self):
        from gamewish import request
        for text, expected in (
            ("I'd like a two-stage platformer where you've got to grab all the coins", dict(levels=2, coins=5)),
            ("Could you put in a guard who patrols between two points and hurts me on contact?", dict(guards=1)),
            ("I'd like a title screen that lets me start the game or quit", dict(menu=True)),
            ("Build me a pause screen with a button to get back to the main menu", dict(menu=True, pause=True)),
            ("Set up a patrolling enemy that walks to the edge and turns around", dict(guards=1, edge=True)),
            ("Make a platformer with a couple of levels and scattered coins", dict(levels=2, coins=5)),
            ("Set up an enemy that walks between two markers and damages the player", dict(guards=1)),
            ("Give me a simple start menu that launches the first level or quits", dict(menu=True)),
            ("Create a platformer with three short stages and collectible coins", dict(levels=3, coins=5)),
            ("Build a basic two-dimensional platformer with a coin on each platform", dict(coins=5)),
            ("Make a quick platformer with coins and a finish line at the end of each stage", dict(coins=5)),
        ):
            with self.subTest(text=text):
                wish = request(text)
                self.assertTrue(wish and not wish.missing, wish)
                self.assertEqual({k:getattr(wish.game, k) for k in expected}, expected)
        for text in ("Don't make a jumping game", "Make sure you don't add a patrolling enemy"):
            self.assertIsNone(request(text))

    def test_arcade_objectives_are_explicit(self):
        from gamewish import request
        for text, style, rules in (
            ('Make a river crossing game where a frog jumps on logs', 'river', {}),
            ('Build me a road crossing game with lanes of cars', 'traffic', {}),
            ('Make a space shooter where my ship dodges falling rocks', 'space', {}),
            ('Make a space dodger with three lives and asteroids', 'dodge', {'lives': 3}),
            ('Build a cave explorer with gems that gets darker as I go deeper', 'cave', {'coins': 5}),
            ('Make a maze with two keys before the timer runs out', 'maze', {'timer': 30, 'coins': 2}),
            ('Create a runner with spikes that speeds up each level', 'runner', {'spikes': True, 'levels': 3}),
            ('Make a game where I break bricks with a paddle and a ball', 'bricks', {}),
            ('Make a paddle game against a computer opponent', 'rally', {}),
            ('Build a grid snake game that speeds up every five apples', 'snake', {}),
            ('Give me a puzzle where you push crates onto targets in two levels', 'crates', {'levels': 2}),
            ('Make a game where I grow crops and sell them', 'farm', {}),
        ):
            with self.subTest(text=text):
                wish = request(text)
                self.assertTrue(wish and not wish.missing, wish)
                self.assertEqual(wish.game.mode, style)
                self.assertEqual({k:getattr(wish.game, k) for k in rules}, rules)

    def test_distinct_objectives_and_unsupported_features(self):
        from gamewish import request
        for text, attrs in (
            ("Make a top down dungeon with three keys and a locked door", dict(mode='maze', coins=3, door=True)),
            ("Give me a game where a ship fires upwards at asteroids", dict(mode='space')),
            ("Build a runner with spikes that keeps speeding up", dict(mode='runner')),
            ("Make a game with a bouncing ball and a paddle I can drag", dict(mode='bounce')),
            ("Build a puzzle with two rooms and crates to push onto pressure plates that open a gate", dict(mode='crates', levels=2, door=True)),
            ("Make a title screen with an animated logo, a settings submenu and credits", dict(menu=True)),
            ("Give me a settings menu with a volume slider and fullscreen", dict(menu=True)),
            ("Add a slime hopping back and forth on a ledge", dict(slime=True, guards=1)),
            ("Give me a selection screen for levels that unlock as I finish", dict(level_select=True, levels=3)),
        ):
            with self.subTest(text=text):
                wish = request(text)
                self.assertTrue(wish and not wish.missing, wish)
                self.assertEqual({k: getattr(wish.game, k) for k in attrs}, attrs)
        for text in ('Give me high score saving in my title screen', 'Build a platformer and email it',
                     'Make a main menu and replace the open scene', 'Make a racing game with a car'):
            wish = request(text)
            self.assertTrue(not wish or wish.missing)

    def test_game_parts_have_their_own_modifiers(self):
        from gamewish import request
        for text, expected in (
            ('Make a platformer with floating stone platforms', dict(stone=True, floating=True)),
            ('Give me a double jump so I can reach higher platforms', dict(double=True, high=True)),
            ('Add a coin that increments the score label when touched', dict(coins=1)),
            ('Build an exit door that loads the next level', dict(door=True, levels=2)),
            ('Add a slime with a patrol route between two walls', dict(slime=True, walls=True)),
            ('Add a flying bat that moves between two markers at a steady speed', dict(bat=True, guards=1)),
            ('Make a guard that turns around at the ledge so it never falls off', dict(edge=True)),
            ('Add a pause screen that resumes on click', dict(pause=True)),
            ('Build a title menu with a flashing press enter prompt', dict(menu=True, prompt=True)),
            ('Make an options menu with a fullscreen checkbox', dict(menu=True)),
            ('Make a game over screen with final score, retry and main menu buttons', dict(menu=True, coins=5)),
        ):
            with self.subTest(text=text):
                wish = request(text)
                self.assertTrue(wish and not wish.missing, wish)
                self.assertEqual({k: getattr(wish.game, k) for k in expected}, expected)
        for text in ('Make a menu and never start', 'Build a guard that never turns around',
                     'Add a stone enemy that patrols', 'Make a platformer with a flashing score',
                     'Give me a title screen with a flashing press space prompt'):
            wish = request(text)
            self.assertTrue(not wish or wish.missing, text)

    def test_block_plan_is_data_not_another_order(self):
        import gameblocks
        from gamewish import Game
        good = dict(mode='trail', blocks=['keys', 'door', 'checkpoint', 'save', 'patrol', 'health', 'menu'],
                    settings=dict(levels=2, coins=3, lives=4, checkpoint_at=2), missing=[])
        order = 'Build two levels with three keys, a door, four lives, a patrol and a menu. Save at the checkpoint on the second platform.'
        game = gameblocks.compile_plan(json.dumps(good), order)
        self.assertEqual((game.pickup, game.coins, game.door, game.saving, game.checkpoint, game.lives, game.guards),
                         ('key', 3, True, True, 1, 4, 1))
        for bad in [dict(good, mode='../project'), dict(good, code='pass'), dict(good, blocks=['script']),
                    dict(good, settings=dict(coins=7)), dict(good, settings=dict(lives=True)),
                    dict(good, settings=dict(levels=60)), dict(good, missing=['multiplayer']),
                    dict(good, blocks=['shop']), dict(good, mode='snake'), dict(good, blocks=['coins','keys'])]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                gameblocks.compile_plan(json.dumps(bad), order)
        self.assertFalse(gameblocks.compile_plan(json.dumps(dict(mode='trail', blocks=[], settings={}, missing=[])),
                                                 'Make a platformer').saving)
        self.assertTrue(isinstance(game, Game))

    def test_unknown_game_only_plans_the_direct_order_then_asks(self):
        text = 'Build a playable platform game with a shop that sells an extra life'
        step = self.order(text)
        seen = []
        def ask(prompt, before):
            before()
            seen.append(prompt)
            return dict(final=json.dumps(dict(mode='trail', blocks=['shop'], settings={}, missing=[])))
        self.host.brain = lambda kind, whose: Box(ask=ask)
        self.host.forget = lambda *args, **kwargs: None
        with self.assertRaises(pc.Trouble):
            self.part.serve(dict(step), self.window)
        self.assertFalse(seen)
        with self.assertRaises(pc.Declined):
            self.part.serve(step, self.window)
        self.assertEqual(len(seen), 1)
        self.assertIn(text, seen[0])
        self.assertNotIn(str(self.root), seen[0])
        self.assertIn('shop', self.cards[0][1])
        self.assertEqual(list(self.root.iterdir()), [self.project])

    def test_patrol_rules_never_fall_through_to_add_node(self):
        from gamewish import request
        for text, expected in (
            ('Give me a patrol script where the enemy pauses for two seconds at each waypoint', dict(dwell=2, guards=1, timer=0)),
            ('Make a patrolling guard that chases the player within range', dict(chase=True)),
            ('Make a title screen with a high score label and play', dict(menu=True, best=True, coins=5)),
        ):
            with self.subTest(text=text):
                step = self.order(text)
                self.assertFalse(step.wish.missing, step.wish)
                self.assertEqual({k: getattr(step.wish.game, k) for k in expected}, expected)
        for text in ('Make a menu with a high score list saved between games',
                     'Build a maze with a guard that chases the player within range',
                     'Add a patrol script that pauses for twenty seconds at each waypoint'):
            wish = request(text)
            self.assertTrue(wish and wish.missing, text)
        self.assertIsNone(request('Add a patrol script where the guard uploads a file'))
        self.assertIsNone(request('Make a script called patrol'))

    def test_play_failure_stops_after_three_different_layouts(self):
        attempts = []
        def fall(exe, root, name, game, check):
            attempts.append((root / name / 'Level1.tscn').read_text('utf8'))
            return 'fall'
        self.host.approve = lambda *_: True
        with patch('gamebuild.play', side_effect=fall), self.assertRaisesRegex(pc.Trouble, 'fall'):
            self.part.serve(self.order('Build a platformer with coins'), self.window)
        self.assertEqual(len(set(attempts)), 3)
        self.assertEqual(list(self.root.iterdir()), [self.project])
        self.assertFalse(self.host.terppilot.past.done)

    def test_stop_or_a_user_file_arriving_during_play(self):
        def user_file(exe, root, name, game, check):
            folder = self.root / name
            folder.mkdir()
            (folder / 'Main.tscn').write_text('mine', 'utf8')
            return ''
        self.host.approve = lambda *_: True
        with patch('gamebuild.play', side_effect=user_file), self.assertRaises(pc.Trouble):
            self.part.serve(self.order('Build a platformer with coins'), self.window)
        with patch('gamebuild.play', side_effect=lambda *_: self.part.stop() or ''), self.assertRaises(pc.Trouble):
            self.part.serve(self.order('Build a platformer with coins'), self.window)
        self.assertEqual((self.root / 'Sunpost/Main.tscn').read_text(), 'mine')
        self.assertEqual(len(list(self.root.iterdir())), 2)
        self.assertFalse(self.host.terppilot.past.done)

    def test_each_verified_part_can_be_named_and_undone_without_erasing_edits(self):
        self.host.approve = lambda *_: True
        self.host.terppilot.past.begin()
        with patch('gamebuild.play', side_effect=['', '', 'Godot stopped']), self.assertRaisesRegex(pc.Trouble, 'Not finished'):
            self.part.serve(self.order('Build a platformer with a patrol and a main menu'), self.window)
        entries = engine.files(self.root)
        self.assertEqual(engine.find('sunpost patrol scene', entries)[0][1], 'SunpostPatrol/SunpostPatrol.tscn')
        self.assertFalse((self.root / 'SunpostMenu').exists())
        deeds = self.host.terppilot.past.done
        self.assertEqual(len(deeds), 2)
        edited = self.root / 'SunpostPatrol' / 'patrol.gd'
        edited.write_text('my change', 'utf8')
        with self.assertRaises(undo.Left):
            deeds[-1].back()
        self.assertEqual(edited.read_text(), 'my change')

    def test_nonempty_picture_and_claim_are_not_proof(self):
        from PIL import Image
        import gamebuild
        from gamewish import Game
        path = self.root / 'proof.json'
        proof = dict(events=['pause', 'resume click', 'death', 'retry', 'restart', 'finish'], levels=1, score=2)
        path.write_text(json.dumps(proof))
        for name in ('start', 'moving', 'finish'):
            Image.new('RGB', (960, 540), '#232a3e').save(self.root / (name + '.png'))
        game = Game(coins=2)
        self.assertIn('picture', gamebuild.inspect(self.root, game))
        proof['score'] = 1
        path.write_text(json.dumps(proof))
        self.assertEqual(gamebuild.inspect(self.root, game), 'play-through')


if __name__ == '__main__':
    unittest.main()
