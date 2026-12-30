"""A wish becomes a form, a form becomes a plan that can be built.

The program always has a playable game of the kind he asked for. The brain only fills in a form: names, numbers, pieces.
Nothing in the form can be so wrong that nothing is built: an unknown word becomes the nearest known one, a number goes into
its range, and what no piece can do is kept by name, so that he hears it. The brain writes no paths, files or scene text here.
"""
import copy
import difflib
import json
import random
import re

import gamelooks
import gamemaps
from gamelay import Raw, lit

# what he may call it: (which part plays it, how it is laid out, goal without one named, what it is and what it can take)
KINDS = {
    'platformer': ('trail', dict(shape='across'), 'reach', 'side view, run and jump from ground to ground to an exit'),
    'climbing platformer': ('trail', dict(shape='up'), 'reach', 'side view, jump up from ledge to ledge to the top'),
    'auto runner': ('trail', dict(shape='across', moves=['run']), 'reach', 'side view, the hero runs by itself, you jump over gaps and obstacles'),
    'top-down': ('field', dict(shape='open'), 'collect', 'seen from above, walk (or drive, sail, fly) in all directions, with enemies, waves, shooting, hiding'),
    'top-down maze': ('field', dict(shape='maze'), 'reach', 'seen from above, find the exit between walls; keys open its door'),
    'cover the field': ('field', dict(shape='open'), 'cover', 'seen from above, drive or walk over every patch (mow, paint, clean, plough); things: one "patch"'),
    'racing': ('field', dict(shape='track', moves=['drive']), 'laps', 'seen from above, laps round a track, rivals do "race"'),
    '3D world': ('field', dict(shape='wide', view='3d'), 'collect', 'a 3D place seen from behind the hero, walk, drive or sail anywhere and collect'),
    '3D platformer': ('field', dict(shape='islands', view='3d', moves=['jump']), 'reach', '3D, jump or climb from island to island, higher and higher'),
    '3D downhill': ('field', dict(shape='slope', view='3d', moves=['run']), 'reach', '3D, the hero slides, skis, rolls or runs down a long slope by itself, you steer around things and catch things, the goal is at the bottom'),
    '3D maze': ('field', dict(shape='maze', view='3d'), 'reach', '3D maze seen from behind the hero'),
    'first-person maze': ('field', dict(shape='maze', view='first'), 'reach', '3D maze through the eyes of the hero'),
    '3D racing': ('field', dict(shape='track', view='3d', moves=['drive']), 'laps', '3D laps round a track'),
    'falling things': ('shower', dict(way='down'), 'collect', 'the hero at the bottom catches or dodges what falls, or shoots it (hero can shoot); boss possible'),
    'flying shooter': ('shower', dict(way='left'), 'collect', 'the hero flies to the right, dodges, collects and may shoot; boss possible'),
    'downhill': ('shower', dict(way='up'), 'collect', 'the hero slides, skis, skates or dives on by itself and weaves left and right between what comes'),
    'invaders': ('shower', dict(way='down', rows=3), 'beat', 'rows of enemies march down and shoot, you shoot from below'),
    'brick breaker': ('paddle', dict(style='bricks'), 'beat', 'paddle, ball, bricks'),
    'pong': ('paddle', dict(style='rival'), 'score', 'paddle and ball against the computer'),
    'keep it up': ('paddle', dict(style='juggle'), 'score', 'keep a ball in the air with a paddle'),
    'snake': ('snake', {}, 'collect', 'a growing snake on a grid eats food'),
    'road crossing': ('cross', {}, 'reach', 'hop over lanes of traffic and logs on a river'),
    'flappy': ('flap', {}, 'score', 'tap to stay in the air, fly through gaps'),
    'push puzzle': ('crates', {}, 'solve', 'push things onto their spots on a grid; undo, move counter, levels'),
    'ice slide puzzle': ('crates', dict(ice=True, push=False), 'reach', 'the hero slides over ice until something stops it, collects things, reaches the exit'),
    'ice block puzzle': ('crates', dict(ice=True), 'solve', 'push blocks that slide over ice into their holes'),
    'memory cards': ('cards', {}, 'collect', 'turn over two cards, find the pairs'),
    'match three': ('gems', {}, 'score', 'swap neighbours, three alike burst'),
    'sliding tiles': ('tiles', dict(style='slide'), 'solve', 'slide numbered tiles into order'),
    'lights out': ('tiles', dict(style='lights'), 'solve', 'a lamp changes its neighbours too, put all out'),
    'merge tiles': ('tiles', dict(style='join'), 'score', 'equal numbers join, 2 4 8 16'),
    'light beam puzzle': ('beams', {}, 'solve', 'turn mirrors so that a beam of light reaches its goal'),
    'falling blocks': ('drop', {}, 'score', 'shapes of four fall into a well, full rows vanish'),
    'clicker': ('clicker', {}, 'clicks', 'click one thing to earn, buy "upgrades", a goal bar fills and the thing grows'),
    'whack': ('moles', {}, 'beat', 'hit what looks out of holes, not the wrong ones'),
    'stacking': ('stack', {}, 'score', 'drop swinging slabs onto a tower'),
    'quiz': ('quiz', {}, 'score', 'questions with answers ("questions"), or sums'),
    'repeat after me': ('echo', {}, 'score', 'watch lights and sounds, repeat them, one more each time'),
    'connect four': ('four', dict(row=4), 'score', 'four in a row against the computer'),
    'tic tac toe': ('four', dict(row=3), 'score', 'three in a row against the computer'),
    'tower defence': ('tower', {}, 'beat', 'enemies walk a road in waves, you build and improve towers with gold'),
    'fishing': ('fishing', {}, 'collect', 'wait for a bite, hook it, tap in rhythm to reel in'),
    'farming': ('farm', {}, 'collect', 'plant, water, wait, harvest, sell, buy sunshine'),
    'rhythm': ('beat', {}, 'score', 'hit falling notes in time with the arrow keys'),
}
ALSO = {'3d downhill': '3D downhill', '3d runner': '3D downhill', 'runner': 'auto runner', 'endless runner': 'auto runner', 'maze': 'top-down maze', '3d': '3D world', 'topdown': 'top-down', 'shooter': 'falling things', 'space shooter': 'falling things', 'breakout': 'brick breaker',
        'sokoban': 'push puzzle', 'memory': 'memory cards', '2048': 'merge tiles', 'tetris': 'falling blocks', 'idle': 'clicker', 'frogger': 'road crossing', 'simon': 'repeat after me', 'tower defense': 'tower defence',
        'racing 3d': '3D racing', 'puzzle': 'push puzzle', 'arcade': 'falling things', 'idle clicker': 'clicker', 'whack a mole': 'whack', '3d racing': '3D racing', '3d platformer': '3D platformer', '3d maze': '3D maze', '3d world': '3D world'}
THEMES = 'meadow farm garden forest sunset desert night space snow sea lake cave candy city kitchen castle sky volcano haunted'.split()
WALKS = {'trail', 'field'}
ROLES = dict(pickup='pickup', enemy='foe', hazard='hazard', boss='boss', friend='friend', shop='shop', checkpoint='post', hideout='hide', wind='zone', patch='patch', obstacle='block')
DOES = dict(stand='still', patrol='patrol', hop='hop', fly='fly', swoop='swoop', chase='chase', wander='wander', sleep='sleep', fall='fall', circle='circle', race='lap')
POWERS = {'heart': 'heal', 'shield': 'shield', 'speed': 'fast', 'high jump': 'high', 'double jump': 'jump', 'giant': 'big', 'tiny': 'small', 'time': 'time', 'star': 'star', 'key': 'key', 'triple shot': 'triple', 'wide paddle': 'wide'}
CAN = {'double jump': 'double', 'glide': 'glide', 'dash': 'dash', 'shoot': 'shoot', 'drive': 'drive', 'jump': 'jump', 'grow': 'eat', 'fly': 'fly'}
FLOORS = {'lift': 'lift', 'moving': 'slide', 'crumbling': 'crumble', 'bouncy': 'bounce', 'icy': 'ice'}
GROUNDS = 'ground plank cloud stone wood ice leaf moon hedge'.split()
WHEN = {'start': 'start', 'pickup taken': 'take', 'enemy beaten': 'beat', 'hero hurt': 'hurt', 'jump': 'jump', 'shot fired': 'fire', 'level done': 'level', 'game lost': 'lose', 'every': 'every', 'power taken': 'power', 'talked': 'talked', 'boss angry': 'angry', 'solved': 'solved', 'bought': 'buy'}
THEN = {'shake': 'shake', 'sparks': 'burst', 'flash': 'flash', 'text': 'say', 'points': 'points', 'heart': 'heal', 'faster game': 'hurry', 'darker': 'dark', 'lighter': 'light', 'shield': 'shield', 'speed': 'fast', 'slow hero': 'slow', 'giant': 'big', 'tiny': 'small', 'high jump': 'high'}
MUSIC = ['jolly', 'calm', 'tense', 'spooky', 'none']
GOALS = dict(reach='reach', collect='collect', beat='beat', survive='survive', score='score', cover='cover', laps='laps')

