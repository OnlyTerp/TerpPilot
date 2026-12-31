"""The visible selection as one game model. Work only on copies in the helper's isolated scene."""
import base64
import json
import math
import os
from pathlib import Path
import re
import secrets
import struct
import tempfile

import bpy
from mathutils import Matrix, Vector


STUD = .28                     # metres; Studio Importer's Scale Unit = Studs

# Starting dimensions in a human-scale world. Use the actual object name,
# never a size or identity supplied by a planning step. Unknowns keep units.
PROPS = {
    'taxi': ('longest', 4.6), 'car': ('longest', 4.5), 'truck': ('longest', 5.5),
    'tree': ('height', 3.6), 'chair': ('height', .95), 'sofa': ('width', 2.1),
    'bed': ('longest', 2.1), 'bench': ('width', 1.6), 'table': ('height', .78),
    'crate': ('height', 1), 'barrel': ('height', .9), 'rock': ('height', 1.2),
    'house': ('height', 5), 'wall': ('height', 2.6), 'fence': ('height', 1.2),
}
OTHER = {'sword': ('longest', 1.1), 'axe': ('longest', 1), 'lantern': ('height', .4)}
ALIASES = dict(cab='taxi', armchair='chair', couch='sofa', pine='tree', oak='tree', boulder='rock', wizard='mage')


def kind(name):
    words = re.findall('[a-z]+', re.sub('([a-z])([A-Z])', r'\1 \2', name).casefold())
    for word in reversed(words):
        key = ALIASES.get(word.rstrip('s'), word.rstrip('s'))
        if key in PROPS or key in OTHER or key in ('mage', 'barbarian', 'knight', 'hero', 'character'):
            return key
    return ''


def transform(cmd, low, high, unit):
    w, d, h = high - low
    span = dict(height=h, width=w, depth=d, longest=max(w, d, h))[cmd['axis']]
    if span <= 1e-6:
        raise ValueError('The model has no size along that axis.')
    factor = cmd['value'] / span if cmd['value'] else unit
    if cmd['target'] == 'roblox':
        factor /= STUD
    # The exporter maps Blender +Y to game -Z and Z to Y. A model facing
    # Blender front (-Y) needs half a turn, not a reflection of the rig.
    turn = math.pi if cmd['forward'] == '-Y' else 0
    foot = Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z))
    return Matrix.Rotation(turn, 4, 'Z') @ Matrix.Scale(factor, 4) @ Matrix.Translation(-foot)


def motion(rig, clip):
    data = rig.animation_data
    actions = {s.action.name: s.action for t in data.nla_tracks for s in t.strips if s.action} if data else {}
    if data and data.action:
        actions[data.action.name] = data.action
    if not clip:
        return list(actions.values())
    hits = [a for n, a in actions.items() if n.casefold() == clip.casefold()]
    if not hits and clip.casefold() == 'walk':
        hits = [a for n, a in actions.items() if n.casefold().startswith('walk')]
        if data and data.action in hits:
            return [data.action]                    # the walk being previewed in Blender
    if len(hits) != 1:
        raise ValueError(f'No unique {clip} on this rig. Name the exact action.')
    return hits


