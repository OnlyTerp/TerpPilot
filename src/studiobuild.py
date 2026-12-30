"""Small, reversible builds in a new local Baseplate. No free-form code tool."""
import functools
import json
import math
import os
import re
import subprocess
import tempfile
import time
import uuid
from dataclasses import dataclass, replace
from pathlib import Path

import pc
import reflex
import undo


KINDS = {
    'obby': r'obby|obstacle course|parkour course',
    'door': r'door|gate',
    'shop': r'shop pad|store pad|shop tile|shop platform|shop button',
    'coin': r'coins?|collectible currency',
    'timer': r'rounds?|countdown',
    'npc': r'npc|non player character|patrol bot',
}
COLORS = ('red', 'yellow', 'green', 'blue', 'orange', 'purple', 'pink', 'white', 'black', 'gold')
ORDINAL = ('first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth')
NUM = r'\d{1,4}|one|two|three|four|five|six|seven|eight|nine|ten|fifteen|twenty|thirty|forty five|sixty|ninety'
# All that a build can be asked for. One more word, "and a spinning saw", is a wish that the parts below do not cover, and then none of it is built here: the brain gets the whole request.
SMALL = set('a an the of with and for to in on it its that which this my me some then by please new empty simple small little basic quick working where each every is has'.split())
KNOWS = {
    'obby': rf"(?:{NUM}) (?:increasing |harder )?(?:jumps?|gaps?|(?:moving )?platforms?)|(?:jumps?|gaps?) (?:get|gets|getting|growing)?|(?:get|gets|getting|increasingly|progressively|growing) (?:harder|longer|bigger|wider)|increasing|harder|"
            r"(?:halfway |half way |midway )?checkpoint(?: (?:in the middle|halfway|half way|midway)(?: through)?)?|(?:over |under(?:neath)? |below )?(?:it )?(?:a |the )?(?:red )?(?:kill (?:brick|floor)|lava(?: floor)?)(?: (?:under(?:neath)?|below)(?: it)?)?|"
            r"play ?test|play|test|prove|(?:can|could) be (?:finished|beaten|completed)|you can (?:finish|beat|complete)|finish|beat|yourself",
    'door': rf"button|switch|pressure plate|opens?(?: up)?|when (?:you|i|someone|somebody|a player|the player) (?:steps?|press(?:es)?|touch(?:es)?|push(?:es)?|stands?)|(?:{NUM}) (?:seconds?|secs?)|next|beside|floor",
    'coin': rf"pick ?up|counter|collect(?:s|ible)?|(?:i|you|players?) can|spinning|worth (?:{NUM})(?: (?:points?|coins?))?|(?:{NUM}) points?|counts?|giv(?:es?|ing)",
    'timer': rf"timer|clock|countdown|counts? down|repeating|repeats|round|(?:{NUM}) (?:seconds?|secs?)",
    'shop': rf"pretend|fake|play|costs?|price|priced at|(?:{NUM}) (?:(?:play|pretend|fake) )?coins?|glow",
    'npc': rf"path|walk(?:s|ing)?|patrol(?:s|ling|ing)?|waypoints?|route|loop|around|along|follow(?:s|ing)?|at (?:{NUM}) studs?(?: (?:per|a) second)?|(?:{NUM}) studs?(?: (?:per|a) second)?",
}


def covered(kind, words):
    """Is there nothing in his words that this build leaves out?"""
    rest = re.sub(rf"\b(?:{KNOWS[kind]})\b", " ", re.sub(rf"\b(?:{KINDS[kind]})\b", " ", words, count=1))
    return set(rest.split()) <= SMALL


FIELDS = {'door': ('Seconds', 4, 60), 'coin': ('Worth', 1, 100), 'timer': ('Seconds', 30, 100),
          'shop': ('Price', 5, 100), 'npc': ('Speed', 5, 20)}
TARGETS = {'button': 'door', 'door': 'door', 'coin': 'coin', 'timer': 'timer', 'clock': 'timer',
           'pad': 'shop', 'npc': 'npc', 'bot': 'npc', 'kill brick': 'obby', 'lava': 'obby'}


