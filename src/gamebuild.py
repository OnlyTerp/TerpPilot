"""Build reversible playable scenes. Only our own resources run, in a fresh Godot project.

Each stage inherits the scene that passed before it. The driver, logs and pictures
stay in the test project. No plugin, user project settings, autoloads or model code.
"""
from dataclasses import dataclass, replace
from pathlib import Path
import json
import os
import secrets
import subprocess
import tempfile
import time

import door
import gamewish
import pc
import privacy
import reflex
import undo

ART = Path(__file__).with_name('godot') / 'sunpost'
PROJECT = '''config_version=5
[application]
config/name="Sunpost rehearsal"
[display]
window/size/viewport_width=960
window/size/viewport_height=540
window/size/window_width_override=640
window/size/window_height_override=360
window/vsync/vsync_mode=0
[rendering]
renderer/rendering_method="gl_compatibility"
'''


class Spoken(dict):
    """A planner step, even a verbatim copy, cannot start a build."""


def target(editor, window):
    return editor.pid, editor.folder, editor.exe, window.at.get('window_id')


def spoken(owner, text, window):
    recent = getattr(owner, 'game', None)
    previous = recent[2] if recent and recent[1][0] == window.at.get('pid') and time.monotonic() - recent[0] < 600 else None
    wish = gamewish.request(text, previous)
    if not wish or not (editor := owner.at(window)) or editor.engine != 'godot' or editor.pid != window.at.get('pid'):
        return
    if previous and target(editor, window) != recent[1]:
        wish = gamewish.request(text)
        if not wish:
            return
    step = Spoken(do='engine', act='build', more=True)
    step.where, step.text, step.wish = target(editor, window), reflex.smooth(text), wish
    return step


