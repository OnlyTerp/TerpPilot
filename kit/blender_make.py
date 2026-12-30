"""Props from the library without a window, for other tools and tests.

blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P kit/blender_make.py -- design.json chest.glb [godot|unity|roblox] [picture.png]
blender -b --factory-startup -P kit/blender_make.py -- list

A design: {"items": [{"model": "chest", "kind": "wood", "size": {"width": 1}, "colors": {"trim": "c9793fm"}, "action": ["open"], "degrees": 110}]}
blender_props.py says what each model takes, blender_pilot.validate_design what a design may hold.
"""
import base64
import json
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kit import blender_pilot as pilot, blender_props as props

args = sys.argv[sys.argv.index('--') + 1:]
if args == ['list']:
    for name, model in props.catalog().items():
        print(name, '|', ', '.join(f"{k} {'x'.join(f'{v:g}' for v in size)}" for k, size in model['kinds'].items()), '|', ' '.join(model['colors']), '|', ' '.join(model['options']))
    sys.exit()
design, out = json.loads(Path(args[0]).read_text('utf-8')), Path(args[1]).resolve()
engine, *picture = args[2:] or ['']
ctx = bpy.context
pilot.validate_design(design, engine)
with pilot.studio(ctx) as stage:
    made = pilot.assemble(ctx, design)
    say, points = pilot.audit(ctx, made, engine)
    for obj in made:
        obj.select_set(True)
    ctx.view_layer.objects.active = made[0]
    done = pilot.roundtrip(ctx, made, engine, out.suffix[1:].lower(), False, out)
    if picture:
        Path(picture[0]).write_bytes(base64.b64decode(pilot.pictures(stage, points)))
print('MADE', out.name, say, done)
