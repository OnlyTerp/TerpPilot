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
    if words in ('replay the playtest', 'repeat the playtest', 'replay the game test'):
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
            if not name.lower().endswith(CODE + ('.tscn', '.tres', '.godot', '.css', '.png', '.webp', '.jpeg', '.jpg', '.svg', '.ogg', '.wav', '.ttf', '.woff2', '.json', '.inputactions', '.import')):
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
                for asset in re.findall(rb'path(?:[.]\w+)?="res://([.]godot/imported/[^"/\\:]+[.](?:ctex|fontdata|oggvorbisstr|sample))"', data):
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


ACTIONS = {'start': 'start|play|begin|accept', 'right': 'right|east', 'left': 'left|west', 'jump': 'jump|leap|hop|up',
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
        for line in text.splitlines():
            match = re.search(rf'''(?i)(?:\b(?:code|key)\s*===?\s*['"]|keys\[['"]|KeyCode\.|\bKEY_)({KEY})\b''', line)
            if match and (what := action(line)):
                out.setdefault(what, match[1])
    return out


def node(state, names):
    return next((n for n in state['nodes'] if 'x' in n and 'y' in n and re.search(names, n['name'], re.I)), None)


def player(state):
    return node(state, r'player|hero|avatar|character|protagonist')


def balance(state):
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
        hits['error'] = 'A script error appeared during ' + step['action'] + ': ' + state['error'].splitlines()[0][:120]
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
        if a >= 0 > b and step['action'] == 'buy':
            hits['shop'] = f'The shop took the balance from {a} to {b}.'
        if b - a > 1 and re.search(r'(?i)\b(?:coin|token|pickup)\s*[:=]?\s*\+1\b', old['text']):
            coins = lambda s: {n['name'] for n in s['nodes'] if re.search('coin|token|pickup', n['name'], re.I)}
            if len(coins(old) - coins(state)) == 1:
                hits['coin'] = f'One +1 pickup disappeared but coins went from {a} to {b}.'
    p = player(state)
    floor = node(state, r'^(floor|ground|platform)\d*$')
    if p and floor and floor.get('w', 0) > 0 and floor['x'] < p['x'] < floor['x'] + floor['w'] and p['y'] > floor['y'] + max(10, floor.get('h', 0)):
        hits['floor'] = f"The player went below the floor at x={round(p['x'])}, y={round(p['y'])}."
    return hits


HINT = {'loading': 'load', 'coin': r'(?:coins?|balance|cash|gold)\s*(?:\+|=)', 'shop': r'(?:coins?|balance|cash|gold)\s*-',
        'restart': r'restart|retry|reset|respawn', 'floor': r'floor|gravity|ground|fall|\by\s*>=', 'jump': 'jump|barrier|wall', 'error': 'error|throw'}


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
    def command(what, frames=6, *held):
        names = (what, *held)
        step = dict(action=what, frames=frames, keys=list(dict.fromkeys(keys[n] for n in names if n in keys)))
        if not step['keys'] and what in ACTIONS:
            button = next((n for n in state['nodes'] if n.get('button') and action(n['button']) == what), None)
            if button:
                step['click'] = [round(button[c] + button[d] / 2) for c, d in [('x', 'w'), ('y', 'h')]]
        return step

    yield command('start', 24)
    if not re.search(r'(?i)\bloading\b', state['text']):
        yield command('move', 4, 'right')
        for attempt in range(3):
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
            yield command('buy')
            yield command('release', 2)
        yield command('shop')
        yield command('left', 90)
        yield command('opposites', 10, 'right', 'left', 'jump')
        yield command('corner', 12, 'left', 'jump')
    yield command('idle', 1800)


def tour(game, files, folder, target, tape, check):
    from PIL import Image
    state = game.start()
    keys = controls(files)
    keys.update(game.keys)
    hits, events, deaths, tries, ticks, peak, route_ticks = {}, [], [], 0, 0, 0, 0
    evidence = {}
    start = time.monotonic()
    initial_error = state['error']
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
        if i == 0 and initial_error:
            state['error'] = initial_error
            found['error'] = 'A script error appeared at start: ' + initial_error.splitlines()[0][:120]
        if step['action'] in ('move', 'right', 'jump'):
            if step['keys'] or 'click' in step:
                route_ticks += step['frames']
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
            if 'right' in keys and (i == 1 or events[-2]['action'] == 'restart'):
                tries += 1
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
                if all(lo == hi for lo, hi in image.convert('RGB').getextrema()):
                    continue
                # Don't assert an unchanged loading screen if the actual pictures show progress.
                if kind == 'loading' and image.resize((32, 18)).convert('RGB').tobytes() != before:
                    continue
            hits[i, kind] = (text, state['error'][:500] if kind == 'error' else '')
            evidence[kind] = dict(observed=text, picture=path.name, error=state['error'][:500] or 'none printed',
                                  likely=location(files, kind, state['error'] if kind == 'error' else ''), through=i + 1)
        if step['action'] in ('move', 'right', 'jump') and (step['keys'] or 'click' in step):
            if won(state) and not won(old):
                finished = level(state) or 'unlabelled'
            elif target and level(old) == target and peak > target:
                finished = target
    return dict(events=events, keys=keys, hits=hits, evidence=evidence, attempts=tries, deaths=deaths, level=peak,
                finished=finished, seconds=round(ticks / 60, 2), route_seconds=round(route_ticks / 60, 2),
                wall=round(time.monotonic() - start, 3))


def run(factory, files, folder, check, target=None, tape=None):
    attempts = []
    for name in ('first', 'repeat'):
        check()
        dest = folder / name
        dest.mkdir(parents=True)
        with factory() as game:
            result = tour(game, files, dest, target, tape, check)
        attempts.append(result)
        tape = result['events']
    first, second = attempts
    common = repeated(first.pop('hits'), second.pop('hits'))
    evidence = first.pop('evidence')
    first['findings'] = {kind: evidence[kind] for _, kind in common}
    for path in folder.glob('*/*.png'):
        if path.stem.removesuffix('-before') not in first['findings']:
            path.unlink()
    if first['finished'] != second['finished']:
        first['finished'] = None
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
    elif not report['finished']:
        said += ' I did not verify a finish.'
    if report['attempts']:
        tries = report['attempts']
        said += f" {tries} {'try' if tries == 1 else 'tries'}, {report['route_seconds']:g} game seconds toward the goal."
    else:
        said += ' I could not start a movement attempt.'
    if report['deaths']:
        n = len(report['deaths'])
        x, y = report['deaths'][-1]
        said += f" {n} {'death' if n == 1 else 'deaths'}"
        said += f", last at {x:g}, {y:g}." if x is not None and y is not None else '.'
    return said + (' Say “fix what you found” to review a fix.' if count else '')
