"""blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P lab/blender_assets.py

Needs Blender 4.5 and no window. Builds every model of the library, a few places, and takes one asset through preview, install, undo and export.
"""
import base64
import json
import math
import os
from pathlib import Path
import sys
import tempfile

import bmesh
import bpy

if not (bpy.app.background and '--factory-startup' in sys.argv and '--disable-autoexec' in sys.argv and not bpy.data.filepath):
    raise RuntimeError('Run in a disposable factory scene in background mode.')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from addons.blender.sculpt import understood
from kit import blender_pilot as bridge, blender_props as props

HOME = tempfile.TemporaryDirectory()
os.environ.update(HOME=HOME.name, USERPROFILE=HOME.name, LOCALAPPDATA=HOME.name)
bridge.register()
ctx = bpy.context


def request(action, **args):
    return bridge.dispatch(ctx, dict(command=dict(action=action, **args), hwnd=0))


def refused(fn, reason):
    try:
        fn()
    except ValueError as exc:
        assert reason in str(exc), exc
    else:
        raise AssertionError('Should have refused: ' + reason)


# One chest from the wish to the scene and back
original = ctx.active_object
vertices = [v.co.copy() for v in original.data.vertices]
initial = set(ctx.scene.objects)
# A game copy of a selected mesh: nonuniform initial scale, no changes in the source scene.
original.scale = (2, 1, .5)
ctx.view_layer.update()
material = original.active_material
copy = dict(action='gamecopy', value=1.5, color='green', folder='Props')
answer = request(**copy)
path, = (Path(HOME.name) / 'TerpPilot Exports' / 'Props').glob('*.glb')
assert path.name in answer['say'] and set(ctx.scene.objects) == initial and ctx.active_object == original
assert original.active_material == material and tuple(original.scale) == (2, 1, .5)
assert vertices == [v.co for v in original.data.vertices]
with bridge.studio(ctx) as reopened:
    assert 'FINISHED' in bpy.ops.import_scene.gltf(filepath=str(path))
    obj, = [o for o in reopened.objects if o.type == 'MESH']
    assert max(abs(a-b) for a, b in zip(obj.dimensions, (6, 3, 1.5))) < .001
    assert tuple(obj.scale) == (1, 1, 1)
    assert abs(obj.active_material.diffuse_color[1] - .65) < .001
refused(lambda: request(**copy), 'already')
refused(lambda: request(**dict(copy, folder='../elsewhere')), 'folder')
original.scale = (1, 1, 1)
ctx.view_layer.update()
print('PASS: isolated game copy, uniform size, baked scale, reopened color, no overwrite')
refused(lambda: request('begin', wear='sword'), 'matching the name')
begun = request('begin', wear='')
token, catalog = begun['ticket'], begun['catalog']
refused(lambda: request('install', ticket=token, export=False), 'Preview')
refused(lambda: request('picture', ticket=token), 'no picture')
CHEST = dict(items=[dict(model='chest', kind='wood', size=dict(width=.8), action=['open'], degrees=110)])
preview = request('draft', design=CHEST, engine='godot', ticket=token)
assert set(ctx.scene.objects) == initial and ctx.active_object == original and ctx.scene.camera.name == 'Camera'
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / 'preview.png'
    path.write_bytes(base64.b64decode(preview['picture']))
    image = bpy.data.images.load(str(path))
    assert tuple(image.size) == (800, 800)
    pixels = list(image.pixels)
    for x in (0, 400):
        for y in (0, 400):
            values = [pixels[4 * ((y + row) * 800 + x + col)] for row in range(0, 400, 20) for col in range(0, 400, 20)]
            assert max(values) - min(values) > .15
    bpy.data.images.remove(image)