def package(path, names, clips, limit, rig_name):
    """Check actual exported primitives. Restore source names, not Blender's temporary .001 suffixes."""
    with path.open('rb') as f:
        magic, version, length, size, kind = struct.unpack('<4sIII4s', f.read(20))
        if magic != b'glTF' or version != 2 or kind != b'JSON' or length != path.stat().st_size:
            raise ValueError('The export was not a glTF 2 file.')
        doc = json.loads(f.read(size))
        binary = f.read()
    nodes = [n for n in doc['nodes'] if 'mesh' in n]
    if len(nodes) != len(names) or any(n.get('name') not in names for n in nodes):
        raise ValueError('The export does not contain exactly the visible meshes.')
    if rig_name:
        for n in doc['nodes']:
            if n.get('name') == rig_name[0]:
                n['name'] = rig_name[1]
    for n in nodes:
        n['name'] = names[n['name']]
        mesh = doc['meshes'][n['mesh']]
        mesh['name'] = n['name']
        triangles = sum(doc['accessors'][p['indices']]['count'] // 3 for p in mesh['primitives'])
        if not 0 < triangles <= limit:
            raise ValueError(f"{n['name']} has {triangles:,} triangles. Each mesh needs 1 to {limit:,}.")
    if len(doc.get('materials', [])) > 1 or not doc.get('materials') and doc.get('images'):          # its colour, its surface and its glow are one sheet
        raise ValueError('This model needs one shared material sheet. Combine the base colors first.')
    if clips:
        anims = doc.get('animations', [])
        if not doc.get('skins') or len(anims) != len(clips) or any(not a['channels'] for a in anims):
            raise ValueError('The rig or a motion was lost in export.')
        if len(clips) == 1:
            anims[0]['name'] = clips[0].name
        if {a['name'] for a in anims} != {a.name for a in clips}:
            raise ValueError('Animation names changed in export.')
    if path.suffix == '.glb':
        chunk = json.dumps(doc, separators=(',', ':')).encode()
        chunk += b' ' * (-len(chunk) % 4)
        with path.open('wb') as f:
            f.write(struct.pack('<4sIII4s', magic, version, 20 + len(chunk) + len(binary), len(chunk), kind))
            f.write(chunk)
            f.write(binary)
    else:
        # Studio documents .gltf. Embed the buffer so images and geometry travel together.
        buf, = doc['buffers']
        buf['uri'] = 'data:application/octet-stream;base64,' + base64.b64encode(memoryview(binary)[8:8 + buf['byteLength']]).decode()
        path.write_text(json.dumps(doc, separators=(',', ':')), encoding='utf-8')


def named_model(ctx, expected, exact):
    """One visible model, not whichever mesh happens to be selected. Never change the selection."""
    groups = {}
    for obj in ctx.visible_objects:
        if obj.type != 'MESH' or obj.hide_render:
            continue
        root = obj.find_armature() or obj
        # A taxi's wheels are part of the taxi, not four other taxis.
        while (root.type == 'MESH' and root.parent and root.parent.type == 'MESH'
               and not root.parent.hide_render and root.parent.visible_get()
               and kind(root.name) and kind(root.name) == kind(root.parent.name)):
            root = root.parent
        groups.setdefault(root, []).append(obj)

    numbered = re.search(r'\.\d+$', expected)

    def flat(name):
        if not numbered:
            name = re.sub(r'\.\d+$', '', name)
        return re.sub(r'[\W_]+', '', name.casefold())

    wanted, category = flat(expected), kind(expected)
    matches, similar = [], []
    for root, meshes in groups.items():
        rig = root.type == 'ARMATURE'
        label = os.path.commonprefix([o.name for o in meshes]).rstrip(' _-.') if rig else root.name
        if wanted in (flat(root.name), flat(label)):
            matches.append((root, meshes))
        elif not exact and not numbered and (category and category == kind(label) or rig and expected == 'character'):
            similar.append((root, meshes))
    hits = matches or similar
    if len(hits) != 1:
        if not hits:
            return [], f'There is no visible model called {expected} in this Blender scene.'
        choices = ', '.join(root.name for root, _ in hits[:6])
        return [], f'Which {expected} do you mean: {choices}?'
    root, meshes = hits[0]
    if root.type == 'MESH' and meshes[0] != root:
        meshes.remove(root)
        meshes.insert(0, root)
    return meshes, ''


def export(ctx, cmd, helper):
    require = helper.require
    helper.exact(cmd, 'action target axis value kit atlas clip forward expected exact_name', 'Selected model')
    require(cmd['target'] in ('roblox', 'godot') and cmd['axis'] in ('height', 'width', 'depth', 'longest')
            and cmd['forward'] in ('-Y', '+Y') and isinstance(cmd['clip'], str) and type(cmd['value']) in (int, float)
            and 0 <= cmd['value'] <= 10000 and type(cmd['kit']) is bool and type(cmd['atlas']) is bool, 'Choose one model size and destination.')
    expected = cmd.get('expected', '')
    require(isinstance(expected, str) and len(expected) <= 64 and type(cmd.get('exact_name', False)) is bool, 'Give a short object name.')
    if expected and not cmd['kit']:
        sources, why = named_model(ctx, expected, cmd.get('exact_name', False))
        if why:
            return dict(unavailable=why)
    else:
        sources = [o for o in ctx.selected_objects if o.type == 'MESH' and o.visible_get() and not o.hide_render]
    if cmd['target'] == 'godot' and ctx.mode == 'OBJECT' and any(o.animation_data and o.animation_data.action for o in sources) and not any(o.find_armature() for o in sources):
        # A lid or a door that moves by itself: its hinge and its motion are only right in the file as it stands.
        require(not (cmd['value'] or cmd['kit'] or cmd['atlas'] or cmd['clip']), 'This model has parts that move. Set its size in Blender first, then export it as it stands.')
        return dict(say=f"{helper.title(sources)} with its motion. {helper.roundtrip(ctx, sources, 'godot', 'glb', True)} Kept the original.")
    require(ctx.mode == 'OBJECT' and sources and all(o.data.polygons and not o.data.shape_keys and not o.animation_data for o in sources),
            'Select the visible meshes in Object Mode, without shape keys or object animation.')
    rigs = {o.find_armature() for o in sources}
    require(len(rigs) == 1, 'Select one rig with its meshes, or just static meshes.')
    rig = rigs.pop()
    require(not cmd['clip'] or rig, 'The selection has no rig for that clip.')
    require(not rig or not cmd['kit'] and not rig.parent and not rig.constraints and all(o.parent == rig for o in sources),
            'Use one unparented rig with its own meshes, not a kit.')
    clips = motion(rig, cmd['clip']) if rig else []
    require(not rig or clips, 'Choose a rig with a named animation.')
    roblox = cmd['target'] == 'roblox'
    unit, graph = ctx.scene.unit_settings.scale_length, ctx.evaluated_depsgraph_get()
    title = helper.title(sources)
    if rig:
        title = os.path.commonprefix([o.name for o in sources]).rstrip(' _-.') or rig.name
        title = ''.join(c if c.isalnum() or c in '_-' else '-' for c in title)[:40]
    model = kind(title)
    if expected and cmd['kit']:
        require(model and kind(expected) == model and all(kind(o.name) == model for o in sources),
                'Select only the named kit pieces in Blender first. I did not change the selection.')
    human = rig and (model in ('mage', 'barbarian', 'knight', 'hero', 'character') or cmd['clip'].casefold() == 'walk')
    default = ('height', 1.8) if human else PROPS.get(model) or OTHER.get(model)
    auto = not cmd['value'] and default
    if auto:
        cmd = dict(cmd, axis=default[0], value=default[1])
    folder = helper.exports()
    with tempfile.TemporaryDirectory(dir=folder) as temp, helper.studio(ctx) as stage:
        stage.unit_settings.scale_length = 1
        if rig:
            arm = rig.copy()
            stage.collection.objects.link(arm)
            arm.data = rig.data.copy()
            arm.animation_data_clear()
            arm.data.pose_position = 'REST'
        names, parts = {}, []
        for src in sources:
            if rig:
                obj = src.copy()
                obj.data = src.data.copy()
                obj.parent = arm
                for mod in obj.modifiers:
                    if mod.type == 'ARMATURE':
                        mod.object = arm
            else:
                mesh = bpy.data.meshes.new_from_object(src.evaluated_get(graph), preserve_all_data_layers=True, depsgraph=graph)
                mesh.transform(src.matrix_world)
                if src.matrix_world.determinant() < 0:
                    mesh.flip_normals()
                obj = bpy.data.objects.new(src.name, mesh)
            stage.collection.objects.link(obj)
            parts.append(obj)
            names[obj.name] = src.name
            if cmd['atlas'] and len(obj.data.materials) > 1:
                previous = obj.data
                helper.atlas(obj)
                bpy.data.meshes.remove(previous)
        ctx.view_layer.update()
        dg = ctx.evaluated_depsgraph_get()
        matrix = transform(cmd, *helper.measured(parts, dg), unit)
        if rig:
            arm.matrix_world = matrix @ arm.matrix_world
            arm.select_set(True)
        else:
            for obj in parts:
                obj.data.transform(transform(cmd, *helper.measured([obj], dg), unit) if cmd['kit'] else matrix)
                obj.data.update()
        ctx.view_layer.update()
        low, high = helper.measured(parts, ctx.evaluated_depsgraph_get())
        if rig:
            arm.data.pose_position = 'POSE'
            data = arm.animation_data_create()
            for action in clips:
                track = data.nla_tracks.new()
                track.name = action.name
                track.strips.new(action.name, int(action.frame_range[0]), action)
                track.mute = False
        for obj in parts:
            obj.select_set(True)
        ctx.view_layer.objects.active = parts[0]
        path = Path(temp) / 'model.glb'
        result = bpy.ops.export_scene.gltf(filepath=str(path), export_format='GLB', use_selection=True, use_active_scene=True,
                                           export_yup=True, export_apply=not rig, export_animations=bool(rig), export_animation_mode='NLA_TRACKS')
        require('FINISHED' in result, 'The game export did not finish.')
        if roblox:
            path = path.rename(path.with_suffix('.gltf'))
        package(path, names, clips, helper.LIMITS[cmd['target']], (arm.name, rig.name) if rig else None)
        with helper.studio(ctx) as check:
            # The default importer puts bone widgets in a collection shared
            # with the original file, even when the import scene is isolated.
            bpy.ops.import_scene.gltf(filepath=str(path), disable_bone_shape=True)
            copies = [o for o in check.objects if o.type == 'MESH']
            require(len(copies) == len(parts) and all(o.data.polygons for o in copies), 'The model did not reopen.')
            if rig:
                skeletons = {o.find_armature() for o in copies}
                require(None not in skeletons and len(skeletons) == 1, 'The skin did not reopen.')
                skeletons.pop().data.pose_position = 'REST'
            ctx.view_layer.update()
            a, b = helper.measured(copies, ctx.evaluated_depsgraph_get())
            require(max((a-low).length, (b-high).length) < .001 * (high-low).length + .0001, 'The size or pivot changed on reopening.')
        final = folder / f'{title}-{secrets.token_hex(4)}{path.suffix}'
        os.link(path, final)
    w, d, h = (high - low) * (STUD if roblox else 1)
    note = f'Copy of {title}, {h:.4g} metres tall, {w:.4g} wide, {d:.4g} deep. Y up, -Z forward, bottom centre. '
    if auto:
        note += 'Sized for a 1.8 metre player. '
    if not rig and model in PROPS:
        note += 'Static prop. '
    if clips:
        note += 'Rig with ' + ', '.join(a.name for a in clips) + '. '
    if roblox:
        note += f'Roblox Studio: {h/STUD:.4g} studs tall. Import with Scale Unit Studs, Merge Meshes off. Set CollisionFidelity Hull and RenderFidelity Automatic. Not imported. '
    return dict(say=note + f'Saved and reopened {final.name} in TerpPilot Exports. Kept the original.')
