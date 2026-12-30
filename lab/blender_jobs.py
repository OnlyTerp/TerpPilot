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
    obj.name = 'Board'
    obj.scale.z = 2
    ctx.view_layer.update()
    base = obj.location.z - obj.dimensions.z / 2
    say('Lengthen the selected part by 10 percent, actually 25 percent from the bottom')
    assert abs(obj.dimensions.z - 5) < .001 and abs(obj.location.z + min(v.co.z for v in obj.data.vertices)*2 - base) < .001
    say('Put the origin at its feet and turn from +Y to face forward along -Y')
    assert abs(obj.location.z - base) < .001 and abs(abs(obj.rotation_euler.z) - math.pi) < .001
    mesh = bridge.source_geometry(obj)
    say('Export three GLB versions: silver, purple and red, replace red with blue')
    files = list(bridge.exports().glob('*/*.glb'))
    assert {p.stem for p in files} == {'silver', 'purple', 'blue'} and mesh == bridge.source_geometry(obj)
    bpy.ops.mesh.primitive_cube_add()
    lid = ctx.object
    lid.name = 'Hatch'
    bridge.finish(lid, dict(color='gold', finish='metal'))
    say('Animate the hatch on local X by 70 degrees, frames 1 to 18. Export animated GLB.')
    assert tuple(lid.animation_data.action.frame_range) == (1, 18)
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
    say('Get the whole selection under 2k triangles for Roblox without touching Face')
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


with tempfile.TemporaryDirectory() as folder:
    os.environ.update(LOCALAPPDATA=folder, HOME=folder, USERPROFILE=folder)
    addon.exchange = deliver
    bridge.register()
    try:
        check()
    finally:
        bridge.unregister()
