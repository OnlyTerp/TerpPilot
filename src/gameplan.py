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
from gamelay import CALM, ROOMS, Raw, lit

# what he may call it: (which part plays it, how it is laid out, goal without one named, what it is and what it can take)
KINDS = {
    'platformer': ('trail', dict(shape='across'), 'reach', 'side view, run and jump from ground to ground to an exit'),
    'climbing platformer': ('trail', dict(shape='up'), 'reach', 'side view, the hero climbs from ledge to ledge up to the top (a tower, a tree, a skyscraper)'),
    'auto runner': ('trail', dict(shape='across', moves=['run']), 'reach', 'side view, the hero runs by itself, you jump over gaps and obstacles'),
    'top-down': ('field', dict(shape='open'), 'collect', 'seen from above, walk (or drive, sail, fly) in all directions, with enemies, waves, shooting, hiding, chores (feed, water, clean, mine, deliver)'),
    'top-down maze': ('field', dict(shape='maze'), 'reach', 'seen from above, find the exit between walls; keys open its door'),
    'dungeon': ('field', dict(shape='rooms'), 'reach', 'seen from above, rooms joined by doorways; a locked door before the last room if there is a key; enemies, treasure, boss in the last room'),
    'cover the field': ('field', dict(shape='open'), 'cover', 'seen from above, drive or walk over every patch (mow, paint, clean, plough); things: one "patch"'),
    'racing': ('field', dict(shape='track', moves=['drive']), 'laps', 'seen from above, laps round a track, rivals do "race"'),
    '3D world': ('field', dict(shape='wide', view='3d'), 'collect', 'a 3D place seen from behind the hero, walk, drive or sail anywhere and collect'),
    '3D platformer': ('field', dict(shape='islands', view='3d', moves=['jump']), 'reach', '3D, jump or climb from island to island, higher and higher'),
    '3D downhill': ('field', dict(shape='slope', view='3d', moves=['run']), 'reach', '3D, the hero slides, skis, rolls or runs down a long slope by itself, you steer around things and catch things, the goal is at the bottom'),
    '3D maze': ('field', dict(shape='maze', view='3d'), 'reach', '3D maze seen from behind the hero'),
    'first-person maze': ('field', dict(shape='maze', view='first'), 'reach', '3D maze through the eyes of the hero'),
    '3D racing': ('field', dict(shape='track', view='3d', moves=['drive']), 'laps', '3D laps round a track'),
    '3D fishing': ('field', dict(shape='pier', view='3d'), 'collect', '3D, the hero stands on a pier, casts a line, waits for the bite and reels the fish in'),
    'falling things': ('shower', dict(way='down'), 'collect', 'the hero at the bottom catches or dodges what falls, or shoots it (hero can shoot); boss possible'),
    'flying shooter': ('shower', dict(way='left'), 'collect', 'the hero flies to the right, dodges, collects and may shoot; boss possible'),
    'downhill': ('shower', dict(way='up'), 'collect', 'the hero slides, skis, skates or dives on by itself and weaves left and right between what comes'),
    'invaders': ('shower', dict(way='down', rows=3), 'beat', 'rows of enemies march down and shoot, you shoot from below'),
    'brick breaker': ('paddle', dict(style='bricks'), 'beat', 'paddle, ball, bricks'),
    'pinball': ('pinball', {}, 'score', 'a pinball table with two flippers, a ball launcher and bumpers that light up'),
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
    'connect the dots': ('links', {}, 'solve', 'draw lines between the two dots of each colour, lines may not cross'),
    'pipes': ('pipes', {}, 'solve', 'turn pieces of pipe on a board until the water runs from the tap to its goal'),
    'sorting': ('sort', dict(style='bins'), 'score', 'things come along a conveyor belt and are put into the matching box, shelf or bin (books, trash, mail, socks)'),
    'recipe order': ('sort', dict(style='recipe'), 'score', 'things come along a conveyor belt and are taken in the order that a recipe card shows, stacked on a plate (cooking, burgers, potions)'),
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
    'soccer': ('kick', {}, 'score', 'a ball game with two goals seen from above (soccer, football, hockey): dribble past defenders (enemies), shoot past the goalie; things: the goalie, the defenders, the ball or puck'),
    'farming': ('farm', {}, 'collect', 'beds only: plant, water, wait, harvest, sell, buy sunshine (with animals, a market or other chores take top-down)'),
    'rhythm': ('beat', {}, 'score', 'hit falling notes in time with the arrow keys'),
}
ALSO = {'football': 'soccer', 'hockey': 'soccer', '3d downhill': '3D downhill', '3d runner': '3D downhill', 'runner': 'auto runner', 'endless runner': 'auto runner', 'maze': 'top-down maze', '3d': '3D world', 'topdown': 'top-down', 'dungeon crawler': 'dungeon', 'top-down dungeon': 'dungeon', 'shooter': 'falling things', 'space shooter': 'falling things', 'breakout': 'brick breaker',
        'sokoban': 'push puzzle', 'memory': 'memory cards', '2048': 'merge tiles', 'tetris': 'falling blocks', 'idle': 'clicker', 'frogger': 'road crossing', 'simon': 'repeat after me', 'tower defense': 'tower defence',
        'racing 3d': '3D racing', 'puzzle': 'push puzzle', 'arcade': 'falling things', 'idle clicker': 'clicker', 'whack a mole': 'whack', '3d racing': '3D racing', '3d platformer': '3D platformer', '3d maze': '3D maze', '3d world': '3D world'}
THEMES = 'meadow farm garden forest sunset desert night space snow sea lake cave candy city neon kitchen school castle sky volcano haunted'.split()
WALKS = {'trail', 'field'}
SHOWS = {'pinball', 'sort', 'shower', 'crates', 'cross', 'clicker', 'pipes', 'farm', 'kick'}        # the hero is drawn with what he carries here too
ROLES = dict(pickup='pickup', enemy='foe', hazard='hazard', boss='boss', friend='friend', companion='pal', shop='shop', checkpoint='post', hideout='hide', wind='zone', patch='patch', obstacle='block', chore='chore', stall='stall')
DOES = dict(stand='still', patrol='patrol', hop='hop', fly='fly', swoop='swoop', chase='chase', wander='roam', roll='roll', sleep='sleep', fall='fall', circle='circle', race='lap')
POWERS = {'heart': 'heal', 'shield': 'shield', 'speed': 'fast', 'high jump': 'high', 'double jump': 'jump', 'giant': 'big', 'tiny': 'small', 'time': 'time', 'star': 'star', 'key': 'key', 'magnet': 'magnet', 'triple shot': 'triple', 'wide paddle': 'wide'}
CAN = {'double jump': 'double', 'glide': 'glide', 'jetpack': 'jet', 'dash': 'dash', 'shoot': 'shoot', 'drive': 'drive', 'jump': 'jump', 'grow': 'eat', 'fly': 'fly'}
FLOORS = {'lift': 'lift', 'moving': 'slide', 'crumbling': 'crumble', 'bouncy': 'bounce', 'icy': 'ice', 'rope swing': 'swing', 'sliding doors': 'shutter'}
GROUNDS = 'ground plank cloud stone wood ice leaf moon hedge pancake island'.split()
WHEN = {'start': 'start', 'pickup taken': 'take', 'enemy beaten': 'beat', 'hero hurt': 'hurt', 'jump': 'jump', 'shot fired': 'fire', 'level done': 'level', 'game lost': 'lose', 'every': 'every', 'power taken': 'power', 'talked': 'talked', 'boss angry': 'angry', 'solved': 'solved', 'bought': 'buy', 'mistake': 'wrong'}
NOISES = 'purr meow bark roar splash bell chime engine quack buzz chirp laser whistle crackle cheer crunch moo wind tock'.split()
THEN = {'sound': 'sound', 'shake': 'shake', 'sparks': 'burst', 'flash': 'flash', 'text': 'say', 'points': 'points', 'lose points': 'cost', 'heart': 'heal', 'faster game': 'hurry', 'darker': 'dark', 'lighter': 'light', 'shield': 'shield', 'speed': 'fast', 'slow hero': 'slow', 'giant': 'big', 'tiny': 'small', 'high jump': 'high'}
WEATHER = ['rain', 'snow', 'storm', 'leaves', 'wind']
HOW = {'holds': 'holds', 'wears': 'wears', 'rides': 'rides', 'inside': 'inside', 'carries': 'holds', 'sits in': 'inside', 'sits on': 'rides', 'stands on': 'rides'}
MUSIC = ['jolly', 'calm', 'piano', 'tense', 'spooky', 'none']
CHORES = 'light|water|feed|clean|sweep|repair|fix|open|pet|plant|rescue|free|mine|chop|dig|scrub|wash|extinguish|hug|wake|paint|milk|shear|decorate'
RISING = {'water': 'blue', 'lava': 'orange', 'fire': 'red', 'sand': 'skin', 'slime': 'green', 'fog': 'white', 'ice': 'sky', 'tide': 'blue', 'sea': 'blue', 'flood': 'blue', 'magma': 'orange', 'acid': 'green'}
GOALS = dict(reach='reach', collect='collect', beat='beat', survive='survive', score='score', cover='cover', laps='laps')

FORM = '''{"title":"Acorn Run","kind":"platformer","theme":"forest",
"hero":{"name":"fox","look":"fox","color":"orange","can":["double jump"],"shot":"","with":{"name":"red scarf","look":"flag","color":"red","how":"wears"}},
"things":[{"is":"pickup","name":"acorn","look":"acorn","color":"brown","count":8},{"is":"enemy","name":"hedgehog","look":"hedgehog","color":"skin","count":3,"does":"patrol","beaten_by":"jump"}],
"goal":{"is":"reach","name":"burrow","look":"house"},
"set":{"levels":3,"lives":3,"timer":0,"hero_speed":1.0,"jump":1.0,"gravity":1.0,"enemy_speed":1.0},
"floor":{"name":"grass","look":"ground","special":["lift"]},
"extras":{"story":"","music":"jolly","best_score":false,"keep_progress":false,"faster_every":0,"dark_after":0,"combo":false,"credits":false,"stopwatch":false,"speedometer":false,"hint":false,"move_limit":false,"stars":false,"health_bar":false,"dark":false,"fog":false,"ghost":false,"rising":{},"minimap":false,"weather":"","day_and_night":0,"gauge":{},"ending":{}},
"rules":[{"when":"enemy beaten","then":"sparks"}],
"asked":[{"words":"a fox","name":"fox","by":"hero"},{"words":"collects acorns","name":"acorns","by":"things"},{"words":"swings on a rope","name":"rope","by":"new"}]}'''


def guide():
    return f'''You plan small games. A program has finished, playable frames; you fill in ONE form for it as JSON. If the person names a view (3D, top-down, platformer), the kind must have it. Everything has a sensible default, so leave out what the person did not ask for. The program adds title screen, settings, pause, restart, sounds, hearts, score and level counter by itself.
The form:
{FORM}
kind, exactly one of:
''' + '\n'.join(f'- {name}: {row[3]}' for name, row in KINDS.items()) + f'''
theme: {" ".join(THEMES)}
look (the nearest of these figures; name stays the person's own word): {" ".join(gamelooks.LOOKS)}
color: {" ".join(gamelooks.COLORS)}
hero can: {", ".join(CAN)} (shot = what it shoots; "grow" = gets bigger with each pickup and then eats smaller enemies); with = one thing that always goes with the hero, only if the person names it, how: holds (an umbrella, a broom, a lantern), wears (a hat), rides (a skateboard, a broom, a bike), inside (rolls along in a ball or bubble)
things "is": pickup (gives: {", ".join(POWERS)}; something that unlocks or lends a power, like a double jump, gives it; without "gives" it is what must be collected; "count" per level), enemy, hazard (hurts, cannot be beaten), boss (health 3 to 20, comes at the end), friend (says: a sentence), companion (comes along with the hero all the time: a pet, a helper; "do": collect or fight), shop (gives, price: paid with pickups), checkpoint, hideout (hides the hero from enemies: a table, a bush, low branches to duck under), wind (rising air, a thermal: carries the hero up), patch (only for cover the field), chore (something to do beside it with a key; "do" is the verb: water, feed, mine, chop, clean, sweep, repair, light, open, pet, plant, rescue, deliver, fish ...; "count" of them; "needs": a pickup that is used up for each), stall (a market: "sells" the name of a pickup, "price" for each in gold), obstacle (stands in the way and does not hurt: crates to hop over, trees)
enemy and hazard "does": {", ".join(DOES)}; "wander" goes about at random and bounces off the walls, "roll" rolls to and fro, "sleep" sleeps and wakes by turns, "chase" follows the hero when near; "shoots": seconds between shots; "speed": 0.5 to 2; beaten_by: jump, shot, both, nothing
waves of enemies (top-down): "waves":{{"name":"snail","look":"snail","count":5,"waves":3,"beaten_by":"shot"}}
goal: name and look are what the person reaches or gets at the end. "is": {", ".join(GOALS)} (survive uses the timer; count for score and laps)
floor name: the person's own word for what the hero jumps on (pancakes, rooftops, books); look: {" ".join(GROUNDS)}; special: {", ".join(FLOORS)} (rope swing: hangs from ropes and swings to and fro, to stand on; icy: the hero slides on; sliding doors: in mazes, they open and shut by themselves)
dungeon: "set" may have "rooms": 4 to 15 of them
clicker (these fields stand at the top of the form): hero = whoever the wish is about (the bear that is fed, the baker); "town":{{"name":"village","look":"house"}} only if the person wants a town, village, garden or the like that grows: more and more of them stand there and pay; the first pickup is what is clicked (the lemonade, not the money), "upgrades":[{{"name":"oven","look":"oven","price":15,"gives":"auto","amount":1}}] (gives: click or auto), name the upgrades with the person's own words, goal count = total to earn, "prestige":true for a prestige button, "visitor":{{"name":"customer","look":"person"}} for people who come by and pay, "meter":"happiness" names the bar, "money":"cookies"
quiz: "questions":[{{"ask":"...","right":"...","wrong":["...","...","..."]}}]
extras: best_score keeps a list of the five best (and the best time with stopwatch); hint = H shows the next step in a puzzle or the way in a maze; minimap = a small map in the corner; stars = one to three stars for how quickly a level is done; move_limit = a puzzle has to be solved in a limited number of moves; weather: rain, snow, storm, leaves, wind; day_and_night = seconds for one day; gauge = something that runs out and is filled again by a pickup, like {{"name":"fuel","seconds":40,"refill":"fuel can"}} (also air, energy, warmth; not for a meter that measures something else, that is new); faster_every, dark_after in seconds; ending = a last picture with a sentence when the game is won, only if they name one, like {{"text":"The sun comes up.","look":"sun"}}; dark = night from the start with a circle of light around the hero (flashlight, lantern, dark cave); fog = thick mist around, "thins" if it gets thinner on the way; ghost = a see-through copy of the hero that runs his best time or best lap again; rising = something that keeps coming and gets higher or nearer, like {{"name":"tide","of":"water","from":"below","seconds":45}} (of: water, lava, fire, sand, slime, fog, ice; from: below, behind (chases the hero), around); music piano = a soft piano; health_bar = a bar in place of the hearts. Hoops or rings to fly through are pickups with look hoop. In farming, an enemy is a pest that the hero scares off.
rules when: {", ".join(WHEN)} (with "seconds"); then: {", ".join(THEN)} (sound needs "like": one of {" ".join(NOISES)} and "name", their word for it, only for a sound the person names; text needs "text", others may have "amount" and "seconds")
"asked": go through the person's words from first to last. One entry for each single thing they want, never two in one: "words" copied letter by letter from their sentence with all that is said of the thing (what it does, how it moves, how it looks), "name" = one to three of these words that name it, "by" = which part of the form does it. If nothing in the form really does it, write "by":"new" and still fill in the rest. Do not pretend, and do not list things that every game has.
'''


# He changes his mind while he speaks: "with a fox, no wait, a cat"
TURNED = re.compile(r"(?i)\b(?:no,? wait|wait,? no|no,? sorry|sorry,? no|scratch that|i mean(?:t)?|or rather|actually,? (?:no\b|make\b|let'?s|a\b|an\b|the\b)|make that|no,? (?:make|a|an|the)|on second thought|change that|forget (?:that|the))\b")


def meant(form, order):
    """His wish as it stands at the end. Only his own words count, so nothing can come in that he never said."""
    text = line(form.get('meant'), 600)
    stems = lambda t: {gamelooks.stem(w)[:6] for w in re.findall(r"[a-z0-9]+", t.casefold())}
    if not TURNED.search(order) or not text or TURNED.search(text) or stems(text) - stems(order) - {'a', 'an', 'the', 'and', 'is', 'in', 'on', 'with'} or len(stems(text)) < .4 * len(stems(order)):
        return order
    return text


def prompt(order):
    turned = '\nThey change their mind while they speak. What they took back does not count any more. Put "meant" first in the form: their whole wish as it stands in the end, in their own words, without what they took back and without the words about it. "asked" then goes through "meant".' if TURNED.search(order) else ''
    return guide() + turned + '\nTHE WISH. This is the whole description, nothing more will come:\n' + json.dumps(order, ensure_ascii=False) + '\n\nFill in the form for exactly this wish now. Begin the answer with {"' + ('meant' if turned else 'title') + '": and write the JSON form only.'


