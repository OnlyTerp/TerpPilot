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


def component(actor, cls):
    parts = actor.get_components_by_class(cls)
    require(len(parts) == 1, 'I need exactly one matching component.')
    return parts[0]


def kind(actor):
    if isinstance(actor, ue.SpotLight): return 'spotlight'
    if isinstance(actor, ue.PointLight): return 'pointlight'
    if isinstance(actor, ue.CameraActor): return 'camera'
    if isinstance(actor, ue.StaticMeshActor):
        parts = actor.get_components_by_class(ue.StaticMeshComponent)
        if len(parts) == 1:
            mesh = parts[0].get_editor_property('static_mesh')
            if mesh:
                return mesh.get_name().lower().removeprefix('sm_')
    return ''


def tinted(actor, color):
    # Read a declared tint, not the material's filename or the rendered pixels.
    lights = actor.get_components_by_class(ue.LightComponent)
    if len(lights) == 1:
        value = lights[0].get_editor_property('light_color')
    else:
        parts = actor.get_components_by_class(ue.MeshComponent)
        if len(parts) != 1 or parts[0].get_num_materials() != 1:
            return False
        mat = parts[0].get_material(0)
        if not mat:
            return False
        lib = ue.MaterialEditingLibrary
        params = [p for p in lib.get_vector_parameter_names(mat)
                  if re.sub('[- _]', '', str(p)).lower() in ('color', 'basecolor', 'tint', 'tintcolor', 'albedo')]
        if len(params) != 1:
            return False
        if isinstance(mat, ue.Material):
            value = lib.get_material_default_vector_parameter_value(mat, params[0])
        elif isinstance(mat, ue.MaterialInstanceConstant):
            value = lib.get_material_instance_vector_parameter_value(mat, params[0])
        else:
            return False
    rgb = [value.r, value.g, value.b]
    channel = rgb.pop(('red', 'green', 'blue').index(color))
    return channel > 2 * max(rgb)


def called(actor, label):
    raw = actor.get_actor_label()
    if matches(raw, label):
        return True
    core = re.sub('[- _]', '', raw).lower()
    if not label.lower().startswith(core) and not label.lower().endswith(core):
        return False
    cls = kind(actor)
    if isinstance(actor, ue.TextRenderActor):
        aliases = ('text', 'label', 'sign')
    elif actor.get_components_by_class(ue.ParticleSystemComponent):
        aliases = ('particles', 'particlesystem', 'particleeffect')
    else:
        aliases = (cls, 'light') if cls.endswith('light') else (cls,)
    return any(matches(raw + k, label) or matches(k + raw, label) for k in aliases)


def resolve(actors, label, other=None):
    if label == '@':
        hits = actors.get_selected_level_actors()
    elif label.startswith('#other:'):
        k = label.split(':')[1]
        if k == 'light':
            require(other and other.get_components_by_class(ue.LightComponent), 'Which other light?')
            hits = [a for a in actors.get_all_level_actors() if a != other and a.get_components_by_class(ue.LightComponent)]
        else:
            require(other and kind(other) and k in ('one', '', kind(other)), 'Which other actor?')
            hits = [a for a in actors.get_all_level_actors() if a != other and kind(a) == kind(other)]
    elif label.startswith('#'):
        description, _, given = label[1:].partition('|')
        side, category, tint = description.split(':')
        def fits(a):
            if category in ('actor', 'object', 'one'): return True
            if category == 'light': return bool(a.get_components_by_class(ue.LightComponent))
            if category == 'mesh': return isinstance(a, ue.StaticMeshActor)
            return kind(a) == category
        hits = [a for a in actors.get_all_level_actors() if fits(a) and (not tint or tinted(a, tint))]
        if hits and side:
            def coord(a):
                p = a.get_actor_location()
                return p.y if side in ('left', 'right') else p.z
            edge = (min if side in ('left', 'bottom') else max)(map(coord, hits))
            hits = [a for a in hits if math.isclose(coord(a), edge, abs_tol=.001)]
        if given:
            hits = [a for a in hits if matches(a.get_actor_label(), given)]
    else:
        hits = [a for a in actors.get_all_level_actors() if called(a, label)]
    require(len(hits) == 1, 'Name one unique actor or select just one.')
    return hits[0]