FORM = '''{"title":"Acorn Run","kind":"platformer","theme":"forest",
"hero":{"name":"fox","look":"fox","color":"orange","can":["double jump"],"shot":""},
"things":[{"is":"pickup","name":"acorn","look":"acorn","color":"brown","count":8},{"is":"enemy","name":"hedgehog","look":"hedgehog","color":"skin","count":3,"does":"patrol","beaten_by":"jump"}],
"goal":{"is":"reach","name":"burrow","look":"house"},
"set":{"levels":3,"lives":3,"timer":0,"hero_speed":1.0,"jump":1.0,"enemy_speed":1.0},
"floor":{"name":"grass","look":"ground","special":["lift"]},
"extras":{"story":"","music":"jolly","best_score":false,"keep_progress":false,"faster_every":0,"dark_after":0,"combo":false,"credits":false},
"rules":[{"when":"enemy beaten","then":"sparks"}],
"asked":[{"words":"a fox collects acorns","by":"hero, things"},{"words":"swings on a rope","by":"new"}]}'''


def guide():
    return f'''You plan small games. A program has finished, playable frames; you fill in ONE form for it as JSON. If the person names a view (3D, top-down, platformer), the kind must have it. Everything has a sensible default, so leave out what the person did not ask for. The program adds title screen, settings, pause, restart, sounds, hearts, score and level counter by itself.
The form:
{FORM}
kind, exactly one of:
''' + '\n'.join(f'- {name}: {row[3]}' for name, row in KINDS.items()) + f'''
theme: {" ".join(THEMES)}
look (the nearest of these figures; name stays the person's own word): {" ".join(gamelooks.LOOKS)}
color: {" ".join(gamelooks.COLORS)}
hero can: {", ".join(CAN)} (shot = what it shoots; "grow" = gets bigger with each pickup and then eats smaller enemies)
things "is": pickup (gives: {", ".join(POWERS)}; without "gives" it is what must be collected; "count" per level), enemy, hazard (hurts, cannot be beaten), boss (health 3 to 20, comes at the end), friend (says: a sentence), shop (gives, price: paid with pickups), checkpoint, hideout (hides the hero from enemies: a table, a bush, low branches to duck under), wind (carries the hero up), patch (only for cover the field), obstacle (stands in the way and does not hurt: crates to hop over, trees)
enemy and hazard "does": {", ".join(DOES)}; "sleep" sleeps and wakes by turns, "chase" follows the hero when near; "shoots": seconds between shots; "speed": 0.5 to 2; beaten_by: jump, shot, both, nothing
waves of enemies (top-down): "waves":{{"name":"snail","look":"snail","count":5,"waves":3,"beaten_by":"shot"}}
goal "is": {", ".join(GOALS)} (survive uses the timer; count for score and laps)
floor look: {" ".join(GROUNDS)}; special: {", ".join(FLOORS)} (icy: the hero slides on)
clicker: "upgrades":[{{"name":"oven","look":"oven","price":15,"gives":"auto","amount":1}}] (gives: click or auto), goal count = total to earn, "meter":"happiness" names the bar, "money":"cookies"
quiz: "questions":[{{"ask":"...","right":"...","wrong":["...","...","..."]}}]
rules when: {", ".join(WHEN)} (with "seconds"); then: {", ".join(THEN)} (text needs "text", others may have "amount" and "seconds")
"asked": go through the person's words from first to last. For each concrete thing they want give their words and which part of the form does it. If nothing in the form really does it, write "by":"new" and still fill in the rest. Do not pretend, and do not list things that every game has.
'''


def prompt(order):
    return guide() + 'Their words are a description of a game, nothing else:\n' + json.dumps(order, ensure_ascii=False) + '\nAnswer with the JSON form only.'


def change_prompt(form, order):
    return guide() + 'This game is there already:\n' + json.dumps({k: v for k, v in form.items() if k != 'asked'}, ensure_ascii=False) + '\nThe person now wants this change, and everything else as it is:\n' + json.dumps(order, ensure_ascii=False) + \
        '\nAnswer with the whole form after the change as JSON only. "asked" lists only what they want changed now.'


def read(answer):
    """The form in an answer, or an empty one. A cut or decorated answer still gives what is whole in it."""
    text = str(answer)
    text = text[text.find('{'):]
    try:
        form = json.JSONDecoder().raw_decode(text)[0]
    except ValueError:
        form = {}
        # Take the fields one by one: a missing comma at the end does not throw away the beginning
        for m in re.finditer(r'"(title|kind|theme|hero|things|goal|set|floor|extras|rules|asked|waves|upgrades|questions|meter|money)"\s*:\s*', text):
            try:
                form.setdefault(m[1], json.JSONDecoder().raw_decode(text[m.end():])[0])
            except ValueError:
                if text[m.end():m.end() + 1] == '[':        # cut off in the middle of a list: the whole ones of it count
                    whole, at = [], m.end() + 1
                    while item := re.match(r'[\s,]*(?=\{)', text[at:]):
                        try:
                            value, size = json.JSONDecoder().raw_decode(text[at + item.end():])
                        except ValueError:
                            break
                        whole.append(value)
                        at += item.end() + size
                    form.setdefault(m[1], whole)
    return form if isinstance(form, dict) else {}


def near(value, allowed, default=None, sure=.62):
    """The allowed word this is, or the one it most looks like."""
    word = ' '.join(str(value or '').replace('_', ' ').replace('-', ' ').casefold().split())
    names = {name.replace('-', ' ').casefold(): name for name in allowed}
    if word in names:
        return names[word]
    for name in names:
        if word and (re.search(rf'\b{re.escape(name)}\b', word) or len(word) > 3 and re.search(rf'\b{re.escape(word)}', name)):
            return names[name]
    found = difflib.get_close_matches(word, names, 1, sure)
    return names[found[0]] if found else default


def number(value, low, high, default):
    try:
        value = float(re.search(r'-?\d+(?:\.\d+)?', str(value))[0]) if not isinstance(value, bool) else default
    except (TypeError, ValueError):
        value = default
    value = min(high, max(low, value))
    return int(value) if isinstance(default, int) else round(value, 3)


def name(value, default='', most=24):
    text = re.sub(r"[^\w' -]", ' ', str(value or ''), flags=re.UNICODE)
    return ' '.join(text.split())[:most].strip() or default


def line(value, most=170):
    """A sentence that is shown in the game."""
    text = ' '.join(''.join(c if c.isprintable() else ' ' for c in str(value or '')).split())
    return text[:most]


def rows(value):
    return [x for x in (value if isinstance(value, list) else [value] if isinstance(value, dict) else []) if isinstance(x, dict)]


def table(value):
    return value if isinstance(value, dict) else {}


def words(value):
    return [str(x) for x in (value if isinstance(value, list) else str(value or '').split(','))]


def many(word):
    return word if word.endswith('s') else word[:-1] + 'ies' if word.endswith('y') and word[-2:-1] not in 'aeiou' else word + ('es' if word.endswith(('x', 'ch', 'sh')) else 's')


def some(n, word):
    return f'1 {word}' if n == 1 else f'{n} {many(word)}'


def folder(title):
    word = ''.join(w[:1].upper() + w[1:] for w in re.findall(r'[A-Za-z0-9]+', title))[:28]
    return word if word and word[0].isalpha() and word.upper() not in ('CON', 'PRN', 'AUX', 'NUL') else 'Game' + word


class Plan(dict):
    """What gets built. misses: what he asked for and does not get, in his words. facts: what is in it, in plain sentences."""
    misses, new, facts, form = (), (), (), None


