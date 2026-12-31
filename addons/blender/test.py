"""Spoken requests through the add-on loader. No Blender, windows or user data needed."""
import json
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
assert ask("make it twenty percent smaller")["value"] == .8
assert ask("make that one twice as big")["value"] == 2
assert ask("Halve the size of the selected object.") == dict(action="scale", axis="", value=.5)
assert ask("Triple the selection's size") == dict(action="scale", axis="", value=3)
assert ask("Scale the selected mesh to half its size") == dict(action="scale", axis="", value=.5)
assert ask("Shift the selection by minus two thirty five millimeters on Z") == dict(action="move", axis="Z", value=-.235, metric=True)
assert ask("Slide the selected mesh one hundred and ten cm to the left") == dict(action="move", axis="X", value=-1.1, metric=True)
assert ask("Move this one forty cm right") == dict(action="move", axis="X", value=.4, metric=True)
assert ask("Raise the selected mesh twenty cm along Z") == dict(action="move", axis="Z", value=.2, metric=True)
assert ask("Raise this object half a metre") == dict(action="move", axis="Z", value=.5, metric=True)
assert ask("Lower this object down by ten mm on the Z axis") == dict(action="move", axis="Z", value=-.01, metric=True)
assert ask("Nudge this object 25 cm to the right along the X axis") == dict(action="move", axis="X", value=.25, metric=True)
assert ask("Tilt the selected mesh by 60 degrees about Y") == dict(action="rotate", axis="Y", value=60)
assert ask("Double the scale of the selection") == dict(action="scale", axis="", value=2)
assert ask("Could you move my selected mesh up by a metre, please?") == dict(action="move", axis="Z", value=1, metric=True)
assert ask("Nudge the selection 3cm in the negative Y direction") == dict(action="move", axis="Y", value=-.03, metric=True)
assert ask("Slide it along the positive X-axis by three quarters of a meter") == dict(action="move", axis="X", value=.75, metric=True)
assert ask("Turn the selected object one hundred and eighty degrees about the Y-axis") == dict(action="rotate", axis="Y", value=180)
assert ask("Spin the active mesh one eighty degrees about Z") == dict(action="rotate", axis="Z", value=180)
assert ask("Nudge this point zero eight meters down the X axis") == dict(action="move", axis="X", value=-.08, metric=True)
assert ask("Move the selected mesh two point four six metres up the Z axis") == dict(action="move", axis="Z", value=2.46, metric=True)
assert ask("Rotate this one by a quarter turn on the X axis") == dict(action="rotate", axis="X", value=90)
assert ask("Scale the selection by a factor of one point five, thanks") == dict(action="scale", axis="", value=1.5)
assert ask("Make this object half its current size") == dict(action="scale", axis="", value=.5)
assert ask("Insert a cylinder mesh into the scene for me") == dict(action="add", shape="cylinder")
assert ask("select that mesh") == dict(action="point")
assert ask("scale this by 0.25 on X")["axis"] == "X"
assert ask("rename that one to Rail.002")["name"] == "Rail.002"
assert ask("Blender, select the hinge instead")["name"] == "hinge"
assert ask("extrude the top face up half a meter")["value"] == .5
assert ask("bevel these edges by 2 mm")["value"] == .002
assert ask("bevel this edge")["edges"]
assert ask("make it blue metal")["color"] == "blue"
assert ask("export it for Godot")["target"] == "godot"
assert ask("export this for Roblox")["target"] == "roblox"
host.order = "Take my selected model in Blender into Godot, 3 meters long, no, make it 4.2 meters long."
assert addon.serve(dict(do="blender", words="export selection for Godot"), window)
assert (seen[-1]["axis"], seen[-1]["value"]) == ("longest", 4.2)
for sentence in ("scale this by 2", "export selection for Roblox"):
    count = len(seen)
    try:
        addon.serve(dict(do="blender", words=sentence), window)
    except RuntimeError:
        assert len(seen) == count
    else:
        raise AssertionError("planned an edit to his source or another destination")
host.order = "Select the Lantern in Blender, make it 3 meters tall, actually 2 meters tall. Export it for Roblox Studio as one glTF file."
count = len(seen)
try:
    addon.serve(dict(do="blender", words="select Lantern"), window)
except RuntimeError:
    assert len(seen) == count
else:
    raise AssertionError("a game export cannot start by changing the selection")
