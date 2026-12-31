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
import gameseen
import gamesure
import gamewish
import pc
import undo

FORM = {'title': 'Acorn Run', 'kind': 'platformer', 'theme': 'forest', 'hero': {'name': 'fox', 'look': 'fox', 'can': ['double jump']},
        'things': [{'is': 'pickup', 'name': 'acorn', 'look': 'acorn', 'count': 6}, {'is': 'enemy', 'name': 'hedgehog', 'look': 'hedgehog', 'count': 2, 'does': 'patrol', 'beaten_by': 'jump'}, {'is': 'hazard', 'name': 'spikes', 'look': 'spikes', 'count': 1}],
        'goal': {'is': 'reach', 'name': 'burrow', 'look': 'house'}, 'set': {'levels': 2}, 'asked': [{'words': 'a fox collects acorns', 'by': 'things'}, {'words': 'avoids spikes', 'by': 'things'}]}
WISH = 'Make a platformer with two levels where a fox collects acorns and avoids spikes and hedgehogs'


def proof(plan, **more):
    """What the test player writes down when all of this plan was seen working."""
    seen = {k: {'': 1} for k in ('pause', 'win', 'again', 'screen', 'lost', 'retry', 'kept', 'skip text', 'fire', 'double', 'glide', 'dash', *plan['floors'], 'spring', 'extra', 'tide', 'ghost', 'town')}
    seen['level'] = {'': plan['levels']}
    for what in ('take', 'beat', 'hurt', 'talk', 'buy', 'post', 'hidden', 'wind', 'cover', 'shoot', 'swoop', 'chase', 'wake', 'roam', 'pal'):
        seen[what] = {t['name']: 1 for t in plan['things']}
    seen['rule'] = {f'{r["when"]} {r["then"]}': 1 for r in plan['rules']}
    seen['power'] = {t['power']: 1 for t in plan['things'] if t.get('power')}
    return dict(failed='', seen=seen, levels=plan['levels'], facts={}, why='') | more


def reader(text, no=(), other='{}'):
    """A second reader who finds everything in line 2, but for the things named here."""
    if 'What the person named:' not in text:
        return other
    rows = re.findall(r'(?m)^(\d+)\. (.+)$', text.split('What the person named:')[1].split('For each of these')[0])
    return json.dumps({'seen': [dict(n=int(n), line=2, shows='it did so', does=True, verdict='no' if any(x in words for x in no) else 'yes') for n, words in rows]})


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

    def test_soccer_is_played_on_a_pitch(self):
        # Before there was a pitch it became a walk round a meadow with a penguin
        said = 'Make a top-down soccer game where a penguin dribbles past goalie seals, with a 60 second match clock, first to 4 goals'
        plan = gameplan.compile({'kind': 'top-down', 'hero': {'name': 'penguin', 'look': 'penguin'}, 'things': [{'is': 'enemy', 'name': 'goalie seal', 'look': 'seal'}], 'set': {'timer': 60}}, said)
        self.assertEqual((plan.kind_name, plan.parts['need'], plan.parts['keeper']['look'], plan['timer']), ('soccer', 4, 'seal', 80))
        self.assertIn('kick.gd', gamelay.files(plan))
        for other in ('Make a quiz about football', 'Make a 3D maze with a football', 'make an endless runner with a football player'):
            self.assertNotEqual(gameplan.compile({'kind': 'quiz' if 'quiz' in other else '3D maze' if 'maze' in other else 'auto runner'}, other).kind_name, 'soccer', other)

    def test_he_named_the_view_himself(self):
        for said, kind, view in (('a 3D platformer', 'platformer', '3d'), ('a top-down space game', 'flying shooter', '2d'), ('a 3D racing game', 'racing', '3d')):
            plan = gameplan.compile({'kind': kind}, 'Make ' + said)
            self.assertEqual(plan['view'], view)
            self.assertEqual(plan['kind'], 'field')

    def test_too_much_is_said_not_swallowed(self):
        plan = gameplan.compile({'kind': 'platformer', 'set': {'levels': 40}}, 'Make a platformer with forty levels')
        self.assertTrue(any('40 levels' in m for m in plan.misses))
        made = gamebuild.Made(plan, left=list(plan.misses))
        self.assertRegex(gamebuild.message(made), 'Not in it: .*40 levels')
        self.assertNotIn('I won', gamebuild.message(made))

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
        self.assertEqual(gamebuild.craft(form, 'x', lambda text, picture=None: '', trial).left, [])
        form['things'].pop()
        self.assertEqual(gamebuild.craft(form, 'x', lambda text, picture=None: '', trial).left, ['a shield pickup'])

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


