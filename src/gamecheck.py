"""A local development playthrough. Decisions use the current scene; the second pass uses only the first pass's inputs."""
import hashlib
import json
import os
import re
import time
from pathlib import Path


class Unsafe(Exception):
    """No more input, even when the current attempt is unfinished."""


def request(words):
    words = re.sub(r'^(?:please |can you |could you |will you )', '', words)
    if re.fullmatch(r"(?:play ?test|test|play|try) (?:my|this|our) game(?: and (?:tell me (?:what'?s|what is) (?:broken|wrong)|find (?:the )?bugs))?|(?:try to )?beat level (?:\d{1,2}|one|two|three)|is (?:it|my game|this level) too hard|(?:try to )?break (?:my|the) shop", words):
        return 'play'
    if words in ('replay the playtest', 'repeat the playtest', 'replay the game test', 'compare with the last playtest'):
        return 'replay'
    if words in ('show the playtest', 'show the playtest report', 'show me the playtest'):
        return 'report'
    if words in ('fix the playtest bugs', 'fix what you found', 'mend what you found'):
        return 'repair'


# A small saved project, not a URL, a user profile, a binary build or a game client.
CODE = ('.gd', '.js', '.mjs', '.html', '.cs', '.ts')
ONLINE = re.compile(r'(?i)anti[ _-]?cheat|\b(?:multiplayer\w*|steam\w*|ENet\w*|WebSocket\w*|WebRTC\w*|HTTP(?:Request|Client)|PacketPeer\w*|StreamPeer\w*|UPNP|TCPServer|UDPServer|IP\.resolve\w*|JavaScriptBridge|OS\.(?:execute\w*|shell_open|create\w*)|UnityWebRequest|System\.Net|Photon\w*|NetworkManager|Netcode|Mirror\.Network\w*|MarketplaceService|PaymentRequest|checkout|stripe)\b|\b(?:https?|wss?)://')
SKIP = {'.git', '.godot', '.idea', '.vs', 'node_modules', 'library', 'temp', 'logs', 'obj', 'builds'}


def project(root, kind, check=None):
    """Read once, reject linked paths and native/networked games. No directory from a recording is trusted."""
    root = Path(root)
    files, size = {}, 0
    for base, dirs, names in os.walk(root, onerror=raise_io):
        if check:
            check()
        dirs[:] = [n for n in dirs if n.lower() not in SKIP]
        for name in dirs + names:
            path = Path(base) / name
            if path.is_symlink() or getattr(path.lstat(), 'st_file_attributes', 0) & 0x400:
                raise Unsafe('I cannot play a project with redirected files.')
        for name in names:
            path = Path(base) / name
            rel = path.relative_to(root).as_posix()
            if name.startswith('.') or name.endswith(('.uid', '.meta')) or kind == 'unity' and rel == 'Packages/packages-lock.json':
                continue
            if name.lower().endswith(('.dll', '.exe', '.pck', '.gdextension', '.so', '.wasm', '.gdc')) or ONLINE.search(rel):
                raise Unsafe('Use a local single-player project without plug-ins, anti-cheat or online play.')
            if not name.lower().endswith(CODE + ('.tscn', '.tres', '.godot', '.mesh', '.glb', '.css', '.png', '.webp', '.jpeg', '.jpg', '.svg', '.ogg', '.wav', '.ttf', '.woff2', '.json', '.inputactions', '.import')):
                continue
            if not path.is_file() or re.search(r'(?i)secret|credential|token|password', name):
                raise Unsafe('I cannot test a project with private configuration files.')
            if check and len(files) % 16 == 0:
                check()
            size += path.stat().st_size
            if size > 96_000_000 or len(files) >= 3500:
                raise Unsafe('Use a smaller standalone copy of this game.')
            data = path.read_bytes()
            if kind == 'godot' and name.endswith('.import'):
                for asset in re.findall(rb'path(?:[.]\w+)?="res://([.]godot/imported/[^"/\\:]+[.](?:ctex|fontdata|oggvorbisstr|sample|scn))"', data):
                    dest = root / asset.decode()
                    if not dest.exists():
                        continue
                    if dest.resolve() != dest or not dest.is_file():
                        raise Unsafe('I cannot load a redirected game asset.')
                    size += dest.stat().st_size
                    if size > 96_000_000:
                        raise Unsafe('Use a smaller standalone copy of this game.')
                    files[asset.decode()] = dest.read_bytes()
            if name.lower().endswith(CODE + ('.tscn', '.tres', '.godot', '.json', '.import')):
                text = data.decode('utf-8-sig')
                if ONLINE.search(text) or kind == 'godot' and name.endswith('.cs'):
                    raise Unsafe('I only play offline single-player projects. For Godot use GDScript.')
            files[rel] = data
    marker = {'web': 'index.html', 'godot': 'project.godot', 'unity': 'Packages/manifest.json'}[kind]
    if marker not in files or not any(n.endswith(CODE) for n in files):
        raise Unsafe('Open the saved game in its editor first.')
    if kind == 'godot':
        # A fresh project copy has no editor UID cache. Resolve its saved main scene from the scene header.
        if uid := re.search(rb'run/main_scene="(uid://[a-z0-9]+)"', files[marker]):
            scenes = [n for n, data in files.items() if n.endswith('.tscn') and uid[1] in data.partition(b'\n')[0]]
            if len(scenes) != 1 or '"' in scenes[0]:
                raise Unsafe('Save a single main scene in Godot first.')
            files[marker] = files[marker].replace(uid[1], b'res://' + scenes[0].encode())
    if kind == 'web' and not any(re.search(rb'(?i)<canvas|requestAnimationFrame|keydown|\bphaser\b', v) for n, v in files.items() if n.endswith(CODE)):
        raise Unsafe('I could not identify a browser game in this project.')
    return files