SMALL = [('kind', 'What kind of game is it? Take exactly one of these: {kinds}.'), ('hero', 'Who or what does the player control? One to three words, the person\'s own.'), ('goal', 'What does the player collect, reach or do to win? One to four words, the person\'s own.'),
         ('danger', 'What is dangerous, chases the player or has to be avoided? One to three words, the person\'s own, or: nothing.'), ('place', 'Where does it take place? Take the nearest of these: {places}.')]


def small_prompt(order):
    """The same wish as five plain questions. Whoever does not fill in a long form may well answer these."""
    asks = ' '.join(f'{key}: {text}' for key, text in SMALL).format(kinds=', '.join(KINDS), places=', '.join(THEMES))
    return f'Somebody would like to play this little game: {json.dumps(order, ensure_ascii=False)}\nAnswer five questions about it. {asks}\nWrite one line of JSON like {{"kind":"platformer","hero":"fox","goal":"acorns","danger":"hedgehogs","place":"forest"}} and nothing else.'


def one_prompt(order, key):
    text = dict(SMALL)[key].format(kinds=', '.join(KINDS), places=', '.join(THEMES))
    return f'Somebody would like to play this little game: {json.dumps(order, ensure_ascii=False)}\n{text}\nAnswer with these words alone, no sentence.'


def grown(small, order):
    """A whole form from the five answers. What does not come from his sentence is left out: better plain than foreign."""
    said = {gamelooks.stem(w)[:5] for w in re.findall(r'[a-z]+', order.casefold())}
    his = lambda text: any(gamelooks.stem(w)[:5] in said for w in re.findall(r'[a-z]+', text.casefold()) if w not in FILLER)
    pick = lambda key: next((x for x in [name(re.sub(r'(?i)^\W*(?:an?|the|some|collect|reach|avoid|get)\W+', '', str(small.get(key) or '')).strip(' .'), '', 30)] if x and his(x) and not re.match(r'(?i)(?:nothing|none|no)\b', x)), '')
    kind = near(small.get('kind'), [*KINDS, *ALSO], None, .7)
    hero, aim, danger = pick('hero'), pick('goal'), pick('danger')
    if not kind or not (hero or aim or danger):
        return {}
    form = dict(kind=kind, title=(hero or aim or danger).title() + ' Game', things=[], set={}, asked=[])
    if hero:
        form['hero'] = dict(name=hero)
    if near(small.get('place'), THEMES, None, .7):
        form['theme'] = near(small['place'], THEMES, None, .7)
    if aim:
        if re.search(r'\b(?:flag|exit|door|finish\w*|home|house|castle|goal|top|end|line)\b', aim.casefold()):
            form['goal'] = dict({'is': 'reach'}, name=aim)
        else:
            form['things'].append({'is': 'pickup', 'name': aim, 'count': 8})
    if danger:
        form['things'].append({'is': 'hazard' if re.search(r'spike|lava|rock|asteroid|water|hole|pit|fire|falling', danger.casefold()) else 'enemy', 'name': danger, 'count': 3})
    return form


def filled(form, order):
    """Is this an answer about his wish at all? A refusal, or half a form, would become some game or other."""
    if not near(form.get('kind'), [*KINDS, *ALSO], None, .7):
        return False
    said = {gamelooks.stem(w)[:5] for w in re.findall(r'[a-z]+', order.casefold()) if w not in FILLER}
    names = [table(form.get('hero')).get('name'), table(form.get('goal')).get('name'), form.get('title'), form.get('kind'), form.get('money'), table(form.get('floor')).get('name'), *(t.get('name') for t in rows(form.get('things')) + rows(form.get('upgrades')))]
    return bool(rows(form.get('asked')) or rows(form.get('things')) or table(form.get('hero')).get('name')) and any(gamelooks.stem(w)[:5] in said for n in names for w in re.findall(r'[a-z]+', str(n or '').casefold()))


def formed(order, ask):
    """The form for his wish: the whole one, then five questions at once, then each of them alone. {} when none of that is about his wish."""
    form = read(ask(prompt(order)))
    if filled(form, order):
        return form
    small = read(ask(small_prompt(order)))
    for alone in (False, True):
        if alone:
            for key, _ in SMALL:
                if not small.get(key):
                    small[key] = line(str(ask(one_prompt(order, key))).strip().split('\n')[0].strip(' ."*`'), 40)
        form = grown(small, order)
        if form and (alone or all(small.get(key) for key, _ in SMALL)) and filled(form, order):
            return form
    return {}


def whole_order(form, order):
    """His first sentence and every change since. Much is read off his words, and a change alone would lose what he said at the start."""
    said = line(form.get('said'), 1500)
    if form.pop('swapped', None):
        return said
    if re.search(r"(?i)\b(?:remove|get rid|without|no more|take (?:out|away)|drop|delete|turn off|no|instead|replace|swap|change|make the)\b", order):
        # What he does not want any more must not come back out of the first sentence
        gone = {gamelooks.stem(w)[:6] for w in re.findall(r'[a-z]{3,}', order.casefold())} - {gamelooks.stem(w)[:6] for w in [*FILLER, 'levels', 'level', 'remove', 'faster', 'slower']}
        said = ' '.join(w for w in said.split() if gamelooks.stem(re.sub(r'[^a-z]', '', w.casefold()))[:6] not in gone)
    return f'{said.rstrip(" .")}. {order}' if said else order


def change_prompt(form, order):
    return guide() + 'This game is there already:\n' + json.dumps({k: v for k, v in form.items() if k not in ('asked', 'said')}, ensure_ascii=False) + '\nThe person now wants this change, and everything else as it is:\n' + json.dumps(order, ensure_ascii=False) + \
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
        for m in re.finditer(r'"(meant|title|kind|theme|hero|things|goal|set|floor|extras|rules|asked|waves|visitor|town|prestige|upgrades|questions|meter|money)"\s*:\s*', text):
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
    if word == 'leaf':
        return 'leaves'
    return word + 'es' if word.endswith(('us', 'ss')) else word if word.endswith('s') else word[:-1] + 'ies' if word.endswith('y') and word[-2:-1] not in 'aeiou' else word + ('es' if word.endswith(('x', 'ch', 'sh')) else 's')


def some(n, word):
    return f'1 {word}' if n == 1 else f'{n} {many(word)}'


def folder(title):
    word = ''.join(w[:1].upper() + w[1:] for w in re.findall(r'[A-Za-z0-9]+', title))[:28]
    return word if word and word[0].isalpha() and word.upper() not in ('CON', 'PRN', 'AUX', 'NUL') else 'Game' + word


class Plan(dict):
    """What gets built. misses: what he asked for and does not get, in his words. facts: what is in it, in plain sentences."""
    misses, new, facts, form, parts, loose, said = (), (), (), None, {}, (), ''


