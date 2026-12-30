"""Linux: python3 lab/elsewhere.py lab/editors/prove.py [blind.json]. Needs mono-devel.

Install via Engine, then run the installed scripts against stateful API stand-ins.
An optional file contains one independent writer's 30 uninspected utterances, in BLIND order.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'src'))
import editorlink
import engine
import pc
import reflex
import words

# Utterance, independently observed field, expected value. A leading '?' also checks spoken readback.
UNITY = [
    ('Show me the last compiler error', '?Player.cs, line 37', 'CS1002'),
    ('Enter play mode', 'playing', True),
    ('Stop the game', 'playing', False),
    ('Create an empty game object named Rover', 'Rover', 'Empty'),
    ('Rename it to Buggy', 'Buggy', 'Empty'),
    ('Move Buggy to 1, 2, -3', 'Buggy.position', [1, 2, -3]),
    ('Move it up by two units', 'Buggy.position', [1, 4, -3]),
    ('Rotate Buggy to 0 45 0', 'Buggy.rotation', [0, 45, 0]),
    ('Scale Buggy to 2 2 2', 'Buggy.scale', [2, 2, 2]),
    ('Add a rigid body to Buggy', 'Buggy.Rigidbody', True),
    ('Set the mass of Buggy to 2.5', 'Buggy.mass', 2.5),
    ('What is the mass of Buggy?', '?Buggy mass', '2.5'),
    ('Turn off gravity on Buggy', 'Buggy.useGravity', False),
    ('Enable kinematic on Buggy', 'Buggy.isKinematic', True),
    ('Give Buggy a box collider', 'Buggy.BoxCollider', True),
    ('Set trigger on Buggy to true', 'Buggy.isTrigger', True),
    ('Create a sphere called Marble', 'Marble', 'Sphere'),
    ('Set the radius of Marble to 3', 'Marble.radius', 3),
    ('Create a cube named Block', 'Block', 'Cube'),
    ('Add a camera to Block', 'Block.Camera', True),
    ('Set the field of view on Block to 85 degrees', 'Block.fieldOfView', 85),
    ('Attach a light to Door', 'Door.Light', True),
    ('Set intensity of Door to four', 'Door.intensity', 4),
    ('Set the range of Door to twelve', 'Door.range', 12),
    ('Put an audio source on Buggy', 'Buggy.AudioSource', True),
    ('Set the volume of Buggy to 0.25', 'Buggy.volume', .25),
    ('Set the pitch of Buggy to 1.5', 'Buggy.pitch', 1.5),
    ('Select Buggy', 'selected', 'Buggy'),
    ('Save it as a prefab called Truck', 'Assets/Truck.prefab', True),
    ('Instantiate the Truck prefab as Van', 'Van', 'Prefab'),
    ('Move Van left 3 units', 'Van.position', [-3, 0, 0]),
    ('Disable mipmaps for Grass', 'mipmaps', False),
    ('Enable read write on Grass', 'readable', True),
    ('Turn off sRGB on Grass', 'srgb', False),
    ('Save the current scene', 'saved', 'Assets/Main.unity'),
    ('Create a new scene named Garage', 'scene', 'Assets/Garage.unity'),
    ('Add a plane named Floor', 'Floor', 'Plane'),
    ('Save this scene', 'saved', 'Assets/Garage.unity'),
    ('Open the Main scene', 'scene', 'Assets/Main.unity'),
    ('Build the game for Windows', 'built', 'Assets/Main.unity'),
]
UNREAL = [
    ('Show me the last error', '?Enemy.cpp', 'line 91'),
    ('Start play in editor', 'playing', True),
    ('End PIE', 'playing', False),
    ('Spawn a point light named Lamp', 'Lamp', 'PointLight'),
    ('Rename it to Torch', 'Torch', 'PointLight'),
    ('Move Torch to 10 20 30', 'Torch.location', [10, 20, 30]),
    ('Move it up 100 units', 'Torch.location', [10, 20, 130]),
    ('Set intensity on Torch to 500', 'Torch.intensity', 500),
    ('Set attenuation radius on Torch to 700', 'Torch.attenuation_radius', 700),
    ('Create a camera actor called Eye', 'Eye', 'CameraActor'),
    ('Set the FOV of Eye to 65', 'Eye.field_of_view', 65),
    ('Select Torch', 'selected', 'Torch'),
    ('Place a player start named Spawn', 'Spawn', 'PlayerStart'),
    ('Add the Pickup blueprint as Gem', 'Gem', 'Pickup'),
    ('Scale Gem to 2 3 4', 'Gem.scale', [2, 3, 4]),
    ('Save the level', 'saved', '/Game/Main'),
    ('Make a new level called Lobby', 'scene', '/Game/Lobby'),
    ('Load level Main', 'scene', '/Game/Main'),
    ('Build the lighting', 'lighting', True),
    ('Disable sRGB for Grass', 'srgb', False),
]
# Independent cases: actions don't depend on earlier successes, except where Play is followed by Stop.
# A status check or a read is scored on both the field name and value, not merely any answer.
BLIND = [
    ('start playing the project', 'playing', True), ('end play mode', 'playing', False),
    ('read the latest compiler error', '?Player.cs, line 37', 'CS1002'),
    ('create an empty GameObject named Beacon', 'Beacon', 'Empty'),
    ('create a Cube called Wall', 'Wall', 'Cube'), ('create a Sphere called Orb', 'Orb', 'Sphere'),
    ('create a plane named Ground', 'Ground', 'Plane'), ('create a Capsule called Pill', 'Pill', 'Capsule'),
    ('put a new Camera named Watch in the scene', 'Watch.Camera', True),
    ('put a new point light called Glow in the scene', 'Glow.Light', True),
    ('rename Door to Gate', 'Gate', 'Empty'), ('select Player', 'selected', 'Player'),
    ('give Music a BoxCollider', 'Music.BoxCollider', True), ('add Rigidbody to Music', 'Music.Rigidbody', True),
    ('attach AudioSource to Player', 'Player.AudioSource', True), ('set Player Rigidbody mass to 8', 'Player.mass', 8),
    ('disable gravity on Player', 'Player.useGravity', False), ('make Player kinematic', 'Player.isKinematic', True),
    ('set Player BoxCollider isTrigger true', 'Player.isTrigger', True),
    ('put Player at world position X=3 Y=4 Z=5', 'Player.position', [3, 4, 5]),
    ('rotate Sun to 0 90 0 degrees', 'Sun.rotation', [0, 90, 0]), ('set Music scale to 2 2 2', 'Music.scale', [2, 2, 2]),
    ('set Sun light intensity to 12', 'Sun.intensity', 12), ('change range of Sun light to 45', 'Sun.range', 45),
    ('change Main Camera field of view to 70', 'Main Camera.fieldOfView', 70),
    ('change Music audio volume to 0.4', 'Music.volume', .4), ('turn off Grass texture mipmaps', 'mipmaps', False),
    ('make a prefab named Hero from Player', 'Assets/Hero.prefab', True),
    ('instantiate the Chest prefab', 'Chest', 'Prefab'), ('save current scene', 'saved', 'Assets/Main.unity'),
]


@contextmanager
def editor(which):
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, LOCALAPPDATA=tmp):
        root = Path(tmp) / 'Game'
        unity = which == 'unity'
        app = 'Unity.exe' if unity else 'UnrealEditor.exe'
        window = Fake(app=app, at=dict(pid=1))
        approvals = []
        host = Fake(approve=lambda *a: approvals.append(a) or True, desktop=Fake(current=lambda: window), by_phone=False)
        game = engine.Engine(host)
        (root / ('Assets' if unity else 'Content')).mkdir(parents=True)
        with patch.object(engine, 'project', return_value=(which, str(root), app)):
            def ask(text):
                host.asked = reflex.smooth(text)
                host.order = words.order(text)
                step = game.quick(host.asked, window)
                if not step:
                    raise pc.Trouble('unrecognized')
                return game.serve(step, window)
            ask('Install your editor helper')
            assert len(approvals) == 1
            if unity:
                subprocess.run(['mcs', '-define:UNITY_EDITOR', '-r:System.Web.Extensions', '-out:scene.exe', str(HERE / 'Unity.cs'), 'Assets/Editor/TerpPilotBridge.cs'], cwd=root, timeout=15, check=True)
                cmd = ['mono', 'scene.exe']
            else:
                logs = root / 'Saved/Logs'
                logs.mkdir(parents=True)
                (logs / 'Game.log').write_text('LogCompile: Error: C:/Game/Enemy.cpp(91) missing semicolon\n')
                cmd = [sys.executable, str(HERE / 'ue_fixture.py')]
            with subprocess.Popen(cmd, cwd=root, stdout=subprocess.PIPE, text=True, stdin=subprocess.DEVNULL) as child:
                try:
                    window.at['pid'] = child.pid
                    assert child.stdout.readline().strip() == 'ready'
                    def snapshot():
                        if not unity:
                            marker = root / 'snapshot.request'
                            marker.touch()
                            assert game.waited(lambda: not marker.exists(), 1)
                        return json.loads((root / 'snapshot.json').read_text())
                    yield ask, snapshot, root, game, game.at(window), approvals
                finally:
                    child.terminate()
                    child.wait(3)


def run(which, rows, blind=None):
    passed = 0
    with editor(which) as (ask, snapshot, root, game, e, cards):
        if blind is not None:
            ask('Is the game playing?')
        for i, (text, key, expected) in enumerate(rows):
            try:
                before = snapshot() if blind is not None else {}
                answer = ask(text if blind is None else blind[i])
                if key.startswith('?'):
                    ok = key[1:] in answer and expected in answer
                else:
                    state = snapshot()
                    ok = key in state and state[key] == expected and before.get(key) != expected
                if not ok and blind is None:
                    print('Mismatch', text, key, answer)
            except pc.Trouble as why:
                ok = False
                if blind is None: print('Rejected', text, why)
            passed += ok
        print('unseen' if blind is not None else 'authored', which, f'{passed}/{len(rows)}', flush=True)
        if blind is not None: return passed
        if passed != len(rows): return passed
        assert len(cards) == 2
        if which == 'unity':
            assert state['undo'] >= 20 and state['imported'] == 'Assets/Art/Grass.png'
            assert (root / 'Assets/Truck.prefab').read_text() == 'Buggy'
            assert 'Van' in (root / 'Assets/Main.unity').read_text().split(',')
            assert [p.read_text() for p in root.glob('Builds/*/Game.exe')] == ['Assets/Main.unity']
        game.host.approve = lambda *a: False
        try:
            ask(rows[-1 if which == 'unity' else -2][0])
            raise AssertionError('a second build ran without permission')
        except pc.Declined: pass
        def reject(fn):
            try: fn()
            except pc.Trouble: return
            raise AssertionError('unsafe operation accepted')
        def wire(**fields): return editorlink.ask(game, e, fields, 1)
        reject(lambda: wire(op='eval', name='Player' if which == 'unity' else 'Eye', code='print(123)'))
        reject(lambda: wire(op='add', kind='script', name='Injected'))
        reject(lambda: wire(op='add', kind='cube' if which == 'unity' else 'camera', name='../Escape'))
        if which == 'unity':
            reject(lambda: ask('Rename Twin to Other'))
            reject(lambda: ask('Save Buggy as a prefab called Truck'))
            reject(lambda: ask('Set mass of Player to -2'))
            ask('Move Player to 1 2 3')
            reject(lambda: ask('Open scene Garage'))
            assert snapshot()['scene'] == 'Assets/Main.unity'
        else:
            reject(lambda: ask('Open level Lobby'))
            assert snapshot()['scene'] == '/Game/Main'
        print('PASS', which, 'build refusal, unknown operation and type, unsafe name, dirty scene')
    return passed


def grouped(which):
    with patch.dict(os.environ, EDITOR_ROUNDS='1'), editor(which) as (ask, snapshot, root, game, e, cards):
        ask('Select Player')
        initial = snapshot()
        def unchanged(state):
            return {k:v for k,v in state.items() if k not in ('dirty', 'selected')}
        def reverse():
            marker = root / 'undo.request'
            marker.touch()
            assert game.waited(lambda: not marker.exists(), 1)
            assert unchanged(snapshot()) == unchanged(initial)
        # Moving the left cube past the right cube must not retarget the second clause.
        ask('Move the leftmost cube right by 50 and double the size of the leftmost cube')
        after = snapshot()
        where = 'Alder.position' if which == 'unity' else 'Alder.location'
        assert after[where] == ([30, 0, 0] if which == 'unity' else [0, 30, 0])
        assert after['Alder.scale'] == [2]*3 and after['Birch.scale'] == [3]*3
        assert after['undo'] == initial['undo'] + 1
        reverse()
        ask('Set the material on Alder to Copper and make it as big as the other cube')
        after = snapshot()
        assert after['Alder.material'] == 'Copper' and after['Alder.scale'] == [3]*3
        assert after['Birch.material'] == 'Blue'
        reverse()
        ask('Make Sparks play three times faster and change Banner text to Victory')
        after = snapshot()
        speed = 'simulationSpeed' if which == 'unity' else 'custom_time_dilation'
        assert after['Sparks.' + speed] == 3 and after['Banner.text'] == 'Victory'
        reverse()
        ask('Move Birch, the blue cube, to exactly 7, 8, 9 and halve its current size')
        after = snapshot()
        assert after[where.replace('Alder', 'Birch')] == [7, 8, 9] and after['Birch.scale'] == [1.5]*3
        reverse()
        ask("Shift Birch up 8 units relative to where it is and halve its size, both relative")
        after = snapshot()
        assert after[where.replace('Alder', 'Birch')] == ([20, 8, 0] if which == 'unity' else [0, 20, 8])
        assert after['Birch.scale'] == [1.5]*3
        reverse()
        ask('Take the scale from Birch and apply it to Alder')
        assert snapshot()['Alder.scale'] == [3]*3
        reverse()
        ask("Apply Stone as Alder's material and make its scale 2")
        after = snapshot()
        assert after['Alder.material'] == 'Stone' and after['Alder.scale'] == [2]*3
        reverse()
        ask("Set Alder's scale equal to that of the other cube")
        assert snapshot()['Alder.scale'] == [3]*3
        reverse()
        ask("Match Lamp's brightness to Torch's")
        assert snapshot()['Lamp.intensity'] == 10 and snapshot()['Torch.intensity'] == 10
        reverse()
        ask('Give Lamp an intensity of 6 and Torch an intensity of 8')
        after = snapshot()
        assert after['Lamp.intensity'] == 6 and after['Torch.intensity'] == 8
        reverse()
        for text in ('Move the red cube up by 2 and double the brightness of Player',
                     'Move the leftmost cube, Birch, up by 3', 'Double the size of Alder, the blue cube',
                     'Shift the top cube left by 4', 'Make Player as big as the other cube'):
            try:
                ask(text)
            except pc.Trouble as why:
                assert str(why) != 'unrecognized', text
            else:
                raise AssertionError('accepted ' + text)
            assert unchanged(snapshot()) == unchanged(initial)
        assert len(cards) == 1
        print('PASS', which, 'spatial identity, material, one undo, rollback, tied or unrelated descriptions')


if __name__ == '__main__':
    if len(sys.argv) == 2:
        blind = json.loads(Path(sys.argv[1]).read_text('utf-8'))
        assert len(blind) == len(set(blind)) == len(BLIND) == 30
        run('unity', BLIND, blind)
    else:
        assert len(UNITY) == 40 and len(UNREAL) == 20
        passed = run('unity', UNITY) + run('unreal', UNREAL)
        for which in ('unity', 'unreal'):
            grouped(which)
        sys.exit(passed != 60)