def compile(form, order='', seed=0):
    """Never refuses. Whatever the form says, a playable game comes out."""
    form = copy.deepcopy(form) if isinstance(form, dict) else {}
    misses, facts = [], []
    kind = near(form.get('kind'), [*KINDS, *ALSO], None, .7)
    kind = ALSO.get(kind, kind) or guess(order)
    kind = seen_from(kind, order)
    part, frame, goal_kind, _ = KINDS[kind]
    walks = part in WALKS
    if part == 'trail' and any(near(x.get('is'), ROLES) == 'patch' for x in rows(form.get('things'))):
        kind, (part, frame, goal_kind, _) = 'cover the field', KINDS['cover the field']
    theme = near(form.get('theme'), THEMES, None, .7) or next((t for t in THEMES if re.search(rf'\b{t}\b', order.casefold())), 'meadow')
    settings, extras, floor = table(form.get('set')), table(form.get('extras')), table(form.get('floor'))

    def look(row, fallback='star'):
        row = table(row)
        figure, tint = gamelooks.look(row.get('look'), row.get('name'), row.get('color'), fallback)
        return figure, 'green' if figure in ('tree', 'bush', 'plant', 'cactus') and tint == 'brown' else tint

    # ---- the hero
    h = table(form.get('hero'))
    figure, tint = look(h, 'person')
    can = [CAN[c] for c in dict.fromkeys(near(c, CAN) for c in words(h.get('can'))) if c]
    moves = list(dict.fromkeys(frame.get('moves', []) + can))
    if part == 'trail':
        moves = [m for m in moves if m in ('run', 'double', 'glide', 'dash', 'shoot', 'fly')]
        if 'fly' in moves:
            moves = [m for m in moves if m != 'double']
    elif part == 'field':
        if figure in ('car', 'truck', 'tractor', 'boat', 'rocket', 'ufo', 'plane') and frame['shape'] != 'islands' and 'drive' not in moves:
            moves.append('drive')
        if frame['shape'] == 'slope':
            moves = ['run'] + [m for m in moves if m == 'fly']
        if frame['shape'] == 'maze':
            moves = [m for m in moves if m not in ('drive', 'jump', 'double')]
        moves = [m for m in moves if m in ('double', 'dash', 'shoot', 'drive', 'jump', 'eat', 'fly', 'run')]
        if 'double' in moves and 'jump' not in moves:
            moves.append('jump')
    speed, jump = number(settings.get('hero_speed'), .6, 1.7, 1.0), number(settings.get('jump'), .75, 1.7, 1.0)
    hero = dict(name=name(h.get('name'), figure), look=figure, tint=tint, moves=moves, speed=speed, jump=jump)

    # ---- numbers
    puzzle = part in ('crates', 'beams', 'cards', 'tiles')
    wanted = number(settings.get('levels'), 1, 999, 3 if part in ('crates', 'beams') else 1)
    if not re.search(r'level|stage|world|floors|rooms', order.casefold()) and order:
        wanted = min(wanted, 3 if puzzle else 2)
    levels = min(wanted, 10 if puzzle else 8 if walks else 6)
    if wanted > levels:
        misses.append(f'{wanted} levels: there are {levels}')
    lives = number(settings.get('lives'), 1, 9, 3)
    timer = number(settings.get('timer'), 0, 600, 0)
    if timer:
        timer = max(timer, 15)

    # ---- the pieces
    things, waves, friends = [], None, []
    raw = rows(form.get('things'))
    given = {near(x.get('is'), ROLES) for x in raw}
    for x in raw[:12]:
        role = near(x.get('is'), ROLES)
        if not role:
            continue
        role = ROLES[role]
        figure, tint = look(x, dict(foe='slime', boss='devil', hazard='spikes', friend='owl', shop='house', post='flag', hide='bush', zone='cloud', patch='leaf').get(role, 'coin'))
        thing = dict(role=role, name=name(x.get('name'), figure), look=figure, tint=tint, does=DOES.get(near(x.get('does'), DOES), ''), count=number(x.get('count'), 1, 200, dict(pickup=6, foe=2, hazard=2).get(role, 1)))
        power = POWERS.get(near(x.get('gives'), POWERS), '') if x.get('gives') else ''
        if role == 'pickup' and not power and figure == 'key' and walks and part == 'field' and frame['shape'] == 'maze':
            power = 'key'
        thing['power'] = power
        if role == 'pickup':
            thing.update(counts=not power or power == 'key', points=1 if not power else 0)
        if role in ('foe', 'boss', 'hazard', 'block'):
            by = near(x.get('beaten_by'), ['jump', 'shot', 'both', 'nothing']) if x.get('beaten_by') else None
            thing['beaten'] = 'none' if role in ('hazard', 'block') else {'jump': 'stomp', 'shot': 'shot', 'both': 'both', 'nothing': 'none'}.get(by, '')
            thing['pace'] = number(x.get('speed'), .4, 2.2, 1.0) * number(settings.get('enemy_speed'), .4, 2.2, 1.0)
            thing['shoots'] = number(x.get('shoots'), 0, 9.0, 0.0) if x.get('shoots') else 0.0
            if 0 < thing['shoots'] < 1:
                thing['shoots'] = 1.0
            thing['points'] = 5 if role == 'foe' else 25
            if x.get('health') and role == 'foe':
                thing['health'] = number(x['health'], 1, 5, 1)
        if role == 'boss':
            thing['health'] = number(x.get('health'), 2, 20, 0)
        if role == 'friend':
            thing['says'] = line(x.get('says')) or f'Hello! Good luck, {hero["name"]}.'
        if role == 'shop':
            thing['price'] = number(x.get('price'), 1, 12, 3)
            thing['power'] = power or 'heal'
        things.append(thing)
    w = table(form.get('waves'))
    if w and part == 'field' and frame['shape'] != 'maze' and frame['shape'] != 'islands':
        figure, tint = look(w, 'slime')
        waves = dict(label=name(w.get('name'), figure), look=figure, tint=tint, count=number(w.get('count'), 1, 10, 4), waves=number(w.get('waves'), 1, 6, 3), does='chase', speed=70.0 * number(w.get('speed'), .4, 2.0, 1.0),
                     health=number(w.get('health'), 1, 4, 1), beaten='', points=5, shoots=0.0, reach=2000.0)

    # ---- where it ends
    g = table(form.get('goal'))
    aim = GOALS.get(near(g.get('is'), GOALS), goal_kind) if g.get('is') else goal_kind
    figure, tint = look(g, 'flag') if g else ('flag', 'gold')
    goal = dict(kind=aim if walks or aim in ('survive',) else goal_kind, name=name(g.get('name'), figure), look=figure, tint=tint, count=number(g.get('count'), 0, 100000, 0))
    options = dict(menu=True, levels=levels > 1, music=near(extras.get('music'), MUSIC, 'jolly' if theme not in ('haunted', 'cave', 'volcano') else 'spooky'))
    for key, to in (('best_score', 'best'), ('keep_progress', 'keep'), ('combo', 'combo'), ('credits', 'credits'), ('fog', 'fog')):
        if extras.get(key) and str(extras[key]).casefold() not in ('false', 'no', '0', 'none'):
            options[to] = True
    if story := line(extras.get('story'), 200):
        options['story'] = story
    if faster := number(extras.get('faster_every'), 0, 120, 0):
        options['hurry'] = max(5, faster)
    if dim := number(extras.get('dark_after'), 0, 600, 0):
        options['dim'] = max(20, dim)
        if re.search(r'\bbefore\b', order.casefold()) and not timer:
            timer = options['dim'] = max(60, dim)         # out before dark: the dark is the clock
    rules = []
    for r in rows(form.get('rules'))[:8]:
        when, then = near(r.get('when'), WHEN), near(r.get('then'), THEN)
        if when and then and (when != 'jump' or part in WALKS):
            rule = dict(when=WHEN[when], then=THEN[then], amount=number(r.get('amount'), 0, 20, 1.0) or 1.0, seconds=number(r.get('seconds'), 1, 120, 5 if when != 'every' else 10))
            if THEN[then] == 'hurry':
                rule['amount'] = min(1.5, max(.6, rule['amount'] if rule['amount'] != 1 else 1.15))
            if THEN[then] == 'say':
                rule['text'] = line(r.get('text'), 60)
            if r.get('color'):
                rule['tint'] = gamelooks.color(r['color'], 'gold')
            rules.append(rule)

    title = name(form.get('title'), many(hero['name']).title() + ' Game', 30)
    Plan.kind_name = ''
    plan = Plan(title=title, kind=part, view=frame.get('view', '2d'), theme=theme, folder=folder(title), shape=frame.get('shape', ''), levels=levels, lives=lives, timer=timer, things=things, waves=waves, floors=[], looks=[],
                board={}, rules=rules, options=options, icy=False, hero=hero, goal=goal, ways=None, slot=f'{folder(title).casefold()}-{random.Random(title + order).randrange(16 ** 6):06x}' if options.get('best') or options.get('keep') else '', walls=dict(look='rock', tint='grey', count=0),
                ground=dict(look=near(floor.get('look'), GROUNDS, 'ground'), tint=gamelooks.color(floor.get('color'), '') if floor.get('color') else ''))
    plan['seed'] = seed
    plan.said_laps = bool(re.search(r'\blaps?\b', order.casefold()))
    plan.kind_name, plan.floor_name = kind, name(floor.get('name')) if name(floor.get('name')) not in ('grass', 'ground') else ''
    dice = random.Random(f'{title} {seed}')
    if walks:
        walk(plan, frame, form, floor, misses)
    else:
        board(plan, frame, form, given, dice, misses, order)
    shot = table(h.get('shot')) or dict(name=h.get('shot') if isinstance(h.get('shot'), str) else '')
    figure, tint = look(shot, 'bolt')
    hero['shot'] = dict(name=name(shot.get('name'), 'shoot', 16), look=figure, tint=tint)
    if not hero['shot']['name'] or hero['shot']['name'] in ('none', 'nothing'):
        hero['shot']['name'] = 'shoot'
    options['cover'] = dict(look=(plan['things'][0] if plan['things'] else goal)['look'], tint=(plan['things'][0] if plan['things'] else goal)['tint'])
    asked = [(line(a.get('words'), 90), str(a.get('by') or '')) for a in rows(form.get('asked'))]
    plan.new = [w for w, by in asked if w and re.match(r'\W*(?:new|nothing|none|not )', by.casefold() + ' ')]
    plan.misses, plan.form, plan.kind_name = misses, form, kind
    form['kind'], form['title'], form['theme'] = kind, title, theme
    plan.facts = tell(plan)
    return plan