@dataclass(frozen=True)
class Layout:
    gap: int = 60
    rise: int = 16
    travel: int = 42

    def repair(self, part, reason):
        if part == 'course' and reason == 'fall':
            return replace(self, gap=self.gap - 15, rise=self.rise // 2)
        if part == 'patrol' and reason == 'hit':
            return replace(self, travel=self.travel // 2)


def scene(files, name, scripts, body):
    resources = []
    for key, path in scripts.items():
        kind = 'Script' if path.endswith('.gd') else 'PackedScene'
        resources.append(f'[ext_resource type="{kind}" path="res://{path}" id="{key}"]')
    files[name + '.tscn'] = '\n'.join(['[gd_scene format=3]', '', *resources, '', body.strip(), ''])


def landscape(game, layout, level):
    """Normal editable Godot bodies and pickup markers. Coordinates are in game pixels."""
    rows = ['[node name="Level" type="Node2D"]', '[node name="Ground" type="Node2D" parent="."]',
            '[node name="Pickups" type="Node2D" parent="."]']
    count = game.platforms
    for i in range(count):
        x = 180 + i * (360 + layout.gap + 5 * (level - 1))
        y = 390 - ((i * level + level - 1) % 3) * layout.rise
        if game.high:
            y = 408 if i == 0 else 280 - ((i - 1) % 3) * layout.rise
        kind = 'Lift' if game.moving and i % 2 else 'Platform'
        rows.extend([f'[node name="Island{i + 1}" parent="Ground" instance=ExtResource("{kind}")]',
                     f'position = Vector2({x}, {y})'])
        for n in range(i, game.coins, count):
            rows.extend([f'[node name="{game.pickup.title()}{n + 1}" parent="Pickups" instance=ExtResource("Pickup")]',
                         f'position = Vector2({x - 110 + 32 * (n // count)}, {y - 29})', f'metadata/island = {i}'])
    return '\n'.join(rows)


def resources(game, part, folder, parent, layout):
    files, refs = {}, {}

    def script(key, name):
        files[name] = (ART / name).read_text('utf-8')
        # Godot 4.4+ otherwise adds sidecars the first time it scans, invalidating file undo.
        files[name + '.uid'] = 'uid://b' + ''.join(secrets.choice('abcdefghijklmnopqrstuvwxy01234567') for _ in range(11)) + '\n'
        refs[key] = f'{folder}/{name}'

    if part == 'course':
        script('game', 'game.gd')
        script('art', 'art.gd')
        script('hero', 'hero.gd')
        trail = game.mode in ('trail', 'runner')
        maze = game.mode in ('maze', 'cave')
        level_refs, components, exports = {}, [], []

        def block(name, body, *uses):
            scene(files, name, {key: refs[key] for key in uses}, body)
            refs[name] = f'{folder}/{name}.tscn'

        def instance(key, parent='.', name=None):
            components.append(f'[node name="{name or key}" parent="{parent}" instance=ExtResource("{key}")]')

        if trail:
            depth = 48 if game.floating else 220
            for key, kind in [('Platform', 'StaticBody2D'), ('Lift', 'AnimatableBody2D')]:
                if key == 'Lift' and not game.moving:
                    continue
                block(key, f'''[sub_resource type="RectangleShape2D" id="ledge"]
size = Vector2(360, {depth})
[node name="{key}" type="{kind}"]
[node name="Shape" type="CollisionShape2D" parent="."]
position = Vector2(0, {depth // 2})
shape = SubResource("ledge")''')
                level_refs[key] = refs.pop(key)
        if trail or maze:
            script('feature', 'feature.gd')
            for key, enabled in [('Pickup', game.coins), ('Door' if game.door else 'Exit', True),
                                 ('Checkpoint', game.checkpoint), ('Spikes', game.spikes),
                                 ('Shop', game.shop), ('Guide', game.dialogue)]:
                if not enabled:
                    continue
                label = game.pickup.title() if key == 'Pickup' else key
                block(label, f'[node name="{label}" type="Node2D"]\nscript = ExtResource("feature")\nkind = "{label}"', 'feature')
                if key == 'Pickup' and trail:
                    level_refs[key] = refs.pop(label)
                else:
                    prop = 'goal' if key in ('Door', 'Exit') else key.lower()
                    exports.append(f'{prop}_scene = ExtResource("{label}")')
        if not trail:
            first = game.mode == 'first_person'
            script('arena', 'first.gd' if first else 'board.gd' if game.mode in gamewish.BOARDS else 'arcade.gd')
            arena = 'FirstPerson' if first else 'TopDown' if maze else 'Spawner' if game.mode in ('range', 'rain', 'space', 'dodge') else game.mode.title()
            body = f'[node name="{arena}" type="Node2D"]\nscript = ExtResource("arena")'
            if first:
                body += '\n[node name="Court" type="Node3D" parent="."]\n[node name="Walker" type="CharacterBody3D" parent="."]\n[node name="Eyes" type="Camera3D" parent="Walker"]\ncurrent = true'
            if game.mode in ('range', 'space'):
                block('Projectile', '[node name="Projectile" type="Line2D"]\npoints = PackedVector2Array(0, 0, 0, 14)\nwidth = 6.0\ndefault_color = Color(1, 0.827, 0.373, 1)\nvisible = false')
                body += '\n[node name="Projectile" parent="." instance=ExtResource("Projectile")]'
            block(arena, body, 'arena', *(['Projectile'] if 'Projectile' in refs else []))
            instance(arena, name='Arcade')
            components.append('z_index = -1')
        levels = []
        for level in range(1, game.levels + 1):
            name = f'Level{level}'
            geometry = landscape(game, layout, level) if trail else '[node name="Arena" type="Node2D"]'
            scene(files, name, level_refs, geometry)
            refs[name] = f'{folder}/{name}.tscn'
            levels.append(f'ExtResource("{name}")')
        fields = {k: v for k, v in vars(game).items() if k not in ('guards', 'edge', 'slime', 'bat', 'speed', 'stomp',
                                                                   'chase', 'dwell', 'menu', 'tint', 'levels', 'platforms', 'pause', 'weapon')}
        exports.extend(f'{k} = {json.dumps(v)}' for k, v in fields.items())
        block('Player', '''[sub_resource type="RectangleShape2D" id="player"]
size = Vector2(24, 38)
[node name="Player" type="CharacterBody2D" groups=["sunpost_player"]]
script = ExtResource("hero")
[node name="Shape" type="CollisionShape2D" parent="."]
shape = SubResource("player")''', 'hero')
        instance('Player')
        block('FollowCamera', '[node name="Camera" type="Camera2D"]')
        instance('FollowCamera', name='Camera')
        block('Sky', '''[node name="Sky" type="CanvasLayer"]
layer = -1
[node name="Landscape" type="Node2D" parent="."]
script = ExtResource("art")''', 'art')
        instance('Sky')
        components.append('[node name="HUD" type="CanvasLayer" parent="."]')
        block('Overlay', '[node name="Score" type="Node2D"]\nscript = ExtResource("art")', 'art')
        instance('Overlay', 'HUD', 'Score')
        for key, enabled in [('Points', game.coins), ('Health', game.lives > 1 or game.shop), ('Dialogue', game.dialogue)]:
            if enabled:
                if 'status' not in refs:
                    script('status', 'status.gd')
                block(key, f'[node name="{key}" type="Node2D"]\nscript = ExtResource("status")', 'status')
                instance(key, 'HUD')
        if game.saving:
            script('progress', 'progress.gd')
            block('Save', f'[node name="Save" type="Node"]\nscript = ExtResource("progress")\nslot = "{secrets.token_hex(16)}"', 'progress')
            instance('Save')
        block('Pause', '''[node name="Pause" type="Node2D"]
[node name="Action" type="Button" parent="."]
[node name="Restart" type="Button" parent="."]
[node name="Title" type="Button" parent="."]
[node name="Leave" type="Button" parent="."]''')
        instance('Pause', 'HUD')
        body = '\n'.join(['[node name="Sunpost" type="Node2D" groups=["sunpost_game"]]', 'script = ExtResource("game")',
                          f'levels = Array[PackedScene]([{", ".join(levels)}])', *exports,
                          '[node name="World" type="Node2D" parent="."]', *components])
        refs = {key: path for key, path in refs.items() if f'ExtResource("{key}")' in body}
    else:
        child = part.title()
        script(part, part + '.gd')
        node = f'[node name="{child}" type="{"CanvasLayer" if part == "menu" else "Node2D"}"]\nscript = ExtResource("{part}")'
        if part == 'patrol':
            travel = 158 if game.edge else layout.travel
            node += f'\nslime = {json.dumps(game.slime)}'
            node += f'\nbat = {json.dumps(game.bat)}'
            node += f'\ndwell = {game.dwell}\nchase = {json.dumps(game.chase)}'
            for side, x in [('Left', -travel), ('Right', travel)]:
                node += f'\n[node name="{side}" type="Marker2D" parent="."]\nposition = Vector2({x}, 0)'
        scene(files, child, refs, node)
        refs = {'base': f'{parent}/{parent}.tscn', 'child': f'{folder}/{child}.tscn'}
        body = f'[node name="Sunpost" instance=ExtResource("base")]\n{part}_scene = ExtResource("child")'
        if part == 'patrol':
            body += f'\nguards = {game.guards}\nspeed = {game.speed}\nstomp = {json.dumps(game.stomp)}\ntint = "{game.tint}"'
    scene(files, folder, refs, body)
    return files


def picture(path, overlay, corridor=False):
    """Find the courier in the playfield or the heading in the centre, not the HUD."""
    from PIL import Image, ImageChops
    with Image.open(path) as frame:
        w, h = frame.size
        if w < 480 or h < 270:
            return
        area = (w // 3, h // 5, w * 2 // 3, h // 2) if overlay else (0, h // 7, w, h * 9 // 10)
        image = frame.crop(area).convert('RGB')
        fill = (25, 32, 52) if overlay else (35, 42, 62)
        colors = image.getcolors(16384)
        if not colors or sum(n for n, color in colors if color == fill) < 300:
            return
        target = (255, 211, 95) if overlay else (31, 229, 189)
        r, g, b = (channel.point(lambda x: 255 if abs(x - c) <= 4 else 0)
                   for channel, c in zip(image.split(), target))
        mask = ImageChops.darker(ImageChops.darker(r, g), b)
        if mask.histogram()[255] < (80 if overlay else 35):
            return
        if corridor:
            # Movement in first person is expansion of the gold lights, not movement of the hand.
            r, g, b = (channel.point(lambda x: 255 if abs(x - c) <= 4 else 0)
                       for channel, c in zip(image.split(), (255, 211, 95)))
            return ImageChops.darker(ImageChops.darker(r, g), b).getbbox()
        return mask.getbbox()


def inspect(root, game):
    try:
        evidence = json.loads((root / 'proof.json').read_text('utf-8'))
        if evidence.get('failed') in ('fall', 'hit'):
            return evidence['failed']
        need = {'death', 'retry', 'finish', 'restart'}
        if game.guards:
            need.update(('patrol', 'contact'))
            if game.dwell:
                need.add('wait')
            if game.chase:
                need.add('chase')
        if game.mode == 'bounce':
            need.add('drag')
        if game.menu:
            need.update(('menu', 'settings', 'credits', 'play', 'return', 'loss menu'))
            if game.prompt:
                need.add('prompt')
            if game.best:
                need.add('high score')
        if game.menu and game.level_select:
            need.add('unlock')
        if game.stomp:
            need.add('stomp')
        need.update(('pause', 'resume click'))
        if game.checkpoint:
            need.add('checkpoint')
        if game.double:
            need.add('double')
        if game.spikes:
            need.add('spike')
        if game.dialogue:
            need.add('dialogue')
        if game.shop:
            need.add('purchase')
        if game.saving:
            need.add('restore')
        if game.unlock:
            need.add('unlock jump')
        if game.mode == 'first_person':
            need.add('first person')
        if (not need.issubset(evidence['events']) or evidence['levels'] != game.levels or
                evidence['score'] != game.coins * game.worth * game.levels or evidence.get('failed')):
            return 'play-through'
        corridor = game.mode == 'first_person'
        start = picture(root / 'start.png', False, corridor)
        if not start:
            return 'picture of start'
        motion = [picture(root / f'{label}.png', False, corridor) for label in ('jump', 'moving', 'next')]
        if not all(motion) or start == motion[1] or motion[0] == motion[-1]:
            return 'picture of movement'
        for label in ('pause', 'death', 'finish'):
            if not picture(root / f'{label}.png', True):
                return 'picture of ' + label
        if game.menu and not picture(root / 'menu.png', True):
            return 'picture of title screen'
    except (OSError, ValueError, KeyError, TypeError):
        return 'missing play evidence'
    return ''


def play(exe, root, folder, game, check):
    import playtest
    (root / 'project.godot').write_text(PROJECT, 'utf-8')
    (root / 'play.gd').write_bytes((ART / 'play.gd').read_bytes())
    line = [exe, '--path', str(root), '--audio-driver', 'Dummy', '--fixed-fps', '60', '--disable-vsync',
            '--position', '-20000,-20000', '--script', 'res://play.gd', '--', f'res://{folder}/{folder}.tscn']
    check()
    end = time.monotonic() + 30
    with (root / 'console.txt').open('wb') as log:
        with subprocess.Popen(line, shell=False, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                              cwd=root, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as child:
            try:
                while child.poll() is None:
                    check()
                    if time.monotonic() > end:
                        return 'Godot timed out'
                    time.sleep(.025)
            finally:
                if child.poll() is None:
                    child.kill()
    check()
    if playtest.godot_fault((root / 'console.txt').read_text('utf-8', errors='replace').splitlines()):
        return 'Godot script error'
    return 'Godot stopped' if child.returncode else inspect(root, game)


def write(folder, files):
    folder.mkdir()
    for name, text in files.items():
        with (folder / name).open('x', encoding='utf-8', newline='\n') as out:
            out.write(text)


def together(root, layers):
    for folder, files in layers.items():
        path = root / folder
        if path.resolve() != path or {f.name for f in path.iterdir()} != files.keys():
            return False
        for name, text in files.items():
            file = path / name
            if file.is_symlink() or not file.is_file() or file.read_bytes() != text.encode():
                return False
    return True


def deliver(root, name, files, current):
    # Create on the same volume. On Windows rename fails if someone has since taken the name.
    with tempfile.TemporaryDirectory(prefix='.sunpost-', dir=root) as temp:
        work = Path(temp) / name
        write(work, files)
        current()
        if os.path.lexists(root / name):
            raise pc.Trouble(f'{name} is already there; I left it alone')
        work.rename(root / name)


def build(owner, editor, step, window):
    host = owner.host
    if (not isinstance(step, Spoken) or host.terppilot.guest or host.by_phone or not host.order
            or reflex.smooth(host.goal) != step.text or not (host.order == host.goal or host.order.startswith(host.goal + ' user: '))):
        raise pc.Trouble('Ask directly with the Godot editor in front.')
    host.private()
    root = editor.folder
    project = root / 'project.godot'
    if root.resolve() != root or not project.is_file() or project.is_symlink():
        raise pc.Trouble('Open a local project in Godot 4 first.')
    stamp = project.stat()

    def check():
        if owner.halt or door.left():
            raise pc.Trouble('Stopped the build.')
        host.terppilot.check()

    def current():
        check()
        front = host.desktop.current()
        actual = owner.at(front)
        if (not actual or actual.engine != 'godot' or target(actual, front) != step.where or target(editor, window) != step.where
                or front.at.get('pid') != editor.pid or privacy.names.shut(step.where[-1]) or root.resolve() != root
                or not os.path.samestat(stamp, project.stat()) or project.stat().st_mtime_ns != stamp.st_mtime_ns):
            raise pc.Trouble('The Godot project or window changed. Bring the same project to the front.')

    current()
    game = step.wish.game
    if step.wish.missing:
        import gameblocks
        if privacy.secret(host.goal):
            raise pc.Trouble('The request may contain private material. Nothing built.')
        # No project contents, earlier conversations, generated code or model-authored actions.
        session = object()
        try:
            answer = host.brain('fast', whose=session).ask(gameblocks.prompt(host.goal), before=current)
        finally:
            host.forget(session, finished=True)
        current()
        try:
            game = gameblocks.compile_plan(answer['final'], host.goal)
        except (ValueError, KeyError, TypeError):
            raise pc.Trouble('I could not plan the whole game: ' + step.wish.missing + '. Nothing built.') from None
    stages = list(gamewish.parts(game))
    index = 1
    while True:
        base = 'Sunpost' + (str(index) if index > 1 else '')
        names = [base + (part.title() if part != 'course' else '') for part, _ in stages]
        if not any(os.path.lexists(root / name) for name in names):
            break
        index += 1
    owner.game = time.monotonic(), step.where, game
    show = editor.ready()
    if host.approve(f'Create and test new Godot scenes in {root}', game.describe() + '. New folders: ' + ', '.join(names) +
                    '. Play isolated copies in Godot. No existing scene or project setting changes.' +
                    (' Open the new scene.' if show else '')) is not True:
        raise pc.Declined('I left the project alone.')
    current()
    layers = {}
    last = ''
    for name, (part, stage) in zip(names, stages):
        check()
        host.say({'course': 'I’ll build the levels and play through them.', 'menu': 'I’ll wire up the menu and start the game from it.',
                  'patrol': 'I’ll add the patrol and test a collision.'}[part])
        layout = Layout()
        try:
            for attempt in range(3):
                files = resources(stage, part, name, last, layout)
                with tempfile.TemporaryDirectory(prefix='sunpost-') as tmp:
                    rehearsal = Path(tmp)
                    for folder, existing in layers.items():
                        write(rehearsal / folder, existing)
                    write(rehearsal / name, files)
                    reason = play(editor.exe, rehearsal, name, stage, check)
                if not reason:
                    break
                better = None if part == 'patrol' and stage.edge else layout.repair(part, reason)
                if not better or better == layout or attempt == 2:
                    raise pc.Trouble(f'could not prove {part}: {reason}')
                layout = better
            current()
            if not together(root, layers):
                raise pc.Trouble('an earlier part changed')
            deliver(root, name, files, current)
            layers[name] = files
            if not together(root, layers):
                raise pc.Trouble('the saved scenes changed')
            undo.made(host, root / name, f'the Sunpost {part}')
            last = name
        except (OSError, pc.Trouble) as exc:
            check()
            remaining = ', '.join(names[len(layers):]) or name
            raise pc.Trouble((f'Played through {last}. ' if last else '') + f'Not finished: {remaining}; {exc}.') from exc
    message = f'Finished and played through {game.levels} level' + ('s' if game.levels > 1 else '') + '.'
    if show and editor.ready():
        current()
        path = f'res://{last}/{last}.tscn'
        try:
            if editor.ask('scan', 25, lambda: owner.halt).get('over'):
                current()
                if together(root, layers) and editor.ask('open', still=lambda: owner.halt, path=path).get('scene') == path:
                    return message + ' Say “run this scene” to play.'
        except pc.Trouble:
            check()
    return message + f' Open {last}/{last}.tscn and press F6.'