shown = request('picture', ticket=token)['say']
assert len(list((Path(HOME.name) / 'TerpPilot Exports').glob('Preview-*.png'))) == 1 and 'Preview-' in shown
done = request('install', ticket=token, export='glb')
assert 'Saved and reopened' in done['say'] and done['mark']
refused(lambda: request('install', ticket=token, export=False), 'changed')
body, lid = (ctx.scene.objects[n] for n in ('Chest', 'Chest Lid'))
assert set(ctx.selected_objects) == {body, lid} and vertices == [v.co for v in original.data.vertices]
assert lid.parent == body and abs(body.dimensions.x - .8) < .005
hinge = lid.matrix_world.translation.copy()
low = min((lid.matrix_world @ v.co).z for v in lid.data.vertices)
assert abs(hinge.z - low) < .02 and hinge.y > .2, 'the lid turns about its upper back edge'
ctx.scene.frame_set(25)
assert abs(math.degrees(lid.matrix_world.to_euler().x) + 110) < .1 and (lid.matrix_world.translation - hinge).length < 1e-5
ctx.scene.frame_set(1)
studio_export = request('export', engine='roblox', format='fbx')['say']
fbx, = (Path(HOME.name) / 'TerpPilot Exports').glob('*.fbx')
assert fbx.name in studio_export
# Both the paint and the luminous inlay must travel with the file.
textures = {n.image.name: n.image.packed_file.data for n in body.active_material.node_tree.nodes
            if n.type == 'TEX_IMAGE' and not n.image.colorspace_settings.is_data}
assert len(textures) == 2, list(textures)
encoded = fbx.read_bytes()
for name, png in textures.items():
    assert png in encoded, f'Missing embedded texture: {name}'
with bridge.studio(ctx) as reopened:
    assert 'FINISHED' in bpy.ops.import_scene.fbx(filepath=str(fbx), use_image_search=False)
    pieces = [o for o in reopened.objects if o.type == 'MESH']
    lo, hi = bridge.measured(pieces, ctx.evaluated_depsgraph_get())
    assert abs((hi.x - lo.x) * .28 - .8) < .001, ('Studio in studs', hi.x - lo.x)
    assert abs(lo.z) < .001 and max(abs(lo[i] + hi[i]) for i in (0, 1)) < .001
assert lid.parent == body and (lid.matrix_world.translation - hinge).length < 1e-5
body.data.materials.append(bpy.data.materials.new('Other finish'))
refused(lambda: request('export', engine='roblox', format='fbx'), 'one material')
body.data.materials.pop(index=1)
assert list(fbx.parent.glob('*.fbx')) == [fbx]
maps = {img: img.filepath_raw for img in bridge.textures([body, lid])}
request('export', engine='roblox', format='obj')
obj, = fbx.parent.glob('*/*.obj')
faces = [line.split() for line in obj.read_text().splitlines() if line.startswith('f ')]
assert faces and all(len(face) == 4 for face in faces), 'Studio needs triangle faces'
paint, = [line[7:] for line in obj.with_suffix('.mtl').read_text().splitlines() if line.startswith('map_Kd ')]
assert Path(paint).name == paint and obj.with_name(paint).read_bytes().startswith(b'\x89PNG')
assert all(img.filepath_raw == path for img, path in maps.items()), 'the source still owns its packed colors'
original.select_set(True)
refused(lambda: request('export', engine='roblox', format='fbx'), 'whole game asset')
original.select_set(False)
token = request('begin', wear='')['ticket']
request('draft', design=CHEST, engine='', ticket=token)
mark = request('install', ticket=token, export=False)['mark']
count = len(ctx.scene.objects)
request('undo', mark=mark)
assert len(bpy.context.scene.objects) == count - 2, 'one word takes the whole asset back'
# Gray in the Solid view and small in the distance is no result for his eyes
space = next(q for s in bpy.data.screens for q in s.areas if q.type == 'VIEW_3D').spaces.active
view, look = space.region_3d, space.shading
look.type, look.color_type = 'SOLID', 'MATERIAL'
was = view.view_location.copy(), view.view_distance, view.view_rotation.copy()
with bridge.studio(ctx):
    made = bridge.assemble(ctx, CHEST)
    ctx.view_layer.update()
    shader = made[0].active_material.node_tree
    assert shader.nodes.active.type == 'TEX_IMAGE' and shader.nodes.active.outputs['Color'].links[0].to_socket.name == 'Base Color'
    before = bridge.show(space, made, 1, True)
    assert look.color_type == 'TEXTURE' and .8 < view.view_distance < 3 and abs(view.view_location.z - .27) < .1, (view.view_distance, view.view_location)
bridge.unshow(space, before)
assert look.color_type == 'MATERIAL' and abs(view.view_distance - was[1]) < 1e-4 and (view.view_location - was[0]).length < 1e-4 and view.view_rotation.rotation_difference(was[2]).angle < 1e-3
bridge.unshow(space, bridge.show(space, [original], 1, False))
print('PASS: preview, install, hinge at the back edge, 110 degrees, export, one undo')

