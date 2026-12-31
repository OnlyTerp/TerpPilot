"""blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P lab/blender_model_names.py

An object he names wins over the selection. Blender must neither select it nor guess which duplicate he meant.
"""
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace

import bpy

if not (bpy.app.background and '--factory-startup' in sys.argv and '--disable-autoexec' in sys.argv and not bpy.data.filepath):
    raise RuntimeError('Run only in a disposable factory session.')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from addons.blender.addon import Addon
from kit import blender_pilot as bridge


def check(home):
    ctx = bpy.context
    selected = ctx.object
    selected.name = 'Barrel'
    host = SimpleNamespace(result=lambda status, say, proof='': (status, say))
    addon = Addon(host)
    addon.exchange = lambda at, command: bridge.dispatch(ctx, dict(command=command, hwnd=0))
    window = SimpleNamespace(app='blender.exe', at={})
    exports = home / 'TerpPilot Exports'

    def give(words):
        host.order = words
        reply = addon.serve(dict(do='blender', words='export selection for game'), window)
        assert ctx.object == selected and ctx.selected_objects == [selected]
        return reply

    other = selected.copy()
    other.name = 'Taxi'
    ctx.scene.collection.objects.link(other)
    other.select_set(False)
    ctx.view_layer.update()
    status, text = give('Park the taxi beside the house')
    assert status == 'done' and 'Copy of Taxi,' in text
    path, = exports.glob('*.glb')
    raw = path.read_bytes()
    doc = json.loads(raw[20:20 + struct.unpack_from('<I', raw, 12)[0]])
    assert [node['name'] for node in doc['nodes'] if 'mesh' in node] == ['Taxi']
    print('PASS: the saved file contains only the named object, not the selection')

    second = other.copy()
    ctx.scene.collection.objects.link(second)
    second.select_set(False)
    ctx.view_layer.update()
    status, text = give('Put the taxi in my level')
    assert status == 'nothing' and text.endswith('?') and other.name in text and second.name in text, text
    assert list(exports.iterdir()) == [path]
    print('PASS: two visible matches, no export:', text)
    status, text = give('Put Taxi.023 in my level')
    assert status == 'nothing' and 'taxi.023' in text.lower()
    assert list(exports.iterdir()) == [path]
    status, text = give(f'Put {second.name} in my level')
    assert status == 'done'
    new, = set(exports.iterdir()) - {path}
    raw = new.read_bytes()
    doc = json.loads(raw[20:20 + struct.unpack_from('<I', raw, 12)[0]])
    assert [node['name'] for node in doc['nodes'] if 'mesh' in node] == [second.name]
    other.hide_render = True
    second.hide_set(True)
    status, text = give('I want the taxi in my game')
    assert status == 'nothing' and 'taxi' in text.lower() and 'no visible' in text.lower(), text
    assert set(exports.iterdir()) == {path, new}
    print('PASS: hidden meshes excluded, no substitution:', text)


with tempfile.TemporaryDirectory() as home:
    os.environ.update(HOME=home, USERPROFILE=home, LOCALAPPDATA=home)
    bridge.register()
    try:
        check(Path(home))
    finally:
        bridge.unregister()
