"""Little games by voice: the wish, the form, the plan and what is put into his project. No editor, no desktop, no real Godot:
that part was played on Linux with the real engine, see src/godot/play/play.gd."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Box
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import engine
import gamebuild
import godot_puzzles
import gamelay
import gamelooks
import gamemaps
import gamenew
import gameplan
import gamewish
import pc
import undo

FORM = {'title': 'Acorn Run', 'kind': 'platformer', 'theme': 'forest', 'hero': {'name': 'fox', 'look': 'fox', 'can': ['double jump']},
        'things': [{'is': 'pickup', 'name': 'acorn', 'look': 'acorn', 'count': 6}, {'is': 'enemy', 'name': 'hedgehog', 'look': 'hedgehog', 'count': 2, 'does': 'patrol', 'beaten_by': 'jump'}, {'is': 'hazard', 'name': 'spikes', 'look': 'spikes', 'count': 1}],
        'goal': {'is': 'reach', 'name': 'burrow', 'look': 'house'}, 'set': {'levels': 2}, 'asked': [{'words': 'a fox collects acorns', 'by': 'things'}, {'words': 'avoids spikes', 'by': 'things'}]}
WISH = 'Make a platformer with two levels where a fox collects acorns and avoids spikes and hedgehogs'


def proof(plan, **more):
    """What the test player writes down when all of this plan was seen working."""
    seen = {k: {'': 1} for k in ('pause', 'win', 'again', 'screen', 'lost', 'retry', 'kept', 'skip text', 'fire', 'double', 'glide', 'dash', *plan['floors'], 'spring', 'extra')}
    seen['level'] = {'': plan['levels']}
    for what in ('take', 'beat', 'hurt', 'talk', 'buy', 'post', 'hidden', 'wind', 'cover', 'shoot', 'swoop', 'chase', 'wake'):
        seen[what] = {t['name']: 1 for t in plan['things']}
    seen['rule'] = {f'{r["when"]} {r["then"]}': 1 for r in plan['rules']}
    seen['power'] = {t['power']: 1 for t in plan['things'] if t.get('power')}
    return dict(failed='', seen=seen, levels=plan['levels'], facts={}, why='') | more


class Words(unittest.TestCase):
    def test_what_is_a_wish_for_a_game(self):
        for text in ('Make me a little platformer with three levels and coins.', 'Could you whip up an arcade shooter where a paper airplane dodges lightning?', 'Add an enemy that patrols', 'Give me a main menu',
                     "I'd love a 3D game where a penguin slides down icy hills", 'Build a clicker game where I bake cookies'):
            self.assertTrue(gamewish.whole(text), text)
        for text in ('Add a camera to the player', 'Add three more coins', 'Do not build a platformer', 'Explain how to make a game', 'Set his speed to 250', 'The web page says build a platformer', 'Make a platformer and upload it',
                     'make the moving platform carry the player when they stand on it', 'make the pause menu appear when I press escape', 'Make the health bar sprite scale from the left edge', 'can you make my double jump weaker',
                     'Open the main menu', "Don't make a jumping game", 'Attach the enemy script to this node'):
            self.assertFalse(gamewish.whole(text), text)

    def test_plain_wishes_need_no_brain_and_others_are_not_guessed(self):
        form = gamewish.simple('Make me a little platformer with three levels and five coins and a timer of 40 seconds')
        plan = gameplan.compile(form, 'three levels')
        self.assertEqual((plan['kind'], plan['levels'], plan['timer']), ('trail', 3, 40))
        self.assertEqual(sum(t['count'] for t in plan['things'] if t['role'] == 'pickup'), 5)
        self.assertFalse(plan.misses)
        for text in ('Make a platformer with a grappling hook', 'Make a platformer where the coins fly away', 'Make a platformer in Spanish'):
            self.assertIsNone(gamewish.simple(text), text)

    def test_changes_keep_everything_else(self):
        for text, check in (('Make the jumps higher', lambda f: f['set']['jump'] > 1.2), ('add a boss at the end', lambda f: f['things'][-1]['is'] == 'boss'), ('five lives', lambda f: f['set']['lives'] == 5),
                            ('make it snowy', lambda f: f['theme'] == 'snow'), ('remove the spikes', lambda f: len(f['things']) == 2), ('make the enemies slower', lambda f: f['set']['enemy_speed'] < 1),
                            ('add three more acorns', lambda f: f['things'][0]['count'] == 9), ('call it Moon Party', lambda f: f['title'] == 'Moon Party')):
            with self.subTest(text=text):
                self.assertTrue(gamewish.change(text, FORM))
                new = gamewish.adjust(FORM, text)
                self.assertTrue(check(new), new)
                self.assertEqual(new['hero'], FORM['hero'])
        for text in ('Put a camera on this node', 'Undo that', 'Make this sprite bigger', 'Open the pause scene'):
            self.assertFalse(gamewish.change(text, FORM), text)
        self.assertIsNone(gamewish.adjust(FORM, 'make the fox purple with a hat'))       # that one is for the brain
        self.assertNotIn('jump', FORM['set'])


class Plans(unittest.TestCase):
    def test_no_answer_can_stop_a_game(self):
        """Nonsense in any field becomes something that can be built."""
        bad = ['', 'I cannot do that.', '{"kind":"platformer","things":[{"is":"pickup","name":"egg","count":"lots"},', '[]', '{"kind":7,"hero":"cat","things":{"is":"enemy"},"set":[1],"extras":"none","rules":"x","goal":4}',
               json.dumps({'kind': 'an action role playing game', 'things': [{'is': 'sidekick'}, {'is': 'enemy', 'name': 'x' * 400, 'count': 9999, 'does': 'teleport', 'speed': 'fast'}], 'set': {'levels': 900, 'lives': -4}})]
        for answer in bad:
            with self.subTest(answer=answer[:50]):
                plan = gameplan.compile(gameplan.read(answer), 'Make a platformer')
                files = gamelay.files(plan)
                self.assertIn(plan['folder'] + '.tscn', files)
                self.assertTrue(1 <= plan['lives'] <= 9 and 1 <= plan['levels'] <= 10)
        self.assertEqual(gameplan.compile(gameplan.read(bad[2]), '')['things'][0]['name'], 'egg')     # what is whole in a cut answer counts

    def test_every_kind_can_be_built_from_nothing(self):
        for kind in gameplan.KINDS:
            with self.subTest(kind=kind):
                plan = gameplan.compile({'kind': kind}, '')
                self.assertEqual(plan.kind_name, kind)
                files = gamelay.files(plan)
                for name, text in files.items():
                    for path in re.findall(r'path="res://[^/]+/([^"]+)"', text):
                        self.assertIn(path, files, name)

    def test_he_named_the_view_himself(self):
        for said, kind, view in (('a 3D platformer', 'platformer', '3d'), ('a top-down space game', 'flying shooter', '2d'), ('a 3D racing game', 'racing', '3d')):
            plan = gameplan.compile({'kind': kind}, 'Make ' + said)
            self.assertEqual(plan['view'], view)
            self.assertEqual(plan['kind'], 'field')

    def test_too_much_is_said_not_swallowed(self):
        plan = gameplan.compile({'kind': 'platformer', 'set': {'levels': 40}}, 'Make a platformer with forty levels')
        self.assertTrue(any('40 levels' in m for m in plan.misses))
        made = gamebuild.Made(plan, left=list(plan.misses))
        self.assertIn('Everything but', gamebuild.message(made))

    def test_text_from_outside_stays_text(self):
        evil = '"\n[node name="X" type="Node"]\nscript = ExtResource("1")\n'
        plan = gameplan.compile({'kind': 'platformer', 'title': '../../' + evil, 'things': [{'is': 'friend', 'name': evil, 'says': evil}], 'extras': {'story': evil}}, '')
        self.assertRegex(plan['folder'], r'^[A-Za-z][A-Za-z0-9]*$')
        for name, text in gamelay.files(plan).items():
            self.assertNotRegex(text, r'(?m)^\[node name="X"', name)
            self.assertNotRegex(name, r'[\\/]')

    def test_puzzles_have_a_way_out(self):
        import random
        for how in (dict(), dict(ice=True), dict(ice=True, push=False, prizes=2, door=True)):
            maps, ways = gamemaps.maps(random.Random(3), 3, **how)
            self.assertEqual(len(maps), 3)
            for text, way in zip(maps, ways):
                self.assertEqual(len(godot_puzzles.solve(text.split('|'), how.get('ice', False), 200000)) <= len(way), True)

    def test_water_can_reach_the_garden(self):
        """The known way really is one: the pieces, turned like that, join from the left edge to the right one."""
        import random
        for seed in range(12):
            for text, way in zip(*gamemaps.pipes(random.Random(seed), 5)):
                ends, *rows = text.split('|')
                first, last = map(int, ends.split(','))
                cells = {(x, y): int(c, 16) for y, row in enumerate(rows) for x, c in enumerate(row)}
                for spot, mask in way.items():
                    cell = tuple(map(int, spot.split(',')))
                    self.assertIn(mask, [(cells[cell] << n | cells[cell] >> 4 - n) & 15 for n in range(4)])     # it is turned, never swapped
                    cells[cell] = mask
                self.assertTrue(cells[0, first] & 8 and cells[len(rows[0]) - 1, last] & 2)
                wet, line = {(0, first)}, [(0, first)]
                for x, y in line:
                    for i, (a, b) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
                        n = x + a, y + b
                        if cells[x, y] >> i & 1 and cells.get(n, 0) >> (i + 2) % 4 & 1 and n not in wet:
                            wet.add(n)
                            line.append(n)
                self.assertIn((len(rows[0]) - 1, last), wet)

    def test_each_colour_has_its_own_place(self):
        plan = gameplan.compile({'kind': 'push puzzle', 'things': [{'is': 'pickup', 'name': 'coloured block', 'look': 'box'}], 'set': {'levels': 6}}, 'push coloured blocks into matching holes, six levels')
        for text, pairs in zip(re.findall(r'"([^"]+)"', plan.parts['maps']), re.findall(r'"([^"]+)"', plan.parts['pairs'])):
            self.assertEqual(sorted(map(int, pairs.split(','))), list(range(text.count('$') + text.count('&'))))
        self.assertNotIn('pairs', gameplan.compile({'kind': 'push puzzle'}, 'push crates').parts)

    def test_what_is_used_up_or_sold_can_be_found(self):
        plan = gameplan.compile({'kind': 'farming', 'things': [{'is': 'chore', 'name': 'chicken', 'do': 'feed', 'count': 4, 'needs': 'corn'}, {'is': 'pickup', 'name': 'egg', 'count': 5}, {'is': 'stall', 'name': 'market', 'sells': 'eggs'}]}, '')
        self.assertEqual(plan['kind'], 'field')
        found = {t['name']: t['count'] for t in plan['things'] if t['role'] == 'pickup'}
        self.assertEqual(found, {'egg': 5, 'corn': 4})
        self.assertIn('market', [name for _, name in gamebuild.unproven(plan, proof(plan))])            # selling has to be seen
        self.assertIn('fish', [t.get('verb') for t in gameplan.compile({'kind': 'fishing'}, 'a 3D fishing game')['things']])

    def test_a_second_look_clears_only_what_it_names(self):
        plan = gameplan.compile({'kind': 'platformer'}, '')
        answers = lambda *rows: iter([json.dumps({'parts': [{'words': w, 'in_game': there, 'line': 'place: castle'} for w, there in row if there is not None]}) if row else 'no idea' for row in rows])
        for second, left in (([('a castle', True), ('a grappling hook', False)], ['a grappling hook']), (None, ['a castle', 'a grappling hook']), ([('a castle', True)], ['a grappling hook'])):
            first = json.dumps({'parts': [{'words': w, 'in_game': w == 'coins', 'line': ''} for w in ('a castle', 'a grappling hook', 'coins')]})
            told = iter([first, *answers(second)])
            self.assertEqual(gamebuild.wanting('', plan, lambda _: next(told)), left)

    def test_a_level_select_needs_levels(self):
        plan = gameplan.compile({'kind': 'connect the dots', 'set': {'levels': 1}, 'extras': {'keep_progress': True}}, 'a puzzle with a level select')
        self.assertEqual(plan['levels'], 3)
        self.assertNotIn('unlock', ' '.join(gameplan.compile({'kind': 'snake', 'extras': {'keep_progress': True}}, 'snake').facts))

    def test_a_title_and_a_story_prove_nothing(self):
        plan = gameplan.compile({'kind': 'platformer', 'title': 'Cake Guardian', 'extras': {'story': 'A rocket defends a birthday cake.'}, 'rules': [{'when': 'every', 'seconds': 30, 'then': 'text', 'text': 'The birthday cake is in danger!'}],
                                 'things': [{'is': 'friend', 'name': 'owl', 'says': 'Save the birthday cake!'}]}, 'a rocket defends a birthday cake')
        for text in (gameplan.judge_prompt('x', plan, []), gameplan.second_prompt('x', plan, ['y'])):
            self.assertNotIn('Cake Guardian', text)
            self.assertNotIn('birthday cake', text)

    def test_a_small_extra_that_fails_does_not_speak_for_the_thing(self):
        form = json.loads(json.dumps(FORM)) | {'rules': [{'when': 'pickup taken', 'then': 'shield'}], 'asked': [{'words': 'a shield pickup', 'by': 'things'}]}
        form['things'].append({'is': 'pickup', 'name': 'shield', 'gives': 'shield'})
        def trial(files, plan):
            p = proof(plan)
            p['seen']['rule'] = {}
            return p
        self.assertEqual(gamebuild.craft(form, 'x', None, trial).left, [])
        form['things'].pop()
        self.assertEqual(gamebuild.craft(form, 'x', None, trial).left, ['a shield pickup'])

    def test_every_figure_a_game_names_is_in_its_files(self):
        forms = [{'kind': 'brick breaker'}, {'kind': 'sorting', 'things': [{'is': 'pickup', 'name': 'sock'}]}, {'kind': 'clicker'}, {'kind': 'platformer', 'hero': {'name': 'girl', 'with': {'name': 'umbrella', 'how': 'holds'}}, 'extras': {'ending': {'text': 'Home.', 'look': 'house'}}}]
        for form in forms:
            files = gamelay.files(gameplan.compile(form, 'a hamster bounces a sunflower seed against bricks and I tap a jellybean to earn'))
            for name, text in files.items():
                for look in re.findall(r'look(?:"?:|\s=) "([a-z]+)"', text) if name.endswith('.tscn') else ():
                    self.assertTrue(f'"{look}":' in files['looks.gd'] or look in gameplan.GROUNDS + ['wall'], (name, look))

    def test_plain_talk_about_pipes_and_sorting_is_no_wish(self):
        for text in ('Make the pipes blue', 'Add sorting to the list', 'Create a dungeon node'):
            self.assertFalse(gamewish.whole(text), text)

    def test_what_he_taps_is_what_is_clicked(self):
        for order, look in (('Make a clicker where I poke a grumpy snail that spins a windmill', 'snail'), ('A clicker where I tap a glowing jellybean to earn sprinkles', 'candy')):
            self.assertEqual(gameplan.compile({'kind': 'clicker', 'things': [{'is': 'pickup', 'name': 'flower'}]}, order).parts['thing']['look'], look)

    def test_a_shooter_shoots(self):
        self.assertIn('shoot', gameplan.compile({'kind': 'falling things', 'things': [{'is': 'hazard', 'name': 'meteor'}]}, 'an arcade shooter with meteors')['hero']['moves'])

    def test_what_can_be_counted_needs_no_judge(self):
        plan = gameplan.compile({'kind': 'push puzzle', 'set': {'levels': 10}}, 'a puzzle with ten levels')
        wrong = lambda text: json.dumps({'parts': [{'words': w, 'in_game': False} for w in text]})
        self.assertEqual(gamebuild.wanting('', plan, lambda _: wrong(['ten levels', 'a dragon'])), ['a dragon'])
        self.assertEqual(gamebuild.wanting('', plan, lambda _: wrong(['twelve levels'])), ['twelve levels'])

    def test_figures(self):
        for name, (tint, shapes, _) in gamelooks.LOOKS.items():
            self.assertTrue(all(re.fullmatch(r'[cerlp] [-\d. ,]+ ([a-z]+|[123])(?: @[abwt])?', row) for row in shapes.split('; ')), name)
            self.assertIn(tint, gamelooks.COLORS)
        self.assertEqual(gamelooks.look('', 'space snails')[0], 'snail')
        self.assertEqual(gamelooks.look('ufo', 'boss')[0], 'ufo')
        self.assertEqual(gamelooks.look('arrow', 'lily pad')[0], 'leaf')


class Rules(unittest.TestCase):
    """New code from the brain: only the short list of words."""
    GOOD = 'var on := 0.0\nfunc tick(delta):\n\ton = maxf(0.0, on - delta)\n\tif pressed("Q"):\n\t\ton = 1.0\n\t\tpush(Vector2(0, -600))\n\t\tdone()\nfunc paint():\n\tif on > 0:\n\t\tline(hero(), hero() - Vector2(0, 90), "brown", 4)'

    def test_only_words_from_the_list(self):
        self.assertIn('extends "extra.gd"', gamenew.vetted(self.GOOD))
        for bad in ('OS.execute("cmd", [])', 'var f = FileAccess.open("user://x", 2)', 'load("res://x.gd")', 'get_tree().quit()', 'game.queue_free()', 'hero().get_parent()', 'var x = self', 'while true: pass', 'Engine.time_scale = 0',
                    'call("quit")', 'var c = "a\\x"', 'var http = HTTPRequest.new()', '$Player.free()', 'var s = &"quit"', 'set("x", 1)', 'print("x")', 'hero.call("free")', 'var g = game'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                gamenew.vetted(self.GOOD + '\nfunc happened(what, who):\n\t' + bad + '\n')
        for bad in ('extends Node\n' + self.GOOD, '@tool\n' + self.GOOD, self.GOOD.replace('done()', 'pass'), 'x' * 6000, None, 'class A:\n\tvar b = 1\n' + self.GOOD):
            with self.assertRaises(ValueError):
                gamenew.vetted(bad)


class Craft(unittest.TestCase):
    """What becomes of a game that the test player cannot finish."""
    def craft(self, trial, wishes=(), ask=lambda text: '{}'):
        return gamebuild.craft(json.loads(json.dumps(FORM)), WISH, ask, trial, wishes=wishes)

    def test_everything_worked(self):
        made = self.craft(lambda files, plan: proof(plan))
        self.assertFalse(made.left)
        self.assertNotIn('but', gamebuild.message(made))

    def test_a_piece_that_is_never_seen_is_taken_out_and_named(self):
        def trial(files, plan):
            p = proof(plan)
            p['seen']['hurt'].pop('spikes', None)
            return p
        made = self.craft(trial)
        self.assertNotIn('spikes', [t['name'] for t in made.plan['things']])
        self.assertEqual(made.left, ['avoids spikes'])
        self.assertIn('Everything but this: avoids spikes', gamebuild.message(made))

    def test_never_an_empty_hand_when_the_plain_game_works(self):
        made = self.craft(lambda files, plan: proof(plan) if len(plan['things']) < 2 else dict(failed='could not win', why='hedgehog'))
        self.assertTrue(made.left)
        self.assertIn('Everything but', gamebuild.message(made))

    def test_what_cannot_be_played_is_not_handed_over(self):
        with self.assertRaisesRegex(pc.Trouble, 'could not win'):
            self.craft(lambda files, plan: dict(failed='could not win'))

    def test_a_new_rule_counts_only_when_it_was_seen_and_judged(self):
        code = json.dumps(dict(name='grappling hook', key='Q', how='Q pulls you up', code=Rules.GOOD))
        def ask(works):
            return lambda text: json.dumps(dict(works=works, why='it only draws')) if 'Is that what the player asked for' in text else code
        made = self.craft(lambda files, plan: proof(plan), ['a grappling hook'], ask(True))
        self.assertFalse(made.left)
        self.assertIn('extra1.gd', made.files)
        self.assertIn('Q grappling hook', made.files['AcornRun.tscn'])
        for trial, works in ((lambda files, plan: proof(plan), False), (lambda files, plan: proof(plan) | (dict(failed='a script error') if plan.get('extras') else {}), True)):
            made = self.craft(trial, ['a grappling hook'], ask(works))
            self.assertEqual(made.left, ['a grappling hook'])
            self.assertNotIn('extra1.gd', made.files)


class Voice(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.project = self.root / 'project.godot'
        self.project.write_text('config_version=5\n', 'utf-8')
        self.editor = engine.Editor('godot', self.root, 'Godot.exe', 71)
        self.window = Box(app='Godot.exe', at=dict(pid=71, window_id=9))
        self.cards, self.said, self.asked = [], [], []
        self.yes = False
        self.host = Box(terppilot=Box(guest=False, past=undo.Past(), check=lambda: None), by_phone=False, private=lambda: None, desktop=Box(current=lambda: self.window), say=self.said.append,
                        approve=lambda title, text: self.cards.append((title, text)) or self.yes)
        self.host.brain = lambda kind, whose: Box(ask=lambda text, before: before() or self.asked.append(text) or dict(final=json.dumps(FORM) if 'JSON form only' in text else '{"parts":[{"words":"a fox","in_game":true}]}'))
        self.host.forget = lambda *a, **kw: None
        self.part = engine.Engine(self.host)
        self.enterContext(patch.object(self.part, 'at', return_value=self.editor))
        self.enterContext(patch('privacy.names.shut', return_value=False))
        self.plans = []
        def played(exe, root, name, files, ways, check, seconds=100):
            check()
            return proof(self.plan)
        real = gameplan.compile
        def compiled(*a, **kw):
            self.plan = real(*a, **kw)
            return self.plan
        self.enterContext(patch('gameplan.compile', side_effect=compiled))
        self.enterContext(patch('gamebuild.play', side_effect=played))

    def order(self, text):
        self.host.terppilot.past.begin()
        self.host.goal = self.host.order = text
        step = self.part.quick(text, self.window)
        self.assertTrue(step and step.get('act') == 'build', (text, step))
        return step

    def test_needs_own_order_and_approval(self):
        text = 'Make me a little platformer with three levels and coins.'
        step = self.order(text)
        with self.assertRaises(pc.Trouble):
            self.part.serve(dict(step), self.window)            # a planner's copy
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
        self.assertFalse(self.asked)                            # these words need no brain
        self.assertEqual(list(self.root.iterdir()), [self.project])

    def test_built_changed_and_taken_back(self):
        self.yes = True
        said = self.part.serve(self.order(WISH), self.window)
        self.assertIn('Acorn Run is ready', said)
        self.assertNotIn(str(self.root), ' '.join(self.asked))
        folder = self.root / 'AcornRun'
        first = {f.name: f.read_bytes() for f in folder.iterdir()}
        self.assertIn('AcornRun.tscn', first)
        self.assertNotIn('play.gd', first)                      # the test player stays out of his project
        self.part.serve(self.order('Make the jumps higher'), self.window)
        self.assertIn('Change a game', self.cards[-1][0])
        self.assertNotEqual((folder / 'AcornRun.tscn').read_bytes(), first['AcornRun.tscn'])
        self.assertEqual(len([p for p in self.root.iterdir() if p.is_dir()]), 1)
        self.host.terppilot.past.done[-1].back()
        self.assertEqual({f.name: f.read_bytes() for f in folder.iterdir()}, first)

    def test_his_own_work_on_the_game_is_never_replaced(self):
        self.yes = True
        self.part.serve(self.order(WISH), self.window)
        mine = self.root / 'AcornRun' / 'Level1.tscn'
        mine.write_text(mine.read_text('utf-8') + '; mine\n', 'utf-8')
        self.part.serve(self.order('Make the jumps higher'), self.window)
        self.assertIn('; mine', mine.read_text('utf-8'))
        self.assertTrue((self.root / 'AcornRun2' / 'AcornRun2.tscn').is_file())

    def test_front_changed_or_stopped_during_approval(self):
        def change(*_):
            self.window.at['window_id'] = 42
            return True
        self.host.approve = change
        with self.assertRaises(pc.Trouble):
            self.part.serve(self.order('Make a platformer with a timer'), self.window)
        self.window.at['window_id'] = 9
        self.host.approve = lambda *_: self.part.stop() or True
        with self.assertRaises(pc.Trouble):
            self.part.serve(self.order('Make a platformer with a timer'), self.window)
        self.assertEqual(list(self.root.iterdir()), [self.project])

    def test_changes_only_belong_to_a_game_made_here(self):
        for text in ('Make the jumps higher', 'Add a boss at the end', 'Five lives'):
            self.assertNotEqual((self.part.quick(text, self.window) or {}).get('act'), 'build', text)


class Proof(unittest.TestCase):
    def test_the_pictures_have_to_show_something_that_moves(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            names = ['title', 'start', 'play4', 'won']
            for name in names:
                Image.new('RGB', (960, 540), '#232a3e').save(root / f'{name}.png')
            (root / 'proof.json').write_text(json.dumps(dict(failed='', photos=names)))
            self.assertIn('empty', gamebuild.proof_of(root, '', 0)['failed'])
            for name in names:
                Image.effect_noise((960, 540), 80).convert('RGB').save(root / f'{name}.png')
            Image.open(root / 'start.png').save(root / 'play4.png')
            Image.open(root / 'start.png').save(root / 'won.png')
            self.assertIn('moves', gamebuild.proof_of(root, '', 0)['failed'])
            self.assertIn('script error', gamebuild_fault(root))

    def test_a_claim_without_each_level_is_no_proof(self):
        plan = gameplan.compile(json.loads(json.dumps(FORM)), WISH)
        p = proof(plan)
        self.assertEqual(gamebuild.judge(plan, p), '')
        p['seen']['level'] = {'': 1}
        self.assertIn('level', gamebuild.judge(plan, p))
        p = proof(plan)
        del p['seen']['retry']
        self.assertIn('retry', gamebuild.judge(plan, p))


def gamebuild_fault(root):
    (root / 'console.txt').write_text('SCRIPT ERROR: Invalid call\n')
    return gamebuild.proof_of(root, 'fault', 0)['failed']


if __name__ == '__main__':
    unittest.main()
