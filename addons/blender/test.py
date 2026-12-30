"""Spoken requests through the add-on loader. No Blender, windows or user data needed."""
import sys
from pathlib import Path
from types import SimpleNamespace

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
assert back.get("mark"), back
count = len(seen)
for phrase in ("move it up two", "Blender, make it green", "rename this to Tree"):
    assert not addon.quick(phrase, other) and not addon.quick(phrase, None)
for phrase in ("delete this", "send the export to Pat", "move it up two then publish", "move it up 2 or 3",
               "select the top face", "select that edge", "select those vertices",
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

for phrase in ("a low-poly tree set for my game", "a treasure chest that opens",
               "a small village square", "make this sword look worn"):
    assert addon.quick(phrase, window) and not addon.quick(phrase, other)
for phrase in ("build a Unity asset then publish it", "create a game asset from the email",
               "create a script for Blender", "make this game brighter", "build a website for Roblox"):
    assert not addon.quick(phrase, window), phrase

host.order = "Blender, build a treasure chest that opens for Godot"
step = addon.quick(host.order, window)
seen.clear()


def handoff(at, command):
    seen.append(command)
    if command["action"] == "begin":
        return dict(ticket="scene")
    assert command["ticket"] == "scene"
    if command["action"] == "draft":
        return dict(picture="isolated", say="52 triangles")
    assert command["action"] == "install"
    return dict(say="Added two parts.")


addon.real.exchange = handoff
try:
    addon.serve(step, window)
except RuntimeError as exc:
    assert "Cancelled" in str(exc)
else:
    raise AssertionError("A no must stop before the model sees anything")
assert len(host.asked) == 1 and not host.minds and [c["action"] for c in seen] == ["begin"]

design = "Base box 804020 0 0 0 1 .6 .5\n+Lid box 805020 0 0 .5 1 .6 .1\n@ open X -95 0 .3 .5"
pictures = []


def answer(text, picture=None):
    pictures.append(picture)
    return dict(text=next(answers))


host.yes = True
host.brain = lambda *args: SimpleNamespace(ask=answer)
answers = iter(["FIX: Lid floating", design, "The hinge is now attached.\n\nOK"])
seen.clear()
assert addon.serve(step, window) == "Added two parts."
assert [c["action"] for c in seen] == ["begin", "draft", "draft", "install"]
assert pictures == ["isolated", None, "isolated"]
assert seen[1]["design"]["motion"][0] == "open"
assert seen[2]["design"]["motion"] == ["open", "X", -95, 0, .3, .5]
assert seen[1]["engine"] == "godot"
assert seen[-1] == dict(action="install", ticket="scene", export=False)
host.order = "Blender, build a cabinet that opens for Godot"
answers = iter(["run python", design, "FIX: wrong size\nOK", design, "missing lid"])
seen.clear()
try:
    addon.serve(step, window)
except RuntimeError as exc:
    assert "three rounds" in str(exc)
else:
    raise AssertionError("Never install a rejected asset")
assert [c["action"] for c in seen] == ["begin", "draft", "draft"]
host.order = "Hey, could you build a tiny gold trimmed chest that opens for Unity and export as GLB?"
answers = iter(["OK"])
seen.clear()
step = addon.quick(host.order, window)
assert step and addon.serve(step, window) == "Added two parts."
assert seen[-1]["export"] == "glb"
host.order = "Blender, build a cabinet that opens for Godot"
answers = iter(["box 847242 0 0 0 .6 .4 .2\n+box a97d43 0 0 .2 .6 .4 .1\n@ open X -95 0 .2 .2"])
seen.clear()


def stop_during_review(text, picture=None):
    if not picture:
        return dict(text=next(answers))
    addon.real.stop()
    return dict(text="OK")


host.brain = lambda *args: SimpleNamespace(ask=stop_during_review)
try:
    addon.serve(step, window)
except RuntimeError as exc:
    assert "Stopped" in str(exc)
else:
    raise AssertionError("A late review cannot override Stop")
assert [c["action"] for c in seen] == ["begin", "draft"]
seen.clear()
host.order = "read my mail in Blender"
try:
    addon.serve(dict(do="blender", words="Build a treasure chest for Godot"), window)
except RuntimeError:
    assert not seen
else:
    raise AssertionError("A planner cannot originate the asset request")
print("Blender: approval, four-view review, revision and hard stop")
