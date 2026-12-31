"""Turns a finished plan into ordinary Godot scenes: floors, figures, one main scene.

The places are worked out here, with room to land and to dodge, so that the same plan always gives the same levels.
No text from outside ends up in a scene except as a quoted string.
"""
import json
import math
import random
from pathlib import Path

import gamelooks

CALM = {'pipes', 'links', 'crates', 'cards', 'gems', 'tiles', 'clicker', 'drop', 'beams', 'farm'}         # nobody loses a heart in these
PLAY = Path(__file__).with_name('godot') / 'play'
# what stands around the field in 3D
SCENERY = dict(forest=('pine', 'tree', 'mushroom'), garden=('tree', 'bush', 'flower'), farm=('tree', 'house', 'bush', 'windmill'), snow=('snowtree', 'snowtree', 'house'), night=('pine', 'pine', 'house'), haunted=('bare', 'castle', 'bare'), sea=('palm', 'rock', 'palm'), lake=('pine', 'tree', 'rock'),
               desert=('cactus', 'pillar', 'rock'), sunset=('cactus', 'pillar', 'house'), cave=('pillar', 'gem', 'mushroom'), candy=('candy', 'mushroom', 'cake'), city=('skyscraper', 'house', 'tree'), neon=('skyscraper', 'skyscraper', 'skyscraper'), school=('table', 'book', 'table'), kitchen=('table', 'cup', 'barrel'), castle=('castle', 'pine', 'shield'), volcano=('pillar', 'fire', 'rock'),
               space=('moon', 'rock', 'rock'), sky=('cloud', 'cloud', 'balloon'))


def lit(value):
    """A value as Godot writes it in a scene."""
    if isinstance(value, tuple):
        return {2: 'Vector2', 4: 'Rect2'}[len(value)] + '(' + ', '.join(f'{x:.6g}' for x in value) + ')'
    return json.dumps(value, ensure_ascii=False)


class Scene:
    def __init__(self, folder):
        self.folder, self.uses, self.rows, self.names = folder, {}, [], {}

    def use(self, path, kind='Script'):
        self.uses.setdefault(path, (f'{len(self.uses) + 1}', kind))
        return f'ExtResource("{self.uses[path][0]}")'

    def node(self, name, parent='.', script='', kind='Node2D', base='', **fields):
        name = ''.join(c for c in name.title() if c.isalnum()) or 'Node'
        many = self.names[parent, name] = self.names.get((parent, name), 0) + 1
        name += str(many) if many > 1 else ''
        self.rows.append(f'\n[node name="{name}" ' + (f'parent="{parent}" ' if parent else '') + (f'instance={self.use(base, "PackedScene")}]' if base else f'type="{kind}"]'))
        if script:
            self.rows.append(f'script = {self.use(script)}')
        self.rows += [f'{key.replace("__", "/")} = {value if isinstance(value, Raw) else lit(value)}' for key, value in fields.items()]
        return name

    def text(self):
        return '\n'.join(['[gd_scene format=3]', '', *(f'[ext_resource type="{kind}" path="res://{self.folder}/{path}" id="{key}"]' for path, (key, kind) in self.uses.items()), *self.rows, ''])


class Raw(str):
    pass


ROOMS = {4: (2, 2), 6: (3, 2), 8: (4, 2), 9: (3, 3), 10: (5, 2), 12: (4, 3), 15: (5, 3)}


BENDS = [(250, 800), (560, 860), (820, 745), (1080, 850), (1400, 830), (1540, 620), (1330, 480), (1520, 270), (1290, 150), (1010, 270), (760, 150), (480, 200), (530, 430), (240, 400), (130, 610)]


def curve(points, steps=9):
    """A closed soft line through the points."""
    out, n = [], len(points)
    for i in range(n):
        a, b, c, d = (points[(i + k) % n] for k in (-1, 0, 1, 2))
        for s in range(steps):
            t = s / steps
            out.append(tuple(.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1)))
    return out


def size(thing, big=1.0):
    base = dict(pickup=15, foe=20, hazard=17, boss=46, goal=34, friend=24, pal=15, shop=26, post=26, hide=34, chore=21, stall=32, patch=20, zone=34, gate=44).get(thing['role'], 18)
    return round(base * thing.get('size', 1.0) * big, 1)


def place(scene, thing, x, y, **more):
    """One figure. y is where its feet are when it stands in a side view, its middle when seen from above."""
    keep = dict(role=thing['role'], label=thing['name'], look=thing['look'], tint=thing['tint'], size=size(thing), does=thing.get('does', 'still'))
    for key in ('speed', 'reach', 'health', 'shoots', 'beaten', 'power', 'points', 'counts', 'says', 'price', 'verb', 'needs', 'hits', 'height', 'level_way', 'helps', 'secret', 'glows', 'by'):
        if key in more or key in thing:
            keep[key] = more.get(key, thing.get(key))
    if 'speed' in keep:
        keep['speed'] = float(keep['speed'])
    scene.node(thing['name'], script='thing.gd', position=(x, y), **keep)