def binding(r, undo):
    require(re.fullmatch('[A-Z]|Space|Enter|Tab|Escape', r['other']), 'Unsupported key.')
    context = ue.EditorAssetLibrary.load_asset(find_asset(r['context']))
    require(isinstance(context, ue.InputMappingContext), 'Name one Enhanced Input mapping context.')
    old = list(context.get_editor_property('mappings'))
    def match(mapping):
        action = mapping.get_editor_property('action')
        return action and matches(action.get_name(), r['name'])
    indices = [i for i, m in enumerate(old) if match(m)]
    require(len(indices) == 1, 'Name one unique mapping in that context.')
    value = 'SpaceBar' if r['other'] == 'Space' else r['other']
    key = ue.Key()
    key.set_editor_property('key_name', value)
    new = old.copy()
    index = indices[0]
    new[index] = old[index].copy()
    new[index].set_editor_property('key', key)
    context.modify()
    undo.append(lambda: context.set_editor_property('mappings', old))
    context.set_editor_property('mappings', new)
    saved = [m for m in context.get_editor_property('mappings') if match(m)]
    require(len(saved) == 1 and str(saved[0].get_editor_property('key').get_editor_property('key_name')) == value, 'Check the input mapping.')
    return f"{r['context']}: {r['name']} is on {value}. Save the asset in Unreal to keep changes."


def property_of(actor, r, source, undo):
    field = r['field']
    fields = {'intensity': (ue.LightComponent, 'intensity', 0, 1000000), 'attenuation': (ue.PointLightComponent, 'attenuation_radius', 1, 1000000),
              'fov': (ue.CameraComponent, 'field_of_view', 1, 179), 'speed': (ue.ParticleSystemComponent, 'custom_time_dilation', 0, 100)}
    require(field in fields, 'Unsupported property.')
    cls, key, low, high = fields[field]
    part = component(actor, cls)
    old = part.get_editor_property(key)
    if r['op'] == 'set':
        value = component(source, cls).get_editor_property(key) if source else r['value']
        if r.get('mode') == 'times': value *= old
        if r.get('mode') == 'by': value += old
        require(low <= value <= high, 'That value is out of range.')
        part.modify()
        undo.append(lambda: part.set_editor_property(key, old))
        part.set_editor_property(key, float(value))
        require(math.isclose(part.get_editor_property(key), value, rel_tol=1e-5), 'Check the value in Details.')
    return f'{actor.get_actor_label()} {field}: {part.get_editor_property(key):g}'


def transform(actor, r, source, undo):
    field = r['field']
    require(field in ('position', 'offset', 'scale', 'rotation'), 'Unsupported transform.')
    def read(a):
        if field == 'rotation':
            v = a.get_actor_rotation()
            return v.roll, v.pitch, v.yaw
        v = a.get_actor_scale3d() if field == 'scale' else a.get_actor_location()
        return v.x, v.y, v.z
    def put(values):
        if field == 'rotation':
            actor.set_actor_rotation(ue.Rotator(roll=values[0], pitch=values[1], yaw=values[2]), False)
        elif field == 'scale':
            actor.set_actor_scale3d(ue.Vector(*values))
        else:
            actor.set_actor_location(ue.Vector(*values), False, False)
    if r['op'] == 'transform':
        old = read(actor)
        if source:
            values = read(source)
        elif field == 'scale' and r.get('mode') == 'times':
            values = tuple(x * r['value'] for x in old)
        else:
            values = tuple(float(r[key]) for key in 'xyz')
            if field == 'offset':
                values = tuple(a + b for a, b in zip(old, values))
        require(all(abs(n) <= 1000000 for n in values), 'Invalid coordinates.')
        actor.modify()
        undo.append(lambda: put(old))
        put(values)
        require(all(math.isclose(a, b, abs_tol=.001) for a, b in zip(read(actor), values)), 'Check the transform in Details.')
    return f'{actor.get_actor_label()} {field}: ' + ', '.join(f'{n:g}' for n in read(actor))