assert ask("export this as an FBX for Unity")["format"] == "fbx"
assert ask("Export a blue copy 1.5 meters tall as GLB in Props") == dict(action="gamecopy", color="blue", value=1.5, folder="Props")
assert addon.way_back({"do": "blender"}) is None
host.order = "Make a red copy 50 cm tall and export the GLB for Godot in Loot."
assert not addon.quick(host.order, window)
assert addon.serve(dict(do="blender", words="export a red copy 0.5 meters tall as glb in Loot"), window)
assert seen[-1] == dict(action="gamecopy", color="red", value=.5, folder="Loot")
host.order = "Make a gold copy 90 cm tall, actually red and 50 cm tall, and export the GLB for Godot in Loot."
for sentence in ("scale this by 0.5 on z", "export a red copy 90 cm tall as glb in Loot",
                 "export a red copy 0.5 meters tall as glb in Other", "export a red copy 5 meters tall as glb in Loot",
                 "export a gold copy 0.5 meters tall as glb in Loot", "export a red copy 50 cm tall as glb in ../Loot"):
    count = len(seen)
    try:
        addon.serve(dict(do="blender", words=sentence), window)
    except RuntimeError:
        assert len(seen) == count
    else:
        raise AssertionError(sentence)
host.order = 'Give these two rocks a dark slate finish and export them as GLB.'
count = len(seen)
try:
    addon.serve(dict(do="blender", words="make this matte red"), window)
except RuntimeError:
    assert len(seen) == count
else:
    raise AssertionError("substituted an unrequested red material")
assert ask("what's wrong with this mesh?")["action"] == "inspect"
assert addon.way_back({"do": "blender"}) == {}
assert ask("undo all of it in one go")["action"] == "undo"
assert ask("Blender, undo all the voice edits.") == dict(action="undo")
assert ask("Create a UV sphere at the 3D cursor.") == dict(action="add", shape="uv sphere")
assert ask("Add a cone.") == dict(action="add", shape="cone")
assert ask("Insert a torus primitive into this scene.") == dict(action="add", shape="torus")
assert ask("Create a cylinder in the current scene.") == dict(action="add", shape="cylinder")
assert ask("Show the front view.") == dict(action="view", side="front")
assert ask("Switch to top view.") == dict(action="view", side="top")
assert back.get("mark"), back
count = len(seen)
for phrase in ("move it up two", "Blender, make it green", "rename this to Tree"):
    assert not addon.quick(phrase, other) and not addon.quick(phrase, None)
