"""Whole, playable Godot wishes. Words choose finite gameplay settings, never code or paths."""
from dataclasses import dataclass, replace
import re

import enginewords
import reflex


@dataclass(frozen=True)
class Game:
    mode: str = 'trail'
    levels: int = 1
    platforms: int = 5
    pickup: str = 'coin'
    coins: int = 0
    worth: int = 1
    guards: int = 0
    speed: int = 64
    tint: str = 'red'
    lives: int = 1
    timer: int = 0
    checkpoint: int = 0
    door: bool = False
    spikes: bool = False
    lava: bool = False
    moving: bool = False
    double: bool = False
    stomp: bool = False
    menu: bool = False
    pause: bool = False
    auto_retry: bool = False

    def describe(self):
        style = {'trail': 'platformer', 'rain': 'catch and dodge game', 'maze': 'top-down maze', 'range': 'target shooter'}[self.mode]
        parts = [style, f'{self.levels} level' + ('s' if self.levels > 1 else '')]
        if self.mode == 'trail':
            parts.append(f'{self.platforms} platforms')
        if self.coins:
            parts.append(f'{self.coins} {self.pickup}' + ('s' if self.coins > 1 else '') + f' per level worth {self.worth} each')
        if self.guards:
            parts.append(f'{self.guards} {self.tint} patrol' + ('s' if self.guards > 1 else '') + f' at {self.speed} px/s')
        if self.lives > 1:
            parts.append(f'{self.lives} lives')
        if self.timer:
            parts.append(f'{self.timer} seconds per level')
        if self.checkpoint:
            parts.append(f'{self.checkpoint} checkpoint' + ('s' if self.checkpoint > 1 else ''))
        parts.extend(label for label, used in [('spikes', self.spikes), ('lava', self.lava),
                     ('moving platforms', self.moving), ('double jump', self.double), ('stomp', self.stomp),
                     ('exit door', self.door), ('automatic retry', self.auto_retry), ('main menu', self.menu)] if used)
        return ', '.join([*parts, 'pause and restart'])


@dataclass(frozen=True)
class Wish:
    game: Game
    missing: str = ''


START = re.compile(r'^(?:(?:hey|ok|okay|so|please|just|now|actually|no|wait|instead|yeah|(?:can|could|would|will) you|lets|in godot(?: 4)?|in (?:this|my|the) (?:game|project)) )*'
                   r'(make|build|create|give(?: me)?|set up|put together|throw together|put in|put|add|drop in|design|wire up|whip up|spawn|i want|i need|i would like|id like|let me|let|turn this into|change|(?:can|could) (?:we|i) (?:have|get)) ')