@dataclass(frozen=True)
class Plan:
    kind: str
    count: int = 5
    moving: int = 0
    lava: bool = False
    shorter: tuple = ()
    amount: int = 0
    colors: tuple = ()
    play: bool = False

    def describe(self):
        if self.kind == 'obby':
            floor = 'lava' if self.lava else 'a red kill floor'
            move = f', the last {self.moving} moving' if self.moving else ''
            test = ', then try it in Play' if self.play else ''
            return f'build {self.count} increasing jumps over {floor}{move}, with a halfway checkpoint{test}'
        return {'door': f'wire a floor button to open a door for {self.amount} seconds',
                'coin': f'add a collectible worth {self.amount} with a coin counter',
                'shop': f'build a pretend shop pad for {self.amount} play coins, with no purchases',
                'timer': f'build a repeating {self.amount} second round clock',
                'npc': f'build a walking patrol bot at {self.amount} studs per second'}[self.kind]


def number(text, unit):
    found = re.search(rf'\b({NUM})\s*(?:{unit})\b', text)
    return reflex.number(found[1]) if found else None


def request(text):
    if len(text) > 360:
        return
    words = ' '.join(re.sub(r'[,!.?:-]', ' ', text.lower()).split())
    words = re.sub(r'^(?:(?:in (?:this |the |a |my )?(?:new |empty |blank )*(?:place|baseplate|studio)|please|can you|could you|would you|hey terp|okay|ok|so|hey|yo) )+', '', words)
    # Speech may arrive as one revised sentence, or as a separate replacement order.
    first, pivot, rest = words.partition(' no make ')
    if pivot:
        original, revision = request(first), request('make ' + rest)
        if original and original['act'] == 'build' and revision and revision['act'] == 'adjust' and revision['kind'] == original['plan'].kind:
            return dict(act='build', plan=revise(original['plan'], revision))
        return
    words = words.replace('save point', 'checkpoint')
    words = re.sub(r'\b(?:without|no) (?:any )?(?:real |actual )?(?:robux |money )?purchases?\b', '', words)
    if re.search(r"\b(?:if|or|don'?t|do not|not|never|without|stop|cancel|save|publish|require|http\w*|upload|robux|purchases?|send|delete|remove|script|instead of|except|skip|before|after)\b", words):
        return
    build = re.match(r'^(?:build|make|create|add|put(?: in| together)?|place|give me|set up|spawn|drop(?: in)?|wire up|lay out|i want|i need) ', words)
    kind = next((k for k, rule in KINDS.items() if re.search(rf'\b(?:{rule})\b', words)), None)
    if re.fullmatch(r'(?:play ?test|test|prove|beat|finish) (?:this |the |that )?obby(?: again)?', words):
        return dict(act='prove')
    if build and kind and not re.search(r'\bno\b', words) and not re.match(r'(?:make|put|place|drop) (the|that|this|my) ', words):
        if re.search(r'\b(?:back and forth|explain|describe|tutorial|instructions|how to|image|video|article)\b', words):
            return
        if kind == 'door' and not re.search(r'button|switch|pressure plate', words):
            return
        if kind == 'timer' and not re.search('timer|clock|countdown|count down', words):
            return
        if kind == 'npc' and not re.search('path|walk|patrol|waypoint|route|loop', words):
            return
        play = bool(re.search(r'\b(?:play|playtest|test|prove|finish it|beat it)\b', words))
        if play and kind != 'obby' and not re.search(r'play coins?', words):
            return
        n = number(words, 'jumps?|gaps?|platforms?')
        moving = number(words, 'moving platforms?')
        amount = number(words, {'coin': 'points?|coins?', 'shop': 'coins?', 'npc': 'studs?'}.get(kind, 'seconds?|secs?'))
        if kind == 'coin' and (worth := re.search(rf'\bworth ({NUM})\b', words)):
            amount = reflex.number(worth[1])
        if not covered(kind, words[build.end():]) or 'moving' in words and not moving or kind == 'coin' and (re.search(r'\bcoins\b', words) and not re.search(rf'worth (?:{NUM}) coins', words)):
            return
        default = FIELDS[kind][1] if kind in FIELDS else 0
        plan = Plan(kind, count=5 if n is None else n, moving=moving or 0, lava='lava' in words,
                    amount=default if amount is None else amount, play=play and kind == 'obby')
        try:
            validate(plan)
        except pc.Trouble:
            return
        return dict(act='build', plan=plan)
    words = re.sub(r'^(?:(?:no|actually|please|wait|just) )+', '', words).removesuffix(' instead')
    if m := re.fullmatch(r'(?:make |change |turn )?(?:the )?last (one|two|three|[123]) (?:platforms? |jumps? )?(?:move|moving(?: platforms?)?)(?: and (?:make |turn )?(?:the )?(?:kill brick|floor) (?:into |to )?lava)?', words):
        change = dict(moving=reflex.number(m[1]))
        if words.endswith('lava'):
            change['lava'] = True
        return dict(act='adjust', kind='obby', change=change, detail=words)
    if re.fullmatch(r'(?:make|turn|change) (?:the )?(?:kill brick|floor) (?:into |to )?lava', words):
        return dict(act='adjust', kind='obby', change=dict(lava=True), detail=words)
    if m := re.fullmatch(r'(?:make |shorten |move )?(?:the )?(?:(\w+) (?:jump|gap|platform)|(?:jump|gap|platform) (\w+)) (?:is too far|is too long|closer|shorter|easier|in)(?: fix it)?', words):
        key = m[1] or m[2]
        index = ORDINAL.index(key) + 1 if key in ORDINAL else reflex.number(key)
        if index:
            return dict(act='adjust', kind='obby', change=dict(shorter=(index,)), detail=words)
    if m := re.fullmatch(rf"(?:make|turn|paint|change|color) (?:the |that )?({'|'.join(TARGETS)}) (?:to |it )?({'|'.join(COLORS)})", words):
        name = {'clock': 'Timer', 'bot': 'Npc', 'kill brick': 'Hazard', 'lava': 'Hazard'}.get(m[1], m[1].title())
        return dict(act='adjust', kind=TARGETS[m[1]], change=dict(colors=((name, m[2]),)), detail=words)
    for target, pattern in (('door', 'door (?:stay |remain )?open (?:for )?'), ('coin', 'coin (?:worth |give )'),
                            ('timer', '(?:round |round timer |timer |clock )'), ('shop', '(?:shop price |price |pad cost |shop pad cost )'),
                            ('npc', '(?:npc |bot )(?:walk at |speed )')):
        if m := re.fullmatch(rf'(?:make|set|change|keep) (?:the )?{pattern}(?:to )?({NUM})(?: seconds?| coins?| points?| studs? per second)?', words):
            return dict(act='adjust', kind=target, change=dict(amount=reflex.number(m[1])), detail=words)


