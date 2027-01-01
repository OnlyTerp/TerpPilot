"""Spoken requests through the add-on loader. No Blender, windows or user data needed."""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(next(p / "kit" for p in Path(__file__).resolve().parents if (p / "kit" / "practice.py").is_file())))
from practice import load

addon, host = load(__file__)
window = SimpleNamespace(app="blender.exe", at=dict(pid=29, window_id=81))
other = SimpleNamespace(app="notepad.exe", at=dict(pid=30, window_id=82))
seen = []


def exchange(at, command):
    assert at == window.at
    seen.append(command)
    return dict(say="Read from Blender", mark="test" if command["action"] == "move" else "")


host.order = "Add a cone."
with tempfile.TemporaryDirectory() as empty, patch.dict(os.environ, LOCALAPPDATA=empty):       # no helper in this Blender: handed on, not failed
    try:
        addon.real.serve(addon.quick("Add a cone.", window), window)
    except RuntimeError as e:
        assert e.untouched, e
    else:
        raise AssertionError("it has no helper to do that with")
addon.real.exchange = exchange


def ask(text):
    host.order = text
    step = addon.quick(text, window)
    assert step and step.get("more"), text
    assert addon.serve(step, window) == "Read from Blender"
    return seen[-1]


assert ask("Blender, slide this one on X by minus forty-five centimeters.") == dict(action="move", axis="X", value=-.45, metric=True)
back = addon.way_back({"do": "blender"})
assert ask("Move it two on Z, no, three")["value"] == 3
assert ask("Rotate it thirty degrees around Y") == dict(action="rotate", axis="Y", value=30)
for said, value in (("one hundred eighty", 180), ("one hundred and eighty", 180), ("a hundred", 100), ("two hundred seventy", 270), ("three hundred and sixty", 360), ("minus one hundred thirty five", -135), ("twenty two and a half", 22.5), ("one and a quarter", 1.25), ("one point two five", 1.25), ("ninety", 90)):
    assert ask(f"Rotate it {said} degrees around Z") == dict(action="rotate", axis="Z", value=value), said
assert ask("move it up one and a half meters")["value"] == 1.5
assert ask("bevel it by one point five three segments") == dict(action="bevel", edges=False, segments=3, value=1.5, metric=False)
assert ask("scale it by two and three quarters")["value"] == 2.75
assert ask("move it up three quarters of a meter")["value"] == .75 and ask("extrude this by one half meter")["value"] == .5
assert ask("make it one hundred fifty percent bigger")["value"] == 2.5
assert ask("make it twenty percent smaller")["value"] == .8
assert ask("make that one twice as big")["value"] == 2
assert ask("select that mesh") == dict(action="point")
assert ask("scale this by 0.25 on X")["axis"] == "X"
assert ask("rename that one to Rail.002")["name"] == "Rail.002"
assert ask("Blender, select the hinge instead")["name"] == "hinge"
assert ask("extrude the top face up half a meter")["value"] == .5
assert ask("bevel these edges by 2 mm")["value"] == .002
assert ask("bevel this edge")["edges"]
assert ask("make it blue metal")["color"] == "blue"
assert ask("export it for Godot")["format"] == "glb"
assert ask("export this as an FBX for Unity")["format"] == "fbx"
assert ask("what's wrong with this mesh?")["action"] == "inspect"
assert addon.way_back({"do": "blender"}) == {}
assert ask("undo all of it in one go")["action"] == "undo"
assert ask("Blender, undo all the voice edits.") == dict(action="undo")
assert ask("Create a UV sphere at the 3D cursor.") == dict(action="add", shape="uv sphere")
assert ask("Add a cone.") == dict(action="add", shape="cone")
assert ask("Show the front view.") == dict(action="view", side="front")
assert ask("Switch to top view.") == dict(action="view", side="top")
assert back.get("mark"), back
count = len(seen)
for phrase in ("move it up two", "Blender, make it green", "rename this to Tree"):
    assert not addon.quick(phrase, other) and not addon.quick(phrase, None)
for phrase in ("delete this", "send the export to Pat", "move it up two then publish", "move it up 2 or 3", "move it up one hundred and delete it", "rotate it one hundred and",
               "select the top face", "select that edge", "select those vertices",
               "add a cube at the origin", "add a plane and save", "add a cone modifier", "switch to the front camera",
               "add a script", "show the top view then delete this", "add a sphere to the list",
               "don't rotate this", "scale it by 0", "scale it by -1", "move it on X by nan", "select all",
               "bevel it with 900000 segments", "rename it to ../file", "export this to C:/stuff", "run this Python"):
    assert not addon.quick(phrase, window), phrase
    host.order = phrase
    try:
        addon.serve(dict(do="blender", action="export", code="raise Exception()"), window)
    except RuntimeError:
        pass
    else:
        raise AssertionError(phrase)
assert len(seen) == count
host.order = "make it red"
try:
    addon.serve(dict(do="blender", action="move", value=400, code="raise Exception()"), window)
except RuntimeError:
    pass
assert len(seen) == count
seen.clear()
for phrase in ("pick a song", "grab a coffee with Lena at three", "call this meeting off", "select my font"):
    assert not addon.quick(phrase, window), phrase
assert ask("grab the thing under my mouse") == dict(action="point")
seen.clear()
# Words no rule knows. The planner's sentence goes through the same parser, and his own words win where they fit one
host.order = "get rid of half the triangles and flip it over the x axis"
for say, action in (("make this low poly", "low"), ("mirror this on x", "mirror"), ("check this mesh (counts triangles too)", "inspect")):
    assert addon.serve(dict(do="blender", words=say), window) and seen.pop()["action"] == action
host.order = "make it red"
assert addon.serve(dict(do="blender", words="export this as fbx for unity"), window) and seen.pop() == dict(action="material", color="red", finish="")
for order, say in (("tidy up", "delete everything"), ("tidy up", "import os"), ("tidy up", ""), ("", "make this low poly")):
    host.order = order
    try:
        addon.serve(dict(do="blender", words=say), window)
    except RuntimeError:
        assert not seen
    else:
        raise AssertionError(say)
assert not host.steps and not host.asked
print("Blender: spoken units, corrections, scope, no invented steps or code")
