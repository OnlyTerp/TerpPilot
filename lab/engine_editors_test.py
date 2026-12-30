"""Project installation, target and approval boundaries. For actual editor API stand-ins see lab/editors/prove.py."""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import editorlink
import engine
import pc


def refuse(fn, kind=pc.Trouble):
    try:
        fn()
    except kind:
        return
    raise AssertionError('unexpected delivery')


def check(root, which, app, path):
    folder = root / which
    target = folder / path
    target.parent.parent.mkdir(parents=True)
    window = Fake(app=app, at={'pid': 307})
    cards = []
    host = Fake(approve=lambda *args: cards.append(args) or False, desktop=Fake(current=lambda: window), by_phone=False)
    game = engine.Engine(host)
    project = (which, str(folder), app)
    with patch.object(engine, 'project', return_value=project):
        for text in ('Show my mail', 'Play music', 'Rename this file to door', 'Move this window left',
                     'Build my website', 'Make a cube and send it', 'Run a script', 'Delete the scene'):
            assert not game.quick(text, window), text
        host.asked = 'Add a point light'
        place = game.quick(host.asked, window)
        assert place and place['operation'] == dict(op='add', kind='pointlight', name='PointLight')
        assert not game.quick('Move Door to z 3 y 4 x 5', window)
        # Words that belong to the rest of a request, or point at something, are never part of a name.
        for text in ('Create a new scene called dungeon_04 from the template', 'Rename this variable to ammo count', 'Add a box collider to the crate prefab',
                     'Scale the tree prefabs down by ten percent', 'Add a skybox material to the night level', 'Open the level blueprint for the test arena',
                     'Rename that door to Exit', 'Make the health bar sprite scale from the left edge', 'Create a scene called Cave with two lights'):
            assert not game.quick(text, window), text
        assert game.quick('Create a new scene called dungeon_04', window)['operation'] == dict(op='new', name='Dungeon04')
        assert game.quick('Rename Point A to Point B', window)['operation'] == dict(op='rename', name='PointA', other='PointB')
        assert game.quick('Rename this to ammo count', window)['operation'] == dict(op='rename', name='@', other='AmmoCount')
        # The second half must follow the object, not the current selection.
        host.asked = 'Move the leftmost light up 4 units and double its intensity'
        pair = game.quick(host.asked, window)
        assert pair, f'{which}: lost the two-part edit'
        assert game.quick('Make Smoke play three times faster', window), which
        assert not game.quick('Set the walking speed of Smoke to 2', window)
        assert not game.quick('Set the walk speed of Smoke to 2', window)
        assert not game.quick('Move Smog to 5 0 2 relative to Camera', window)
        assert not game.quick('Set Smoke position to 3 4 5 relative', window)
        assert game.quick('Shift Smoke left by 5, relative to where it is', window)
        assert not game.quick('Move Door up 4 units and build the lighting', window)
        assert not game.quick('Move Door up 4 units and delete it', window)
        assert not game.quick('Make Door bigger and send it to Sam', window)
        assert not game.quick('Make this window bigger', window)
        assert not game.quick('Set Door to 4 and save the project', window)
        assert not game.quick('Create a camera named Eye then import the folder', window)
        forged_pair = dict(pair, operation=dict(op='batch', steps=[dict(op='build')]))
        refuse(lambda: game.serve(forged_pair, window))
        assert not cards
        assert not game.quick('Rename the folder to Cash', window)
        assert not game.quick('Create a scene named ../../Cash', window)
        host.asked = 'Install your editor helper'
        step = game.quick(host.asked, window)
        assert step, f'{which}: no way to ask for the helper'
        serve = lambda: game.serve(step, window)
        refuse(serve, pc.Declined)
        assert len(cards) == 1 and not target.exists()
        host.approve = lambda *args: cards.append(args) or True
        host.asked = 'Find a file'
        refuse(serve)
        host.asked = 'Install your editor helper'
        host.by_phone = True
        refuse(serve)
        host.by_phone = False
        with patch.object(engine, 'project', return_value=(which, str(root), app)):
            refuse(serve)
        assert len(cards) == 1 and not target.exists()
        host.approve = lambda *args: game.stop() or True
        refuse(serve)
        assert not target.exists()
        host.approve = lambda *args: cards.append(args) or True
        serve()
        assert len(cards) == 2 and target.is_file()
        serve()
        assert len(cards) == 2
        # The consumer can be busy or disappear before taking the request. Do not
        # replace its current message or leave a cancelled edit for a later frame.
        box = root / 'TerpPilot/Editors/307' / ('0' * 32)
        box.mkdir(parents=True, exist_ok=True)
        (box.parent / 'ready').write_text(box.name, 'ascii')
        def timed_out():
            editorlink.ask(game, game.at(window), dict(op='add', kind='camera', name='Eye'), seconds=0)
        (box / 'ask').write_text('another request')
        refuse(timed_out)
        assert (box / 'ask').read_text() == 'another request'
        (box / 'ask').unlink()
        refuse(timed_out)
        assert not list(box.iterdir())
        host.asked = 'Add a camera named Eye'
        forged = game.quick(host.asked, window)
        forged['operation'] = dict(op='build')
        refuse(lambda: game.serve(forged, window))
        assert len(cards) == 2 and not list(box.iterdir())
        host.asked = 'Install your editor helper'
        original = target.read_bytes()
        target.write_bytes(b'personal script')
        refuse(serve)
        host.asked = 'Take your helper out of this project'
        step = game.quick(host.asked, window)
        refuse(serve)
        assert target.read_bytes() == b'personal script'
        target.write_bytes(original)
        host.approve = lambda *args: False
        refuse(serve, pc.Declined)
        assert target.exists()
        host.approve = lambda *args: True
        serve()
        assert not target.exists()
        # A project switch during the card cancels even an accepted install.
        host.asked = 'Install your editor helper'
        step = game.quick(host.asked, window)
        other = root / 'other' / which
        (other / path).parent.parent.mkdir(parents=True)
        with patch.object(engine, 'project', return_value=project) as current:
            def switch(*args):
                current.return_value = (which, str(other), app)
                return True
            host.approve = switch
            refuse(serve)
            assert current.return_value[1] == str(other) and not target.exists() and not (other / path).exists()
        print('PASS', which, 'install once, refusal, change of mind, wrong project, changed file and removal')


with tempfile.TemporaryDirectory() as own, patch.dict(os.environ, LOCALAPPDATA=own):
    check(Path(own), 'unity', 'Unity.exe', 'Assets/Editor/TerpPilotBridge.cs')
    check(Path(own), 'unreal', 'UnrealEditor.exe', 'Content/Python/init_unreal.py')