def spread(plan, roles):
    return [thing for thing in plan['things'] if thing['role'] in roles for _ in range(thing.get('count', 1))]


def mixed(things):
    """The kinds take turns, so that every kind is met early."""
    rows = {}
    for t in things:
        rows.setdefault(t['name'], []).append(t)
    out = []
    while any(rows.values()):
        out += [row.pop(0) for row in rows.values() if row]
    return out


def trail(plan, level, dice, ease):
    scene = Scene(plan['folder'])
    scene.rows.append(f'\n[node name="Level{level + 1}" type="Node2D"]')
    up = plan['shape'] == 'up'
    ground = plan['ground']
    jump = plan['hero']['jump']
    foes = mixed(spread(plan, {'foe', 'hazard'}))
    boss = [t for t in plan['things'] if t['role'] == 'boss'] if level == plan['levels'] - 1 else []
    calm = mixed(spread(plan, {'friend', 'shop', 'post', 'hide', 'chore', 'stall'}))
    if level and plan['levels'] > 1:
        calm = [t for t in calm if t['role'] != 'friend']
    extra = list(plan['floors'])
    floors, stops = [], []         # floors: (x, y, width, tall, does); stops: what stands on it
    middle = max(5 + level, len(foes) + len(calm) + 1) + (3 if up else 0)
    row = [None] * middle
    spots = [round((i + 1) * middle / (len(foes) + len(calm) + 1)) - 1 for i in range(len(foes) + len(calm))]
    order = mixed(calm) + foes if not foes else [x for pair in zip(foes, calm) for x in pair] + foes[len(calm):] + calm[len(foes):]
    for i, thing in zip(sorted(set(range(middle)), key=lambda i: (i not in spots, i))[:len(order)], order):
        row[i] = thing
    thin = ground['look'] in ('cloud', 'leaf', 'plank', 'pancake', 'moon', 'island') or plan['shape'] == 'islands' or up
    tall = 30 if ground['look'] in ('leaf', 'plank', 'pancake') else 62 if ground['look'] == 'island' else 46 if thin else 260
    if up:
        x, y, side = 480, 0, 1
        floors.append((480, 0, 620, tall, 'still'))
        stops.append(None)
        for i, thing in enumerate(row):
            wide = 320 if thing and thing['role'] in ('foe', 'hazard') else dice.randint(200, 250)
            y -= round((66 + dice.randint(0, 12)) * max(.92, ease))
            x = 480 + side * dice.randint(75, 125)
            side = -side
            does = 'still'
            if extra and not thing and i:
                does = extra.pop(0)
                extra.append(does) if level and len(extra) < 2 else None
            floors.append((x, y, wide if does == 'still' else 170, tall, does))
            stops.append(thing)
        floors.append((480, y - round(70 * max(.92, ease)), 700 if boss else 380, tall, 'still'))
    else:
        x, y = 0, 390
        floors.append((0, y, 400, tall, 'still'))
        stops.append(None)
        edge = 200
        for i, thing in enumerate(row):
            runs = 'run' in plan['hero']['moves']           # nobody can wait there: more room
            wide = (520 if runs else 360) if thing and thing['role'] in ('foe', 'hazard') else 320 if runs else dice.randint(290, 330) if any(t['role'] == 'block' for t in plan['things']) else dice.randint(210, 300) if not thin else dice.randint(170, 240)
            gap = round((66 + dice.randint(0, 34) + 6 * min(level, 4)) * ease)
            rise = dice.choice((-1, 0, 1, 1)) * dice.randint(14, 46) * ease
            y = min(420, max(300, y - rise))
            if extra and i % 2 and i:
                does = extra.pop(0)
                span = 150
                floors.append((edge + gap + span / 2 + (40 if does in ('slide', 'swing') else 0), y - (0 if does != 'bounce' else -6), span, 30, does))
                stops.append(None)
                edge += gap + span + (80 if does in ('slide', 'swing') else 0)
                if does == 'bounce':
                    y = max(250, y - 70)
            floors.append((edge + gap + wide / 2, round(y), wide, tall, 'still'))
            stops.append(thing)
            edge += gap + wide
        wide = 640 if boss else 420
        floors.append((edge + round(80 * ease) + wide / 2, round(min(410, y + 16)), wide, tall, 'still'))
    stops.append(None)
    head = []
    scene.node('Start', kind='Marker2D', position=(floors[0][0] - (120 if not up else 180), floors[0][1] - 20))
    for thing in spread(plan, {'pal'}):
        place(scene, thing, floors[0][0] - 60, floors[0][1] - 40)
    for i, (x, y, wide, high, does) in enumerate(floors):
        scene.node('Floor', script='floor.gd', position=(x, y), size=(wide, high if does == 'still' else 30), does=does, look=ground['look'] if does != 'ice' else 'ice', **(dict(raft=plan['raft']['look']) if does == 'slide' and plan.get('raft') else {}),
                   tint=ground['tint'], **(dict(figure=ground['figure'], figure_tint=gamelooks.LOOKS[ground['figure']][0]) if ground.get('figure') and does == 'still' else {}), phase=round(dice.random() * 3, 2), sway=(26.0 if up else 44.0) if does == 'lift' else 60.0)
    # Things in the way stand on ground that nobody else needs
    rooms = [f for f, stop in zip(floors[1:-1], stops[1:-1]) if f[4] == 'still' and stop is None] or [f for f in floors[1:-1] if f[4] == 'still']
    blocks = spread(plan, {'block'})
    for i, thing in enumerate(blocks[:2 * len(rooms)]):
        x, y, wide, *_ = rooms[int(i * len(rooms) / len(blocks)) % len(rooms)]
        head.append(((x + (0 if i < len(rooms) else wide * .3), y - 42), thing))
    treasure = mixed(spread(plan, {'pickup'}))
    free = []
    for i, ((x, y, wide, _, does), thing) in enumerate(zip(floors, stops)):
        if does == 'still' and i:
            for part in ((-.3, .3) if wide < 420 else (-.36, 0, .36)):
                if thing and thing['role'] in ('friend', 'shop', 'hide', 'post', 'chore', 'stall') and part < 0:
                    continue
                free.append((x + part * wide, y - 44 - (26 if thing and thing['role'] in ('foe', 'hazard') else 0), i))
        if i and not up and not i % 2:
            left = floors[i - 1]
            free.append(((left[0] + left[2] / 2 + x - wide / 2) / 2, min(left[1], y) - round(74 * min(jump, 1.2) ** 2), i))
    picks = sorted(dice.sample(free, len(treasure)) if len(treasure) <= len(free) else free, key=lambda p: (p[2], p[0]))
    if len(treasure) <= len(free):
        picks = [free[round(k * (len(free) - 1) / max(1, len(treasure) - 1))] for k in range(len(treasure))] if len(treasure) > 1 else [free[len(free) // 2]] if treasure else []
    treasure.sort(key=lambda t: t['power'] == 'key')            # what opens the way out lies at the far end
    for k, thing in enumerate(treasure):
        x, y, _ = picks[k % len(picks)] if thing['power'] != 'key' or not free else free[-1 - (k % 2) * min(1, len(free) - 1)]
        place(scene, thing, x + 34 * (k // len(picks)), y)
    for (x, y, wide, _, _), thing in zip(floors, stops):
        if not thing:
            continue
        r = size(thing)
        speed = 62 * thing.get('pace', 1.0) + 5 * level
        reach = wide / 2 - 96
        if 'run' in plan['hero']['moves']:
            speed, reach = speed * .5, 40
        does = thing.get('does', 'still')
        if does == 'swoop':
            place(scene, thing, x, y - 158, speed=speed, reach=reach)
        elif does in ('fly', 'circle'):
            place(scene, thing, x, y - r - 26, speed=speed, reach=reach if does == 'fly' else 40)
        elif does == 'fall':
            place(scene, thing, x, y - r, speed=150 * thing.get('pace', 1.0), reach=wide * .3)
        elif thing['role'] in ('foe', 'hazard'):
            place(scene, thing, x + (30 if does == 'still' else 0), y - r + 2, speed=speed, reach=reach)
        elif thing['role'] == 'post':
            place(scene, thing, x - 40, y - r)
        else:
            place(scene, thing, x, y - r)
    x, y, wide, *_ = floors[-1]
    for thing in boss:
        place(scene, thing, x - 20, y - size(thing) + 3, speed=90, reach=wide / 2 - 130)
    for thing in spread(plan, {'zone'}):
        spot = floors[max(1, len(floors) // 2)]
        place(scene, thing, spot[0] - spot[2] / 2 - 40, spot[1] - 70, reach=90)
    goal = plan['goal']
    if goal['kind'] != 'survive':
        place(scene, dict(goal, role='goal'), x + wide / 2 - 60 if not up else x, y - size(dict(goal, role='goal')) + 3)
    if head:
        # They come before the floors, whose order is the way through the level
        front = Scene(plan['folder'])
        front.uses, front.names = scene.uses, scene.names
        for spot, thing in head:
            front.node(thing['name'], script='floor.gd', position=spot, size=(42, 42), does='wall', look=thing['look'], tint=thing['tint'])
        scene.rows[1:1] = front.rows
    return scene


def maze(cols, rows, dice, loops):
    """Which walls are open: a set of pairs of cells."""
    open_, seen, stack = set(), {(0, 0)}, [(0, 0)]
    while stack:
        c = stack[-1]
        near = [n for n in ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1)) if 0 <= n[0] < cols and 0 <= n[1] < rows and n not in seen]
        if near:
            n = dice.choice(near)
            open_.add(frozenset((c, n)))
            seen.add(n)
            stack.append(n)
        else:
            stack.pop()
    shut = [frozenset((a, b)) for x in range(cols) for y in range(rows) for a, b in (((x, y), (x + 1, y)), ((x, y), (x, y + 1))) if b[0] < cols and b[1] < rows and frozenset((a, b)) not in open_]
    return open_, dice.sample(shut, min(loops, len(shut)))


def field(plan, level, dice, ease):
    scene = Scene(plan['folder'])
    shape, ground, goal = plan['shape'], plan['ground'], plan['goal']
    foes = mixed(spread(plan, {'foe', 'hazard'}))
    boss = [t for t in plan['things'] if t['role'] == 'boss'] if level == plan['levels'] - 1 or not foes and not plan['waves'] and not plan['timer'] else []
    rest = mixed(spread(plan, {'pickup'})) + mixed(spread(plan, {'friend', 'shop', 'post', 'hide', 'chore', 'stall', 'zone'} if shape in ('open', 'wide') else {'friend', 'shop', 'post', 'hide', 'chore', 'stall'}))
    three = plan['view'] != '2d'
    logs = []
    walls, floors, spots, danger, start, finish = [], [], [], [], (90, 280), (880, 280)
    area = (0, 64, 960, 440)
    dark = {}
    if shape == 'islands':
        x, y, top = 480, 0, 0
        floors.append((x, y, 260, 220, top, 'still'))
        need = max(6 + level, len(foes) + len(boss) + 3)
        extra = list(plan['floors'])
        for i in range(need):
            does = extra.pop(0) if extra and i % 2 else 'still'
            deep = dice.randint(150, 190) if does == 'still' else 120
            wide = dice.randint(170, 220) if does == 'still' else 120
            if i in range(1, 1 + len(foes)) and does == 'still':
                wide, deep = 280, 230
            if i == need - 1:
                wide, deep = (420, 330) if boss else (240, 200)
            y -= floors[-1][3] / 2 + deep / 2 + round((58 + 6 * min(level, 4)) * ease)
            x = min(760, max(200, x + dice.randint(-110, 110)))
            top = max(-20, min(90, top + dice.choice((-1, 1, 1)) * dice.randint(8, 34)))
            floors.append((x, y, wide, deep, top, does))
        solid = [f for f in floors if f[5] == 'still']
        start, finish = (x := floors[0][0], floors[0][1] + 40), solid[-1]
        for i, thing in enumerate(foes):
            f = solid[1 + i % max(1, len(solid) - 2)]
            still = thing.get('does', 'still') == 'still'
            place(scene_later := scene, thing, f[0] + (f[2] * .22 if still else 0), f[1], height=f[4], speed=55 * thing.get('pace', 1.0), reach=f[2] / 2 - 34, level_way=True)
        for i, thing in enumerate(rest):
            f = solid[1 + (i * max(1, round((len(solid) - 2) / max(1, len(rest)))) + i // max(1, len(solid) - 2)) % max(1, len(solid) - 2)]
            place(scene, thing, f[0] + (-.3, .3, -.3, .3, 0)[i // max(1, len(solid) - 2) % 5] * f[2], f[1] + (.28, .28, -.3, -.3, -.34)[i // max(1, len(solid) - 2) % 5] * f[3], height=f[4])
        for i, thing in enumerate(spread(plan, {'block'})[:max(1, len(solid) - 2)]):
            f = solid[1 + i]
            logs.append((f[0], f[1], round(f[2] * .86), 24, f[4] + 28, thing))
        for thing in boss:
            place(scene, thing, finish[0], finish[1] - 40, height=finish[4], reach=finish[2] / 2 - 80, speed=80)
        if goal['kind'] != 'survive':
            place(scene, dict(goal, role='goal'), finish[0], finish[1] - finish[3] / 2 + 50, height=finish[4])
        low = min(f[1] - f[3] / 2 for f in floors)
        area = (0, low - 60, 960, floors[0][3] - low + 60)
        root = [f'metadata/area = {lit(area)}']
    elif shape == 'pier':
        # Planks in the water; what is fished for swims beside them
        area = (330, 64, 300, 640)
        start = (480, 620)
        fish = [t for t in rest if t.get('verb') == 'fish']
        for i, thing in enumerate(fish):
            side = i % 3
            x = (area[0] - 48, area[0] + area[2] + 48, dice.randint(400, 560))[side]
            y = area[1] - 44 if side == 2 and i < 3 else area[1] + 70 + (i // 2) * 120 % (area[3] - 160)
            place(scene, thing, x if y > area[1] or side == 2 else area[0] - 48, y, height=-46.0)
        others = [t for t in [*foes, *rest] if t.get('verb') != 'fish']
        for i, thing in enumerate(others):
            place(scene, thing, 400 + 160 * (i % 2), area[1] + 60 + (area[3] - 220) * i / max(1, len(others)), speed=55 * thing.get('pace', 1.0), reach=50)
        if goal['kind'] == 'reach':
            place(scene, dict(goal, role='goal'), 480, area[1] + 50)
        root = [f'metadata/area = {lit(area)}', 'metadata/pier = true']
    elif shape == 'slope':
        long = 2300 + 350 * level
        area = (130, 0, 700, long)
        start, finish = (480, long - 70), (480, 90)
        walls = []
        rows = mixed(foes)
        gap = (long - 560) / max(1, len(rows))
        for i, thing in enumerate(rows):
            still = thing.get('does', 'still') == 'still'
            y = long - 420 - gap * (i + .3)
            place(scene, thing, dice.randint(210, 750) if still else 480, y, speed=70 * thing.get('pace', 1.0), reach=230, level_way=True)
        gap = (long - 480) / max(1, len(rest))
        x = 480
        for i, thing in enumerate(rest):
            x = min(760, max(200, x + dice.randint(-150, 150)))
            place(scene, thing, x, long - 300 - gap * i)
        place(scene, dict(goal, role='goal'), *finish)
        root = [f'metadata/area = {lit(area)}']
    else:
        many = len(foes) + len(rest)
        if shape in ('maze', 'rooms'):
            rooms = shape == 'rooms'
            cols, rows = ROOMS[plan['rooms']] if rooms else (7, 4) if level == 0 and many < 13 else (9, 5) if many < 24 else (11, 6)
            wide, high = (560, 450) if rooms else (960 / 7, 440 / 4)
            area = (0, 64, cols * wide, rows * high)
            open_, loops = maze(cols, rows, dice, 1 if rooms else 3 + len(foes))
            near = {}
            for pair in [*open_, *loops]:
                a, b = tuple(pair)
                near.setdefault(a, []).append(b)
                near.setdefault(b, []).append(a)
            far, line = {(0, 0): 0}, [(0, 0)]
            for c in line:
                for n in near[c]:
                    if n not in far:
                        far[n] = far[c] + 1
                        line.append(n)
            middle = lambda c: (area[0] + (c[0] + .5) * wide, area[1] + (c[1] + .5) * high)
            last = line[-1]
            door = next((t for t in plan['things'] if t.get('power') == 'key'), None)
            if door:
                # The last cell has one way in, and that is the door
                for n in near[last][1:]:
                    loops = [p for p in loops if p != frozenset((last, n))]
                    if frozenset((last, n)) in open_ and len(near[last]) > 1:
                        door = None
            joined = open_ | set(loops)
            for cx in range(cols):
                for cy in range(rows):
                    x, y = middle((cx, cy))
                    if cx + 1 < cols and frozenset(((cx, cy), (cx + 1, cy))) not in joined:
                        walls.append((x + wide / 2, y, 16, high + 16, 'wall'))
                    if cy + 1 < rows and frozenset(((cx, cy), (cx, cy + 1))) not in joined:
                        walls.append((x, y + high / 2, wide + 16, 16, 'wall'))
            if rooms:
                # A doorway in the middle of each wall between two rooms
                for pair in joined:
                    (ax, ay), (bx, by) = map(middle, sorted(pair))
                    x, y = (ax + bx) / 2, (ay + by) / 2
                    for side in (-1, 1):
                        if ax != bx:
                            walls.append((x, y + side * (high / 4 + 32), 16, high / 2 - 48, 'wall'))
                        else:
                            walls.append((x + side * (wide / 4 + 32), y, wide / 2 - 48, 16, 'wall'))
            if 'shutter' in plan['floors']:
                # Doors that open and shut by themselves, on the way to the end
                road, c = [], last
                while c != (0, 0):
                    before = next(n for n in near[c] if far.get(n, 99) == far[c] - 1 and frozenset((c, n)) in joined)
                    road.append((before, c))
                    c = before
                road = road[1:-1] if door else road[:-1] or road
                for a, b in dice.sample(road, min(len(road), 2 + level)):
                    (ax, ay), (bx, by) = middle(a), middle(b)
                    walls.append(((ax + bx) / 2, (ay + by) / 2, 14 if ax != bx else 112 if rooms else wide - 16, (112 if rooms else high - 16) if ax != bx else 14, 'shutter'))
            if door:
                gate = next(n for n in near[last] if frozenset((last, n)) in joined)
                (ax, ay), (bx, by) = middle(last), middle(gate)
                walls.append(((ax + bx) / 2, (ay + by) / 2, 14 if ax != bx else 112 if rooms else wide - 16, (112 if rooms else high - 16) if ax != bx else 14, 'door'))
            start, finish = middle((0, 0)), middle(last)
            if rooms:
                # Several places in each room, away from the doorways
                near_to = [(sx * 170, sy * 130) for sx in (-1, 0, 1) for sy in (-1, 1)]
                dice.shuffle(near_to)
                inside = [c for c in line if c != last]
                spots = [(middle(c)[0] + dx, middle(c)[1] + dy) for dx, dy in near_to for c in (inside if (dx, dy) == near_to[0] else inside)]
                calm = [s for s in spots if math.hypot(s[0] - start[0], s[1] - start[1]) > 260]
                for thing in foes:
                    x, y = calm.pop(0)
                    spots.remove((x, y))
                    place(scene, thing, x, y, speed=(56 + 4 * level) * thing.get('pace', 1.0), reach=80, level_way=True)
                step = max(1, len(spots) / max(1, len(rest)))
                for k, thing in enumerate(rest):
                    place(scene, thing, *spots[int(k * step) % len(spots)])
                for thing in boss:
                    place(scene, thing, finish[0], finish[1] - 90, reach=110, speed=80)
                foes, rest = [], []
                finish = finish[0], finish[1] + 130 if boss else finish[1]
            cells = [c for c in line[1:] if c != last]
            for thing in boss if not rooms else []:
                # In a maze it waits in the cell before the way out
                gate_ = next((n for n in near[last] if frozenset((n, last)) in open_ and n in cells), cells[-1])
                cells = [c for c in cells if c != gate_] or cells
                place(scene, thing, *middle(gate_), reach=34, speed=60)
            danger = [c for c in cells if far[c] > 1]
            dice.shuffle(danger)
            taken = danger[:len(foes)]
            for c, thing in zip(taken, foes):
                x, y = middle(c)
                flat = [n for n in near[c] if n[1] == c[1] and frozenset((c, n)) in joined]
                tall = [n for n in near[c] if n[0] == c[0] and frozenset((c, n)) in joined]
                sideways = len(flat) >= len(tall)
                still = thing.get('does', 'still') == 'still'
                place(scene, thing, x + (0 if sideways and not still else 28), y + (24 if sideways or still else 0), speed=(52 + 4 * level) * thing.get('pace', 1.0),
                      reach=34 if thing.get('does') in ('patrol', 'wander', 'fly', 'hop', 'circle') else 90, level_way=sideways)
            free = [c for c in cells if c not in taken] or cells
            step = max(1, len(free) / max(1, len(rest)))
            order = [free[int(k * step) % len(free)] for k in range(len(rest))]
            for k, (c, thing) in enumerate(zip(order, rest)):
                x, y = middle(c)
                place(scene, thing, x - 22 + 22 * (k // max(1, len(free))), y - (14 if thing['role'] == 'pickup' else 6))
        else:
            road = plan.get('road')
            if road or shape == 'wide' or many > 16 or plan['options'].get('rise') and shape == 'open':
                area = (0, 64, 1680, 900)
            ax, ay, aw, ah = area
            rim = 160 if plan['options'].get('rise') and shape != 'track' else 50          # what comes in from the borders covers nothing that is needed
            start = (ax + max(90, rim), ay + ah / 2)
            finish = (ax + aw - max(90, rim), ay + ah / 2)
            way = []
            if road:
                # One long bend after another, drawn anew for each level
                turns = [(x + dice.randint(-45, 45), y + dice.randint(-32, 32)) for x, y in BENDS]
                way = curve(turns)
                start = turns[0]
                for i, (x, y) in enumerate(turns[1:] + turns[:1]):
                    last = i == len(turns) - 1
                    scene.node('Gate', script='thing.gd', position=(x, y), role='gate', label='finish line' if last else 'gate', look='finishflag' if last else 'flag', tint='white' if last else 'gold', size=62.0)
            elif shape == 'track':
                walls.append((480, 284, 470, 150, 'wall'))
                start = (250, 440)
                gates = ((480, 432), (800, 420), (846, 284), (800, 140), (480, 134), (160, 140), (112, 284), (160, 420))
                many_gates = max(3, min(8, plan['gates']))
                for i, (x, y) in enumerate(gates[int(i * 8 / many_gates)] for i in range(many_gates)):
                    last = i == many_gates - 1
                    scene.node('Gate', script='thing.gd', position=(x, y), role='gate', label='finish line' if last else 'gate', look='finishflag' if last else 'flag', tint='white' if last else 'gold', size=46.0)
            used = [(*start, 130), (*finish, 90)]

            def spot(room, tries=300):
                best = None
                for k in range(tries):
                    if road and room != 45:
                        x, y = way[dice.randint(6, len(way) - 7)]
                        x, y = x + dice.randint(-34, 34), y + dice.randint(-34, 34)
                    elif road:
                        x, y = ax + dice.uniform(rim, aw - rim), ay + dice.uniform(rim, ah - rim)
                        if min(math.hypot(x - a, y - b) for a, b in way) < 125:
                            continue
                    elif shape == 'track':
                        turn = dice.random() * math.tau
                        x, y = 480 + 368 * math.cos(turn), 284 + 160 * math.sin(turn)
                        if abs(x - 480) < 260 and abs(y - 284) < 104:
                            continue
                    else:
                        x, y = ax + dice.uniform(rim, aw - rim), ay + dice.uniform(rim - 2, ah - rim + 2)
                    gap = min(math.hypot(x - a, y - b) - r - room for a, b, r in used)
                    if best is None or gap > best[0]:
                        best = gap, x, y
                    if gap > 0:
                        break
                used.append((best[1], best[2], room))
                return best[1], best[2]

            for thing in boss:
                used.append((ax + aw * .68, ay + ah / 2, 110))
                place(scene, thing, ax + aw * .68, ay + ah / 2, reach=120, speed=80)
            if shape != 'track' or road:
                blocks = 16 if road else plan['walls']['count'] * (3 if aw > 960 else 1)
                for _ in range(blocks):
                    x, y = spot(44 if not road else 45)
                    s = dice.randint(44, 58)
                    walls.append((x, y, s, s, 'wall'))
            shut = []
            for thing in foes:
                still = thing.get('does', 'still') == 'still'
                x, y = spot(44 if still else 74)
                shut += [(x, y)] if still else []
                place(scene, thing, x, y, speed=thing.get('speed', 118) if thing.get('does') == 'lap' else (60 + 5 * level) * thing.get('pace', 1.0), reach=70 if thing.get('does') != 'sleep' else 64, level_way=dice.random() < .5)
            for thing in rest:
                x, y = spot(34)
                place(scene, thing, x, y)
            if goal['kind'] == 'cover':
                patch = next((t for t in plan['things'] if t['role'] == 'patch'), dict(goal, role='patch'))
                for i in range(int(aw // 64)):
                    for k in range(int(ah // 62)):
                        x, y = ax + 64 * i + 32, ay + 62 * k + 34
                        if all(abs(x - w[0]) > w[2] / 2 + 26 or abs(y - w[1]) > w[3] / 2 + 26 for w in walls) and all(math.hypot(x - a, y - b) > 52 for a, b in shut) and math.hypot(x - start[0], y - start[1]) > 40:
                            place(scene, dict(patch, points=1), x, y)
        if goal['kind'] == 'reach' or goal.get('exit'):
            place(scene, dict(goal, role='goal'), *finish[:2])
        root = [f'metadata/area = {lit(area)}']
        if plan.get('road') and shape == 'track':
            root += [f'metadata/road = PackedVector2Array({", ".join(f"{x:.0f}, {y:.0f}" for x, y in way)})', f'metadata/road_tint = {lit(plan["road"]["tint"])}']
    if shape == 'rooms':
        root.append(f'metadata/rooms = {lit(tuple(map(float, ROOMS[plan["rooms"]])))}')
    head = Scene(plan['folder'])
    head.uses, head.names = scene.uses, scene.names
    head.rows = [f'\n[node name="Level{level + 1}" type="Node2D"]', *root]
    head.node('Start', kind='Marker2D', position=start[:2])
    for thing in spread(plan, {'pal'}):
        place(head, thing, start[0] - 30, start[1] + 20)
    for x, y, wide, deep, top, does in floors:
        head.node('Floor', script='floor.gd', position=(x, y), size=(wide, deep), does=does, look=ground['look'], tint=ground['tint'], top=float(top), sway=50.0, phase=round(dice.random() * 3, 2))
    for x, y, wide, deep, top, thing in logs:
        head.node(thing['name'], script='floor.gd', position=(x, y), size=(wide, deep), does='wall', look='wood', tint=thing['tint'], top=float(top))
    for x, y, wide, high, does in walls:
        head.node('Door' if does in ('door', 'shutter') else 'Wall', script='floor.gd', position=(x, y), size=(wide, high), does=does, look=plan['walls']['look'] if shape in ('open', 'wide') or plan.get('road') else ground['look'], tint=plan['walls']['tint'] if shape in ('open', 'wide') or plan.get('road') else ground['tint'])
    head.rows += scene.rows
    return head


def files(plan, ease=1.0):
    """Every file of the game's folder: name to text."""
    folder, kind = plan['folder'], plan['kind']
    out = {}
    walks = kind in ('trail', 'field')
    names = ['art.gd', 'fx.gd', 'game.gd', 'hud.gd', 'sky.gd', 'sound.gd'] + (['floor.gd', 'hero.gd', 'thing.gd', 'world.gd', 'ghost.gd', 'rise.gd', kind + '.gd'] + (['solid.gd'] if plan['view'] != '2d' else []) if walks else ['board.gd', kind + '.gd'])
    for name in names:
        out[name] = (PLAY / name).read_text('utf-8')
    looks = {plan['hero']['look'], plan['goal']['look'], 'heart', 'clock', 'star', 'ball', 'bolt', 'flag', 'key', plan['options'].get('cover', {}).get('look', 'star')}
    looks |= {plan['options'][k]['look'] for k in ('reward',) if plan['options'].get(k)}
    looks |= {plan['options']['mascot']['look']} if plan['options'].get('mascot') else set()
    looks |= {'finishflag'} if plan['shape'] == 'track' else set()
    looks |= {plan['raft']['look']} if plan.get('raft') else set()
    looks |= {plan['ground']['figure']} if plan['ground'].get('figure') else set()
    looks |= {plan['hero']['with']['look']} if plan['hero'].get('with') else set()
    looks |= {t['look'] for t in plan['things']} | {plan['hero']['shot']['look'], plan['walls']['look']} | set(plan['looks']) | ({plan['options']['ending']['look']} if plan['options'].get('ending') else set()) | ({plan['waves']['look']} if plan['waves'] else set())
    if plan['view'] != '2d':
        around = SCENERY.get(plan['theme'], ('tree', 'bush'))
        ready = json.loads((PLAY / 'models.json').read_text('utf-8'))
        used = [n for n in ready if n in around or n in looks]
        looks |= {n for n in around if n not in ready}
        out['models.gd'] = ('extends RefCounted\n# Ready-made models: size, height, packed points, own colour. Made with the Blender part of TerpPilot.\n'
                            f'const SCENERY := {json.dumps([[n, "" if n in ready else gamelooks.LOOKS[n][0]] for n in around])}\nconst DATA := {{\n'
                            + ''.join(f'\t{json.dumps(n)}: {json.dumps([ready[n]["raw"], ready[n]["tall"], ready[n]["data"], gamelooks.LOOKS[n][0] if n in gamelooks.LOOKS else ""])},\n' for n in used) + '}\n')
    shapes = {name: gamelooks.LOOKS[name][1] for name in sorted(looks) if name in gamelooks.LOOKS}
    out['looks.gd'] = 'extends RefCounted\n# The figures of this game: c circle, e ellipse, r box, l line, p polygon, in a box from -1 to 1\nconst FIGURES := {\n' + ''.join(f'\t{json.dumps(k)}: {json.dumps(v)},\n' for k, v in shapes.items()) + '}\n'
    main = Scene(folder)
    levels = []
    if walks:
        for level in range(plan['levels']):
            dice = random.Random(f'{plan["title"]} {level} {ease} {plan.get("seed", 0)}')
            made = (trail if kind == 'trail' else field)(plan, level, dice, ease)
            out[f'Level{level + 1}.tscn'] = made.text()
            levels.append(main.use(f'Level{level + 1}.tscn', 'PackedScene'))
    hero, goal = plan['hero'], plan['goal']
    main.node(folder, '', 'game.gd', title=plan['title'], theme=plan['theme'], view=plan['view'], lives=plan['lives'], timer=plan['timer'], level_count=plan['levels'],
              level_scenes=Raw(f'Array[PackedScene]([{", ".join(levels)}])'), goal={k: goal[k] for k in ('kind', 'name', 'look', 'tint', 'count')},
              hero={k: hero[k] for k in ('name', 'look', 'tint', 'shot', 'with') if k in hero}, options=plan['options'], rules=Raw(f'Array[Dictionary]({lit(plan["rules"])})'), slot=plan['slot'])
    main.node('Sky', kind='CanvasLayer', layer=-1)
    main.node('Back', 'Sky', 'sky.gd')
    fields = dict(plan['board'])
    if walks:
        light = hero.get('gravity', 1.0)
        fields = dict(gravity=round(1240.0 * light, 1), speed=round((250.0 if kind == 'trail' else 215.0) * hero['speed'], 1), jump=round((500.0 if kind == 'trail' else 430.0) * math.sqrt(hero['jump'] * light), 1),
                      moves=Raw(f'PackedStringArray({lit(hero["moves"])[1:-1]})'), waves={**plan['waves'], 'size': 20.0} if plan['waves'] else {})
        if kind == 'trail':
            fields['way'] = 'up' if plan['shape'] == 'up' else 'across'
            if plan.get('spine'):
                fields['spine'] = plan['spine']['tint']
        else:
            fields.update(hollow=plan['shape'] == 'islands', icy=plan['icy'], hover=16.0 if 'fly' in hero['moves'] else 0.0)
    main.node('World', script=kind + '.gd', **fields)
    for i, extra in enumerate(plan.get('extras', ())):
        if not i:
            out['extra.gd'] = (PLAY / 'extra.gd').read_text('utf-8')
            main.node('Extras')
        out[f'extra{i + 1}.gd'] = extra['script']
        main.node(extra['name'], 'Extras', f'extra{i + 1}.gd')
    main.node('Camera', kind='Camera2D', position=(480, 270))
    main.node('Front', kind='CanvasLayer', layer=1)
    main.node('Fx', 'Front', 'fx.gd')
    main.node('HUD', kind='CanvasLayer', script='hud.gd', layer=2)
    main.node('Sound', kind='Node', script='sound.gd')
    out[folder + '.tscn'] = main.text().replace('[node name="Hud"', '[node name="HUD"')
    return out