def raise_io(error):
    raise error


def fingerprint(files):
    digest = hashlib.sha256()
    for name in sorted(files):
        digest.update(name.encode() + b'\0' + hashlib.sha256(files[name]).digest())
    return digest.hexdigest()


ACTIONS = {'start': 'start|play|begin|accept', 'up': 'up|north|forward', 'down': 'down|south|back|backward',
           'right': 'right|east', 'left': 'left|west', 'jump': 'jump|leap|hop', 'fire': 'shoot|fire', 'attack': 'attack|strike',
           'interact': 'interact|use|open', 'damage': 'simulate_damage',
           'restart': 'restart|retry|respawn|reset', 'menu': 'menu|pause', 'shop': 'shop|store', 'buy': 'buy|purchase'}
KEY = r'Key[A-Z]|Arrow(?:Left|Right|Up|Down)|Space|Enter|Escape|[a-z0-9]'


def action(name):
    name = re.sub(r'(?<=[a-z])(?=[A-Z])', '_', name).lower()
    return next((k for k, words in ACTIONS.items() if re.search(rf'(?:^|\W|_)(?:{words})(?:$|\W|_)', name)), None)


def controls(files):
    out = {}
    for name, data in files.items():
        if not name.endswith(CODE):
            continue
        text = data.decode('utf-8-sig')
        for m in re.finditer(rf'''(?i)\b(\w+)['"]?\s*[:=]\s*['"]({KEY})['"]''', text):
            if what := action(m[1]):
                out.setdefault(what, m[2])
        if re.search(r'\b(?:InputEventMouseMotion|mousemove|pointermove)\b', text):
            out['pointer'] = 'motion'
        if re.search(r'''keys\[['"]Space['"]\]''', text) and re.search(r'(?i)bullet|shoot|fire', text):
            out.setdefault('fire', 'Space')
        for line in text.splitlines():
            match = re.search(rf'''(?i)(?:\b(?:code|key)\s*===?\s*['"]|keys\[['"]|KeyCode\.|\bKEY_)({KEY})\b''', line)
            if match and (what := action(match[1]) or action(line)):
                out.setdefault(what, match[1])
    return out


def node(state, names):
    return next((n for n in state['nodes'] if 'x' in n and 'y' in n and re.search(names, n['name'], re.I)), None)


def player(state):
    return (node(state, r'^(player\d*|hero|avatar|character|protagonist)$')
            or next((n for n in state['nodes'] if n.get('type') in ('CharacterBody2D', 'CharacterBody3D')), None)
            or node(state, r'^(player|hero|avatar|character|protagonist)'))


