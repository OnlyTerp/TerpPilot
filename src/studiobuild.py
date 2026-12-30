"""The one build that is ready before anybody thinks: a jumping course, which TerpPilot can also finish itself in Play with real keys.
Only a sentence that asks for exactly this comes here. Everything else is studiowish.py."""
import functools
import math
import re
import time
import uuid
from dataclasses import dataclass, replace
from pathlib import Path

import door
import pc
import reflex
import studiowish
import undo


COLORS = ('red', 'yellow', 'green', 'blue', 'orange', 'purple', 'pink', 'white', 'black', 'gold')
ORDINAL = ('first', 'second', 'third', 'fourth', 'fifth', 'sixth', 'seventh', 'eighth')
NUM = r'three|four|five|six|seven|eight|[3-8]'
# Each word of a ready course. One more word means something this build does not have.
KNOWN = set("""build make create me us a an the in this new empty place baseplate studio please can could would you obby obstacle parkour course with and of jump jumps gap gaps platform platforms that get gets getting harder each time
increasing checkpoint middle halfway through red kill brick floor lava under it below then play playtest test prove be finished beat finish last moving moves no one two three four five six seven eight""".split())


@dataclass(frozen=True)
class Plan:
    count: int = 5
    moving: int = 0
    lava: bool = False
    shorter: tuple = ()
    colors: tuple = ()
    play: bool = False

    def describe(self):
        floor = 'lava' if self.lava else 'a red kill floor'
        move = f', the last {self.moving} moving' if self.moving else ''
        test = ', then try it in Play' if self.play else ''
        return f'build {self.count} increasing jumps over {floor}{move}, with a halfway checkpoint{test}'


def request(text):
    if len(text) > 360:
        return
    words = ' '.join(re.sub(r'[,!.?:-]', ' ', text.lower()).split())
    # Speech may arrive as one revised sentence, or as a separate replacement order.
    first, pivot, rest = words.partition(' no make ')
    if pivot:
        original, revision = request(first), request('make ' + rest)
        if original and original['act'] == 'build' and revision and revision['act'] == 'adjust':
            return dict(act='build', plan=revise(original['plan'], revision))
        return
    if re.fullmatch(r'(?:play ?test|test|prove|beat|finish) (?:this |the |that )?obby(?: again)?', words):
        return dict(act='prove')
    if (re.search(r'\b(?:build|make|create)\b.*\b(?:obby|obstacle course|parkour course)\b', words) and re.search(r'\bcheckpoint\b.*\b(?:kill|lava)\b|\b(?:kill|lava)\b.*\bcheckpoint\b|\b(?:prove|beat|finish|finished)\b', words)
            and set(words.split()) <= KNOWN and not re.search(r'\bno\b', words)):
        n, moving = re.search(rf'\b({NUM}) (?:jumps?|gaps?|platforms?)\b', words), re.search(rf'\b(?:last )?(one|two|{NUM}) moving\b', words)
        plan = Plan(count=reflex.number(n[1]) if n else 5, moving=reflex.number(moving[1]) if moving else 0, lava='lava' in words, play=bool(re.search(r'\b(?:play|playtest|test|prove|finish|beat)\b', words)))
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
        return dict(act='adjust', change=change, detail=words)
    if re.fullmatch(r'(?:make|turn|change) (?:the )?(?:kill brick|floor) (?:into |to )?lava', words):
        return dict(act='adjust', change=dict(lava=True), detail=words)
    if m := re.fullmatch(r'(?:make |shorten |move )?(?:the )?(?:(\w+) (?:jump|gap|platform)|(?:jump|gap|platform) (\w+)) (?:is too far|is too long|closer|shorter|easier|in)(?: fix it)?', words):
        key = m[1] or m[2]
        index = ORDINAL.index(key) + 1 if key in ORDINAL else reflex.number(key)
        if index:
            return dict(act='adjust', change=dict(shorter=(index,)), detail=words)
    if m := re.fullmatch(rf"(?:make|turn|paint|change|color) (?:the |that )?(?:kill brick|lava) (?:to |it )?({'|'.join(COLORS)})", words):
        return dict(act='adjust', change=dict(colors=(('Hazard', m[1]),)), detail=words)


def revise(old, data):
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
    if not 3 <= plan.count <= 8 or not 0 <= plan.moving < plan.count or any(i > plan.count for i in plan.shorter) or min(gaps(plan)) < 1:
        raise pc.Trouble('Choose three to eight jumps and leave at least one stud between them.')


@functools.cache
def source(name):
    return Path(__file__).with_name(name + '.luau').read_text('utf-8')


def script(plan):
    calls = ['start(root.Start)', 'kill(root.Hazard)'] + [f'landing(root.Jump{i})' for i in range(1, plan.count + 1)]
    return source('studiogame') + '\n' + '\n'.join(calls) + '\n'


literal = studiowish.literal


def spec(plan):
    return dict(colors=dict(plan.colors), count=plan.count, moving=plan.moving, lava=plan.lava, gaps=gaps(plan))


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


def play(owner, window, conn, build):
    plan, identity = build.plan, build.identity
    def check():
        owner.front(window, conn.title)

    def sample(index, camera=False):
        q = dict(id=identity, count=plan.count, step=index, camera=camera)
        return conn.luau('local q = ' + literal(q) + '\n' + source('studioplay'), 'Client' if camera else 'Server')

    owner.confirm_target(window, conn)
    if conn.playing():
        raise pc.Trouble('A different test started. I left it alone.')
    # A user may have inserted a different script since the original build.
    q = dict(verify=True, id=identity, spec=spec(plan), old=spec(plan), program=build.program)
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
            if sample(index, True) != 'aligned':
                raise pc.Trouble('I could not line up the view for Play.')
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
        if not old or old.studio != conn.id:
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
        proposal = replace(proposal, program=script(plan))
    mark = 'TerpPilot obby ' + uuid.uuid4().hex[:12]
    payload = dict(mark=mark, id=proposal.identity, spec=spec(plan), program=proposal.program)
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

    undo.note(host, 'other', f'the obby change in {conn.title}', back, do='roblox')
    said = 'Changed the obby.' if old else 'Built the obby.'
    if playing or (plan.play and not old):
        try:
            said += ' ' + play(owner, window, conn, proposal)
        except pc.Trouble as e:
            said += f' Finish unverified. {e}'
    said += ' Say "Undo that" to put it back.'
    if (playing or plan.play and not old) and 'finished alive' not in said:
        return door.Outcome('unsure', said)
    return door.Outcome('done', said, 'read back in Studio' + (', finished in its Play' if 'finished alive' in said else ''))