for bad, reason in [(dict(items=[dict(model='car')]), 'no model'), (dict(items=[dict(model='tree', count=500)]), 'count'),
                    (dict(items=[dict(model='tree', colors=dict(roof='ffffff'))]), 'takes colors'), (dict(items=[dict(model='tree', colors=dict(bark='red'))]), 'six hex'),
                    (dict(items=[dict(model='tree', path='C:/x')]), 'use only'), (dict(items=[dict(model='tree', action=['open'])]), 'nothing that opens'),
                    (dict(items=[dict(model='tree', size=dict(height=0))]), 'metres'), (dict(items=[], run='x'), 'use only'), (dict(items=[]), '1 to 24'),
                    (dict(new=[dict(name='x', parts=[['box', 'ffffff', False, 0, 0, 0, 0, 1, 1]])]), 'dimensions')]:
    refused(lambda bad=bad: bridge.validate_design(bad, 'godot'), reason)
print('PASS: a design is checked before anything is made')

# A plain body is also the default when the planner adds a wrap.
for order, ornate in [('Make a closed book', False), ('Make a spellbook', True)]:
    design = understood('{"items":[{"model":"book","kind":"closed"}]}', order, catalog)
    volume = props.compose(design, props.Palette())[0][0]
    assert (props.span(volume)[1].z > .085) == ornate, 'only a spellbook has a raised jewel'
    assert ('3d7be0g' in volume.palette.codes) == ornate
wrapped = props.assembled(dict(name='notebook', base='book', parts=[['box', '111222', False, .08, 0, .079, .01, .32, .003]]), props.Palette())
assert '3d7be0g' not in wrapped.palette.codes and 'd9a441m' not in wrapped.palette.codes

# Measure the actual mesh, not just the names or the planner's coordinates.
parts = ['glass:cup cceeff .1 -.1 .2 .24 .24 .24'] + [f'bead{i}:ball eebb55 .1 -.1 .24 .048 .048 .048' for i in range(13)]
design = understood(json.dumps(dict(new=[dict(name='jar', parts=parts)])), 'Make a jar full of beads', catalog)
jar = props.compose(design, props.Palette())[0][0]
balls = []
for faces in props.bodies(jar.pieces[0].bm):
    verts = {v for f in faces for v in f.verts}
    if faces[0][jar.pieces[0].ink] == jar.palette.codes.index('eebb55'):
        middle = sum((v.co for v in verts), props.Vector()) / len(verts)
        assert max(math.hypot(v.co.x - .1, v.co.y + .1) for v in verts) <= .24 * .37
        balls.append((middle, max((v.co - middle).length for v in verts)))
assert len(balls) == 13 and not props.loose(jar)
for p, r in balls:
    assert all((p - q).length >= r + s - .001 for q, s in balls if q is not p)
    assert abs(p.z - r - .024) < .001 or sum(q.z < p.z - .001 and (p - q).length < r + s + .001 for q, s in balls) >= 3
print('PASS: plain and jeweled covers; a grounded, supported heap inside the jar')

# Every model in every kind
count = 0
for name, model in props.catalog().items():
    for kind in model['kinds']:
        for seed in (1, 2):
            palette = props.Palette()
            spec = dict(model=name, kind=kind, seed=seed, size=dict(height=1.7) if seed == 2 else {}, options={o: True for o in model['options'] if o in ('gate', 'moss', 'snow')} if seed == 2 else {})
            prop = props.build(spec, palette)
            where = f'{name} {kind} {seed}'
            assert not props.loose(prop), (where, props.loose(prop))
            low, high = props.span(prop)
            assert prop.free or abs(low.z) < .12 * (high.z - low.z) + .02, (where, 'stands on the ground', low.z)
            assert seed == 1 or abs(high.z - low.z - 1.7) < .001, (where, 'has the height he named')
            for piece in prop.pieces:
                mesh = piece.mesh()
                bridge.check_mesh(mesh)
                assert bridge.triangles(mesh) <= bridge.LIMITS['roblox'], where
                assert len(mesh.uv_layers) == 2 and len(mesh.materials) == 1
                assert all(-1e-4 <= c <= 1.0001 for uv in mesh.uv_layers[1].data for c in uv.uv), (where, 'unwrap inside the square')
                used = {(int(uv.uv.x * 32), int(uv.uv.y * 32)) for uv in mesh.uv_layers[0].data}
                assert all(y * 32 + x < len(palette.codes) for x, y in used), (where, 'colors from the palette')
                bpy.data.meshes.remove(mesh)
            count += 1
print(f'PASS: {count} props closed, connected, on the ground, in the size named, with both UV maps')

