"""Game engines by voice: run and stop, what went wrong and where, nodes, scripts, values, scenes and files, keys, collision layers, importing and exporting.

Godot 4.2 and newer paints its own windows, so pressing there means looking at pictures. Its own add-ons can do all of it exactly: godot/plugin.gd is one,
and it goes into his project only after his yes. We leave a question in .godot/terppilot of that project and it leaves its answer there. No port, no
service, and it runs nothing that comes in. Each change is one step of Godot's own undo, and "undo that" takes it back only while it is still the last one.
What needs no helper goes without it: running, stopping, looking for files, exporting.

Unity and Unreal: editorlink handles direct commands; project files and error logs also work without an editor helper.
The words he says are taken apart in enginewords.py.
"""
import difflib
import functools
import hashlib
import itertools
import json
import math
import os
import re
import shutil
import stat
import subprocess
import tempfile
import threading
import time
import zipfile
from pathlib import Path

import psutil

import codepatch
import door
import editorlink
import enginewords as say
import editorwords
import gameparts
import made
import native
import outcome
import pc
import privacy
import undo
from outcome import Outcome
from pc import ByHand, Declined, Trouble

HELPER = Path(__file__).parent / "godot" / "plugin.gd"
CARD = '[plugin]\n\nname="TerpPilot"\ndescription="Lets TerpPilot work in this editor when you ask it to. Say \\"take your helper out of this project\\" to remove it."\nauthor="TerpPilot"\nversion="1"\nscript="plugin.gd"\n'
PLUGIN = "res://addons/terppilot/plugin.cfg"
NOWINDOW, MOST = 0x08000000, 40_000             # files looked at in one project
SORTS = dict(scene=(".tscn", ".scn", ".unity", ".umap", ".prefab"), level=(".tscn", ".unity", ".umap"), script=(".gd", ".cs", ".cpp", ".h"), code=(".gd", ".cs", ".cpp", ".h"), shader=(".gdshader", ".shader", ".hlsl"), font=(".ttf", ".otf", ".woff", ".woff2"),
             **dict.fromkeys(("sound", "sfx", "song", "music", "track"), (".wav", ".ogg", ".mp3", ".flac")), **dict.fromkeys(("picture", "image", "texture", "sprite", "art"), (".png", ".jpg", ".jpeg", ".webp", ".svg", ".tga", ".bmp", ".psd", ".exr", ".hdr")),
             **dict.fromkeys(("model", "mesh"), (".glb", ".gltf", ".fbx", ".obj", ".blend", ".dae")), material=(".tres", ".material", ".mat"), resource=(".tres", ".res", ".asset", ".uasset"), file=(), asset=())
ASSETS = {x for k in ("sound", "picture", "model", "font", "shader", "material", "resource", "scene") for x in SORTS[k]} | {".txt", ".md", ".json", ".csv", ".import", ".ogv", ".aseprite", ".tmx", ".tsx", ".ldtk", ".fnt", ".gd", ".gdshaderinc", ".bin"}
SKIP = {".godot", ".git", ".import", ".vs", ".idea", ".vscode", "library", "temp", "logs", "obj", "bin", "binaries", "intermediate", "deriveddatacache", "saved", "node_modules", "build", "builds", "export"}
# What people call a node. The second is for 3D; one name stands for both.
KINDS = {"camera": "Camera", "sprite": "Sprite", "picture": "Sprite", "animated sprite": "AnimatedSprite", "collision shape": "CollisionShape", "collision": "CollisionShape", "collider": "CollisionShape", "hitbox": "CollisionShape", "hit box": "CollisionShape",
         "area": "Area", "trigger": "Area", "trigger zone": "Area", "static body": "StaticBody", "rigid body": "RigidBody", "character body": "CharacterBody", "character": "CharacterBody", "kinematic body": "CharacterBody", "ray cast": "RayCast", "raycast": "RayCast", "ray": "RayCast",
         "light": ("PointLight2D", "OmniLight3D"), "point light": ("PointLight2D", "OmniLight3D"), "sun": ("DirectionalLight2D", "DirectionalLight3D"), "directional light": ("DirectionalLight2D", "DirectionalLight3D"), "spot light": ("PointLight2D", "SpotLight3D"), "spotlight": ("PointLight2D", "SpotLight3D"),
         "sound": "AudioStreamPlayer", "sound player": "AudioStreamPlayer", "audio player": "AudioStreamPlayer", "audio": "AudioStreamPlayer", "music": "AudioStreamPlayer", "particles": "GPUParticles", "particle": "GPUParticles", "particle system": "GPUParticles", "particle effect": "GPUParticles",
         "text": "Label", "text label": "Label", "tile map": "TileMapLayer", "tilemap": "TileMapLayer", "tile map layer": "TileMapLayer", "mesh": ("MeshInstance2D", "MeshInstance3D"), "model": ("MeshInstance2D", "MeshInstance3D"), "health bar": "ProgressBar", "bar": "ProgressBar", "progress bar": "ProgressBar",
         "path": "Path", "path follow": "PathFollow", "marker": "Marker", "spawn point": "Marker", "point": "Marker", "empty": "Node", "empty node": "Node", "node": "Node", "group": "Node", "folder": "Node", "input": "LineEdit", "text box": "LineEdit", "text field": "LineEdit", "image": "TextureRect",
         "tween": None, "navigation agent": "NavigationAgent", "nav agent": "NavigationAgent", "canvas": "CanvasLayer", "ui layer": "CanvasLayer", "background": "ColorRect", "timer": "Timer", "button": "Button", "label": "Label", "animation player": "AnimationPlayer", "animator": "AnimationPlayer"}
PRIME = {"Timer": "wait_time", "Label": "text", "Button": "text", "LineEdit": "text", "RichTextLabel": "text", "CheckBox": "text", "ProgressBar": "value", "HSlider": "value", "VSlider": "value", "SpinBox": "value", "Camera2D": "zoom", "Camera3D": "fov", "PointLight2D": "energy", "OmniLight3D": "light_energy", "SpotLight3D": "light_energy"}
CALLED = {"size": "scale", "color": "modulate", "colour": "modulate", "tint": "modulate", "time": "wait_time", "delay": "wait_time", "interval": "wait_time", "duration": "wait_time", "zoom": "zoom", "volume": "volume_db", "picture": "texture", "image": "texture", "sprite": "texture", "sound": "stream", "place": "position",
          "gravity": "gravity_scale", "mask": "collision_mask", "layer": "collision_layer", "words": "text", "caption": "text", "brightness": "energy", "auto start": "autostart", "loop": "loop", "depth": "z_index", "z": "z_index", "order": "z_index", "smoothing": "position_smoothing_enabled",
          "energy": "light_energy", "material": "material_override", "speed": "speed_scale"}
MORE = {"faster": ("speed", 1.25), "quicker": ("speed", 1.25), "slower": ("speed", .8), "stronger": ("damage", 1.25), "weaker": ("damage", .8), "brighter": ("energy", 1.25), "dimmer": ("energy", .8), "louder": ("volume_db", None), "quieter": ("volume_db", None)}
PRESETS = dict(windows=("Windows Desktop", ".exe", "windows_release_x86_64.exe"), linux=("Linux", ".x86_64", "linux_release.x86_64"), web=("Web", ".html", "web_nothreads_release.zip"), mac=("macOS", ".zip", "macos.zip"))
TITLE = re.compile(r"(?:^|- )Godot Engine(?: |$)")
JOY = {"left stick": "the left stick", "right stick": "the right stick"}
# A planner can get the desired instance name right but propose a blank node in its place.
NAMED_SCENE = re.compile(
    r"(?i)(?:please )?(?:put|place|add|instance|instantiate|spawn|insert|drop) (?:the )?(?:existing |saved )?"
    r"(?P<kind>\w+) scene (?:(?:under|to|in|into) (?:the )?\w+,? )?"
    r"(?:as(?! a child)|called|named|(?:and )?(?:name|call) it) (?P<name>\w+)\b")
IN_SCENE = re.compile(r"(?i)(?:please )?in (?P<scene>[\w-]+\.tscn)[, ]+")
COPY_SCENE = re.compile(
    r"(?i)(?:please )?(?:make|create) (?:a (?:new )?scene (?:named |called )?)?"
    r"(?P<new>[\w-]+)(?:\.tscn)? (?:like|based on|from) (?:the )?(?P<old>[\w-]+)(?:\.tscn)?\b")
# Only his own explicit correction. Neither a debugger message nor the planner supplies a replacement.
NODE_FIX = re.compile(
    r"(?i)(?:please )?(?:(?:after (?:a |the )?(?:playtest|test run)|(?:run|playtest)(?: the (?:game|project))?)"
    r"[, ]+(?:(?:and|then) )?)?(?:repair|fix|replace|change) (?:the )?(?:(?:bad|broken|wrong|missing) )?"
    r"(?=\$|\w+ (?:node )?(?:path|reference) )\$?(?P<old>\w+)(?: (?:node )?(?:path|reference))? "
    r"in (?P<file>\w+)(?:\.gd| script) (?:so it points to|to|with) \$?(?P<new>\w+)"
    r"(?: after (?:playtesting|a playtest|a test run))?"
    r"(?:[.,]? (?:and )?(?:please )?leave (?:the )?(?P<keep>\w+)(?: node)? (?:alone|untouched|unchanged))?[.!]?")
NEW = "\0new"                                   # stands for a node that is not there yet
number = itertools.count(1)


def flat(name):
    """"CollisionShape2D", "move_left" and "Coin Pickup" as they are spoken."""
    name = re.sub(r"([a-z])([A-Z0-9])|([A-Z]+)([A-Z][a-z])|(\d)([A-Z][a-z]{2})", lambda m: (m[1] or m[3] or m[5]) + " " + (m[2] or m[4] or m[6]), str(name))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", name.casefold()).split())


def single(text):
    """"enemies" and "coins" as one of them."""
    *front, last = text.split() or [""]
    last = last[:-3] + "y" if last.endswith("ies") and len(last) > 4 else last[:-2] if re.search(r"(?:x|s|sh|ch)es$", last) else last[:-1] if last.endswith("s") and not last.endswith(("ss", "us", "is")) and len(last) > 3 else last
    return " ".join([*front, last])


def pascal(text):
    return "".join(x[:1].upper() + x[1:] for x in re.sub(r"[^\w ]+", " ", text).split())


def snake(text):
    return "_".join(flat(text).split())


def figure(x):
    """A value as it is said."""
    if isinstance(x, bool):
        return "on" if x else "off"
    if isinstance(x, (list, tuple)):
        return ", ".join(figure(y) for y in x)
    if isinstance(x, (int, float)):
        return f"{round(x, 3):g}" if abs(x) < 1e6 else str(int(x))
    return Path(x).name if str(x).startswith("res://") else str(x) or "nothing"


def listed(names):
    names = list(dict.fromkeys(names))
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else "nothing"


def held(events):
    """What Godot calls a key, as he does."""
    return [re.sub(r"\s*(?:-|\()?\s*Physical\)?|\s*\(All Devices\)|\s*- All Devices", "", x).strip() or x for x in events]


def modifier_side(order, action=None):
    """Only a side attached to the modifier, not an action name, direction or time."""
    if not order or not re.search(r"(?i)shift|ctrl|control|alt", order):
        return None
    spoken = f" {flat(order)} "
    target = f" {flat(action)} " if action else ""
    rest = spoken.replace(target, " ") if target else spoken
    modifier = r"(?:shift|ctrl|control|alt)"
    rest = re.sub(rf"\b(left|right|l|r) *(?={modifier}\b)", lambda m: "left " if m[1][0] == "l" else "right ", rest)
    before = re.search(rf"\b(left|right)(?: hand| side)? {modifier}\b", rest)
    after = re.search(rf"\b{modifier}(?: key)?(?: the one)?(?: found| located| over)? on (?:the |my )?(left|right)\b", rest)
    if not (before or after):
        return None
    keys = re.findall(rf"\b{modifier}\b", rest)
    if (len(keys) != 1 or before and after and before[1] != after[1]
            or re.search(r"\b(?:both|either|or|not|never|don t|arrow|mouse|stick|trigger|bumper|(?:left|right) and (?:left|right))\b", rest)):
        if not action:
            return None
        raise Trouble("Name one left or right modifier key at a time")
    if target not in spoken:
        raise pc.Unmatched("The action does not match the one you named")
    return (before or after)[1].title(), say.KEYS[keys[0]]


# ---- which editor, which project -------------------------------------------------
@functools.lru_cache(32)
def started(pid, since):
    """The program and the arguments of a process that began then: a number is used again."""
    p = psutil.Process(pid)
    line = p.cmdline()
    try:
        at = p.cwd()
    except psutil.Error:
        at = ""
    return line, at, p.exe()


def project(pid):
    """(engine, folder, program) of the project this process has open, or nothing."""
    try:
        line, at, exe = started(pid, psutil.Process(pid).create_time())
    except (psutil.Error, OSError):
        return None
    name, args = os.path.basename(exe).casefold(), line[1:]
    low = [a.casefold() for a in args]
    if name.startswith("godot"):
        i = next((i for i, a in enumerate(low[:-1]) if a == "--path"), None)
        for folder in filter(None, (args[i + 1] if i is not None else "", *(os.path.dirname(a) for a in args if a.casefold().endswith("project.godot")), at)):
            folder = os.path.abspath(os.path.join(at or ".", folder))
            if os.path.isfile(os.path.join(folder, "project.godot")):
                return "godot", folder, exe
    if name == "unity.exe":
        i = next((i for i, a in enumerate(low[:-1]) if a == "-projectpath"), None)
        if i is not None and os.path.isdir(os.path.join(args[i + 1], "Assets")):
            return "unity", os.path.abspath(args[i + 1]), exe
    if name.startswith("unrealeditor"):
        if path := next((a for a in args if a.casefold().endswith(".uproject") and os.path.isfile(a)), None):
            return "unreal", os.path.dirname(os.path.abspath(path)), exe
    return None


SEEN = {"position", "rotation", "rotation_degrees", "scale", "visible", "text", "modulate", "color", "z_index", "autoplay", "volume_db", "size", "speed", "wait_time", "autostart", "one_shot", "texture", "stream", "collision_layer", "collision_mask", "zoom", "energy", "light_energy"}


