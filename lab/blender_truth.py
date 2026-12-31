"""Random orders with sizes, built in a real Blender without a window by a brain that gets the sizes wrong.
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P lab/blender_truth.py -- [seed] [how many]
The sentence is put together here together with what it asks for, and the finished objects are measured here once more.
Bad is only this: another size, count or material than he said, and not a word about it."""
import json
import os
import random
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import bpy

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
os.environ['LOCALAPPDATA'] = tempfile.mkdtemp()
os.environ['HOME'] = tempfile.mkdtemp()
from addons.blender.addon import Addon      # noqa: E402
from kit import blender_pilot as bridge     # noqa: E402

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
seed, many = int(args[0]) if args else 1, int(args[1]) if len(args) > 1 else 200
rng = random.Random(seed)
bridge.register()
bridge.pictures = lambda *a, **k: 'aGk='      # nobody looks at these
WORDS = 'zero one two three four five six seven eight nine ten eleven twelve'.split()
# word, model, kind, side of the usual word, smallest and largest size in metres
ONE = [('oak tree', 'tree', 'oak', 'tall', 2, 9), ('pine', 'tree', 'pine', 'tall', 2, 12), ('birch tree', 'tree', 'birch', 'high', 2, 8), ('palm tree', 'tree', 'palm', 'tall', 2, 8), ('redwood', 'tree', 'redwood', 'tall', 5, 30),
       ('willow', 'tree', 'willow', 'tall', 2, 7), ('cypress', 'tree', 'cypress', 'tall', 2, 9), ('cactus', 'tree', 'cactus', 'tall', .3, 3), ('treasure chest', 'chest', 'wood', 'wide', .3, 2), ('wooden crate', 'crate', 'braced', 'wide', .3, 2),
       ('barrel', 'barrel', 'upright', 'tall', .4, 2), ('longsword', 'sword', 'long', 'long', .7, 2), ('scimitar', 'sword', 'curved', 'long', .6, 1.5), ('dagger', 'sword', 'dagger', 'long', .2, .6), ('battle axe', 'axe', 'double', 'long', .5, 2),
       ('war hammer', 'hammer', 'war', 'long', .5, 2), ('spear', 'spear', 'leaf', 'long', 1, 3), ('round shield', 'shield', 'round', 'across', .4, 1.5), ('health potion', 'potion', 'round', 'high', .1, .5), ('crystal shard', 'gem', 'shard', 'tall', .1, 3),
       ('lantern', 'lantern', 'hand', 'tall', .2, 1), ('stone well', 'well', 'stone', 'high', 1.5, 4), ('fountain', 'fountain', 'tiered', 'wide', 2, 8), ('market stall', 'stall', 'market', 'wide', 1.5, 5), ('hover platform', 'platform', 'hover', 'wide', .5, 5),
       ('bench', 'bench', 'back', 'long', 1, 3), ('stone bench', 'bench', 'stone', 'long', 1, 3), ('round table', 'table', 'round', 'wide', .5, 2), ('wooden bridge', 'bridge', None, 'long', 2, 10), ('hover drone', 'drone', 'quad', 'across', .2, 2),
       ('rune stone', 'rune', 'slab', 'tall', .5, 5), ('mushroom', 'mushroom', None, 'tall', .1, 3), ('boulder', 'rock', 'boulder', 'wide', .4, 5), ('cottage', 'house', 'cottage', 'high', 2.5, 7), ('treasure map scroll', 'scroll', 'open', 'high', .2, 1.5),
       ('traffic cone', 'cone', 'traffic', 'tall', .3, 1), ('ice block', 'block', 'ice', 'wide', .3, 3), ('gazebo', 'gazebo', None, 'wide', 2, 8), ('statue', 'statue', None, 'tall', 1, 6), ('campfire', 'campfire', None, 'wide', .5, 2)]
AXIS = dict(tall=2, high=2, wide=0, across=0, long=None, deep=1)