# The checks can fail
prop = props.build(dict(model='barrel', kind='tap'), props.Palette())
tap = props.bodies(prop.pieces[0].bm)[-1]
bmesh.ops.translate(prop.pieces[0].bm, verts=list({v for f in tap for v in f.verts}), vec=(0, -.4, 0))
assert len(props.loose(prop)) == 1, 'a tap beside the barrel is found'
with bridge.studio(ctx) as scene:
    piece = props.Piece('Cube', props.Palette(), None).box(1, 1, 1, (0, 0, 0), 'ff0000', bevel=0)
    mesh = piece.mesh()
    bridge.check_mesh(mesh)
    mesh.flip_normals()
    refused(lambda: bridge.check_mesh(mesh), 'Inward')
    mesh.flip_normals()
    mesh.vertices[1].co = mesh.vertices[0].co
    refused(lambda: bridge.check_mesh(mesh), 'Doubled')
    mesh.vertices.add(1)
    refused(lambda: bridge.check_mesh(mesh), 'Loose')
    old = bridge.LIMITS['godot']
    bridge.LIMITS['godot'] = 100
    refused(lambda: bridge.audit(ctx, bridge.assemble(ctx, CHEST), 'godot'), 'over the 100')
    bridge.LIMITS['godot'] = old
    apart = dict(new=[dict(name='robot', parts=[['box', 'ff0000', False, 0, 0, 0, 1, 1, 1], ['ball', '00ff00', False, 0, 0, 2, .5, .5, .5]])])
    close = json.loads(json.dumps(apart))
    close['new'][0]['parts'][1][5] = 1.1      # a small gap closes by itself
    assert len(bridge.assemble(ctx, close)) == 1
    refused(lambda: bridge.assemble(ctx, apart), 'touch nothing')
    apart['new'][0]['parts'][1] = ['ball', '00ff00', False, 4, 0, 0, .5, .5, .5]     # both on the ground, but one thing
    refused(lambda: bridge.assemble(ctx, apart), 'touch nothing')
    row = [p for p in bridge.props.compose(dict(items=[dict(model='tree', kind='pine', count=4)], arrange='row', apart=6), bridge.props.Palette())]
    assert all(abs(b[1] - a[1] - 6) < .01 for a, b in zip(row, row[1:])), [p[1] for p in row]
mill = dict(name='watermill', motion=['spin', 'X', 360, 1.3, 0, .6], parts=[['box', '8b919c', False, 0, 0, 0, 2.2, 2, .2], ['box', 'c98f63', False, 0, 0, .15, 2, 1.8, 2], ['cylinder', '7b4f34', True, 1.3, 0, -.3, .8, 1.8, 1.8]])
wagon = dict(name='wagon', motion=['spin', 'X', 360, 0, 0, .3], parts=[['box', '7b4f34', False, 0, 0, .3, 1, 2, .5]] + [['box', '2b2a36', True, x, y, 0, .2, .6, .6] for x in (-.5, .5) for y in (-.7, .7)])
with bridge.studio(ctx):
    for thing, lowest in ((mill, 'body'), (wagon, 'wheels')):
        body, wheels = (min(v.co.z for v in piece.bm.verts) for piece in bridge.props.assembled(thing, bridge.props.Palette()).pieces)
        assert abs(body if lowest == 'body' else wheels) < 1e-4 and (wheels < -.2 if lowest == 'body' else body > .2), (thing['name'], body, wheels)
print('PASS: loose, inward, doubled, unconnected and too heavy things are found')


# A color belongs to the part he named
def codes(prop, low, high):
    """The colors between two heights, 0 to 1."""
    a, b = props.span(prop)
    ink = prop.pieces[0].ink
    return {prop.palette.codes[f[ink]] for piece in prop.pieces for f in piece.bm.faces if low <= (f.calc_center_median().z - a.z) / (b.z - a.z) <= high}


def greenish(code):
    r, g, b = bytes.fromhex(code[:6])
    return g > r and g > b


ORDER = 'Please create a grove of five stylized oak trees in Unity, wide rounded canopies, bark in deep brown, each tree roughly five meters tall'
ANSWER = json.dumps(dict(items=[dict(model='tree', kind='oak', count=5, size=dict(height=5), colors=dict(bark='4a2f20', leaves='4b2f22'))], arrange='grove'))
design = understood(ANSWER, ORDER, catalog)
out = props.compose(design, props.Palette())
assert len(out) == 5
for prop, *_ in out:
    assert all(greenish(c) for c in codes(prop, .75, 1)), 'green leaves'
    assert not any(greenish(c) for c in codes(prop, 0, .3)), 'brown bark'