@functools.cache
def helper_digest():
    return hashlib.sha256(HELPER.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


class Editor:
    """One open project."""

    def __init__(self, engine, folder, exe, pid):
        self.engine, self.folder, self.exe, self.pid = engine, Path(folder), exe, pid
        self.box = self.folder / ".godot" / "terppilot"

    @staticmethod
    def waited(test, seconds):
        end = time.perf_counter() + seconds
        while not (ok := test()) and time.perf_counter() < end:
            time.sleep(.01)
        return ok

    def ready(self):
        return self.engine == "godot" and (self.box / f"{self.pid}.here").is_file()

    def current(self):
        try:
            return json.loads((self.box / f"{self.pid}.here").read_bytes()) == dict(pid=self.pid, digest=helper_digest())
        except (OSError, ValueError):
            return False

    def ask(self, act, wait=8, still=lambda: False, **data):
        """One question to the helper, and its answer. Godot looks for it with every picture it draws."""
        mine = f"{os.getpid()}-{next(number)}"
        ask, back = self.box / f"{self.pid}.ask", self.box / f"{mine}.say"           # an answer of its own each time: nobody can write over a file that is being read
        new = self.box / f"{self.pid}.new"
        try:
            new.write_text(json.dumps(dict(data, act=act, id=mine)), "utf-8")
            if not self.waited(lambda: moved(new, ask), 1):          # Godot is reading the one before
                raise Trouble("I could not reach my helper in Godot")
        except OSError:
            raise Trouble("I could not reach my helper in Godot")
        end = time.perf_counter() + wait
        while time.perf_counter() < end and not still():
            try:
                d = json.loads(back.read_text("utf-8"))
                back.unlink(missing_ok=True)
                if d.get("wrong"):
                    raise Trouble(d["wrong"])
                return d
            except (OSError, ValueError):
                pass
            time.sleep(.008)
        ask.unlink(missing_ok=True)             # so that it is not done later, when nobody waits for it any more
        raise Trouble("Godot does not answer. It may be busy, or one of its windows waits for you")


def moved(a, b):
    try:
        os.replace(a, b)
        return True
    except PermissionError:
        return False


def editors(engine="godot"):
    """The open editors of this engine. The project list of Godot has the same program, and no project."""
    out = {}
    for h, pid, title in native.titles():
        if engine == "godot" and TITLE.search(title) and pid not in out and (p := project(pid)) and p[0] == engine:
            out[pid] = Editor(*p, pid)
    return list(out.values())


# ---- the files of a project ------------------------------------------------------
def files(folder, most=MOST):
    """Every file of the project, by its path from there, without what the engine made for itself."""
    out, todo = [], [str(folder)]
    while todo and len(out) < most:
        at = todo.pop()
        try:
            with os.scandir(at) as it:
                for x in it:
                    if x.is_symlink():
                        continue
                    if x.is_dir(follow_symlinks=False):
                        if getattr(x.stat(follow_symlinks=False), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                            continue
                        if x.name.casefold() not in SKIP and not (x.name == "terppilot" and os.path.basename(at) == "addons"):
                            todo.append(x.path)
                    elif not x.name.endswith((".import", ".uid", ".meta", ".tmp")):
                        out.append(os.path.relpath(x.path, folder).replace("\\", "/"))
        except OSError:
            continue
    return out


def find(name, every, prefer=(), *, exact_scenes=False):
    """The files he can mean, the closest first: [(how close, path)]. prefer: endings that win when two are as close."""
    if name.endswith((".gd", ".tscn")):
        literal = name.removeprefix("res://")
        exact = [(4, path) for path in every if path == literal or "/" not in literal and Path(path).name == literal]
        if exact:
            return exact
    t = say.named(name)
    m = re.fullmatch(rf"(?P<n>.*?) ?\b(?P<sort>{say.SORT}|level)s?(?: file)?", t)
    ends = SORTS.get(m["sort"], ()) if m and m["n"] else ()
    want = [x for x in ((m["n"], t) if m and m["n"] else (t,)) if x]
    out = []
    for path in every:
        stem, end = os.path.splitext(path.rsplit("/", 1)[-1])
        if ends and end.casefold() not in ends:
            continue
        have, best = flat(stem), 0
        for w in want:
            w1, h1 = single(w), single(have)
            if have == w or have.replace(" ", "") == w.replace(" ", ""):
                best = max(best, 4)
            elif exact_scenes and end == ".tscn":
                continue
            elif h1 == w1:
                best = max(best, 3.5)
            elif set(w1.split()) <= set(single(x) for x in have.split()):
                best = max(best, 3 - .1 * (len(have.split()) - len(w.split())))
            elif len(w) > 4 and difflib.SequenceMatcher(None, w, have).ratio() > .84:
                best = max(best, 1.5)
        if best:
            deep = path.count("/") * .01 + .5 * path.startswith("addons/")
            out.append((best + (.3 if end.casefold() in prefer else 0) - deep, path))
    return sorted(out, key=lambda x: (-x[0], x[1]))


def scene_request(order):
    """Keep the target from his own words, not from the plan or the project."""
    order = (order or "").strip()
    start = IN_SCENE.match(order)
    if not start:
        return "", order
    return start["scene"], order[start.end():]


def scene_setting(order):
    """'In Town.tscn change the sign text' names a node, not a file literal."""
    scene, request = scene_request(order)
    return scene and re.match(r"(?i)^(?:set|change|make|move|place|put|rename|hide|show|disable|enable) ", request)


def scene_value(order):
    """One explicit Inspector assignment, followed by zero or more replacements.
    Do not salvage numbers from negatives, conditionals, or a second target.
    """
    scene, request = scene_request(order)
    if not scene or len(request) > 500:
        return None
    number = r"-?(?:\d+(?:\.\d+)?|\.\d+)"
    vector = rf"\(\s*{number}\s*,\s*{number}(?:\s*,\s*{number})?\s*\)"
    first = re.match(rf"(?i)(?:(?:move|put|place) (?:the )?(?:[23]d )?([\w-]+) (?:to|at) (?:position )?({vector})"
                     rf"|(?:set|change) (?:the )?([\w-]+)(?:['’]s)? ([\w ]+?) to ({vector}|{number}))(?=$|[.,!; ])", request)
    if not first:
        return None
    node, prop = first[1] or first[3], first[4] or "position"
    raw = first[2] or first[5]
    value = [float(n) for n in re.findall(number, raw)] if raw.startswith("(") else float(raw)
    rest = request[first.end():].strip(" ,.;!")
    corrected = False
    while rest:
        part = re.match(rf"(?i)(?:(?:actually|no|wait|sorry)[, ]+)?(?:use|make|set|put|change|i meant?) "
                        rf"(?:(?:it|that|the) )?(?:(height|[xyz]|{re.escape(prop)})(?:=| ))?(?:(?:to|at) )?"
                        rf"({vector}|{number})(?: instead)?(?:,? same [xyz])?(?=$|[.,!; ])", rest)
        if not part:
            return None
        key, raw = (part[1] or "").casefold(), part[2]
        if raw.startswith("("):
            updated = [float(n) for n in re.findall(number, raw)]
            if not isinstance(value, list) or len(value) != len(updated) or key not in ("", prop.casefold()):
                return None
            value = updated
        elif isinstance(value, list):
            if key == "height" and len(value) == 3 and prop.casefold() == "position":
                key = "y"
            if key not in ("x", "y", "z") or "xyz".index(key) >= len(value):
                return None
            value["xyz".index(key)] = float(raw)
        elif key in ("", prop.casefold()):
            value = float(raw)
        else:
            return None
        corrected = True
        rest = rest[part.end():].strip(" ,.;!")
    return scene, dict(act="set", on=node, of=prop, to=value), corrected


def node_fix(order):
    scene, request = scene_request(order)
    if scene:
        request = re.sub(r"(?i)^the [\w ]+ is (?:broken|missing|wrong), so ", "", request)
    return NODE_FIX.fullmatch(request)


def scene_constant(order):
    """A named constant with a literal value, not a calculation or a second edit."""
    scene, request = scene_request(order)
    if not scene or len(request) > 400:
        return None
    number = r"-?(?:\d+(?:\.\d+)?|\.\d+)"
    match = re.fullmatch(rf"(?i)(?:set|change) (?:the )?([a-z_]\w*) constant to ({number}) (?:using|in) ([\w-]+\.gd)"
                         rf"(?:[ ,.;!]+(?:(?:actually|no|wait|sorry)[, ]+)?(?:use|make|set|change|i meant?) "
                         rf"(?:(?:it|that) )?(?:to )?({number})(?: instead)?)*[.!]?", request)
    if match:
        return match[3], match[1], match[4] or match[2]
    return None


def scene_script(order):
    """A single named GDScript he explicitly asks to change for a named scene."""
    scene, request = scene_request(order)
    if not scene or len(request) > 400:
        return ""
    if literal := scene_constant(order):
        return literal[0]
    scripts = re.findall(r"(?i)(?<!\S)([\w-]+\.gd)\b", request)
    if len(scripts) != 1 or not re.search(r"(?i)\b(?:using|in|inspect) [\w-]+\.gd\b", request):
        return ""
    text = " ".join(re.findall(r"[\w']+", request.casefold().replace("’", "'")))
    if re.search(r"\b(?:never|not|without|instead|avoid|before|later|if|unless|only inspect|explain|tell|show)\b|n't\b", text):
        return ""
    # A bug report may come before a direct instruction to inspect a script and fix it.
    if re.fullmatch(r"(?i)[\w ,]+, inspect [\w-]+\.gd, and fix it(?: [\w ]+)?[.!]?", request):
        text = "fix " + text
    return scripts[0] if codepatch.order(text, request) else ""


def nodes_of(text):
    """The nodes of a .tscn file: [(name, kind or scene, parent, the paths it is made with)]."""
    ids = {m[2]: m[1] for m in re.finditer(r'\[ext_resource [^\]]*?path="([^"]+)"[^\]]*? id="?([^"\]\s]+)"?', text)}
    out = []
    for part in re.split(r"(?m)^(?=\[)", text):
        if m := re.match(r"\[node ([^\n]*)\]", part):
            get = lambda k: (x[1] if (x := re.search(rf'\b{k}="([^"]*)"', m[1])) else "")
            made = re.search(r'instance=ExtResource\( ?"?([^")]+)"? ?\)', m[1])
            script = re.search(r'(?m)^script = ExtResource\( ?"?([^")]+)"? ?\)', part)
            out.append(dict(name=get("name"), kind=get("type"), parent=get("parent"), scene=ids.get(made[1], "") if made else "", script=ids.get(script[1], "") if script else ""))
    return out


def read(path):
    try:
        return Path(path).read_text("utf-8", "replace") if os.path.getsize(path) < 4_000_000 else ""
    except OSError:
        return ""


# ---- errors ----------------------------------------------------------------------
NULL = r"(?:null instance|Nil|previously freed)"
SAYS = [(re.compile(p), text) for p, text in (
    (rf"Invalid (?:get index|access to property or key) '(?P<a>[^']+)'.*{NULL}", "{it} isn't there, so there is no {a} to read"),
    (rf"Invalid (?:set index|assignment of property or key) '(?P<a>[^']+)'.*{NULL}", "{it} isn't there, so there is nothing to set {a} on"),
    (rf"(?:Attempt to call function|Invalid call\. Nonexistent function) '(?P<a>[^']+?)(?: \(on base:[^']*)?'.*{NULL}", "{it} isn't there, so {a} cannot be called on it"),
    (r"Invalid call\. Nonexistent function '(?P<a>[^']+?)' in base '(?P<b>[^']+)'", "a {b} has no function called {a}"),
    (r"Invalid (?:get index|access to property or key) '(?P<a>[^']+)' (?:\(on base: '|on a base object of type ')(?P<b>[^']+)'", "a {b} has no {a}"),
    (r"Invalid (?:set index|assignment of property or key) '(?P<a>[^']+)' (?:\(on base: '(?P<b>[^']+)'\)|with value of type '(?P<c>[^']+)' on a base object of type '(?P<d>[^']+)')", "{a} cannot be set like that there"),
    (r"Node not found: \"(?P<a>[^\"]+)\" \(relative to \"(?P<b>[^\"]+)\"\)", "there is no node {a} under {b}"),
    (r"Invalid operands '(?P<a>[^']+)' and '(?P<b>[^']+)' in operator '(?P<c>[^']+)'", "{a} and {b} do not go together with {c}"),
    (r"Division by zero", "it divides by zero"),
    (r"Out of bounds get index '(?P<a>[^']+)'", "it asks for entry {a}, and the list is shorter than that"),
    (r"Identifier (?:\"|')?(?P<a>\w+)(?:\"|')? (?:not declared|is not declared).*", "{a} is used there, and nothing with that name was made"),
    (r"Too (?:few|many) arguments for (?:\"|')?(?P<a>[\w.]+)", "{a} gets the wrong number of values"),
    (r"NullReferenceException.*", "something there was never set, so it is null"),
    (r"The (?:variable|object of type '?(?P<a>[^' ]+)'?).*(?:has not been assigned|destroyed).*", "something it needs was not assigned in the Inspector, or is destroyed already"))]


def plainly(text, line="", folder=None, script=""):
    """An error in words that a beginner knows, with the likely slip when the project shows it. Without a rule for it, the engine's own words."""
    text = " ".join(str(text).split())
    for p, told in SAYS:
        if m := p.search(text):
            it = "Something on that line"
            hint = ""
            if "{it}" in told:
                if n := re.search(r"([$%])(?:\"([^\"]+)\"|([\w/]+))|get_node(?:_or_null)?\(\s*\"([^\"]+)\"", line):
                    path = n[2] or n[3] or n[4]
                    it = (n[1] or "$") + path
                    hint = meant(path, folder, script)
                elif n := re.search(rf"(\w+)(?:\[[^\]]*\]|\([^)]*\))?\.{re.escape(m['a'])}\b", line):
                    it = n[1]
                    source = read(Path(folder) / script.removeprefix("res://")) if folder and script else ""
                    if d := re.search(rf"(?m)^\s*@onready var {re.escape(n[1])}\b[^\n]*?[$%](?:\"([^\"]+)\"|([\w/]+))", source):
                        hint = meant(d[1] or d[2], folder, script)
            return told.format_map({"it": it, **{k: v or "it" for k, v in m.groupdict().items()}}) + ("." + hint.rstrip(".") if hint else "")
    return re.sub(r"^Parse Error: ", "", text)[:260].rstrip(".")


def meant(path, folder, script):
    """" Enemy has a Sprite2D: ..." when a scene that uses this script has a node with nearly that name."""
    if not folder or not script:
        return ""
    want, close = flat(path.rsplit("/", 1)[-1]), []
    for f in files(folder):
        if f.endswith(".tscn"):
            every = nodes_of(read(Path(folder) / f))
            if any(n["script"] == script for n in every):
                if any(n["name"] == path.rsplit("/", 1)[-1] for n in every):
                    return ""
                close += [n["name"] for n in every if want.split()[0] in flat(n["name"]).split() or difflib.SequenceMatcher(None, want, flat(n["name"])).ratio() > .7]
    return f" The scene has {listed(close[:2])}, which is probably what it should say." if close else " No scene with this script has a node of that name."


UNITY = re.compile(r"(?m)^(?P<text>(?:\w+(?:\.\w+)*Exception\b[^\n]*|(?P<file>Assets[\\/][^\n(]+)\((?P<line>\d+),\d+\): error (?P<code>CS\d+: [^\n]+)))(?P<rest>(?:\n(?!\n)[^\n]*){0,14})")
UNITY_AT = re.compile(r"\(at (?P<file>Assets[\\/][^:\n]+):(?P<line>\d+)\)")
UNREAL = re.compile(r"(?m)^(?:\[[^\]\n]*\]){0,2}(?P<who>\w+): Error: (?P<text>[^\n]+)")


def logged(e):
    """The errors of Unity or Unreal from the log their makers document, the last ones at the end."""
    if e.engine == "unity":
        path = Path(os.environ.get("LOCALAPPDATA", "")) / "Unity/Editor/Editor.log"
    else:
        path = max((e.folder / "Saved/Logs").glob("*.log"), key=lambda p: p.stat().st_mtime, default=None)
    if not path or not path.is_file():
        raise Trouble(f"I found no log of {'Unity' if e.engine == 'unity' else 'Unreal'} for this project")
    with open(path, "rb") as f:                 # these grow to gigabytes
        f.seek(max(0, os.path.getsize(path) - 1_500_000))
        text = f.read().decode("utf-8", "replace").replace("\r", "")
    out = []
    if e.engine == "unity":
        for m in UNITY.finditer(text):
            at = UNITY_AT.search(m["rest"] or "")
            file, line = (m["file"], m["line"]) if m["file"] else (at["file"], at["line"]) if at else ("", 0)
            out.append(dict(kind="listed", text=m["code"] or m["text"], stack=[[file.replace("\\", "/"), int(line), ""]] if file else []))
    else:
        for m in UNREAL.finditer(text):
            at = re.search(r"(?P<file>[A-Za-z]:[^\n():]+\.(?:cpp|h))\((?P<line>\d+)\)", m["text"])
            out.append(dict(kind="listed", text=m["text"], stack=[[at["file"], int(at["line"]), ""]] if at else []))
    return out[-30:]


class Engine(gameparts.Parts):
    DO, WHOLE = {"engine"}, True                # quick() gets his words as they came: "1.5" and "-20" count
    PROOF = "Godot answered how it is now"
    PROMPT = ""                                 # around() gives the steps while an engine's editor is in front
    STEPS = """The Godot editor is in front. These steps work inside it, exactly and in the background. Never click, type or press keys there for what they can do:
{"do":"engine","act":"run"}  the game; "current":true this scene only; "scene":"pause menu"; "again":true.  "act":"stop"
{"do":"engine","act":"error"}  why it stopped, or its errors; "go":true opens that line. Then look
{"do":"engine","act":"open","name":"player script","line":20}  files only, NOT nodes. Opening a scene switches away from the current one. "act":"read" reads a named .gd or .tscn without switching. "act":"find" locates a file; "act":"uses" lists references
{"do":"engine","act":"add","kind":"Camera2D","to":"Player","name":"Cam","count":1}  a node class; "shape":"circle" for a collision shape; "text" for a label
{"do":"engine","act":"add","kind":"Lantern","scene":true,"to":"World","name":"Light"}  instantiate Lantern.tscn without opening it. Then set position on Light and other properties by child path, e.g. {"do":"engine","act":"set","on":"Light/Audio","of":"stream","to":"click.wav"}
{"do":"engine","act":"add","kind":"Post-123456.glb","scene":true,"to":"Props","name":"Post","ground":true,"beside":"Barrel","size":{"height":1.5}}  a model: the exact file name Blender gave, or one of his files. ground: its foot at the height of the ground. beside: next to that node without touching it. size (height, width, depth or longest, in metres) only if he said one and the file does not have it. It answers with the measured size
After Blender export selection for a level use {"do":"engine","act":"place_model"} alone. It uses his words and the checked model for the size, neighbour, count, collision and walk on W, then saves the level. Tell him the resulting size and whether it's solid. Not for a file-only export.
Files for animate, when, set stream or a model may still lie in his folders or be marked in File Explorer: give the exact file name, a copy goes into the project by itself. No import step before.
{"do":"engine","act":"animate","file":"run.png","animation":"run","fps":10,"to":"Player","name":"Runner"}  (fps as he said it, else leave it out and tell him the speed) cuts a sprite sheet into frames that play in a NEW AnimatedSprite2D. The grid is read off the picture: give "columns","rows" only if he said them. "first":4 (from 1 on), "count":8, or "frames":[1,2,3,2] in the order he wants; pingpong:true forward and back; loop:false for once. "into":"Sprite" puts it into an AnimatedSprite2D that is there
{"do":"engine","act":"when","on":"Oil","event":"pressed","play":"sizzle.ogg","volume_db":-6,"loop":false}  a sound each time something happens, all in this one step: event is pressed (a button), jump or land (a character), touched (an area; "by":"Player"), or a signal of that node such as timeout or one of its script; event start without on: when the scene starts. "action":"dash" instead of on and event for a key of the input map. play: a file, or a list for a random one each time. "of":"Pan" uses a sound player that is there, else one is made. "peak":-3 instead of volume_db sets the loudest point. An animation of a sprite on a signal: "of":"Door","animation":"open"
Never make a blank script for that, and never set a value he did not ask for.
{"do":"engine","act":"rename","of":"Enemy","to":"Boss"}  "act":"copy", "remove" (it asks him itself), "select"
{"do":"engine","act":"script","name":"coin","to":"Door"}  attaches one; "new":true makes it
{"do":"engine","act":"set","of":"speed","on":"Player","to":300}  any Inspector value by its name; to: number, true, text, [x, y], {"color":[r,g,b]} from 0 to 1, a file; or "times":2, "plus":-10.  "act":"get" reads one, then look. {"do":"engine","act":"move","of":"it","way":"left","by":50}  without by: a little
{"do":"engine","act":"key","name":"dash","keys":[{"key":"Shift"}]}  input map: adds a key; "only":true takes the others off, "off":[{"key":"Space"}] this one; without keys: which key it is.  "mouse":1, "pad":0
{"do":"engine","act":"layers","of":"Player","why":"Platform"}  diagnose both named bodies. Use "hits" instead of "why" to add the target to the mask without losing other contacts; "off":true removes it. "on":"layer 3" changes membership. Disabled shape? Set "disabled" to false on the shape path, not the body.
{"do":"engine","act":"import","name":"pixel kit","place":"downloads"}  {"do":"engine","act":"save"} only to save scene edits: his game has a change only when it is saved, so save at the end.
{"do":"engine","act":"export","to":"web","test":true} release build: windows, linux, mac or web; one step per target; test only to try starting it, no run or save steps. {"do":"engine","act":"export","diagnose":true} by itself compares editor vs exported startup on this OS without changing the original.
Use node paths as shown, or "it" for the selected one. Get and set use "on" for the node, "of" for its property. A script is not a node property edit. Edits are unsaved. For a playtest, run after edits, check error and look at the game. Launch alone does not prove behavior. Only end with done after all requested steps are verified, and without expect: this window shows no text to check."""

    FREE = """Godot is in front, without my helper. Use {"do":"engine","act":"open","name":"player script"} for project scripts and scenes. find looks across the project, read reads a named script or scene, uses lists references, error checks the game log, run and stop control the game. For anything else use the editor directly and verify the result. Never install an add-on or restart Godot yourself."""

    def __init__(self, host):
        self.host, self.halt, self.kinds, self.last = host, False, {}, 0.0
        self.observed = None
        self.pending = None
        self.building, self.it, self.first = None, [], None          # what "it" and "this" are, in the middle of a request with several parts

    # ---- where ------------------------------------------------------------------
    def at(self, window):
        """The editor in front, or the one that the game in front was started by."""
        at = getattr(window, "at", None) or {}
        pid, name = at.get("pid"), str(getattr(window, "app", "") or "").casefold()
        if not pid or not name.startswith(("godot", "unity.exe", "unrealeditor")) or privacy.names.hides(app=name):
            return None
        if (p := project(pid)) and p[0] != "godot":
            return Editor(*p, pid)
        every = editors()
        if hit := next((e for e in every if e.pid == pid), None):
            return hit
        return next((e for e in every if p and os.path.normcase(str(e.folder)) == os.path.normcase(p[1])), None)      # the running game: same project

    def near(self, window):
        """The editor in front, or the only open one."""
        if e := self.at(window):
            return e
        every = editors()
        return every[0] if len(every) == 1 else None

    def folder_of(self, window):
        """The project of the editor or the game in front."""
        e = self.at(window)
        return str(e.folder) if e else ""

    def stands(self, window):
        """For lastlook.py: the nodes of the open scene with their values, line by line. Only where the helper is there already: nobody is asked for it."""
        e = self.at(window)
        if not e or not e.ready():
            return []
        look = e.ask("look", 2)
        paths = [n["path"] for n in look["nodes"][:80]]
        values = e.ask("properties", 2, nodes=paths)["of"] if paths else {}
        out = [f"scene {look['scene'] or 'not saved yet'}, running: {look['playing'] or 'nothing'}, actions: {', '.join(look['actions'])}"]
        for n in look["nodes"][:80]:
            out.append(f"node {n['path']} ({n['kind']})" + (f", script {n['script']}" if n.get("script") else "") + "".join(f", {p['name']} = {json.dumps(p['now'], ensure_ascii=False)[:60]}" for p in values.get(n["path"], ()) if p["name"] in SEEN))
        return out

    def mine(self, window):
        """The folder of the project whose editor is in front, or whose editor is the only one open. Other parts ask this before they take such words."""
        e = self.near(window)
        return str(e.folder) if e else ""

    # ---- his words --------------------------------------------------------------
    def quick(self, text, window):
        self.scan(text, window)
        if window is None or len(text) > 400:
            return None
        front = str(getattr(window, "app", "") or "").casefold().startswith(("godot", "unity.exe", "unrealeditor"))
        if self.recent_model and self.model_reply(text) and not getattr(window, "hasty", False):
            if self.same_model(self.near(window), window):
                return dict(do="engine", act="adjust_model")
        if front and window.app.casefold().startswith("godot") and (scene_script(text) or scene_setting(text)):
            return None                         # inspect the scene and its script together, not one literal in the .tscn
        if front and window.app.casefold().startswith("godot") and codepatch.script(text) and (e := self.at(window)) and e.ready():
            return dict(do="engine", act="edit", more=True)
        if not front and not re.search(r"(?i)\b(?:godot|the game|my game|import|the (?:error|crash))\b", text):
            return None
        if front and not window.app.casefold().startswith("godot"):
            e = self.at(window)
            if not e or e.engine not in editorlink.HELPERS:
                return None
            if step := editorlink.step(e, text):
                return step
            some = say.steps(text)
            return dict(do="engine", **some[0]) if some and len(some) == 1 and some[0]["act"] in ("error", "find") and self.fits(e, some[0]) else None
        t = say.clear(text)
        if re.fullmatch(r"(?:take|remove|delete|get)(?: out)? your helper(?: out)?(?: (?:of|from) (?:this|the|my) (?:project|game)| of (?:here|godot))?", t):
            some = [dict(act="leave")]
        elif undo.asked(t) == dict(do="undo"):
            some = [dict(act="back")]
        elif re.fullmatch(r"redo(?: (?:it|that|the last (?:one|change|step)))?", t):
            some = [dict(act="back", redo=True)]
        else:
            request = re.sub(r"(?i) in godot\b", "", text)
            some = editorwords.godot(request) or say.steps(request)
        if not some or not front and any(s["act"] not in ("run", "stop", "error", "import", "agent") for s in some):
            return None
        e = self.at(window) if front else self.near(window)
        if not e:
            return None
        if e.engine != "godot":
            return dict(do="engine", **some[0]) if len(some) == 1 and some[0]["act"] in ("error", "find") and self.fits(e, some[0]) else None
        if not say.direct(text, some):
            return None
        if not e.ready():
            return self.local(e, some)
        if getattr(window, "hasty", False):
            # A speech preview cannot wait on Godot. A .here file alone is not an answer.
            if not self.observed or self.observed[:2] != (e.pid, e.folder) or time.monotonic() - self.observed[2] > 2:
                return self.local(e, some)
            look = self.observed[3]
            if any(s["act"] not in ("size", "move", "remove", "copy", "select", "rename") and not (s.get("property") == "visible" and re.fullmatch(say.THIS, s["of"])) for s in some):
                return self.local(e, some)
        else:
            try:
                look = e.ask("look", .5)
            except Trouble:
                self.observed = None
                return None
            self.observed = e.pid, e.folder, time.monotonic(), look
        new = set()
        if re.fullmatch(r"(?:copy|turn(?: \w+)?) (?:it|this|that)(?: thing)?(?: off| on)?", say.clear(text)) or look and not look.get("playing") and re.fullmatch(r"stop (?:it|this|that)", say.clear(text)):
            return None                         # said of the music, the light and the cat just as well
        self.it, self.first = [], look["chosen"] if look else None
        try:
            for s in some:
                if not self.fits(e, s, look, new):
                    return None
        finally:
            self.it, self.first = [], None
        return dict(do="engine", **some[0]) if len(some) == 1 else dict(do="engine", act="each", steps=some)

    def scan(self, text, window):
        """Before an order about something of his: which names stand in the scene that is open? "Use the bounce sound for when the Hero jumps" is about the game, then."""
        if getattr(window, "hasty", False) or len(text.split()) < 8 or not made.OUTSIDE.search(text):
            return
        try:
            e = self.near(window) if window is not None else None
            look = e.ask("look", .5) if e and e.engine == "godot" and e.ready() else None
        except (Trouble, OSError):
            look = None
        made.opened([self.title(n, look) for n in look["nodes"][:200]] if look and not look.get("truncated") else [])

    def local(self, e, some):
        """Without a live helper, only an entire request we can carry out directly. Never offer an install on a guess."""
        if len(some) != 1:
            return None
        s = some[0]
        if s["act"] == "open" or s["act"] == "run" and s.get("scene"):
            name = s.get("name") if s["act"] == "open" else s["scene"] + " scene"
            if not name or len(self.matching(e, name)) != 1:
                return None
        elif s["act"] not in ("run", "stop", "error"):
            return None
        return dict(do="engine", **s)

    def whole(self, text, window):
        """Is all of this one request about the engine, though it looks like several?"""
        return bool(self.quick(text, window))

    def fits(self, e, s, look=None, new=()):
        """Is there really such a thing in this project? "Open my email" is not about a scene."""
        act = s["act"]
        if NEW in self.it and "it" in (s.get("of"), s.get("on"), s.get("to")):
            return True                         # about a node that the step before makes
        try:
            if act == "agent":
                return bool(getattr(self.host, "addons", {}).get("playtest"))
            if s.get("file") and act in ("set", "get"):
                return e.engine == "godot" and bool(find(s["file"], files(e.folder)))
            if act in ("open", "find", "uses", "read"):
                if act != "uses" and look and self.script_word(s.get("name", "")):
                    return True
                hits = find(s["name"], files(e.folder)) if s.get("name") else [1]
                return bool(hits) and (hits == [1] or hits[0][0] > 2.5) or act == "find" and bool(look and self.named(s["name"], look, loose=False) or e.engine == "godot" and self.scenes(e, s["name"]))
            if look is None:
                return False
            if act == "rename" and re.fullmatch(r"(?:the |this |that )?(?:folder|file|chat|tab|photo|picture)s?", str(s["of"])) or act == "set" and re.search(r"\b(?:minutes?|hours?|o'?clock|am|pm)\b", str(s.get("to", ""))):
                return False                    # a node can be called so, and his folder and his kitchen timer are more likely
            if act in ("size", "move", "remove", "copy", "select", "rename"):
                self.it = [n["path"] for n in self.which(s["of"], look, many=True)]
            elif act in ("set", "get"):
                if s.get("property") == "visible" and re.fullmatch(say.THIS, s["of"]):
                    self.it = [n["path"] for n in self.which(s["of"], look, many=True)]
                elif act == "set":
                    self.plan_changes(e, [s], look)
                else:
                    self.it = [n["path"] for n, _, _ in self.place(e, s, look)]
            elif act == "add":
                self.kind(e, s, look)
                if s.get("to") and s["to"] not in new:
                    self.which(s["to"], look)
                if s.get("name"):
                    new.add(s["name"])
                self.it = [NEW]
            elif act == "layers":
                self.which(s["of"], look)
            elif act == "script":
                self.which(s.get("to"), look)
                return bool(s.get("new") or find(s["name"] + " script", files(e.folder)))
            elif act == "key" and (s.get("off") or not s.get("keys")) and s.get("name") and not s.get("new"):
                return bool(self.action(s["name"], look["actions"]))
            elif act == "key" and s.get("keys") and s.get("name") and not s.get("new"):          # "set the alarm to seven"
                return bool(self.action(s["name"], look["actions"]) or re.search(r"\b(?:bind|map|assign|keys?|button)\b", str(getattr(self.host, "asked", "") or "").casefold()))
            elif act == "run" and s.get("scene"):
                return bool(find(s["scene"] + " scene", files(e.folder)))
            return True
        except Trouble:
            return act == "select" and not re.fullmatch(say.THIS, s["of"]) and len(self.scenes(e, s["of"])) == 1

    def around(self):
        window = getattr(self.host.terppilot, "window", None)
        e = self.at(window) if window is not None else None
        order, far = getattr(self.host, "order", "") or self.host.asked, ""
        selected = window and (getattr(window, "app", "") or "").casefold() == "blender.exe" and (
            any(x.get("model") == "Godot" for x in self.job()) or re.search(r"(?i)\b(?:level|scene|game|next to|beside|along|path|walk\w*|godot|by (?:my |the |that )?\w+)\b", order))
        if not e and window is not None and (selected or made.crosses(order)) and (e := self.near(window)) and e.engine == "godot" and e.ready():
            far = "His game is open in Godot, behind this window. The engine steps below work from here, too: do not go there first.\n"
        elif not e:
            return ""
        if e.engine != "godot":
            return '{"do":"engine","act":"error"} reads the last errors of this engine from its own log, then look. {"do":"engine","act":"find","name":"player"} finds a file of the project.'
        request = say.steps(order) if order and len(order) <= 400 and not far else None
        if request and len(request) == 1 and (request[0].get("file") or request[0]["act"] in ("read", "uses", "find")) and not (scene_script(order) or scene_setting(order)):
            return "For the saved Godot file, use this step without any add-on: " + json.dumps(dict(do="engine", **request[0])) + ". Then look."
        out = [self.STEPS]
        if e.ready():
            try:
                look = e.ask("look", 1.5)
                nodes = []
                for n in look["nodes"][:60]:
                    details = n["kind"]
                    if n["path"] == ".":
                        details += ", root " + look["root"]
                    if n.get("script"):
                        details += ", " + n["script"]
                    if "layer" in n:
                        details += f", layer bits {int(n['layer'])}, mask bits {int(n['mask'])}"
                    if "frames" in n:
                        details += f", {n['frames']} frames"
                    if "shape" in n:
                        details += ", " + (n["shape"] or "empty shape") + (", disabled" if n["off"] else "")
                    nodes.append(f"{n['path']} ({details})")
                out.append(f"Project {json.dumps(look['project'])}, open scene {look['scene'] or 'not saved yet'}. Selected: {', '.join(look['chosen']) or 'nothing'}. Nodes: {'; '.join(nodes)}" + (f" and {len(look['nodes']) - 60} more" if len(look["nodes"]) > 60 else "") + f". Actions: {', '.join(look['actions'])}. Running: {look['playing'] or 'nothing'}")
                if look.get("key_location") and modifier_side(order):
                    out.append("This helper distinguishes left and right Shift, Ctrl and Alt. Give the plain key name. "
                               "It applies the side from his order and checks the result. Report only the side he asked for.")
                    mentioned = f" {flat(order)} "
                    bindings = {a: keys for a, keys in look["actions"].items() if f" {flat(a)} " in mentioned}
                    if bindings:
                        out.append("Current bindings (data, [] means unbound): " + json.dumps(bindings))
            except Trouble:
                return self.FREE
        elif not self.offered(e).exists():
            return self.FREE + ' Only for live node or Inspector changes you may use {"do":"engine","act":"add","kind":"Camera2D","to":"Player"} or {"do":"engine","act":"set","of":"speed","on":"Player","to":300}; these offer an optional helper first.'
        else:
            return self.FREE
        scene, request = scene_request(order)
        if scene:
            out.append(f'Work in {scene}: open it first. To test that scene use "current":true. To run the main project omit both current and scene; an edited component may not run on its own.')
            if value := scene_value(self.direct_order()):
                out.append("Use the final value only: " + json.dumps(value[1]) + ". After any correction save again and repeat the playtest. A live get does not verify disk or an earlier build.")
        elif order and COPY_SCENE.match(order.strip()) and re.search(r"(?i)\b(?:scene|tscn)\b", order):
            out.append('Read the saved source scene, then {"do":"engine","act":"duplicate_scene"} copies it to the new name from his request after approval and opens the copy. Only edit the copy, never the source. For a CanvasModulate use its color property with {"color":[r,g,b]}. Save and test the current scene.')
        if instance := NAMED_SCENE.match(request):
            out.append(f'For {instance["name"]} use add with "kind":"{instance["kind"]}","scene":true. A blank node would lose the scene contents.')
        if node_fix(order):
            out.append('For this node path correction: run, error with "go":true to open the exact line, stop, then {"do":"engine","act":"repair"}. It verifies the debugger and asks him before changing the script. Never change an Inspector value instead.')
        elif script := scene_script(order):
            out.append(f'Open {scene}, read {script}, stop any playtest, then use {{"do":"engine","act":"edit"}}. This opens the attached script and offers a checked replacement for approval. Do not edit the input map to handle keys in code. Save and test if approved.')
        if selected:
            out.append('To bring an existing model here, use {"do":"blender","words":"export selection for game"} then {"do":"engine","act":"place_model"}. '
                       'Blender resolves a name before the selection, including a rig and its walk. The level step chooses a side and spacing, '
                       'sizes to the player, sets collision unless he wants to walk through it, asks before binding W, and saves. '
                       'Walking THROUGH the model concerns collision, not a tutorial. No blank node or substitute.')
        elif e.ready() and made.crosses(order):
            out += self.media(e) + self.blender()
        return far + "\n".join(out)

    def told(self, s):
        return (s.get("came") or "Worked in the game engine").rstrip(".")

    def serve(self, step, window=None):
        self.halt, self.window = False, window
        if step.get("act") == "editor":
            e = self.at(window)
            if not e or e.engine not in editorlink.HELPERS:
                raise Trouble("Put the editor you asked about in front first")
            step["came"] = editorlink.serve(self, e, step)
            return step["came"]
        e = self.near(window)
        if not e:
            raise Trouble("no game engine with a project is open here")
        if e.engine == "godot" and step.get("act") not in ("leave", "stop", "read", "uses") and e.ready() and not e.current():
            self.renew(e)
        if step.get("act") in ("edit", "repair"):
            return self.edit(e, window, repair=step["act"] == "repair")
        some = step["steps"] if step.get("act") == "each" else [step]
        if e.engine == "godot" and step.get("act") in ("set", "get") and not step.get("file"):
            order = getattr(self.host, "order", "") or self.host.asked
            request = say.steps(order) if order and len(order) <= 400 else None
            if request and len(request) == 1 and request[0].get("file"):
                scene, _ = scene_request(order)
                if (not scene_setting(order) or scene_script(order) or not e.ready()
                        or e.ask("look")["scene"] != "res://" + self.project_file(e, scene).relative_to(e.folder).as_posix()):
                    raise pc.Unmatched("use the saved file step with its file name, not the Inspector")
        out = []
        self.it, self.first, self.now = [], e.ask("look")["chosen"] if len(some) > 1 and e.ready() else None, None
        if e.engine == "godot" and len(some) > 1:
            if all(s["act"] == "add" for s in some):
                step["came"] = self.add_nodes(e, some)
                return step["came"]
            if all(s.get("act") in ("set", "size", "move") for s in some[1:]):
                if some[0]["act"] == "add":
                    step["came"] = self.add_nodes(e, some[:1], some[1:])
                    return step["came"]
                if some[0]["act"] in ("set", "size", "move"):
                    step["came"] = self.change(e, some)
                    return step["came"]
            edits = {"set", "size", "move", "add", "animate", "copy", "rename", "remove", "script", "key"}
            if sum(s["act"] in edits for s in some) > 1:
                raise Trouble("I can't group those changes for one Undo. Ask for them separately")
        for s in some[:12]:
            do = getattr(self, "do_" + str(s.get("act") or "").casefold(), None)
            if not do:
                raise Trouble(f"there is no {s.get('act')!r} for engine")
            if e.engine != "godot" and s["act"] not in ("error", "find"):
                raise Trouble("For editor changes, ask me directly with that editor in front")
            try:
                if e.engine == "godot" and not e.ready() and self.by_hand(s):
                    raise pc.Unmatched("use the open Godot editor for that, without installing anything")
                out.append(do(e, s))
            except Trouble as why:
                if self.now and not out:        # Godot was started again just now, and what he had selected is not selected any more
                    raise Trouble(f"my helper is in the project now, but {why}")
                if out:
                    raise Trouble(" ".join(out) + f" Then: {why}")
                raise
            if self.halt:
                break
            e = self.now or e
        back = outcome.together(out, self.PROOF)
        step["came"] = str(back)
        return back

    window = None                               # the one in front when he asked
    now = None                                  # the editor after it was started again

    # ---- the helper -------------------------------------------------------------
    @staticmethod
    def by_hand(s):
        return s["act"] in ("back", "save", "selected") or s["act"] == "key" and not (s.get("keys") or s.get("new") or s.get("off"))

    def offered(self, e):
        key = hashlib.sha256(os.fsencode(os.path.normcase(e.folder.resolve()))).hexdigest()
        return self.host.data / "addons-data" / "godot" / key

    def renew(self, e):
        """Reload only our script. Never close the editor, save its scenes or change project settings."""
        folder = e.folder / "addons/terppilot"
        path = folder / "plugin.gd"
        marker = self.offered(e).with_suffix("." + helper_digest())
        if marker.exists():
            raise pc.Unmatched("use the editor without updating my helper")
        changed = "The Godot project or helper changed. I didn't send the edit."
        def installed():
            if (path.resolve() != e.folder.resolve() / "addons/terppilot/plugin.gd"
                    or pc.bytes_of(folder / "plugin.cfg") != CARD.encode()
                    or not e.ready()):
                raise Trouble(changed)
            return pc.bytes_of(path)
        before = installed()
        if not before or not before.replace(b"\r\n", b"\n").startswith(b"@tool\nextends EditorPlugin\n## TerpPilot"):
            raise Trouble("I don't recognize the helper in this project. Check addons/terppilot first.")
        def target():
            if self.halt or [x.pid for x in editors() if x.folder.resolve() == e.folder.resolve()] != [e.pid]:
                raise Trouble(changed)
            look = e.ask("look", still=lambda: self.halt)
            if look.get("script") == "res://addons/terppilot/plugin.gd":
                raise Trouble("Close the helper script in Godot before updating it.")
            return look["scene"], look["chosen"], look["root"]
        original = target()
        yes = self.host.approve(f"Update my small helper in the Godot project {e.folder.name}",
                                f"Replace {path} with the bundled script and reload it. I keep the previous script and leave the scene open.")
        if yes is not True:
            if not self.halt and not getattr(getattr(self.host, "s", None), "unanswered", False):
                pc.keep(marker, "")
            raise Declined("I left the project as it is")
        if target() != original or installed() != before:
            raise Trouble(changed)
        new = HELPER.read_bytes()
        if hashlib.sha256(new.replace(b"\r\n", b"\n")).hexdigest() != helper_digest():
            raise Trouble(changed)
        if before != new:
            backup = marker.with_suffix("." + hashlib.sha256(before).hexdigest() + ".gd.bak")
            pc.keep(backup, before)
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                staged = Path(tmp) / "script"
                pc.keep(staged, new)
                def replace():
                    if (self.halt or door.left() or installed() != before or pc.bytes_of(backup) != before
                            or pc.bytes_of(staged) != new):
                        raise Trouble(changed)
                    staged.replace(path)
                pc.patient(replace)
        e.ask("scan", 30, still=lambda: self.halt)
        stamp = e.ask("version", still=lambda: self.halt)
        if (stamp != dict(pid=e.pid, digest=helper_digest()) or not e.current()
                or installed() != new or target() != original):
            raise Trouble(changed)
        self.kinds.pop(e.pid, None)
        self.observed = None

    def helped(self, e):
        """The editor with the helper in it. The first time it asks him, and Godot starts again."""
        if e.ready():
            return e
        name = re.search(r'(?m)^config/name="([^"]*)"', read(e.folder / "project.godot"))
        name = name[1] if name else e.folder.name
        had = (e.folder / "addons/terppilot/plugin.gd").is_file() and PLUGIN in read(e.folder / "project.godot")
        if had and self.waited(lambda: e.ready(), 6):          # it is only starting
            return e
        marker = self.offered(e)
        if marker.exists():
            raise pc.Unmatched("use the editor without installing my helper")
        yes = self.host.approve(f"Put my small helper into the project {name} and start Godot again", "It adds the folder addons/terppilot and switches it on")
        if self.halt or not yes and getattr(getattr(self.host, "s", None), "unanswered", False):
            raise Declined("I left the project as it is")
        pc.keep(marker, "")                     # an offer was answered, never permission for a later install
        if not yes:
            self.host.say("Okay, no helper. I put nothing into your project and go on in Godot's own window, with its menus and keys. Say stop if you don't want that.")
            raise ByHand("the helper is not wanted in this project, so nothing was put into it. Do it in Godot's own window, with its menus, clicks and keys")
        was = [title for _, pid, title in native.titles() if pid == e.pid]
        for h, pid, title in native.titles():
            if pid == e.pid and TITLE.search(title):
                native.u.PostMessageW(native.w.HWND(h), 0x10, 0, 0)      # as with the cross: Godot asks about what is not saved
        gone = lambda: not psutil.pid_exists(e.pid)
        if not self.waited(gone, 4):
            self.host.say("Godot asks what to do with unsaved work. Answer it there, then I go on.")
            if not self.waited(gone, 90):
                raise Trouble("Godot is still open, so I changed nothing. Save there and ask me again")
        put(e.folder)
        p = subprocess.Popen([e.exe, "--path", str(e.folder), "--editor"], cwd=e.folder, creationflags=0x8 | 0x200, close_fds=True)

        def up():
            return next((x for x in editors() if os.path.normcase(str(x.folder)) == os.path.normcase(str(e.folder)) and x.current()), None)
        new = self.waited(up, 90)
        if not new:
            raise Trouble("Godot started, but my helper does not answer in it" if p.poll() is None else "Godot did not start again")
        self.now = new
        if any(".tscn" in title for title in was):
            self.waited(lambda: new.ask("look")["nodes"], 20)      # it opens his scenes again a moment later
        undo.note(self.host, "other", 'I put my helper into the project. Say "take your helper out of this project" to remove it.')
        return new

    def waited(self, test, seconds):
        end = time.perf_counter() + seconds
        while not (ok := test()) and time.perf_counter() < end and not self.halt:
            time.sleep(.1)
        return ok

    def do_leave(self, e, s):
        if not (e.folder / "addons/terppilot").is_dir():
            raise Trouble("my helper is not in this project")
        if not self.host.approve("Take my helper out of this project", "It removes the folder addons/terppilot"):
            raise Declined("I left it there")
        if e.ready():
            e.ask("leave")
            self.waited(lambda: not e.ready(), 5)
        folder = e.folder / "addons/terppilot"
        for x in ("plugin.gd", "plugin.gd.uid", "plugin.cfg"):
            (folder / x).unlink(missing_ok=True)
        for x in (folder, folder.parent):
            try:
                x.rmdir()                       # only what is empty now
            except OSError:
                break
        return "My helper is out of the project."

    def ask(self, e, act, wait=8, **data):
        return self.helped(e).ask(act, wait, lambda: self.halt, **data)

    def look(self, e):
        return self.ask(e, "look")

    def keep(self, e, d, what):
        """How "undo that" takes this one back: only while it is still the last thing done there."""
        if "history" not in d:
            return

        folder = str(getattr(e, "folder", "Godot"))
        receipt = dict(op="godot", pid=e.pid, folder=folder, history=d["history"], step=d["step"]) if getattr(e, "pid", None) else None
        undo.note(self.host, "other", what, lambda: self.reverse(e, d, what), group="scene", place=folder, independent=True, receipt=receipt)

    @staticmethod
    def reverse(e, d, what):
        if not e.ready():
            raise undo.Left("Godot was closed since, so I left it.")
        if e.ask("undo", history=d["history"], step=d["step"]).get("left"):
            raise undo.Left(f"You changed something in Godot since, so I left {what}. Ctrl+Z there goes back step by step.")

    def do_back(self, e, s):
        """His own last step in the editor. What was done from here goes back before anybody asks this."""
        what = self.ask(e, "back", redo=bool(s.get("redo")))["what"].replace(" (TerpPilot)", "")
        undo.note(self.host, "other", "", undo.gone("That was a step of yours in Godot. Say redo that."))
        return f"{'Did it again' if s.get('redo') else 'Took back'}: {what}." if what else f"There is nothing to {'redo' if s.get('redo') else 'undo'} in this scene."

    # ---- which node, which value -------------------------------------------------
    def named(self, text, look, loose=True):
        """The nodes with that name, those highest up first."""
        t = say.named(re.sub(r" (?:node|object|guy|thing)$", "", text))
        if not t and text != ".":
            return []
        nodes = look["nodes"]
        if "/" in text or text == ".":
            # The editor shows the root name, but get_path_to omits it.
            # Keep both matches if a child also bears the root's name.
            relative = text.removeprefix(look["root"] + "/")
            return [n for n in nodes if n["path"] in (text, relative)]
        name = lambda n: look["root"] if n["path"] == "." else n["path"].rsplit("/", 1)[-1]
        spoken = [(n, flat(name(n))) for n in nodes]
        bare = lambda x: re.sub(r" (?:2d|3d)$|(?: \d+| 2 d| 3 d)$", "", x)
        up = lambda hits: sorted(hits, key=lambda n: n["path"].count("/"))
        wanted = t.replace(" ", "")

        def called(node, spoken):
            raw = spoken.replace(" ", "")
            if raw == wanted:
                return True
            if not loose or not (wanted.startswith(raw) or wanted.endswith(raw)):
                return False
            cls = re.sub("[23]D$", "", node["kind"]).lower()
            kinds = ("light", cls) if cls.endswith("light") else ("particles", "particlesystem", "particleeffect") if cls.endswith("particles") else (cls,)
            return any(wanted in (raw + k, k + raw) for k in kinds)
        ways = [called, lambda n, x: bare(x) == t, lambda n, x: bare(x) == single(t)]
        if loose:
            kinds = KINDS.get(single(t), "")
            kinds = kinds if isinstance(kinds, tuple) else (kinds,) if kinds else ()
            ways += [lambda n, x: bare(flat(n["kind"])) == single(t) or any(n["kind"] in (k, k + "2D", k + "3D") for k in kinds), lambda n, x: set(single(t).split()) <= set(x.split())]
        for way in ways:
            if hits := [n for n, x in spoken if way(n, x)]:
                if t in ("root", "root node") or hits:
                    return up(hits)
        return [nodes[0]] if t in ("root", "root node", "scene", "whole scene") and nodes else []

    @staticmethod
    def described(text, look, other=None):
        if look.get("truncated"):
            raise Trouble("There are too many nodes to identify that one reliably")
        text, _, name = text.partition("|")
        if text.startswith("#other:") and other:
            kind = text.partition(":")[2]
            side = tint = ""
        elif m := re.fullmatch(r"#(left|right|top|bottom)?:(\w+):(red|green|blue)?", text):
            side, kind, tint = m.groups()
        else:
            raise Trouble("Say which node you mean")
        hits = []
        for node in look["nodes"]:
            if node is other:
                continue
            cls = re.sub(r"[23]D$", "", node["kind"]).lower()
            if kind in ("one", "object", "node", ""):
                if other and node["kind"] != other["kind"]:
                    continue
            elif cls != kind and not (kind == "light" and cls.endswith("light") or kind == "mesh" and cls == "meshinstance"):
                continue
            if tint:
                rgb = node.get("tint", [])[:3]
                i = ("red", "green", "blue").index(tint)
                if not rgb or rgb[i] <= max(rgb[:i] + rgb[i+1:]) * 1.25:
                    continue
            hits.append(node)
        if side and hits:
            if any("where" not in n for n in hits) or len({len(n["where"]) for n in hits}) != 1:
                raise Trouble("Those nodes have no common coordinate system")
            horizontal = side in ("left", "right")
            low = side == "left" if horizontal else (side == "top") == (len(hits[0]["where"]) == 2)
            coordinate = lambda n: n["where"][0 if horizontal else 1]
            edge = (min if low else max)(map(coordinate, hits))
            hits = [n for n in hits if math.isclose(coordinate(n), edge, abs_tol=1e-5)]
        if name:
            hits = [node for node in hits if flat(Engine.title(node, look)).replace(" ", "") == name.casefold()]
        if len(hits) != 1:
            raise Trouble("I need a unique node name for that description")
        return hits[0]

    @staticmethod
    def outermost(hits):
        """An imported House has a House inside. When all of them lie in one of them, it is that one."""
        return next(([n] for n in hits if all(x is n or x["path"].startswith(n["path"] + "/") for x in hits)), hits)

    def which(self, text, look, many=False):
        """The node he means, or with many the ones. "it" is what is selected."""
        if not look["nodes"]:
            raise Trouble("no scene is open")
        text = str(text or "it").strip()
        if look.get("truncated") and "/" not in text and not re.fullmatch(say.THIS, text):
            raise Trouble("There are too many nodes. Select the node first")
        if text.startswith("#"):
            hit = self.described(text, look)
            return [hit] if many else hit
        if many and " and " in text:
            # Resolve every name separately. A missing second name cannot
            # turn "hide Coin and Coin 2" into just "hide Coin 2".
            targets = [self.which(word, look) for word in text.split(" and ")]
            if len({n["path"] for n in targets}) != len(targets):
                raise Trouble("Those names do not identify different nodes")
            return targets
        if say.re.fullmatch(say.THIS + r"|he|she|they|its|his|(?:the )?selected.*", text):
            by = {n["path"]: n for n in look["nodes"]}
            chosen = self.first if self.first is not None and re.match(r"(?:this|that|these|those)\b", text) else self.it or look["chosen"]
            if hits := [by[p] for p in chosen if p in by]:
                if len(hits) != len(chosen):
                    raise Trouble("I cannot see the whole selection")
                if re.match(r"(?:both|these two)\b", text) and len(hits) != 2:
                    raise Trouble(f"only {self.title(hits[0], look)} is selected" if len(hits) == 1 else f"{len(hits)} nodes are selected, not two")
                if many or len(hits) == 1:
                    return hits if many else hits[0]
                raise Trouble(f"{len(hits)} nodes are selected. Pick one, or say its name")
            raise pc.Unmatched("nothing is selected in the scene. Click the node first, or say its name")
        if m := re.fullmatch(r"(?P<up>.+?)(?:'s|s') (?P<n>.+)", text):
            if ups := self.named(m["up"], look):
                if hits := [n for n in self.named(m["n"], look) if any(n["path"].startswith(u["path"] + "/") for u in ups)]:
                    if len(hits) != 1:
                        raise Trouble("More than one child matches. Select the one you mean")
                    return hits if many else hits[0]
        hits = self.named(text, look)
        if not hits:
            raise pc.Unmatched(f"there is no {say.named(text) or text} in this scene")
        if many and re.match(r"(?:all|both|the \w+s$|every)", text) and single(text) != text:
            return hits
        if len({flat(n["path"].rsplit("/", 1)[-1]) for n in hits}) == 1:
            hits = self.outermost(hits)
        if len(hits) > 1:
            raise Trouble(f"More than one node matches {text}. Select the one you mean")
        return hits if many else hits[0]

    @staticmethod
    def title(node, look):
        return look["root"] if node["path"] == "." else node["path"].rsplit("/", 1)[-1]

    @staticmethod
    def flatly(node, look):
        """Is it in a 2D scene? By itself, or by what it stands in."""
        by, path = {n["path"]: n for n in look["nodes"]}, node["path"]
        while True:
            if (k := by.get(path, {}).get("kind", "")).endswith(("2D", "3D")):
                return k.endswith("2D")
            if path == ".":
                return sum(n["kind"].endswith("2D") for n in look["nodes"]) >= sum(n["kind"].endswith("3D") for n in look["nodes"])
            path = path.rpartition("/")[0] or "."

    def values(self, e, paths):
        return e.ask("properties", nodes=paths)["of"]

    @staticmethod
    def value(text, list_):
        """The value he names among those of a node, and which part of it: (value, part or None)."""
        t = flat(re.sub(r"^(?:its|his|her|their|the|my) ", "", text.strip()))
        t = re.sub(r" (?:value|property|setting|variable)$", "", t)
        by = {flat(p["name"]): p for p in list_}
        ways = [t, flat(CALLED.get(t, "")), "is " + t, t + " enabled", "max " + t if t == "health" else ""]
        for w in filter(None, ways):
            if w in by:
                return by[w], None
        if m := re.fullmatch(r"(?:(?P<a>x|y|z)(?: (?P<of>position|scale|size|offset|velocity))?|(?P<of2>position|scale|size|offset|velocity) (?P<b>x|y|z))", t):
            p = by.get(flat(CALLED.get(m["of"] or m["of2"] or "", m["of"] or m["of2"] or "position")))
            if p:
                return p, "xyz".index(m["a"] or m["b"])
        if t in ("color", "colour", "tint"):
            p = by.get("color") or by.get("light color") or by.get("modulate")
            return (p, None) if p else None
        if t in ("opacity", "transparency", "alpha") and "modulate" in by:
            return by["modulate"], 3
        own = [p for p in list_ if p["own"]]
        hits = [p for p in own if set(t.split()) <= set(flat(p["name"]).split())]
        if len(hits) != 1:
            hits = [p for p in own if len(t) > 4 and difflib.SequenceMatcher(None, t, flat(p["name"])).ratio() > .8]
        if len(hits) != 1 and len(t.split()) > 1:
            hits = [p for p in list_ if set(t.split()) <= set(flat(p["name"]).split())]
        return (hits[0], None) if len(hits) == 1 else None

    def place(self, e, s, look):
        """The nodes and the value that a "set" is about: [(node, value, part)]."""
        of = re.sub(r"^(?:the |my )", "", s["of"].strip())
        if s.get("to") is True and (m := MORE.get(of)) and m[1]:            # "make him faster"
            s.pop("to")
            s.update(of=m[0], times=m[1])
            of = m[0]
        try:
            if (look.get("truncated") and re.fullmatch(r"[\w-]+", s.get("on") or "")
                    and not re.fullmatch(say.THIS, s["on"])):
                # Never infer uniqueness from the first page of the tree.
                on = [e.ask("exact", scene=look["scene"], name=s["on"])]
            else:
                on = self.which(s["on"], look, many=True) if s.get("on") else self.which("it", look, many=True)
        except Trouble:
            if s.get("on"):
                raise
            on = []
        known = look.get("defaults", {})

        def of_node(n):
            if n["path"] not in known:
                known.update(self.values(e, [n["path"]]))
            return known.get(n["path"], [])
        if re.fullmatch(say.THIS, of):
            if not on:
                raise Trouble("nothing is selected in the scene. Click the node first, or say its name")
            prime = "color" if isinstance(s.get("to"), dict) else s.get("property") or s.get("hint") or next((PRIME[k] for k in [on[0]["kind"]] if k in PRIME), "")
            hits = [(n, *hit) for n in on if (hit := self.value(flat(prime), of_node(n)) if prime else None)]
            if len(hits) != len(on):
                raise Trouble("Not every target has that setting")
            return hits
        if s.get("property"):
            on = self.which(of, look, many=True)
            hits = [(n, *hit) for n in on if (hit := self.value(flat(s["property"]), of_node(n)))]
            if hits and len(hits) == len(on):
                return hits
            raise Trouble(f"Not every target has a {s['property']}")
        hits = [(n, *hit) for n in on if (hit := self.value(of, of_node(n)))]
        if hits and len(hits) == len(on):
            return hits
        if hits or s.get("on"):
            raise Trouble(f"Not every target has a {of}")
        m = re.fullmatch(r"(?P<p>.+?) (?:of|on|for) (?P<n>.+)|(?P<n2>.+?)(?:'s|s') (?P<p2>.+)", of)
        splits = [((m["n"] or m["n2"]), (m["p"] or m["p2"]))] if m else []
        w = of.split()
        splits += [(" ".join(w[:i]), " ".join(w[i:])) for i in range(len(w) - 1, 0, -1)]
        for who, what in splits:
            candidates = self.named(who, look, loose=bool(m))
            if len(candidates) > 1:
                raise Trouble(f"More than one node matches {who}")
            for n in candidates:
                if hit := self.value(what, of_node(n)):
                    return [(n, *hit)]
        candidates = self.named(of, look)
        if len(candidates) > 1:
            raise Trouble(f"More than one node matches {of}")
        for n in candidates:
            prime = "color" if isinstance(s.get("to"), dict) else PRIME.get(n["kind"])
            if prime and (hit := self.value(flat(prime), of_node(n))):
                return [(n, *hit)]
        scripted = [n for n in look["nodes"] if n.get("script")][:40]
        every = self.values(e, [n["path"] for n in scripted]) if scripted else {}
        far = [(n, p, None) for n in scripted for p in every.get(n["path"], []) if p["own"] and flat(p["name"]) == of]
        if len(far) == 1:
            return far
        if far:
            raise Trouble(f"{listed([self.title(n, look) for n, _, _ in far][:4])} all have a {of}. Say whose, or select it")
        raise pc.Unmatched(f"I find no {of}" + (f" on {self.title(on[0], look)}" if on else " in this scene"))

    def turned(self, e, p, part, s):
        """What the value becomes, as the helper takes it."""
        now, kind = p["now"], p["type"]
        to = s.get("to")
        if "times" in s or "plus" in s or "by" in s:
            if not isinstance(now, (int, float, list)) or isinstance(now, bool):
                raise Trouble(f"{flat(p['name'])} is no number")
            more = lambda x: x * s["times"] if "times" in s else x + s["plus"] if "plus" in s else x + s["by"] * (-1 if x < 0 and "jump" in p["name"] else 1)          # by: his words. A jump goes up, which is a smaller y, and "raise it by fifty" makes it stronger
            to = ([more(x) if part is None or i == part else x for i, x in enumerate(now)] if isinstance(now, list) else more(now))
        elif part is not None:
            if not isinstance(to, (int, float)) or isinstance(to, bool):
                raise Trouble("I need a number for that")
            to = [to if i == part else x for i, x in enumerate(now)]
        elif isinstance(to, dict) and "color" in to:
            c = to["color"]
            c = say.COLORS.get(c) if isinstance(c, str) else c
            if kind != 20 or not isinstance(c, (list, tuple)) or len(c) not in (3, 4):
                raise Trouble(f"{flat(p['name'])} is no colour")
            to = [float(x) for x in c]
        if isinstance(to, float) and (math.isnan(to) or math.isinf(to)):
            raise Trouble("that is no number")
        number_ = isinstance(to, (int, float)) and not isinstance(to, bool)
        if kind == 1:
            if not isinstance(to, bool):
                raise Trouble(f"{flat(p['name'])} is only on or off")
            return to
        if kind in (2, 3):
            if kind == 2 and p["hint"] == 2 and isinstance(to, str):
                names = [x.rsplit(":", 1) if re.search(r":-?\d+$", x) else [x, str(i)] for i, x in enumerate(p["about"].split(","))]
                hits = [int(v) for n, v in names if flat(n) == flat(to)] or [int(v) for n, v in names if set(flat(to).split()) <= set(flat(n).split())]
                if len(hits) != 1:
                    raise Trouble(f"{flat(p['name'])} can be {listed([n for n, _ in names][:6])}")
                return hits[0]
            if not number_:
                raise Trouble(f"{flat(p['name'])} takes a number")
            if kind == 3 and p["name"] == "rotation" or "radians" in p["about"]:
                to = math.radians(to) if "to" in s else to
            return int(round(to)) if kind == 2 else float(to)
        if kind in (4, 21):
            return words_as_said(self.host, str(to)) if not isinstance(to, (bool, list, dict)) else figure(to)
        if kind in (5, 6, 9, 10):
            size = 2 if kind in (5, 6) else 3
            to = [float(to)] * size if number_ else to
            if not isinstance(to, list) or len(to) != size:
                raise Trouble(f"{flat(p['name'])} takes {size} numbers")
            return to
        if kind == 20:
            if isinstance(to, list) and len(to) in (3, 4):
                return to if len(to) == 4 else [*to, now[3]]
            raise Trouble("say a colour for that")
        if kind == 24:                          # a file: a texture, a sound
            if p["name"] in ("material", "material_override"):
                paths = files(e.folder)
                matches = [path for path in paths if path.endswith((".tres", ".res", ".material")) and flat(Path(path).stem).replace(" ", "") == flat(to).replace(" ", "")]
                if len(matches) != 1 or len(paths) >= MOST:
                    raise Trouble(f"I need one material named {to}")
                return "res://" + matches[0]
            if p["name"] == "stream" and "AudioStream" in p["about"]:
                paths = files(e.folder)
                audio = (path for path in paths if path.casefold().endswith(SORTS["sound"] + (".tres", ".res")))
                name = str(to).removeprefix("res://")
                if "/" in str(to):
                    matches = [path for path in audio if path == name]
                elif Path(name).suffix:
                    matches = [path for path in audio if Path(path).name.casefold() == name.casefold()]
                else:
                    spoken = re.sub(r" (?:sound|sfx|music|track)$", "", say.named(name))
                    matches = [path for path in audio if flat(Path(path).stem) == spoken]
                if not matches and len(paths) < MOST and Path(name).suffix:
                    return self.bring(e, str(to), "sound")
                if len(matches) != 1 or len(paths) >= MOST:
                    raise pc.Unmatched(f"I need one sound named {to} in this project")
                return "res://" + matches[0]
            hits = find(str(to), files(e.folder))
            if not hits:
                raise Trouble(f"there is no file {to} in this project")
            return "res://" + hits[0][1]
        raise Trouble(f"{flat(p['name'])} is nothing I can set by voice. It is in the Inspector")

    def plan_changes(self, e, steps, look):
        """Resolve the entire sentence against one tree before changing any property."""
        changes, details = {}, {}
        for step in steps:
            s = dict(step)
            move = s["act"] == "move"
            if move or s["act"] == "size":
                s.update(on=s["of"], of="position" if move else "scale")
            hits = self.place(e, s, look)
            self.it = [n["path"] for n, _, _ in hits]
            for n, p, part in hits:
                path, prop = n["path"], p["name"]
                key = (path, prop)
                if key not in changes:
                    changes[key] = dict(node=path, uid=n.get("uid", ""), property=prop, expect=p["now"], to=p["now"])
                change = changes[key]
                now = change["to"]
                name = self.title(n, look)
                moved = ""
                if move:
                    way = s["way"].removesuffix("wards")
                    if not isinstance(now, list) or way not in say.NUDGE or len(now) == 2 and way in ("forward", "back"):
                        raise Trouble(f"I can't move {name} that way")
                    by = s.get("by") or (16 if len(now) == 2 else .5)
                    x, y = say.NUDGE[way]
                    to = list(now)
                    to[0] += x * by
                    to[1] += y * by * (1 if len(now) == 2 else -1)
                    if way in ("forward", "back"):
                        to[2] += by if way == "back" else -by
                    moved = f"Moved {name} {way} by {figure(by)}{' pixels' if len(now) == 2 else ''}."
                elif source := s.get("source"):
                    if source == "@":
                        selected = self.first if self.first is not None else look["chosen"]
                        if len(selected) != 1:
                            raise Trouble("Select one source node first")
                        source = selected[0]
                        other = next((node for node in look["nodes"] if node["path"] == source), None)
                        if not other:
                            raise Trouble("I can't see the selected source")
                    else:
                        other = self.described(source, look, n) if source.startswith("#other:") else self.which(source, look)
                    values = self.values(e, [other["path"]])
                    hit = self.value(s["of"], values.get(other["path"], []))
                    if not hit or hit[0]["type"] != p["type"] or part is not None or hit[1] is not None:
                        raise Trouble("Those nodes need the same type of property")
                    src = hit[0]
                    to = changes.get((other["path"], src["name"]), {}).get("to", src["now"])
                else:
                    to = self.turned(e, dict(p, now=now), part, s)
                change["to"] = to
                details[key] = name, s, moved if key not in details else ""
        if not changes or len(changes) > 128:
            raise Trouble("Select between one and 128 properties to edit")
        return changes, details

    def direct_order(self):
        """Pilot may have appended a spoken correction without broadening order."""
        h = self.host
        order, goal = getattr(h, "order", ""), getattr(h, "goal", "")
        if order and (goal == order or (goal and goal.startswith(order + " ") and getattr(h.terppilot, "goal_split", 0))):
            return goal
        return order

    def current_edit(self, e):
        edit = self.pending
        order = self.direct_order()
        if edit and edit["editor"] == (e.pid, e.folder) and (order == edit["order"] or order.startswith(edit["order"] + " ")):
            return edit
        return None

    def change(self, e, steps):
        e = self.helped(e)
        look = self.look(e)
        order = self.direct_order()
        expected = scene_value(order)
        previous = self.current_edit(e)
        if expected and expected[2]:
            scene, final, _ = expected
            if (len(steps) != 1 or steps[0]["act"] != "set" or steps[0].get("file")
                    or not look["scene"] or Path(look["scene"]).name.casefold() != scene.casefold()
                    or not look.get("truncated") and len(self.named(final["on"], look, loose=False)) != 1):
                raise pc.Unmatched("I need the named scene and a single target for that correction")
            proposed, _ = self.plan_changes(e, steps, look)
            changes, details = self.plan_changes(e, [final], look)
            if len(changes) != 1 or proposed.keys() != changes.keys():
                raise pc.Unmatched("The proposed edit does not match the corrected node and property")
        else:
            changes, details = self.plan_changes(e, steps, look)
        self.only_his(look, [n for n in look["nodes"] if n["path"] in {path for path, _ in changes}])
        if len(changes) == 1:
            d = e.ask("set", **next(iter(changes.values())))
            results = [d]
        else:
            d = e.ask("change", changes=list(changes.values()))
            results = d["changes"]
        self.keep(e, d, "the Inspector changes")
        resave = False
        if order and look["scene"]:
            same = previous and previous["scene"] == look["scene"]
            resave = bool(same and previous["saved"] and previous["order"] != order and expected and expected[2])
            checks = previous["checks"] if same else {}
            checks.update(changes)
            self.pending = dict(editor=(e.pid, e.folder), scene=look["scene"], order=order, checks=checks, saved=False,
                                script=previous.get("script", "") if same else "")
        self.changed(e, look)
        told = []
        for ((_, prop), (name, s, moved)), result in zip(details.items(), results, strict=True):
            what = flat(prop)
            if moved:
                told.append(moved)
            elif prop == "visible":
                told.append(f"{name} is {'visible' if result['now'] else 'hidden'} now.")
            elif isinstance(s.get("to"), dict):
                told.append(f"{name} is {s['to']['color'] if isinstance(s['to']['color'], str) else 'coloured'} now.")
            elif isinstance(result["now"], bool):
                told.append(f"{name}: {what} is {figure(result['now'])}.")
            else:
                shown = (lambda v: figure(round(math.degrees(v), 1)) + " degrees") if prop == "rotation" and isinstance(result["now"], (int, float)) else figure
                told.append(f"{name}: {what} is {shown(result['now'])}, it was {shown(result['was'])}.")
        if resave:
            told.append(self.do_save(e, {}))
            if look.get("playing") == look["scene"]:
                told.append(self.do_run(e, dict(current=True)))
        return " ".join(told) + self.taken_in()

    def do_set(self, e, s):
        return self.saved(e, s) if s.get("file") else self.change(e, [s])

    do_size = do_move = do_set

    def do_get(self, e, s):
        if s.get("file"):
            return self.saved(e, s)
        e = self.helped(e)
        look = self.look(e)
        s = dict(s, on=s.get("on") or None)
        return " ".join(f"{self.title(n, look)}: {flat(p['name'])} is {figure(p['now'] if part is None else p['now'][part])}." for n, p, part in self.place(e, s, look))

    # ---- nodes -------------------------------------------------------------------
    def kind(self, e, s, look):
        """(class or "", scene or "", script or "", its name) for what he wants added."""
        raw = str(s["kind"])
        t = say.named(raw)
        said = {}
        if m := re.fullmatch(r"(?P<k>.+?) (?:that|which) (?:says|reads) (?P<text>.+)|(?P<k2>.+?) (?:saying|with the text) (?P<text2>.+)", t):
            t, said["text"] = m["k"] or m["k2"], words_as_said(self.host, m["text"] or m["text2"])
        one = single(t)
        if e.pid not in self.kinds:
            self.kinds[e.pid] = e.ask("kinds")
        have, own = self.kinds[e.pid]["kinds"], self.kinds[e.pid]["own"]
        under = self.which(s["to"], look) if s.get("to") else None
        flat_ = self.flatly(under or look["nodes"][0], look) if look["nodes"] else True
        by = {}
        for k in have:
            by.setdefault(flat(k).replace(" 2 d", " 2d").replace(" 3 d", " 3d"), k)

        def cls(x):
            if raw in have:
                return raw
            for y in (x + (" 2d" if flat_ else " 3d"), x, x + " layer"):
                if y in by:
                    return by[y]
            k = KINDS.get(x)
            if isinstance(k, tuple):
                return k[0 if flat_ else 1]
            return next((y for y in ((k + ("2D" if flat_ else "3D")), k) if y in have), None) if k else None
        every = files(e.folder)
        scenes = [f for f in every if f.endswith((".tscn", ".scn"))]
        if s.get("scene"):
            if raw.casefold().endswith((".glb", ".gltf")):
                path = self.bring(e, raw, "model")
                return dict(scene=path, name=pascal(flat(Path(path).stem)))
            exact = [f for f in scenes if flat(Path(f).stem).replace(" ", "") == flat(raw).replace(" ", "")]
            if len(exact) != 1 or len(every) >= MOST:
                raise Trouble(f"I need one scene called {raw}")
            return dict(scene="res://" + exact[0], name=pascal(flat(Path(exact[0]).stem)))
        hits = [x for x in find(one, scenes) if x[0] > 3.3]
        k = cls(one)
        if hits and (not k or s.get("more")) or hits and hits[0][0] > 3.9 and one not in ("timer", "button", "label", "camera", "sprite", "area"):
            return dict(scene="res://" + hits[0][1], name=pascal(flat(Path(hits[0][1]).stem)), **said)
        if k:
            return dict(kind=k, name=k if one in KINDS or cls(one) == k else pascal(one), **said)
        for name, path in own.items():
            if flat(name) == one:
                return dict(own=path, name=name, **said)
        w = one.split()
        for i in range(1, len(w)):              # an "attack timer" is a Timer with that name
            if k := cls(" ".join(w[i:])):
                if k == "Button":
                    said.setdefault("text", " ".join(w[:i]).capitalize())
                return dict(kind=k, name=pascal(one), **said)
        raise Trouble(f"I know no node and no scene called {t}")

    @staticmethod
    def project_asset(every, name):
        wanted = name.replace("\\", "/").removeprefix("res://").casefold()
        matches = [f for f in every if (f if "/" in wanted else f.rsplit("/", 1)[-1]).casefold() == wanted]
        if len(matches) != 1 or len(every) >= MOST:
            raise Trouble(f"I need one exact project file for {name}")
        return "res://" + matches[0]

    def do_animate(self, e, s):
        e = self.helped(e)
        filename = str(s.get("file") or "")
        if Path(filename).suffix and not filename.casefold().endswith((".png", ".webp")):
            raise Trouble("Which PNG sheet?")
        path = self.bring(e, filename, "picture")
        cols, rows, last, note = self.cells(e, path, s)
        first, reverse = s.get("first", 1), s.get("pingpong", False)
        if type(first) is not int or not 1 <= first <= cols * rows or not isinstance(reverse, bool):
            raise Trouble("I need the first frame on this sheet, counting from one")
        order = getattr(self.host, "order", "") or ""
        starts = re.findall(r"\b(?:start(?:ing)? (?:it )?(?:at|on|from)|from) frame (\d+)\b", order, re.I)
        if starts and int(starts[-1]) != (s["frames"][0] if s.get("frames") else first):
            raise Trouble("The first frame doesn't match your request")
        if not reverse and not s.get("frames") and re.search(r"\b(?:ping[ -]?pong|(?:forward|up) (?:then |and )?back(?:ward)?s?)\b", order, re.I):
            raise Trouble("The plan only goes forward. Should it go back and forth?")
        order_ = s.get("frames")
        if order_ is not None and (not isinstance(order_, list) or not 1 <= len(order_) <= 1024 or any(type(v) is not int or not 1 <= v <= cols * rows for v in order_)):
            raise Trouble(f"frames is a list of numbers from 1 to {cols * rows}, counted left to right and top to bottom")
        remaining = cols * rows - first + 1
        count, fps, loop = s.get("count", max(1, last - first + 1)), s.get("fps", 10), s.get("loop", True)
        if order_:
            count, reverse = len(order_), False
        elif type(count) is not int or not 1 <= count <= min(remaining, 1024):
            raise Trouble(f"I need a frame count that fits the sheet: it has {cols} columns and {rows} rows")
        if type(fps) not in (int, float) or not 0 < fps <= 240 or not isinstance(loop, bool):
            raise Trouble("I need the playback speed in frames per second and whether it loops")
        animation, name = s.get("animation", "default"), s.get("name", "AnimatedSprite2D")
        if not all(isinstance(v, str) and re.fullmatch(r"[\w -]{1,80}", v) and v.strip() for v in (animation, name)):
            raise Trouble("Use names with letters, numbers, spaces, underscores or hyphens")
        look = self.look(e)
        if not look["nodes"]:
            raise Trouble("no scene is open to put it in")
        parent = self.which(s["to"], look) if s.get("to") else look["nodes"][0]
        into = self.which(s["into"], look) if s.get("into") else parent if parent["kind"].startswith("AnimatedSprite") else None
        inside = lambda n: n["path"].rpartition("/")[0] == parent["path"].removeprefix(".")
        if not into and len(waiting := [n for n in look["nodes"] if n["kind"].startswith("AnimatedSprite") and n.get("frames") == 0 and (inside(n) or set(made.cut(self.title(n, look))) <= made.spoken_of(self.words_()))]) == 1:
            into = waiting[0]                   # an empty one stands there and waits for its frames
        old, before = "", {x["name"]: x for x in self.job() if x["kind"] == "node" and x.get("sheet")}
        if not into:                            # he changed his mind about the one this job made: it is changed, and no second one lies on top
            into = next((n for n in look["nodes"] if n["path"] in before and inside(n) and (before[n["path"]]["sheet"] == path or flat(self.title(n, look)) == flat(name))), None)
            if into and before[into["path"]]["sheet"] == path and not gameparts.BESIDES.search(self.words_()):
                animation = before[into["path"]].get("animation") or animation
        alone = not gameparts.BESIDES.search(self.words_())
        if into and into["path"] in before and alone:
            old = before[into["path"]].get("animation") or ""
        atlas = dict(path=path, columns=cols, rows=rows, first=first, count=count, pingpong=reverse, fps=fps, loop=loop, animation=animation, frames=order_ or [])
        if into:
            if not into["kind"].startswith("AnimatedSprite"):
                raise Trouble(f"{self.title(into, look)} is a {into['kind']}, not an AnimatedSprite2D. Leave into out, and a new one is made")
            self.only_his(look, [into])
            d = e.ask("animate", into=into["path"], uid=into.get("uid", ""), atlas=atlas, instead=old, start=alone or into.get("frames") == 0)
        else:
            d = e.ask("animate", under=parent["path"], uid=parent.get("uid", ""), name=name, atlas=atlas)
        self.it = d["made"]
        self.keep(e, d, "the animated sprite")
        self.changed(e, look)
        self.job().note("node", self.it[0], plays=f"{animation} from {Path(path).name}", sheet=path, animation=animation)
        self.job().used(path)
        which = f", frames {', '.join(map(str, order_))}" if order_ else f", from frame {first}" if first > 1 else ""
        return f"{'Put' if into else 'Added'} {self.it[0]} with {count} frames of {animation}{which}{', forward and back' if reverse else ''} at {fps:g} fps, {'looping' if loop else 'once'}, {'set to autoplay' if not into or alone or into.get('frames') == 0 else 'beside the one that plays there'}." + ("" if s.get("fps") and s["fps"] in gameparts.said_numbers(self.words_()) else f" He named no speed: tell him that it is {fps:g} frames a second.") + note + self.taken_in()

    def do_add(self, e, s):
        return self.add_nodes(e, [s])

    def add_nodes(self, e, steps, initial=()):
        e = self.helped(e)
        look = self.look(e)
        if not look["nodes"]:
            raise Trouble("no scene is open to put it in")
        plans = [self.plan_add(e, s, look, initial) for s in steps]
        if len(plans) == 1:
            d = e.ask("add", **plans[0][0])
            groups = [d]
        else:
            d = e.ask("add_many", groups=[p for p, _, _ in plans])
            groups = d["groups"]
        self.it = [path for group in groups for path in group["made"]]
        self.keep(e, d, "the new nodes")
        told = []
        self.changed(e, look)
        self.recent_model = None
        for s, (request, place, note), group in zip(steps, plans, groups, strict=True):
            if len(group["made"]) != request["count"]:
                raise Trouble("Godot did not add the requested nodes")
            for path in group["made"]:
                self.job().note("node", path, of=Path(request["scene"]).name if request["scene"] else request["kind"])
            if request["scene"]:
                self.job().used(request["scene"])
                if request["count"] == 1 and len(plans) == 1:
                    note += self.instead_of(e, request["scene"], group["made"][0])
            if model := request.get("model"):
                if not group.get("placed"):
                    raise Trouble("The Godot helper did not confirm placing this model. Update it before trying again")
                where = (("along " if model["along"] else "beside ") + model["beside"]) if model["beside"] else ""
                for path, box in zip(group["made"], group["placed"], strict=True):
                    row = self.job().note("node", path, scene=look["scene"], where=where, dimensions=box[3:], solid=model["solid"], plays=model["walk"])
                    self.model_summary(row)
                note += " On the ground. " + row["size"] + ", " + row["does"] + "."
                if len(plans) == 1 and group.get("uid"):
                    row.update(editor=(e.pid, str(e.folder)), uid=group["uid"], step=d["step"], history=d["history"])
                    self.recent_model = row
            elif len(plans) == 1 and request["count"] == 1 and (request["scene"].casefold().endswith((".glb", ".gltf")) or s.get("ground") or s.get("beside") or s.get("size")):
                try:
                    b = self.settle(e, group["made"][0], s)
                except Trouble as why:
                    if any(s.get(k) for k in ("ground", "beside", "size", "position")):
                        raise Trouble(f"{group['made'][0]} is in the scene now, but its place is not done: {why}")
                    b = {}                      # an older helper cannot measure, and nothing about its place was asked
                self.keep(e, b, "its place")
                if b.get("box"):
                    x, y, z = b["box"][3:]
                    note += f" It measures {figure(round(x, 3))} wide, {figure(round(y, 3))} tall and {figure(round(z, 3))} deep, its foot is at height {figure(round(b['box'][1], 3))}, at {', '.join(figure(round(v, 2)) for v in b['at'])}."
                    self.job().note("node", group["made"][0], size=f"{figure(round(y, 3))} m tall, {figure(round(x, 3))} wide, {figure(round(z, 3))} deep")
                    if b.get("near"):
                        note += f" It stands beside {b['near']}."
            names = listed(p.rsplit("/", 1)[-1] for p in group["made"])
            settings = ", ".join(f"{flat(k)}: {figure(v)}" for k, v in group.get("values", {}).items())
            told.append(f"Added {names}{place}" + (f" ({settings})" if settings else "") + f".{note}")
        return " ".join(told) + self.taken_in()

    def plan_add(self, e, s, look, initial):
        more = self.model_options(e, s, look)
        what = self.kind(e, s, look)
        if more and more["model"]["walk"]:
            more["model"]["control"] = self.event_script(e, "walk_input", more["model"]["control"])
        by = {n["path"]: n for n in look["nodes"]}
        if s.get("to"):
            under = self.which(s["to"], look)
        elif what.get("scene"):
            others = [n for n in look["nodes"] if n.get("scene") == what["scene"]]
            under = by.get(others[-1]["path"].rpartition("/")[0] or ".", look["nodes"][0]) if others else look["nodes"][0]
            if others:
                more["beside"] = others[-1]["path"]
        else:
            under = by.get(look["chosen"][0]) if len(look["chosen"]) == 1 and look["chosen"][0] in by else look["nodes"][0]
        note = ""
        if what.get("kind", "").startswith("CollisionShape") and "layer" not in under:           # it only counts right under a body or an area
            up = under["path"]
            while up != "." and "layer" not in by.get(up, {}):
                up = up.rpartition("/")[0] or "."
            if "layer" in by.get(up, {}):
                under = by[up]
            else:
                note = f" It does nothing there yet: {self.title(under, look)} is no body and no area."
        name = pascal(words_as_said(self.host, s["name"])) if s.get("name") else what["name"]
        order = getattr(self.host, "order", "") or self.host.asked
        if order and (instance := NAMED_SCENE.match(order.strip())) and name.casefold() == instance["name"].casefold():
            if Path(what.get("scene", "")).stem.casefold() != instance["kind"].casefold():
                raise pc.Unmatched(f'{name} must be an instance of the {instance["kind"]} scene, not a substitute')
        script = ""
        if what.get("own"):
            script, what["kind"] = what["own"], base_of(read(e.folder / what["own"].removeprefix("res://"))) or "Node"
        if initial:
            if script or any(step.get("source") for step in initial):
                raise Trouble("Set up the instance separately after adding it")
            defaults = e.ask("defaults", kind=what.get("kind", ""), scene=what.get("scene", ""))
            kind = defaults.get("kind") or what["kind"]
            self.it = self.first = ["."]
            preview = dict(nodes=[dict(path=".", kind=kind)], root=name, chosen=["."], defaults={".": defaults["properties"]})
            changes, _ = self.plan_changes(e, initial, preview)
            more["initial"] = list(changes.values())
        request = dict(under=under["path"], uid=under.get("uid", ""), kind=what.get("kind", ""), scene=what.get("scene", ""), script=script, name=name,
                       count=int(s.get("count") or 1), shape=s.get("shape") or "", text=s.get("text") or what.get("text") or "", **more)
        place = f" beside {self.title(by[more['beside']], look)}" if "beside" in more else f" under {self.title(under, look)}"
        if what.get("kind", "").startswith("CollisionShape") and not note:
            note = " It has a " + (s.get("shape") or "rectangle") + " as large as the picture. Drag its dots to fit." if any(n["path"].startswith(under["path"] + "/") and "Sprite" in n["kind"] or under["path"] == "." and "Sprite" in n["kind"] for n in look["nodes"]) else ""
        return request, place, note

    def do_rename(self, e, s):
        e = self.helped(e)
        look = self.look(e)
        n = self.which(s["of"], look)
        self.only_his(look, [n])
        to = words_as_said(self.host, str(s["to"]))
        to = to if re.fullmatch(r"\w*[a-z][A-Z]\w*|\w+_\w+", to) else pascal(to)
        if not to:
            raise Trouble("I need a name for it")
        d = e.ask("rename", node=n["path"], to=to)
        self.it = [n["path"][:-len(self.title(n, look))] + d["now"] if n["path"] != "." else "."]
        self.keep(e, d, f"the name {d['was']}")
        loose = [f for f in files(e.folder) if f.endswith(".gd") and re.search(rf"[$%/\"]{re.escape(d['was'])}\b", read(e.folder / f))] if "/" not in n["path"] else []
        return f"{d['was']} is {d['now']} now." + (f" {listed(Path(x).name for x in loose[:3])} still {'say' if len(loose) > 1 else 'says'} {d['was']}." if loose else "")

    def do_remove(self, e, s):
        e = self.helped(e)
        look = self.look(e)
        some = self.which(s["of"], look, many=True)
        names = [self.title(n, look) for n in some]
        if any(n["path"] == "." for n in some):
            raise Trouble("that is the root of the scene, and I leave it")
        inside = sum(any(x["path"].startswith(n["path"] + "/") for n in some) for x in look["nodes"])
        if not self.host.approve(f"Remove {listed(names)} from this scene" + (f", with the {inside} node{'s' * (inside != 1)} inside" if inside else "")):
            raise Declined("I removed nothing")
        d = e.ask("remove", nodes=[n["path"] for n in some])
        self.keep(e, d, listed(d["gone"]))
        self.changed(e, look)
        return f"{listed(d['gone'])} {'are' if len(d['gone']) > 1 else 'is'} gone. Ctrl+Z brings {'them' if len(d['gone']) > 1 else 'it'} back."

    def do_copy(self, e, s):
        e = self.helped(e)
        look = self.look(e)
        n = self.which(s["of"], look)
        count = int(s.get("count") or 1)
        name = pascal(words_as_said(self.host, s["name"])) if count == 1 and s.get("name") else ""
        d = e.ask("copy", node=n["path"], count=count, name=name)
        made_ = d["made"]
        if len(made_) != count or name and made_[0].split("/")[-1] != name:
            raise Trouble("I could not verify the named copy")
        self.it = made_
        self.keep(e, d, f"the copy of {self.title(n, look)}")
        self.changed(e, look)
        for x in made_:
            self.job().note("node", x, of=self.title(n, look))
        return f"Copied {self.title(n, look)}: {listed(p.rsplit('/', 1)[-1] for p in made_)}. It lies exactly on top of the first one."

    def do_selected(self, e, s):
        look = self.look(e)
        by = {n["path"]: n for n in look["nodes"]}
        some = [by[p] for p in look["chosen"] if p in by]
        return "Selected: " + listed([f"{self.title(n, look)}, a{'n' * (n['kind'][0] in 'AEIO')} {n['kind']}" for n in some]) + "." if some else "Nothing is selected in this scene."

    def do_select(self, e, s):
        e = self.helped(e)
        look = self.look(e)
        if not re.fullmatch(say.THIS, s["of"]) and not self.named(s["of"], look, loose=False):
            scenes = self.scenes(e, s["of"])
            if len(scenes) == 1:
                self.open_path(e, "res://" + scenes[0][0])
                look = self.look(e)
        some = self.which(s["of"], look, many=True)
        d = e.ask("choose", nodes=[n["path"] for n in some])
        return f"Selected {listed(p.rsplit('/', 1)[-1] if p != '.' else look['root'] for p in d['chosen'])}."

    # ---- scripts and files --------------------------------------------------------
    def do_script(self, e, s):
        e = self.helped(e)
        look = self.look(e)
        n = self.which(s.get("to"), look)
        every = files(e.folder)
        if s.get("new"):
            if made.crosses(self.words_()) and not re.search(r"(?i)\b(?:script|code)\b", self.words_()):
                raise Trouble('an empty script does nothing, and he did not ask for one. For a sound when something happens there is {"act":"when"}; for other behaviour write the whole script with file write and attach it')
            name = snake(s.get("name") or self.title(n, look))
            folder = next((os.path.dirname(f) for f in every if f.endswith(".gd") and not f.startswith("addons/")), "")
            path = "res://" + (folder + "/" if folder else "") + name + ".gd"
            if (e.folder / path.removeprefix("res://")).exists():
                raise Trouble(f"there is a {name}.gd already. Say attach the {flat(name)} script, or another name")
            base = n["kind"]
            loop = "_physics_process" if "Body" in base else "_process"
            text = f"extends {base}\n\n\nfunc _ready() -> void:\n\tpass\n\n\nfunc {loop}(delta: float) -> void:\n\tpass\n"
            d = e.ask("script", node=n["path"], path=path, text=text, open=True)
            self.keep(e, d, f"the script on {self.title(n, look)}")
            return f"Made {name}.gd in {folder or 'the project folder'} and put it on {self.title(n, look)}. It is open." + (f" It took the place of {Path(n['script']).name}." if n.get("script") else "")
        hits = find(s["name"] + " script", every)
        if not hits:
            raise pc.Unmatched(f"there is no script called {s['name']}")
        path = "res://" + hits[0][1]
        d = e.ask("script", node=n["path"], path=path)
        self.keep(e, d, f"the script on {self.title(n, look)}")
        self.changed(e, look)
        return f"{Path(path).name} is on {self.title(n, look)} now." + (f" It took the place of {Path(n['script']).name}." if n.get("script") and n["script"] != path else "")

    @staticmethod
    def script_word(name):
        return bool(re.fullmatch(r"(?:(?:its|his|her|this|that|the|the selected) )?(?:script|code)(?: (?:on|of) (?:it|this|that))?|", str(name).strip()))

    @staticmethod
    def matching(e, name):
        stem = flat(Path(name).stem) if name.endswith((".gd", ".tscn")) else re.sub(r" (?:script|scene|file|code)$", "", say.named(name))
        stem = stem.replace(" ", "")
        return [e.folder / path for _, path in find(name, files(e.folder))
                if path.endswith((".gd", ".tscn")) and flat(Path(path).stem).replace(" ", "") == stem]

    def project_file(self, e, name):
        """Only an exact, unique, project-local file in the editor he addressed."""
        if (getattr(self.window, "at", None) or {}).get("pid") != e.pid or getattr(self.host.terppilot, "guest", False):
            raise pc.Unmatched("put the project in front first")
        hits = self.matching(e, name)
        if len(hits) > 1:
            raise Trouble("Which file: " + " or ".join(sorted(p.relative_to(e.folder).as_posix() for p in hits)[:3]) + "?")
        if len(hits) != 1 or not hits[0].resolve().is_relative_to(e.folder.resolve()) or hits[0].stat().st_size > 4_000_000:
            raise pc.Unmatched("I need a single matching script or scene in this project")
        return hits[0]

    def do_duplicate_scene(self, e, s):
        """A new file beside the saved source. Never resave the active tab under another name."""
        h = self.host
        order = (h.goal or "").strip()
        copy = COPY_SCENE.match(order)
        if (not copy or h.order != h.goal or h.by_phone or not e.ready()
                or not re.search(r"(?i)\b(?:scene|tscn)\b", order)
                or re.search(r"(?i)\?|[\"“`]|\b(?:don't|do not|never|unless|instead|except|without|if)\b", order)):
            raise pc.Unmatched("Name the new scene and the scene to copy it from")
        name = copy["old"] + ".tscn"
        source = self.project_file(e, name)
        target = source.with_name(copy["new"] + ".tscn")
        reserved = os.path.isreserved(target.name) if hasattr(os.path, "isreserved") else target.is_reserved()
        if (source.name.casefold() != name.casefold() or source.relative_to(e.folder).parts[0].casefold() == "addons"
                or os.path.lexists(target) or reserved):
            raise pc.Unmatched("I need a saved project scene and a new, unused scene name")
        data = source.read_bytes()
        header, nl, body = data.partition(b"\n")
        if not header.startswith(b"[gd_scene ") or not nl or b"[node " not in body:
            raise pc.Unmatched("I could not identify a saved Godot scene")
        # A Godot resource UID belongs to exactly one file. Keep all dependency UIDs.
        new = re.sub(rb' uid="uid://[^"]+"', b"", header) + nl + body
        if h.approve(f"Create {target.name} beside {source.name}", "Copy the saved scene, sharing its external resources, and open the copy") is not True:
            raise Declined("I made no copy.")
        h.terppilot.check()
        if self.project_file(e, name) != source or source.read_bytes() != data:
            raise Trouble("The source scene changed. I made no copy.")
        try:
            with target.open("xb") as f:
                f.write(new)
        except OSError as ex:
            raise Trouble(f"I could not create {target.name}: {ex.strerror}") from ex
        undo.made(h, target, target.name)
        if target.read_bytes() != new:
            raise Trouble(f"I could not verify {target.name}")
        e.ask("scan", 30)
        return f"Copied {source.name}. " + self.open_path(e, "res://" + target.relative_to(e.folder).as_posix())

    def do_read(self, e, s):
        path = self.project_file(e, s["name"])
        body = read(path)
        if not body:
            raise Trouble(f"I could not read any text in {path.name}")
        return f"{path.name}: " + ("the beginning: " if len(body) > 5500 else "") + body[:5500]

    def saved(self, e, s):
        """One unambiguous literal, never a computed expression or a guessed target."""
        path = self.project_file(e, s["file"])
        raw = path.read_bytes()
        body = raw.decode("utf-8")
        script = path.suffix == ".gd"
        start = r"(?:@export\s+)?(?:var|const) " if script else ""
        pattern = rf'(?m)^{start}(\w+)[ \t]*(?::[ \t]*(?:bool|float|int|String)?[ \t]*)?=[ \t]*(true|false|-?(?:0|[1-9]\d*)(?:\.\d+)?|"[^"\\\r\n]*")[ \t]*(?:#.*)?\r?$'
        hits = [m for m in re.finditer(pattern, body) if flat(m[1]) == flat(s["of"])]
        if len(hits) != 1 or '\"\"\"' in body or "'''" in body or not script and not body[:hits[0].start()].rpartition("\n[")[2].startswith("node "):
            raise pc.Unmatched(f"I could not identify one literal {s['of']} in {path.name}")
        m = hits[0]
        if s["act"] == "get":
            return f"In {path.name}, {m[1]} is {m[2]}."
        order = getattr(self.host, "order", "") or self.host.asked
        exact = dict(act="set", file=s["file"], of=s["of"], to=s["to"])
        requested = say.steps(order)
        if requested != [exact]:
            raise pc.Unmatched("I need the name and a matching value for that file")
        value, old = requested[0]["to"], json.loads(m[2])
        if isinstance(old, str):
            quoted = re.search(r'(?i)\bto ["“]([^"”\\\r\n]*)["”][.!?]?\s*$', order)
            if not quoted:
                raise pc.Unmatched("quote the text to put there")
            value = quoted[1]
        elif type(value) not in (bool, int, float) or isinstance(value, bool) != isinstance(old, bool) or not math.isfinite(value):
            raise pc.Unmatched("that value is not the same kind as the one in the file")
        elif type(old) is int and value != int(value):
            raise pc.Unmatched("that is a whole number")
        new = json.dumps(type(old)(value), ensure_ascii=False)
        updated = (body[:m.start(2)] + new + body[m.end(2):]).encode("utf-8")

        def replace(before, after):
            def unchanged():
                if not path.resolve().is_relative_to(e.folder.resolve()) or pc.bytes_of(path) != before:
                    raise Trouble(f"{path.name} changed, so I left it alone")
            unchanged()
            if os.path.lexists(str(path) + ".new"):
                raise Trouble(f"{path.name}.new is already there")
            pc.keep(path, after, before_replace=unchanged)
            if pc.bytes_of(path) != after:
                raise Trouble(f"I couldn't verify {path.name} on disk")

        if updated != raw:
            before = undo.mark(path)
            replace(raw, updated)
            undo.written(self.host, path, raw, f"{m[1]} in {path.name}", before=before, expected=updated)
        return f"In the saved {path.name}, {m[1]} is {new}."

    def do_open(self, e, s):
        name = str(s.get("name") or "")
        line = int(s["line"]) if s.get("line") else -1
        if self.script_word(name):
            if not e.ready():
                if not name and line > 0:
                    current = re.search(r'(?m)^selected_script="res://([^"]+\.gd)"$', read(e.folder / ".godot/editor/editor_layout.cfg"))
                    if current and current[1] in files(e.folder):
                        return self.open_local(e, "res://" + current[1], line)
                raise pc.Unmatched("look at the selected node in Godot to find its script")
            look = self.look(e)
            path = next((n["script"] for n in look["nodes"] if n["path"] in look["chosen"] and n.get("script")), "") if name else look["script"]
            path = path or look["script"]
            if not path:
                raise Trouble("there is no script on what is selected")
        else:
            hits = find(name, files(e.folder), (".gd", ".cs") if line > 0 else (".tscn",), exact_scenes=not e.ready())
            if not hits:
                raise pc.Unmatched(f"I find no {say.named(name)} in this project")
            path = "res://" + hits[0][1]
            if len(hits) > 1 and hits[1][0] >= hits[0][0] - .005 and Path(hits[1][1]).suffix == Path(hits[0][1]).suffix:
                raise Trouble(f"several fit: {listed(x for _, x in hits[:3])}. Which one?")
        return self.open_path(e, path, line)

    def open_path(self, e, path, line=-1):
        if not e.ready():
            return self.open_local(e, path, line)
        d = self.ask(e, "open", path=path, line=line)
        if path not in (d.get("scene"), d.get("script"), d.get("file")):
            raise Trouble(f"Godot did not confirm opening {path}")
        if d.get("script") == path and line > 0:
            return f"{Path(path).name}, line {d['line']}." if d["line"] == line else f"{Path(path).name} has only {d['line']} lines, so I went to the last one."
        return f"Opened {Path(path).name}."

    @staticmethod
    def scenes(e, name):
        """Names of saved nodes, including scenes not open in the editor."""
        want = say.named(re.sub(r" (?:node|object)$", "", name)).replace(" ", "")
        return [(path, n["name"]) for path in files(e.folder) if path.endswith(".tscn")
                for n in nodes_of(read(e.folder / path)) if flat(n["name"]).replace(" ", "") == want]

    def do_find(self, e, s):
        hits = find(s["name"], files(e.folder))
        if not hits:
            if e.ready():
                look = self.look(e)
                if some := self.named(s["name"], look):
                    e.ask("choose", nodes=[some[0]["path"]])
                    return f"{self.title(some[0], look)} is in this scene" + (f", under {some[0]['path'].rpartition('/')[0]}" if "/" in some[0]["path"] else "") + ". I selected it."
            scenes = self.scenes(e, s["name"]) if e.engine == "godot" else []
            if len(scenes) == 1:
                path, node = scenes[0]
                return f"{node} is in {path}. " + self.open_path(e, "res://" + path)
            if scenes:
                return f"I found it in {listed(path for path, _ in scenes[:6])}."
            raise pc.Unmatched(f"I find no {say.named(s['name'])} in this project")
        best = [x for x in hits if x[0] >= hits[0][0] - .35][:4]
        path = best[0][1]
        shown = False
        if e.ready():
            shown = e.ask("open", path="res://" + path, show=True).get("file") == "res://" + path
        where = os.path.dirname(path)
        return f"{Path(path).name} is in {where or 'the project folder'}." + (" It is marked in the FileSystem dock." if shown else "") + (f" There is also {listed(x for _, x in best[1:])}." if len(best) > 1 else "")

    def do_uses(self, e, s):
        every = files(e.folder)
        hits = find(s["name"], every, (".tscn",))
        if not hits:
            raise pc.Unmatched(f"I find no {say.named(s['name'])} in this project")
        path = hits[0][1]
        uid = re.search(r'uid="(uid://\w+)"', read(e.folder / path)[:400] if path.endswith((".tscn", ".tres")) else read(str(e.folder / path) + ".import")) or re.search(r"(uid://\w+)", read(str(e.folder / path) + ".uid"))
        marks = [x for x in ("res://" + path, uid and uid[1]) if x]
        out = []
        for f in every:
            if f != path and f.endswith((".tscn", ".tres", ".gd", ".cs", ".godot", ".cfg")) and any(m in (text := read(e.folder / f)) for m in marks):
                n = sum(x["scene"] == "res://" + path for x in nodes_of(text)) if f.endswith(".tscn") else 0
                out.append(("project settings" if f == "project.godot" else Path(f).name) + (f" ({n} times)" if n > 1 else ""))
        if not out:
            return f"Nothing in the project names {Path(path).name}. A script can still put the name together while the game runs."
        return f"{Path(path).name} is used by {listed(out[:6])}" + (f" and {len(out) - 6} more" if len(out) > 6 else "") + "."

    def do_save(self, e, s):
        asked = getattr(self.host, "order", "") or self.host.asked or ""
        all_scenes = bool(re.fullmatch(r"(?i)(?:please )?save (?:everything|all(?: of it| (?:the )?scenes)?|the project|my work)[.!]?", asked.strip()))
        opened = self.look(e).get("opened", [])
        old = {}
        for name in opened:
            path = e.folder / name.removeprefix("res://")
            if not name.startswith("res://") or not path.is_relative_to(e.folder) or ".." in path.parts or path.suffix not in (".tscn", ".scn"):
                continue
            stamp = undo.mark(path)
            if stamp and len(stamp) == 5 and stamp[2] <= 16 << 20:
                raw = path.read_bytes()
                if hashlib.sha256(raw).hexdigest() == stamp[-1]:
                    old[name] = (path, raw, stamp)
        # A helper from before scoped saves must not silently save the other tabs.
        edit = self.current_edit(e)
        if edit and not all_scenes:
            while True:
                order = self.direct_order()
                if order != edit["order"]:
                    if not self.current_edit(e) or self.halt:
                        raise Trouble("The request changed. I can't confirm saving the latest edit")
                    edit["saved"] = False
                    if edit.get("script") and scene_constant(order):
                        self.edit(e, self.window)
                    elif not edit.get("script") and (latest := scene_value(order)) and latest[2]:
                        self.change(e, [latest[1]])
                    else:
                        raise Trouble("The request changed. I can't confirm saving the latest edit")
                    edit = self.pending
                saved = self.ask(e, "save_checked", scene=edit["scene"], checks=list(edit["checks"].values()), script=edit.get("script", ""))
                if saved.get("scene") != edit["scene"] or not saved.get("verified"):
                    raise Trouble("I could not verify the latest edit on disk")
                if order == self.direct_order():
                    edit["saved"] = True
                    break
        else:
            saved = self.ask(e, "save" if all_scenes else "save_scene")
        if not all_scenes and not saved.get("scene"):
            raise Trouble("Godot did not confirm saving the current scene")
        self.job().unsaved = ""
        names = saved.get("saved", {}) if all_scenes else {saved["scene"]: saved.get("sha", "")}
        if not names or set(names) - set(old) or all_scenes and set(opened) != set(old):
            undo.note(self.host, "other", "I can't put every scene saved by Godot back on disk.")
        for name, sha in names.items():
            if name not in old:
                continue
            path, raw, stamp = old[name]
            after = undo.mark(path)
            if not after or sha and after[-1] != sha:
                undo.note(self.host, "files", f"I couldn't verify the saved {path.name}.")
            elif stamp != after:
                undo.written(self.host, path, raw, f"{path.name} on disk", before=stamp, digest=after[-1])
        if all_scenes:
            return "Saved."
        summary = ""
        models = [x for x in self.job() if x.get("dimensions") and x.get("scene") == saved["scene"]]
        if models:
            row = models[-1]
            where = " " + row["where"] if row.get("where") else ""
            if len(models) == 1:
                summary = f" {row['name']}{where}: {row['size']}, {row['does']}."
            elif all(item["of"] == row["of"] and item["does"] == row["does"] and item.get("where") == row.get("where") for item in models):
                heights = [item["dimensions"][1] for item in models]
                low, high = min(heights), max(heights)
                size = f"{high:.3g}" if abs(high - low) < .001 else f"{low:.3g} to {high:.3g}"
                summary = f" {len(models)} pieces{where}, {size} m tall, {row['does']}."
        self.job().summary = summary.strip()
        return f"Saved {Path(saved['scene']).name}." + summary

    # ---- running, and what went wrong ---------------------------------------------
    picking = None

    @staticmethod
    def scene_text(window):
        """Read the small print as text, not as controls. Windows can lose the entire path at the editor's smaller scale."""
        import sight
        picture = getattr(window, "sight", None)
        if not picture or picture.read is None:
            return []
        return [name for name, _ in sight.pieces(sight.lines_in(picture.read, window.eyes, picture.size))]

    def picker(self, window):
        """Only the current project result of a search we just started, never a dialog's default button."""
        hwnd = window.at["window_id"]
        if native.u.GetForegroundWindow() != hwnd:
            return False
        if not self.picking:
            # A search he opened himself needs a real Godot dialog, not just words painted on a canvas.
            title = native.title(hwnd)
            if title not in ("Select Script", "Select Scene") or not (e := self.at(window)) or e.pid != window.at["pid"]:
                return False
            if (hwnd, e.pid, title) not in native.titles():
                return False
            window.look()
            hits = re.findall(r"(?m)^res://(.+?\.(?:gd|tscn))(?: \(recently opened\))?$", window.ocr)
            return len(hits) == 1 and hits[0] in files(e.folder)
        current, path, title, folder, guard = self.picking
        if current is not window or not self.search(window, title):
            return False
        if guard:
            guard()
        if title == "Go to Line":
            return "Line Number:" in window.ocr
        if title == "Select Scene":
            # Fuzzy Search draws a border through the final letter. The unfiltered
            # list can attest to the whole name, but never to the current selection:
            # only the full path Godot paints below the results after Ctrl+V can.
            spaced = path[:-5] + " .tscn"
            def paths(lines):
                return [line.removesuffix(" (recently opened)") for line in lines if line.startswith("res://") and ".tscn" in line]
            selected = paths(window.ocr.splitlines()) or paths(self.scene_text(window))
            guard()
            if selected == [path]:
                return True
            return (folder is not None and selected == [spaced]
                    and (folder / path[6:]).is_file() and not (folder / spaced[6:]).exists())
        # A small slash in a script path often reads as part of the next letter.
        expected = "res://" + "[/f]".join(re.escape(part) for part in path[6:].split("/"))
        return bool(re.search(rf"(?im)^{expected}(?: \(recently opened\))?$", window.ocr))

    @staticmethod
    def search(window, title):
        window.look()
        caption = native.title(window.at["window_id"])
        labels = {"Select Scene": r"Select Scene", "Select Script": r"Select Sc(?:ri|n)pt", "Go to Line": r"Line Number:"}
        return caption == title or TITLE.search(caption) and re.search("(?m)^" + labels[title] + "$", window.ocr)

    def search_box(self, e, title, keys):
        import gameplay
        scene = title == "Select Scene"
        if scene:
            watch = getattr(self.host.terppilot, "activity", None)
            serial = watch.serial if watch else None
            before = [(h, name) for h, pid, name in native.titles() if pid == e.pid]
            main = next((h for h, name in before if TITLE.search(name)), None)
            if not main or any(name == title for _, name in before):
                raise Trouble("Please finish the open Godot dialog first.")
        self.keyed(e, keys)
        if scene:
            stamp = gameplay.last_input()

        def own(h, pasted=False):
            nonlocal stamp
            if watch and (not watch.ready or watch.serial != serial):
                raise Trouble("You used the mouse or keyboard, so I stopped.")
            if pasted:
                stamp = gameplay.last_input()
            if gameplay.last_input() != stamp or (h, e.pid, title) not in native.titles():
                raise Trouble("Godot's search changed. I stopped.")
            if native.u.GetForegroundWindow() == main and any(x == main and pid == e.pid and TITLE.search(t) for x, pid, t in native.titles()):
                native.u.SetForegroundWindow(h)
                # Windows posts the activation to Godot's UI thread. The old foreground can
                # still be reported until Godot pumps that message.
                self.waited(lambda: native.u.GetForegroundWindow() != main or gameplay.last_input() != stamp, 1)
            if native.u.GetForegroundWindow() != h or gameplay.last_input() != stamp or (h, e.pid, title) not in native.titles():
                raise Trouble("I stopped because Godot's search is no longer in front.")

        def popup():
            if scene:
                found = [h for h, pid, name in native.titles() if pid == e.pid and name == title and all(h != old for old, _ in before)]
                if len(found) != 1:
                    return None
                h, = found
                own(h)
                w = self.host.desktop.at(dict(window_id=h, pid=e.pid, app_name=os.path.basename(e.exe)))
                if self.search(w, title):
                    own(h)
                    return w, lambda pasted=False: own(h, pasted)
                return None
            for h, pid, name in native.titles():
                if pid == e.pid and h == native.u.GetForegroundWindow() and (name == title or TITLE.search(name)):
                    w = self.host.desktop.at(dict(window_id=h, pid=pid, app_name=os.path.basename(e.exe)))
                    if self.search(w, title):
                        return w, None
        w = self.waited(popup, 3)
        if not w:
            raise pc.PutBack("Godot's search did not open")
        return w

    def dismiss(self, w, keys):
        from pilot import Stop
        try:
            self.host.terppilot.act(dict(do="key", keys=keys), w)
        except Stop as why:
            # Key-down can destroy a separate picker before Windows gets key-up. Verify the actual result instead.
            if type(why) is not Stop or native.u.IsWindow(w.at["window_id"]):
                raise

    def choose(self, e, title, keys, path, text):
        import borrow
        w, guard = self.search_box(e, title, keys)
        folder = None
        if guard:
            rows = [r.get("label") for r in w.rows.values()]
            if (rows if text in rows else self.scene_text(w)).count(text) == 1:
                folder = e.folder
        with borrow.Clip() as clip:
            clip.put(text)
            if guard:
                guard()
            self.host.terppilot.act(dict(do="key", keys="ctrl+v"), w)
            if guard:
                guard(pasted=True)

        def selected():
            if guard:
                guard()
            return self.picker(w) or re.search(r"(?m)^No (?:files|results) found", w.ocr) and "none"
        self.picking = w, path, title, folder, guard
        try:
            # Since 4.8 its search knows only files with a uid, and a scene that an agent wrote often has none
            hit = self.waited(selected, 3)
            if guard:
                guard()
            if not hit or hit == "none":
                why = f"I could not verify {path} in Godot's search"
                if title == "Go to Line":
                    raise Trouble(why)
                self.dismiss(w, "esc")          # nothing is opened yet, so the brain can go another way, by the files in the dock for example
                if self.searching(w, title):
                    raise Trouble(f"{why}, and it is still open")
                raise pc.PutBack(f"{why}, so I closed it again. Double-click {Path(path).name} in the FileSystem dock instead")
            self.dismiss(w, "enter")
        finally:
            self.picking = None
        if self.searching(w, title):
            raise Trouble("Godot's search is still open")

    def searching(self, w, title):
        return native.title(w.at["window_id"]) == title or native.u.IsWindow(w.at["window_id"]) and self.search(w, title)

    def open_local(self, e, path, line):
        import borrow
        scene = path.endswith(".tscn")
        if not path.endswith((".gd", ".tscn")) or scene and line > 0:
            raise pc.Unmatched("use Godot's editor to open that resource")
        name = Path(path).name
        if scene:
            # Search and the foreground tab identify a scene by its basename.
            # A shallower folder must not break a tie, nor a space before the dot.
            every = files(e.folder)
            names = {name.casefold(), name[:-5].casefold() + " .tscn"}
            matches = [p for p in every if p.rsplit("/", 1)[-1].casefold() in names]
            if len(matches) > 1:
                raise Trouble(f"Several scenes fit: {listed(matches[:3])}. Which one?")
            if len(every) >= MOST or matches != [path[6:]]:
                raise pc.Unmatched("I need a single matching scene in this project")
        self.choose(e, "Select Scene" if scene else "Select Script", "ctrl+shift+o" if scene else "ctrl+alt+o", path, name)
        layout = e.folder / ".godot/editor/editor_layout.cfg"

        def active():
            if scene:                           # switching between open scenes need not write the layout
                listed = any(row.startswith("open_scenes=") and f'"{path}"' in row for row in read(layout).splitlines())
                return listed and any(pid == e.pid and h == native.u.GetForegroundWindow() and title.removeprefix("(*) ").startswith(name + " - ") and TITLE.search(title) for h, pid, title in native.titles())
            return f'selected_script="{path}"' in read(layout).splitlines()
        if not self.waited(active, 4):
            raise Trouble(f"I could not verify that Godot opened {path}")
        if line > 0:
            self.choose(e, "Go to Line", "ctrl+l", path, str(line))
            w, _ = self.search_box(e, "Go to Line", "ctrl+l")
            pilot = self.host.terppilot
            with borrow.Clip(w) as clip:
                number = clip.copied(lambda: pilot.shortcut("ctrl+c", w, agreed=lambda: self.search(w, "Go to Line")))
            self.dismiss(w, "esc")
            if number != str(line):
                raise Trouble(f"Opened {name}, but I could not confirm line {line}")
            return f"{name}, line {line}."
        return f"Opened {name}."

    def keyed(self, e, keys):
        """Without the helper: the keys Godot comes with."""
        h = next((h for h, pid, title in native.titles() if pid == e.pid and TITLE.search(title)), None)
        if h is None:
            raise Trouble("I do not see the window of Godot")
        front = self.window if (getattr(self.window, "at", None) or {}).get("window_id") == h else self.host.desktop.at(dict(window_id=h, pid=e.pid, app_name=os.path.basename(e.exe)))
        front.read()                            # a key only goes to a window as it was seen last
        self.host.terppilot.act(dict(do="key", keys=keys), front)

    @staticmethod
    def games(e):
        """The games that this editor started."""
        out = []
        try:
            for p in psutil.Process(e.pid).children(recursive=True):
                try:
                    if os.path.basename(p.exe()).casefold().startswith("godot") and any("--remote-debug" in a for a in p.cmdline()):
                        out.append(p.pid)
                except psutil.Error:
                    continue
        except psutil.Error:
            pass
        return out

    def do_run(self, e, s):
        edit = self.current_edit(e)
        if edit and (not edit["saved"] or edit["order"] != self.direct_order()):
            self.do_save(e, {})
        name = ""
        if s.get("scene"):
            scene = str(s["scene"])
            hits = find(scene if scene.endswith(".tscn") else scene + " scene", files(e.folder))
            if not hits or not hits[0][1].casefold().endswith((".tscn", ".scn")):
                raise pc.Unmatched(f"there is no scene called {scene}")
            if len(hits) > 1 and hits[1][0] == hits[0][0]:
                raise Trouble(f"several fit: {listed(x for _, x in hits[:3])}. Which one?")
            name = "res://" + hits[0][1]
        was = self.games(e)
        if e.ready():
            if not e.ask("look")["main"] and not s.get("current") and not name:
                raise Trouble("this project has no main scene yet. Say run this scene, or pick one in the project settings")
            e.ask("run", 12, scene=name, current=bool(s.get("current")), checked=bool(edit))
        else:
            if name:
                self.open_local(e, name, -1)
            if was:
                self.keyed(e, "f8")
                self.waited(lambda: not self.games(e), 4)
            self.keyed(e, "f6" if name or s.get("current") else "f5")
        if not self.waited(lambda: set(self.games(e)) - set(was), 10):
            raise Trouble("I told Godot to run it, but no game started. Look whether Godot asks something")
        what = Path(name).stem if name else "This scene" if s.get("current") else "The game"
        if e.ready() and self.waited(lambda: any(x["kind"] == "stopped" for x in e.ask("errors")["errors"]), .9):
            return f"{what} started, and stopped right away. " + self.do_error(e, {})
        return f"{what} is running{' again' if was or s.get('again') else ''}."

    def do_stop(self, e, s):
        if not self.games(e) and not (e.ready() and e.ask("look")["playing"]):
            loop = getattr(self.host, "addons", {}).get("playtest")
            if loop and loop.running(self.window):          # this editor has none, but he runs one from here or from his code editor
                return loop.stop_it({}, self.window)
            return "The game is not running."
        if e.ready():
            e.ask("stop")
        else:
            self.keyed(e, "f8")
        if not self.waited(lambda: not self.games(e), 5):
            raise Trouble("the game is still running")
        return "Stopped."

    def errors(self, e):
        """The one that counts first: what stopped the game, else the last one that is listed, else a mistake in the open script."""
        if e.engine == "godot" and not e.ready():
            import playtest
            # A native frame and the backtrace heading may separate the message from its first script frame.
            def latest():
                lines = playtest.godot_log(e.folder).splitlines()
                return playtest.godot_fault([line for line in lines if not line.lstrip().startswith("GDScript backtrace")])
            fault = self.waited(latest, 2) if self.games(e) else latest()
            if not fault:
                raise pc.Unmatched("no recent game error in the log; read the Godot debugger or the script editor")
            at = re.search(r"(res://[^:()]+\.gd):(\d+)", " ".join(fault))
            stack = [(at[1], int(at[2]), "")] if at and at[1][6:] in files(e.folder) else []
            last = dict(kind="listed", text=re.sub(r"^[A-Z ]+: ", "", fault[0]), stack=stack)
            return last, [last]
        every = logged(e) if e.engine != "godot" else self.ask(e, "errors")["errors"]
        for kind in ("stopped", "listed", "script"):
            if some := [x for x in every if x["kind"] == kind]:
                return some[-1], some
        return None, []

    @staticmethod
    def where(x):
        """His own file and line: not one of the engine's, nor of an add-on, if there is one of his."""
        own = [f for f in x["stack"] if f[0] and not f[0].startswith("res://addons/")]
        return (own or x["stack"] or [None])[0]

    def do_error(self, e, s):
        x, every = self.errors(e)
        if not x:
            return "I found no recent errors in the editor log." if e.engine != "godot" else "I see no errors: nothing stopped the game, and the Errors list is empty."
        at = self.where(x)
        script, line = (at[0], int(at[1])) if at else ("", 0)
        full = e.folder / script.removeprefix("res://") if script else None
        code = (read(full).splitlines()[line - 1:line] or [""])[0] if full and line else ""
        if s.get("go"):
            if not at:
                raise Trouble("the error does not say in which line it is")
            if e.engine != "godot":
                raise Trouble(f"it is in {Path(script).name}, line {line}")
            self.open_path(e, script, line)
            return f"{Path(script).name}, line {line}: {plainly(x['text'], code, e.folder, script)}."
        many = len({y["text"] for y in every})
        head = "The game stopped" if x["kind"] == "stopped" else "The last error is" if x["kind"] == "listed" else "The open script has a mistake"
        place = f" in {Path(script).name}, line {line}" + (f", in {at[2]}" if at[2] else "") if at else ""
        return f"{head}{place}: {plainly(x['text'], code, e.folder, script)}." + (f" There are {many - 1} other kinds of errors." if many > 2 else " There is one other error." if many == 2 else "")

    def facts(self, e):
        """What somebody needs who mends it: (facts, files)."""
        x, every = self.errors(e)
        look = e.ask("look") if e.ready() else {}
        v = look.get("version") or {}
        out = [f"A {'Godot ' + str(v.get('major')) + '.' + str(v.get('minor')) if v else e.engine.capitalize()} project{': ' + look['project'] if look.get('project') else ''}, in {e.folder}"]
        paths = []
        if x:
            out.append(f"Error, word for word: {x['text']}")
            for file, line, func in x["stack"][:8]:
                out.append(f"  at {file}:{line}" + (f" in {func}" if func else ""))
                paths.append(file)
            if at := self.where(x):
                lines = read(e.folder / at[0].removeprefix("res://")).splitlines()
                a = max(0, int(at[1]) - 4)
                out.append(f"{at[0]}, around that line:\n" + "\n".join(f"{a + i + 1}{'>' if a + i + 1 == at[1] else ' '} {t}" for i, t in enumerate(lines[a:a + 8])))
                for f in files(e.folder):
                    nodes = nodes_of(read(e.folder / f)) if f.endswith(".tscn") else []
                    if any(n["script"] == at[0] for n in nodes):
                        paths.append("res://" + f)
                        out.append(f"{f} uses it. Its nodes: " + ", ".join(f"{n['name']} ({n['kind'] or Path(n['scene']).name})" for n in nodes[:30]))
        if look.get("scene"):
            out.append(f"Scene open in the editor: {look['scene']}")
            paths.append(look["scene"])
        return out, [str(e.folder / p.removeprefix("res://")) for p in dict.fromkeys(paths) if p]

    def edit(self, e, window, repair=False):
        h = self.host
        order = h.goal
        script = "" if repair else scene_script(h.goal)
        requested = node_fix(h.goal) if repair else script or codepatch.script(h.goal)
        if repair and not requested:
            raise pc.Unmatched("I need the old path, the script and the intended child by name")
        if (h.terppilot.guest or h.by_phone or h.order != h.goal or not requested
                or e.engine != "godot" or not window or e.pid != window.at["pid"]):
            raise Trouble("Ask directly with the Godot script in front.")
        if not e.ready():
            raise pc.Unmatched("use the open Godot editor for that, without installing anything")

        def guard():
            h.terppilot.check()
            if h.goal != order or h.order != order:
                raise Trouble("The request changed. I need a fresh review of the script")
            front = h.desktop.current()
            if (not front or front.at["pid"] != e.pid or front.at["window_id"] != window.at["window_id"]
                    or privacy.names.shut(front.at["window_id"]) or not e.ready()):
                raise Trouble("I lost the open Godot editor.")

        h.private()
        scene, _ = scene_request(h.goal)
        if scene:
            def exact(name):
                file = self.project_file(e, name)
                relative = file.relative_to(e.folder)
                if file.name.casefold() != name.casefold() or relative.parts[0].casefold() == "addons":
                    raise pc.Unmatched("I need an exact project file outside add-ons")
                return "res://" + relative.as_posix()

            scene = exact(scene)
            path = exact(script or requested["file"] + ".gd")
            if script:
                guard()
                look = e.ask("look")
                if (look["scene"] != scene or look["playing"] or
                        not any(n.get("script") == path for n in look["nodes"])):
                    raise pc.Unmatched("Open the named scene with the game stopped first")
                if look["script"] != path or not e.ask("buffer"):
                    self.open_path(e, path)
        def editor(act, **data):
            if scene and act in ("buffer", "patch"):
                look = e.ask("look")
                if look["scene"] != scene or look["script"] != path or not any(n.get("script") == path for n in look["nodes"]):
                    raise pc.Unmatched("Open the named scene and its attached script first")
            reply = e.ask(act, still=lambda: self.halt, **data)
            if act == "patch":
                before = data["before"]
                text = before["text"].replace(data["old"], data["new"], 1)
                target = scene or e.ask("look")["scene"]
                digest = hashlib.sha256(text.encode()).hexdigest()
                pending = self.current_edit(e)
                checks = pending["checks"] if pending and pending["scene"] == target else {}
                self.pending = dict(editor=(e.pid, e.folder), scene=target, order=order, checks=checks, saved=False,
                                    script=dict(file=before["file"], document=before["document"], digest=digest))
            if scene and act == "buffer" and reply.get("file") != path:
                raise pc.Unmatched("The named script isn't open")
            return reply

        if script:
            previous = self.current_edit(e)
            literal = scene_constant(order)
            result = codepatch.edit_script(h, guard, editor, linked_scene=scene, literal=literal)
            if (literal and previous and previous["saved"] and previous["order"] != order
                    and previous.get("script") and previous["scene"] == scene and self.pending is not previous):
                result += " " + self.do_save(e, {})
            return result
        if not repair:
            return codepatch.edit_script(h, guard, editor)

        import playtest
        def correction(problem):
            guard()
            doc = editor("buffer")
            if (not doc or Path(doc["file"]).name.casefold() != requested["file"].casefold() + ".gd"
                    or playtest.SECRET.search(doc["file"]) or playtest.clean(doc["file"]) != doc["file"]):
                raise problem("Open the named script at the error with the game stopped")
            scene, log = editor("look"), editor("errors")
            if scene.get("truncated") or log["playing"] or not scene["nodes"] or scene["nodes"][0].get("script") != doc["file"]:
                raise problem("I need the scene with that script on its root and the game stopped")
            protected = (requested["keep"] or "").casefold()
            if protected in (requested["old"].casefold(), requested["new"].casefold(), scene["root"].casefold(), requested["file"].casefold()):
                raise problem("That correction involves the name you asked me to leave alone")
            new = [n["path"] for n in scene["nodes"] if n["path"].casefold() == requested["new"].casefold()]
            line = doc["line"]
            source = doc["text"].splitlines()[line - 1:line]
            ref = re.match(r"\s*\$(\w+)\.", source[0]) if source else None
            if (len(new) != 1 or not ref or ref[1].casefold() != requested["old"].casefold()
                    or doc["text"].count("$" + ref[1]) != 1 or any(n["path"] == ref[1] for n in scene["nodes"])):
                raise problem("I cannot match that node correction to one line in this scene")
            missing = f'Node not found: "{ref[1]}" (relative to "/root/{scene["root"]}")'
            if not any(missing in x["text"] and x["stack"] and x["stack"][0][:2] == [doc["file"], line] for x in log["errors"]):
                raise problem("The debugger does not show that missing node on this line")
            return doc, "$" + ref[1], "$" + new[0]

        doc, old, new = correction(pc.Unmatched)
        if h.approve(f"Change {doc['file']}, line {doc['line']}", f"Replace {old} with {new} in the open script") is not True:
            raise Declined("I left the script alone.")
        if correction(Trouble) != (doc, old, new):
            raise Trouble("The scene or script changed. I left it alone.")
        guard()
        editor("patch", before=doc, old=old, new=new)
        guard()
        after = editor("buffer")
        if not after or after["document"] != doc["document"] or after["file"] != doc["file"] or after["text"] != doc["text"].replace(old, new):
            raise Trouble("I could not verify the node path change in the script")
        return f"Changed {old} to {new} in the open script. Not saved or tested yet."

    def do_agent(self, e, s):
        part = getattr(self.host, "addons", {}).get("playtest")
        if not part:
            raise pc.Unmatched("the part that hands work to your coding agent is switched off")
        facts, paths = self.facts(e)
        who = s.get("who") or ""
        said = self.host.asked or self.host.goal or f"{who}: {s.get('then') or 'fix it'}"
        return part.fix(said, folder=str(e.folder), facts=facts, files=paths)

    # ---- keys ---------------------------------------------------------------------
    @staticmethod
    def action(name, actions):
        """The action he means: "jump", "moving left", "left"."""
        t = say.named(re.sub(r"ing\b", "", re.sub(r"^(?:the |my )", "", name)))
        have = {flat(a): a for a in actions}
        for w in (t, single(t), re.sub(r"\b(?:go|walk|run)\b", "move", t)):
            if w in have:
                return have[w]
        hits = [a for x, a in have.items() if t and (set(t.split()) <= set(x.split()) or set(x.split()) <= set(t.split()))]
        return hits[0] if len(hits) == 1 else ""

    def do_key(self, e, s):
        e = self.helped(e)
        look = self.look(e)
        actions = look["actions"]
        name = str(s.get("name") or "")
        if not (s.get("keys") or s.get("new") or s.get("off")):
            if not name:
                return "Your keys: " + "; ".join(f"{flat(a)} on {listed(held(x)) if x else 'nothing'}" for a, x in list(actions.items())[:14]) + "." if actions else "This project has no actions of its own yet. Say add a jump button on space."
            a = self.action(name, actions)
            if not a:
                raise Trouble(f"there is no action called {name}. There is {listed([flat(x) for x in actions][:8])}")
            return f"{flat(a).capitalize()} is on {listed(held(actions[a]))}." if actions[a] else f"{flat(a).capitalize()} is on no key yet."
        if s.get("existing"):
            hits = [k for k in actions if flat(k).replace(" ", "") == flat(name).replace(" ", "")]
            if len(hits) != 1:
                raise Trouble("Name one existing action, or ask to add a new action first")
            a = hits[0]
        else:
            a = self.action(name, actions) or snake(name)
        if not a:
            raise Trouble("I need a name for the action")
        events, off = ([k for k in s.get(x) or [] if isinstance(k, dict)] for x in ("keys", "off"))
        order = self.direct_order()
        if s.get("off") and not events:
            request = say.steps(order) if order else None
            if (not off or a not in actions or s.get("only") or not request or len(request) != 1
                    or request[0].get("off") != off or request[0].get("keys")
                    or self.action(request[0]["name"], actions) != a):
                raise Trouble("Name an existing action and the key to take off it")
        sided = modifier_side(order, a)
        if sided:
            if len(events) + len(off) != 1:
                raise Trouble("Name one left or right modifier key at a time")
            side, key = sided
            keys = events or off
            event = keys[0]
            if not look.get("key_location"):
                raise Trouble("This Godot helper cannot distinguish the left and right keys")
            label = flat(event.get("key", "")).removeprefix(side.lower() + " ")
            if say.KEYS.get(label) != key or any(event.get(k) for k in ("shift", "ctrl", "alt")):
                raise Trouble(f"The requested key is {side} {key}")
            keys[0] = dict(event, key=key, location=1 if side == "Left" else 2)
        elif any(k.get("location") for k in itertools.chain(events, off)):
            raise Trouble("Say which side of the keyboard to use")
        d = e.ask("action", name=a, events=events, off=off, only=bool(s.get("only")))
        if not d["saved"]:
            raise Trouble("Godot could not write the project settings")

        def back():
            if not e.ready():
                raise undo.Left("Godot was closed since, so I left it.")
            if held(e.ask("look")["actions"].get(a) or []) != held(d["now"]):
                raise undo.Left("The keys were changed since, so I left them.")
            e.ask("action", name=a, events=d["before"], back=True, had=d["had"])
        if "history" in d:
            self.keep(e, d, f"the keys of {flat(a)}")
        else:
            undo.note(self.host, "other", f"the keys of {flat(a)}", back)
        now = held(d["now"])
        if sided:
            expected = set() if s.get("only") else set(held(actions.get(a, [])))
            if events:
                expected.add(f"{side} {key}")
            else:
                expected.discard(f"{side} {key}")
            if key in now or set(now) != expected:
                raise Trouble(f"Godot did not confirm {side} {key} for {flat(a)}")
        if off and not events:
            if now == held(actions[a]):
                raise Trouble("Godot did not remove that binding")
            if not now:
                return f"{flat(a).capitalize()} is on no key now."
        taken = [flat(x) for x, y in actions.items() if x != a and set(held(y)) & set(now)]
        return (f"{flat(a).capitalize()} is on {listed(now)}" if now else f"Added the action {a}, without a key yet") + (" now" if d["had"] else "") + "." + ("" if d["had"] else f' It is new, so a script has to ask for it: Input.is_action_just_pressed("{a}").') + (f" {listed(taken).capitalize()} uses the same key." if taken else "")

    # ---- collision layers ------------------------------------------------------------
    def body(self, text, look):
        """The body or area he means: what is selected, or what that stands in or holds."""
        n = self.which(text, look)
        by = {x["path"]: x for x in look["nodes"]}
        path = n["path"]
        while "layer" not in by.get(path, {}):
            if path == ".":
                inside = [x for x in look["nodes"] if "layer" in x and (n["path"] == "." or x["path"].startswith(n["path"] + "/"))]
                if inside:
                    return inside[0]
                raise Trouble(f"{self.title(n, look)} takes no part in collisions: it is no body and no area")
            path = path.rpartition("/")[0] or "."
        return by[path]

    @staticmethod
    def bits(mask):
        return [i for i in range(1, 33) if int(mask) >> i - 1 & 1]

    def layer_names(self, mask, names):
        return [f"{names[str(i)]} (layer {i})" if str(i) in names else f"layer {i}" for i in self.bits(mask)]

    def meant_layers(self, text, look, names):
        """(the layers, the nodes) for "the enemies", "the floor", "layer 3"."""
        t = say.named(re.sub(r" (?:layer|too|also)$", "", text))
        if m := re.fullmatch(r"layer (\w+)", t):
            n = say.number(m[1])
            return (1 << int(n) - 1, []) if n and 0 < n < 33 else (0, [])
        tries = [t, single(t)] + (["ground", "floor", "world", "wall", "platform", "level", "terrain"] if single(t) in ("floor", "ground", "wall", "platform", "tile", "world") else [])
        for x in tries:
            nodes = [n for n in self.named(x, look) if "layer" in n]
            mask = 0
            for i, called in names.items():
                if single(flat(called)) == single(x):
                    mask |= 1 << int(i) - 1
            if nodes or mask:
                for n in nodes:
                    mask |= int(n["layer"])
                return mask, nodes
        return 0, []

    @staticmethod
    def shapeless(n, look):
        """Has this body no shape that counts?"""
        inside = [x for x in look["nodes"] if "shape" in x and (x["path"].rpartition("/")[0] or ".") == n["path"]]
        if not inside and n.get("scene") or n["kind"].startswith(("TileMap", "GridMap", "CSG")):
            return ""
        if any(x["kind"].startswith("CollisionPolygon") and (x["path"].rpartition("/")[0] or ".") == n["path"] for x in look["nodes"]):
            return ""
        if not inside:
            return "has no collision shape"
        shapes = [x for x in inside if x["shape"]]
        if not shapes:
            return "has a collision shape that is still empty"
        if all(x["off"] for x in shapes):
            return "has its collision shape disabled: " + shapes[0]["path"] if len(shapes) == 1 else "has all its collision shapes disabled"
        return ""

    def do_layers(self, e, s):
        e = self.helped(e)
        look = self.look(e)
        if s.get("hits"):
            return self.collide(e, s, look)
        if s.get("on"):
            return self.put_on(e, s, look)
        n = self.body(s.get("of"), look)
        dim = "3d" if n["kind"].endswith("3D") else "2d"
        names, title, area = look["layers"][dim], self.title(n, look), n["kind"].startswith("Area")
        others = [x for x in look["nodes"] if "layer" in x and x["path"] != n["path"] and x["kind"].endswith(dim.upper())]
        meets = [x for x in others if int(x["layer"]) & int(n["mask"]) and (area or not x["kind"].startswith("Area"))]          # a body never runs into an area
        verb = "notices" if area else "collides with"
        if s.get("why"):
            mask, nodes = self.meant_layers(str(s["why"]), look, names)
            called = say.named(str(s["why"]))
            if mask:
                other = nodes[0] if nodes else None
                if bad := self.shapeless(n, look):
                    return f"{title} {bad}, so nothing can stop it." + (" Say add a collision shape to it." if bad == "has no collision shape" else "")
                if other and (bad := self.shapeless(other, look)):
                    return f"{self.title(other, look)} {bad}, so there is nothing to bump into."
                if not mask & int(n["mask"]):
                    return (f"Because {title} does not look for {listed(self.layer_names(mask, names))}. Its mask has only {listed(self.layer_names(n['mask'], names)) if self.bits(n['mask']) else 'nothing'}. "
                            f'Say "make it hit the {called} too" and I switch that on.')
                if other and other["kind"].startswith("Area") or area:
                    return f"{self.title(other, look) if other and other['kind'].startswith('Area') else title} is an area. Areas notice what comes in, with body_entered, but they never stop anything."
                return f"The layers fit: {title} looks for {listed(self.layer_names(mask & int(n['mask']), names))}, and both have a shape. So it is not the layers. Look at the sizes of the shapes, and whether the script moves it with move_and_slide instead of changing its position."
        me = listed(self.layer_names(n["layer"], names)) if self.bits(n["layer"]) else "no layer"
        out = f"{title} is on {me}. Its mask is what it looks for: {listed(self.layer_names(n['mask'], names)) if self.bits(n['mask']) else 'nothing'}. "
        active, blocked = [], []
        for other in meets[:6]:
            if bad := self.shapeless(other, look):
                blocked.append(f"{self.title(other, look)} {bad}.")
            else:
                active.append(self.title(other, look))
        if active or not meets:
            out += f"So in this scene it {verb} {listed(active)}."
        if blocked:
            out += " The mask matches, but " + " ".join(blocked)
        back = [x for x in others if int(x["mask"]) & int(n["layer"]) and x not in meets]
        if back:
            out += f" {listed([self.title(x, look) for x in back][:4])} {'look' if len(back) > 1 else 'looks'} for it."
        if bad := self.shapeless(n, look):
            out += f" But it {bad}, so nothing happens yet."
        return out

    def collide(self, e, s, look):
        n = self.body(s.get("of"), look)
        names, title = look["layers"]["3d" if n["kind"].endswith("3D") else "2d"], self.title(n, look)
        mask, nodes = self.meant_layers(str(s["hits"]), look, names)
        if not mask:
            raise Trouble(f"I find no layer and no body called {say.named(str(s['hits']))}")
        now = int(n["mask"])
        to = now & ~mask if s.get("off") else now | mask
        which = listed(self.layer_names(mask, names))
        if to == now:
            return f"{title} {'does not look' if s.get('off') else 'looks'} for {which} already." + ("" if s.get("off") else " So its mask is fine. Ask me why it goes through.")
        d = e.ask("set", node=n["path"], property="collision_mask", to=to)
        self.keep(e, d, f"the collision mask of {title}")
        return f"{title} {'no longer collides' if s.get('off') else 'collides'} with {which}{'' if s.get('off') else ' now'}. Its mask: {listed(self.layer_names(to, names)) if to else 'nothing'}."

    def put_on(self, e, s, look):
        n = self.body(s.get("of"), look)
        names, title = look["layers"]["3d" if n["kind"].endswith("3D") else "2d"], self.title(n, look)
        mask, _ = self.meant_layers(str(s["on"]), look, names)
        if not mask:
            raise Trouble(f"there is no layer {say.named(str(s['on']))}. There is {listed(names.values())}" if names else "say the number of the layer, from 1 to 32")
        d = e.ask("set", node=n["path"], property="collision_layer", to=mask)
        self.keep(e, d, f"the collision layer of {title}")
        return f"{title} is on {listed(self.layer_names(mask, names))} now, and on no other."

    # ---- in and out ---------------------------------------------------------------------
    def source(self, s):
        """The folder, zip or file he wants in the game."""
        import system
        places = system.places()
        where = s.get("place") or ""
        if where == "exports":
            root = Path.home() / "TerpPilot Exports"
            file = str(s.get("name") or "").replace("\\", "/")
            path = root / file
            if (not re.fullmatch(r"(?:[\w -]+/)?[\w .-]+\.glb", file, re.I)
                    or not path.is_file() or path.resolve() != path):
                raise Trouble("I need the exact GLB name returned by Blender in TerpPilot Exports")
            return path
        roots = places.get(where) or [p for k in ("downloads", "desktop", "documents") for p in places.get(k, [])]
        name, kind = say.named(s.get("name") or ""), s.get("sort") or ""
        hits = []
        for root in roots:
            try:
                every = list(os.scandir(root))
            except OSError:
                continue
            for x in every:
                folder = x.is_dir()
                end = "" if folder else os.path.splitext(x.name)[1].casefold()
                if x.name.startswith(".") or not folder and end != ".zip" and end not in ASSETS or kind == "folder" and not folder and end != ".zip" or kind == "zip" and end != ".zip":
                    continue
                have = flat(x.name if folder else os.path.splitext(x.name)[0])
                got = 1 if not name else 3 if have == name else 2 if set(single(name).split()) <= {single(y) for y in have.split()} else 1.5 if difflib.SequenceMatcher(None, name, have).ratio() > .8 else 0
                if got and (name or folder or end == ".zip"):
                    hits.append((got, folder, x.stat().st_mtime, x.path))
        if not hits:
            sort = kind or "folder"
            raise Trouble(f"I find no {name if name.endswith(sort) else f'{name} {sort}'.strip()} in your {where or 'downloads, desktop or documents'}")
        return Path(max(hits)[3])

    def do_import(self, e, s):
        given = str(s.get("path") or s.get("name") or "")
        if (given.startswith("res://") or s.get("place") == "project" or
                not s.get("place") and "/" in given and not Path(given).is_absolute() and Path(given).suffix.casefold() in ASSETS):
            current = self.project_asset(files(e.folder), given)
            return f"{current} is already in the project. I did not copy it."
        path = Path(s["path"]) if s.get("path") and not s.get("name") and os.path.exists(s["path"]) else self.source(s)
        base = next((x for x in ("assets", "Assets", "art") if (e.folder / x).is_dir() and x.casefold() == "assets"), "")
        to = e.folder / base / snake(path.stem if path.is_file() else path.name)
        if os.path.lexists(to):
            raise Trouble(f"there is a {to.name} in the project already. I replace nothing")
        some = list(taken(path))
        if not some:
            raise Trouble(f"{path.name} has nothing in it that a game can use")
        if sum(size for _, size, _ in some) > 1_000_000_000 or len(some) > 8000:
            raise Trouble(f"{path.name} is too large to copy in one go: {len(some)} files")
        if not path.resolve().is_relative_to(e.folder.resolve()) and not self.host.approve(f"Copy {path.name} into the project", f"{len(some)} file{'s' * (len(some) != 1)} from {path}"):
            raise Declined("I copied nothing")
        half = Path(tempfile.mkdtemp(dir=to.parent, prefix=".terp-import-"))
        count = {}
        try:
            for name, _, get in some:
                if self.halt:
                    raise Trouble("you stopped me, and I took nothing in")
                out = half / name
                if not out.resolve().is_relative_to(half.resolve()):
                    continue
                out.parent.mkdir(parents=True, exist_ok=True)
                with get() as a, open(out, "xb") as b:
                    shutil.copyfileobj(a, b)
                sort = next((k for k in ("scene", "picture", "sound", "model", "font", "script") if out.suffix.casefold() in SORTS[k]), "other file")
                count[sort] = count.get(sort, 0) + 1
            pc.patient(lambda: half.rename(to))          # Windows refuses an occupied destination
        except (OSError, zipfile.BadZipFile) as x:
            raise Trouble(f"copying {path.name} did not work: {getattr(x, 'strerror', '') or 'the file is broken'}")
        finally:
            shutil.rmtree(half, ignore_errors=True)
        undo.made(self.host, to, f"{to.name} in the project")
        inside = to.relative_to(e.folder).as_posix()
        done = listed([f"{count[k]} {k}{'s' * (count[k] != 1)}" for k in ("scene", "picture", "sound", "model", "font", "script", "other file") if k in count])
        if e.ready():
            glb = "res://" + inside + "/" + path.name if path.is_file() and path.suffix.casefold() == ".glb" else ""
            scan = e.ask("scan", 30, wait_for=glb)
            over = scan.get("imported") if glb else scan.get("over")
            first = next((to / name for name, _, _ in some if (to / name).suffix.casefold() in SORTS["picture"]), None)
            if first:
                e.ask("open", path="res://" + first.relative_to(e.folder).as_posix(), show=True)
            return f"{done} from {path.name} are in {inside} now" + (", and Godot has them." if over else ". Godot is still importing them.")
        return f"{done} from {path.name} are in {inside} now. Godot imports them when you click into it."

    def do_export(self, e, s, *, comparing=False):
        import trybuild
        compare = s.get("diagnose") is True
        to = str(s.get("to") or ("linux" if compare and os.name != "nt" else "windows")).casefold()
        if to not in PRESETS:
            raise Trouble("I can export for Windows, Linux, macOS and the web. The rest needs its own tools and keys, in Godot's Export window")
        if self.building and self.building.is_alive():
            return Outcome("unsure", "I am still exporting the last one.")
        edit = self.current_edit(e)
        if edit:
            self.do_save(e, {})
            # A correction during the save replaces the pending edit. Pin
            # the build to the version that actually passed disk readback.
            edit = self.pending
        platform, end, template = PRESETS[to]
        name = re.search(r'(?m)^config/name="([^"]*)"', read(e.folder / "project.godot"))
        stem = re.sub(r"[^\w -]+", "", name[1] if name else "").strip() or e.folder.name
        about = engine_version(e.exe)
        there = Path(os.environ.get("APPDATA", "")) / "Godot/export_templates" / about
        if not (there / template).is_file() and not (there / template.replace("_nothreads", "")).is_file():
            shown = e.ready() and e.ask("templates").get("shown")
            raise Trouble(f"Godot needs its export templates {about} for that, a download of about 1.3 gigabytes." + (" I opened the window for it: choose Download and Install, then ask me again" if shown else " In Godot: Editor, Manage Export Templates, Download and Install. Then ask me again"))
        if compare or s.get("test") is True:
            if self.host.approve(f"{'Compare editor and exported startup in a temporary copy' if compare else 'Export and start the game once'}: {e.folder.name} for {to}", "This runs your game code as you, with a separate game profile. Only continue if you trust this project") is not True:
                raise Declined("I did not run it")
        if compare:
            with tempfile.TemporaryDirectory(prefix="game-compare-") as tmp:
                project = trybuild.copy_project(e, Path(tmp), SKIP)
                trybuild.editor(project, Path(tmp))
                return self.do_export(project, dict(to=to), comparing=True)
        presets = e.folder / "export_presets.cfg"
        if presets.is_symlink() or (e.folder / ".godot/export_credentials.cfg").exists():
            raise Trouble("Use a local unsigned project without export credentials")
        text = read(presets)
        if re.search(r"(?im)^\s*(?:codesign/enable|encrypt_pck|encrypt_directory|notarization/notarization)\s*=\s*(?:true|[1-9])", text):
            raise Trouble("I only export unsigned, unencrypted builds. Use Godot for this preset")
        mine = next((m for m in re.finditer(r'(?m)^\[preset\.(\d+)\]\s*(?:(?!^\[)[^\n]*\n)*', text) if re.search(rf'(?m)^platform="(?:{re.escape(platform)}|{re.escape(platform)}/X11)"', m[0])), None)
        if mine:
            called = re.search(r'(?m)^name="([^"]*)"', mine[0])[1]
        else:
            n = 1 + max([int(x) for x in re.findall(r"(?m)^\[preset\.(\d+)\]", text)], default=-1)
            called = platform
            more = "binary_format/embed_pck=true\n" if to in ("windows", "linux") else "variant/thread_support=false\n" if to == "web" else ""
            presets.write_text(text + ("\n" if text else "") + f'[preset.{n}]\n\nname="{called}"\nplatform="{platform}"\nrunnable=true\ndedicated_server=false\ncustom_features=""\nexport_filter="all_resources"\ninclude_filter=""\nexclude_filter="addons/terppilot/*"\nexport_path=""\n\n[preset.{n}.options]\n\n{more}', "utf-8", newline="\n")
        root = e.folder / "build"
        root.mkdir(exist_ok=True)
        if root.resolve() != e.folder.resolve() / "build":
            raise Trouble("I cannot export through a linked build folder")
        if not os.path.lexists(root / ".gdignore"):
            (root / ".gdignore").touch(exist_ok=False)
        fresh = root / to
        try:
            fresh.mkdir()
        except FileExistsError:
            fresh = Path(tempfile.mkdtemp(prefix=to + "-", dir=root))
        out = fresh / ("index.html" if to == "web" else stem + end)
        result, began = {}, time.time()

        def build():
            try:
                def stamp():
                    if not out.is_file():
                        return None
                    info = out.stat()
                    return (info.st_ino, info.st_mtime_ns, info.st_size) if info.st_size else None
                before = stamp()
                r = subprocess.run([e.exe, "--headless", "--path", str(e.folder), "--export-release", called, str(out)], cwd=out.parent, shell=False, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800, creationflags=NOWINDOW, stdin=subprocess.DEVNULL)
                error = re.search(r"(?im)^[ \t]*(?:SCRIPT )?ERROR:[ \t]*(.*)$", r.stdout + "\n" + r.stderr)
                after = stamp()
                if edit and (self.pending is not edit or not edit["saved"] or self.direct_order() != edit["order"]):
                    result["wrong"] = "the request changed during export. That build is out of date"
                elif not r.returncode and not error and after and after != before:
                    size = sum(x.stat().st_size for x in out.parent.iterdir() if x.is_file() and x.stat().st_mtime >= began - 2) / 1e6
                    result["say"] = "Editor startup passed. Temporary export: " if comparing else f"Wrote {out.relative_to(e.folder).as_posix()} ({size:.0f} MB). "
                    if comparing or s.get("test") is True:
                        try:
                            if self.host.terppilot.halted:
                                raise Trouble("Stopped before startup")
                            result["say"] += trybuild.start(out, to)
                        except (Trouble, OSError, subprocess.TimeoutExpired) as exc:
                            result["say"] += (str(exc) if isinstance(exc, Trouble) else "Could not complete the startup check.") + "."
                            result["uncertain"] = True
                    else:
                        result["say"] += "Startup not tested."
                else:
                    why = error[1][:240] if error else f"Godot ended with {r.returncode}" if r.returncode else "Godot wrote no new build"
                    result["wrong"] = "the export did not work: " + why
            except (OSError, subprocess.TimeoutExpired) as x:
                result["wrong"] = f"the export did not work: {'it took over half an hour' if isinstance(x, subprocess.TimeoutExpired) else x.strerror}"
            if result.get("late"):
                pc.news(self.host, result.get("say") or result["wrong"][:1].upper() + result["wrong"][1:] + ".")
        self.building = threading.Thread(target=build, daemon=True)
        self.building.start()
        self.building.join(None if comparing else 8)
        if self.building.is_alive():
            result["late"] = True
            undo.note(self.host, "other", "I started a separate export and kept the old build")
            return Outcome("unsure", "Exporting. I tell you when it is ready.")          # nothing can be done with it before that
        if "wrong" in result:
            raise Trouble(result["wrong"])
        if not comparing:
            undo.note(self.host, "other", f"I exported the game to {out.name}")
        if result.get("uncertain"):
            return Outcome("unsure", result["say"])
        return result["say"]

    def stop(self):
        self.halt = True


# ---- small things ----------------------------------------------------------------------------
def words_as_said(host, text):
    """The name or the text with his own capitals, when he typed them."""
    said = str(getattr(host, "asked", "") or getattr(host, "goal", "") or "")
    if isinstance(said, str) and (m := re.search(r"(?i)(?<!\w)" + r"[\W_]+".join(map(re.escape, text.split())) + r"(?!\w)", said)):
        return m[0].strip()
    return text


def base_of(script):
    m = re.search(r"(?m)^extends (\w+)", script)
    return m[1] if m else ""


@functools.lru_cache(4)
def engine_version(exe):
    """"4.8.stable": what the folder of the export templates is called."""
    try:
        out = subprocess.run([exe, "--version", "--headless"], capture_output=True, text=True, timeout=15, creationflags=NOWINDOW, stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.TimeoutExpired):
        out = ""
    m = re.search(r"\d+\.\d+(?:\.\d+)?\.(?:stable|beta\d*|rc\d*|dev\d*)(?:\.mono)?", out) or re.search(r"v(\d+\.\d+(?:\.\d+)?)-(\w+?)(_mono)?_win", os.path.basename(exe))
    if not m:
        raise Trouble("I could not find out which version of Godot this is")
    return m[0] if not m.lastindex else f"{m[1]}.{m[2]}" + (".mono" if m[3] else "")


def taken(path):
    """The files in a folder or zip that a game can use: (name inside, size, how to open it). Programs, and everything hidden, stay out."""
    if path.is_file() and path.suffix.casefold() != ".zip":
        yield path.name, path.stat().st_size, lambda: open(path, "rb")
        return
    good = lambda name: os.path.splitext(name)[1].casefold() in ASSETS and not any(x.startswith((".", "__MACOSX")) or x in ("..", "") for x in name.split("/"))
    if path.is_file():
        try:
            z = zipfile.ZipFile(path)
        except (OSError, zipfile.BadZipFile):
            raise Trouble(f"{path.name} is broken")
        names = [i for i in z.infolist() if not i.is_dir() and good(i.filename.replace("\\", "/")) and ":" not in i.filename]
        top = {i.filename.split("/")[0] for i in names}
        cut = len(next(iter(top))) + 1 if len(top) == 1 and all("/" in i.filename for i in names) else 0
        for i in names:
            yield i.filename[cut:], i.file_size, lambda i=i: z.open(i)
        return
    for at, dirs, some in os.walk(path):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__MACOSX"]
        for name in some:
            full = Path(at) / name
            inside = full.relative_to(path).as_posix()
            if good(inside):
                yield inside, full.stat().st_size, lambda full=full: open(full, "rb")


def enabled(raw):
    """Insert just one path in the effective editor_plugins/enabled setting. Godot strings may cross lines and contain quotes, brackets and semicolons."""
    end = "\r\n" if "\r\n" in raw else "\n"
    path = f'"{PLUGIN}"'
    # Leave offsets intact. A quoted string becomes one token, even in another setting.
    def mask(m):
        if m[0] == '"':
            raise Trouble("There is an unfinished string in project.godot")
        token = '"' if m[0].startswith('"') else ""
        return token.ljust(len(m[0]))
    code = re.sub(r'"(?:\\[\s\S]|[^"\\])*+"|"|;[^\r\n]*|\A\ufeff', mask, raw)
    section = setting = None
    inside = False
    for m in re.finditer(r'(?m)^[ \t]*(?:\[([^\]\r\n]+)\][ \t]*\r?$|enabled[ \t]*=)', code):
        if m[1] is not None:
            inside = m[1].strip() == "editor_plugins"
            if inside:
                section = code.find("\n", m.end())
        elif inside:
            setting = m.end()
    if setting is None:
        line = f'enabled=PackedStringArray({path}){end}'
        if section is None:
            return raw + end * 2 + "[editor_plugins]" + end * 2 + line
        if section < 0:
            return raw + end + line
        return raw[:section + 1] + line + raw[section + 1:]
    array = re.compile(r'\s*(?:Packed|Pool)StringArray\s*\(\s*(?P<items>"(?:\s*,\s*")*)?\s*(?P<close>\))(?=[ \t]*\r?(?:\n|\Z))').match(code, setting)
    if not array:
        raise Trouble("I cannot read the enabled add-ons in project.godot")
    at = array.start("close")
    if any(raw.startswith(path, array.start("items") + i) for i, char in enumerate(array["items"] or "") if char == '"'):
        return raw
    return raw[:at] + (", " if array["items"] else "") + path + raw[at:]


def put(folder):
    """The helper into this project, and switched on. Godot has to be closed: it writes the project settings itself."""
    path = Path(folder) / "project.godot"
    before = path.read_bytes()
    after = enabled(before.decode("utf-8")).encode("utf-8")
    if after != before:
        backup = path.with_name(f"project.godot.{hashlib.sha256(before).hexdigest()[:12]}.bak")
        if not backup.exists():
            with backup.open("xb") as f:
                f.write(before)
                f.flush()
                os.fsync(f.fileno())
        if pc.bytes_of(backup) != before:
            raise Trouble("I could not keep a copy of project.godot")
    to = Path(folder) / "addons/terppilot"
    pc.keep(to / "plugin.gd", HELPER.read_bytes())
    pc.keep(to / "plugin.cfg", CARD.encode())
    if after != before:
        def unchanged():
            if pc.bytes_of(path) != before:
                raise Trouble("project.godot changed while I was putting the helper in")
        pc.keep(path, after, before_replace=unchanged)
        if pc.bytes_of(path) != after:
            raise Trouble(f"I could not verify project.godot. The original is in {backup.name}")
