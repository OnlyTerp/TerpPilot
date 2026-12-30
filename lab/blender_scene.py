"""On a disposable Windows desktop: blender --factory-startup --disable-autoexec -P lab/blender_scene.py

Needs a real foreground window and undo stack. Do not run in an existing Blender session.
"""
import ctypes
from pathlib import Path
import sys
import time
import traceback

import bpy

if ('--factory-startup' not in sys.argv or '--disable-autoexec' not in sys.argv or bpy.data.filepath
        or Path(sys.argv[-1]).resolve() != Path(__file__).resolve()):
    raise RuntimeError('Start Blender with factory settings, no project and autoexec off.')

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kit import blender_pilot as bridge

ctx = bpy.context


def request(action, **fields):
    return bridge.work(dict(hwnd=ctypes.windll.user32.GetForegroundWindow(), until=time.monotonic() + 1,
                            command=dict(action=action, **fields)))


def refused(action, **fields):
    try:
        request(action, **fields)
    except ValueError as exc:
        return str(exc)
    raise AssertionError(f'{action} should have been refused')


def check():
    assert ctx.object.name == 'Cube' and len(ctx.scene.objects) == 3
    bpy.data.objects['Camera'].select_set(True)
    assert 'one mesh' in refused('move', value=2, axis='Z', metric=False)
    bpy.data.objects['Camera'].select_set(False)
    assert ctx.object.location.z == 0
    assert 'exact' in refused('select', name='missing')
    assert 'Select a face' in refused('extrude', top=False, metric=False, value=2)
    mark = request('move', value=2, axis='Z', metric=False)['mark']
    assert ctx.object.location.z == 2
    assert 'safely' in refused('undo', mark='wrong')
    # Numeric fields can add an undo step without changing WindowManager.operators[-1].
    ctx.object.location.x = 7
    ctx.view_layer.update()
    bpy.ops.ed.undo_push(message='Hand edit')
    assert 'safely' in refused('undo', mark=mark)
    assert tuple(ctx.object.location) == (7, 0, 2)
    old_material = ctx.object.active_material.name
    request('scale', value=3, axis='X')
    request('material', color='green', finish='metal')
    request('bevel', segments=3, value=.1, metric=False, edges=False)
    assert ctx.object.scale.x == 3 and ctx.object.modifiers[0].segments == 3
    assert ctx.object.active_material.metallic == 1
    request('undo')
    assert tuple(ctx.object.location) == (7, 0, 2) and ctx.object.scale.x == 1 and not ctx.object.modifiers
    assert ctx.object.active_material.name == old_material
    assert 'safely' in refused('undo')
    assert 'unchanged' in refused('scale', value=1, axis='X')
    assert 'supported' in refused('add', shape='python')
    ctx.scene.cursor.location = (2, 3, 4)
    for count, shape in enumerate(('plane', 'cone', 'cube', 'uv sphere', 'ico sphere', 'torus', 'cylinder'), 4):
        request('add', shape=shape)
        assert len(ctx.scene.objects) == count and tuple(ctx.object.location) == (2, 3, 4)
    request('undo')
    assert len(ctx.scene.objects) == 3 and ctx.object.name == 'Cube'
    for side in ('front', 'back', 'top', 'bottom', 'right', 'left'):
        request('view', side=side)
        assert 'Already' in refused('view', side=side)


def run():
    try:
        check()
        print('PASS: mesh selection, stale and grouped undo, transforms, material, bevel, shapes, views', flush=True)
    except Exception:
        traceback.print_exc()
        sys.exit(1)
    bridge.unregister()
    bpy.ops.wm.quit_blender()


bridge.register()
bpy.app.timers.register(run, first_interval=1.5)