def revise(old, data):
    if not old or data['kind'] != old.kind:
        raise pc.Trouble('Ask for a change to the last build in this Studio place.')
    change = data['change'].copy()
    if 'shorter' in change:
        change['shorter'] = old.shorter + change['shorter']
    if 'colors' in change:
        change['colors'] = tuple(dict(old.colors + change['colors']).items())
    return replace(old, **change)


def gaps(plan):
    # Extend only the near edge of the requested landing. Its far edge stays fixed.
    increase = min(.65, 3.5 / (plan.count - 1))
    return [round(2 + i * increase - plan.shorter.count(i + 1), 2) for i in range(plan.count)]


def validate(plan):
    if plan.kind == 'obby':
        if not 3 <= plan.count <= 8 or not 0 <= plan.moving < plan.count or any(i > plan.count for i in plan.shorter) or min(gaps(plan)) < 1:
            raise pc.Trouble('Choose three to eight jumps and leave at least one stud between them.')
    elif not plan.amount or not 1 <= plan.amount <= FIELDS[plan.kind][2]:
        raise pc.Trouble('That value is outside the range for this build.')


@functools.cache
def source(name):
    return Path(__file__).with_name(name + '.luau').read_text('utf-8')


def wiring(plan):
    if plan.kind == 'obby':
        return [('start', 'Start'), ('kill', 'Hazard')] + [('landing', f'Jump{i}') for i in range(1, plan.count + 1)]
    return {'door': [('open', 'Button', 'Door')], 'coin': [('collect', 'Coin')], 'timer': [('countdown', 'Timer')],
            'shop': [('pretend', 'Pad')], 'npc': [('patrol', 'Npc')]}[plan.kind]


