"""Whole, playable Godot wishes. Words choose finite gameplay settings, never code or paths."""
from dataclasses import dataclass, replace
import re

import enginewords
import reflex


STYLES = dict(trail='platformer', rain='catch and dodge game', maze='top-down maze', range='target shooter',
              first_person='first person 3D corridor',
              runner='auto-run platformer', cave='darkening cave maze', river='frog and log crossing',
              traffic='road crossing', space='ship survival shooter', dodge='asteroid dodger',
              bricks='brick breaker', rally='paddle duel', snake='growing grid serpent',
              crates='crate pushing puzzle', farm='plant, grow and sell crops', bounce='paddle survival')
BOARDS = {'traffic', 'river', 'space', 'dodge', 'bricks', 'rally', 'snake', 'crates', 'farm', 'bounce'}
# A trigger selects physics, not a free-form instruction. Keep its vocabulary local
# so e.g. "a paddle in the platformer" cannot quietly become a different game.
MECHANICS = {
    'river': ('frog|logs?|river', 'frog hops hop logs log river stream water far bank banks crossing'),
    'traffic': ('cars?|traffic|road crossing', 'lane based lanes traffic cars car road dodge dodges crossing'),
    'bricks': ('bricks?|brick breaker', 'bricks brick breaker bounce bouncing ball paddle keep alive break breaks'),
    'rally': ('pong|computer opponent|paddle duel', 'pong paddle computer against opponent ai ball bit harder every point'),
    'bounce': ('paddle|bouncing ball', 'bouncing ball paddle drag keep alive bottom mouse'),
    'snake': ('snake|serpent', 'snake serpent grid eaten eats eat grows longer'),
    'crates': ('sokoban|crates|pushing (?:the )?boxes', 'sokoban puzzle pushing crates boxes onto squares targets target grid pressure plates physics gate rooms room solve'),
    'farm': ('farm|crops|seeds', 'farm sim farming seeds crops plant plants wait grow sell harvest'),
    'runner': ('runner|auto run', 'runner auto speeding'),
    'cave': ('cave', 'cave explorer explore lights light dim dims darker deeper'),
    'space': ('ship|asteroids?|space dodger|space shooter', 'ship asteroid asteroids shooter dodger dodges come surviving survival longer fire fires upward upwards shoot rocks bottom'),
}


