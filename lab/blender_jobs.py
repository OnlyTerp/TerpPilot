"""blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P lab/blender_jobs.py"""
import math
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace

import bpy

if not (bpy.app.background and '--factory-startup' in sys.argv and '--disable-autoexec' in sys.argv and not bpy.data.filepath):
    raise RuntimeError('Use an empty factory session with auto-execution disabled.')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kit import blender_pilot as bridge
from addons.blender.addon import Addon

ctx = bpy.context
window = SimpleNamespace(app='blender.exe', at={})
host = SimpleNamespace(result=lambda status, say, proof: say)
addon = Addon(host)


def deliver(at, command):
    bridge.working = True
    try:
        return bridge.dispatch(ctx, dict(hwnd=0, command=command))
    finally:
        bridge.working = False


def say(text):
    host.order = text
    step = addon.quick(text, window)
    assert step, text
    report = addon.serve(step, window)
    print(text, report, flush=True)
    return report


def check():
    obj = ctx.object
    obj.name = 'Blade'
    obj.scale.z = 2
    ctx.view_layer.update()
    base = obj.location.z - obj.dimensions.z / 2
    say('Lengthen the selected blade by 10 percent, then change your mind and make it 25 percent from the bottom')
    assert abs(obj.dimensions.z - 5) < .001 and abs(obj.location.z + min(v.co.z for v in obj.data.vertices)*2 - base) < .001
    say('Put the origin at its feet and turn from +Y to face forward along -Y')
    assert abs(obj.location.z - base) < .001 and abs(abs(obj.rotation_euler.z) - math.pi) < .001
    mesh = bridge.source_geometry(obj)
    say('Export three separate GLB files colored silver, purple and red; change your mind about the red file and replace it with blue instead')
    files = list(bridge.exports().glob('*/*.glb'))
    assert {p.stem for p in files} == {'silver', 'purple', 'blue'} and mesh == bridge.source_geometry(obj)
    bpy.ops.mesh.primitive_cube_add()
    lid = ctx.object
    lid.name = 'Hatch'
    bridge.finish(lid, dict(color='gold', finish='metal'))
    say('Animate the hatch on local X from 35 to 70 degrees, frames 1 to 48; change the final frame to 18. Export animated GLB.')
    assert tuple(lid.animation_data.action.frame_range) == (1, 18)
    ctx.scene.frame_set(1)
    assert abs(lid.rotation_euler.x - math.radians(35)) < .001
    ctx.scene.frame_set(18)
    assert abs(lid.rotation_euler.x - math.radians(70)) < .001
    assert len(list(bridge.exports().glob('*.glb'))) == 1
    ctx.scene.frame_set(1)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32)
    body = ctx.object
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8)
    face = ctx.object
    face.name = 'Face'
    before = bridge.source_geometry(face)
    body.select_set(True)
    say('Set a total triangle ceiling of 3500, then lower that ceiling to 2k for Roblox without touching Face')
    assert not face.modifiers and before == bridge.source_geometry(face)
    assert bridge.triangles(body.evaluated_get(ctx.evaluated_depsgraph_get()).data) + bridge.triangles(face.data) < 2000
    old = body.active_material
    try:
        say('Give all selected boards the same worn wood')
    except ValueError as exc:
        assert 'kind' in str(exc)
    else:
        raise AssertionError('mixed selection accepted')
    assert body.active_material == old
    say('Give all selected objects the same worn wood')
    assert body.active_material == face.active_material and body.active_material.roughness > .8
    say('Rename the selected objects using prefix Field and number them starting at 1')
    assert {face.name, body.name} == {'Field_001', 'Field_002'} and bridge.source_geometry(face) == before
    back = addon.way_back({})
    deliver({}, dict(action='undo', mark=back['mark']))
    assert 'Field_001' not in ctx.scene.objects and 'Face' in ctx.scene.objects
    assert ctx.scene.objects['Face'].active_material.name.startswith('Worn wood')
    print('PASS: selection, shared material, count, base, protected face, keys and four re-imports')


def game_meshes():
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16)
    source = ctx.object
    source.scale = (3, 1, 2)
    try:
        say('Set the selected chair to 3 meters tall, apply scale and put pivot at bottom')
    except ValueError as exc:
        assert 'named part' in str(exc)
    else:
        raise AssertionError('resized a different mesh')
    assert tuple(source.scale) == (3, 1, 2)
    say('Set this to 1.6 meters tall for Godot with applied scale and a bottom pivot')
    assert tuple(source.scale) == (1, 1, 1) and abs(source.dimensions.z - 1.6) < .001
    assert abs(source.location.z + 2) < .001
    original = bridge.source_geometry(source)
    for shape in ('convex hull', 'box'):
        before = set(ctx.scene.objects)
        say(f'Make a separate {shape} collision mesh for the selection')
        added, = set(ctx.scene.objects) - before
        assert added.hide_render and added.display_type == 'WIRE'
        assert (added.dimensions - source.dimensions).length < .001
        assert (bridge.triangles(added.data) == 12) == (shape == 'box')
    before = set(ctx.scene.objects)
    say('Create two lower detail LOD copies of the selected prop')
    graph = ctx.evaluated_depsgraph_get()
    small, medium = sorted(bridge.triangles(o.evaluated_get(graph).data) for o in set(ctx.scene.objects) - before)
    assert 0 < small < medium < bridge.triangles(source.data)
    assert original == bridge.source_geometry(source)
    bpy.ops.mesh.primitive_cube_add()
    obj = ctx.object
    for color in ('red', 'green'):
        bridge.finish(obj, dict(color=color, finish='matte'))
        image = bpy.data.images.new(color, width=8, height=8)
        image.generated_color = (*bridge.COLORS[color], 1)
        tree = obj.active_material.node_tree
        tex = tree.nodes.new('ShaderNodeTexImage')
        tex.image = image
        shader = next(n for n in tree.nodes if n.type == 'BSDF_PRINCIPLED')
        tree.links.new(tex.outputs['Color'], shader.inputs['Base Color'])
    for index, face in enumerate(obj.data.polygons):
        face.material_index = index % 2
    for item in obj.data.uv_layers.active.data:
        item.uv = (.5, .5)
    say('Bake the selected mesh base color into one atlas for Roblox')
    assert len(obj.data.materials) == 1
    sheet, = bridge.textures([obj])
    assert sheet.packed_file and tuple(sheet.size) == (16, 8)
    for index, face in enumerate(obj.data.polygons):
        x = int(obj.data.uv_layers.active.data[face.loop_start].uv.x * sheet.size[0])
        assert sheet.pixels[4 * x + index % 2] > .5
    print('PASS: game scale, pivot, hull, box, both LODs and baked texels')
    render = ctx.scene.render
    render.resolution_x = render.resolution_y = 640
    say('Give this scene evening lighting and render a PNG')
    picture, = bridge.exports().glob('*.png')
    with picture.open('rb') as f:
        f.seek(16)
        assert int.from_bytes(f.read(4), 'big') == int.from_bytes(f.read(4), 'big')
    assert render.resolution_x == render.resolution_y == 640
    print('PASS: kept square camera and original resolution settings')


with tempfile.TemporaryDirectory() as folder:
    os.environ.update(LOCALAPPDATA=folder, HOME=folder, USERPROFILE=folder)
    addon.exchange = deliver
    bridge.register()
    try:
        check()
        game_meshes()
    finally:
        bridge.unregister()