class Undoing(unittest.TestCase):
    def changed(self, more):
        """A changed game with something beside it: undo it, and say what is there then."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            path, old, backs = root / 'Fox', root / 'before' / 'Fox', []
            files = {'game.gd': 'extends Node\n', 'Fox.tscn': '[gd_scene]\n'}
            old.parent.mkdir()
            gamebuild.write(path, files)
            gamebuild.write(old, {'game.gd': 'extends Node2D\n'})
            (path / 'game.gd.uid').write_text('uid://c1x2y3\n')            # Godot's own
            for name, text in more.items():
                (path / name).parent.mkdir(parents=True, exist_ok=True)
                (path / name).write_text(text)
            host = Box(terppilot=Box(past=Box(add=lambda kind, what, back: backs.append(back))))
            gamebuild.swapped(host, path, files, old)
            try:
                backs[0]()
            except undo.Left:
                self.assertEqual({n: (path / n).read_text() for n in more}, more)
                return 'left'
            return (path / 'game.gd').read_text()

    def test_undo_takes_back_a_change_godot_only_numbered(self):
        self.assertEqual(self.changed({}), 'extends Node2D\n')

    def test_undo_never_takes_a_file_of_his_with_it(self):
        for more in ({'archives.import/notes.txt': 'my notes'}, {'art.png.import': '[remap]'}, {'player.gd.uid': 'uid://abc\n'}, {'game.gd.uid': 'remember: jump higher'}, {'Fox.tscn.uid': 'uid://abc\n'}):
            with self.subTest(more=more):
                self.assertEqual(self.changed(more), 'left')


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
    def craft(self, trial, wishes=(), ask=lambda text, picture=None: '{}'):
        return gamebuild.craft(json.loads(json.dumps(FORM)), WISH, ask, trial, wishes=wishes)

    def test_everything_worked(self):
        made = self.craft(lambda files, plan: proof(plan), ask=lambda text, picture=None: reader(text))
        self.assertFalse(made.left)
        said = gamebuild.message(made)
        self.assertIn('collect acorns', said)
        self.assertIn('avoid hedgehogs', said)
        self.assertIn('I won, lost and tried again.', said)
        self.assertNotIn('Not in it:', said)

    def test_a_piece_that_is_never_seen_is_taken_out_and_named(self):
        def trial(files, plan):
            p = proof(plan)
            p['seen']['hurt'].pop('spikes', None)
            return p
        made = self.craft(trial, ask=lambda text, picture=None: reader(text))        # even a reader who says yes to all of it
        self.assertNotIn('spikes', [t['name'] for t in made.plan['things']])
        self.assertEqual(made.left, ['avoids spikes'])
        self.assertIn('Not in it: spikes.', gamebuild.message(made))

    def test_what_his_words_bring_back_does_not_go_on_for_ever(self):
        """Shooting comes from his sentence, the test never sees a shot, and taking it out of the form changes nothing."""
        runs = []
        def trial(files, plan):
            runs.append(1)
            self.assertLess(len(runs), 20, 'it would never end')
            p = proof(plan)
            p['seen'].pop('fire')
            return p
        made = gamebuild.craft({'kind': 'top-down', 'things': [{'is': 'enemy', 'name': 'dot', 'beaten_by': 'nothing'}]}, 'a hero who shoots', lambda text, picture=None: reader(text), trial)
        self.assertEqual([w.state for w in made.wanted], ['no'])

    def test_never_an_empty_hand_when_the_plain_game_works(self):
        made = self.craft(lambda files, plan: proof(plan) if len(plan['things']) < 2 else dict(failed='could not win', why='hedgehog'))
        self.assertTrue(made.left)
        self.assertIn('Not in it', gamebuild.message(made))

    def test_what_cannot_be_played_is_not_handed_over(self):
        with self.assertRaisesRegex(pc.Trouble, 'could not win'):
            self.craft(lambda files, plan: dict(failed='could not win'))

    def test_a_new_rule_reports_its_own_play_not_the_writers_promises(self):
        code = json.dumps(dict(name='grappling hook', key='Q', how='Each jump rescues a duck', code=Rules.GOOD))
        def ask(text, picture=None):
            return '{"works":true}' if 'Is that what the player asked for' in text else reader(text, other=code)
        made = self.craft(lambda files, plan: proof(plan), ['a grappling hook'], ask)
        made.proof['seen']['extra'] = {'GrapplingHook': 1}
        made.left.append('rescue the ducks')
        made.wanted.append(gameseen.Want('ducks', 'ducks', gameseen.YES))
        said = gamebuild.message(made)
        self.assertNotIn('Each jump', said)
        self.assertIn('Not in it: rescue the ducks', said)
        self.assertIn('Q key', said)
        made.proof['seen']['extra'] = {'OtherRule': 1}
        self.assertNotIn('Q key', gamebuild.message(made))
        self.assertRegex(gamebuild.message(made), r'could not verify: [^.]*a grappling hook')

    def test_a_new_rule_counts_only_when_it_was_seen_and_judged(self):
        code = json.dumps(dict(name='grappling hook', key='Q', how='Q pulls you up', code=Rules.GOOD))
        def ask(works):
            return lambda text, picture=None: json.dumps(dict(works=works, why='it only draws')) if 'Is that what the player asked for' in text else reader(text, other=code)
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
        self.host.brain = lambda kind, whose: Box(ask=lambda text, before, picture=None: before() or self.asked.append(text) or dict(final=json.dumps(FORM) if 'JSON form only' in text else reader(text, other='{"parts":[{"words":"a fox","in_game":true}]}')))
        self.host.forget = lambda *a, **kw: None
        self.part = engine.Engine(self.host)
        self.enterContext(patch.object(self.part, 'at', return_value=self.editor))
        self.open = True
        self.enterContext(patch.object(self.part, 'still', side_effect=lambda e: self.open))
        self.enterContext(patch.object(self.part, 'games', return_value=[]))
        self.enterContext(patch('privacy.names.shut', return_value=False))
        self.plans = []
        def played(exe, root, name, files, ways, check, *, photos=False):
            check()
            return dict(sheet='pictures') if photos else proof(self.plan)
        real = gameplan.compile
        def compiled(*a, **kw):
            self.plan = real(*a, **kw)
            return self.plan
        self.enterContext(patch('gameplan.compile', side_effect=compiled))
        self.enterContext(patch('gamebuild.play', side_effect=played))
        self.ran = []
        self.enterContext(patch('gamebuild.started', side_effect=lambda owner, editor, path, helped, current: current() or self.ran.append(path) or True))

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
        self.assertIn('You can play Acorn Run', said)
        self.assertIn('in the folder AcornRun', said)
        self.assertEqual(self.ran, ['res://AcornRun/AcornRun.tscn'])        # one yes, and it runs in his editor
        self.assertEqual(len(self.cards), 1)
        self.assertIn('start it', self.cards[0][1])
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

    def test_two_stalled_players_leave_every_byte_alone(self):
        self.yes = True
        mine = self.root / 'Level1.tscn'
        mine.write_bytes(b'original\r\n')
        snapshot = lambda: {f.name: f.read_bytes() for f in self.root.iterdir() if f.is_file()}
        before = snapshot()
        for reason in (gamebuild.SLOW, 'Godot stopped', 'there is no proof'):
            with self.subTest(reason=reason), patch('gamebuild.play', return_value=dict(failed=reason)) as player:
                with self.assertRaisesRegex(pc.Trouble, 'nothing|alone|unchanged'):
                    self.part.serve(self.order(WISH), self.window)
                self.assertEqual(player.call_count, 2)
                self.assertFalse(self.ran)
                self.assertEqual(snapshot(), before)
                self.assertEqual(len(list(self.root.iterdir())), len(before))

    def test_stalled_pictures_do_not_lose_a_won_game(self):
        self.yes = True
        passes = []
        def play(exe, root, name, files, ways, check, *, photos=False):
            passes.append(photos)
            return dict(failed=gamebuild.SLOW) if photos else proof(self.plan)
        with patch('gamebuild.play', side_effect=play):
            said = self.part.serve(self.order(WISH), self.window)
        self.assertIn('pictures', said)
        self.assertNotIn('ready', said)
        self.assertIn('I won', said)
        self.assertEqual(passes, [False, True, True])
        self.assertEqual(self.ran, ['res://AcornRun/AcornRun.tscn'])
        self.assertTrue((self.root / 'AcornRun/AcornRun.tscn').is_file())

    def test_he_may_look_at_something_else_meanwhile(self):
        """Building takes a minute. Another window in front is no reason to throw the game away."""
        def elsewhere(*_):
            self.window = Box(app='chrome.exe', at=dict(pid=5, window_id=6))
            return True
        editor, self.host.approve = self.window, elsewhere
        self.assertIn('running', self.part.serve(self.order('Make a platformer with a timer'), editor))
        self.assertEqual(len(self.ran), 1)

    def test_a_model_that_goes_silent_costs_no_game(self):
        self.yes = True
        real = self.host.brain
        def silent(kind, whose):
            def ask(text, **kw):
                if 'JSON form only' in text:
                    return real(kind, whose).ask(text, **kw)
                raise RuntimeError('no connection')
            return Box(ask=ask)
        self.host.brain = silent
        said = self.part.serve(self.order(WISH), self.window)
        self.assertIn('You can play', said)
        self.assertLessEqual(said.count('Not sure'), 1)
        self.assertEqual(len(self.ran), 1)

    def test_a_refused_form_is_asked_for_in_another_way(self):
        """Never some other game: five plain questions, each of them alone, and then the truth."""
        self.yes = True
        order = 'Build an arcade shooter where a tiny spaceship dodges asteroids and grabs batteries'
        def brain(answers):
            asked = []
            def ask(text, before, picture=None):
                asked.append(text)
                return dict(final=next((a for key, a in answers.items() if key in text), "I'm not able to fill in that form. Send me the description."))
            self.host.brain = lambda kind, whose: Box(ask=ask)
            return asked
        five = '{"kind":"falling things","hero":"spaceship","goal":"batteries","danger":"asteroids","place":"space"}'
        asked = brain({'five questions': five})
        said = self.part.serve(self.order(order), self.window)
        self.assertIn('Spaceship', said)
        self.assertEqual((self.plan['kind'], self.plan['theme'], self.plan['hero']['look']), ('shower', 'space', 'spaceship'))
        self.assertIn('asteroid', str(self.plan.parts['kinds']))
        brain({'What kind of game': 'falling things', 'does the player control': 'A tiny spaceship.', 'collect, reach': 'batteries', 'dangerous': 'asteroids', 'take place': 'space'})
        self.part.serve(self.order(order), self.window)
        self.assertEqual((self.plan['kind'], self.plan['hero']['look']), ('shower', 'spaceship'))
        before, cards = sorted(self.root.iterdir()), len(self.cards)
        for answers in ({}, {'JSON form only': json.dumps({'kind': 'platformer', 'title': 'Acorn Run', 'hero': {'name': 'fox'}, 'things': [{'is': 'pickup', 'name': 'acorn'}]})}):
            brain(answers)
            with self.assertRaises(pc.Trouble) as no:
                self.part.serve(self.order(order), self.window)
            self.assertIn('built nothing', str(no.exception))
        self.assertEqual((sorted(self.root.iterdir()), len(self.cards)), (before, cards))

    def test_a_change_is_said_to_the_running_game(self):
        """The game is in front, not the editor, and it is the one he means, not the newest."""
        self.yes = True
        self.part.serve(self.order(WISH), self.window)
        self.part.serve(self.order('Make a platformer with a timer'), self.window)
        game = Box(app='Godot.exe', at=dict(pid=99, window_id=12))
        self.assertIsNone(gamebuild.spoken(self.part, 'Make the jumps higher', game))          # some game of his own runs
        with patch('gamebuild.playing', return_value=['AcornRun']):
            for text in ('Make the jumps higher', 'Give me three lives', 'Change the hero to a cat',
                         'Add a boss at the end', 'Actually, make the timer longer'):
                self.assertEqual(gamebuild.spoken(self.part, text, game).before[0], 'AcornRun', text)
            for text in ('Open Notepad', 'Set a timer for two minutes', 'What is 12 plus 7?',
                         'Show my downloads', 'Turn up the volume'):
                with self.subTest(text=text):
                    self.assertIsNone(gamebuild.spoken(self.part, text, game))

    def test_stopped_or_closed_during_approval(self):
        def close(*_):
            self.open = False
            return True
        self.host.approve = close
        with self.assertRaises(pc.Trouble):
            self.part.serve(self.order('Make a platformer with a timer'), self.window)
        self.open = True
        self.host.approve = lambda *_: self.part.stop() or True
        with self.assertRaises(pc.Trouble):
            self.part.serve(self.order('Make a platformer with a timer'), self.window)
        self.assertEqual(list(self.root.iterdir()), [self.project])

    def test_changes_only_belong_to_a_game_made_here(self):
        for text in ('Make the jumps higher', 'Add a boss at the end', 'Five lives'):
            self.assertNotEqual((self.part.quick(text, self.window) or {}).get('act'), 'build', text)


class Seen(unittest.TestCase):
    """What he named, and what the second reader may say about it."""
    LONG = 'Could you create a puzzle where I connect matching lanterns with paths, no lines may cross, plus a hint button and a level select?'

    def wants(self, order, *asked):
        return gameseen.wants(order, {'asked': [dict(zip(('words', 'name'), a if isinstance(a, tuple) else (a, ''))) for a in asked]})

    def test_nothing_he_named_is_lost(self):
        """What the form passes over is a want all the same, letter by letter from his sentence, and what he never said is none."""
        got = self.wants(self.LONG, 'no lines may cross', 'a dragon that spits fire')
        self.assertTrue(any('level select' in w.words for w in got), got)
        self.assertTrue(any('hint button' in w.words for w in got), got)
        self.assertTrue(any('lanterns' in w.words for w in got), got)
        for w in got:
            self.assertIn(w.words, self.LONG)
            self.assertIn(w.name.removesuffix(' ...'), w.words)
        self.assertNotIn('dragon', str(got))
        self.assertEqual([w.words for w in self.wants('Make me a little platformer with two levels and coins')], ['two levels', 'coins'])

    def test_a_yes_needs_something_behind_it(self):
        lines = ['the hero "fox"', '3.4 s: the hero jumped']
        def state(words, **row):
            return gameseen.verdicts(json.dumps({'seen': [dict(n=1, verdict='yes', does=True) | row]}), self.wants('Make a game where ' + words, words), 2, True, lines)[0].state
        self.assertEqual(state('the tide rises slowly', line=2), 'yes')
        for row in (dict(line=0), dict(line=3), dict(line='T1'), dict(line=None), dict(picture='B'), dict(picture='F')):       # writing on the screen, a line that is not there, a deed that only a picture shows
            self.assertEqual(state('the tide rises slowly', **row), 'open', row)
        self.assertEqual(state('rainy city', picture='B', does=False), 'yes')
        self.assertEqual(state('the tide rises slowly', verdict='no', line=2), 'no')
        self.assertEqual(gameseen.verdicts('I like it.', self.wants(self.LONG), 2, True)[0].state, 'open')

    def test_what_is_known_beats_what_the_reader_says(self):
        plan = gameplan.compile(json.loads(json.dumps(FORM)), WISH)
        look = lambda **more: {w.name: w.state for w in gameseen.look(WISH, gameseen.wants(WISH, FORM), plan, proof(plan), lambda text, picture=None: reader(text), **more)}
        self.assertEqual(set(look().values()), {'yes'})
        self.assertEqual([k for k, v in look(missing=['avoids spikes']).items() if v == 'no'], ['spikes'])
        # The two readers do not agree: somebody looks once more, and at that thing alone
        asked = []
        again = lambda text, picture=None: asked.append(text) or reader(text, no=('spikes',) if len(asked) > 1 else ())
        state = {w.name: w.state for w in gameseen.look(WISH, gameseen.wants(WISH, FORM), plan, proof(plan), again, doubted=['spikes'])}
        self.assertEqual([k for k, v in state.items() if v != 'yes'], ['spikes'])
        self.assertEqual(len(asked), 2)
        self.assertNotIn('1. a fox', asked[1])

    def test_what_never_happened_is_not_waved_through(self):
        """The reader says yes to all of it. A thing with a job of its own has to have done it, and the log knows."""
        plan = gameplan.compile({'kind': 'platformer', 'things': [{'is': 'pickup', 'name': 'teleporter', 'look': 'hole'}]}, 'x')
        for words, event in (('teleporters', None), ('checkpoints', 'post'), ('checkpoints', 'gate'), ('a trampoline', 'spring'), ('a jetpack', 'jet'), ('a shuffle button', 'shuffle'), ('a hidden exit', 'found'), ('a high score list', 'kept'), ('a flashlight', 'beam'), ('a boss', 'angry')):
            p = proof(plan)
            p['seen'] = {k: v for k, v in p['seen'].items() if k in ('win', 'take')}
            state = lambda: gameseen.look('Make a game with ' + words, [gameseen.Want(words, words)], plan, p, lambda text, picture=None: reader(text))[0].state
            self.assertEqual(state(), 'no', words)
            if event:
                p['seen'][event] = {'': 1}
                self.assertEqual(state(), 'yes', words)

    def test_a_change_names_what_should_be_new(self):
        got = lambda order: [w.name for w in gameseen.changes(order)]
        self.assertEqual(got('Add a ghost of my best time'), ['add a ghost of my best time'])
        self.assertTrue(any('puppy' in w for w in got('Make it snowy and add a puppy that follows him')))

    def test_one_log_and_many_logs_are_the_same_thing(self):
        """The piece was taken out as "log", he said "logs", the reader took a tree for one: it is not in it."""
        for his, gone in (('jumps over logs', 'log'), ('surfs on waves', 'wave'), ('treasure maps', 'map')):
            self.assertTrue(gameseen.same(his, gone), his)
        self.assertFalse(gameseen.same('jumps over logs', 'frogs'))

    def test_only_the_running_game_can_name_a_rule(self):
        words = 'frog catches drops with its tongue'
        plan = gameplan.compile({'kind': 'falling things', 'hero': {'name': 'frog'}, 'things': [
            {'is': 'pickup', 'name': 'drop'}, {'is': 'hazard', 'name': 'hail'}]}, words)
        p = proof(plan)
        p['seen'] = {'take': {'drop': 4}, 'hurt': {'hail': 1}, 'win': {'': 1}}
        for verdict in ('yes', 'no'):
            reply = json.dumps({'seen': [dict(n=1, line=2, shows='the tongue catches drops', verdict=verdict)]})
            got = gameseen.look(words, [gameseen.Want(words, words)], plan, p, lambda *_: reply)
            for change in (True, False):
                said = gamebuild.message(gamebuild.Made(plan, proof=p, wanted=got, change=change))
                self.assertIn('collect drops', said)
                self.assertIn('avoid hail', said)
                self.assertIn('I won.', said)
                self.assertNotIn('lost', said)
                self.assertNotIn('ready', said)
                self.assertNotIn('I saw all', said)
                self.assertNotIn('Not in it:', said)
                self.assertNotIn('tongue', said.split('could not verify')[0])
                self.assertIn('could not verify', said)
        del p['seen']['take']
        self.assertNotIn('collect drops', gamebuild.message(gamebuild.Made(plan, proof=p)))

    def test_the_reader_hears_what_happened_and_not_what_was_promised(self):
        plan = gameplan.compile({'kind': 'platformer', 'title': 'Ghost Tide', 'things': [{'is': 'friend', 'name': 'owl', 'says': 'The tide rises!'}], 'extras': {'faster_every': 20, 'story': 'A tide rises.'}}, 'x')
        p = proof(plan) | dict(cast={'friend|owl|owl|brown': dict(many=1, wide=0, high=0, steps=0, turns=0)}, diary=[[2.5, 'jump', '']])
        text, _ = gameseen.prompt('a tide', [gameseen.Want('a tide', 'tide')], plan, p)
        play, writing = text.split('ONLY WRITTEN ON THE SCREEN')
        self.assertNotIn('Ghost Tide', text)
        self.assertNotIn('tide', play.split('WHAT STANDS THERE')[1].casefold())
        self.assertIn('The tide rises!', writing)
        self.assertRegex(play, r'gets faster every 20 seconds \(this did not happen yet')
        self.assertIn('2.5 s: the hero jumped', play)
        self.assertRegex(play, r'"owl", drawn as owl \(brown\).*stays in its place')


    def test_what_the_game_itself_proves(self):
        """The log platform carried the frog, the door opened with the key: the reader said that they are missing, and nobody asks him."""
        cast = lambda plan: {f'{t["role"]}|{t["name"]}|{t["look"]}|{t["tint"]}': dict(many=1) for t in plan['things']}
        frog = gameplan.compile({'kind': 'road crossing', 'hero': {'name': 'frog'}}, 'x')
        cave = gameplan.compile({'kind': 'dungeon', 'hero': {'name': 'knight'}, 'things': [{'is': 'pickup', 'name': 'key', 'look': 'key', 'gives': 'key'}, {'is': 'enemy', 'name': 'slime', 'does': 'chase'}]}, 'x')
        for plan, words, event in ((frog, 'floating logs', 'ride'), (cave, 'a locked door that needs a key', 'door'), (cave, 'slimes that chase the player', 'chase'), (cave, 'a win message', 'win'), (cave, 'a knight', '')):
            p = proof(plan, cast=cast(plan))
            p['seen'].pop('door', 0)
            if event:
                without = json.loads(json.dumps(p))
                without['seen'].pop(event, 0)
                self.assertEqual(gamesure.proven(words, plan, without), '', words)
                p['seen'].setdefault(event, {'slime': 1})
            self.assertTrue(gamesure.proven(words, plan, p), words)
        for words in ('a dragon', 'a giant golden slime', 'slimes that explode', 'gets faster every ten points', 'a knight with a shield', 'a treasure chest', 'moving slimes'):
            self.assertEqual(gamesure.proven(words, cave, proof(cave, cast=cast(cave))), '', words)         # one word that is not covered, and somebody has to look

    def test_a_stand_in_on_the_title_is_not_a_complete_match(self):
        plan = gameplan.compile({'kind': 'platformer', 'things': [{'is': 'enemy', 'name': 'gargoyle'}]}, 'a game with gargoyles')
        # The first figure is on the title even if it never showed up in play.
        p = proof(plan, cast={})
        made = gamebuild.Made(plan, proof=p, wanted=[gameseen.Want('gargoyles', 'gargoyles', gameseen.YES)])
        answer = gamebuild.message(made)
        self.assertIn('I had no picture for gargoyle', answer)
        self.assertIn('bats', answer)
        self.assertNotIn('I saw all of it', answer)
        self.assertFalse(gamesure.proven('gargoyles', plan, p))

    def test_a_name_is_not_a_request_for_another_picture(self):
        for actual, animal, substitute in [('fox', 'fox', False), ('bat', 'gargoyle', True)]:
            wish = f'a little {animal} called Scout'
            plan = gameplan.compile({'kind': 'platformer', 'hero': {'name': 'Scout', 'look': actual}}, wish)
            made = gamebuild.Made(plan, proof=proof(plan), wanted=[gameseen.Want(wish, 'Scout', gameseen.YES)])
            said = gamebuild.message(made)
            self.assertNotIn('no picture for scout', said.casefold())
            self.assertEqual('no picture for ' + animal in said, substitute)
            self.assertNotIn('I saw all of it', said)

    def test_a_figure_and_its_deed_are_two_different_questions(self):
        race = gameplan.compile({'kind': 'racing', 'hero': {'name': 'parrot', 'with': {'name': 'glider', 'how': 'rides'}},
                                 'things': [{'is': 'enemy', 'name': 'bus', 'does': 'race'}]}, 'a parrot on a glider dodges buses')
        p = proof(race, cast={'foe|bus|bus|yellow': dict(many=2)})
        p['seen'].pop('glide')
        p['seen']['bump'] = {'bus': 1}
        self.assertTrue(gamesure.proven('a parrot on a glider', race, p))
        self.assertTrue(gamesure.proven('dodges buses', race, p))
        self.assertFalse(gamesure.proven('a parrot glides', race, p))
        shop = gameplan.compile({'kind': 'clicker', 'hero': {'name': 'diver', 'look': 'fish'}, 'upgrades': [{'name': 'new fish'}]}, 'unlock new fish')
        p = proof(shop)
        p['seen']['buy'] = {'new fish': 1}
        self.assertFalse(gamesure.proven('unlock new fish', shop, p))
        p['seen']['unlock'] = {'new fish': 1}
        self.assertTrue(gamesure.proven('unlock new fish', shop, p))
        board = gameplan.compile({'kind': 'push puzzle', 'things': [{'is': 'obstacle', 'name': 'leaf'}]}, 'push leaves')
        p = proof(board)
        p['seen']['push'] = {'leaf': 1}
        self.assertTrue(gamesure.proven('pushes leaves', board, p))
        self.assertFalse(gamesure.proven('pushes leaves to build a bridge', board, p))
        self.assertEqual(gamesure.rest('pushes leaves to build a bridge', board, p), 'bridge')

    def test_a_silent_reader_cannot_prove_that_something_is_missing(self):
        plan = gameplan.compile({'kind': 'platformer'}, 'x')
        got = gameseen.look('x', [gameseen.Want(w, w) for w in ('a purple comet', 'an old song', 'a riddle')], plan, proof(plan), lambda *a: 'I do not know.')
        self.assertEqual([w.state for w in got], ['open', 'open', 'open'])
        self.assertNotIn('Not in it:', gameseen.told('X', got))

    def test_a_reader_describing_a_substitute_does_not_prove_the_hero(self):
        plan = gameplan.compile({'kind': 'platformer', 'hero': {'name': 'frog chef', 'look': 'chef'}}, 'a frog chef')
        for contrast in ('rather than', 'instead of', 'in place of', 'rather  than', 'instead\tof', 'in\nplace\u00a0of'):
            answer = json.dumps({'seen': [dict(n=1, line=2, shows=f'a human chef {contrast} a frog', verdict='yes')]})
            got = gameseen.look('a frog chef', [gameseen.Want('frog chef', 'frog chef')], plan, proof(plan), lambda *_: answer)
            said = gamebuild.message(gamebuild.Made(plan, proof=proof(plan), wanted=got))
            self.assertNotIn('ready', said)
            self.assertIn('could not verify', said)

    def test_a_readers_no_does_not_erase_a_visible_figure(self):
        plan = gameplan.compile({'kind': 'racing', 'things': [{'is': 'hazard', 'name': 'pine tree'}]}, 'a race past pine trees')
        p = proof(plan, cast={'hazard|pine tree|tree|green': dict(many=2)})
        words = 'races past pine trees'
        got = gameseen.look(words, [gameseen.Want(words, 'trees')], plan, p, lambda text, picture: reader(text, no=('trees',)))
        self.assertNotIn('Not in it:', gameseen.told('X', got))
        self.assertIn(words, gameseen.told('X', got))
        self.assertNotIn('ready', gameseen.told('X', got))


class Parts(unittest.TestCase):
    """The pieces that wishes asked for most and no game had."""
    def test_a_tide_is_more_than_a_word(self):
        for order, form, way in (('a 3D game where the tide rises slowly', {'kind': '3D world'}, 'around'), ('climb the tower while the lava rises', {'kind': 'climbing platformer'}, 'below'), ('a maze with rising water', {'kind': 'top-down maze'}, 'full')):
            plan = gameplan.compile(form, order)
            self.assertEqual(plan['options']['rise']['way'], way, order)
            p = proof(plan)
            self.assertNotIn(plan['options']['rise']['name'], [n for _, n in gamebuild.unproven(plan, p)])
            del p['seen']['tide']
            self.assertIn(plan['options']['rise']['name'], [n for _, n in gamebuild.unproven(plan, p)])
        self.assertNotIn('rise', gameplan.compile({'kind': 'platformer'}, 'a platformer by the water')['options'])

    def test_taken_out_stays_out(self):
        """His sentence must not bring back what the test took out, or it would try for ever."""
        def trial(files, plan):
            p = proof(plan)
            for what in ('tide', 'ghost'):
                p['seen'].pop(what)
            return p
        made = gamebuild.craft({'kind': 'platformer'}, 'a platformer where the tide rises and a ghost of my best run', lambda text, picture=None: reader(text), trial)
        self.assertFalse({'rise', 'ghost'} & {k for k, v in made.plan['options'].items() if v})
        self.assertEqual([w.state for w in made.wanted if 'tide' in w.words], ['no'])

    def test_a_ghost_of_the_best_time(self):
        self.assertTrue(gameplan.compile({'kind': 'racing'}, 'racing with a ghost car that shows my best lap')['options']['ghost'])
        self.assertNotIn('ghost', gameplan.compile({'kind': 'platformer', 'things': [{'is': 'enemy', 'name': 'ghost'}]}, 'a platformer with ghosts to avoid')['options'])

    def test_as_many_rooms_as_he_said(self):
        plan = gameplan.compile({'kind': 'dungeon'}, 'a dungeon with a dozen rooms')
        self.assertEqual(plan['rooms'], 12)
        self.assertIn('12 rooms', ' '.join(plan.facts))
        self.assertTrue(any('90 rooms' in m for m in gameplan.compile({'kind': 'dungeon'}, 'a dungeon with 90 rooms').misses))

    def test_a_town_that_grows_and_one_that_does_not(self):
        self.assertEqual(gameplan.compile({'kind': 'clicker'}, 'a clicker where I sell loaves to a growing town').parts['town']['look'], 'house')
        self.assertNotIn('town', gameplan.compile({'kind': 'clicker'}, 'a clicker about a baker in a small town').parts)

    def test_small_words_that_say_a_lot(self):
        of = lambda kind, order, *things, **more: gameplan.compile(dict({'kind': kind, 'things': list(things)}, **more), order)
        pick = {'is': 'pickup', 'name': 'coin'}
        flag = {'goal': {'name': 'finish flag', 'look': 'flag', 'aim': 'reach'}}
        self.assertEqual(of('3D world', 'a dog runs to a finish flag at the lake', pick, **flag)['goal']['by'], 'lake')
        self.assertNotIn('by', of('3D world', 'a dog runs by the lake to collect coins', pick)['goal'])
        self.assertTrue(of('3D maze', 'find the hidden exit door', pick, goal={'name': 'exit door', 'look': 'door', 'aim': 'reach'})['goal']['secret'])
        self.assertNotIn('secret', of('3D maze', 'find the exit door', pick)['goal'])
        self.assertEqual(of('platformer', 'a fox jumps across floating islands', pick)['ground']['look'], 'island')
        self.assertEqual(of('racing', 'a race on a winding dirt track')['road'], {'name': 'dirt', 'tint': 'brown'})
        race = of('racing', 'toy cars race round a kitchen table', theme='kitchen')
        self.assertIn('road', race)
        self.assertTrue(race['walls']['look'])
        self.assertIn('jet', of('platformer', 'a robot with a jetpack', pick)['hero']['moves'])
        self.assertEqual(of('match three', 'match tiles with a sleepy owl that cheers')['options']['mascot'], {'name': 'sleepy owl', 'look': 'owl', 'tint': 'brown', 'sleepy': True})
        self.assertEqual(of('clicker', 'a clicker with a golden loaf bonus every minute').parts['bonus']['seconds'], 60)
        self.assertNotIn('bonus', of('clicker', 'a clicker where I collect gold coins').parts)
        self.assertEqual(of('top-down', 'a hero who dodges rolling rocks', {'is': 'hazard', 'name': 'rock'})['things'][0]['does'], 'roll')

    def test_a_climb_does_not_wait_for_what_was_passed(self):
        """Going back down for one bean he missed is no fun, and the test could not win either."""
        bean = {'is': 'pickup', 'name': 'bean', 'count': 9}
        up = gameplan.compile({'kind': 'climbing platformer', 'things': [bean], 'goal': {'aim': 'collect'}}, 'climb the beanstalk and collect beans')
        self.assertEqual((up['goal']['kind'], up['things'][0]['counts'], up['spine']['name']), ('reach', False, 'beanstalk'))
        self.assertTrue(gameplan.compile({'kind': 'platformer', 'things': [bean]}, 'collect beans')['things'][0]['counts'])

    def test_a_lamp_is_lit_and_not_pocketed(self):
        lamp = lambda order, name='lamp': gameplan.compile({'kind': '3D platformer', 'things': [{'is': 'pickup', 'name': name}]}, order)['things'][0]
        self.assertEqual((lamp('a keeper lights each lamp in turn')['role'], lamp('a keeper lights each lamp in turn')['verb']), ('chore', 'light'))
        self.assertEqual(lamp('collect the light lamps')['role'], 'pickup')
        self.assertEqual(lamp('collect water lilies', 'lily')['role'], 'pickup')


class Proof(unittest.TestCase):
    def test_only_the_private_players_tree_ends_on_stop_or_timeout(self):
        import psutil
        import time
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            child = root / 'child'
            script = ('import pathlib,subprocess,sys,time; '
                      'p=subprocess.Popen([sys.executable,"-c","import time;time.sleep(10)"]); '
                      'pathlib.Path("child").write_text(str(p.pid));time.sleep(10)')
            for stop in (True, False):
                def check():
                    if stop and child.exists() and child.stat().st_size:
                        raise pc.Trouble('Stopped')
                run = lambda: gamebuild.player([sys.executable, '-c', script], root, check, 2)
                if stop:
                    with self.assertRaisesRegex(pc.Trouble, 'Stopped'):
                        run()
                else:
                    self.assertIsNone(run())
                pid = int(child.read_text())
                end = time.monotonic() + 1
                while True:
                    try:
                        if psutil.Process(pid).status() == psutil.STATUS_ZOMBIE:
                            break
                    except psutil.NoSuchProcess:
                        break
                    if time.monotonic() > end:
                        self.fail('The private player left its child running')
                    time.sleep(.01)
                child.unlink()

    def test_the_pictures_have_to_show_something_that_moves(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            names = ['title', 'start', 'play4', 'won']
            for name in names:
                Image.new('RGB', (960, 540), '#232a3e').save(root / f'{name}.png')
            self.assertIn('empty', gamebuild.pictures(root, dict(photos=names)))
            for name in names:
                Image.effect_noise((960, 540), 80).convert('RGB').save(root / f'{name}.png')
            Image.open(root / 'start.png').save(root / 'play4.png')
            Image.open(root / 'start.png').save(root / 'won.png')
            self.assertIn('moves', gamebuild.pictures(root, dict(photos=names)))
            self.assertIn('script error', gamebuild.proof_of(root, ['SCRIPT ERROR: Invalid call'])['failed'])

    def test_a_claim_without_each_level_is_no_proof(self):
        plan = gameplan.compile(json.loads(json.dumps(FORM)), WISH)
        p = proof(plan)
        self.assertEqual(gamebuild.judge(plan, p), '')
        p['seen']['level'] = {'': 1}
        self.assertIn('level', gamebuild.judge(plan, p))
        p = proof(plan)
        del p['seen']['retry']
        self.assertIn('retry', gamebuild.judge(plan, p))


if __name__ == '__main__':
    unittest.main()
