"""blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P lab/blender_assets.py"""
import base64
from pathlib import Path
import sys
import tempfile

import bpy

if not (bpy.app.background and '--factory-startup' in sys.argv and '--disable-autoexec' in sys.argv and not bpy.data.filepath):
    raise RuntimeError('Run in a disposable factory scene in background mode.')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from addons.blender.sculpt import layout, requirements, solids
from kit import blender_pilot as bridge

ctx = bpy.context


def request(action, **args):
    return bridge.dispatch(ctx, dict(command=dict(action=action, **args)))


def refused(fn, reason):
    try:
        fn()
    except ValueError as exc:
        assert reason in str(exc), exc
    else:
        raise AssertionError('Should have refused: ' + reason)


chest = solids('''
Body box 754224 0 0 0 1 .6 .45
+Lid box b36631 0 0 .45 1 .6 .15
+Clasp box efc945m 0 -.3 .38 .12 .05 .15
@ open X -100 0 .3 .45
''')
original = ctx.active_object
vertices = [v.co.copy() for v in original.data.vertices]
initial = set(ctx.scene.objects)
refused(lambda: request('begin', wear='sword'), 'matching the name')
token = request('begin', wear='')['ticket']
refused(lambda: request('install', ticket=token, export=False), 'Preview')
invalid = solids('Body box 554433 0 0 0 0 1 1')
assert 'dimensions' in request('draft', design=invalid, engine='godot', ticket=token)['problem']
preview = request('draft', design=chest, engine='godot', ticket=token)
assert set(ctx.scene.objects) == initial and ctx.active_object == original and ctx.scene.camera.name == 'Camera'
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / 'preview.png'
    path.write_bytes(base64.b64decode(preview['picture']))
    image = bpy.data.images.load(str(path))
    assert tuple(image.size) == (640, 640)
    for x in (0, 320):
        for y in (0, 320):
            values = [image.pixels[4 * ((y + row) * 640 + x + col)] for row in range(0, 320, 20) for col in range(0, 320, 20)]
            assert max(values) - min(values) > .15
    bpy.data.images.remove(image)
assert 'GLB reopened' in request('install', ticket=token, export=False)['say']
refused(lambda: request('install', ticket=token, export=False), 'changed')
assert len(ctx.selected_objects) == 4 and original not in ctx.selected_objects
assert vertices == [v.co for v in original.data.vertices]
lid = ctx.scene.objects['Lid']
assert lid.parent.animation_data.action.name.startswith('Open')
assert abs(lid.parent.location.y - .3) < 1e-5
ctx.scene.frame_set(25)
assert lid.matrix_world.translation.z > .65
ctx.scene.frame_set(1)
assert 'FBX reopened' in bridge.roundtrip(ctx, ctx.selected_objects, 'roblox', 'fbx', False)
original.select_set(True)
refused(lambda: request('export', engine='roblox', format='fbx'), 'whole game asset')
original.select_set(False)
print('PASS: four views, stale request, geometry, isolated selection, hinge and reopened FBX/GLB')

for kind, axis, amount in [('swing', 'Y', 35), ('turn', 'Z', 360), ('hover', 'Z', .4)]:
    with bridge.studio(ctx):
        design = solids(f'+Part gem 36b3ff 0 0 1 .4 .4 1\n@ {kind} {axis} {amount} 0 0 1')
        joint, prop = bridge.assemble(ctx, design)
        start = prop.matrix_world.copy()
        ctx.scene.frame_set(13)
        assert joint.animation_data.action.name.lower().startswith(kind) and prop.matrix_world != start

with bridge.studio(ctx) as scene:
    duplicate = bridge.solid('box', (1, 1, 1), (0, 0, 0))
    obj = bpy.data.objects.new('Broken', duplicate)
    scene.collection.objects.link(obj)
    duplicate.flip_normals()
    refused(lambda: bridge.check_mesh(duplicate), 'Inward')
    duplicate.flip_normals()
    duplicate.vertices[1].co = duplicate.vertices[0].co
    refused(lambda: bridge.check_mesh(duplicate), 'Doubled')
    duplicate.vertices.add(1)
    refused(lambda: bridge.check_mesh(duplicate), 'Loose')
print('PASS: swing, turn, hover, inward, doubled and loose vertex controls')

for obj in ctx.selected_objects:
    obj.select_set(False)