def compile(form, order='', seed=0):
    """Never refuses. Whatever the form says, a playable game comes out."""
    form = copy.deepcopy(form) if isinstance(form, dict) else {}
    for key in ('clicker', 'quiz', 'farming'):
        if isinstance(form.get(key), dict):             # some put the fields of a kind in a box of their own
            form = {**form.pop(key), **{k: v for k, v in form.items() if v not in ([], {}, '', None)}}
    if not form.get('upgrades'):
        form['upgrades'] = [u for a in rows(form.get('asked')) for u in rows(a.get('upgrades'))]
    misses, facts = [], []
    kind = near(form.get('kind'), [*KINDS, *ALSO], None, .7)
    kind = ALSO.get(kind, kind) or guess(order)
    kind = seen_from(kind, order)
    part, frame, goal_kind, _ = KINDS[kind]
    walks = part in WALKS
    if part == 'farm' and any(near(x.get('is'), ROLES) == 'chore' and not re.search(r'plant|water|sow|harvest|pick|grow', str(x.get('do')).casefold()) for x in rows(form.get('things'))):
        kind = 'top-down'                   # animals and a market need a place to walk about
        part, frame, goal_kind, _ = KINDS[kind]
        walks = True
    if part == 'trail' and any(near(x.get('is'), ROLES) == 'patch' for x in rows(form.get('things'))):
        kind, (part, frame, goal_kind, _) = 'cover the field', KINDS['cover the field']
    theme = near(form.get('theme'), THEMES, None, .7) or next((t for t in THEMES if re.search(rf'\b{t}\b', order.casefold())), 'castle' if kind == 'dungeon' else 'meadow')
    if re.search(r'\b(?:school(?! bus)|classrooms?|hallways?|gym|gymnasium|playground|lockers?)\b', order.casefold()) and not any(re.search(rf'\b{t}\b', order.casefold()) for t in THEMES if t not in ('school', 'night')):
        theme = 'school'
    elif theme in ('night', 'meadow', 'haunted', 'city', 'sky') and re.search(r'\b(?:library|office|attic|bedroom|museum|classroom|hall|living room|bakery|restaurant)\b', order.casefold()) and not re.search(rf'\b{theme}\b', order.casefold()):
        theme = 'kitchen'                   # the one place that is indoors
    if re.search(r'\b(?:neon|cyber ?punk|futuristic city|city at night|night city)\b', order.casefold()):
        theme = 'neon'
    settings, extras, floor = table(form.get('set')), table(form.get('extras')), table(form.get('floor'))

    def look(row, fallback='star'):
        row = table(row)
        figure, tint = gamelooks.look(row.get('look'), row.get('name'), row.get('color'), fallback)
        if figure == 'boat' and theme == 'space':
            figure, tint = 'rocket', 'white' if tint == 'brown' else tint
        return figure, 'green' if figure in ('tree', 'bush', 'plant', 'cactus') and tint == 'brown' else tint

    # ---- the hero
    h = table(form.get('hero'))
    figure, tint = look(h, 'person')
    can = [CAN[c] for c in dict.fromkeys(near(c, CAN) for c in words(h.get('can'))) if c]
    if re.search(r'\b(?:jet.?packs?|rocket (?:boots|pack))\b', order.casefold()) and 'jet' not in can and walks:
        can.append('jet')
    moves = list(dict.fromkeys(frame.get('moves', []) + can))
    if part == 'trail':
        moves = [m for m in moves if m in ('run', 'double', 'glide', 'jet', 'dash', 'shoot', 'fly')]
        if 'fly' in moves:
            moves = [m for m in moves if m != 'double']
    elif part == 'field':
        if figure in ('car', 'truck', 'tractor', 'boat', 'submarine', 'rocket', 'spaceship', 'ufo', 'plane', 'paperplane') and frame['shape'] != 'islands' and 'drive' not in moves:
            moves.append('drive')
        if frame['shape'] == 'slope':
            moves = ['run'] + [m for m in moves if m in ('fly', 'jump')] + (['jump'] if 'jump' not in moves and re.search(r'\b(?:jump|hop|leap)', order.casefold()) else [])
        if frame['shape'] == 'maze':
            moves = [m for m in moves if m not in ('drive', 'jump', 'double')]
        moves = [m for m in moves if m in ('double', 'jet', 'dash', 'shoot', 'drive', 'jump', 'eat', 'fly', 'run')]
        if 'jet' in moves and not {'jump', 'run', 'drive'} & set(moves):
            moves.append('jump')
        if 'double' in moves and 'jump' not in moves:
            moves.append('jump')
    speed, jump = number(settings.get('hero_speed'), .6, 1.7, 1.0), number(settings.get('jump'), .75, 1.7, 1.0)
    if (walks or part == 'shower') and 'shoot' not in moves and re.search(r'\b(?:shooter|shoots?|shooting|blasts?|blaster|lasers?(?! (?:dot|pointer|light)))\b', order.casefold()):
        moves.append('shoot')
    hero = dict(name=name(h.get('name'), figure), look=figure, tint=tint, moves=moves, speed=speed, jump=jump)
    hero['gravity'] = number(settings.get('gravity'), .4, 1.5, 1.0)
    if hero['gravity'] == 1 and re.search(r'\b(?:low|no|zero|less|moon) gravity\b', order.casefold()):
        hero['gravity'] = .5
    if hero['gravity'] != 1 and part == 'field' and frame['shape'] in ('open', 'wide') and 'jump' not in moves:
        moves.append('jump')
    more = table(h.get('with'))
    if not name(more.get('name')) and (rides := re.search(r'\b(?:on|in|rows|rides|riding|rowing) (?:an?|his|her|their|its) (?:\w+ ){0,2}?(bicycle|bike|skateboard|scooter|surfboard|snowboard|broomstick|rowboat|boat|canoe|raft|sled)\b', order.casefold())) and figure not in ('boat', 'bike', 'skateboard') and gamelooks.known(rides[1]):
        more = dict(name=rides[1], look=rides[1], how='rides')
    if name(more.get('name')) and part in (*WALKS, *SHOWS):
        thing, hue = look(more, 'ball')
        hero['with'] = dict(name=name(more['name']), look=thing, tint=hue, how=HOW.get(near(more.get('how'), HOW), 'holds'))

    # ---- numbers
    puzzle = part in ('crates', 'beams', 'cards', 'tiles', 'links', 'pipes')
    wanted = number(settings.get('levels'), 1, 999, 3 if part in ('crates', 'beams', 'links', 'pipes') else 1)
    if not re.search(r'level|stage|world|floors|rooms', order.casefold()) and order:
        wanted = min(wanted, 3 if puzzle else 1 if goal_kind == 'cover' else 2)
    if wanted == 1 and re.search(r'\blevel select|\blevels\b', order.casefold()):
        wanted = 3
    if m := re.search(rf'\b(\d+|{"|".join(list(NUMBERS)[2:])}) (?:\w+ )?(?:boards?|puzzles|maps|courses|tracks|worlds|rounds|floors|mazes)\b', order.casefold()):
        wanted = max(wanted, int(m[1]) if m[1].isdigit() else NUMBERS[m[1]])
    levels = min(wanted, 10 if puzzle else 8 if walks else 6)
    if wanted > levels:
        misses.append(f'{wanted} levels, there are {levels}')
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
        if role == 'pal' and not walks:
            role = 'friend'
        figure, tint = look(x, dict(foe='slime', boss='devil', hazard='spikes', friend='owl', shop='house', post='flag', pal='dog', hide='bush', zone='cloud', patch='leaf', stall='house').get(role, 'coin'))
        thing = dict(role=role, name=name(x.get('name'), figure), look=figure, tint=tint, does=DOES.get(near(x.get('does'), DOES), ''), count=number(x.get('count'), 1, 200, dict(pickup=6, foe=2, hazard=2, chore=4).get(role, 1)))
        power = POWERS.get(near(x.get('gives'), POWERS), '') if x.get('gives') else ''
        if role == 'pickup' and not power and figure == 'key' and walks and part == 'field' and frame['shape'] in ('maze', 'rooms'):
            power = 'key'
        thing['power'] = power
        if role == 'pickup' and not power and walks and frame['shape'] != 'slope' and (deed := re.search(rf"(?:\b(?:to|you|i|he|she|and|can|must|then) (?=(?:{CHORES})\b)|\b(?=(?:{CHORES})(?:s|es|ing)\b))({CHORES})(?:s|es|ing)?\b(?:\W+[\w'’-]+){{0,3}}?\W+{re.escape(gamelooks.stem(thing['name'].casefold().split()[-1]))}", order.casefold())):
            role = thing['role'] = 'chore'          # "lights each lamp" is something to do there, not to take along
            x = {**x, 'do': deed[1]}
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
        if role == 'pal':
            job = f'{x.get("do")} {x.get("does")} {x.get("says")}'.casefold()
            thing.update(does='pal', count=1, helps='fight' if re.search(r'fight|attack|protect|shoot|beat|bite', job) else 'collect' if re.search(r'collect|fetch|pick|gather|find|help|grab', job) else '')
        if role == 'boss':
            thing['health'] = number(x['health'], 2, 20, 8) if x.get('health') else 0
        if role == 'friend':
            thing['says'] = line(x.get('says')) or f'Hello! Good luck, {hero["name"]}.'
        if role == 'chore':
            verb = name(x.get('do'), 'use', 14).casefold()
            verb = 'fish' if re.search(r'\b(?:fish|cast|reel|angle)', verb) else verb
            thing.update(verb=verb, needs=name(x.get('needs')), hits=3 if verb.split()[0] in ('mine', 'chop', 'dig', 'break', 'smash', 'saw', 'drill') else 1, points=3, power='', counts=True)
        if role == 'stall':
            thing.update(needs=name(x.get('sells')), price=number(x.get('price'), 1, 50, 2), power='')
        if role == 'shop':
            thing['price'] = number(x.get('price'), 1, 12, 3)
            thing['power'] = power or 'heal'
        things.append(thing)
    if walks:
        jobs(things, order.casefold())
    w = table(form.get('waves'))
    many_waves = re.search(r'\b(?:(\w+) )?waves?\b(?! *(?:pool|machine))', order.casefold())
    if many_waves and not w and part == 'field' and frame['shape'] in ('open', 'wide') and re.search(r'\bwaves? (?:of|counter|mode|number)|\b(?:surviv|fight|beat|last|each|every|next|new)\w*[^,.]*\bwaves?\b', order.casefold()):
        if foe := next((t for t in things if t['role'] == 'foe' and t['does'] != 'still' and not t['shoots']), None) or next((t for t in things if t['role'] == 'foe'), None):
            if foe['does'] == 'still' or foe['shoots']:        # turrets stay where they are, somebody else comes in waves
                foe = dict(name='drone', look='drone', tint='grey', count=4)
            w = dict(name=foe['name'], look=foe['look'], color=foe['tint'], count=max(3, foe['count']))
    if w and many_waves and (n := NUMBERS.get(many_waves[1] or '') or (int(many_waves[1]) if (many_waves[1] or '').isdigit() else 0)):
        w['waves'] = n
    if w and part == 'field':
        # They come in waves, so they are not there from the start as well
        things = [t for t in things if t['role'] != 'foe' or many(t['name'].casefold()) != many(name(w.get('name')).casefold())]
    if w and part == 'field' and frame['shape'] in ('open', 'wide'):
        figure, tint = look(w, 'slime')
        waves = dict(label=name(w.get('name'), figure), look=figure, tint=tint, count=number(w.get('count'), 1, 10, 4), waves=number(w.get('waves'), 1, 10, 3), does='chase', speed=70.0 * number(w.get('speed'), .4, 2.0, 1.0),
                     health=number(w.get('health'), 1, 4, 1), beaten='', points=5, shoots=0.0, reach=2000.0)

    # ---- where it ends
    g = table(form.get('goal'))
    aim = GOALS.get(near(g.get('is'), GOALS), goal_kind) if g.get('is') else goal_kind
    figure, tint = look(g, 'flag') if g else ('flag', 'gold')
    goal = dict(kind=aim if walks or aim in ('survive',) else goal_kind, name=name(g.get('name'), figure), look=figure, tint=tint, count=number(g.get('count'), 0, 100000, 0))
    if g.get('name') and aim == 'reach':
        goal['named'] = True
    options = dict(menu=True, levels=levels > 1, music=near(extras.get('music'), MUSIC, 'jolly' if theme not in ('haunted', 'cave', 'volcano') else 'spooky'))
    if weather := near(extras.get('weather'), WEATHER):
        options['weather'] = weather
    if walks and (extras.get('minimap') or re.search(r'\b(?:radar|mini.?map)\b', order.casefold())):
        options['map'] = True
        things[:] = [t for t in things if not re.search(r'\b(?:radar|mini.?map)\b', t['name'].casefold())]
    low = order.casefold()
    if options['music'] != 'none' and re.search(r'\bpiano\b', low):
        options['music'] = 'piano'
    without = form.get('without') if isinstance(form.get('without'), list) else ()
    if 'ghost' not in without and (extras.get('ghost') or re.search(r'\bghosts?\b[^.]*\b(?:best|fastest|last|previous|lap|record)\b|\b(?:best|fastest|last|previous)\b[^.]*\bghosts?\b', low) or frame.get('shape') == 'track' and re.search(r'\bghost (?:racer|car|kart|driver|rider|lap|run)s?\b', low)) and walks:
        options['ghost'] = options['watch'] = options['best'] = True
    if foggy := extras.get('fog') or re.search(r'\b(?:fog|foggy|mist|misty)\b', low):
        options['fog'] = 'thins' if 'thin' in str(foggy) or re.search(r'\b(?:fog|mist)\b[^.]*\b(?:thins?|clears?|lifts?|fades?)\b', low) else True
    if coming := rising(table(extras.get('rising')), low, kind) if walks and 'rising' not in without else None:
        if not coming.get('way'):
            misses.append(coming['name'])
        else:
            options['rise'] = coming
    for key, to in (('best_score', 'best'), ('keep_progress', 'keep'), ('combo', 'combo'), ('credits', 'credits'), ('dark', 'dark'), ('health_bar', 'bar'), ('stopwatch', 'watch'), ('speedometer', 'speedo'), ('hint', 'hint'), ('move_limit', 'limit'), ('stars', 'stars')):
        if extras.get(key) and str(extras[key]).casefold() not in ('false', 'no', '0', 'none'):
            options[to] = True
    if options.get('dark') and not re.search(r'\b(?:dark\w*|flash.?lights?|torch\w*|lanterns?|head.?l(?:ight|amp)s?|spot.?light|pitch|black.?out|shadows?|blind|lights? (?:out|go|fail)\w*|spooky|cave|unlit)\b', low):
        options.pop('dark')                 # "at night" has stars and a moon. To see nothing is another wish
    if walks and re.search(r'\b(?:flash.?light|torch(?:light)?|pitch.?(?:dark|black)|dark (?:corridors?|caves?|halls?|tunnels?|dungeons?|mazes?|rooms?|forest))\b', low):
        options['dark'] = True
    if re.search(r'\b(?:timer|clock|time)\b[^,.]*\b(?:stops?|counts? up|how (?:long|fast|quick\w*)|records?)\b|\bstop.?watch\b|\bhow (?:long|fast|quick\w*) (?:i|you|it)\b', low) and part not in ('shower', 'snake', 'cross', 'flap', 'clicker'):
        options['watch'], timer = True, 0       # a clock that runs up, not one that runs out
    if options.get('watch') or frame.get('shape') == 'track' and re.search(r'\btimes?\b|record', order.casefold()):
        options['watch'] = options['best'] = True
    if story := line(extras.get('story'), 200):
        options['story'] = story
    if faster := number(extras.get('faster_every'), 0, 120, 0):
        options['hurry'] = max(5, faster)
    if m := re.search(rf'\b(?:faster|quicker|speeds? up|harder|speed (?:increases?|rises?|goes up)|increas\w* (?:the |its |in )?speed)\b[^,.;]*?\b(?:every|each|per|after)(?: time)?(?: (\d+|{"|".join(NUMBERS)}|twenty|fifty|hundred))? (points?|scores?|[a-z]+)', low):
        many_ = NUMBERS.get(m[1] or '') or dict(twenty=20, fifty=50, hundred=100).get(m[1]) or (int(m[1]) if (m[1] or '').isdigit() else 0)
        if m[2].startswith(('point', 'score')):
            options['hurry_by'] = dict(what='score', many=many_ or 10, said='points')
        elif any(gamelooks.stem(m[2]) in t['name'].casefold() for t in things if t['role'] == 'pickup'):
            options['hurry_by'] = dict(what='got', many=many_ or 3, said=m[2])
        if options.get('hurry_by'):
            options.pop('hurry', None)
    if dim := number(extras.get('dark_after'), 0, 600, 0):
        options['dim'] = max(20, dim)
        if re.search(r'\bbefore\b', order.casefold()) and not timer:
            timer = options['dim'] = max(60, dim)         # out before dark: the dark is the clock
    last = table(extras.get('ending'))
    if text := line(last.get('text'), 62):
        figure, tint = look(last, 'star')
        options['ending'] = dict(text=text, look=figure, tint=tint)
    if day := number(extras.get('day_and_night'), 0, 300, 0):
        options['day'] = min(60, max(16, day))
    drain = table(extras.get('gauge'))
    if name(drain.get('name')) and part in ('trail', 'field', 'shower', 'snake'):
        refill = name(drain.get('refill'))
        same = [t['name'] for t in things if t['role'] == 'pickup' and {gamelooks.stem(w) for w in t['name'].casefold().split()} & {gamelooks.stem(w) for w in refill.casefold().split()}]
        options['gauge'] = dict(name=name(drain['name'], '', 14), seconds=max(20, number(drain.get('seconds'), 10, 180, 40)), refill=same[0] if same else '')
    if options.get('limit') and part not in ('crates', 'pipes', 'beams', 'links', 'gems'):
        options.pop('limit')
        misses.append('a limited number of moves')
    if options.get('speedo') and part not in WALKS:
        options.pop('speedo')
    if options.get('hint') and part not in ('crates', 'beams', 'links', 'pipes', 'sort', 'tiles', 'gems', 'cards', 'quiz') and not (part == 'field' and frame['shape'] not in ('islands', 'slope', 'track')):
        options.pop('hint')
        misses.append('a hint button')
    rules = []
    for r in rows(form.get('rules'))[:8]:
        when, then = near(r.get('when'), WHEN), near(r.get('then'), THEN)
        if when and then and (when != 'jump' or part in WALKS) and (when != 'pickup taken' or part in (*WALKS, 'shower', 'snake', 'cross', 'flap', 'crates', 'cards', 'farm')):
            if when in ('hero hurt', 'mistake') and THEN[then] in ('heal', 'shield', 'star'):
                continue                    # who gets back at once what he lost can never lose
            rule = dict(when=WHEN[when], then=THEN[then], amount=number(r.get('amount'), 0, 20, 1.0) or 1.0, seconds=number(r.get('seconds'), 1, 120, 5 if when != 'every' else 10))
            if THEN[then] == 'hurry':
                if when == 'every' and (options.get('hurry') or options.get('hurry_by')):
                    continue                # it does so already
                rule['amount'] = min(1.5, max(.6, rule['amount'] if rule['amount'] != 1 else 1.15))
            if THEN[then] == 'say':
                rule['text'] = line(r.get('text'), 60)
            if THEN[then] == 'cost':
                rule['amount'] = max(1, abs(number(r.get('amount'), -20, 20, 1.0)))
            if THEN[then] == 'sound':
                noise = near(r.get('like'), NOISES) or near(r.get('name'), NOISES)
                if not noise:
                    continue
                rule.update(sound=noise, name=name(r.get('name'), noise))
            if r.get('color'):
                rule['tint'] = gamelooks.color(r['color'], 'gold')
            rules.append(rule)

    title = name(form.get('title'), many(hero['name']).title() + ' Game', 30)
    Plan.kind_name = ''
    plan = Plan(title=title, kind=part, view=frame.get('view', '2d'), theme=theme, folder=folder(title), shape=frame.get('shape', ''), levels=levels, lives=lives, timer=timer, things=things, waves=waves, floors=[], looks=[],
                board={}, rules=rules, options=options, icy=False, hero=hero, goal=goal, ways=None, slot=f'{folder(title).casefold()}-{random.Random(title + order).randrange(16 ** 6):06x}' if options.get('best') or options.get('keep') else '', walls=dict(look='rock', tint='grey', count=0),
                ground=dict(look=near(floor.get('look'), GROUNDS, 'ground'), tint=gamelooks.color(floor.get('color'), '') if floor.get('color') else ''))
    plan['seed'] = seed
    said = re.search(rf'\b(\d+|{"|".join(NUMBERS)}|a dozen|dozens? of) (?:\w+ )?(?:rooms|chambers)\b', order.casefold())
    rooms = 12 if said and 'dozen' in said[1] else int(said[1]) if said and said[1].isdigit() else NUMBERS.get(said[1]) if said else None
    if part == 'field' and frame['shape'] == 'rooms':
        wanted = rooms or number(settings.get('rooms'), 4, 15, 6)
        plan['rooms'] = next((n for n in ROOMS if n >= wanted), max(ROOMS))
        if rooms and rooms > plan['rooms']:
            misses.append(f'{rooms} rooms: there are {plan["rooms"]}')
    plan.said = order.casefold()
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
    cover = plan['things'][0] if plan['things'] else goal
    options['cover'] = {k: cover[k] for k in ('name', 'look', 'tint')}
    asked = [(line(a.get('words'), 90), str(a.get('by') or '')) for a in rows(form.get('asked'))]
    plan.new = [w for w, by in asked if w and re.match(r'\W*(?:new|nothing|none|not )', by.casefold() + ' ')]
    plan.misses, plan.form, plan.kind_name = misses, form, kind
    form['kind'], form['title'], form['theme'] = kind, title, theme
    form['set'] = {**settings, 'levels': levels}
    finer(plan, plan.said)
    plan.facts = tell(plan)
    return plan


WATERS = 'lake|pond|river|sea|ocean|pool|stream|creek|lagoon|bay'
AIR = {'steam': r'steam\w*', 'bubbles': r'bubbl(?:es|ing|y)', 'smoke': r'smok(?:e|y|ing)', 'petals': r'(?:falling |cherry )?(?:petals|blossoms?)', 'fireflies': r'fireflies|glow.?worms?|glowing (?:dust|spores|lights)', 'sparkles': r'sparkles|sparkling (?:dust|air|stars)|stardust|glitter'}


def finer(plan, low):
    """The small things of his sentence that no form asks for: where the way out stands, what is hidden, who cheers."""
    goal, things, options, part = plan['goal'], plan['things'], plan['options'], plan['kind']
    if part in WALKS:
        if goal['kind'] == 'reach' or goal.get('exit'):
            if m := re.search(rf"\b(?:reach|finish|goal|flag|get|gets|exit|end|home|house|way|to)\b[^,.]*?\b(?:at|by|near|beside|to|into|across|on)(?: the| a)?(?: shores?(?: of)?(?: the| a)?)?(?: \w+)? ({WATERS})\b", low):
                goal['by'] = m[1]
            if re.search(r"\b(?:hidden|secret)\b[^,.]{0,24}\b(?:exit|door|way out|portal|gate|goal|" + re.escape(goal['name'].casefold().split()[-1]) + r")\b", low):
                goal['secret'] = True
        for t in things:
            if re.search(rf"\b(?:glow\w*|shin(?:y|ing)|luminous|radiant|magical?|sparkling|neon)\s+(?:\w+\s+)?{re.escape(gamelooks.stem(t['name'].casefold().split()[-1]))}", low):
                t['glows'] = True
        for t in [t for t in things if t['role'] in ('pickup', 'chore')]:
            if re.search(rf"\b(?:hidden|secret)\s+(?:\w+\s+){{0,2}}?{re.escape(gamelooks.stem(t['name'].casefold().split()[-1]))}", low):
                t['secret'] = True
        if part == 'field' and plan['shape'] != 'islands' and not {'jump', 'fly', 'drive', 'run'} & set(plan['hero']['moves']) and re.search(r'\b(?:hop|hops|hopping|hoppy)\b', low):
            plan['hero']['moves'].append('hop')
    elif part == 'paddle' and re.search(r'\b(?:glow\w*|shin(?:y|ing)|neon|fiery|luminous)\s+(?:\w+\s+)?ball\b', low):
        plan['board']['ball_glows'] = plan.parts['ball_glows'] = True
    elif part != 'clicker':
        # On a board somebody can sit beside it, and be glad with the player
        who = next((t for t in things if t['role'] == 'friend'), None)
        if m := re.search(r"\b(?:an?|the|my|his|her)\s+((?:\w+\s+){0,2}?\w+)\s+(?:that|who|which)\s+(?:cheer|clap|watch|danc|celebrat|applaud|smile|laugh|sing|jump|root|encourag)", low):
            figure, tint = gamelooks.look('', m[1], '', 'owl')
            who = who if who and who['look'] == figure else dict(name=m[1], look=figure, tint=tint)
        if not who and part in ('gems', 'tiles') and plan['hero']['look'] != 'person':
            who = plan['hero']
        if who:
            options['mascot'] = dict(name=who['name'], look=who['look'], tint=who['tint'], sleepy=bool(re.search(r'\bsleep(?:y|ing)\b', low)))
    if part in WALKS and options.get('dark') and (m := re.search(r'\b(flash.?light|torch|head.?lights?|head.?lamp|search.?light|spot.?light|lamp|lantern)\b', low)) and (table(plan['hero'].get('with')).get('look') == 'lantern' or 'light' in m[1] or m[1] == 'torch'):
        options['beam'] = m[1]
    if options.get('weather') in (None, '', 'wind'):
        for sort, pattern in (('storm', r'thunder\w*|lightning|storms?|stormy'), ('snow', r'blizzards?|snow ?storm|snow(?:ing|fall)'), ('rain', r'rain(?:s|y|ing|fall|storm)?')):
            if re.search(rf'\b(?:{pattern})\b', low) and not any(re.search(rf'\b(?:{pattern})\b', t['name'].casefold()) for t in things):
                options['weather'] = sort
                break
    if not options.get('weather'):
        named = ' '.join(t['name'].casefold() for t in things)
        options['weather'] = next((k for k, pattern in AIR.items() if re.search(rf'\b(?:{pattern})\b', low) and not re.search(rf'\b(?:{pattern})\b', named)), '')
        if not options['weather']:
            options.pop('weather')