@dataclass(frozen=True)
class Game:
    mode: str = 'trail'
    levels: int = 1
    platforms: int = 5
    pickup: str = 'coin'
    coins: int = 0
    worth: int = 1
    guards: int = 0
    edge: bool = False
    slime: bool = False
    bat: bool = False
    stone: bool = False
    high: bool = False
    prompt: bool = False
    dwell: int = 0
    chase: bool = False
    best: bool = False
    parallax: bool = False
    dialogue: bool = False
    shop: bool = False
    saving: bool = False
    weapon: bool = False
    unlock: bool = False
    checkpoint_at: int = 0
    shop_at: int = 0
    dialogue_at: int = 0
    price: int = 1
    avatar: bool = False
    floating: bool = False
    glow: bool = False
    walls: bool = False
    fade: bool = False
    level_select: bool = False
    speed: int = 64
    accelerate: int = 5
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
        style = STYLES[self.mode]
        parts = [style, f'{self.levels} level' + ('s' if self.levels > 1 else '')]
        if self.mode in ('trail', 'runner'):
            parts.append(f'{self.platforms} platforms')
        if self.coins:
            parts.append(f'{self.coins} {self.pickup}' + ('s' if self.coins > 1 else '') + f' per level worth {self.worth} each')
        if self.level_select:
            parts.append('unlock levels in the title menu')
        if self.slime:
            parts.append('hopping slime')
        parts.extend(label for label, used in [('slime player', self.avatar), ('floating ledges', self.floating),
                     ('flying bat', self.bat), ('stone', self.stone), ('high ledge', self.high), ('Press Enter prompt', self.prompt),
                     ('glowing pickups', self.glow), ('patrol barriers', self.walls), ('menu fade', self.fade)] if used)
        if self.mode == 'snake':
            parts.append(f'faster every {self.accelerate} apples')
        if self.guards:
            parts.append(f'{self.guards} {self.tint} patrol' + ('s' if self.guards > 1 else '') + f' at {self.speed} px/s' +
                         (' to the edges' if self.edge else ' between two markers'))
        if self.chase:
            parts.append('chase within 105 pixels')
        if self.dwell:
            parts.append(f'wait {self.dwell}s at each patrol marker')
        if self.best:
            parts.append('high score this session')
        parts.extend(label for label, used in [('parallax sky', self.parallax), ('guide dialogue', self.dialogue),
                     ('checkpoint saves in local game storage', self.saving), ('unlock double jump on pickup', self.unlock),
                     ('projectile', self.weapon)] if used)
        if self.shop:
            parts.append(f'shop: buy one life for {self.price} in-game coins')
        for kind, index in [('shop', self.shop_at), ('guide', self.dialogue_at), ('checkpoint', self.checkpoint_at)]:
            if index:
                parts.append(f'{kind} on platform {index}')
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
MENU = r'(?:main|start|starting|pause|title|settings|options|game over|level selection|level select|selection) (?:menu|screen)|menu (?:with|that|for)'
PICKUP = r'coins?|stars?|gems?|diamonds?|keys?|apples?|collectibles?|collectables?'
GUARD = r'enem(?:y|ies)|guards?|monsters?|patrols?|bots?|npcs?|slimes?|bats?'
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
credits arcade first lives checkpoints before defeat or markers marker ledge ledges damages deals deal scattered throughout spaced'''.split())


def request(text, previous=None):
    """Recognise a whole wish or revise the last one. Leave single editor operations to enginewords."""
    words = re.sub(r'\bsends? (?:me|the player|you) back to (?:the )?start\b', 'auto respawn', reflex.plain(text))
    # A spoken description of the blank editor may precede the actual request.
    words = re.sub(r"^(?:(?:hey|okay|ok) )?(?:i[' ]?m in|i am in|i'?ve got|i (?:just )?(?:made|started)|starting from) "
                   r"(?:(?:a|an|my|blank|empty|new|godot|4|2d) )+(?:project|scene) (?:open )?(?:in godot 4 )?", '', words)
    words = re.sub(r'\bpush (?=(?:the )?(?:crates|boxes|onto (?:the )?(?:targets|pressure plates))\b)', 'pushing ', words)
    words = words.replace("'", "")
    words = re.sub(r'\b(?:youve|ive|weve) got to\b', 'have to', words)
    words = re.sub(r'\bledges? so (?:it|they) never falls? off\b', 'edge', words)
    # Only the name of the mechanic, not free-form script instructions or source.
    words = re.sub(r'\bpatrol script (?=where |that |with )', 'patrol ', words)
    if DENY.search(words) or not (start := START.match(words)):
        return
    rest = words[start.end():].removesuffix(' instead')
    rest = re.sub(r'\b(?:godot 4|2 d|2d|two d|two dimensional|without sliding off)\b', ' ', rest)
    rest = re.sub(r'\b(?:starter|style)\b', ' ', rest)
    rest = re.sub(r'\b(?:a )?couple (?:of )?', 'two ', rest)
    rest = re.sub(r'\b(?:short|small|simple|little|tiny|easy|quick|basic) (?=levels?\b|stages?\b)', '', rest)
    rest = re.sub(rf'\b(?:collectible|collectable|scattered|spinning) (?=(?:{PICKUP})\b)', '', rest)
    rest = re.sub(r'\b(?:lives|hearts) count down from (\w+)\b', r'\1 lives', rest)
    rest = ' '.join(rest.split())

    def has(pattern):
        return re.search(rf'\b(?:{pattern})\b', rest)

    course = has(COURSE) or has('game|course') and has('levels?|stages?|jump|coins?|keys?|collect|platforms|guards?|enemies|patrol|spikes|lava|checkpoint|win|dodge')
    maze, rain, shooter = has('maze|top down'), has(FALLING), has(SHOOT)
    style = next((s for s, (match, _) in MECHANICS.items() if has(match)), None)
    patrol, menu = has(PATROL), has(MENU)
    select = bool(has('level selection|level select|selection screen for levels'))
    if select:
        rest = re.sub(r'\bthe one before it\b', 'the previous level', rest)
    avatar = bool(course and has('slime') and has('collects|grabs|player is a slime') and not has('patrol|back and forth|enemy'))
    pickup, guard = has(PICKUP), has('enemies|guards?|monsters?' if avatar else GUARD)
    revise = previous and (start[1] == 'change' or has('instead|faster|slower') or re.match(r'^(?:that |the |it |them )', rest))
    if not (course or maze or rain or shooter or style or menu or guard and (patrol or has('stomp|damage|contact|hurts?|kills?'))
            or pickup and has('collect|collectible|counter|worth|score|pickup|pick up|picked up|collects|collecting|spinning')
            or has('double jump|moving platforms?|checkpoint|respawn|spike trap|countdown timer|health bar|lives system|spikes')
            or has('door') and (pickup or has('next scene|next level'))
            or previous and (has('patrol|faster|slower|lava|levels|lives|timer|main menu|spikes|platforms') or pickup and revise)):
        if (has('game|tower defen[sc]e|(?:that|who) (?:fires|flies|chases|attacks)|enemy|platform|player|menu|spawner|weapon|score|hud')
                and has('with|where|that|who|when|after|while|once') or has('shop|dialogue|first person|parallax|playable|save system')):
            return Wish(Game(), 'those game rules')
        return
    old = previous if previous and (revise or not (course or maze or rain or shooter or style)) else Game()
    mode = style or ('range' if shooter else 'maze' if maze else 'rain' if rain else old.mode)
    if style == 'space' and not has('shooter|shoot|fires?'):
        mode = 'dodge'
    missing = []
    if mode not in BOARDS and mode != 'maze' and has('(?:one|single) screen'):
        missing.append('a single screen')
    elif has('one screen'):
        rest = rest.replace('one screen', 'single screen')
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

    default_levels = 3 if select or mode == 'runner' and has('each level|every level') else old.levels
    levels = number('levels?|stages?|rooms?' if mode == 'crates' else 'levels?|stages?', default_levels, 1, 6)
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
    chase = old.chase or bool(guards and has('chase|chases|chasing'))
    if chase and mode != 'trail':
        missing.append('chasing outside a platformer')
    dwell = old.dwell
    if guards and has(rf'(?:pauses?|waits?) (?:for )?(?:{NUMBER}) seconds? at (?:each|every|both) (?:waypoints?|markers?|ends?)'):
        dwell = number('seconds?', dwell, 1, 5)
        timer = old.timer
        if has('timer|countdown|clock|time limit|timed'):
            missing.append('separate patrol and game clocks')
    else:
        timer = number('seconds?', old.timer or (30 if has('timer|countdown|clock|time limit|time runs out|timed') or mode == 'rain' and not count else 0), 5, 180)
    lives = number('lives|hearts?|health points?', old.lives if not has('lives|hearts?|health') else 3, 1, 9)
    accelerate = old.accelerate
    if mode in BOARDS:
        if has(COURSE) or has('maze|spikes?|checkpoint|double jump|door|lava|stomp') or guard or pickup and mode != 'snake':
            missing.append('that combination of game rules')
        if mode in ('space', 'dodge'):
            timer = timer or 20
            kind, count = 'second', timer
        else:
            kind, count = {'traffic': ('lane', 6), 'river': ('log', 6), 'bricks': ('brick', 8),
                           'rally': ('point', 3), 'bounce': ('return', 5), 'snake': ('apple', 10),
                           'crates': ('crate', 2), 'farm': ('sale', 3)}[mode]
        if mode == 'snake':
            if has(rf'every (?:{NUMBER}) apples?'):
                accelerate = number('apples?', accelerate, 1, 10)
                count = max(10, accelerate + 1)
            else:
                count = number('apples?', count, 1, 16)
        worth = 1
    spikes = bool(has('spikes?|spike trap')) or old.spikes
    posts = number('checkpoints?', 2 if has('checkpoints') else old.checkpoint or int(bool(has('checkpoint|save point'))), 1, 6)
    platforms = number('(?:floating )?platforms?', max(old.platforms, guards + 2 + spikes, posts + 2, (count + 1) // 2), 3, 10)
    if pickup and has(rf'(?:{PICKUP}) (?:on |for )?(?:per|each|every) (?:platform|ledge)'):
        count *= platforms
    edge = old.edge or bool(guards and has('edges?|end of (?:the |a )?(?:platform|ledge)'))
    bat = old.bat or bool(guards and has('bats?'))
    if bat and (old.slime or has('slimes?') or mode not in ('trail', 'runner')):
        missing.append('a separate flying patrol')
    if edge and mode not in ('trail', 'runner'):
        missing.append('a ledge to patrol')
    if mode not in ('trail', 'runner') and (avatar or has('floating|walls?')):
        missing.append('platform art outside a platformer')
    if mode in ('trail', 'runner') and (max(guards + spikes, posts) > platforms - 2 or count > 2 * platforms):
        missing.append('room for that many objects on those platforms')
    if mode in ('maze', 'cave') and (count > 12 or guards > 3) or mode in ('maze', 'cave', 'rain', 'range') and (posts or has('platforms?|spikes?|lava|jump|stomp')):
        missing.append('that combination of movement and obstacles')
    if mode in ('rain', 'range') and (guards or not count and not timer or has('door|flag')):
        missing.append('a goal for the falling objects')
    if has(COLORS) and not color and not has('flash (?:the screen )?red|red blocks?'):
        missing.append('colour other than a patrol colour')
    if len({p.removesuffix('s') for p in re.findall(rf'\b(?:{PICKUP})\b', rest) if not p.startswith('collect')}) > 1:
        missing.append('more than one kind of pickup')
    if has('faster|slower|speed|pixels?') and not guards and mode != 'runner':
        missing.append('speed outside a patrol')
    if has('next (?:scene|level)') and levels < 2:
        levels = 2
    for m in re.finditer(rf'\b(?:{NUMBER})\b', rest):
        if m.start() not in used_numbers and not re.match(r'(?:2|two) (?:points|spots|ends|endpoints|markers|walls)', rest[m.start():]):
            missing.append(m[0])
    game = Game(mode=mode, levels=levels, platforms=platforms, pickup=kind, coins=count, worth=worth,
                guards=guards, edge=edge, speed=max(20, min(speed, 180)), tint=color[1] if color else old.tint, lives=lives, timer=timer,
                checkpoint=posts, spikes=spikes, lava=old.lava or bool(has('lava')), accelerate=accelerate,
                door=old.door or bool(has('door|locked exit|gate')),
                slime=old.slime or bool(guard and has('slimes?')), level_select=old.level_select or select,
                bat=bat, stone=old.stone or bool(mode in ('trail', 'runner') and has('stone (?:platforms?|ledges?)')),
                high=old.high or bool(has('double jump') and has('higher (?:platforms?|ledges?)')),
                prompt=old.prompt or bool(menu and has('press enter')),
                best=old.best or bool(menu and has('high score label')), chase=chase, dwell=dwell,
                avatar=old.avatar or avatar, floating=old.floating or bool(has('floating')),
                glow=old.glow or bool(pickup and has('glow|glowing')), walls=old.walls or bool(guards and has('walls?')),
                fade=old.fade or bool(menu and has('fade|fades|fading')),
                moving=old.moving or bool(has('moving platforms?')), double=old.double or bool(has('double jump')),
                stomp=old.stomp or bool(guards and has('stomp|stomping|squash|jump on|jumping on')),
                menu=old.menu or bool(has('(?:main|start|starting|title) (?:menu|screen)') or menu and not menu[0].startswith(('pause', 'game over'))),
                pause=old.pause or bool(has('pause|resume|pauses')),
                auto_retry=old.auto_retry or bool(has(r'respawn\w*|automatically|automatic')))
    consumed = re.sub(rf'\b(?:{COURSE}|{MENU}|{PICKUP}|{GUARD}|{PATROL}|{NUMBER}|{COLORS}|top down|or edge|auto respawn)\b', ' ', rest)
    if mode == 'range':
        consumed = re.sub(r'\b(?:fire|shoot|shooter|shooting|targets?|bullets?|shots?)\b', ' ', consumed)
    allowed = set(MECHANICS[style][1].split()) if style else set()
    if mode in ('maze', 'cave'):
        allowed.update(('find', 'room', 'dungeon'))
    if menu:
        allowed.update('launch launches returns return begins begin loads load animated logo submenu fullscreen toggle checkbox label centered switch switches clicked click changing uses fade fades fading resumes'.split())
        if game.best:
            allowed.add('high')
        if game.prompt:
            allowed.update(('flashing', 'prompt'))
        if has('final score'):
            allowed.add('final')
    if game.stone:
        allowed.add('stone')
    if game.high:
        allowed.update(('higher', 'so'))
    if game.bat:
        allowed.add('flying')
    if guards and patrol:
        allowed.update(('route', 'steady', 'fixed'))
    if game.chase:
        allowed.update(('chase', 'chases', 'chasing', 'within', 'range'))
    if game.dwell:
        allowed.update(('waypoint', 'waypoints', 'wait', 'waits', 'ends'))
    if game.door and has('next scene|next level'):
        allowed.update(('loads', 'load'))
    if select:
        allowed.update(('only', 'after', 'previous'))
    if game.slime or game.avatar:
        allowed.update(('hops', 'hopping', 'hop'))
    if game.walls:
        allowed.update(('wall', 'walls'))
    if game.floating:
        allowed.add('floating')
    if game.glow:
        allowed.update(('glow', 'glowing'))
    if pickup and has('counter|score'):
        allowed.update(('how', 'many', 'ive', 'grabbed', 'increment', 'increments', 'label', 'touched'))
    if mode in ('runner', 'snake'):
        allowed.add('speeds')
    missing.extend(dict.fromkeys(w for w in consumed.split() if w not in WORDS and w not in allowed))
    return Wish(game, ', '.join(missing))


def parts(game):
    """Each intermediate version is itself playable; a later failure cannot invalidate it."""
    yield 'course', replace(game, menu=False, guards=0, stomp=False)
    if game.guards:
        yield 'patrol', replace(game, menu=False)
    if game.menu:
        yield 'menu', game