def balance(state):
    for n in state['nodes']:
        if 'counter' in n and n['name'].lower() in ('coins', 'money', 'gold', 'balance', 'cash'):
            return n['counter']
    match = re.search(r'(?i)\b(?:coins?|cash|balance|gold)\s*[:=x]?\s*(-?\d+)\b', state['text'])
    return int(match[1]) if match else None


def dead(state):
    return bool(re.search(r'(?i)\b(?:game over|dead|you (?:died|lost)|defeat|try again)\b', state['text']))


def won(state):
    return bool(re.search(r'(?i)\b(?:you (?:win|won)|victory|level (?:complete|cleared)|finished|winner)\b', state['text']))


def level(state):
    m = re.search(r'(?i)\b(?:level|stage)\s*[:#]?\s*(\d+)\b', state['text'])
    return int(m[1]) if m else None


def detect(old, state, step, keys):
    """Report observations, not guesses about the designer's intent."""
    hits = {}
    if state['error'] and state['error'] != old.get('error'):
        phase = step['action'] if step['keys'] or 'click' in step or 'pointer' in step else 'a wait'
        hits['error'] = 'A script error appeared during ' + phase + ': ' + state['error'].splitlines()[0][:120]
    if step['action'] == 'idle' and re.search(r'(?i)\bloading\b', state['text']) and old['text'] == state['text']:
        hits['loading'] = 'The loading message was unchanged after 30 seconds standing still.'
    if step['action'] == 'restart' and (keys.get('restart') in step['keys'] or 'click' in step):
        control = 'clicking restart' if 'click' in step else 'pressing ' + keys['restart']
        seconds = step['frames'] / 60
        elapsed = f"{seconds:g} {'second' if seconds == 1 else 'seconds'}"
        if dead(old) and dead(state):
            hits['restart'] = f"Game over stayed up for {elapsed} after {control}."
        if won(old) and won(state) and old['text'] == state['text']:
            hits['restart'] = f"The win screen stayed up for {elapsed} after {control}."
    a, b = balance(old), balance(state)
    if b is not None and a is not None:
        if step['action'] == 'place purchase' and b > a and re.search(r'\b(?:bought|purchased)\b', state['text'], re.I):
            hits['shop'] = f"A purchase increased the balance from {a} to {b}."
        if a >= 0 > b and step['action'] == 'buy':
            hits['shop'] = f'The shop took the balance from {a} to {b}.'
        if b - a > 1 and re.search(r'(?i)\b(?:coin|token|pickup)\s*[:=]?\s*\+1\b', old['text']):
            coins = lambda s: {n['name'] for n in s['nodes'] if re.search('coin|token|pickup', n['name'], re.I)}
            if len(coins(old) - coins(state)) == 1:
                hits['coin'] = f'One +1 pickup disappeared but coins went from {a} to {b}.'
    p = player(state)
    if p and 'clip' in p and step['action'] == 'edge' and not dead(state):
        left, right = p['clip']
        if p['x'] + p['w'] <= left or p['x'] >= right:
            hits['edge'] = f"Repeated {step['keys'][0]} presses moved the player completely outside the visible game."
    if step['action'] == 'forward' and 'forward' in old:
        previous = player(old)
        if p and previous and 'z' in p and 'z' in previous and p['name'] == previous['name']:
            dx, dz = p['x'] - previous['x'], p['z'] - previous['z']
            fx, fz = old['forward']
            if dx * fx + dz * fz < -.1:
                hits['forward'] = f"Pressing {step['keys'][0]} for forward moved the player back relative to the camera, by {dx:g}, {dz:g} in X and Z."
    shot, now = node(old, '^projectile$'), node(state, '^projectile$')
    if (shot and now and shot.get('dy') and shot['dy'] == now.get('dy')
            and shot['y'] == now['y'] and abs(shot['x'] - now['x']) >= 1):
        hits['shot'] = f"The shot had vertical speed {shot['dy']:g} but moved sideways at y={shot['y']:g}."
    if any(n.get('invalid') for n in state['nodes']):
        hits['position'] = 'The moving block had a NaN coordinate.'
    if step['action'] in ('probe', 'move') and step['keys'] and not dead(state) and not won(state):
        direction = step.get('direction', 'right')
        a = player(old) or node(old, r'^(left|paddle)$')
        p2 = p or node(state, r'^(left|paddle)$')
        if a and p2 and a['name'] == p2['name'] and 'z' not in a:
            axis = 'x' if direction in ('right', 'left') else 'y'
            coord = 'world_' + axis if 'world_' + axis in a else axis
            delta = p2.get(coord, a[coord]) - a[coord]
            if delta * (1 if direction in ('right', 'down') else -1) <= -1:
                hits['direction'] = f"Pressing {step['keys'][0]} for {direction} moved {a['name']} the other way, {axis} {a[coord]:g} to {p2[coord]:g}."
    if step['action'] == 'probe':
        # On a sliding puzzle a single arrow can only exchange the blank with a neighbour.
        blank = node(old, r'\btile\b.*\bempty\b')
        after = node(state, r'\btile\b.*\bempty\b')
        if blank and after and 'w' in blank:
            dx, dy = abs(after['x'] - blank['x']), abs(after['y'] - blank['y'])
            direction = step['direction']
            if (dx and dy or dx > 2 * blank['w'] or dy > 2 * blank['h']
                    or dx and direction in ('up', 'down') or dy and direction in ('right', 'left')):
                hits['direction'] = f"One {direction} press moved the empty tile by {dx:g}, {dy:g}."
    if re.search(r'\b(?:NaN|undefined)\b', state['text']) and not re.search(r'\b(?:NaN|undefined)\b', old['text']):
        hits['number'] = 'The display showed a missing value after ' + step['action'] + '.'
    floor = node(state, r'^(floor|ground|platform)\d*$')
    if p and floor and floor.get('w', 0) > 0 and floor['x'] < p['x'] < floor['x'] + floor['w'] and p['y'] > floor['y'] + max(10, floor.get('h', 0)):
        hits['floor'] = f"The player went below the floor at x={round(p['x'])}, y={round(p['y'])}."
    return hits