DENY = re.compile(r'\b(?:do not|don t|dont|never|not|stop|cancel|instead of|upload|download|delete|publish|push|send|share|run code|exe|script|paste|write|told|said|says|read|show me how|how to|tutorial|explain|copy|clone|recreate|replace|overwrite|email|agent|claude|codex|page|website|folder|file|export|import|http\w*)\b')
COURSE = r'platformer|platform(?:ing)? (?:game|level|course)|jump(?:ing)? game|obstacle course|side scroll(?:ing|er)|parkour|jump and run|jump across|jump between'
PATROL = r'patrol(?:s|ling|ler)?|back and forth|pacing|paces|walks? between|moves? between|turns? (?:a)?round|reverses?|left and right'
MENU = r'(?:main|start|starting|pause|title|game over) (?:menu|screen)|menu (?:with|that|for)'
PICKUP = r'coins?|stars?|gems?|diamonds?|keys?|apples?|collectibles?|collectables?'
GUARD = r'enem(?:y|ies)|guards?|monsters?|patrols?|bots?|npcs?'
NUMBER = r'\d+|' + '|'.join([*enginewords.SMALL, *enginewords.TENS])
COLORS = 'red|blue|green|pink|orange|purple|yellow'
FALLING = rf'(?:falling|raining) (?:\w+ )?(?:objects?|blocks?|rocks?|bombs?|{PICKUP})|(?:catch|dodge|catching|dodging) game'
SHOOT = r'shooter|shooting game|shoot (?:the )?(?:falling )?(?:targets|enemies|blocks)'
# Keep the known mechanics separate from filler. Any remaining noun or qualifier
# must block the build, not turn a request with missing parts into a success.
WORDS = set('''a an the this that it its my me us i we you your they them who someone anyone player players character hero guy
little simple small mini tiny quick basic playable working complete new fun easy short classic clean empty single screen demo prototype
scene project game godot here in on at by per to through of for from into with and plus then also please now just like where which when if
any can have has there are is be gets get as every each some few normal regular really kind pretty let lets go make add give put needs
include including includes do want should will work works check test run play playtest try prove show sure beat finished beatable way
start starts finish end ending win wins winning lose loses losing goal reach reaches hit hits touch touches touching contact collision
collides collide falls fall falling off down dies die death kills kill hurts hurt takes take taking damage back again once all up out over around
exit door flag line last next right left side across between along points point endpoints spots both direction directions edges edge turns turn
reverses reverse platform platforms level levels stage stages jump jumping jumps walk walks walking move moves moving running land harder
gaps gap pit pits increasing progressively longer jumpable ground floor gameplay collect collects collecting collected grab grabs grabbing pick
picks pickup pickups counter count counts score scoring scores keeps track worth gives adds increase increases hud display shows showing visible
top corner disappear disappears vanish vanishes unlock unlocks open opens locked need must restart restarts retry reset resets button buttons
press pressed pressing r p esc escape space bar spacebar enter keyboard arrows arrow wasd controls use using replay quits quit options settings
sound volume slider resume continue gameover respawn respawns respawning spawn middle halfway midway half way save checkpoint flag flags deadly
hazard hazards avoid dodge dodging survive survival countdown timer time timed limit clock runs seconds second long double stomp stomping squash
faster slower fast slow speed pixels px path flat forth pacing paces patrolling patroller patrols patrol guarded guards enemy enemies monster
monsters bot bots npc maze catch catching blocks objects rocks bombs spikes spike trap lava hearts heart health system title main pause menu
picked spin spins spinning bob bobs bobbing focus selection freezes freeze pauses paused unpause bounce bounces mechanic bit
slide sliding carry carries stand standing automatically automatic red flash flashes camera follows follow coyote buffering buffer forgiving
credits arcade first lives checkpoints before defeat'''.split())