def spoken(v):
    """(his words for that length, the metres they mean)"""
    how = rng.choice(('m', 'm', 'meters', 'meters', 'meters', 'cm', 'feet', 'studs', 'half', 'inches', 'metre'))
    if how == 'half':
        n = max(1, int(v))
        return rng.choice((f'{WORDS[n] if n < 13 else n} and a half meters', f'{n}.5 meters')) if n > 1 else rng.choice(('one and a half meters', 'a meter and a half')), n + .5
    if how == 'cm' or v < .45 and how not in ('inches',):
        n = max(5, round(v * 100 / 5) * 5)
        return rng.choice((f'{n} centimeters', f'{n} cm', f'{n}cm')), n / 100
    if how == 'feet' and v > .6:
        n = max(2, round(v / .3048))
        return rng.choice((f'{WORDS[n] if n < 13 else n} feet', f'{n} ft', f'{n} feet')), n * .3048
    if how == 'inches' and v < 1.5:
        n = max(3, round(v / .0254))
        return f'{n} inches', n * .0254
    if how == 'studs' and v > .6:
        n = max(2, round(v / .28))
        return f'{n} studs', n * .28
    n = round(v, 1) if v < 5 or how == 'm' else round(v)
    n = int(n) if n == int(n) else n
    unit = {'m': 'm', 'metre': 'metres'}.get(how, 'meters')
    return f'{WORDS[n] if isinstance(n, int) and n < 13 and rng.random() < .6 and unit != "m" else n} {unit}', float(n)


def tall_words(gap):
    return rng.choice((f'{gap} meters apart', f'spaced {gap} meters apart', f'with {gap} meters between them'))


def plural(word):
    return {'cactus': 'cacti', 'bench': 'benches', 'stone bench': 'stone benches', 'cypress': 'cypresses'}.get(word, word + 's')