for phrase in ("delete this", "send the export to Pat", "move it up two then publish", "move it up 2 or 3",
               "select the top face", "select that edge", "select those vertices",
               "add a cube at the origin", "add a plane and save", "add a cone modifier", "switch to the front camera",
               "add a script", "show the top view then delete this", "add a sphere to the list",
               "Should I halve the size of this?", "Triple the size of this and save", "Scale the selection to half a meter",
               "Shift the selection by two or three meters along X", "Slide the selection by 1 20 meters left",
               "Move the mesh two forty meters on Z", "Move the mesh one two cm on Z",
               "Lift the selection by two cm along X", "Raise it down by a meter", "Lower the mesh by -1 m",
               "Move the selection ten cm right on Y", "Tilt it by 30 degrees", "Tilt the mesh on x by 45 degrees on y",
               "Shift left on x", "Nudge the mesh on Y by two on X", "Raise the mesh by 1 cm and export",
               "Slide the selection by -2 to the left", "Move it negative X by minus two", "Nudge this down along positive Y",
               "Turn the object one eighty degrees", "Scale the mesh by a factor of 2 then save",
               "Slide the selection two point five meters up the X axis on Y", "Move this up along Y by 30 cm",
               "Slide this point five metres down the X axis and save", "Move it down the X axis by -2m",
               "Insert a cylinder mesh into the other scene", "Move the thing next to my selected mesh up by a metre",
               "Halve the size of the selected mesh on one axis", "Halve the size of the other object",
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
assert ask("Give the selected crates the same weathered wood")["target"] == "crates"
assert ask("Get my model below 17k, no, below 9k triangles and keep Face")["limit"] == 9000
assert ask("Make this shaft 5 percent, actually 8 percent longer from its base")["value"] == 8
assert ask("Animate the door 90 degrees on local Z from frame 1 to 45, no, frame 30, export GLB")["end"] == 30
assert ask("Export three versions as GLB, red white and blue, swap white for gold")["colors"] == ["red", "gold", "blue"]
assert ask("Why is this prop black in the game?")["task"] == "diagnose"
assert ask("Number selected meshes with prefix Bush, delete nothing")["prefix"] == "Bush"
assert ask("Animate the gate local Z 30 degrees frames 1 to 20, actually set the end frame to 45 and export GLB")["end"] == 45
assert ask("Export three GLB colors: black red white, change the red to green")["colors"] == ["black", "green", "white"]
assert ask("Put the origin at the feet and face forward on -Y instead of +Y")["task"] == "forward"
assert ask("Animate the hatch on local Y over frames 5 through 32 by 60 degrees and export GLB")["end"] == 32
assert ask("Swing gate around local Z, start on frame 1, rotate 35 degrees, finish at frame 27 and export GLB")["end"] == 27
assert ask("Export three GLB versions red pink yellow, replace pink with a silver one")["colors"] == ["red", "silver", "yellow"]
assert ask("Animate the lid 90 degrees on local X starting at frame 1 and ending at frame 48. Export animated GLB")["end"] == 48
assert ask("Lengthen the blade by 15%, then change your mind and make it 20% instead")["value"] == 20
assert ask("Set a strict triangle ceiling of 12,000, then lower that ceiling to 9,000 and leave Face alone")["limit"] == 9000
assert ask("Export three separate GLB files colored red, green and blue; change your mind about the green file and replace it with yellow instead")["colors"] == ["red", "yellow", "blue"]
lid = ask("Animate the lid on local X from 45 to 90 degrees, starting at frame 1 and ending at frame 60, then change the final frame to 30 and export GLB")
assert (lid["initial"], lid["value"], lid["end"]) == (45, 90, 30)
assert ask("Clean up the selected tile names, use a numbered Grove prefix starting at 1")["prefix"] == "Grove"
assert ask("Check the selected object for open edges and flipped normals; don't change anything")["action"] == "inspect"
assert ask("Match the selected mesh to the active reference, copy its material")["task"] == "match"
assert ask("Get the selected rigged meshes under 10k total triangles and keep the separate head intact")["rig"]
assert ask("Keep the face and get the selected rigged meshes under 10000 triangles combined")["limit"] == 10000
assert ask("I want two LOD copies of the tree I picked, don't touch the original")["task"] == "lod"
assert ask("Create a separate box collision mesh for the selected car, do not change the original")["shape"] == "box"
assert ask("Set the selected chair to 3 meters tall, apply scale and put pivot at bottom")["target"] == "chair"
budget = ask("Get the selected rigged Scout meshes under 11000 triangles, then drop it further to under 8500 triangles. Keep that separate head.")
assert budget["target"] == "scout" and budget["limit"] == 8500
assert ask("Quick one, bake the base color textures from my selected wand into one atlas sheet")["target"] == "wand"
assert ask("The selected wand base color textures need baking down to one atlas sheet")["task"] == "atlas"
assert ask("Run a check on the selected mesh, tell me if it has open edges or flipped normals")["action"] == "inspect"
assert ask("Set the selected chair to 4 meters tall with scale applied and pivot at base, keep that in mind")["value"] == 4
for order in ("Make this shaft 5 or 8 percent longer", "Don't give all the selected props blue metal",
              "Make the selected shaft 10 percent longer then run Python", "Rename selected meshes prefix Bush and delete the rest",
              "Animate the door 45 degrees on local X from frame 12 to 1 and export GLB",
              "Get the model under 10k triangles then overwrite the file",
              "Put the origin at the feet and face forward from -Y to +Y",
              "Join the selection and get it under 1500 triangles",
              "Get this under 8000 triangles then 4000",
              "Animate the lid on X from 55 to 55 degrees, frames 1 to 20, export GLB",
              "Export three separate GLB files colored red, blue and green and replace it with yellow",
              "Make this selected shaft 20% longer, then make it 30% wider",
              "Create three LOD copies of the selected car",
              "Apply scale and set a bottom pivot on the selected mesh at 2 meters tall and 1 meter wide",
              "The selected prop is 6 meters tall right now, apply its scale and set the pivot to the bottom",
              "Bake base color and roughness into one atlas on the selection",
              "Make a separate convex hull collision mesh for each selected object",
              "Match the selected prop to the reference material and shape",
              "Give all selected meshes the same rusty blue metal",
              "Swing the gate 20 degrees on local Z frames 2 to 45, make it 60 and export GLB",
              "Number the selected meshes with prefix Bush, leave the tree alone",
              "Give all selected objects the same worn wood but don't touch the barrel"):
    assert not addon.quick(order, window), order
seen.clear()
for order in ("Why would anyone need to lengthen the selected blade by 5 percent?",
              "For the selected items, I want a combined game mesh for Unity under 1500 triangles"):
    host.order = order
    assert not addon.quick(order, window)
    try:
        addon.serve(dict(do="blender", words="make this low poly"), window)
    except RuntimeError:
        assert not seen
    else:
        raise AssertionError("An unsupported job became a partial change")
# A placement of existing trees isn't a request to design a new grove.
host.order = "Place ten of those trees along the trail"
assert not addon.quick(host.order, window)
assert addon.serve(dict(do="blender", words="export selection for game"), window) == "Read from Blender"
assert seen[-1]["action"] == "gamecopy" and seen[-1]["kit"] and seen[-1]["target"] == "godot"
seen.clear()
host.order = "tell me about color theory"
try:
    addon.serve(dict(do="blender", words="Export three versions as GLB: red white blue"), window)
except RuntimeError:
    pass
else:
    raise AssertionError("the planner invented a batch")
assert not host.steps and not host.asked
print("Blender: spoken units, corrections, scope, no invented steps or code")

CATALOG = dict(statue=dict(kinds=dict(knight=[1, 1, 3]), colors=["stone"], options=[], opens=False, held=False),
               axe=dict(kinds=dict(single=[.42, .08, .95], double=[.62, .08, 1.05]), colors=["blade", "handle"], options=["jewel"], opens=False, held=True),
               drone=dict(kinds=dict(quad=[.7, .7, .22]), colors=["body"], options=["rotors"], opens=False, held=False),
               tree=dict(kinds=dict(oak=[4.4, 4.4, 5], pine=[2.9, 2.9, 5.2], bare=[3, 3, 4]), colors=["leaves", "bark"], options=["snow"], opens=False, held=False),
               chest=dict(kinds=dict(wood=[1, .64, .72]), colors=["wood", "trim", "lock", "gem"], options=["loot", "front"], opens=True, held=False),
               sword=dict(kinds=dict(long=[.26, .06, 1.15], dagger=[.12, .04, .36]), colors=["blade", "guard", "grip"], options=["blade", "jewel", "runes"], opens=False, held=True),
               lantern=dict(kinds=dict(hand=[.2, .2, .4]), colors=["light"], options=[], opens=False, held=False),
               well=dict(kinds=dict(stone=[1.9, 1.8, 2.6]), colors=["stone", "roof"], options=[], opens=False, held=False),
               house=dict(kinds=dict(cottage=[4.6, 4, 4.4]), colors=["walls", "roof"], options=[], opens=True, held=False),
               gem=dict(kinds=dict(shard=[.2, .2, .5]), colors=["stone"], options=[], opens=False, held=False),
               coin=dict(kinds=dict(star=[.3, .05, .3]), colors=["metal"], options=[], opens=False, held=False),
               staff=dict(kinds=dict(crystal=[.2, .2, 1.7]), colors=["stone"], options=[], opens=False, held=True))
for phrase in ("a low-poly tree set for my game", "a treasure chest that opens", "a small village square", "make this sword look worn",
               "I'm building a cozy fishing game in Godot; please model a cluster of four birch trees, each about 6 meters tall, and export them as a glTF file.",
               "For my Unity tavern scene, could you make a squat treasure chest?", "I'm making a Unity demo, so please create a treasure chest with a hinged lid", "I'm making a Godot farm game and need a grove of six birch trees, please.", "Please export a group of four oak trees in a Godot scene", "My Godot dungeon needs an ornate iron-banded chest, about 0.8 meters long",
               "Make a longsword that swings when I press a key, built for Godot", "Please design a magic orb in Unity, then export it as a GLB file."):
    assert addon.quick(phrase, window) and not addon.quick(phrase, other), phrase
for phrase in ("I need to rename the tree", "I want the sword red", "build a Unity asset then publish it", "create a game asset from the email", "make a note about the trees", "build a tree and send it to Pat",
               "create a script for Blender", "make this game brighter", "build a website for Roblox"):
    assert not addon.quick(phrase, window), phrase
for phrase in ("Uh, can you model a wooden barrel for me", "Um, so, could you maybe build a rusty submarine", "Okay well uhm please create a little garden gnome with a red hat", "I was wondering if you could sculpt an old typewriter", "Make three broken umbrellas"):
    assert addon.quick(phrase, window), phrase
for phrase in ("Make a new material", "Create a camera", "Build a render preview", "Make a backup copy", "Make a bit more room", "Create a bevel on this edge", "Design a new texture", "Make a little bigger circle", "I need a break", "I want a coffee"):
    assert not addon.quick(phrase, window), phrase
seen.clear()
state = dict(problems=[], catalog=CATALOG, absent=[])


def handoff(at, command):
    seen.append(command)
    if command["action"] == "begin":
        return dict(ticket="scene", catalog=state["catalog"]) if state["catalog"] else dict(ticket="scene")
    assert command["ticket"] == "scene"
    if command["action"] == "draft":
        return dict(problem=state["problems"].pop(0)) if state["problems"] else dict(picture="isolated", say="52 triangles", made=state.get("made", []), wide=state.get("wide", 0), near=0)
    if command["action"] == "picture":
        return dict(say="The picture is Preview-1.png in TerpPilot Exports.")
    assert command["action"] == "install"
    return dict(say="Added 1 object.", mark="one")


addon.real.exchange = handoff
asked, pictures = [], []


def wish(text, *replies):
    """What it says, and the design that Blender got last."""
    host.order, left = text, iter(replies)
    seen.clear(), asked.clear(), pictures.clear(), host.asked.clear()

    def answer(question, picture=None):
        if question.startswith("CHECK"):
            return dict(text=state["absent"].pop(0) if state["absent"] else "NONE")
        asked.append(question)
        pictures.append(picture)
        got = next(left)
        return dict(text=got if isinstance(got, str) else json.dumps(got))
    host.brain = lambda *args: SimpleNamespace(ask=answer)
    step = addon.quick(text, window)
    try:
        said = addon.serve(step, window)
    except RuntimeError as exc:
        said = str(exc)
    return said, next((c["design"] for c in reversed(seen) if c["action"] == "draft"), None)


def one(**item):
    return dict(items=[item])


# From the library: no card, no picture leaves the PC, one mark takes it back
host.yes = False
said, design = wish("Blender, build a treasure chest that opens 110 degrees for Godot and export as glTF", one(model="chest"))
assert said == "Added 1 object. The picture is Preview-1.png in TerpPilot Exports." and not host.asked and pictures == [None]
assert design["items"] == [dict(model="chest", action=["open"], degrees=110)] and seen[-1] == dict(action="install", ticket="scene", export="glb")
assert addon.way_back(dict(do="blender")) == dict(do="blender", mark="one")

# A color belongs to the part he named, the other part keeps its own
grove = "Please create a grove of five oak trees in Unity, wide canopies, bark in deep brown, each roughly five meters tall"
said, design = wish(grove, one(model="tree", kind="oak", count=5, colors=dict(leaves="4b2f22", bark="4a2f20")))
assert design["items"][0]["colors"] == dict(bark="4a2f20") and design["items"][0]["size"] == dict(height=5)
said, design = wish("Make three pines with white bark and dark teal foliage", one(model="tree", count=3, colors=dict(leaves="ffffff", bark="5a3020")))
colors = design["items"][0]["colors"]
assert colors["bark"].startswith("f4") and int(colors["leaves"][:2], 16) < 60 < int(colors["leaves"][2:4], 16)

# What he said is held against the design, and the brain mends it
said, design = wish("Build six oak trees for Unity", one(model="tree", count=5), one(model="tree", count=6))
assert design["items"][0]["count"] == 6 and "asked for 6" in asked[1] and [c["action"] for c in seen] == ["begin", "draft", "picture", "install"]
said, design = wish("Model a crystal shard for Roblox that hovers", one(model="staff"), one(model="gem"))
assert design["items"] == [dict(model="gem", action=["hover"])] and "model gem" in asked[1]
said, design = wish("A village square with a well and four cottages, thirty meters across", dict(items=[dict(model="well"), dict(model="house", count=4)], arrange="square"))
assert design["across"] == 30 and design["homes"] is True
said, design = wish("A dagger with a blade about thirty centimeters long that rotates slowly", one(model="sword", kind="dagger", size=dict(height=.3)))
assert design["items"][0] == dict(model="sword", kind="dagger", options=dict(blade=.3), action=["spin"])
said, design = wish("A scimitar for Roblox that rotates in a fast arc during an attack", one(model="sword", action=["spin"]))
assert design["items"][0]["action"] == ["swing"]
said, design = wish("Make a pine tree 20 studs tall in Roblox", one(model="tree", kind="pine", action=["sway"]))
assert abs(design["items"][0]["size"]["height"] - 5.6) < .01 and "action" not in design["items"][0], "nothing moves that he did not ask to move"

# Loose talk around the JSON, and things a model makes up, do no harm
said, design = wish("A spindly oak tree", 'Sure!\n{"items": [{"model": "tree", "kind": "bare", "colors": {"bark": "m", "roof": "ffffff"}, "run": "x", "size": {"height": .4}}], "file": "C:/x"} Done.')
assert design == dict(items=[dict(model="tree", kind="oak", build="slender")])

said, _ = wish("A treasure chest that opens and flickers", one(model="chest"))
assert 'I left out "flickers"' in said
said, design = wish("A chest with three gems on the front that opens", dict(items=[dict(model="chest"), dict(model="gem", count=3, on="chest"), dict(model="sword")]))
assert design["items"] == [dict(model="chest", options=dict(front="gems"), action=["open"])]
said, design = wish("Make a glowing chest lamp", one(model="chest"))
assert design["items"] == [dict(model="chest")], "a compound is one thing"
said, design = wish("A lantern-style treasure chest in Unity", one(model="chest"))
assert design["items"] == [dict(model="chest")]
said, design = wish("A village square with a tavern and a stable in soft blues", dict(items=[dict(model="house", count=2)], arrange="square", mood="night"))
assert design["items"] == [dict(model="house", count=2)] and "mood" not in design, "a stable does not stab, and blue is not night"
said, design = wish("A village square with a well at night", dict(items=[dict(model="well")], arrange="square", mood="night"))
assert design["mood"] == "night"
said, design = wish("A treasure chest painted warm oak brown", dict(items=[dict(model="chest"), dict(model="tree", kind="oak")]))
assert [i["model"] for i in design["items"]] == ["chest"], "oak brown is a color"
said, design = wish("A slender sword that flicks side to side when swung", one(model="sword"))
assert design["items"][0]["action"] == ["swing"]
said, design = wish("A curved dagger for Roblox", one(model="sword", kind="curved"))
assert design["items"][0]["kind"] == "dagger"
said, design = wish("A chest with a slowly rotating lantern hovering above it", dict(items=[dict(model="chest"), dict(model="lantern", action=["hover", "spin"])]))
assert design["items"][1]["on"] == "all"
said, _ = wish("A lantern that explodes loudly when I click it", one(model="lantern"))
assert 'I left out "explodes"' in said
said, _ = wish("A lantern that does something when I click it", one(model="lantern"))
assert 'I left out "when i click"' in said
said, design = wish("A two-handed sword that moves side to side like a pendulum", one(model="sword"))
assert design["items"] == [dict(model="sword", action=["swing"])], "two-handed is not two"
said, design = wish("A chest in mossy green whose lid lifts upward to reveal gold coins", dict(items=[dict(model="chest"), dict(model="coin", count=9, on="chest")]))
assert design["items"][0]["action"] == ["open"] and len(design["items"]) == 1
green = bytes.fromhex(design["items"][0]["colors"]["wood"])
assert green[1] > green[0] and green[1] > green[2]
said, design = wish("Eight pines with snowy tips", one(model="tree", kind="pine", count=8, colors=dict(leaves="f4f8ff")))
assert design["items"][0] == dict(model="tree", kind="pine", count=8, options=dict(snow=True))
state["absent"] = ["a carved owl", "a carved owl, a second parrot"]
said, design = wish("A chest with a carved owl and two parrots", one(model="chest"), one(model="chest"))
assert "This is missing from it: a carved owl" in asked[1] and "Not in it: a carved owl, a second parrot." in said, "what stays out is said"
state["absent"] = ["a bench", "NONE"]
said, design = wish("A chest and somewhere to sit", one(model="chest"), one(model="chest"))
assert "Not in it" not in said
said, design = wish("Three fir trees in olive and sage", one(model="tree", kind="cypress", count=3))
assert design["items"][0]["kind"] == "pine" and len(design["items"][0]["colors"]["leaves"]) == 2, design
said, design = wish("A chest whose lid rotates open on a hinge", one(model="chest", size=dict(height=2)))
assert design["items"][0]["action"] == ["open"] and "size" not in design["items"][0], design
said, design = wish("A dagger that turns slowly in place like a showcase pedestal", one(model="sword", kind="dagger", action=["spin"]))
assert [i["model"] for i in design["items"]] == ["sword"]
said, design = wish("A flame-red shortsword with etched runes", one(model="flame_shortsword"))
assert design["items"][0]["model"] == "sword" and design["items"][0]["options"]["runes"] is True and design["items"][0]["colors"]["blade"] == "c83a32", design
said, design = wish("Four pine trees around a stone well for Godot", dict(items=[dict(model="tree", kind="pine", count=4), dict(model="well")], arrange="grove"))
assert design["arrange"] == "ring" and design["items"][1]["place"] == "centre", design
said, design = wish("Make a dual blade fantasy weapon for Godot", one(model="sword", kind="twin"))
assert design["items"][0]["model"] == "sword"
parts = ["box 804020 0 0 0 1 .6 .5"]
said, design = wish("Make an airship gondola prop for Godot", dict(items=[dict(model="airship_gondola")], new=[dict(name="airship_gondola", parts=parts)]))
assert not design["items"] and design["new"]
said, design = wish("An axe-like fantasy sword", dict(one(model="sword"), new=[dict(name="axe_head", parts=parts)]))
assert "new" not in design, "a loose part beside the sword is no axe"
said, design = wish("Eleven fir trees with snowy white tops and deep navy trunks", one(model="tree", kind="pine", count=11, colors=dict(leaves="eef3f8")))
assert "leaves" not in design["items"][0]["colors"] and design["items"][0]["options"]["snow"] is True, design
said, design = wish("A chest carved from dark gray stone with a glowing green gem on the front", one(model="chest", options=dict(glow=True)))
assert design["items"][0]["options"]["front"] == "gems1" and design["items"][0]["colors"]["gem"].endswith("e"), design
said, design = wish("Three birch trees with golden leaves", one(model="tree", count=3))
assert design["items"][0]["colors"]["leaves"] == "e3ab3c"
said, design = wish("Six oak trees, each about one and a half meters tall", one(model="tree", count=6))
assert design["items"][0]["size"] == dict(height=1.5), design
state["made"] = [dict(item=0, model="tree", size=[.4, .4, .5], colors={}) for _ in range(6)]
said, _ = wish("Six oak trees, each about one and a half meters tall", one(model="tree", kind="oak", count=6))
assert "Not as you said: the oak is 0.5 m high, not 1.5." in said, said
state["made"].pop()
said, _ = wish("Six oak trees", one(model="tree", kind="oak", count=6))
assert "Not as you said: there are 5 oak trees, not 6." in said or "there are 5 oak, not 6" in said, said
state["made"] = []
said, _ = wish("A village square with a well and a dirt path", dict(items=[dict(model="well")], arrange="square", missing=["a dirt path"]))
assert "Not in it" not in said
said, design = wish("Make a pine tree which is around 3.8 metres tall for Roblox", one(model="tree", kind="pine"))
assert design["items"][0]["size"] == dict(height=3.8)
said, design = wish("A treasure chest with a lid that slides up", one(model="chest"))
assert design["items"][0]["action"] == ["open"] and "it opens on its hinge" in said
said, design = wish("A fantasy axe with a double-headed silver blade about 1 meter long", one(model="axe", kind="double"))
assert design["items"][0]["kind"] == "double" and design["items"][0]["size"] == dict(height=1), design
state["made"] = [dict(item=0, model="drone", size=[.7, .7, .2], colors={"e5792c": 1})]
said, design = wish("A hover drone prop, a hexagonal body with twelve rotors, bright orange", one(model="drone"))
assert "there are 4 rotors, not 12" in said and "Not in it: hexagonal." in said, said
said, _ = wish("A hover drone prop in bright purple", one(model="drone"))
assert "no bright purple on the drone" in said, "measured on the faces, not in the design"
state["made"] = []
said, design = wish("A village square at dusk with a well", dict(items=[dict(model="well")], arrange="square"))
assert design["mood"] == "night"
said, design = wish("Seven slim birch trees, keeping the total footprint under 10 by 10 studs", one(model="tree", kind="oak", count=7))
assert "size" not in design["items"][0], "the space for all is not the size of one"
said, design = wish("An oak tree sized 1 by 9 by 2 meters", one(model="tree"))
assert "size" not in design["items"][0], "no tree is pressed flat"
said, design = wish("A chest with a flat lid", one(model="chest", kind="wood"))
assert design["items"][0]["kind"] in ("flat", "wood")
state["made"] = [dict(item=0, model="statue", size=[1, 1, 3], colors={"9a9ca6": 1})]
said, _ = wish("A stone statue of a bird on a base for Godot", one(model="statue"))
assert "the statue is a knight, not a bird" in said, said
said, _ = wish("A stone statue of a hero on a base for Godot", one(model="statue"))
assert "Not as you said" not in said, said
state["made"] = []
well = dict(items=[dict(model="well")], new=[dict(name="bucket", parts=["box 804020 0 0 0 1 .6 .5"])])
said, design = wish("A small wooden well with a rope and bucket for Godot", well)
assert "new" not in design and not host.asked, "the well has a bucket already"
said, design = wish("A single greatsword, 1.4 meters long", one(model="sword", kind="twin"))
assert design["items"][0]["kind"] == "broad"
said, design = wish("A square with a stone well for Godot", dict(items=[dict(model="well", count=4)], arrange="square"))
assert design["items"][0].get("count", 1) == 1
said, design = wish("A lantern prop with blue floating runes beneath", one(model="lantern"), one(model="lantern"))
assert "colors" not in design["items"][0] and "Not in it: runes." in said, "their color does not go to something else"
said, design = wish("Four pine trees spaced 5 meters apart in a row", one(model="tree", kind="pine", count=4))
assert design["apart"] == 5
said, design = wish("A treasure chest decorated with four small green gems", one(model="chest"))
assert design["items"][0]["options"]["front"] == "gems4" and "gem" in design["items"][0]["colors"], design
said, design = wish("Four willow trees spaced 3 meters apart in a row", one(model="tree", kind="willow", count=4))
assert design["items"][0]["size"] == dict(width=2.7), "they fit between each other"
said, design = wish("A bronze treasure chest", one(model="chest", colors=dict(trim="b0733a")))
assert design["items"][0]["colors"]["wood"] == "b0733am"
state["absent"] = ["bronze color, slow motion"]
said, _ = wish("A bronze treasure chest that opens slowly", one(model="chest"))
assert "Not in it" not in said, "a color is not judged by the brain"
said, design = wish("A gnarled oak", one(model="tree"))
assert design["items"][0]["options"]["twisted"] is True
said, design = wish("A dagger with a green-glowing grip", one(model="sword", kind="dagger"))
assert design["items"][0]["colors"]["grip"].endswith("e"), design
square = dict(items=[dict(model="well")], arrange="square")
said, design = wish("A village square with a well and a stage", square, square)
assert "build it from solids" in asked[1] and "Not in it: stage." in said, "what is missing is said"
said, _ = wish("A village square with a well and a moat", dict(square, missing=["a moat"]))
assert "Not in it: a moat." in said
twice = dict(one(model="tree"), new=[dict(name="oak", parts=["box 804020 0 0 0 1 .6 .5"]), dict(name="squirrel", parts=["box 804020 0 0 0 1 .6 .5"])])
said, design = wish("An oak tree for my game", twice)
assert "new" not in design and not host.asked

# Not in the library: built from solids, one card, a look, and "new" in the answer
ROBOT = dict(new=[dict(name="robot", parts=["box 804020 0 0 0 1 .6 .5", "+ball 805020 0 0 .5 .6 .6 .6"], motion=["spin", "z", 360, 0, 0, .5])])
said, design = wish("Build a robot for Godot", ROBOT)
assert len(host.asked) == 1 and "robot" in host.asked[0] and pictures == [None] and "nobody looked at it" in said and "Preview-1.png" in said
assert [c["action"] for c in seen] == ["begin", "draft", "picture"], "a no adds nothing"
host.yes = True
said, design = wish("Build a robot for Godot", ROBOT, "FIX: the head floats", ROBOT, "It is attached now.\n\nOK")
assert said.startswith("Added") and "New, look at it: the robot" in said and len(host.asked) == 1 and pictures == [None, "isolated", None, "isolated"]
assert design["new"][0]["parts"][1] == ["ball", "805020", True, 0, 0, .5, .6, .6, .6] and design["new"][0]["motion"] == ["spin", "Z", 360, 0, 0, .5]
said, _ = wish("Build a robot for Godot", ROBOT, "FIX: no head", ROBOT, "FIX: no arms\nOK", ROBOT, "looks odd")
assert said.startswith("Nothing added") and "Preview-1.png" in said and len(host.asked) == 1 and "install" not in [c["action"] for c in seen]
said, _ = wish("Build a robot for Godot", ROBOT, "UNSEEN")
assert "see pictures" in said and "install" not in [c["action"] for c in seen]

# Every other end is a plain sentence
state["problems"] = ["too heavy"] * 3
said, _ = wish("Build an oak tree", *[one(model="tree")] * 3)
assert said == "Nothing added: too heavy. There is no picture, because it could not be built."
said, _ = wish("Build an oak tree and save it as STL")
assert "STL" in said and "FBX, GLB or OBJ" in said and not seen
said, _ = wish("Build a robot for Godot", "run python", "no", "never")
assert said.startswith("Nothing added: your AI found no way to build that.")
said, _ = wish("Build an oak tree", dict(decline=True), dict(decline=True))
assert "cannot build that one" in said and "swords" in said, "what it can make instead"
state["catalog"] = None
addon.real.setup = lambda: "SETUP"
said, _ = wish("Build an oak tree")
assert "old TerpPilot add-on" in said and "SETUP" in said
state["catalog"] = CATALOG


def stopped(question, picture=None):
    addon.real.stop()
    return dict(text=json.dumps(one(model="tree")))


host.order = "Build an oak tree"
host.brain = lambda *args: SimpleNamespace(ask=stopped)
seen.clear()
try:
    addon.serve(addon.quick(host.order, window), window)
except RuntimeError as exc:
    assert "Stopped" in str(exc)
else:
    raise AssertionError("A late answer cannot override Stop")
assert [c["action"] for c in seen] == ["begin"]
seen.clear()
host.order = "read my mail in Blender"
try:
    addon.serve(dict(do="blender", words="Build a treasure chest for Godot"), window)
except RuntimeError:
    assert not seen
else:
    raise AssertionError("A planner cannot originate the asset request")
print("Blender: the library, his colors, counts and sizes, one card for new things, plain endings and hard stop")