prop = props.compose(json.loads(ANSWER), props.Palette())[0][0]
assert not any(greenish(c) for c in codes(prop, .75, 1)), 'without the check the leaves would be brown'
print('PASS: deep brown bark, green leaves')


# Places: nothing stands in anything else, counts as asked
def crossing(out):
    trees = [(spec['model'], props.placed(prop, x, y, turn, spec.get('lift', 0))) for prop, x, y, turn, spec in out if spec['model'] != 'ground']
    return [(a[0], b[0]) for i, a in enumerate(trees) for b in trees[i + 1:] if a[1].overlap(b[1])]


for design in [dict(arrange='square', across=26, homes=True, items=[dict(model='well'), dict(model='house', kind='cottage', count=4), dict(model='stall'), dict(model='bench', count=3)]),
               dict(arrange='square', across=40, homes=True, items=[dict(model='fountain'), dict(model='house', count=6), dict(model='house', kind='chapel'), dict(model='stall', count=2), dict(model='bench', count=4), dict(model='cart')]),
               dict(arrange='square', across=50, homes=True, ground='sand', items=[dict(model='house', kind='chapel'), dict(model='windmill'), dict(model='bridge', kind='stone')]),
               dict(arrange='square', across=25, items=[dict(model='clocktower'), dict(model='lantern', kind='post', count=4), dict(model='planter', kind='bed', count=8)]),
               dict(arrange='square', across=14, homes=True, items=[dict(model='house', count=5), dict(model='well')]),
               dict(arrange='square', items=[dict(model='arch'), dict(model='fountain'), dict(model='house', count=6)], across=35, homes=True),
               dict(arrange='grove', items=[dict(model='tree', kind='birch', count=8, vary=['height', 3, 5])]),
               dict(arrange='ring', items=[dict(model='rune', count=7)]), dict(arrange='row', items=[dict(model='tree', kind='palm', count=6)])]:
    bridge.validate_design(design, '')
    for seed in (1, 2, 3):
        out = props.compose(dict(design, seed=seed), props.Palette())
        for item in design['items']:
            have = sum(q[4]['model'] == item['model'] and not q[4].get('filler') for q in out)
            assert have == sum(i.get('count', 1) for i in design['items'] if i['model'] == item['model']), (item, have)
        hits = crossing(out)
        assert not hits, (design['arrange'], design.get('across'), seed, hits)
        if design['arrange'] == 'square':
            half = design['across'] / 2 + .6
            assert all(max(abs(x), abs(y)) < half for _, x, y, _, _ in out) and out[0][4]['model'] == 'ground'
print('PASS: nine places three times, the counts as asked, nothing in anything else')

with bridge.studio(ctx):
    for design in (dict(items=[dict(model='gem', kind='shard', on='pedestal', action=['hover', 'spin']), dict(model='pedestal')]), dict(items=[dict(model='tree', kind='pine', count=3, size=dict(height=1.5), on='platform'), dict(model='platform', kind='grass', action=['hover'])]), dict(items=[dict(model='sword', action=['swing'])]),
                   dict(items=[dict(model='spear', action=['thrust'])]), dict(items=[dict(model='windmill', action=['spin'])]), dict(items=[dict(model='crate', action=['open'])])):
        bridge.validate_design(design, '')
        made = bridge.assemble(ctx, design)
        actor = made[-1] if design['items'][0]['model'] == 'tree' else next(o for o in made if o.animation_data)
        start = actor.matrix_world.copy()
        if 'on' in design['items'][0]:
            assert min((actor.matrix_world @ v.co).z for v in actor.data.vertices) > 1, 'above the pedestal'
        moved = 0
        for frame in range(2, 100):
            ctx.scene.frame_set(frame)
            moved = max(moved, max((a - b).length for a, b in zip(start.col, actor.matrix_world.col)))
        ctx.scene.frame_set(1)
        assert moved > .02 and (design['items'][0]['model'] != 'windmill' or actor.name == 'Windmill Sails')
        if 'on' in design['items'][0] and design['items'][1].get('action'):
            assert actor.parent, 'what stands on it goes along'
        for obj in ctx.scene.objects:
            obj.select_set(obj in made)
        ctx.view_layer.objects.active = made[0]
        for fmt in ('glb', 'fbx', 'obj'):
            assert fmt.upper() + ' reopened' in bridge.roundtrip(ctx, made, 'godot', fmt, False)
        for obj in made:
            bpy.data.objects.remove(obj)