def change(actors, r, previous, undo, described):
    op = r['op']
    if op in ('add', 'spawn', 'rename'):
        label = name(r.get('other') or r['name'])
        require(not any(matches(a.get_actor_label(), label) for a in actors.get_all_level_actors()), 'That actor name is taken.')
    if op in ('add', 'spawn'):
        if op == 'spawn':
            cls = ue.EditorAssetLibrary.load_blueprint_class(find_asset(r['name']))
        else:
            cls = {'pointlight': ue.PointLight, 'spotlight': ue.SpotLight, 'playerstart': ue.PlayerStart, 'staticmesh': ue.StaticMeshActor,
                   'camera': ue.CameraActor, 'targetpoint': ue.TargetPoint, 'textrender': ue.TextRenderActor}.get(r['kind'])
        require(cls, 'Unsupported actor or missing Blueprint class.')
        actor = actors.spawn_actor_from_class(cls, ue.Vector(0, 0, 0))
        require(actor, 'Unreal could not place the actor.')
        undo.append(lambda: actors.destroy_actor(actor))
    else:
        actor = previous if previous and r['name'] == '@' else described.get(r['name']) or resolve(actors, r['name'])
    source = None
    if r.get('source'):
        source = described.get(r['source']) or resolve(actors, r['source'], actor)
    if op in ('add', 'spawn', 'rename'):
        old = actor.get_actor_label()
        actor.modify()
        if op == 'rename':
            undo.append(lambda: actor.set_actor_label(old))
        actor.set_actor_label(label)
        require(actor.get_actor_label() == label, 'Could not verify the label.')
    elif op == 'transform' or op == 'get' and r['field'] in ('scale', 'rotation', 'position'):
        return actor, transform(actor, r, source, undo)
    elif op in ('set', 'get'):
        return actor, property_of(actor, r, source, undo)
    elif op == 'material':
        mesh = component(actor, ue.MeshComponent)
        require(mesh.get_num_materials() == 1, 'Name a mesh with one material slot.')
        if source:
            original = component(source, ue.MeshComponent)
            require(original.get_num_materials() == 1, 'Which source material?')
            mat = original.get_material(0)
        else:
            mat = ue.EditorAssetLibrary.load_asset(find_asset(r['other']))
        require(isinstance(mat, ue.MaterialInterface), 'Not a material.')
        old = list(mesh.get_editor_property('override_materials'))
        mesh.modify()
        undo.append(lambda: mesh.set_editor_property('override_materials', old))
        mesh.set_material(0, mat)
        require(mesh.get_material(0) == mat, 'Check the material in Details.')
        return actor, actor.get_actor_label() + ' material: ' + mat.get_name()
    elif op == 'text':
        text = component(source, ue.TextRenderComponent).get_editor_property('text') if source else ue.Text(r['text'])
        require(0 < len(str(text)) <= 160, 'Use a short label.')
        part = component(actor, ue.TextRenderComponent)
        old = part.get_editor_property('text')
        part.modify()
        undo.append(lambda: part.set_text(old))
        part.set_text(text)
        now = str(part.get_editor_property('text'))
        require(now == str(text), 'Check the text in Details.')
        return actor, actor.get_actor_label() + ' text: ' + now
    else:
        require(op == 'select', 'Unknown operation.')
    actors.set_selected_level_actors([actor])
    require(list(actors.get_selected_level_actors()) == [actor], 'Could not verify the selection.')
    return actor, ('Selected ' if op == 'select' else 'Renamed to ' if op == 'rename' else 'Created ') + actor.get_actor_label()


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
    if op in ('get', 'select'):
        return change(actors, r, None, [], {})[1]
    if op in ('texture', 'inspectTexture'):
        with ue.ScopedEditorTransaction('TerpPilot'):
            return texture(r)
    edits = r['steps'] if op == 'batch' else [r]
    require(1 <= len(edits) <= 6, 'Too many changes at once.')
    # Freeze spatial and colour references before any edit can change them.
    described = {}
    for edit in edits:
        for key in ('name', 'source'):
            label = edit.get(key, '')
            if label.startswith('#') and not label.startswith('#other:') and label not in described:
                described[label] = resolve(actors, label)
    selected = list(actors.get_selected_level_actors())
    previous, undo, answers = None, [], []
    with ue.ScopedEditorTransaction('TerpPilot') as transaction:
        try:
            if op == 'key':
                return binding(r, undo)
            for edit in edits:
                require(edit['op'] in ('add', 'spawn', 'rename', 'set', 'transform', 'material', 'text'), 'Not a scene edit.')
                previous, answer = change(actors, edit, previous, undo, described)
                answers.append(answer)
        except Exception:
            # Cancel discards the transaction record, not necessarily the mutations.
            for back in reversed(undo):
                back()
            actors.set_selected_level_actors(selected)
            transaction.cancel()
            raise
    return '. '.join(answers)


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