def request(text, previous=None):
    """Recognise a whole wish or revise the last one. Leave single editor operations to enginewords."""
    words = re.sub(r'\bsends? (?:me|the player|you) back to (?:the )?start\b', 'auto respawn', reflex.plain(text))
    if DENY.search(words) or not (start := START.match(words)):
        return
    rest = words[start.end():].removesuffix(' instead')
    rest = re.sub(r'\b(?:godot 4|2 d|2d|two d|two dimensional|without sliding off)\b', ' ', rest)
    rest = ' '.join(rest.split())

    def has(pattern):
        return re.search(rf'\b(?:{pattern})\b', rest)

    course = has(COURSE) or has('game|course') and has('levels?|stages?|jump|coins?|keys?|collect|platforms|guards?|enemies|patrol|spikes|lava|checkpoint|win|dodge')
    maze, rain, shooter = has('maze|top down'), has(FALLING), has(SHOOT)
    patrol, menu = has(PATROL), has(MENU)
    pickup, guard = has(PICKUP), has(GUARD)
    revise = previous and (start[1] == 'change' or has('instead|faster|slower') or re.match(r'^(?:that |the |it |them )', rest))
    if not (course or maze or rain or shooter or menu or guard and (patrol or has('stomp|damage|contact|hurts?|kills?'))
            or pickup and has('collect|collectible|counter|worth|score|pickup|pick up|picked up|collects|collecting|spinning')
            or has('double jump|moving platforms?|checkpoint|respawn|spike trap|countdown timer|health bar|lives system|spikes')
            or has('door') and pickup
            or previous and (has('patrol|faster|slower|lava|levels|lives|timer|main menu|spikes|platforms') or pickup and revise)):
        return
    old = previous if previous and (revise or not (course or maze or rain or shooter)) else Game()
    mode = 'range' if shooter else 'maze' if maze else 'rain' if rain else old.mode
    missing = []
    used_numbers = set()

    def number(unit, default, low, high):
        match = has(rf'({NUMBER}) (?:{unit})')
        if not match:
            return default
        used_numbers.add(match.start())
        n = enginewords.number(match[1])
        if low <= n <= high:
            return n
        missing.append(f'{match[0]} (range {low} to {high})')
        return default

    levels = number('levels?|stages?', old.levels, 1, 6)
    kind = pickup[0].removesuffix('s') if pickup else old.pickup
    if kind in ('collectible', 'collectable'):
        kind = 'coin'
    count = number(rf'(?:falling )?(?:{PICKUP})', (5 if pickup[0].endswith('s') else 1) if pickup else old.coins, 1, 16)
    if mode == 'range':
        kind = 'target'
        count = number('targets?|enemies|blocks?', old.coins or 5, 1, 16)
        if pickup or has('patrol|patrolling|back and forth') or maze:
            missing.append('that combination of enemies and movement')
    worth = number('points?', old.worth, 1, 100) if pickup else old.worth
    if has('score') and not count and mode != 'rain':
        count = 5
    guards = 0 if mode == 'range' else number(rf'(?:(?:{COLORS}|patrolling) )?(?:{GUARD})', old.guards or int(bool(guard or has(r'patrol\w*')) and mode != 'rain'), 1, 5)
    color = has(rf'({COLORS}) (?:patrolling )?(?:{GUARD})')
    speed = number('pixels?|px', int(old.speed * 1.5) if has('faster|fast') else int(old.speed * .65) if has('slower|slow') else old.speed, 20, 180)
    timer = number('seconds?', old.timer or (30 if has('timer|countdown|clock|time limit|time runs out|timed') or mode == 'rain' and not count else 0), 5, 180)
    lives = number('lives|hearts?|health points?', old.lives if not has('lives|hearts?|health') else 3, 1, 9)
    spikes = bool(has('spikes?|spike trap')) or old.spikes
    posts = number('checkpoints?', 2 if has('checkpoints') else old.checkpoint or int(bool(has('checkpoint|save point'))), 1, 6)
    platforms = number('platforms?', max(old.platforms, guards + 2 + spikes, posts + 2, (count + 1) // 2), 3, 10)
    if mode == 'trail' and (max(guards + spikes, posts) > platforms - 2 or count > 2 * platforms):
        missing.append('room for that many objects on those platforms')
    if mode == 'maze' and (count > 12 or guards > 3) or mode != 'trail' and (posts or has('platforms?|spikes?|lava|jump|stomp')):
        missing.append('that combination of movement and obstacles')
    if mode in ('rain', 'range') and (guards or not count and not timer or has('door|flag')):
        missing.append('a goal for the falling objects')
    if has(COLORS) and not color and not has('flash (?:the screen )?red|red blocks?'):
        missing.append('colour other than a patrol colour')
    if len({p.removesuffix('s') for p in re.findall(rf'\b(?:{PICKUP})\b', rest) if not p.startswith('collect')}) > 1:
        missing.append('more than one kind of pickup')
    if has('faster|slower|speed|pixels?') and not guards:
        missing.append('speed outside a patrol')
    if has('next (?:scene|level)') and levels < 2:
        levels = 2
    for m in re.finditer(rf'\b(?:{NUMBER})\b', rest):
        if m.start() not in used_numbers and not re.match(r'(?:2|two) (?:points|spots|ends|endpoints)', rest[m.start():]):
            missing.append(m[0])
    game = Game(mode=mode, levels=levels, platforms=platforms, pickup=kind, coins=count, worth=worth,
                guards=guards, speed=max(20, min(speed, 180)), tint=color[1] if color else old.tint, lives=lives, timer=timer,
                checkpoint=posts, spikes=spikes, lava=old.lava or bool(has('lava')),
                door=old.door or bool(has('door|locked exit')),
                moving=old.moving or bool(has('moving platforms?')), double=old.double or bool(has('double jump')),
                stomp=old.stomp or bool(has('stomp|stomping|squash|jump on|jumping on')),
                menu=old.menu or bool(menu and not menu[0].startswith(('pause', 'game over'))),
                pause=old.pause or bool(has('pause|resume|pauses')),
                auto_retry=old.auto_retry or bool(has(r'respawn\w*|automatically|automatic')))
    consumed = re.sub(rf'\b(?:{COURSE}|{MENU}|{PICKUP}|{GUARD}|{PATROL}|{NUMBER}|{COLORS}|top down|or edge|auto respawn)\b', ' ', rest)
    if mode == 'range':
        consumed = re.sub(r'\b(?:fire|shoot|shooter|shooting|targets?|bullets?|shots?)\b', ' ', consumed)
    missing.extend(dict.fromkeys(w for w in consumed.split() if w not in WORDS))
    return Wish(game, ', '.join(missing))


def parts(game):
    """Each intermediate version is itself playable; a later failure cannot invalidate it."""
    yield 'course', replace(game, menu=False, guards=0, stomp=False)
    if game.guards:
        yield 'patrol', replace(game, menu=False)
    if game.menu:
        yield 'menu', game