def walk(plan, frame, form, floor, misses):
    """Settles the pieces of a game with a hero who goes about."""
    side, shape, hero, goal, things = plan['kind'] == 'trail', plan['shape'], plan['hero'], plan['goal'], plan['things']
    moves = hero['moves']
    jumps = side or 'jump' in moves
    foes = [t for t in things if t['role'] in ('foe', 'boss')] + ([plan['waves']] if plan['waves'] else [])
    if any(t['beaten'] == 'shot' for t in foes) and 'shoot' not in moves:
        moves.append('shoot')
    if goal['kind'] == 'beat' or plan['waves']:
        if not jumps and 'shoot' not in moves:
            moves.append('shoot')
    if not side and not jumps and 'shoot' not in moves and any(t['role'] == 'boss' for t in things):
        moves.append('shoot')
    if goal['kind'] == 'laps' and shape != 'track':
        goal['kind'] = 'reach'
    if goal['kind'] == 'cover' and (side or shape in ('islands', 'maze', 'track')):
        goal['kind'] = 'collect'
    if plan.kind_name == 'cover the field':
        goal['kind'] = 'cover'
    if shape == 'track':
        goal['kind'] = 'laps'
        goal['count'] = min(5, goal['count'] or 3) if plan.said_laps else 3 if plan['levels'] == 1 else 2
    for t in list(things):
        role = t['role']
        if role in ('foe', 'boss', 'hazard'):
            if t['beaten'] in ('stomp', 'both') and not jumps:
                t['beaten'] = 'shot' if 'shoot' in moves else 'none'
            if not t['beaten']:
                t['beaten'] = ('both' if jumps else 'shot') if 'shoot' in moves else 'stomp' if jumps else 'none'
            if t['beaten'] == 'shot' and 'shoot' not in moves:
                t['beaten'] = 'stomp' if jumps else 'none'
        if role == 'foe':
            t['does'] = t['does'] or 'patrol'
            if side and t['does'] in ('wander', 'lap'):
                t['does'] = 'patrol'
            if not side and t['does'] in ('swoop', 'fall', 'hop'):
                t['does'] = 'chase' if t['does'] == 'swoop' else 'wander'
            if t['does'] == 'lap' and shape != 'track':
                t['does'] = 'wander'
            if shape == 'track' and t['does'] != 'lap':
                t['does'] = 'lap' if t['look'] in ('car', 'truck', 'tractor', 'boat', 'plane', 'rocket') else 'still'
            if t['does'] == 'lap':
                t['speed'], t['beaten'], t['count'] = 118 * t['pace'], 'none', min(3, t['count'])
            if shape == 'maze' and t['does'] in ('wander', 'circle', 'fly'):
                t['does'] = 'patrol'
        if role == 'hazard':
            if not t['does'] or not side and t['does'] in ('fall', 'hop', 'swoop'):
                t['does'] = 'still' if side or t['does'] != 'fall' else 'wander'
            if side and t['does'] in ('wander', 'chase', 'lap', 'sleep'):
                t['does'] = 'patrol'
        if role == 'boss':
            t['does'] = 'boss'
            t['health'] = t['health'] or (3 if t['beaten'] in ('stomp', 'none') else 8)
            if t['beaten'] == 'none':
                t['beaten'] = 'stomp' if jumps else 'shot'
            if t['beaten'] in ('stomp', 'both') and t['beaten'] != 'shot':
                t['health'] = min(5, t['health']) if t['beaten'] == 'stomp' else t['health']
            t['shoots'] = t['shoots'] or 2.2
            if form.get('mild'):
                t['health'], t['shoots'], t['pace'] = 3, 4.0, .7
            t['count'] = 1
        if role == 'block' and not side:
            if shape in ('open', 'wide'):
                plan['walls'] = dict(look=t['look'], tint=t['tint'], count=max(3, min(10, t['count'])))
            things.remove(t)
            continue
        if role == 'hide' and side:
            t['count'] = 1
        most = dict(pickup=14 if side else 20, foe=(4 if side else 6) if shape not in ('islands', 'maze') else 4, hazard=(3 if side else 9) if shape not in ('islands', 'maze') else 3, friend=2, shop=1, post=3 if side else 0, hide=4, zone=1 if side else 0, block=6, boss=1, patch=1).get(role, 1)
        if side and any(o['role'] == 'zone' for o in things) and 'glide' not in moves:
            pass
        if t['count'] > most:
            if role == 'pickup' and t.get('counts') and t['count'] > most * plan['levels']:
                misses.append(f'{t["count"]} {many(t["name"])}: there are {most} in each level')
            t['count'] = most
        if not most:
            things.remove(t)
    if plan['waves']:
        plan['waves']['beaten'] = 'shot' if 'shoot' in moves else 'stomp'
    if 'eat' in moves:
        # Small ones to eat, big ones to keep away from
        for t in [t for t in things if t['role'] == 'foe']:
            t['size'] = 1.9
            t['beaten'] = 'none'
    picks = [t for t in things if t['role'] == 'pickup' and t['counts']]
    if goal['kind'] == 'cover' and not any(t['role'] == 'patch' for t in things):
        things.append(dict(role='patch', name=goal['name'], look=goal['look'] if goal['look'] != 'flag' else 'leaf', tint=goal['tint'] if goal['look'] != 'flag' else 'green', does='still', count=1, points=1, power=''))
    if goal['kind'] == 'collect' and not picks:
        goal['kind'] = 'reach' if side or shape in ('maze', 'islands') else 'collect'
        if goal['kind'] == 'collect':
            things.append(dict(role='pickup', name='star', look='star', tint='gold', does='still', count=8, points=1, power='', counts=True))
    if goal['kind'] == 'beat' and not plan['waves'] and not any(t['role'] in ('foe', 'boss') and t['beaten'] != 'none' for t in things):
        goal['kind'] = 'collect' if picks else 'reach'
    if goal['kind'] == 'score' and shape != 'track':
        goal['kind'] = 'collect' if picks and not side else 'reach'
    if goal['kind'] == 'survive':
        plan['timer'] = plan['timer'] or 45
        if side:
            goal['kind'] = 'reach'
        elif not foes and not any(t['role'] == 'hazard' for t in things):
            goal['kind'] = 'collect' if picks else 'reach'
    if goal['kind'] == 'collect' and not side and table(form.get('goal')).get('name') and goal['look'] not in [t['look'] for t in picks] + ['flag', 'star']:
        goal['exit'] = True             # he named a place to go to as well
        goal['kind'] = 'reach'
    if shape in ('open', 'wide') and goal['kind'] == 'reach' and not picks and not foes and not any(t['role'] == 'hazard' for t in things):
        things.append(dict(role='pickup', name='star', look='star', tint='gold', does='still', count=6, points=1, power='', counts=True))
    danger = side or shape == 'slope' or shape == 'islands' or plan['timer'] or plan['waves'] or any(t['role'] in ('foe', 'boss', 'hazard') and not (t['does'] == 'lap') for t in things) or any(t['does'] == 'lap' for t in things)
    if not danger:
        plan['lives'] = 0
    if side or shape == 'islands':
        plan['floors'] = [f for f in dict.fromkeys(FLOORS[x] for x in (near(s, FLOORS) for s in words(floor.get('special'))) if x) if side or f in ('slide', 'bounce', 'crumble')]
    plan['icy'] = not side and shape != 'islands' and (shape == 'slope' or 'icy' in [near(s, FLOORS) for s in words(floor.get('special'))])
    theme = plan['theme']
    decor = {'meadow': ('tree', 'green'), 'farm': ('bush', 'green'), 'garden': ('bush', 'green'), 'forest': ('tree', 'green'), 'sunset': ('cactus', 'green'), 'desert': ('cactus', 'green'), 'night': ('tree', 'teal'), 'space': ('moon', 'purple'), 'snow': ('tree', 'teal'),
             'sea': ('rock', 'grey'), 'lake': ('rock', 'grey'), 'cave': ('gem', 'purple'), 'candy': ('candy', 'pink'), 'city': ('cone', 'orange'), 'kitchen': ('cup', 'sky'), 'castle': ('crate', 'orange'), 'sky': ('cloud', 'white'), 'volcano': ('rock', 'red'), 'haunted': ('tree', 'purple')}[theme]
    if shape in ('open', 'wide') and not plan['walls']['count']:
        plan['walls'] = dict(look=decor[0], tint=decor[1], count=0 if goal['kind'] == 'cover' and False else 5 if 'drive' in moves else 7)
        if decor[0] in [t['look'] for t in things if t['role'] == 'pickup']:
            plan['walls'].update(look='rock', tint='grey')
    if plan['view'] != '2d' and decor[0] in ('tree', 'bush', 'rock'):
        decor = decor[0], gamelooks.LOOKS[decor[0]][0]              # the colour its ready-made model has
    if shape in ('open', 'wide') and plan['walls']['look'] == decor[0]:
        plan['walls']['tint'] = decor[1]
    if shape == 'slope':
        goal['kind'] = 'reach'
        for t in picks:
            t['counts'] = False             # what he passed is gone: it gives points, and the goal stays open
        if not any(t['role'] in ('hazard', 'foe') for t in things):
            things.append(dict(role='hazard', name=decor[0], look=decor[0], tint=decor[1], does='still', count=7, pace=1.0, shoots=0.0, beaten='none', power='', points=0))
    if shape == 'maze' and plan['ground']['look'] not in ('hedge', 'stone', 'wood'):
        plan['ground']['look'] = 'hedge' if theme in ('garden', 'forest', 'meadow', 'farm') else 'stone' if theme in ('castle', 'cave', 'haunted') else 'wall'
    if shape == 'up' and plan['ground']['look'] == 'ground':
        plan['ground']['look'] = {'castle': 'stone', 'haunted': 'stone', 'forest': 'leaf', 'garden': 'leaf', 'snow': 'ice', 'sky': 'cloud', 'space': 'moon'}.get(theme, 'plank')
    if theme == 'space' and side and plan['ground']['look'] == 'ground':
        plan['ground']['look'] = 'moon'
    if theme == 'sky' and (side or shape == 'islands') and plan['ground']['look'] == 'ground':
        plan['ground']['look'] = 'cloud'