def order():
    """(sentence, design of the brain, [(item, axis, metres, about)], [(item, count)], metres of the place)"""
    lead = rng.choice(('Make', 'Please build', 'Could you create', 'I need', 'Give me', 'Can you model'))
    engine = rng.choice((' for Godot', ' for Unity', ' for Roblox', ', for Unity please', ''))
    word, model, kind, side, low, high = rng.choice(ONE)
    said, metres = spoken(rng.uniform(low, high))
    near = rng.choice(('', '', 'about ', 'roughly ', 'around '))
    item = dict(model=model, **(dict(kind=kind) if kind else {}))
    wrong = rng.choice(({}, {}, dict(size=dict(height=rng.uniform(.2, 9))), dict(size=dict(width=rng.uniform(.2, 5), height=rng.uniform(.2, 9))), dict(vary=['height', 1, 2]), dict(size=dict(height=.5))))
    item.update(wrong)
    form = rng.randrange(17)
    an = 'an' if word[0] in 'aeiou' else 'a'
    if form == 0:
        return f'{lead} {an} {word}, {near}{said} {side}{engine}.', dict(items=[item]), [(0, side, metres, near)], [], None
    if form == 1:
        attributive = said.replace('meters', 'meter').replace('metres', 'metre').replace('feet', 'foot')
        return f'{lead} a {attributive} {side} {word}{engine}.', dict(items=[item]), [(0, side, metres, '')], [], None
    if form == 2:
        n = rng.randint(2, 7)
        item['count'] = n
        return f'{lead} {WORDS[n]} {plural(word)}, each {near}{said} {side}{engine}.', dict(items=[item], arrange=rng.choice(('row', 'grove', 'ring'))), [(0, side, metres, near)], [(0, n)], None
    if form == 3 and model == 'tree':
        n = rng.randint(3, 8)
        more = metres * rng.uniform(1.3, 2)
        a, b = round(metres, 1), round(more, 1)
        item['count'] = n
        return f'{lead} {WORDS[n]} {plural(word)} {rng.choice(("between {} and {} meters tall", "from {} to {} meters tall", "with heights from {} to {} meters", "varying from {} to {} meters in height")).format(a, b)}{engine}.', dict(items=[item], arrange='grove'), [(0, 'range', (a, b), '')], [(0, n)], None
    if form == 4:
        other = rng.choice([o for o in ONE if o[1] != model])
        words2, metres2 = spoken(rng.uniform(other[4], other[5]))
        an2 = 'an' if other[0][0] in 'aeiou' else 'a'
        return (f'{lead} {an} {word} {said} {side} and {an2} {other[0]} {words2} {other[3]}{engine}.', dict(items=[item, dict(model=other[1], **(dict(kind=other[2]) if other[2] else {}))], arrange='row'),
                [(0, side, metres, ''), (1, other[3], metres2, '')], [], None)
    if form == 5:
        across = rng.randrange(18, 60)
        n = rng.randint(2, 5)
        tall, t = spoken(rng.uniform(4, 6))
        return (f'{lead} a village square with a well and {WORDS[n]} cottages {tall} high, {across} meters across{engine}.', dict(items=[dict(model='well'), dict(model='house', count=n)], arrange='square', across=rng.choice((20, 30))),
                [(1, 'high', t, '')], [(1, n)], across)
    if form == 6:
        across = rng.randrange(16, 60)
        return f'{lead} a small village square, {near}{across} meters {rng.choice(("across", "wide"))}, with a fountain and three benches{engine}.', dict(items=[dict(model='bench', count=3), dict(model='fountain')], arrange='square'), [], [(0, 3)], across
    if form == 7 and model in ('sword',):
        return f'{lead} {an} {word} with a blade {near}{said} long{engine}.', dict(items=[item]), [(0, 'blade', metres, near)], [], None
    if form == 9:                             # two sides of one thing
        thing = rng.choice([o for o in ONE if o[1] in ('chest', 'crate', 'stall', 'table', 'house', 'fountain', 'bench', 'platform')])
        w, h = round(rng.uniform(thing[4], thing[5]), 1), round(rng.uniform(thing[4], thing[5]) * .8, 1)
        return f'{lead} a {thing[0]}, {w} meters wide and {h} meters tall{engine}.', dict(items=[dict(model=thing[1], kind=thing[2])]), [(0, 'wide', w, ''), (0, 'tall', h, '')], [], None
    if form == 10:
        w, d = round(rng.uniform(.5, 4), 1), round(rng.uniform(.5, 4), 1)
        return f'{lead} a hover platform sized {near}{w} {rng.choice(("by", "x"))} {d} meters{engine}.', dict(items=[dict(model='platform', kind='hover')]), [(0, 'wide', w, near), (0, 'deep', d, near)], [], None
    if form == 11:
        n, gap = rng.randint(3, 7), rng.randint(6, 12)
        return f'{lead} a row of {WORDS[n]} pine trees, {tall_words(gap)}{engine}.', dict(items=[dict(model='tree', kind='pine', count=n)], arrange='row'), [(0, 'gap', float(gap), 'about')], [(0, n)], None
    if form == 12:
        up = round(rng.uniform(.4, 3), 1)
        return f'{lead} a crystal shard {said if model == "gem" else "0.8 meters"} tall that floats {near}{up} meters above the ground{engine}.', dict(items=[dict(model='gem', kind='shard', action=['hover'])]), [(0, 'tall', metres if model == 'gem' else .8, ''), (0, 'lift', up, near)], [], None
    if form == 13:
        a, b, c = sorted(rng.sample(range(3, 14), 3))
        return f'{lead} a trio of oak trees, {a}, {b} and {c} meters tall{engine}.', dict(items=[dict(model='tree', kind='oak', count=3)], arrange='row'), [(0, 'range', (float(a), float(c)), '')], [(0, 3)], None
    if form == 15:                            # the space for all of them is not the size of one
        n, room = rng.randint(3, 7), rng.randint(2, 40)
        return f'{lead} a cluster of {WORDS[n]} birch trees 4 meters tall, keeping the total footprint under {room} by {room} meters{engine}.', dict(items=[dict(model='tree', kind='birch', count=n)], arrange='grove'), [(0, 'tall', 4., '')], [(0, n)], None
    if form == 16:
        across = rng.randint(9, 16)
        return f'{lead} a village square with a windmill, two wells and a market stall, {across} meters across{engine}.', dict(items=[dict(model='windmill'), dict(model='well', count=2), dict(model='stall')], arrange='square'), [], [(1, 2)], across
    if form == 14:
        g, deg = rng.choice(('green', 'red', 'blue')), rng.choice((45, 60, 90, 100, 120))
        return f'{lead} a {g} treasure chest with gold in it, {near}{said if model == "chest" else "0.9 meters"} wide, with a lid that opens {deg} degrees{engine}.', dict(items=[dict(model='chest', action=['open'])]), [(0, 'wide', metres if model == 'chest' else .9, near)], [], None
    return f'{lead} {an} {word} {rng.choice(("that is ", "which is ", ""))}{near}{said} {side}{engine}.', dict(items=[item]), [(0, side, metres, near)], [], None


