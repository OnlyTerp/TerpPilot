"""Content/Python/init_unreal.py. Loaded by Unreal's Python Editor Script Plugin, not by a packaged game."""
import json
import math
import os
import re
import time
import uuid
from pathlib import Path

import unreal as ue


def require(ok, why):
    if not ok:
        raise ValueError(why)


def name(s):
    require(re.fullmatch('[A-Za-z0-9]{1,64}', s) and not re.fullmatch('(?i)con|prn|aux|nul|com[0-9]|lpt[0-9]', s), 'Use a short name with letters and numbers.')
    return s


def matches(actual, wanted):
    return re.sub('[- _]', '', actual).lower() == wanted.lower()


def find_asset(wanted):
    hits = []
    for path in ue.EditorAssetLibrary.list_assets('/Game', recursive=True, include_folder=False):
        base = path.split('.')[0]
        if base.startswith('/Game/') and matches(base.rsplit('/', 1)[-1], wanted):
            hits.append(base)
    require(len(hits) == 1, 'I need one unique asset with that name in Content.')
    return hits[0]


def map_change(level, op, wanted):
    # load_level and new_level explicitly discard unsaved work. Check external actor packages too.
    utils = ue.EditorLoadingAndSavingUtils
    path = '/Game/' + name(wanted) if op == 'new' else find_asset(wanted)
    if op == 'new':
        require(not ue.EditorAssetLibrary.does_asset_exist(path), 'I will not replace a map.')
    require(not utils.get_dirty_map_packages() and not utils.get_dirty_content_packages(), 'Save the level and modified assets first.')
    ok = level.new_level(path) if op == 'new' else level.load_level(path)
    require(ok and level.get_current_level().get_path_name().split('.')[0] == path, 'I could not verify the new level.')
    return 'Open level: ' + path


def texture(r):
    require(r['field'] == 'srgb', 'Only sRGB is supported here.')
    path = find_asset(r['name'])
    asset = ue.EditorAssetLibrary.load_asset(path)
    require(isinstance(asset, ue.Texture2D), 'That is not a Texture2D.')
    if r['op'] == 'texture':
        require(r['value'] in (0, 1), 'Choose on or off.')
        asset.modify()
        asset.set_editor_property('srgb', bool(r['value']))
        require(asset.get_editor_property('srgb') == bool(r['value']), 'Check the texture in the editor.')
    return path + ' sRGB ' + ('on' if asset.get_editor_property('srgb') else 'off') + '. Save the asset in Unreal to keep changes.'


def property_of(actor, r):
    field = r['field']
    fields = {'intensity': (ue.LightComponent, 'intensity', 0, 1000000), 'attenuation': (ue.PointLightComponent, 'attenuation_radius', 1, 1000000),
              'fov': (ue.CameraComponent, 'field_of_view', 1, 179)}
    require(field in fields, 'Unsupported property.')
    kind, key, low, high = fields[field]
    components = actor.get_components_by_class(kind)
    require(len(components) == 1, 'I need exactly one matching component.')
    part = components[0]
    if r['op'] == 'set':
        require(low <= r['value'] <= high, 'That value is out of range.')
        part.modify()
        part.set_editor_property(key, float(r['value']))
        require(math.isclose(part.get_editor_property(key), r['value'], rel_tol=1e-5), 'Check the value in Details.')
    return f'{actor.get_actor_label()} {field}: {part.get_editor_property(key):g}'


def transform(actor, r):
    field = r['field']
    require(field in ('position', 'offset', 'scale', 'rotation'), 'Unsupported transform.')
    def read():
        if field == 'rotation':
            v = actor.get_actor_rotation()
            return v.roll, v.pitch, v.yaw
        v = actor.get_actor_scale3d() if field == 'scale' else actor.get_actor_location()
        return v.x, v.y, v.z
    if r['op'] == 'transform':
        values = tuple(float(r[key]) for key in 'xyz')
        if field == 'offset':
            values = tuple(a + b for a, b in zip(read(), values))
        require(all(abs(n) <= 1000000 for n in values), 'Invalid coordinates.')
        actor.modify()
        if field == 'rotation':
            actor.set_actor_rotation(ue.Rotator(roll=values[0], pitch=values[1], yaw=values[2]), False)
        elif field == 'scale':
            actor.set_actor_scale3d(ue.Vector(*values))
        else:
            actor.set_actor_location(ue.Vector(*values), False, False)
        require(all(math.isclose(a, b, abs_tol=.001) for a, b in zip(read(), values)), 'Check the transform in Details.')
    return f'{actor.get_actor_label()} {field}: ' + ', '.join(f'{n:g}' for n in read())