HINT = {'loading': 'load', 'coin': r'(?:coins?|balance|cash|gold)\s*(?:\+|=)',
        'restart': r'restart|retry|reset|respawn', 'floor': r'floor|gravity|ground|fall|\by\s*>=', 'jump': 'jump|barrier|wall', 'error': 'error|throw'}


HINT.update(direction=r'get_axis|get_action_strength|Arrow(?:Left|Right|Up|Down)|move_(?:left|right|up|down)|velocity\.x\s*[-+]=',
            edge=r'Arrow(?:Left|Right)|playerX\s*[-+]=',
            shop=r'(?:coins?|cash|balance|gold|money)\s*[-+]=',
            number=r'textContent|innerText|\.text\s*=',
            change=r'position|velocity|player|\.x\s*[-+]?=|\.y\s*[-+]?=|score|money|health|level',
            forward=r'\.z\s*=.*(?:input|get_axis)', shot=r'\.[xy]\s*[-+]?=.*\.dy\b',
            position=r'\.[xy]\s*[-+]?=.*(?:speed|direction)')

def location(files, kind, error):
    error = error.replace('https://game.invalid/:', '/index.html:')
    for name, data in files.items():
        if name.endswith(CODE) and (m := re.search(r'(?:^|/)' + re.escape(name) + r':(\d+)', error)):
            return f'{name}:{m[1]}'
    best, rank = 'not located', 0
    for name, data in files.items():
        if not name.endswith(CODE):
            continue
        for i, row in enumerate(data.decode('utf-8-sig').splitlines(), 1):
            if not re.search(HINT[kind], row, re.I):
                continue
            score = 1 + bool(re.search(r'\b(?:if|elif|case)\b', row))
            if kind == 'shop' and re.search(r'\b(?:cost|price)\b', row, re.I):
                score += 3
            if kind == 'direction' and re.search(r'velocity\.x\s*[-+]=', row):
                score += 2
            if kind == 'change' and re.search(r'\.[xyz]\s*[-+]?=|get_axis\(', row):
                score += 3
            if (kind == 'coin' and re.search(r'\+=|\+\+', row) or kind == 'shop' and '-=' in row
                    or kind == 'floor' and re.search(r'\by\s*>=', row)
                    or kind == 'restart' and re.search(r'\b(?:key|code|is_action_\w+)\b', row)
                    or kind == 'error' and re.search(r'\bthrow\b', row)):
                score += 2
            if score > rank:
                best, rank = f'{name}:{i}', score
    return best