def prompt(plan):
    return ('Write only executable Luau, one function call per line, no prose, declarations or fences. '
            'Use my existing functions and parts in root. Example for ["glow", "Light"]: glow(root.Light)\n'
            'Goal: ' + plan.describe() + '. Wire these handlers in order, array head is function, remaining names are parts in root:\n' + json.dumps(wiring(plan)))


def script(plan, code):
    # Positive grammar: no strings, services, indexing, expressions or unlisted calls.
    # Validate all tokens INCLUDING separators before embedding the model's actual text.
    body = re.sub(r'^```(?:luau|lua)?\s*\n|\n```$', '', code.strip()).strip()
    if len(body) > 1024:
        raise pc.Trouble('The Luau was too long. I left the place alone.')
    calls = []
    for line in body.split('\n'):
        match = re.fullmatch(r'\s*([A-Za-z]+)\(\s*root\.([A-Za-z0-9]+)(?:\s*,\s*root\.([A-Za-z0-9]+))?\s*\)\s*;?\s*', line, re.ASCII)
        if match:
            calls.append(tuple(x for x in match.groups() if x))
        else:
            raise pc.Trouble('The Luau used something outside this build. I left the place alone.')
    if calls != wiring(plan):
        raise pc.Trouble('The Luau did not match the plan. I left the place alone.')
    library = source('studiogame').split('-- kind: ')
    helpers = next(section.partition('\n')[2] for section in library[1:] if section.startswith(plan.kind + '\n'))
    return library[0] + helpers + '\n' + body + '\n'