def jobs(things, low):
    """What his sentence says of a thing that the form only laid there: fish are reeled in, parcels are brought somewhere."""
    if re.search(r'\b(?:reel|cast|angl|fish(?:es|ing)? for|goes fishing|fisherman|fisher\b)', low) and not any(t.get('verb') == 'fish' for t in things):
        for t in [t for t in things if t['role'] == 'pickup' and not t['power'] and t['look'] in ('fish', 'shark')][:1]:
            t.update(role='chore', verb='fish', needs='', hits=4, points=3, counts=True)
    for t in [t for t in things if t['role'] in ('foe', 'hazard') and re.search(r'turret|cannon|sentr', t['name'].casefold())]:
        t.update(role='foe', does='still', shoots=t['shoots'] or 2.4)
    for t in [t for t in things if t['role'] in ('foe', 'hazard') and t['does'] in ('', 'still', 'patrol') and not t['shoots']]:
        root = re.escape(gamelooks.stem(t['name'].casefold().split()[-1]))
        if re.search(rf"\broll(?:s|ing)?\b(?:\W+\w+){{0,2}}?\W+{root}|{root}\w*(?:\W+\w+){{0,2}}?\W+roll", low):
            t['does'] = 'roll'
        elif re.search(rf"\b(?:wander|bounc|roam|drift)\w*(?:\W+\w+)?\W+{root}|{root}\w*(?:\W+\w+){{0,2}}?\W+(?:wander|bounc|roam|drift)|{root}\w*[^,.]*\brandomly", low):
            t['does'] = 'roam'
        elif re.search(rf"\bchasing (?:\w+ )?{root}|{root}\w*(?:\W+\w+){{0,2}}?\W+chas", low):
            t['does'] = 'chase'
    for t in [t for t in things if t['role'] in ('foe', 'pickup') and not t['power'] and not t.get('shoots')]:
        # The hero is the one who chases: what he chases runs away, and he catches it
        root = re.escape(gamelooks.stem(t['name'].casefold().split()[-1]))
        root = {'mouse': 'mouse|mice', 'mice': 'mouse|mice', 'goose': 'goose|geese', 'sheep': 'sheep'}.get(root, root)
        if m := re.search(rf"(?<!to be )\b(?:chas(?:es?|ing)|hunt(?:s|ing)?|herd(?:s|ing)?|rounds? up|catch(?:es|ing)? (?:running|runaway|escaped|escaping))\s+(?:(?!the player|me\b|you\b|him\b)\w+\s+){{0,2}}?(?:{root})", low):
            if not re.search(rf"(?:{root})\w*\W+(?:that |which |who )?(?:chas|hunt)", low):
                t.update(role='pickup', does='flee', speed=95.0, reach=120.0, counts=True, points=t.get('points') or 2, power='', count=max(4, min(10, t['count'])))
                t.pop('beaten', None)
    goods = next((t for t in things if t['role'] == 'pickup' and not t['power']), None)
    places = [t for t in things if t['role'] == 'chore' and t['verb'] != 'fish']
    if goods and len(places) == 1 and not places[0]['needs'] and re.search(r'\b(?:deliver|bring|carr(?:y|ies)|put|drop|bounc|toss|throw|fill|feed|load)\w*\b', low):
        if places[0]['verb'] == 'use':
            places[0]['verb'] = 'deliver'
        places[0]['needs'] = goods['name']


def rising(said, low, kind):
    """What comes nearer all the time: the form's word for it, or his own when the form forgot it. Without "way" this kind of game has no place for it."""
    stuff = r'tide|water|lava|sea|flood|sand|slime|fog|fire|magma|acid|ice'
    his = re.search(rf'\b(?:rising (?P<a>(?:\w+ )?(?:{stuff}))|(?P<b>tide|{stuff})(?: that)?(?: \w+ly)? (?:rises|rising|rise|creeps up|comes up|climbs)|(?P<c>tide|flood)\b)', low)
    called = name(said.get('name')) or his and next(x for x in his.groupdict().values() if x)
    if not called:
        return None
    of = near(said.get('of'), RISING) or next((w for w in RISING if w in called), 'water')
    part, frame, *_ = KINDS[kind]
    shape = frame['shape']
    way = near(said.get('from'), ['below', 'behind', 'around'], 'below')
    if re.search(r'\b(?:chas|behind|pursu)', low) and shape == 'across' and not his:
        way = 'behind'
    if part == 'trail':
        way = 'behind' if way == 'behind' and shape == 'across' else 'below'
    else:
        way = {'open': 'around', 'wide': 'around', 'islands': 'below', 'maze': 'full', 'rooms': 'full', 'track': 'full'}.get(shape, '')
    return dict(name=called, tint=RISING[of], seconds=float(number(said.get('seconds'), 20, 120, 40)), way=way)


# places that are known by what stands there, and what the hero climbs along
STANDING = {'village|town|neighbou?rhood|suburbs?': 'house', 'moon base|space station|space base|colony': 'rocket', 'farm|barn': 'hay', 'warehouse|factory|harbou?r|dockyard': 'crate', 'orchard|park|woods': 'tree', 'pirate|tavern|cellar': 'barrel', 'library': 'book', 'graveyard|cemetery': 'rock', 'market|bazaar|living room|classroom|office': 'table', 'castle|kingdom': 'castle'}
SPINES = {'beanstalk|vine|sunflower|cactus': 'green', '(?:tree ?trunk|tree|trunk|treehouse)': 'brown', 'tower|lighthouse|castle|skyscraper|building|chimney|staircase|stairs': 'grey', 'mountain|cliff|volcano|canyon|rock': 'purple', 'bookshel(?:f|ves)|shel(?:f|ves)|ladder': 'skin'}


ROADS = {'dirt|mud|muddy|gravel|clay': 'brown', 'sand|sandy|beach|dune|desert': 'gold', 'snow|snowy|ice|icy|frozen': 'white', 'rainbow': 'rainbow', 'candy|chocolate': 'pink', 'lava|volcano': 'red', 'neon|cyber': 'purple'}