def apply(r):
    level = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
    op = r['op']
    if op == 'status':
        return 'Playing.' if level.is_in_play_in_editor() else 'Stopped.'
    if op in ('play', 'stop'):
        if level.is_in_play_in_editor() != (op == 'play'):
            if op == 'play':
                level.editor_request_begin_play()
            else:
                level.editor_request_end_play()
        return 'Requested.'
    require(not level.is_in_play_in_editor(), 'Stop play mode before editing.')
    if op == 'save':
        require(level.save_current_level(), 'Could not save the level. Save it once in Unreal first.')
        return 'Saved the current level.'
    if op in ('new', 'open'):
        return map_change(level, op, r['name'])
    if op == 'lighting':
        require(level.build_light_maps(), 'Unreal did not report a successful lighting build.')
        return 'Unreal reported a successful light map build.'
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    def named(label):
        return [a for a in actors.get_all_level_actors() if matches(a.get_actor_label(), label)]
    with ue.ScopedEditorTransaction('TerpPilot'):
        if op in ('texture', 'inspectTexture'):
            return texture(r)
        if op in ('add', 'spawn', 'rename'):
            label = name(r.get('other') or r['name'])
            require(not named(label), 'That actor name is taken.')
        if op in ('add', 'spawn'):
            if op == 'spawn':
                cls = ue.EditorAssetLibrary.load_blueprint_class(find_asset(r['name']))
            else:
                cls = {'pointlight': ue.PointLight, 'spotlight': ue.SpotLight, 'playerstart': ue.PlayerStart, 'staticmesh': ue.StaticMeshActor,
                       'camera': ue.CameraActor, 'targetpoint': ue.TargetPoint}.get(r['kind'])
            require(cls, 'Unsupported actor or missing Blueprint class.')
            actor = actors.spawn_actor_from_class(cls, ue.Vector(0, 0, 0))
            require(actor, 'Unreal could not place the actor.')
        else:
            found = actors.get_selected_level_actors() if r['name'] == '@' else named(r['name'])
            require(len(found) == 1, 'Name one unique actor or select just one.')
            actor = found[0]
        if op in ('add', 'spawn', 'rename'):
            actor.modify()
            actor.set_actor_label(label)
            require(actor.get_actor_label() == label, 'Could not verify the label.')
        elif op == 'transform' or op == 'get' and r['field'] in ('scale', 'rotation', 'position'):
            return transform(actor, r)
        elif op in ('set', 'get'):
            return property_of(actor, r)
        else:
            require(op == 'select', 'Unknown operation.')
        actors.set_selected_level_actors([actor])
        require(list(actors.get_selected_level_actors()) == [actor], 'Could not verify the selection.')
        return ('Selected ' if op == 'select' else 'Renamed to ' if op == 'rename' else 'Created ') + actor.get_actor_label()


class Mailbox:
    def __init__(self):
        self.root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
        parent = Path(os.environ['LOCALAPPDATA']) / 'TerpPilot/Editors' / str(os.getpid())
        self.box = parent / uuid.uuid4().hex
        self.box.mkdir(parents=True)
        (parent / 'ready').write_text(self.box.name, 'ascii')
        self.next = 0
        self.busy = False
        self.handle = ue.register_slate_post_tick_callback(self.tick)

    def tick(self, dt):
        if self.busy or time.monotonic() < self.next:
            return
        self.next = time.monotonic() + .05
        work = self.box / 'reading'
        try:
            (self.box / 'ask').rename(work)
        except FileNotFoundError:
            return
        self.busy = True
        try:
            if work.stat().st_size > 8192:
                return
            try:
                r = json.loads(work.read_text('utf-8'))
            except ValueError:
                return
            if not isinstance(r, dict) or not isinstance(r.get('id'), str) or not re.fullmatch('[0-9a-f]{32}', r['id']):
                return
            try:
                require(0 <= r['until'] - int(time.time()) <= 12 and Path(r['root']).resolve() == self.root, 'Old request or wrong project.')
                answer = dict(said=apply(r))
            except Exception as exc:  # editor calls can fail inside a Slate callback; tell the caller, never retry
                answer = dict(wrong=str(exc)[:300] or 'Unreal rejected the request.')
            work.write_text(json.dumps(answer), 'utf-8')
            work.rename(self.box / (r['id'] + '.say'))
        finally:
            work.unlink(missing_ok=True)
            self.busy = False


if os.getenv('LOCALAPPDATA'):
    terppilot_mailbox = Mailbox()