ctx = bpy.context
window = SimpleNamespace(app='blender.exe', at={})
tally = dict(right=0, said=0, refused=0, false_alarm=0, silent=0)
rows = []
for number in range(many):
    sentence, design, wants, counts, place = order()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    answers = SimpleNamespace(ask=lambda q, picture=None: dict(text='NONE' if q.startswith('CHECK') else json.dumps(design)))
    host = SimpleNamespace(order=sentence, here=str(HERE / 'addons/blender'), approve=lambda *a: True, brain=lambda kind: answers)
    addon, built = Addon(host), []

    def exchange(at, command):
        if command['action'] == 'draft':
            built[:] = [command['design']]
        return bridge.dispatch(ctx, dict(command=command, hwnd=0))
    addon.exchange = exchange
    try:
        step = addon.quick(sentence, window)
        said = addon.serve(step, window) if step else 'NO ROUTE'
        failed = not step
    except RuntimeError as exc:
        said, failed = str(exc), True
    problems = []
    if not failed:                            # measured here, on the objects in his scene
        ctx.view_layer.update()
        roots = [o for o in ctx.scene.objects if o.type == 'MESH' and not o.parent]

        def box(root):
            spots = [root.matrix_world.inverted() @ (o.matrix_world @ v.co) for o in (root, *root.children_recursive) for v in o.data.vertices]
            return [max(p[i] for p in spots) - min(p[i] for p in spots) for i in range(3)], spots
        order_ = [q for q in bridge.props.compose(dict(built[0], items=[dict(i, tag=k) for k, i in enumerate(built[0]['items'])]), bridge.props.Palette())]
        named = [(spec.get('tag'), root) for (_, _, _, _, spec), root in zip(order_, roots)]
        assert len(order_) == len(roots), (len(order_), len(roots))
        for k, side, metres, about in wants:
            share = .085 if about else .035
            boxes = [box(root) for tag, root in named if tag == k]
            if side == 'range':
                got = [b[0][2] for b in boxes]
                if abs(min(got) - metres[0]) > .05 * metres[0] or abs(max(got) - metres[1]) > .05 * metres[1]:
                    problems.append(f'{min(got):.3g} to {max(got):.3g}, wanted {metres}')
            elif side == 'gap':
                spots = sorted(root.matrix_world.translation.x for tag, root in named if tag == k)
                got = min(b - a for a, b in zip(spots, spots[1:]))
                if abs(got - metres) > .08 * metres:
                    problems.append(f'gap {got:.3g}, wanted {metres}')
            elif side == 'lift':
                root = next(root for tag, root in named if tag == k)
                got = min((o.matrix_world @ v.co).z for o in (root, *root.children_recursive) for v in o.data.vertices)
                if abs(got - metres) > .08 * metres:
                    problems.append(f'lift {got:.3g}, wanted {metres}')
            elif side == 'blade':
                sword = order_[[tag for tag, _ in named].index(k)][0]
                got = max(p.z for p in boxes[0][1]) + sword.pieces[0].pivot.z - sword.edge if sword.edge is not None else 0
                if abs(got - metres) > share * metres:
                    problems.append(f'blade {got:.3g}, wanted {metres:.3g}')
            else:
                axis = AXIS[side]
                for size, _ in boxes:
                    got = size[axis] if axis is not None else max(size)
                    if abs(got - metres) > share * metres + .002:
                        problems.append(f'{side} {got:.3g}, wanted {metres:.3g}')
                        break
        for k, n in counts:
            if sum(tag == k for tag, _ in named) != n:
                problems.append(f'{sum(tag == k for tag, _ in named)} pieces, wanted {n}')
        if place:
            ground = next(o for o in roots if o.name.startswith('Ground'))
            size, _ = box(ground)
            if abs(max(size[:2]) - place) > .08 * place:
                problems.append(f'place {max(size[:2]):.3g}, wanted {place}')
    told = 'Not as you said' in said
    end = 'refused' if failed else 'silent' if problems and not told else 'said' if problems else 'false_alarm' if told else 'right'
    tally[end] += 1
    if end != 'right':
        print('ORDER', number, end, '|', sentence, '|', '; '.join(problems), '|', said[-260:], flush=True)
print('SIZES seed', seed, tally)
assert not tally['silent'], 'A size that he said was built differently, and he was not told.'