def walk(plan, frame, form, floor, misses):
    """Settles the pieces of a game with a hero who goes about."""
    side, shape, hero, goal, things = plan['kind'] == 'trail', plan['shape'], plan['hero'], plan['goal'], plan['things']
    moves = hero['moves']
    jumps = side or 'jump' in moves
    if 'shoot' in moves and not side and not plan['waves'] and not any(t['role'] in ('foe', 'boss') for t in things):
        # Something to shoot at: what is in the way can be shot then
        for t in [t for t in things if t['role'] in ('hazard', 'block')][:2]:
            t.update(role='foe', beaten='shot', does='wander' if t['does'] in ('', 'still') else t['does'], points=2, shoots=0.0)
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
    plan['gates'] = next((t['count'] for t in things if t['role'] == 'post' and t['count'] > 2), 8)
    if shape == 'track':
        goal['kind'] = 'laps'
        goal['count'] = min(5, goal['count'] or 3) if plan.said_laps and goal['count'] else 3 if plan['levels'] == 1 else 2
        if m := re.findall(rf'\b(\d+|{"|".join(list(NUMBERS)[1:])}) laps?\b', plan.said):
            goal['count'] = min(9, max(1, int(m[-1]) if m[-1].isdigit() else NUMBERS[m[-1]]))
    if shape == 'pier':
        # What he fishes for is a thing to do, not one to pick up
        if not any(t.get('verb') == 'fish' for t in things):
            catch = next((t for t in things if t['role'] in ('pickup', 'chore', 'foe')), None) or dict(name='fish', look='fish', tint='orange', does='still', count=5, power='')
            things[:] = [t for t in things if t is not catch] + [dict(catch, role='chore', verb='fish', needs='', hits=1, points=3, counts=True, power='', does='still')]
        plan['theme'] = plan['theme'] if plan['theme'] in ('lake', 'sea') else 'sea'
    for t in [t for t in things if side and t['role'] == 'block' and (t['does'] in ('patrol', 'fly', 'wander') or re.search(r'moving|floating|drifting|swinging', t['name'].casefold()))]:
        # To ride on, not to jump over
        things.remove(t)
        plan['raft'] = dict(name=t['name'], look=t['look'])
        plan['floors'] = ['slide']
    for t in [t for t in things if t['role'] == 'stall' and t['count'] > 1]:
        # Three planets to dock at, two markets: each wants its share, so each is a stop of its own
        t.update(role='chore', verb='dock' if re.search(r'\bdock', plan.said) else 'trade', hits=1, counts=True, points=5, needs=t.get('needs') or 'cargo', count=min(5, t['count']), power='')
    for t in things:
        # What is used up or sold has to be found first
        if t['role'] in ('chore', 'stall') and (t.get('needs') or t['role'] == 'stall'):
            root = lambda text: re.sub(r'(?<=\w\w)s$', '', text.casefold().split()[-1])
            word = root(t['needs']) if t['needs'] else ''
            found = next((o for o in things if o['role'] == 'pickup' and not o['power'] and (not word or root(o['name']) == word)), None)
            if not found and word:
                figure, tint = gamelooks.look('', t['needs'], '', 'box')
                found = dict(role='pickup', name=t['needs'], look=figure, tint=tint, does='still', count=t['count'] if t['role'] == 'chore' else 6, points=1, power='', counts=True)
                things.append(found)
            t['needs'] = found['name'] if found else ''
            if t['role'] == 'chore' and found:
                found['count'] = max(found['count'], min(t['count'], 4 if side else 8))
    if any(t['role'] == 'stall' and not t['needs'] for t in things):
        things.append(dict(role='pickup', name='egg', look='egg', tint='white', does='still', count=6, points=1, power='', counts=True))
    for t in list(things):
        role = t['role']
        if role == 'chore' and t['verb'] == 'fish':
            t['hits'], t['count'] = 4, min(8, max(3, t['count']))
        if role in ('foe', 'boss', 'hazard'):
            if t['beaten'] in ('stomp', 'both') and not jumps:
                t['beaten'] = 'shot' if 'shoot' in moves else 'none'
            if not t['beaten']:
                t['beaten'] = ('both' if jumps else 'shot') if 'shoot' in moves else 'stomp' if jumps else 'none'
            if t['beaten'] == 'shot' and 'shoot' not in moves:
                t['beaten'] = 'stomp' if jumps else 'none'
        if role == 'foe':
            t['does'] = t['does'] or 'patrol'
            if side and t['does'] == 'lap':
                t['does'] = 'patrol'
            if not side and t['does'] in ('swoop', 'fall', 'hop'):
                t['does'] = 'chase' if t['does'] == 'swoop' else 'roam'
            if t['does'] == 'lap' and shape != 'track':
                t['does'] = 'roam'
            if shape == 'track' and t['does'] != 'lap':
                t['does'] = 'lap' if t['look'] in ('car', 'truck', 'tractor', 'boat', 'submarine', 'plane', 'rocket', 'spaceship') else 'still'
            if t['does'] == 'lap':
                t['speed'], t['beaten'], t['count'] = 118 * t['pace'], 'none', min(3, t['count'])
            if shape in ('maze', 'rooms') and t['does'] in ('circle', 'fly'):
                t['does'] = 'patrol'
            if shape in ('islands', 'slope') and t['does'] == 'roam':
                t['does'] = 'wander'
        if role == 'hazard':
            if not t['does'] or not side and t['does'] in ('fall', 'hop', 'swoop'):
                t['does'] = 'still' if side or t['does'] != 'fall' else 'roam'
            if side and t['does'] in ('chase', 'lap', 'sleep'):
                t['does'] = 'patrol'
            if shape in ('islands', 'slope', 'pier') and t['does'] == 'roam':
                t['does'] = 'wander'
        if role == 'boss':
            t['does'] = 'boss'
            t['health'] = t['health'] or (3 if t['beaten'] in ('stomp', 'none') else 6)
            if t['beaten'] == 'none':
                t['beaten'] = 'stomp' if jumps else 'shot'
            if t['beaten'] in ('stomp', 'both') and t['beaten'] != 'shot':
                t['health'] = min(5, t['health']) if t['beaten'] == 'stomp' else t['health']
            t['shoots'] = t['shoots'] or 2.8
            if form.get('mild'):
                t['health'], t['shoots'], t['pace'] = 3, 4.0, .7
            t['count'] = 1
        if role == 'block' and shape in ('track', 'slope'):
            t.update(role='hazard', does='still', beaten='none', shoots=0.0)
            role = 'hazard'
        if role == 'block' and not side:
            if shape == 'islands':
                t['count'] = min(4, t['count'])
                t['tint'] = 'brown' if t['look'] in ('tree', 'log', 'table', 'bush') else t['tint']
                continue
            if shape in ('open', 'wide'):
                plan['walls'] = dict(name=t['name'], look=t['look'], tint=t['tint'], count=max(3, min(10, t['count'])))
            things.remove(t)
            continue
        if role == 'hide' and side:
            t['count'] = 1
        most = dict(pal=1 if shape != 'slope' else 0, pickup=14 if side else 20, foe=(6 if side else 9) if shape not in ('islands', 'maze') else 5, hazard=(4 if side else 9) if shape not in ('islands', 'maze') else 3, friend=2, shop=1, post=3 if side else 2 if shape == 'islands' else 0, hide=4, zone=1 if side else 3 if shape in ('open', 'wide') else 0, block=6, boss=1, patch=1, chore=4 if side or shape in ('islands', 'maze') else 8, stall=1).get(role, 1)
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
    if shape == 'slope':
        things[:] = [t for t in things if t['role'] not in ('chore', 'stall')]
    picks = [t for t in things if t['role'] in ('pickup', 'chore') and t.get('counts')]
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
        plan['timer'] = max(plan['timer'] or 45, 20 * plan['waves']['waves'] if plan['waves'] else 0)
        if side:
            goal['kind'] = 'reach'
        elif not foes and not any(t['role'] == 'hazard' for t in things):
            goal['kind'] = 'collect' if picks else 'reach'
    if goal['kind'] == 'collect' and not side and table(form.get('goal')).get('name') and goal['look'] not in [t['look'] for t in picks] + ['flag', 'star']:
        goal['exit'] = True             # he named a place to go to as well
        goal['kind'] = 'reach'
    if shape in ('open', 'wide') and goal['kind'] == 'reach' and not picks and not foes and not any(t['role'] == 'hazard' for t in things):
        things.append(dict(role='pickup', name='star', look='star', tint='gold', does='still', count=6, points=1, power='', counts=True))
    if side and 'run' in moves:
        for t in things:
            if t['role'] in ('foe', 'hazard'):
                t['count'] = min(3, t['count'])
    if shape == 'track':
        for t in [t for t in things if t['role'] == 'hazard']:
            t['does'] = 'still'
    danger = side or shape == 'slope' or shape == 'islands' or plan['timer'] or plan['waves'] or any(t['role'] in ('foe', 'boss', 'hazard') and not (t['does'] == 'lap') and not (shape == 'track' and t['role'] == 'hazard') for t in things)
    if not danger:
        plan['lives'] = 0
    if side or shape == 'islands':
        plan['floors'] = [f for f in dict.fromkeys(plan['floors'] + [FLOORS[x] for x in (near(s, FLOORS) for s in words(floor.get('special'))) if x]) if (side or f in ('slide', 'bounce', 'crumble')) and f != 'shutter']
    if side and shape == 'across' and re.search(r'\b(?:rope|vine)s? ?swings?\b|\bswing(?:s|ing)? (?:on|from|across|over|by)\b|\bswinging (?:ropes?|vines?)\b', plan.said):
        plan['floors'] = list(dict.fromkeys([*plan['floors'], 'swing']))
    if side and re.search(r'\b(?:elevators?|lifts?(?! (?:the|a|an|him|her|it|you)\b))\b', plan.said):
        plan['floors'] = list(dict.fromkeys([*plan['floors'], 'lift']))
    if shape in ('maze', 'rooms') and 'sliding doors' in [near(s, FLOORS) for s in words(floor.get('special'))]:
        plan['floors'] = ['shutter']
    plan['icy'] = not side and shape != 'islands' and (shape == 'slope' or 'icy' in [near(s, FLOORS) for s in words(floor.get('special'))])
    theme = plan['theme']
    decor = {'meadow': ('tree', 'green'), 'farm': ('bush', 'green'), 'garden': ('bush', 'green'), 'forest': ('tree', 'green'), 'sunset': ('cactus', 'green'), 'desert': ('cactus', 'green'), 'night': ('tree', 'teal'), 'space': ('moon', 'purple'), 'snow': ('tree', 'teal'),
             'sea': ('rock', 'grey'), 'lake': ('rock', 'grey'), 'cave': ('gem', 'purple'), 'candy': ('candy', 'pink'), 'city': ('cone', 'orange'), 'neon': ('skyscraper', 'purple'), 'school': ('table', 'brown'), 'kitchen': ('cup', 'sky'), 'castle': ('crate', 'orange'), 'sky': ('cloud', 'white'), 'volcano': ('rock', 'red'), 'haunted': ('tree', 'purple')}[theme]
    for said, figure in STANDING.items():
        if re.search(rf'\b(?:{said})\b', plan.said) and figure not in [t['look'] for t in things]:
            decor = figure, gamelooks.LOOKS[figure][0]
            break
    if shape == 'up':
        for said, tint in SPINES.items():
            if m := re.search(rf'\b({said})\b', plan.said):
                plan['spine'] = dict(name=m[1], tint=tint)
                break
    if shape in ('open', 'wide') and not plan['walls']['count']:
        plan['walls'] = dict(look=decor[0], tint=decor[1], count=0 if goal['kind'] == 'cover' and False else 5 if 'drive' in moves else 7)
        if decor[0] in [t['look'] for t in things if t['role'] == 'pickup']:
            plan['walls'].update(look='rock', tint='grey')
    if plan['view'] != '2d' and decor[0] in ('tree', 'bush', 'rock'):
        decor = decor[0], gamelooks.LOOKS[decor[0]][0]              # the colour its ready-made model has
    if shape in ('open', 'wide') and plan['walls']['look'] == decor[0]:
        plan['walls']['tint'] = decor[1]
    if shape in ('slope', 'up'):
        goal['kind'] = 'reach' if goal['kind'] in ('collect', 'score') or shape == 'slope' else goal['kind']
        for t in picks:
            t['counts'] = t['role'] != 'pickup' or t['power'] == 'key'             # what he passed is gone: it gives points, and the goal stays open
    if shape == 'slope':
        rough = [t for t in things if t['role'] in ('hazard', 'foe')]
        for t in rough:                     # a run past two logs is no run
            t['count'] = max(t['count'], -(-8 // len(rough)))
        if not rough:
            things.append(dict(role='hazard', name=decor[0], look=decor[0], tint=decor[1], does='still', count=7, pace=1.0, shoots=0.0, beaten='none', power='', points=0))
    if shape in ('maze', 'rooms') and plan['ground']['look'] not in ('hedge', 'stone', 'wood'):
        plan['ground']['look'] = 'hedge' if theme in ('garden', 'forest', 'meadow', 'farm') else 'stone' if theme in ('castle', 'cave', 'haunted') else 'wall'
    if shape == 'up' and plan['ground']['look'] == 'ground':
        plan['ground']['look'] = {'castle': 'stone', 'haunted': 'stone', 'forest': 'leaf', 'garden': 'leaf', 'snow': 'ice', 'sky': 'cloud', 'space': 'moon'}.get(theme, 'plank')
    called = plan.floor_name.casefold()
    if side and called and not re.search(r'platform|ground|grass|floor|plank|wood|stone|brick|cloud|leaf|leaves|lily|moon|ice', called):
        # "floating books", "candy canes": he should see them under the feet
        if re.search(r'pancake|waffle|crepe', called):
            plan['ground']['look'] = 'pancake'
        elif figure := gamelooks.known(called):
            if re.search(rf"\b(?:moving|drifting|swaying|sliding|floating)\s+(?:\w+\s+)?{re.escape(gamelooks.stem(called.split()[-1]))}", plan.said) and shape != 'up' and not plan.get('raft'):
                plan['raft'] = dict(name=called, look=figure)          # they are what moves, and the hero rides on them
                plan['floors'] = list(dict.fromkeys([*plan['floors'], 'slide']))
            plan['ground'].update(figure=figure, look='plank' if plan['ground']['look'] == 'ground' and shape != 'up' else plan['ground']['look'])
    if side and shape != 'up' and plan['ground']['look'] in ('ground', 'plank') and not plan['ground'].get('figure') and re.search(r'\b(?:float|hover|sky|drift)\w*\s+(?:\w+\s+)?(?:islands?|platforms?|gardens?|land)\b', plan.said):
        plan['ground']['look'] = 'island'
    if shape == 'track':
        wind = re.search(r'\b(?:winding|windy|twist\w*|curv\w*|bend\w*|snak\w*|zig.?zag\w*|mountain|canyon|forest|desert|country|road)\b', plan.said)
        soil = next(((m[0], tint) for k, tint in ROADS.items() if (m := re.search(rf'\b(?:{k})\b', plan.said))), None)
        if plan['view'] == '2d' or wind or soil:
            plan['road'] = dict(name=(soil or ('road',))[0], tint=(soil or ('', 'grey'))[1])
            plan['walls'].update(look=decor[0], tint=decor[1])
            goal['count'] = goal['count'] if plan.said_laps else 2
            for t in things:
                if t['does'] == 'lap':
                    t['speed'] = 190 * t['pace']
    for t in things:
        if t['does'] == 'lap' and (t['look'], t['tint']) == (hero['look'], hero['tint']):
            t['tint'] = 'blue' if hero['tint'] != 'blue' else 'orange'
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
        if boss and goal['kind'] == 'survive':
            goal['kind'] = 'beat'
        if goal['kind'] == 'survive':
            plan['timer'] = plan['timer'] or 30
        need = min(40 if levels == 1 else max(8, 90 // levels), count or (sum(t['count'] for t in picks) if picks and sum(t['count'] for t in picks) > 6 else 12))
        out = dict(way=frame['way'], rows=frame.get('rows', 0), kinds=kinds, shooting=bool(shooting), free=frame['way'] == 'down' and hero['look'] in ('rocket', 'spaceship', 'ufo', 'plane', 'paperplane', 'submarine', 'fish', 'shark', 'bird', 'dragon', 'octopus'), need=need, speed=190.0, grows='eat' in hero['moves'])
        if goal['kind'] == 'collect':
            goal.update(look=picks[0]['look'], tint=picks[0]['tint'])
        elif goal['kind'] == 'beat':
            bad = next(k for k in kinds if k['role'] == 'bad')
            goal.update(look=bad['look'], tint=bad['tint'])
        said = re.search(r'\b(?:defend|protect|guard|sav)(?:s|ing|e|es)?\s+(?:(?:an?|the|his|her|its|my|their)\s+)?([a-z ]+?)(?=\s+(?:from|against|with|and|while|as|by)\b|[,.]|$)', order.casefold())
        if said and frame['way'] == 'down':
            figure, tint = gamelooks.look('', said[1], '', 'house')
            out['speed'] = 150.0
            out['guard'] = dict(name=' '.join(said[1].split()[-2:]), look=figure, tint=tint)
        if (m := re.search(r'\b(?:(\w+)\s+)?waves?\b', order.casefold())) and not frame.get('rows') and re.search(r'\bwaves? (?:of|counter|mode|number)|\b(?:surviv|fight|beat|last|each|every|next|after|boss)\w*[^,.]*\bwaves?\b', order.casefold()):
            out['waves'] = min(12, max(3, NUMBERS.get(m[1] or '') or (int(m[1]) if (m[1] or '').isdigit() else 0) or 5))
            out['need'] = max(out['need'], 2 * out['waves'])
        if boss:
            out['boss'] = short(boss, health=boss['health'] or 12)
            if re.search(r'\b(?:every|each)\b[^,.]*\bwaves?\b', order.casefold()):
                levels = plan['levels'] = max(2, levels)
            out['boss_each'] = levels > 1 and bool(re.search(r'\b(?:every|each)\b|\bwaves?\b', order.casefold()))
        if shooting:
            hero['moves'] = [*{*hero['moves'], 'shoot'}]
    elif part == 'paddle':
        good = [p for p in ('wide', 'heal', 'shield', 'fast', 'slow') if p in [t['power'] for t in gifts]]
        ball = next((t for t in things if re.search(r'ball|puck|egg|orb', t['name'].casefold())), None)
        brick = next((t for t in things if t is not ball and t['role'] in ('foe', 'pickup', 'hazard') and not t['power']), None)
        out = dict(style=frame['style'], pastel='pastel' in order.casefold(), floats=bool(re.search(r'\b(?:pool float|floatie|pool noodle|life ?buoy|inflatable)s?\b', order.casefold())), rows=4 if levels < 3 else 2, need=min(30, count or (5 if frame['style'] == 'rival' else 12)), powers=(good if len(good) > 2 else [*good, *(p for p in ('wide', 'heal', 'shield') if p not in good)][:3]) if gifts or frame['style'] == 'bricks' else [], speed=300.0)
        if ball:
            out.update(ball_look=ball['look'], ball_tint=ball['tint'], ball_name=ball['name'])
        said = re.search(r'\bbounc\w*\s+(?:an?|the)\s+([a-z ]+?)\s+(?:against|off|into|to|at|on|around|between|and)\b', order.casefold())
        if said and not ball and not said[1].endswith('ball'):
            figure, tint = gamelooks.look('', said[1], '', 'ball')
            out.update(ball_look=figure, ball_tint=tint, ball_name=said[1])
        falls = next((t for t in [*gifts, *picks] if t is not ball and t is not brick and not re.search(r'power', t['name'].casefold())), None)
        if falls and frame['style'] == 'bricks':
            out['gift'] = short(falls)
        if brick and frame['style'] == 'bricks' and brick['look'] not in ('crate', 'box'):
            out['brick_look'] = brick['look']
        goal.update(look=brick['look'] if brick else 'crate' if frame['style'] == 'bricks' else 'star', tint='orange')
        looks += ['gem', 'shield', 'snail', 'crate', *(v for k, v in out.items() if k in ('ball_look', 'brick_look'))]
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
        thorn = next((t for t in things if t['role'] == 'hazard'), None) if push and not ice else None
        pad = next((t for t in things if re.search(r'switch|button|plate|hole|target|spot|socket|slot|goal|pad\b', t['name'].casefold())), None)
        solid = [t for t in things if t is not first and t is not thorn and t is not pad and t['role'] in ('pickup', 'foe', 'patch', 'block', 'chore')]
        first = None if first is pad else first
        block = next((t for t in things if re.search(r'block|crate|box|ball|barrel|stone|cube|rock|nut|carrot', t['name'].casefold()) and t is not pad and t is not thorn), None) or (solid[0] if solid else first if push and first and pushed(first, order) else dict(name='ice block', look='icecube', tint='sky') if ice else dict(name='crate', look='crate', tint='orange'))
        maps, ways = gamemaps.maps(dice, levels, ice=ice, push=push, prizes=min(4, prize.get('count', 3)) if not push else min(3, first['count']) if first and first is not block else 0, door=not push or goal.get('named'))
        plan['ways'], plan['levels'] = ways, len(maps)
        if thorn:
            maps = [gamemaps.thorns(m, w, dice, 3 + i // 2) for i, (m, w) in enumerate(zip(maps, ways))]
        out = dict(maps=Raw(f'PackedStringArray({lit(maps)[1:-1]})'), answers=Raw(f'PackedStringArray({lit(ways)[1:-1]})'), ice=ice, prize=short(prize))
        if push and not ice and re.search(r'\bcolou?r|\bmatch', order.casefold()):
            pairs = [gamemaps.mates(m, w) for m, w in zip(maps, ways)]
            if all(pairs):
                out['pairs'] = Raw(f"PackedStringArray({lit([','.join(map(str, p)) for p in pairs])[1:-1]})")
        if push:
            if thorn:
                out['danger'] = short(thorn)
            spot = short(pad) if pad else goal if not goal.get('named') and goal['look'] not in ('flag',) and goal['look'] != block['look'] else dict(name='spot', look='', tint='gold')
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
        if part == 'gems' and (sort := next((v for k, v in SORTS.items() if re.search(rf'\b(?:{k})\b', order.casefold())), None)):
            spare = [tuple(s.split()) for s in sort.split(',')]
            pool = [p for p in pool if p[0] in [s[0] for s in spare]]
        used = {c for _, c in pool}
        pool += [s for s in spare if s[0] not in [p[0] for p in pool] and s[1] not in used][:size - len(pool)]
        pool += [s for s in spare + [('moon', 'purple'), ('fish', 'orange')] if s not in pool][:size - len(pool)]
        out = dict(looks=Raw(f'PackedStringArray({lit([p[0] for p in pool])[1:-1]})'), tints=Raw(f'PackedStringArray({lit([p[1] for p in pool])[1:-1]})'), need=min(dict(gems=90, echo=9, beat=60)[part], count or dict(gems=40, echo=6, beat=24)[part]))
        looks += [p[0] for p in pool]
        goal.update(look=pool[0][0], tint=pool[0][1])
    elif part == 'tiles':
        style = frame['style']
        lamp = first or (things[0] if things else None)
        out = dict(style=style, size=4 if style == 'lights' else 3, look=lamp['look'] if lamp else hero['look'] if style == 'slide' and hero['look'] != 'person' else '')
        if style == 'join':
            out['goal_tile'] = next((n for n in (32, 64, 128, 256) if n >= (count or 128)), 256)
        looks += ['lantern']
    elif part == 'beams':
        maps, plan['ways'] = gamemaps.beams(dice, levels)
        lamp = next((t for t in things if t['look'] in ('sunflower', 'lantern', 'star', 'moon', 'gem', 'fire')), dict(name='lighthouse', look='lantern', tint='gold') if re.search(r'\blight ?house|lantern|lamp|laser\b', order.casefold()) else dict(name='sun', look='sunflower', tint='gold'))
        if goal['look'] == 'flag':
            goal.update(name='nest', look='nest', tint='brown')
        answers = [';'.join(f'{spot},{turn}' for spot, turn in way.items()) for way in plan['ways']]
        out = dict(maps=Raw(f'PackedStringArray({lit(maps)[1:-1]})'), answers=Raw(f'PackedStringArray({lit(answers)[1:-1]})'), source=short(lamp), target=short(goal))
    elif part == 'kick':
        play = [t for t in things if t['role'] not in ('friend', 'pal', 'shop', 'post')]
        last = next((t for t in play if re.search(r'goalie|keeper|goal ?tender', t['name'].casefold())), None)
        ball = next((t for t in play if t is not last and re.search(r'\b(?:ball|puck)s?\b|ball$', t['name'].casefold())), None)
        side = next((t for t in play if t in foes and t is not last and t is not ball), None)
        iced = bool(re.search(r'\bhockey\b|\bice\b|\bpuck\b', order.casefold()))
        # Against whom he plays when only the goalie was named: more of the same
        side_ = short(side) if side else dict(name='defender', look=last['look'], tint=last['tint']) if last else dict(name='defender', look='person', tint='red' if hero['tint'] != 'red' else 'blue')
        aim = re.search(rf'\b(\d+|{"|".join(NUMBERS)}) goals?\b|\bfirst to (\d+|{"|".join(NUMBERS)})\b', order.casefold())
        said = (aim[1] or aim[2]) if aim else ''
        out = dict(need=min(9, max(1, NUMBERS.get(said) or int(said))) if said else 3, foes=min(4, side['count']) if side else 2, foe=side_, keeper=short(last) if last else dict(name='goalie', look=side_['look'], tint='gold' if side_['tint'] != 'gold' else 'purple'),
                   ball_look=ball['look'] if ball and ball['look'] != 'star' else 'puck' if iced else 'ball', ball_tint=ball['tint'] if ball else 'black' if iced else 'white', ice=iced)
        if plan['timer']:
            plan['timer'] = max(plan['timer'], 20 * out['need'])
        goal.update(look=out['ball_look'], tint=out['ball_tint'])
    elif part == 'pinball':
        lamp = next((t for t in things if re.search('bumper|lamp|light', t['name'].casefold())), None) or first or dict(name='bumper', look='star', tint='pink')
        out = dict(need=min(1000, max(100, count or 200)) // 10 * 10, bumper=short(lamp))
        goal.update(look='star', tint='gold')
    elif part == 'sort':
        goods = [short(t) for t in things if t['role'] in ('pickup', 'block', 'foe', 'patch', 'hazard') and not re.search(r'belt|card|shelf|shelves|bin\b|bins\b|box|slot|basket|plate|customer|timer', t['name'].casefold())][:5]
        bins = next((t for t in things if re.search(r'shelf|shelves|bin\b|bins\b|box|slot|basket|drawer|cart|bag', t['name'].casefold())), None) or (goal if goal.get('named') else dict(name='box', look='box', tint='brown'))
        if len(goods) < 3 and frame['style'] == 'bins':
            one = goods[0] if goods else dict(name='book', look='book', tint='blue')
            goods = [dict(name=f'{tint} {one["name"]}', look=one['look'], tint=tint) for tint in ('red', 'sky', 'green', 'gold')]
        elif len(goods) < 3:
            goods += [g for g in (dict(name='tomato', look='tomato', tint='red'), dict(name='cheese', look='pizza', tint='gold'), dict(name='bread', look='bread', tint='orange'), dict(name='leaf', look='leaf', tint='green')) if g['look'] not in [x['look'] for x in goods]][:4 - len(goods)]
        used = set()
        for g in goods if frame['style'] == 'bins' else []:        # a box is known by its colour
            if g['tint'] in used:
                g['tint'] = next(c for c in ('red', 'sky', 'green', 'gold', 'purple', 'orange', 'pink') if c not in used)
            used.add(g['tint'])
        out = dict(style=frame['style'], goods=goods, bin=short(bins), need=min(30, count if count > 3 else 12))
        goal.update(look=goods[0]['look'], tint=goods[0]['tint'])
        looks += [g['look'] for g in goods]
    elif part == 'pipes':
        maps, plan['ways'] = gamemaps.pipes(dice, levels)
        answers = [';'.join(f'{spot},{mask:x}' for spot, mask in way.items()) for way in plan['ways']]
        if goal['look'] in ('flag', 'star'):
            goal.update(name='garden', look='flower', tint='pink')
        out = dict(maps=Raw(f'PackedStringArray({lit(maps)[1:-1]})'), answers=Raw(f'PackedStringArray({lit(answers)[1:-1]})'), source=dict(name='tap', look='can', tint='sky'), target=short(goal))
    elif part == 'links':
        maps, answers = gamemaps.links(dice, levels)
        pool = list(dict.fromkeys(t['look'] for t in things if t['role'] in ('pickup', 'patch', 'obstacle')))
        out = dict(maps=Raw(f'PackedStringArray({lit(maps)[1:-1]})'), answers=Raw(f'PackedStringArray({lit(answers)[1:-1]})'), looks=Raw(f'PackedStringArray({lit(pool)[1:-1]})'))
        looks += pool
        goal.update(look='star', tint='gold')
    elif part == 'clicker':
        said = re.search(r'\b(?:tap|click|poke|squeeze|pet|press|hit|tickle|milk|pop|feed)(?:s|ing)? +(?:on +)?(?:an?|the|my|some) +([a-z\' -]+?)(?= +(?:to|that|and|for|until|in|which|with|while|so)\b|[,.]|$)', order.casefold())
        said = re.search(r"\b(?:an?|the|my)\s+([a-z' -]+?)\s+(?:makes?|gives?|drops?|bakes?|earns?|lays?|produces?|spits? out)\s+(?:an?\s+)?[a-z ]+?\s+(?:per|with (?:each|every)|on (?:each|every)|for (?:each|every)|every|each)\s+(?:tap|click|time)", order.casefold()) or said
        if said and gamelooks.known(said[1].split()[-1]) not in (None, first and first['look']):
            # He says himself what is clicked
            called = said[1].split()[-1]
            figure, tint = gamelooks.look('', called, '', 'star')
            if hero['look'] == figure:
                tint = hero['tint']
            if first:
                things.remove(first)
            first = dict(name=' '.join(said[1].split()[-2:]), look=figure, tint=tint, role='pickup', power='', count=1)
        thing = first or dict(name=goal['name'] if goal['look'] != 'flag' else hero['name'], look=goal['look'] if goal['look'] != 'flag' else hero['look'], tint=goal['tint'] if goal['look'] != 'flag' else hero['tint'])
        shop = []
        for i, u in enumerate(rows(form.get('upgrades'))[:5]):
            figure, tint = gamelooks.look(u.get('look'), u.get('name'), u.get('color'), 'star')
            gives = near(u.get('gives'), ['click', 'auto'], 'auto')
            shop.append(dict(name=name(u.get('name'), figure, 18), look=figure, tint=tint, price=number(u.get('price'), 5, 400, 12 * 3 ** i), gives=gives, amount=number(u.get('amount'), 1, 60, 1 + 2 * i)))
        for t in things:
            if len(shop) < 5 and t is not thing and t['role'] in ('friend', 'foe', 'shop', 'pickup') and t['name'] not in [s['name'] for s in shop]:
                shop.append(dict(name=t['name'][:18], look=t['look'], tint=t['tint'], price=12 * 3 ** len(shop), gives='auto', amount=1 + 2 * len(shop)))
        if not shop:
            shop = [dict(name='helper', look='elf', tint='green', price=12, gives='auto', amount=1), dict(name='better click', look='net', tint='white', price=25, gives='click', amount=1)]
        shop.sort(key=lambda s: s['price'])
        if shop[0]['price'] > 60:
            shop[0]['price'] = 20
        need = min(20000, max(100, count or 600))
        need = min(need, 400 + 120 * sum(s['amount'] for s in shop if s['gives'] == 'auto') + 200 * len(shop))
        need = max(need, min(2400, round(1.6 * sum(s['price'] for s in shop))))
        if count and need < count and re.search(rf'\b{count}\b', order.replace(',', '')):
            misses.append(f'{count} to reach: the goal is {need}')
        # The names of the example belong to the example
        money = name(form.get('money'), '', 18) if 'cookie' in order.casefold() or 'cookie' not in str(form.get('money')) else ''
        meter = name(form.get('meter'), '', 18).capitalize()
        meter = '' if meter == 'Happiness' and 'happ' not in order.casefold() else meter
        out = dict(thing=short(thing), money=money or many(thing['name']), shop=shop, need=need, meter=meter)
        place = r'(town|village|city|colony|kingdom|forest|garden|island|zoo|neighbou?rhood|settlement)'
        said = re.search(rf'\bgrowing (?:\w+ )?{place}|\b{place} (?:that |which )?(?:slowly |also )?(?:grows|gets bigger|expands)|\b(?:grow|build|expand)(?:s|ing)? (?:up )?(?:an?|the|my|your|his|her|their) (?:\w+ )?{place}', order.casefold())
        called = name(table(form.get('town')).get('name')) or said and next(x for x in said.groups() if x)
        if called and 'town' not in (form.get('without') or ()):
            figure, tint = gamelooks.look(table(form.get('town')).get('look'), {'forest': 'tree', 'garden': 'flower'}.get(called, 'house') if said else called, '', 'house')
            out['town'] = dict(name=called, look=figure, tint=tint)
        if form.get('prestige') or table(form.get('extras')).get('prestige'):
            out['prestige'] = True
        guest = table(form.get('visitor'))
        if name(guest.get('name')):
            figure, tint = gamelooks.look(guest.get('look'), guest.get('name'), guest.get('color'), 'person')
            out['visitor'] = dict(name=name(guest['name']), look=figure, tint=tint)
        low = order.casefold()
        if m := re.search(r'\b(?:an?|the|with|and)\s+((?:bonus |lucky |rare |special |surprise )?(?:golden|gold|rainbow|shiny|lucky|rare|bonus|special|giant|surprise)\s+[a-z]+)(?=[^,.]*\b(?:bonus|events?|every|appears?|pops? up|now and then|sometimes|random\w*|flies by|shows? up|once)\b)|\b(?:an?|the|with|and)\s+((?:daily |hourly |random |surprise |lucky )?bonus (?:chest|gift|box|star|coin|egg|crate|present))\b', low):
            said = re.search(r'every (\w+ )?(second|minute)s?', low[m.start():])
            every = (NUMBERS.get((said[1] or '').strip()) or number((said[1] or '').strip(), 1, 300, 1)) * (60 if said[2] == 'minute' else 1) if said else 25
            called = re.sub(r'^(?:(?:bonus|special|surprise|daily|hourly|random) )+', '', m[1] or m[2])
            figure, tint = gamelooks.look('', called, 'gold' if 'gold' in called else '', 'star')
            out['bonus'] = dict(name=called, look=figure, tint=tint, seconds=float(max(8, every)))
            if len(shop) > 1:
                shop[:] = [s for s in shop if s['name'].casefold() != called] or shop
        if m := re.search(r'\bhatch(?:es|ing)?\s+(?:into\s+)?(?:(?:a|an|the|new|baby|little|cute|different|more|some)\s+)*([a-z]+)', low):
            pet = gamelooks.known(gamelooks.stem(m[1])) if not re.match(r'eggs?|pets?|animals?|creatures?|monsters?|friends?|babies', m[1]) else None
            out['pets'] = [pet] * 5 if pet else ['chick', 'dragon', 'cat', 'bunny', 'frog']
            out['pet_tints'] = ['green', 'red', 'sky', 'pink', 'gold'] if pet else [gamelooks.LOOKS[p][0] for p in out['pets']]
        if m := re.search(r'\b(?:new|other|more|different|next)\s+(?:\w+\s+)?(biomes?|worlds?|areas?|lands?|planets?|places?|zones?|scenes?|locations?|regions?|islands?|backgrounds?)\b', low):
            out['places'] = [t for t in ('forest', 'desert', 'snow', 'sea', 'volcano') if t != plan['theme']][:4]
            plan['place_word'] = m[1]
        if re.search(r'\b(?:hoard|heap|pile|treasure|stash|fortune|riches)', order.casefold()) and not out.get('town'):
            called = next((t for t in things if re.search(r'treasure|coin|gold|gem|jewel', t['name'].casefold())), None)
            out['pile'] = dict(name=called['name'], look=called['look'] if called['look'] != 'chest' else 'coin', tint=called['tint'] if called['look'] != 'chest' else 'gold') if called else dict(name='treasure', look='coin', tint='gold')
        looks += [s['look'] for s in shop] + out.get('pets', [])
        for said in re.findall(r'\bunlock\w*(?: +(?:an?|the|new|my|some))* +([a-z\' -]+?)(?= +(?:to|that|and|with|when|as)\b|[,.]|$)', order.casefold())[:1]:
            # What gets unlocked is the dearest thing in the shop
            root = gamelooks.stem(said.split()[-1])
            match = next((s for s in shop if root == gamelooks.stem(s['name'].casefold().split()[-1])), None)
            if match:
                match['locked'] = True
            elif len(shop) < 5 and not re.search(r'upgrade|level|achievement|badge|area|item|thing', said):
                figure, tint = gamelooks.look('', said, '', 'star')
                shop.append(dict(name=' '.join(said.split()[-2:])[:18], look=figure, tint=tint, price=max(90, 2 * max(s['price'] for s in shop)), gives='auto', amount=5, locked=True))
                out['need'] = max(out['need'], round(1.8 * sum(s['price'] for s in shop)))
        if goal.get('look') not in ('flag', 'star', None) and table(form.get('goal')).get('name') and not plan['options'].get('ending'):
            size = 'giant ' if 'giant' in order.casefold() else ''
            word = name(form['goal']['name'], '', 26)
            plan['options']['ending'] = dict(text=f'You reached the {"" if word.casefold().startswith(size.strip() or "-") else size}{word}!', look=goal['look'], tint=goal['tint'])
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
        out = dict(crop=short(crop), need=min(40, count or 18), grow_in=5.0, pest=short(foes[0]) if foes else {})
        if market := next((t for t in things if t['role'] in ('stall', 'shop')), None):
            out['stall'] = short(market)
        goal.update(look=crop['look'], tint=crop['tint'])
        looks += ['plant', 'sunflower']
    if part in ('pipes', 'links', 'beams', 'tiles') and first and not (part == 'links' and len(picks) > 1) and re.search(r'reward|prize|bonus|earn|collect', order.casefold()):
        plan['options']['reward'] = short(first)
        looks.append(first['look'])
    if plan['timer'] and part not in ('shower',):
        plan['timer'] = max(plan['timer'], 45)
    if goal['kind'] == 'survive' and part != 'shower':
        goal['kind'] = 'score'
    plan['looks'] = [*looks, *(v['look'] for v in out.values() if isinstance(v, dict) and v.get('look')), *(k['look'] for v in out.values() if isinstance(v, list) for k in v if isinstance(k, dict) and k.get('look'))]
    plan['board'] = {k: Raw(f'Array[Dictionary]({lit(v)})') if k in ('kinds', 'shop', 'questions', 'goods') else Raw(f'PackedStringArray({lit(v)[1:-1]})') if k in ('lanes', 'powers', 'pets', 'pet_tints', 'places') else v for k, v in out.items()}
    plan.parts = out


def pushed(thing, order):
    """Does he say that this is what gets pushed?"""
    return bool(re.search(rf'\b(?:push|slid|shov|mov|drag|roll)\w* +(?:\w+ +){{0,2}}{re.escape(thing["name"].casefold().split()[-1][:4])}', order.casefold()))


def seen_from(kind, order):
    """He named the view himself: then the kind has that view."""
    text = order.casefold()
    part, frame, *_ = KINDS[kind]
    if kind == 'push puzzle' and re.search(r'\bmaze\b', text) and not re.search(r'\bpush|sokoban|\bcrates?\b|\bboxes\b', text):
        return 'top-down maze'
    if kind == 'sliding tiles' and re.search(r'\brotat\w*|\bturn\w* (?:the |some )?(?:pieces|tiles|pipes)', text):
        return 'pipes'
    if part in ('field', 'trail', 'shower', 'paddle') and re.search(r'\b(?:soccer|football|hockey|goalies?|goalkeepers?)\b', text) and not re.search(r'\b(?:3.?d|american|gridiron|touchdowns?|runner|maze)\b', text):
        return 'soccer'
    if re.search(r'\b(?:3.?d|three.dimensional)\b', text) and frame.get('view', '2d') == '2d':
        return {'fishing': '3D fishing', 'platformer': '3D platformer', 'climbing platformer': '3D platformer', 'auto runner': '3D downhill', 'downhill': '3D downhill', 'racing': '3D racing', 'top-down maze': '3D maze', 'dungeon': '3D maze'}.get(kind) or guess(order)
    if kind == '3D platformer' and re.search(r'\bslid\w+ down|\bski\w*\b|\bsled|\bsnowboard|down\b.*\b(?:hill|slope|mountain)', text):
        return '3D downhill'
    if re.search(r'\bfirst.person\b', text) and frame.get('view') != 'first':
        return 'first-person maze'
    if kind == 'top-down' and re.search(r'\b(?:dungeon|rooms|mansion|tomb|museum|palace|bank)\b', text):
        return 'dungeon'
    if re.search(r'\btop.?down\b', text) and part in ('trail', 'shower'):
        return 'top-down'
    if part in ('field', 'trail') and frame.get('shape') not in ('track', 'slope') and re.search(r'\brac(?:e|ing|er) (?:game|track|circuit)\b|\blap (?:counter|timer|times?)\b|\blaps\b', text) and not re.search(r'\bplatformer|\bmaze\b|\bdungeon\b|down(?:hill| a (?:hill|mountain))', text):
        return '3D racing' if frame.get('view', '2d') != '2d' or re.search(r'\b3.?d\b', text) else 'racing'
    if kind == 'platformer' and re.search(r'\b(?:climb(?:s|ing)?|up) (?:up )?(?:(?:an?|the|his|her|its|some|giant|tall|big|huge) )*(?:\w+ )?(?:trees?|towers?|beanstalk|mountain|cliffs?|skyscraper|building|ladders?|shel(?:f|ves)|vines?|walls?|chimney|castle|lighthouse|volcano)\b', text) and not re.search(r'\bside.?scroll', text):
        return 'climbing platformer'
    if re.search(r'\bplatformer\b', text) and part != 'trail' and frame.get('view', '2d') == '2d':
        return 'platformer'
    return kind


def guess(order):
    """The kind without any help, from his words."""
    text = order.casefold()
    for pattern, kind in ((r'first.person', 'first-person maze'), (r'\b3.?d\b.*maze|maze.*\b3.?d\b', '3D maze'), (r'\b3.?d\b.*(?:platform|jump|hop|climb)', '3D platformer'), (r'\b3.?d\b.*rac', '3D racing'), (r'\b3.?d\b.*fishing|fishing.*\b3.?d\b', '3D fishing'), (r'\b3.?d\b', '3D world'),
                          (r'clicker|idle game', 'clicker'), (r'memory|pairs', 'memory cards'), (r'match.?(?:three|3)', 'match three'), (r'brick', 'brick breaker'), (r'soccer|football|hockey|goalkeeper|goalie', 'soccer'), (r'pong', 'pong'), (r'pinball', 'pinball'), (r'snake', 'snake'), (r'sokoban|push', 'push puzzle'),
                          (r'slid\w+ .*ice|ice .*slid', 'ice slide puzzle'), (r'mirror|beam', 'light beam puzzle'), (r'\bpipes?\b', 'pipes'), (r'recipe|right order', 'recipe order'), (r'\bsort(?:s|ing)?\b', 'sorting'), (r'puzzle', 'push puzzle'), (r'tower defen', 'tower defence'), (r'rac(?:e|ing)', 'racing'), (r'maze|dungeon', 'top-down maze'),
                          (r'top.?down', 'top-down'), (r'quiz|trivia', 'quiz'), (r'fishing', 'fishing'), (r'farm', 'farming'), (r'runner', 'auto runner'), (r'platform|jump', 'platformer'), (r'flap', 'flappy'), (r'cross\w* .*road|road', 'road crossing'),
                          (r'shoot|space|asteroid|dodg|catch|fall', 'falling things')):
        if re.search(pattern, text):
            return kind
    return 'platformer'


SAYS = dict(flee='run about and away from the hero', roam='wander about at random, turn when they like and bounce off the walls', roll='roll back and forth', still='stand in the way', patrol='walk back and forth', hop='hop back and forth', fly='fly up and down along the way', swoop='swoop down at the hero', chase='chase the hero when near', wander='roam around', sleep='sleep and wake by turns, and chase the hero when awake and near',
            fall='fall from above again and again', circle='go round in circles', lap='race against the hero round the track', boss='')
GIVES = {v: k for k, v in POWERS.items()}
# What lies on a board when he only names the sort of it
SORTS = {'fruits?|fruity': 'apple red,orange orange,grape purple,banana yellow,strawberry pink', 'cand(?:y|ies)|sweets?|desserts?|bakery|cakes?|pastr(?:y|ies)': 'candy pink,cookie skin,cake white,croissant orange,honey gold', 'vegetables?|veggies|garden': 'carrot orange,tomato red,pumpkin gold,mushroom pink,leaf green',
         'sea|ocean|underwater|shells?|reef': 'fish orange,crab red,shell pink,pearl white,octopus purple', 'flowers?|blossoms?': 'flower pink,sunflower gold,leaf green,plant teal,butterfly purple', 'space|planets?|galaxy': 'planet orange,star gold,rocket white,moon purple,ufo teal',
         'animals?|pets?|zoo': 'cat orange,frog green,pig pink,penguin black,chick yellow', 'gems?|jewels?|crystals?|diamonds?': 'gem sky,pearl white,star gold,heart red,leaf green'}


def keys(plan):
    part, moves = plan['kind'], plan['hero']['moves']
    if part in WALKS:
        return 'keys: arrows or WASD ' + ('drive' if 'drive' in moves else 'move') + (', Space jumps' if part == 'trail' or 'jump' in moves else '') + (', Down drops to the ledge below' if plan['shape'] == 'up' else '') + (', twice for a double jump' if 'double' in moves else '') + (', hold Space to glide' if 'glide' in moves else '') + (', Shift dashes (a short quick burst)' if 'dash' in moves else '') + (', E does things' if any(t['role'] in ('chore', 'stall', 'friend', 'shop') for t in plan['things']) else '') + \
            (f', {"F" if part == "trail" or "jump" in moves else "Space, F or a click"} shoots' if 'shoot' in moves else '')
    return 'keys: ' + dict(shower='arrow keys move' + (', Space shoots' if plan.parts.get('shooting') else ''), paddle='left and right arrow keys or the mouse move the paddle, Space throws the ball', snake='arrow keys turn', cross='arrow keys hop', flap='Space or a click flaps', crates='arrow keys, Z, R', cards='click a card, or arrows and Space',
                           gems='click two neighbours', tiles='click or arrow keys', beams='click a mirror to turn it', pipes='click a pipe to rotate it (or arrows and Space); R is the reset key', clicker='click or tap, or Space; number keys buy' + (', 0 for prestige' if plan.parts.get('prestige') else ''), moles='click or tap them, or keys 1 to 9', stack='Space or a click drops', quiz='click the answer or press its number', echo='click, or keys 1 to 4',
                           drop='arrow keys move and turn, Space drops', tower='click a ring to build, click a tower to improve it', four='click', fishing='Space or a click', kick='arrow keys run, Space (or a click) shoots, with Up or Down into a corner', farm='arrow keys walk, Space plants, waters and harvests, B buys', pinball='left and right arrows for the two flippers, Space launches the ball', sort='number keys or a click' if plan.parts.get('style') == 'bins' else 'Space or a click takes one', beat='the four arrow keys').get(part, 'arrow keys') + '; P or Escape pauses; R starts again'


def onscreen(plan):
    """The same for the games on one screen."""
    p, part, hero, out = plan.parts, plan['kind'], plan['hero']['name'], []
    called = lambda key: many(p[key]['name'])
    if part == 'shower':
        for k in p['kinds']:
            out.append(dict(good=f'{many(k["name"])} come and are caught for points', bad=f'{many(k["name"])} come and have to be dodged, a hit costs a heart' + ('; shooting them down gives points' if k.get('beaten') == 'shot' else ''), power=f'{many(k["name"])} are power-ups that give {GIVES.get(k.get("power"), "")}')[k['role']])
        if p.get('waves'):
            out.append(f'they come in {p["waves"]} waves in each level, each wave faster than the last; the number of the wave is counted at the top')
        if p['rows']:
            out.append('they march in rows, come lower and shoot back')
        if p.get('guard'):
            out.append(f'a {p["guard"]["name"]} stands at the bottom and has to be defended: what falls on it costs a heart')
        if p['shooting']:
            out.append(f'the {hero} shoots with Space')
        if p['grows']:
            out.append(f'the {hero} grows with each catch')
        if p.get('boss'):
            out.append((f'after every {p["waves"]} waves ' if p.get('boss_each') and p.get('waves') else 'after every wave (level) ' if p.get('boss_each') else '') + f'a boss at the end: {p["boss"]["name"]}, {p["boss"]["health"]} hits, shoots, gets angry at half health')
    elif part == 'paddle':
        out.append(dict(bricks=f'a wall of bricks in rows of {"soft pastel" if p.get("pastel") else "rainbow"} colours; the bouncing ball breaks them with a sound and sparks', rival='the computer plays the paddle at the top', juggle='each time the ball is kept up gives a point')[p['style']])
        if p.get('ball_glows'):
            out.append('the bouncing ball glows: a halo of light goes with it')
        if p.get('ball_name'):
            out.append(f'the bouncing ball is a {p["ball_tint"]} {p["ball_name"]}')
        if p['style'] == 'bricks':
            out.append('some bricks drop ' + (f'falling {many(p["gift"]["name"])} to catch, they are power-ups: ' if p.get('gift') else 'power-ups: ') + ', '.join(GIVES[x] for x in p['powers']))
    elif part == 'snake':
        out.append(f'it eats {called("food")} and grows with each, and moves faster every {p["faster"]}; walls and its own tail hurt' + ('; rocks are in the way' if p['rocks'] else ''))
    elif part == 'cross':
        out.append(f'{called("car")} drive along the lanes of a busy road; being hit costs a heart')
        if 'river' in p['lanes']:
            out.append('behind it a river with floating logs to ride on; falling into the water costs a heart')
        out.append(f'at the far side {some(p["need"], plan["goal"]["name"])} to reach, one after another')
        if p['prize']:
            out.append(f'{called("prize")} on the way to collect for points')
    elif part == 'flap':
        out.append('pipes with gaps to fly through, each gap is a point' + (f'; {called("prize")} in the gaps to collect' if p['prize'] else ''))
    elif part == 'crates':
        stars = '*' in json.dumps(plan['board']['maps'])
        if p.get('pairs'):
            out.append(f'the {hero} pushes (slides) {called("block")} of different colours into the {called("mark")}; each one only fits the one of its own colour')
        elif 'block' in p:
            out.append(f'the {hero} pushes {called("block")} onto the {called("mark")}' + (' to match them all' if len(p) else '') + ('; what is pushed slides over the ice until something stops it' if p['ice'] else ''))
        elif p['ice']:
            out.append(f'the {hero} slides over the ice until something stops it')
        if stars:
            out.append(f'{called("prize")} to collect on the way')
        if '>' in json.dumps(plan['board']['maps']):
            out.append(f'a locked way out, the {plan["goal"]["name"]}: it unlocks when everything is in its place, and going there ends the level')
        if p.get('danger'):
            out.append(f'{called("danger")} on the board to avoid: a step onto them hurts and throws the hero back')
        out.append('a move counter; an undo button (also Z); a reset button (also R)')
    elif part == 'cards':
        out.append(f'{2 * p["pairs"]} cards with pictures, in a grid, two are turned over at a time, pairs stay open with a happy sound; the turns are counted')
    elif part == 'gems':
        out.append(f'a board of 9 by 7 pieces; the pieces are {", ".join(dict.fromkeys(json.loads("[" + str(plan["board"]["looks"])[18:-1] + "]")))}; three or more alike in a row burst, the rest falls down, chains (combos) count double, three times and so on; a shuffle button that mixes the board; four alike set off a bomb that clears the whole row; {25} moves')
    elif part == 'tiles':
        out += dict(slide=['a square of 3 by 3 tiles in eight different colours, with the numbers 1 to 8 and one gap', 'a shuffle button (also the key S)'], lights=['16 lamps, pressing one switches it and its neighbours', 'a shuffle button (also the key S)'], join=[f'number tiles that slide together and join: 2, 4, 8 ... up to {p.get("goal_tile")}'])[p['style']]
        out.append('the moves are counted; a message and a chime when it is solved')
    elif part == 'beams':
        out.append(f'light comes from the {p["source"]["name"]}; mirrors on the board are turned until the beam reaches the {p["target"]["name"]}; the turns are counted')
    elif part == 'pinball':
        out.append('a pinball table: a launcher shoots the ball up, two flippers hit it, five bumpers light up with a sound when they are hit and give 10 points each; a ball lost between the flippers costs a heart, except in the first seconds (ball save)')
    elif part == 'sort':
        names = ', '.join(g['name'] for g in p['goods'])
        out.append(f'a conveyor belt brings {names}, one after another; ' + (f'the {hero} sorts each into the matching {p["bin"]["name"]} of its own colour (keys 1 to {len(p["goods"])} or a click); a wrong one or a missed one costs a heart' if p['style'] == 'bins' else f'the {hero} takes them in the right order that a recipe card shows and stacks them on a plate; a wrong one costs a heart; when the card is done a new order comes'))
    elif part == 'pipes':
        out.append(f'pieces of pipe on a board; a click rotates one; when they fit together, water runs through them from the tap to the {plan["goal"]["name"]}; the turns are counted')
    elif part == 'links':
        out.append('pairs of coloured dots; a line is drawn between the two of each colour; lines (wires) cannot cross; a grid board; the moves are counted; an undo button (also Z) and a reset button (also R)')
    elif part == 'clicker':
        thing = p['thing']['name']
        out.append(f'clicking or tapping the {thing} earns {p["money"]} with the sound of a coin; a big counter at the top shows how many {p["money"]} there are, how many each click gives and how many come per second')
        out += [f'to buy: {s["name"]} for {s["price"]} {p["money"]}, +{s["amount"]} {"a click" if s["gives"] == "click" else "a second"}, and each one bought is seen on the screen' for s in p['shop']]
        if len(p['shop']) > 2:
            out.append('the dearer things are locked at first and unlock when enough was earned')
        out.append('the shop is at the right side of the screen; five sparkling milestone badges (stars) light up one after another on the way to the goal')
        out.append(f'the {thing} glows and gets bigger and bigger as you earn')
        if plan['hero']['look'] != p['thing']['look']:
            out.append(f'the {hero} stands beside it and grows bigger too')
        if p.get('pile'):
            out.append(f'a heap of {p["pile"]["name"]} lies beside it and gets higher and higher as more is earned (hoarded)')
        if p.get('bonus'):
            out.append(f'a {p["bonus"]["name"]} floats by for the first time after {min(12, p["bonus"]["seconds"]):g} seconds and then every {p["bonus"]["seconds"]:g} seconds; who clicks it gets a big bonus')
        if p.get('pets'):
            out.append(f'{", ".join(dict.fromkeys(p["pets"]))}: one little pet after another hatches with each badge and stays on the screen')
        if p.get('places'):
            out.append(f'new {plan["place_word"]} are unlocked one after another with each badge, and the whole background changes: {", ".join(p["places"])}')
        if p.get('visitor'):
            out.append(f'a {p["visitor"]["name"]} comes by every few seconds, buys and pays {p["money"]}')
        if p.get('town'):
            out.append(f'a {p["town"]["name"]} that grows: one {p["town"]["look"]} at the start, then more and more, and each of them buys and pays {p["money"]} every five seconds')
        if p.get('prestige'):
            out.append('a prestige button: it starts the shop afresh and from then on everything counts double')
        out.append((f'a bar for {p["meter"]}' if p['meter'] else 'a bar') + f' fills up on the way to {p["need"]}')
    elif part == 'moles':
        out.append(f'{called("good")} look out of nine holes and are hit for points; {called("bad")} do too, and hitting one costs a heart')
    elif part == 'stack':
        out.append('a slab swings from side to side; dropped on the tower, what hangs over falls off')
    elif part == 'quiz':
        out.append(f'{len(p["questions"])} questions with up to four answers, the first: {p["questions"][0]["ask"]}' if p['questions'] else 'sums with plus, minus and times and four answers to choose from')
    elif part == 'echo':
        out.append('four coloured fields light up with a tone; the player repeats them, each time one more')
    elif part == 'drop':
        out.append('shapes of four blocks fall into a well and can be turned; full rows disappear; the next shape is shown')
    elif part == 'tower':
        out.append(f'{p["turns"]} waves of {some(p["many"], p["foe"]["name"])} walk along a road to the {p["home"]["name"]}; {called("guard")} are built beside the road with gold and shoot; each beaten one gives gold; a tower can be made stronger twice')
    elif part == 'four':
        out.append(f'{p["row"]} in a row on a board, by turns against the computer')
    elif part == 'fishing':
        out.append(f'the {hero} fishes from a jetty: wait for the bite, hook it in time, then press in rhythm while a marker is in the green to reel in {called("fish")}')
    elif part == 'kick':
        out.append(f'a {"rink of ice" if p["ice"] else "green pitch"} with two goals, seen from above: the {hero} runs with the {"puck" if p["ice"] else "ball"} at his feet (dribbles) past {some(p["foes"], p["foe"]["name"])}, who take it away and shoot at the other goal, and shoots past the {p["keeper"]["name"]}, who moves up and down before the right goal')
        out.append(f'a scoreboard on the pitch counts the goals of both sides; {p["need"]} goals win' + ('; a goal of the others costs a heart' if plan['lives'] else ''))
    elif part == 'farm':
        out.append(f'12 beds to plant with {called("crop")}, to water, to wait for and to harvest' + (f'; what is picked is carried to the {p["stall"]["name"]} and sold there, a gold counter' if p.get('stall') else '; each harvest is sold, a gold counter') + f' at the top shows the money; sunshine can be bought so that all grows faster')
        if p['pest']:
            out.append(f'{called("pest")} fly in to eat the crop; the {hero} scares them off by coming near')
    elif part == 'beat':
        out.append('notes come down four lanes, one arrow key for each, hit on the line')
    return out


def o_time(plan):
    return plan['options'].get('watch') and plan['options'].get('best')


def tell(plan):
    """What is in the game, sentence by sentence, from the plan itself and not from what was asked."""
    out = []
    hero, goal, part, things = plan['hero'], plan['goal'], plan['kind'], plan['things']
    view = dict(zip(('2d', '3d', 'first'), ('seen from the side' if part == 'trail' else 'seen from above' if part == 'field' else 'on one screen', 'in 3D, seen from behind the hero', 'in 3D through the eyes of the hero')))[plan['view']]
    outside = plan['view'] == '2d' and part != 'field' and plan['theme'] not in ('night', 'space', 'haunted', 'kitchen', 'school', 'cave', 'sea', 'neon')
    out.append(f'"{plan["title"]}": {plan.kind_name} ({KINDS[plan.kind_name][3]}), {view}, place: {plan["theme"]}, {some(plan["levels"], "level")}' + (', each harder than the last' if plan['levels'] > 1 else ''))
    can = [k for k, v in CAN.items() if v in hero['moves']]
    out.append(f'the player is {"an" if hero["tint"][0] in "aeiou" else "a"} {hero["tint"]} {hero["name"]}' + (' (a paddle with its picture)' if part == 'paddle' else ' (shown beside the board)' if part in ('cards', 'drop', 'echo', 'beat', 'beams', 'gems', 'tiles', 'quiz') and part not in ('gems', 'tiles') else '') + (f' that can {", ".join(can)}' if can else '') + (f'; it shoots "{hero["shot"]["name"]}"' if 'shoot' in hero['moves'] and hero.get('shot') else ''))
    if hero.get('with'):
        w = hero['with']
        out.append(f'the {hero["name"]} ' + dict(holds='holds', wears='wears', rides='rides on', inside='is inside and rolls along in')[w['how']] + f' a {w["tint"]} {w["name"]}')
    if hero['look'] == 'ball' and part == 'field':
        out.append('the ball rolls')
    if 'fly' in hero['moves'] and part == 'field':
        out.append('the hero flies (glides): it floats above the ground')
    if hero.get('gravity', 1) != 1 and part in WALKS:
        out.append('low gravity: jumps are slow and floaty' if hero['gravity'] < 1 else 'strong gravity: jumps are short and heavy')
    if hero['speed'] != 1:
        out.append(f'the hero is {"faster" if hero["speed"] > 1 else "slower"} than usual')
    if hero['jump'] != 1 and (part == 'trail' or 'jump' in hero['moves']):
        out.append(f'jumps are {"higher" if hero["jump"] > 1 else "lower"} than usual')
    if 'jet' in hero['moves'] and part in WALKS:
        out.append('a jetpack: while Space is held in the air it lifts the hero, with a flame, until it is empty; it fills up again on the ground')
    jumps_ = part == 'trail' or 'jump' in hero['moves']
    before = len(out)
    if part in WALKS:
        for t in things:
            n, role = t['count'], t['role']
            if role == 'pal':
                out.append(f'a companion, {t["name"]}, that follows the hero wherever he goes' + {'collect': ' and picks up what lies near it', 'fight': ' and beats enemies that come near', '': ''}[t['helps']])
            elif role == 'pickup':
                out.append(f'{some(n, t["name"])} to collect in each level' + (' for points' if t['points'] and not t.get('counts') else '') + (f', each gives {GIVES[t["power"]]}' if t['power'] else '') + (': a locked door shuts the way out, and the keys open it' if t['power'] == 'key' and plan['shape'] in ('maze', 'rooms') else (': at the far end, up at the top, and' if plan['shape'] == 'up' else ': near the end, and') + ' the way out opens only with it' if t['power'] == 'key' else ''))
            elif role == 'hazard' and plan['shape'] == 'track':
                out.append(f'{some(n, t["name"])} on the track to avoid: driving into one makes the car spin and slows it down')
            elif role in ('foe', 'hazard'):
                text = f'{some(n, t["name"])} that {SAYS[t["does"]]}, ' + ('bumping into one costs time' if t['does'] == 'lap' else 'hurt and have to be dodged') + (' or jumped over' if jumps_ else '') + (f' and shoot every {t["shoots"]:g} seconds' if t['shoots'] else '')
                if t.get('pace', 1) > 1.1 or t.get('pace', 1) < .9:
                    text += f'; {"faster" if t["pace"] > 1 else "slower"} than usual ({t["pace"]:g} times)'
                out.append(text + dict(stomp='; jump on them to beat them', shot='; shoot them', both='; jump on them or shoot them', none='')[t['beaten']])
            elif role == 'boss':
                out.append(f'a boss at the end of the last level: {t["name"]}, {t["health"]} hits, shoots, gets angry at half health; ' + dict(stomp='jump on it', shot='shoot it', both='jump on it or shoot it', none='')[t['beaten']])
            elif role == 'patch':
                out.append(f'{many(t["name"])} cover the field; driving over them clears them, a point for each')
                out.append('every finished row gives 10 points more')
            else:
                if role == 'chore':
                    if t['verb'] == 'fish':
                        out.append(f'{some(n, t["name"])} to catch by fishing from the {"pier" if plan["shape"] == "pier" else "ground"}: E casts the line into the water, the hero waits for the bite, E hooks the fish, and E again and again reels it in; the catch is counted at the top')
                    else:
                        out.append(f'{some(n, t["name"])} to {t["verb"]}: go beside one and press E' + (' three times, then it breaks' if t['hits'] == 3 else '') + (f'; each takes one {t["needs"]}' if t['needs'] else '') + '; counted at the top')
                    continue
                if role == 'stall':
                    out.append(f'a stall, the {t["name"]}: E sells every {t["needs"]} there for {t["price"]} gold, and the gold is counted at the top')
                    continue
                if role == 'block':
                    out.append(f'{some(n, t["name"])} that stand in the way and have to be jumped over')
                    continue
                out.append(dict(friend=f'{some(n, t["name"])} to talk to with E, who says "{t.get("says", "")}"', shop=f'a shop, {t["name"]}: E buys {GIVES.get(t["power"], "a heart")} for {t.get("price")}', post=f'{some(n, "checkpoint flag")} on the way: after a fall it goes on from there', hide=f'{some(n, t["name"])} to hide under or in: enemies do not see the hero there',
                                zone=f'{some(n, t["name"])}: rising air that carries the hero up' + ('' if part == 'trail' else ' and makes it faster'))[role])
        plan.loose = out[before:]           # the second reader hears of these what they did, not this
        if plan['shape'] in ('open', 'wide') and plan['walls']['count']:
            out.append(f'{many(plan["walls"].get("name") or plan["walls"]["look"])} here and there that block the way: the hero has to dodge them and steer around them')
        if plan['waves']:
            w = plan['waves']
            out.append(f'{w["waves"]} waves of {some(w["count"], w["label"])} that chase the hero, each wave faster than the last; ' + ('shoot them' if w['beaten'] == 'shot' else 'jump on them'))
        if plan['floors']:
            out.append('special ground: ' + ', '.join(dict(shutter='sliding doors that open and shut by themselves', lift='elevators (moving platforms that go up and down)', slide=(many(plan['raft']['name']) + ' to ride on: ' if plan.get('raft') else '') + 'moving platforms that sway from side to side', swing='swings that hang from two ropes and swing to and fro, the hero rides on them over the gap', crumble='platforms that crumble under the feet', bounce='big bouncy mushrooms that throw the hero high up', ice='slippery ice')[f] for f in plan['floors']))
        if plan['ground']['look'] != 'ground' and part == 'trail' or plan['shape'] == 'islands':
            out.append(f'the platforms float in the air with gaps in between, nothing holds them: {plan.floor_name + ", drawn as " if plan.floor_name else ""}{dict(island="islands of earth with grass on top").get(plan["ground"]["look"], plan["ground"]["look"])}' + (f' with a picture of a {plan["ground"]["figure"]} on each' if plan['ground'].get('figure') else ''))
        if plan['shape'] == 'rooms':
            out.append(f'{plan["rooms"]} rooms joined by doorways in each level')
        if r := plan['options'].get('rise'):
            out.append(f'the {r["name"]} ({r["tint"]}) rises: ' + dict(below='it comes up from below higher and higher, and falling into it costs a heart', behind='it comes after the hero from behind, and being caught costs a heart', around='it comes in from all sides and covers more and more of the ground, and standing in it costs a heart', full=f'the whole place fills up in {r["seconds"]:g} seconds, and when it is full it costs a heart and begins again')[r['way']])
        if plan['options'].get('ghost'):
            out.append(f'a see-through ghost of the {hero["name"]} that ' + ('drives the best lap again beside you' if goal['kind'] == 'laps' else 'runs your best time again') + '; it is saved')
        if plan['shape'] == 'up':
            out.append('the hero climbs up from ledge to ledge' + (f' along a giant {plan["spine"]["name"]} ({plan["spine"]["tint"]}) that stands behind them from the ground to the top' if plan.get('spine') else ''))
        if goal.get('by'):
            out.append(f'the {goal["name"]} stands at the {goal["by"]}: blue water lies around it')
        if goal.get('secret'):
            out.append(f'the way out, the {goal["name"]}, is hidden: it cannot be seen until the hero comes near')
        for t in things:
            if t.get('glows'):
                out.append(f'{many(t["name"])} glow: a pulsing halo of light around each')
            if t.get('secret'):
                out.append(f'{many(t["name"])} are hidden: they cannot be seen until the hero comes near')
        if 'hop' in hero['moves']:
            out.append(f'the {hero["name"]} hops along: up and down with every step')
        if plan['shape'] == 'pier':
            out.append('the ground is a wooden pier with water around it')
        if plan['icy']:
            out.append('the hero slides down a long hill of ice or snow by itself, in 3D' if plan['shape'] == 'slope' and plan['theme'] == 'snow' else 'the hero goes down a long hill by itself, in 3D' if plan['shape'] == 'slope' else 'the whole ground is slippery, the hero slides on')
        if plan['shape'] == 'track':
            out.append(f'the {hero["name"]} drifts (slides) in the bends when it is fast')
            out.append('{} with {} checkpoints (rings to drive through in order), the last of them a finish line with a black and white checkered flag, and a lap counter{}'.format('a long winding track of {} ({}) through the place with bends to the left and to the right; beside it the car gets slow; it is a race track'.format(plan['road']['name'], plan['road']['tint']) if plan.get('road') else 'a race track around the middle', 15 if plan.get('road') else max(3, min(8, plan['gates'])), '; the best time is saved' if o_time(plan) else ''))
        if 'eat' in hero['moves']:
            out.append('the hero grows with every pickup; smaller enemies are eaten, bigger ones hurt')
    else:
        out += onscreen(plan)
    if plan['options'].get('limit'):
        out.append('only a limited number of moves: the moves left are shown at the top')
    if plan['levels'] > 1:
        out.append('a level counter at the top of the screen')
    out.append(keys(plan))
    n = plan.parts.get('need') if part not in WALKS else goal['count']
    out.append('you win by: ' + dict(reach=f'reaching the {goal["name"]} (it starts to glow when it is open)' + (' once everything is collected' if any(t['role'] == 'pickup' and t.get('counts') for t in things) and part in WALKS else ''), collect=f'collecting all' if part in WALKS else f'getting {n}', beat='beating them all', survive=f'staying alive for {plan["timer"]} seconds',
                                     score=f'getting {n}', cover='clearing the whole field', laps=f'{goal["count"]} laps', solve='solving every level', clicks=f'earning {n}').get(goal['kind'], 'the goal'))
    if plan['lives'] and part not in CALM:
        out.append(some(plan['lives'], 'heart') + (', a hit or a fall takes one' if part in WALKS else ', a mistake takes one'))
    if part == 'trail':
        out.append('the hero wobbles a little when it jumps and lands')
    if plan['timer'] and goal['kind'] != 'survive':
        out.append(f'a clock: {plan["timer"]} seconds for each level')
    o = plan['options']
    if o.get('mascot'):
        out.append(f'a {o["mascot"]["name"]} sits beside the board' + (' asleep, wakes up' if o['mascot']['sleepy'] else '') + ' and cheers (jumps with a shout) when something is done right')
    out += [text for on, text in ((o.get('watch'), 'a stopwatch that starts with the first move' + ('; the best time is saved' if o.get('best') else '')), (o.get('speedo'), 'a speedometer'), (o.get('hint'), 'a hint button at the top right (also the key H) that shows ' + ('the way with dots on the floor' if part == 'field' else 'the next step')), (o.get('map'), 'a minimap (a radar) in the corner of the screen'), (o.get('weather'), {'rain': 'it rains from grey rain clouds', 'snow': 'snow falls', 'storm': 'a storm: dark storm clouds, rain and lightning', 'leaves': 'leaves fall', 'wind': 'wind blows past', 'steam': 'puffs of white steam rise', 'smoke': 'puffs of grey smoke rise', 'bubbles': 'bubbles rise', 'petals': 'pink petals fall', 'fireflies': 'little glowing lights float about', 'sparkles': 'sparkles glitter all over the place'}.get(o.get('weather'))), (o.get('day'), f'day and night take turns, {o.get("day")} seconds a day'), (o.get('gauge'), f'a gauge at the top for {table(o.get("gauge")).get("name")} that drains and runs empty and is filled by {table(o.get("gauge")).get("refill") or "each pickup"}; empty costs a heart'), (outside, 'clouds move across the sky'), (part in WALKS, 'the camera follows the hero'), (o.get('story'), f'it begins with typed-out text: "{o.get("story")}"'), (o.get('best'), 'a high score list: the five best scores are saved and shown on the title screen'), (o.get('keep') and plan['levels'] > 1, 'levels unlock one after another and stay unlocked after closing'), (o.get('hurry'), f'everything gets faster every {o.get("hurry")} seconds'), (o.get('hurry_by'), f'everything gets faster every {table(o.get("hurry_by")).get("many")} {table(o.get("hurry_by")).get("said")}'),
                                    (o.get('dim'), f'it gets dark over {o.get("dim")} seconds'), (o.get('combo'), 'quick hits in a row multiply the points (a combo, shown as x2, x3)'), (o.get('stars'), 'one to three stars for how quickly each level is done, counted at the top'), (o.get('reward'), f'each solved level gives a {table(o.get("reward")).get("name")} as a reward, counted at the top'), (o.get('ending'), f'the ending: a giant picture of a {table(o.get("ending")).get("look")} and the words "{table(o.get("ending")).get("text")}"'), (o.get('fog'), 'thick fog around the hero' + (' that gets thinner the further he goes' if o.get('fog') == 'thins' else '')), (o.get('beam'), f'it is dark, and the {o.get("beam")} of the hero throws a long beam of light ahead, wherever he turns'), (o.get('dark') and not o.get('beam'), 'it is dark, and the hero has a circle of light around him that shows the way'), (o.get('bar'), 'the health is shown as a bar at the top'), (o.get('credits'), 'a credits page')) if on]
    back_when, back_then = {v: k for k, v in WHEN.items()}, {v: k for k, v in THEN.items()}
    out += [f'when {back_when[r["when"]] if r["when"] != "every" else "every %d seconds" % r["seconds"]}: {back_then[r["then"]]}' + (f' "{r.get("text")}"' if r['then'] == 'say' else f' of {r.get("name")} (made like a {r.get("sound")})' if r['then'] == 'sound' else '') for r in plan['rules']]
    out.append('nice sounds: a coin sound for what is taken, others for jumps, hits and wins; title screen with Play, ' + ('Levels (a level select screen), ' if o.get('levels') else '') + f'Settings (volume, music, a speed setting, full screen) and Quit; pause menu; a score counter; a sound when something is taken, hit, beaten, broken, jumped or won; {dict(calm="quiet, calm", piano="soft piano").get(o["music"], o["music"])} music as a soundtrack; at the end a cheerful "You win!" screen with an explosion of confetti, the hero and the score' if o['music'] != 'none' else 'title screen with Play, Settings and Quit; pause menu; score; a sound when something is taken, hit, beaten, broken, jumped or won; no music; at the end a "You win!" screen with the hero and the score')
    return out


def late(plan):
    """What only comes after a while: the sentence about it, and the event (or the numbers) that show that it came."""
    begins = {'everything gets faster every': 'faster', 'day and night take turns': 'night', 'it gets dark over': lambda numbers: numbers.get('dark', [0] * 4)[2] > .1, 'quick hits in a row': 'combo', 'levels unlock one after': 'kept', 'a high score list': 'kept', 'a see-through ghost': 'ghost'}
    return {f: what for f in plan.facts for start, what in begins.items() if f.startswith(start)}


FILLER = set('''a an the this that it its my me us i we you your they them he she his her their who someone can could would will want wants need please make made build create give let lets do does did have has having
game games little small mini tiny simple quick basic fun cute easy short new whole playable just some any every each all with without and or but so then than as at in on of to for from into by up down off out over through around along between across under above where which when while until before after
there here is are be been being get gets getting go goes going like about around called named one level levels player players hero screen way ways try tries whip put together id love build me us could would okay hey now also too very really more most many much keep keeps
different where whats that's thats world place style kind sort something things thing end ends start starts top bottom'''.split())


def evidence(plan):
    """The facts without the words that are only written there: a title and a story prove nothing."""
    out = [re.sub(r'^"[^"]*": ', '', plan.facts[0])] + [re.sub(r'(it begins with typed-out text): .*', r'\1 (a story)', re.sub(r': text ".*', ': a short text is shown', re.sub(r', who says ".*', ', who says a sentence', f))) for f in plan.facts[1:]]
    return '\n'.join('- ' + f for f in out)


def told(plan, words):
    """Is a thing by this name still in the game?"""
    stems = lambda text: {gamelooks.stem(w)[:5] for w in re.findall(r'[a-z]+', str(text).casefold()) if w not in FILLER}
    return any(stems(t['name']) & stems(words) for t in plan['things'])


def judge_prompt(order, plan, seen):
    return f'''A person asked for a small game. It was built and played by a test program. Compare. Be strict: a thing counts only when the list names it, and an action counts only when the list says that it happens (to glide, climb, slide, duck, hide, open, grow, unlock are not the same as to walk). If the list only has something near it, that is false. A simple drawing is enough, exact art does not matter. Words that only describe (sleepy, tall, wise, tiny, giant) and the setting (a classroom, a harbor) are no things of their own: leave them out. Weather, and what the hero holds, wears, rides on or sits in, do count as things. Leave these out: the hero himself when the list has him, the people it is for, whose it is (my grandpa's), and plain moving about (run, go, walk, fly, travel, explore, race, cross, between places): every hero does that.
Their words: {json.dumps(order, ensure_ascii=False)}
What is certainly in the game:
''' + evidence(plan) + '\nSeen while it was played: ' + '; '.join(seen) + '''
Answer with JSON only: {"parts":[{"words":"their words for one thing they want","line":"the words of the list that come nearest to it","in_game":true}]}. One entry for each concrete thing they asked for: go through their words from the first to the last and leave none out, also how something moves or feels (low gravity, fog, rising speed). First find the nearest line, then judge whether a player would say that this is what was asked for; other words for the same thing are fine. A meter, gauge or counter counts only when it shows the very thing they named. in_game is false only when the list above does not contain it or contradicts it.'''


NUMBERS = {w: i for i, w in enumerate('zero one two three four five six seven eight nine ten eleven twelve'.split())}


def sure(words, plan):
    """What can be counted needs no judge: so many levels, so many lives."""
    m = re.fullmatch(r'\W*(?:with |has |have |and )*(\w+) (?:\w+ )?(levels?|stages?|boards?|puzzles|maps|courses|tracks|worlds|rounds|floors|mazes|lives|hearts)\W*', words.casefold())
    n = m and (int(m[1]) if m[1].isdigit() else NUMBERS.get(m[1]))
    return bool(n) and n == plan['lives' if m[2] in ('lives', 'hearts') else 'levels']


def alike(a, b):
    stems = lambda text: {w[:5] for w in re.findall(r'[a-z0-9]+', text.casefold()) if w not in FILLER}
    return stems(a) == stems(b) if stems(a) else a.casefold().strip() == b.casefold().strip()


def second_prompt(order, plan, missing):
    return f'''A person asked for a small game in these words: {json.dumps(order, ensure_ascii=False)}
It was built. What is certainly in it:
''' + evidence(plan) + f'''
Somebody says that these are missing: {json.dumps(missing, ensure_ascii=False)}
Look at each of them again, fairly and honestly. It is there ("in_game":true) when a line of the list says the same in other words, when it is only where the game takes place, or when it is only the name or look of the hero whom the list has. It is missing (false) when the player asked for a thing, an action, a rule or a look and no line of the list says that it is there. In doubt it is missing.
Answer with JSON only: {{"parts":[{{"words":"their words","line":"the line of the list, or none","in_game":false}}]}}'''


def granted(answer):
    """What a second look says is there after all, in his words."""
    return [line(p.get('words'), 90) for p in rows(read(answer).get('parts')) if p.get('in_game') is True and not re.match(r'\W*none\b|\W*$', str(p.get('line') or ''))]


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
    # A place is a picture behind the game: the nearest there is, and no thing of its own
    return [line(p.get('words'), 90) for p in parts if p.get('in_game') is False and not re.match(r'\W*place\b', str(p.get('line')))] if parts else None