ctx.view_layer.objects.active = original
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
assert 'FBX reopened' in request('install', ticket=token, export=False)['say']
assert ctx.active_object != original and ctx.active_object.data != original.data
assert list(original.data.materials) == old_materials and vertices == [v.co for v in original.data.vertices]
assert not original.data.uv_layers and ctx.active_object.data.uv_layers.active
print('PASS: weathering made an independent copy, original unchanged')
assert ctx.active_object.location.x > original.location.x
assert 'FINISHED' in bpy.ops.ed.undo()
assert 'Worn Sword' not in ctx.scene.objects and 'Sword' in ctx.scene.objects

trees = solids('Oak oak 6c9623 -2 0 .1 2 2 3\nFir pine 246633 2 0 .6 2 2 4')
requirements('Make a set of trees five metres tall', trees)
bridge.seat(trees)
with bridge.studio(ctx):
    planted = bridge.assemble(ctx, trees)
    _, coords = bridge.audit(ctx, planted, 'unity')
    assert abs(max(v.z for v in coords) - 5) < .001
    for trunk in (obj for obj in planted if 'Bark' in obj.name):
        assert abs(trunk.location.z) < .001

built = solids('Gem gem 801544 0 0 0 .4 .3 .5\nPlinth box ffc933 0 0 .6 .6 .6 .3')
bridge.seat(built)
assert abs(built['parts'][1][6] - .5) < .0001
before = len(ctx.scene.objects)
bridge.assemble(ctx, built, install=True)
for count in (before + 1, before):
    assert 'FINISHED' in bpy.ops.ed.undo()
    assert len(ctx.scene.objects) == count
print('PASS: ground disconnected parts, size a set in metres and undo one part at a time')

with bridge.studio(ctx):
    wish = 'Make a treasure chest with gold bands that opens'
    box = solids(layout(wish))
    requirements(wish, box)
    bridge.validate_design(box, 'godot')
    body = bridge.assemble(ctx, box)
    bands = [obj for obj in body if '.Band' in obj.name]
    assert len(bands) == 2 and all(obj.active_material.metallic > .5 for obj in bands)
    bridge.audit(ctx, body, 'godot')
    # Hold the same geometry to a deliberately too-small budget.
    old = bridge.LIMITS['godot']
    try:
        bridge.LIMITS['godot'] = 100
        refused(lambda: bridge.audit(ctx, body, 'godot'), 'triangle asset budget')
    finally:
        bridge.LIMITS['godot'] = old
    joint = next(o for o in body if o.type == 'EMPTY')
    latch = next(o for o in body if '.Latch' in o.name)
    assert latch.parent == joint
    ctx.scene.frame_set(25)
    assert latch.matrix_world.translation.z > .9
print('PASS: chest trim, moving clasp, reject over-budget geometry')

with bridge.studio(ctx):
    wish = 'Make a copper-trimmed domed chest that opens ninety degrees with glowing loot'
    design = solids(layout(wish))
    requirements(wish, design)
    bridge.validate_design(design, 'unity')
    bridge.seat(design)
    objects = bridge.assemble(ctx, design)
    bridge.audit(ctx, objects, 'unity')
    top = next(o for o in objects if '.Lid' in o.name)
    assert len(set(round(v.co.z, 3) for v in top.data.vertices)) >= 5
    assert top.parent and abs(design['motion'][2] + 90) < .01
    assert all(o.active_material.metallic > .5 for o in objects if '.Band' in o.name)
    ctx.scene.frame_set(25)
    assert abs(top.matrix_world.to_euler().x + 1.5708) < .001
    ctx.scene.frame_set(1)
    for obj in objects:
        obj.select_set(True)
    ctx.view_layer.objects.active = top
    assert 'FBX reopened' in bridge.roundtrip(ctx, objects, 'unity', 'fbx', False)
print('PASS: curved lid and exact hinge angle')

for order in ('A curved saber that swings', 'A row of five willow trees', 'A grove of six palm trees',
              'A small village square with six cottages, a market stall, a well and four benches'):
    design = solids(layout(order))
    requirements(order, design)
    bridge.validate_design(design, 'godot')
    bridge.seat(design)
    with bridge.studio(ctx):
        objects = bridge.assemble(ctx, design)
        bridge.audit(ctx, objects, 'godot')
        if 'trees' in order:
            assert len([o for o in objects if 'Bark' in o.name]) == (6 if 'palm' in order else 5)
        if 'saber' in order:
            blade = next(o for o in objects if '.Blade' in o.name)
            assert blade.parent and len(set(round(v.co.x, 3) for v in blade.data.vertices)) >= 6
        if 'village' in order:
            assert len([o for o in objects if '.Door' in o.name]) == 6
print('PASS: curved blade, distinct tree species, village with six houses')