def repeated(first, second):
    return [key for key, value in first.items() if second.get(key) == value]


def itinerary(state, keys, target):
    """Each yield is one bounded chord/click and its duration at 60 Hz. No planner in the control loop."""
    def center(n):
        return [round(n[c] + n[d] / 2) for c, d in [('x', 'w'), ('y', 'h')]]

    def command(what, frames=6, *held):
        names = (what, *held)
        step = dict(action=what, frames=frames, keys=list(dict.fromkeys(keys[n] for n in names if n in keys)))
        if 'MouseLeft' in step['keys']:
            step['keys'].remove('MouseLeft')
            step['click'] = [state['width'] // 2, state['height'] // 2]
            return step
        if not step['keys'] and what in ACTIONS:
            button = next((n for n in state['nodes'] if n.get('button') and action(n['button']) == what), None)
            if button:
                step['click'] = center(button)
        return step

    yield command('start', 24)
    if not re.search(r'(?i)\bloading\b', state['text']):
        if 'up' in keys and 'forward' in state and 'z' in (player(state) or {}):
            yield command('forward', 15, 'up')
            yield command('release', 20)
        if 'pointer' in keys:
            for x, y in ((.5, .5), (.75, .25), (.25, .75)):
                yield dict(command('aim', 12), pointer=[round(state.get('width', 800)*x), round(state.get('height', 600)*y)])
        platform = 'jump' in keys and 'right' in keys
        if platform:
            yield command('move', 4, 'right')
        else:
            canvas = next((n for n in state['nodes'] if n.get('tag') == 'canvas'), None)
            if canvas and not keys:
                yield command('wait', 36)
                yield dict(command('place', 30), click=center(canvas))
                yield dict(command('place', 30), click=center(canvas))
            for direction in ('right', 'down', 'left', 'up'):
                if direction in keys and not dead(state):
                    yield dict(command('probe', 12, direction), direction=direction)
                    yield command('release', 12)
            if 'left' in keys and 'clip' in (player(state) or {}):
                for _ in range(12):
                    if dead(state) or won(state):
                        break
                    yield command('edge', 2, 'left')
                    yield command('release', 1)
            if 'right' in keys:
                for _ in range(10):
                    if dead(state) or won(state):
                        break
                    yield command('right', 5, 'fire')
                    yield command('release', 2)
        for attempt in range(3 if platform else 0):
            if attempt:
                yield command('restart', 60)
                if dead(state):
                    break
            last_jump = -40
            for tick in range(0, 300, 5):
                if dead(state) or won(state) or (target and (level(state) or 0) > target):
                    break
                p = player(state)
                obstacle = node(state, r'wall|barrier|spike|pit|gap|hazard|enemy|fence|block')
                near = p and obstacle and -5 <= obstacle['x'] - p['x'] <= (32, 19, 49)[attempt]
                if tick - last_jump >= 35 and (near or (not p or not obstacle) and tick % 40 == 10):
                    yield command('jump', 5, 'right')
                    last_jump = tick
                else:
                    yield command('right', 5)
            if won(state) or target and (level(state) or 0) > target:
                break
        yield command('release', 2)
        for name in ('up', 'down', 'fire', 'attack', 'interact', 'damage'):
            if name in keys:
                yield command(name, 15)
        yield command('restart', 60)
        yield command('lose', 150, 'right')
        if not dead(state):
            yield command('lose', 120, 'left')
        yield command('restart', 60)
        yield command('menu')
        yield command('release', 3)
        yield command('menu')
        yield command('shop')
        for _ in range(3):
            purchase = command('buy')
            yield purchase
            if 'click' in purchase:
                target_cell = node(state, r'\b(?:cell|tile)\b.*\bempty\b')
                if target_cell and 'w' in target_cell:
                    yield dict(command('place purchase'), click=center(target_cell))
            yield command('release', 2)
        yield command('shop')
        # Try a tool, then its target, rather than cycling toolbar buttons only.
        for tool in ('plant', 'water', 'harvest', 'upgrade', 'feed', 'collect', 'sell', 'shuffle'):
            button = next((n for n in state['nodes'] if n.get('button') and re.search(rf'\b{tool}\b', n['button'], re.I)), None)
            if button:
                yield dict(command(tool), click=center(button))
                cell = node(state, r'\b(?:cell|tile)\b')
                if cell and 'w' in cell:
                    yield dict(command('select'), click=center(cell))
        yield command('left', 90)
        yield command('opposites', 10, 'right', 'left', 'jump')
        yield command('corner', 12, 'left', 'jump')
    yield command('idle', 1800)


def readings(state):
    """Only game coordinates and counters, not a second copy of the scene or its scripts."""
    values = {}
    hero = player(state)
    for n in state['nodes']:
        if hero is n or re.fullmatch('ball|paddle|left|right|block', n['name'], re.I):
            name = 'player' if n is hero else n['name']
            for axis in 'xyz':
                if axis in n:
                    values.setdefault(name + ' ' + axis, round(n.get('world_' + axis, n[axis]), 2))
        if 'counter' in n:
            values[n['name']] = n['counter']
    for key, value in re.findall(r'(?i)\b(score|coins?|health|level|blocks|lives|gold)\s*[:=]\s*(-?\d+)\b', state['text']):
        values[key] = int(value)
    return values


def difference(previous, now, step):
    for key, then in previous.items():
        if key in now and abs(now[key] - then) >= .1:
            return (f"After {step['action']}, {key} was {now[key]:g}, versus {then:g} with the same inputs last time. "
                    "I can't tell if the change was intended.")


def tour(game, files, folder, target, tape, check, baseline=None):
    from PIL import Image
    state = game.start()
    keys = controls(files)
    keys.update(game.keys)
    hits, events, deaths, tries, ticks, peak, route_ticks = {}, [], [], 0, 0, 0, 0
    evidence = {}
    samples = []
    start = time.monotonic()
    initial_error = state['error']
    moved = False
    door = False
    current = dict(state)
    launch, highest, jumps, finished = None, None, 0, None
    for i, step in enumerate(tape or itinerary(current, keys, target)):
        check()
        old = state
        if step['action'] == 'idle' and re.search(r'(?i)\bloading\b', old['text']):
            path = folder / 'loading-before.png'
            game.picture(path, old)
            with Image.open(path) as image:
                before = image.resize((32, 18)).convert('RGB').tobytes()
        state = game.step(step)
        current.update(state)
        events.append(step)
        ticks += step['frames']
        found = detect(old, state, step, keys)
        sample = readings(state)
        samples.append(sample)
        if baseline and not found and not evidence and not initial_error and not state['error']:
            if change := difference(baseline[i], sample, step):
                found['change'] = change
        if i == 0 and initial_error:
            state['error'] = initial_error
            found['error'] = 'A script error appeared at start: ' + initial_error.splitlines()[0][:120]
        door |= node(state, r'door|gate') is not None
        if step['action'] in ('move', 'right', 'jump', 'probe', 'aim', 'place', 'forward'):
            a, b = player(old), player(state)
            if a and b:
                moved |= any(a.get(k) != b.get(k) for k in ('x', 'y', 'z', 'world_x', 'world_y'))
            if step['keys'] or 'click' in step or 'pointer' in step:
                route_ticks += step['frames']
                if not tries or (events[-2]['action'] == 'restart' and (events[-2]['keys'] or 'click' in events[-2])):
                    tries += 1
            p, wall = player(state), node(state, 'wall|barrier|fence')
            if p and wall and wall.get('h') and -5 <= wall['x'] - p['x'] <= 50:
                if step['action'] == 'jump':
                    launch = player(old)
                    highest = launch and launch['y']
                if launch:
                    highest = min(highest, p['y'])
                    if p['y'] >= launch['y'] and highest < launch['y'] and abs(wall['x'] - p['x']) <= 8:
                        jumps += 1
                        if jumps >= 2 and highest + p.get('h', 0) > wall['y']:
                            found['jump'] = f"Two jumps stopped at x={round(p['x'])}, below the top of the {round(wall['h'])}-pixel wall."
                        launch = None
            else:
                launch = None
            if dead(state) and not dead(old):
                pos = player(state) or player(old) or {}
                deaths.append([pos.get('x'), pos.get('y')])
            peak = max(peak, level(state) or 0)
        for kind, text in found.items():
            if kind in evidence:
                continue
            path = folder / f'{kind}.png'
            game.picture(path, state)
            if not path.is_file():
                continue
            with Image.open(path) as image:
                if kind != 'error' and all(lo == hi for lo, hi in image.convert('RGB').getextrema()):
                    continue
                # Don't assert an unchanged loading screen if the actual pictures show progress.
                if kind == 'loading' and image.resize((32, 18)).convert('RGB').tobytes() != before:
                    continue
            hits[i, kind] = (text, state['error'][:500] if kind == 'error' else '')
            evidence[kind] = dict(observed=text, picture=path.name, error=state['error'][:500] or 'none printed',
                                  likely=location(files, kind, state['error'] if kind == 'error' else ''), through=i + 1)
        if state.get('halted'):
            break
        if step['action'] in ('move', 'right', 'jump', 'probe', 'aim', 'place', 'forward') and (step['keys'] or 'click' in step or 'pointer' in step):
            if won(state) and not won(old):
                finished = level(state) or 'unlabelled'
            elif target and level(old) == target and peak > target:
                finished = target
    if state.get('halted'):
        blocked = "I stopped when the game update failed."
    elif not tries:
        blocked = "I couldn't find movement controls."
    elif door:
        blocked = "I couldn't find out how to get past the door."
    elif not moved and player(state):
        blocked = "I couldn't get the player moving."
    elif node(state, r'goal|finish|exit'):
        blocked = "I couldn't find a route to the goal."
    else:
        blocked = "I couldn't tell how to finish this game."
    return dict(events=events, keys=keys, hits=hits, evidence=evidence, samples=samples, attempts=tries, deaths=deaths,
                level=peak, blocked=None if finished else blocked,
                finished=finished, seconds=round(ticks / 60, 2), route_seconds=round(route_ticks / 60, 2),
                wall=round(time.monotonic() - start, 3))


def run(factory, files, folder, check, target=None, tape=None, compare=None):
    attempts = []
    if compare:
        tape, target = compare['events'], compare['target']
    for name in ('first', 'repeat'):
        check()
        dest = folder / name
        dest.mkdir(parents=True)
        with factory() as game:
            result = tour(game, files, dest, target, tape, check, compare and compare['samples'])
        attempts.append(result)
        tape = result['events']
    first, second = attempts
    common = repeated(first.pop('hits'), second.pop('hits'))
    for i, a in enumerate(first['samples']):
        b = second['samples'][i] if i < len(second['samples']) else {}
        first['samples'][i] = {k: v for k, v in a.items() if b.get(k) == v}
    if compare:
        first['compared_to'] = compare['project']
    evidence = first.pop('evidence')
    first['findings'] = {kind: evidence[kind] for _, kind in common}
    for path in folder.glob('*/*.png'):
        if path.stem.removesuffix('-before') not in first['findings']:
            path.unlink()
    if first['finished'] != second['finished']:
        first['finished'] = None
        first['blocked'] = "I couldn't repeat the finish."
    first['target'] = target
    first['project'] = fingerprint(files)
    check()
    (folder / 'report.json').write_text(json.dumps(first, indent=2), 'utf-8')
    return first


def summary(report):
    hits = report['findings']
    count = len(hits)
    findings = (['', 'One thing', 'Two things', 'Three things'][count] if count <= 3 else f'{count} things')
    said = findings + ': ' + ' '.join(h['observed'] for h in list(hits.values())[:3]) if count else 'I found no repeatable fault.'
    target = report['target']
    if target:
        said += f' I {"beat" if report["finished"] == target else "did not verify beating"} level {target}.'
    if report.get('blocked'):
        said += ' ' + report['blocked']
    if report['attempts']:
        tries = report['attempts']
        said += f" {tries} {'try' if tries == 1 else 'tries'}, {report['route_seconds']:g} game seconds toward the goal."
    if report['deaths']:
        n = len(report['deaths'])
        x, y = report['deaths'][-1]
        said += f" {n} {'death' if n == 1 else 'deaths'}"
        said += f", last at {x:g}, {y:g}." if x is not None and y is not None else '.'
    return said + (' Say “fix what you found” to review a fix.' if count else '')