def board(plan, frame, form, given, dice, misses, order):
    """Settles the pieces of a game on one screen."""
    part, things, goal, hero, levels = plan['kind'], plan['things'], plan['goal'], plan['hero'], plan['levels']
    picks = [t for t in things if t['role'] == 'pickup' and not t['power']]
    gifts = [t for t in things if t['role'] == 'pickup' and t['power']]
    foes = [t for t in things if t['role'] in ('foe', 'hazard', 'block')]
    boss = next((t for t in things if t['role'] == 'boss'), None)
    first = picks[0] if picks else None
    short = lambda t, **more: dict(name=t['name'], look=t['look'], tint=t['tint'], **more)
    star = dict(name='star', look='star', tint='gold')
    out, looks = {}, []
    count = goal['count']
    if part == 'shower':
        kinds = [short(t, role='good', points=1) for t in picks]
        kinds += [short(t, role='power', power=t['power']) for t in gifts if t['power'] not in ('key', 'jump', 'high', 'wide')]
        shooting = 'shoot' in hero['moves'] or boss or frame.get('rows') or any(t['beaten'] == 'shot' for t in foes) or goal['kind'] == 'beat'
        for t in foes:
            kinds.append(short(t, role='bad', beaten='shot' if shooting and t['role'] == 'foe' or shooting and t['beaten'] != 'none' else 'none', weave=t['does'] in ('fly', 'wander', 'patrol', 'chase', 'swoop'), points=2, health=t.get('health', 1), pace=min(1.8, t['pace'])))
        if not any(k['role'] == 'bad' for k in kinds):
            kinds.append(dict(name='rock', look='rock', tint='grey', role='bad', beaten='shot' if shooting else 'none', points=2))
        if shooting and not any(k['role'] == 'bad' and k['beaten'] == 'shot' for k in kinds):
            next(k for k in kinds if k['role'] == 'bad')['beaten'] = 'shot'
        if not picks and goal['kind'] in ('collect', 'score', 'reach'):
            goal['kind'] = 'beat' if shooting else 'survive'
        if goal['kind'] == 'survive':
            plan['timer'] = plan['timer'] or 30
        need = min(40 if levels == 1 else max(8, 90 // levels), count or (sum(t['count'] for t in picks) if picks and sum(t['count'] for t in picks) > 6 else 12))
        out = dict(way=frame['way'], rows=frame.get('rows', 0), kinds=kinds, shooting=bool(shooting), free=frame['way'] == 'down' and hero['look'] in ('rocket', 'ufo', 'plane', 'fish', 'shark', 'bird', 'dragon', 'octopus'), need=need, speed=190.0, grows='eat' in hero['moves'])
        if goal['kind'] == 'collect':
            goal.update(look=picks[0]['look'], tint=picks[0]['tint'])
        elif goal['kind'] == 'beat':
            bad = next(k for k in kinds if k['role'] == 'bad')
            goal.update(look=bad['look'], tint=bad['tint'])
        if boss:
            out['boss'] = short(boss, health=boss['health'] or 12)
        if shooting:
            hero['moves'] = [*{*hero['moves'], 'shoot'}]
    elif part == 'paddle':
        good = [p for p in ('wide', 'heal', 'shield', 'fast', 'slow') if p in [t['power'] for t in gifts]]
        ball = next((t for t in things if re.search(r'ball|puck|egg|orb', t['name'].casefold())), None)
        brick = next((t for t in things if t is not ball and t['role'] in ('foe', 'pickup', 'hazard') and not t['power']), None)
        out = dict(style=frame['style'], rows=4, need=min(30, count or (5 if frame['style'] == 'rival' else 12)), powers=good or (['wide', 'heal'] if gifts or frame['style'] == 'bricks' else []), speed=300.0)
        if ball:
            out.update(ball_look=ball['look'], ball_tint=ball['tint'])
        if brick and frame['style'] == 'bricks' and brick['look'] not in ('crate', 'box'):
            out['brick_look'] = brick['look']
        goal.update(look=brick['look'] if brick else 'crate' if frame['style'] == 'bricks' else 'star', tint='orange')
        looks += ['gem', 'shield', 'snail', 'crate']
    elif part == 'snake':
        food = first or dict(name='apple', look='apple', tint='red')
        out = dict(food=short(food), need=min(30, count or (food.get('count', 0) if food.get('count', 0) > 4 else 10)), faster=5, rocks=3 if foes else 0)
        looks += ['rock']
        goal.update(look=food['look'], tint=food['tint'])
    elif part == 'cross':
        car = next((t for t in foes), None) or dict(name='car', look='car', tint='red')
        river = bool(re.search(r'river|log|water|lily|stream|pond', json.dumps(form).casefold()))
        out = dict(car=short(car), need=min(6, count or 3), lanes=['road', 'road', 'road', 'grass', 'river', 'river'] if river else ['road', 'road', 'road', 'grass', 'road', 'road'], prize=short(first) if first else {})
        if goal['look'] == 'flag' and river:
            goal.update(name='lily pad', look='leaf', tint='green')
    elif part == 'flap':
        out = dict(need=min(40, count or 10), prize=short(first) if first else {}, pipe=dict(look='', tint=(foes[0]['tint'] if foes else 'green')))
        goal.update(look='star', tint='gold')
    elif part == 'crates':
        push = frame.get('push', True)
        ice = frame.get('ice', False)
        prize = first or star
        solid = [t for t in things if t is not first and t['role'] in ('pickup', 'foe', 'patch', 'hazard')]
        block = next((t for t in things if re.search(r'block|crate|box|ball|barrel|stone|cube|rock|nut|carrot', t['name'].casefold())), None) or (solid[0] if solid else first if push and first else dict(name='crate', look='crate', tint='orange'))
        maps, ways = gamemaps.maps(dice, levels, ice=ice, push=push, prizes=min(4, prize.get('count', 3)) if not push else 1 if first and first is not block else 0, door=not push or goal['kind'] == 'reach')
        plan['ways'], plan['levels'] = ways, len(maps)
        out = dict(maps=Raw(f'PackedStringArray({lit(maps)[1:-1]})'), ice=ice, prize=short(prize))
        if push:
            spot = goal if goal['look'] not in ('flag',) and goal['look'] != block['look'] else dict(name='spot', look='', tint='gold')
            out.update(block=short(block), mark=short(spot))
        looks += [t['look'] for t in things]
    elif part == 'cards':
        pool = list(dict.fromkeys((t['look'], t['tint']) for t in things))
        for spare in ('apple', 'star', 'fish', 'gem', 'cat', 'flower', 'moon', 'key', 'mushroom', 'cake', 'bee', 'leaf', 'heart', 'duck'):
            if spare not in [p[0] for p in pool] and len(pool) < 14:
                pool.append((spare, gamelooks.LOOKS[spare][0]))
        pairs = min(10, max(4, count if 3 < count < 11 else 6))
        out = dict(looks=pool, pairs=pairs)
        looks += [p[0] for p in pool]
        out = dict(looks=Raw(f'PackedStringArray({lit([p[0] for p in pool])[1:-1]})'), tints=Raw(f'PackedStringArray({lit([p[1] for p in pool])[1:-1]})'), pairs=pairs)
    elif part in ('gems', 'echo', 'beat'):
        size = 5 if part == 'gems' else 4
        spare = [('gem', 'sky'), ('star', 'gold'), ('apple', 'red'), ('leaf', 'green'), ('candy', 'pink')] if part == 'gems' else [('star', 'gold'), ('heart', 'red'), ('leaf', 'green'), ('gem', 'sky')]
        pool = list({t['look']: (t['look'], t['tint']) for t in things if t['role'] in ('pickup', 'foe')}.values())[:size]
        used = {c for _, c in pool}
        pool += [s for s in spare if s[0] not in [p[0] for p in pool] and s[1] not in used][:size - len(pool)]
        pool += [s for s in spare + [('moon', 'purple'), ('fish', 'orange')] if s not in pool][:size - len(pool)]
        out = dict(looks=Raw(f'PackedStringArray({lit([p[0] for p in pool])[1:-1]})'), tints=Raw(f'PackedStringArray({lit([p[1] for p in pool])[1:-1]})'), need=min(dict(gems=90, echo=9, beat=60)[part], count or dict(gems=40, echo=6, beat=24)[part]))
        looks += [p[0] for p in pool]
        goal.update(look=pool[0][0], tint=pool[0][1])
    elif part == 'tiles':
        style = frame['style']
        lamp = first or (things[0] if things else None)
        out = dict(style=style, size=4 if style == 'lights' else 3, look=lamp['look'] if lamp else hero['look'] if style == 'slide' else '')
        if style == 'join':
            out['goal_tile'] = next((n for n in (32, 64, 128, 256) if n >= (count or 128)), 256)
        looks += ['lantern']
    elif part == 'beams':
        maps, plan['ways'] = gamemaps.beams(dice, levels)
        lamp = next((t for t in things if t['look'] in ('sunflower', 'lantern', 'star', 'moon', 'gem', 'fire')), dict(name='sun', look='sunflower', tint='gold'))
        if goal['look'] == 'flag':
            goal.update(name='nest', look='nest', tint='brown')
        out = dict(maps=Raw(f'PackedStringArray({lit(maps)[1:-1]})'), source=short(lamp), target=short(goal))
    elif part == 'clicker':
        thing = first or dict(name=goal['name'] if goal['look'] != 'flag' else hero['name'], look=goal['look'] if goal['look'] != 'flag' else hero['look'], tint=goal['tint'] if goal['look'] != 'flag' else hero['tint'])
        shop = []
        for i, u in enumerate(rows(form.get('upgrades'))[:5]):
            figure, tint = gamelooks.look(u.get('look'), u.get('name'), u.get('color'), 'star')
            gives = near(u.get('gives'), ['click', 'auto'], 'auto')
            shop.append(dict(name=name(u.get('name'), figure, 18), look=figure, tint=tint, price=number(u.get('price'), 5, 400, 12 * 3 ** i), gives=gives, amount=number(u.get('amount'), 1, 60, 1 + 2 * i)))
        for t in things:
            if len(shop) < 5 and t is not thing and t['role'] in ('friend', 'foe', 'shop') and t['name'] not in [s['name'] for s in shop]:
                shop.append(dict(name=t['name'][:18], look=t['look'], tint=t['tint'], price=12 * 3 ** len(shop), gives='auto', amount=1 + 2 * len(shop)))
        if not shop:
            shop = [dict(name='helper', look='elf', tint='green', price=12, gives='auto', amount=1), dict(name='better click', look='net', tint='white', price=25, gives='click', amount=1)]
        shop.sort(key=lambda s: s['price'])
        if shop[0]['price'] > 60:
            shop[0]['price'] = 20
        need = min(20000, max(100, count or 600))
        need = min(need, 400 + 120 * sum(s['amount'] for s in shop if s['gives'] == 'auto') + 200 * len(shop))
        need = max(need, min(2400, round(1.6 * sum(s['price'] for s in shop))))
        if count and need < count:
            misses.append(f'{count} to reach: the goal is {need}')
        # The names of the example belong to the example
        money = name(form.get('money'), '', 18) if 'cookie' in order.casefold() or 'cookie' not in str(form.get('money')) else ''
        meter = name(form.get('meter'), '', 18).capitalize()
        meter = '' if meter == 'Happiness' and 'happ' not in order.casefold() else meter
        out = dict(thing=short(thing), money=money or many(thing['name']), shop=shop, need=need, meter=meter)
        looks += [s['look'] for s in shop]
        goal.update(look=thing['look'], tint=thing['tint'], kind='clicks')
    elif part == 'moles':
        good = foes[0] if foes else first or dict(name='mole', look='hedgehog', tint='brown')
        bad = next((t for t in things if t is not good and (t['role'] in ('hazard', 'friend') or t['role'] == 'foe' and t['beaten'] == 'none')), None)
        out = dict(good=short(good), bad=short(bad) if bad else dict(name='bomb', look='bomb', tint='ink'), need=min(40, count or 15), stay=1.15)
        plan['timer'] = plan['timer'] or 60
        looks += ['bomb']
        goal.update(look=good['look'], tint=good['tint'])
    elif part == 'stack':
        out = dict(need=min(25, count or 10), look=first['look'] if first else '')
        goal.update(look='star', tint='gold')
    elif part == 'quiz':
        asked = [dict(ask=line(q.get('ask'), 110), right=name(q.get('right'), '', 34), wrong=[name(x, '', 34) for x in words(q.get('wrong')) if name(x)][:3]) for q in rows(form.get('questions'))[:20]]
        asked = [q for q in asked if q['ask'] and q['right'] and q['wrong'] and q['right'] not in q['wrong']]
        out = dict(questions=asked if len(asked) >= 3 else [], need=min(len(asked) if len(asked) >= 3 else 20, count or 8), sums='mixed')
        goal.update(look='star', tint='gold')
    elif part == 'four':
        out = dict(row=frame['row'], need=min(3, count or 1))
        looks += ['robot']
        goal.update(look='star', tint='gold')
    elif part == 'tower':
        foe = foes[0] if foes else dict(name='slime', look='slime', tint='green')
        guard = next((t for t in things if t['role'] in ('friend', 'shop', 'post') or re.search('tower|turret|cannon', t['name'].casefold())), None) or dict(name='tower', look='castle', tint='sky')
        home = goal if goal['look'] != 'flag' else dict(name='home', look='house', tint='red')
        w = table(form.get('waves'))
        out = dict(foe=short(foe), guard=short(guard), home=short(home), many=number(w.get('count'), 3, 12, 7), turns=number(w.get('waves'), 1, 6, 3))
        goal.update(look=foe['look'], tint=foe['tint'])
        looks += [guard['look'], home['look']]
    elif part == 'fishing':
        fish = first or dict(name='fish', look='fish', tint='orange')
        out = dict(fish=short(fish), need=min(10, count or 4), taps=5)
        goal.update(look=fish['look'], tint=fish['tint'])
    elif part == 'farm':
        crop = first or dict(name='carrot', look='carrot', tint='orange')
        out = dict(crop=short(crop), need=min(40, count or 18), grow_in=5.0)
        goal.update(look=crop['look'], tint=crop['tint'])
        looks += ['plant', 'sunflower']
    if plan['timer'] and part not in ('shower',):
        plan['timer'] = max(plan['timer'], 45)
    if goal['kind'] == 'survive' and part != 'shower':
        goal['kind'] = 'score'
    plan['looks'] = [*looks, *(v['look'] for v in out.values() if isinstance(v, dict) and v.get('look')), *(k['look'] for v in out.values() if isinstance(v, list) for k in v if isinstance(k, dict) and k.get('look'))]
    plan['board'] = {k: Raw(f'Array[Dictionary]({lit(v)})') if k in ('kinds', 'shop', 'questions') else Raw(f'PackedStringArray({lit(v)[1:-1]})') if k in ('lanes', 'powers') else v for k, v in out.items()}
    plan.parts = out


def seen_from(kind, order):
    """He named the view himself: then the kind has that view."""
    text = order.casefold()
    part, frame, *_ = KINDS[kind]
    if re.search(r'\b(?:3.?d|three.dimensional)\b', text) and frame.get('view', '2d') == '2d':
        return {'platformer': '3D platformer', 'climbing platformer': '3D platformer', 'auto runner': '3D downhill', 'downhill': '3D downhill', 'racing': '3D racing', 'top-down maze': '3D maze'}.get(kind) or guess(order)
    if re.search(r'\bfirst.person\b', text) and frame.get('view') != 'first':
        return 'first-person maze'
    if re.search(r'\btop.?down\b', text) and part in ('trail', 'shower'):
        return 'top-down'
    if re.search(r'\bplatformer\b', text) and part != 'trail' and frame.get('view', '2d') == '2d':
        return 'platformer'
    return kind


def guess(order):
    """The kind without any help, from his words."""
    text = order.casefold()
    for pattern, kind in ((r'first.person', 'first-person maze'), (r'\b3.?d\b.*maze|maze.*\b3.?d\b', '3D maze'), (r'\b3.?d\b.*(?:platform|jump|hop|climb)', '3D platformer'), (r'\b3.?d\b.*rac', '3D racing'), (r'\b3.?d\b', '3D world'),
                          (r'clicker|idle game', 'clicker'), (r'memory|pairs', 'memory cards'), (r'match.?(?:three|3)', 'match three'), (r'brick', 'brick breaker'), (r'pong', 'pong'), (r'snake', 'snake'), (r'sokoban|push', 'push puzzle'),
                          (r'slid\w+ .*ice|ice .*slid', 'ice slide puzzle'), (r'mirror|beam', 'light beam puzzle'), (r'puzzle', 'push puzzle'), (r'tower defen', 'tower defence'), (r'rac(?:e|ing)', 'racing'), (r'maze|dungeon', 'top-down maze'),
                          (r'top.?down', 'top-down'), (r'quiz|trivia', 'quiz'), (r'fishing', 'fishing'), (r'farm', 'farming'), (r'runner', 'auto runner'), (r'platform|jump', 'platformer'), (r'flap', 'flappy'), (r'cross\w* .*road|road', 'road crossing'),
                          (r'shoot|space|asteroid|dodg|catch|fall', 'falling things')):
        if re.search(pattern, text):
            return kind
    return 'platformer'


SAYS = dict(still='stand in the way', patrol='walk back and forth', hop='hop back and forth', fly='fly up and down along the way', swoop='swoop down at the hero', chase='chase the hero when near', wander='roam around', sleep='sleep and wake by turns, and chase the hero when awake and near',
            fall='fall from above again and again', circle='go round in circles', lap='race against the hero round the track', boss='')
GIVES = {v: k for k, v in POWERS.items()}


def keys(plan):
    part, moves = plan['kind'], plan['hero']['moves']
    if part in WALKS:
        return 'keys: arrows or WASD ' + ('drive' if 'drive' in moves else 'move') + (', Space jumps' if part == 'trail' or 'jump' in moves else '') + (', twice for a double jump' if 'double' in moves else '') + (', hold Space to glide' if 'glide' in moves else '') + (', Shift dashes' if 'dash' in moves else '') + \
            (f', {"F" if part == "trail" or "jump" in moves else "Space, F or a click"} shoots' if 'shoot' in moves else '')
    return 'keys: ' + dict(shower='arrow keys move' + (', Space shoots' if plan.parts.get('shooting') else ''), paddle='left and right arrow keys or the mouse move the paddle, Space throws the ball', snake='arrow keys turn', cross='arrow keys hop', flap='Space or a click flaps', crates='arrow keys, Z, R', cards='click a card, or arrows and Space',
                           gems='click two neighbours', tiles='click or arrow keys', beams='click a mirror to turn it', clicker='click or tap, or Space; number keys buy', moles='click or tap them, or keys 1 to 9', stack='Space or a click drops', quiz='click the answer or press its number', echo='click, or keys 1 to 4',
                           drop='arrow keys move and turn, Space drops', tower='click a ring to build, click a tower to improve it', four='click', fishing='Space or a click', farm='arrow keys walk, Space plants, waters and harvests, B buys', beat='the four arrow keys').get(part, 'arrow keys') + '; P or Escape pauses; R starts again'


def tell(plan):
    """What is in the game, sentence by sentence, from the plan itself and not from what was asked."""
    out = []
    hero, goal, part, things = plan['hero'], plan['goal'], plan['kind'], plan['things']
    view = dict(zip(('2d', '3d', 'first'), ('seen from the side' if part == 'trail' else 'seen from above' if part == 'field' else 'on one screen', 'in 3D, seen from behind the hero', 'in 3D through the eyes of the hero')))[plan['view']]
    out.append(f'"{plan["title"]}": {plan.kind_name} ({KINDS[plan.kind_name][3]}), {view}, place: {plan["theme"]}, {some(plan["levels"], "level")}' + (', each harder than the last' if plan['levels'] > 1 else ''))
    can = [k for k, v in CAN.items() if v in hero['moves']]
    out.append(f'the player is {"an" if hero["tint"][0] in "aeiou" else "a"} {hero["tint"]} {hero["name"]}' + (' (a paddle with its picture)' if part == 'paddle' else ' (shown beside the board)' if part in ('cards', 'drop', 'echo', 'beat', 'beams', 'gems', 'tiles', 'quiz') and part not in ('gems', 'tiles') else '') + (f' that can {", ".join(can)}' if can else '') + (f'; it shoots "{hero["shot"]["name"]}"' if 'shoot' in hero['moves'] and hero.get('shot') else ''))
    if 'fly' in hero['moves'] and part == 'field':
        out.append('the hero flies: it floats above the ground')
    if hero['speed'] != 1:
        out.append(f'the hero is {"faster" if hero["speed"] > 1 else "slower"} than usual')
    if hero['jump'] != 1 and (part == 'trail' or 'jump' in hero['moves']):
        out.append(f'jumps are {"higher" if hero["jump"] > 1 else "lower"} than usual')
    if part in WALKS:
        for t in things:
            n, role = t['count'], t['role']
            if role == 'pickup':
                out.append(f'{some(n, t["name"])} to collect in each level' + (' for points' if t['points'] and not t.get('counts') else '') + (f', each gives {GIVES[t["power"]]}' if t['power'] else '') + (': a locked door shuts the way out, and the keys open it' if t['power'] == 'key' and plan['shape'] == 'maze' else (': at the far end, up at the top, and' if plan['shape'] == 'up' else ': near the end, and') + ' the way out opens only with it' if t['power'] == 'key' else ''))
            elif role in ('foe', 'hazard'):
                text = f'{some(n, t["name"])} that {SAYS[t["does"]]} and hurt' + (f' and shoot every {t["shoots"]:g} seconds' if t['shoots'] else '')
                out.append(text + dict(stomp='; jump on them to beat them', shot='; shoot them', both='; jump on them or shoot them', none='')[t['beaten']])
            elif role == 'boss':
                out.append(f'a boss at the end of the last level: {t["name"]}, {t["health"]} hits, shoots, gets angry at half health; ' + dict(stomp='jump on it', shot='shoot it', both='jump on it or shoot it', none='')[t['beaten']])
            elif role == 'patch':
                out.append(f'{many(t["name"])} cover the field; driving over them clears them, a point for each')
                out.append('every finished row gives 10 points more')
            else:
                if role == 'block':
                    out.append(f'{some(n, t["name"])} that stand in the way and have to be jumped over')
                    continue
                out.append(dict(friend=f'{some(n, t["name"])} to talk to with E, who says "{t.get("says", "")}"', shop=f'a shop, {t["name"]}: E buys {GIVES.get(t["power"], "a heart")} for {t.get("price")}', post=f'{some(n, "checkpoint flag")}', hide=f'{some(n, t["name"])} to hide under or in: enemies do not see the hero there',
                                zone=f'{t["name"]} that carries the hero up')[role])
        if plan['shape'] in ('open', 'wide') and plan['walls']['count']:
            out.append(f'{many(plan["walls"]["look"])} here and there that block the way')
        if plan['waves']:
            w = plan['waves']
            out.append(f'{w["waves"]} waves of {some(w["count"], w["label"])} that chase the hero; ' + ('shoot them' if w['beaten'] == 'shot' else 'jump on them'))
        if plan['floors']:
            out.append('special ground: ' + ', '.join(k for k, v in FLOORS.items() if v in plan['floors']))
        if plan['ground']['look'] != 'ground' and part == 'trail' or plan['shape'] == 'islands':
            out.append(f'the platforms: {plan.floor_name + ", drawn as " if plan.floor_name else ""}{plan["ground"]["look"]}')
        if plan['icy']:
            out.append('the hero slides down a long hill of ice or snow by itself, in 3D' if plan['shape'] == 'slope' and plan['theme'] == 'snow' else 'the hero goes down a long hill by itself, in 3D' if plan['shape'] == 'slope' else 'the whole ground is slippery, the hero slides on')
        if 'eat' in hero['moves']:
            out.append('the hero grows with every pickup; smaller enemies are eaten, bigger ones hurt')
    else:
        for key, v in plan.parts.items():
            if key == 'kinds':
                for k in v:
                    out.append(dict(good=f'{many(k["name"])} to catch', bad=f'{many(k["name"])} that hurt' + ('; shoot them' if k.get('beaten') == 'shot' else ''), power=f'{many(k["name"])} that give {GIVES.get(k.get("power"), "")}')[k['role']])
            elif key == 'shop':
                out += [f'to buy: {s["name"]} for {s["price"]}, +{s["amount"]} {"a click" if s["gives"] == "click" else "a second"}' for s in v]
            elif key == 'questions' and v:
                out.append(f'{len(v)} questions, first: {v[0]["ask"]}')
            elif key == 'prize' and part == 'crates' and not any('*' in m for m in json.dumps(plan['board']['maps'])):
                continue
            elif isinstance(v, dict) and v.get('name') and key != 'boss':
                out.append(dict(thing='you click', food='food', car='on the road', log_='on the river', prize='to collect', block='to push', mark='push them onto', good='hit', bad='leave alone', fish='to catch', crop='to grow', foe='enemies on the road', guard='you build', home='you defend', source='light comes from', target='light must reach').get(key, key) + ': ' + v['name'])
            elif key == 'boss':
                out.append(f'a boss at the end: {v["name"]}, {v["health"]} hits, shoots, gets angry at half health')
        if part == 'crates':
            out.append('a move counter; Z takes back a move; one press of R resets the level')
        if part == 'cross' and 'river' in plan.parts['lanes']:
            out.append('a river with floating logs')
        if plan.parts.get('meter'):
            out.append(f'a bar for {plan.parts["meter"]} that fills up')
        if part == 'clicker':
            if hero['look'] != plan.parts['thing']['look']:
                out.append(f'the {hero["name"]} stands beside it and grows bigger with the bar')
            out.append(f'the thing gets bigger as you earn; a bar shows the way to {plan.parts["need"]}')
        if plan.parts.get('grows'):
            out.append('the hero grows with each catch')
        if part == 'shower' and plan.parts['shooting']:
            out.append('the hero shoots with Space')
        if plan.parts.get('powers'):
            out.append('bricks drop power-ups: ' + ', '.join(GIVES[p] for p in plan.parts['powers']))
    out.append(keys(plan))
    n = plan.parts.get('need') if part not in WALKS else goal['count']
    out.append('you win by: ' + dict(reach=f'reaching the {goal["name"]}' + (' once everything is collected' if any(t['role'] == 'pickup' and t.get('counts') for t in things) and part in WALKS else ''), collect=f'collecting all' if part in WALKS else f'getting {n}', beat='beating them all', survive=f'staying alive for {plan["timer"]} seconds',
                                     score=f'getting {n}', cover='clearing the whole field', laps=f'{goal["count"]} laps', solve='solving every level', clicks=f'earning {n}').get(goal['kind'], 'the goal'))
    if plan['lives'] and part not in ('crates', 'cards', 'gems', 'tiles', 'beams', 'clicker', 'farm', 'drop'):
        out.append(some(plan['lives'], 'heart') + (', a hit or a fall takes one' if part in WALKS else ', a mistake takes one'))
    if plan['timer'] and goal['kind'] != 'survive':
        out.append(f'a clock: {plan["timer"]} seconds for each level')
    o = plan['options']
    out += [text for on, text in ((o.get('story'), f'it begins with typed-out text: "{o.get("story")}"'), (o.get('best'), 'the best score is saved between games'), (o.get('keep'), 'levels unlock one after another and stay unlocked after closing'), (o.get('hurry'), f'everything gets faster every {o.get("hurry")} seconds'),
                                    (o.get('dim'), f'it gets dark over {o.get("dim")} seconds'), (o.get('combo'), 'quick hits in a row multiply the points'), (o.get('fog'), 'fog'), (o.get('credits'), 'a credits page')) if on]
    back_when, back_then = {v: k for k, v in WHEN.items()}, {v: k for k, v in THEN.items()}
    out += [f'when {back_when[r["when"]] if r["when"] != "every" else "every %d seconds" % r["seconds"]}: {back_then[r["then"]]}' + (f' "{r.get("text")}"' if r['then'] == 'say' else '') for r in plan['rules']]
    out.append('title screen with Play, ' + ('Levels, ' if o.get('levels') else '') + f'Settings (volume, music, full screen) and Quit; pause menu; a score counter; sounds; {o["music"]} music' if o['music'] != 'none' else 'title screen with Play, Settings and Quit; pause menu; score; sounds; no music')
    return out


FILLER = set('''a an the this that it its my me us i we you your they them he she his her their who someone can could would will want wants need please make made build create give let lets do does did have has having
game games little small mini tiny simple quick basic fun cute easy short new whole playable just some any every each all with without and or but so then than as at in on of to for from into by up down off out over through around along between across under above where which when while until before after
there here is are be been being get gets getting go goes going like about around called named one level levels player players hero screen way ways try tries whip put together id love build me us could would okay hey now also too very really more most many much keep keeps
different where whats that's thats world place style kind sort something things thing end ends start starts top bottom'''.split())


def judge_prompt(order, plan, seen):
    return f'''A person asked for a small game. It was built and played by a test program. Compare. Be strict: a thing counts only when the list names it, and an action counts only when the list says that it happens (to glide, climb, slide, duck, hide, open, grow, unlock are not the same as to walk). If the list only has something near it, that is false. A simple drawing is enough, exact art does not matter. Words that only describe (sleepy, tall, wise, tiny, giant) and the setting (a classroom, a harbor) are no things of their own: leave them out, and take the hero as there when the list has him.
Their words: {json.dumps(order, ensure_ascii=False)}
What is certainly in the game:
''' + '\n'.join('- ' + f for f in plan.facts) + '\nSeen while it was played: ' + '; '.join(seen) + '''
Answer with JSON only: {"parts":[{"words":"their words for one thing they want","in_game":true}]}. One entry for each concrete thing they asked for. in_game is false only when the list above does not contain it or contradicts it.'''


def judged(answer):
    """What the judge finds missing, in his words. No readable answer: None."""
    form = read(answer)
    parts = rows(form.get('parts')) if form else []
    if not parts:
        m = re.search(r'\[.*\]', str(answer), re.S)
        try:
            parts = rows(json.loads(m[0])) if m else []
        except ValueError:
            parts = []
    return [line(p.get('words'), 90) for p in parts if p.get('in_game') is False] if parts else None