print('PASS: hover on a pedestal, swing, thrust, sails and lid move; GLB, FBX and OBJ open again with their colors')

# The exported file, not the open scene: Godot makes collision and loop flags from names.
with bridge.studio(ctx) as stage, tempfile.TemporaryDirectory() as folder:
    stage.unit_settings.scale_length = .01
    made = bridge.assemble(ctx, dict(items=[dict(model='tree', kind='oak', count=2, action=['sway'], seconds=1.5, size=dict(height=2), exact=True)]))
    for obj in made:
        obj.select_set(True)
    ctx.view_layer.objects.active = made[0]
    path = Path(folder) / 'Trees.glb'
    bridge.roundtrip(ctx, made, 'godot', 'glb', False, path)
    with path.open('rb') as f:
        f.seek(12)
        size = int.from_bytes(f.read(4), 'little')
        assert f.read(4) == b'JSON'
        doc = json.loads(f.read(size))
    motion, = doc['animations']
    assert motion['name'].lower() == 'sway-loop' and len({c['target']['node'] for c in motion['channels']}) == 2
    for sampler in motion['samplers']:
        times = doc['accessors'][sampler['input']]
        assert times['min'] == [0] and times['max'] == [1.5]
    nodes = [n['name'] for n in doc['nodes'] if 'mesh' in n]
    assert len(set(nodes)) == 2 and all(n.endswith('-col') and '.' not in n for n in nodes)
    with bridge.studio(ctx) as reopened:
        reopened.unit_settings.scale_length = 1
        assert 'FINISHED' in bpy.ops.import_scene.gltf(filepath=str(path))
        reopened.frame_set(0)
        graph = ctx.evaluated_depsgraph_get()
        lo, hi = bridge.measured(reopened.objects, graph)
        assert abs(lo.z) < .001
        # The two root systems sink to slightly different depths in a grove.
        for tree in (o for o in reopened.objects if o.type == 'MESH'):
            bottom, top = bridge.measured([tree], graph)
            assert abs(top.z - bottom.z - 2) < .001
        assert max(abs(lo[i] + hi[i]) for i in (0, 1)) < .001
    for obj in made:
        obj.select_set(False)
    mixed = bridge.assemble(ctx, dict(items=[dict(model='chest', action=['open']), dict(model='tree', action=['sway'])]))
    for obj in mixed:
        obj.select_set(True)
    ctx.view_layer.objects.active = mixed[0]
    path = Path(folder) / 'Grove.glb'
    bridge.roundtrip(ctx, mixed, 'godot', 'glb', False, path)
    with path.open('rb') as f:
        f.seek(12)
        size = int.from_bytes(f.read(4), 'little')
        f.seek(20)
        clips = json.loads(f.read(size))['animations']
    assert sorted(c['name'] for c in clips) == ['Open', 'Sway-loop']
    assert all(not o.animation_data or o.animation_data.action and not o.animation_data.nla_tracks for o in mixed)
print('PASS: metre scale in a centimetre scene, ground pivot, both trees sway together for 1.5 seconds on a loop')

for obj in ctx.selected_objects:
    obj.select_set(False)
ctx.view_layer.objects.active = original = bpy.context.scene.objects['Cube']
original.select_set(True)
original.name = 'Sword'
old_materials = list(original.data.materials)
original.data.uv_layers.remove(original.data.uv_layers.active)
token = request('begin', wear='sword')['ticket']
point = original.data.vertices[0]
point.co.x += .25
refused(lambda: request('draft', ticket=token, design=dict(wear='sword', level=2), engine=''), 'prop changed')
point.co.x -= .25
token = request('begin', wear='sword')['ticket']
assert 'picture' in request('draft', ticket=token, design=dict(wear='sword', level=2), engine='')
mark = request('install', ticket=token, export=False)['mark']
copy = ctx.active_object
assert copy != original and copy.data != original.data and copy.location.x > original.location.x
assert list(original.data.materials) == old_materials and vertices == [v.co for v in original.data.vertices]
assert not original.data.uv_layers and copy.data.uv_layers.active
request('undo', mark=mark)
assert 'Worn Sword' not in bpy.context.scene.objects and 'Sword' in bpy.context.scene.objects
print('PASS: weathering made an independent copy, original unchanged, undone in one step')