def analyze(program):
    # Only an explicitly configured, absolute executable. Never search the place or working directory.
    tool = Path(os.environ.get('TERPPILOT_LUAU', ''))
    if not tool.is_absolute() or tool.name.lower() not in ('luau-analyze.exe', 'luau-analyze') or not tool.is_file():
        raise pc.Trouble('Set TERPPILOT_LUAU to the full path of luau-analyze.exe. See Coding by voice.')
    globals_ = 'local ' + ', '.join(k for k in ('game', 'script', 'Vector3', 'CFrame', 'Instance', 'task', 'Enum')
                                   if re.search(rf'\b{k}\b', program)) + ' = ...\n'
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'build.luau'
        path.write_text(globals_ + program, encoding='utf-8')
        try:
            result = subprocess.run([str(tool), str(path)], cwd=folder, timeout=5, shell=False,
                                    capture_output=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except (OSError, subprocess.TimeoutExpired):
            raise pc.Trouble('The Luau checker did not run. Nothing changed.') from None
        if result.returncode:
            raise pc.Trouble('The Luau checker rejected this build. Nothing changed.')


def literal(value):
    if isinstance(value, dict):
        return '{' + ','.join(f'[{literal(k)}]={literal(v)}' for k, v in value.items()) + '}'
    if isinstance(value, (list, tuple)):
        return '{' + ','.join(map(literal, value)) + '}'
    if isinstance(value, str):                  # Luau writes a letter beyond ASCII in another way than JSON
        return '"' + ''.join(c if ' ' <= c < '\x7f' and c not in '"\\' else '\\u{%x}' % ord(c) for c in value) + '"'
    return json.dumps(value, allow_nan=False)


def studio(conn, name, q, model='Edit'):
    return conn.luau('local q = ' + literal(q) + '\n' + source(name), model)


def spec(plan):
    props = dict(colors=dict(plan.colors))
    if plan.kind == 'obby':
        props.update(count=plan.count, moving=plan.moving, lava=plan.lava, gaps=gaps(plan))
    else:
        props.update(field=FIELDS[plan.kind][0], value=plan.amount)
    return props


def keys(state):
    try:
        edge, center, gap, speed, height, gravity = map(float, state.split(','))
    except ValueError:
        raise pc.Trouble('Studio did not give me the jump measurements.') from None
    if not (3 < edge < 12 and edge < center < 28 and 0 < gap < 9 and 4 < speed < 32 and 0 < height < 20 and 1 < gravity < 500):
        raise pc.Trouble('The measured run-up or jump settings are outside this test.')
    # Level landings, no lateral offset required even at the extremes of motion.
    air = 2 * math.sqrt(2 * height / gravity)
    if not gap + 2.5 <= speed * air <= gap + 11:
        raise pc.Trouble('That jump is outside the measured range.')
    run = round(1000 * (edge - 1.7) / speed)
    total = round(1000 * center / speed)
    # One local Studio operation per jump; no network or model round-trip while held.
    return [dict(action='keyDown', key_code='W'), dict(action='wait', wait_time_ms=run),
            dict(action='keyDown', key_code='Space'), dict(action='wait', wait_time_ms=90),
            dict(action='keyUp', key_code='Space'), dict(action='wait', wait_time_ms=total - run - 90),
            dict(action='keyUp', key_code='W')]


def stop_test(owner, window, conn):
    owner.front(window, conn.title)
    conn.call('start_stop_play', is_start=False)
    deadline = time.monotonic() + 8
    while not conn.editing():
        owner.front(window, conn.title)
        if time.monotonic() >= deadline:
            raise pc.Trouble('I could not confirm Edit mode. Check Studio.')
        time.sleep(.12)
    owner.testing = None


def play(owner, window, conn, build, *, playing=None, jumps=None):
    plan, identity = build.plan, build.identity
    def check():
        owner.front(window, conn.title)
        if playing:
            playing()

    def sample(index, camera=False):
        q = dict(id=identity, count=plan.count, step=index, camera=camera)
        return conn.luau('local q = ' + literal(q) + '\n' + source('studioplay'), 'Client' if camera else 'Server')

    owner.confirm_target(window, conn)
    if conn.playing():
        raise pc.Trouble('A different test started. I left it alone.')
    # A user may have inserted a different script since the original build.
    q = dict(verify=True, id=identity, kind=plan.kind, spec=spec(plan), old=spec(plan), program=build.program)
    if conn.luau('local q = ' + literal(q) + '\n' + source('studiobuild'), 'Edit') != 'safe:' + identity:
        raise pc.Trouble('The place or scripts changed. Check the course before playing.')
    check()
    conn.call('start_stop_play', is_start=True)
    owner.testing = identity, time.monotonic()
    deadline = time.monotonic() + 15
    while True:
        check()
        if conn.ready_to_play():
            break
        if time.monotonic() >= deadline:
            raise pc.Trouble('Play did not become ready. Check Studio.')
        time.sleep(.15)
    try:
        for index in range(plan.count + 1):
            deadline = time.monotonic() + (10 if not index else 3)
            while True:
                check()
                state = sample(index)
                if state != 'wait' or time.monotonic() >= deadline:
                    break
                time.sleep(.08)
            if index == plan.count and state == 'finish:' + identity:
                return f'I landed all {index} jumps, reached the checkpoint and finished alive.'
            if not state.startswith('ready:') or index == plan.count:
                return f'I could not verify landing {index} in Play.' if index else 'I could not verify the start in Play.'
            actions = keys(state.removeprefix('ready:'))
            check()
            if sample(index, True) != 'aligned':
                raise pc.Trouble('I could not line up the view for Play.')
            if jumps is not None:
                if index == len(jumps):
                    jumps.append(actions)
                else:
                    actions = jumps[index]
            check()
            conn.call('user_keyboard_input', datamodel_type='Client', actions=actions)
    finally:
        # Never switch places or replay an uncertain operation to clean up.
        check()
        if conn.place() == (conn.id, conn.name) and conn.playing():
            stop_test(owner, window, conn)


@dataclass(frozen=True)
class Build:
    studio: str
    identity: str
    plan: Plan
    program: str = ''


def run(owner, window, conn, data):
    host = owner.host
    old = owner.built
    if data['act'] == 'prove':
        if not old or old.studio != conn.id or old.plan.kind != 'obby':
            raise pc.Trouble('There is no recent course here to try.')
        owner.confirm_target(window, conn, f"Play the obby in {conn.title} with timed keys and stop the test")
        return play(owner, window, conn, old)
    if data['act'] == 'build':
        old = None
        plan = data['plan']
    else:
        # A replacement order can arrive while the brain was still writing.
        # A draft has never changed the place and needs its own fresh approval.
        if owner.draft and time.monotonic() - owner.draft[0] < 90:
            old = owner.draft[1]
        if not old or old.studio != conn.id:
            raise pc.Trouble('There is no recent build to change in this Studio place.')
        plan = revise(old.plan, data)
        if not old.program:
            old = None
    validate(plan)
    playing = conn.playing()
    if playing and not (old and owner.testing and owner.testing[0] == old.identity and time.monotonic() - owner.testing[1] < 90):
        raise pc.Trouble('Stop the test first so the change stays in the place.')
    if old:
        if plan == old.plan:
            raise pc.Trouble('That is already set.')
        proposal = replace(old, plan=plan)
        detail = ('stop Play and ' if playing else '') + 'change only this: ' + data['detail']
        if playing:
            detail += ', then test the revised course'
    else:
        proposal = Build(conn.id, uuid.uuid4().hex, plan)
        detail = plan.describe()
        if plan.shorter:
            detail += ', shortening jump ' + str(plan.shorter[-1])
        if plan.colors:
            detail += ', with ' + ', '.join(name + ' in ' + color for name, color in plan.colors)
    owner.draft = None if old else (time.monotonic(), proposal)
    host.say("I'll " + detail + '.')
    owner.confirm_target(window, conn, f"{'Change the build' if old else 'Add a model and a checked server script'} in {conn.title}",
                         detail + '. New local Baseplate only. No save or publish.')
    if playing:
        if not conn.playing() or not owner.testing or owner.testing[0] != old.identity:
            raise pc.Trouble('Play changed. Check Studio first.')
        stop_test(owner, window, conn)
    if not old:
        answer = host.brain('fast', whose=owner).ask(prompt(plan), before=host.terppilot.check)
        proposal = replace(proposal, program=script(plan, answer['final']))
    analyze(proposal.program)
    mark = 'TerpPilot ' + plan.kind + ' ' + uuid.uuid4().hex[:12]
    payload = dict(mark=mark, id=proposal.identity, kind=plan.kind, spec=spec(plan), program=proposal.program)
    if old:
        payload['old'] = spec(old.plan)
    owner.confirm_target(window, conn)
    if conn.playing():
        raise pc.Trouble('A test started. Nothing changed.')
    owner.front(window, conn.title)
    owner.draft = None
    result = conn.luau('local q = ' + literal(payload) + '\n' + source('studiobuild'), 'Edit')
    if result != 'built:' + mark:
        owner.done(result if result != 'OK' else 'failed')
    owner.built = proposal

    def back():
        owner.reverse(conn, window, mark)
        owner.built = old

    undo.note(host, 'other', f'the {plan.kind} change in {conn.title}', back, do='roblox', group='scene', place=conn.title, independent=True)
    said = f'Changed the {plan.kind}.' if old else f'Built the {plan.kind}.'
    if playing or (plan.play and not old):
        try:
            said += ' ' + play(owner, window, conn, proposal)
        except pc.Trouble as e:
            said += f' Finish unverified. {e}'
    return said + ' Say "Undo that" to put it back.'
