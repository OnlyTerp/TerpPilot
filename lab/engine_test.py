"""Game engines by voice, against a stand-in for the helper inside Godot: the same questions and answers in the same files, and a small scene behind them. No Godot, no window, no model.

    python lab/engine_test.py
"""
import io, json, os, random, re, sys, tempfile, threading, time, zipfile
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src")); sys.stdout.reconfigure(encoding="utf-8")
import engine, enginewords, native, pc, undo
bad = []


def check(what, ok, got=""):
    print("PASS" if ok else "FAIL", what, "" if ok else f"-> {got}"[:400]); ok or bad.append(what)


ROOT = Path(tempfile.mkdtemp(prefix="engine-")) / "coin-cave"
def w(name, text): p = ROOT / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, "utf-8", newline="\n")
w("project.godot", 'config_version=5\n\n[application]\n\nconfig/name="Coin Cave"\nrun/main_scene="res://scenes/main.tscn"\n\n[input]\n\njump={}\n')
w("scripts/player.gd", "extends CharacterBody2D\n@export var speed := 220.0\n"); w("scripts/coin.gd", "extends Area2D\n")
w("scripts/enemy.gd", "extends CharacterBody2D\n\nfunc look() -> void:\n\t$Sprite.flip_h = true\n")
w("scenes/enemy.tscn", '[gd_scene format=3]\n\n[ext_resource type="Script" path="res://scripts/enemy.gd" id="1"]\n\n[node name="Enemy" type="CharacterBody2D"]\nscript = ExtResource("1")\n\n[node name="Sprite2D" type="Sprite2D" parent="."]\n')
w("scenes/coin.tscn", '[gd_scene format=3 uid="uid://abc1"]\n\n[node name="Coin" type="Area2D"]\n')
w("scenes/main.tscn", '[gd_scene format=3]\n\n[ext_resource type="PackedScene" uid="uid://abc1" path="res://scenes/coin.tscn" id="3"]\n\n[node name="Main" type="Node2D"]\n\n[node name="Coin" parent="." instance=ExtResource("3")]\n\n[node name="Coin2" parent="." instance=ExtResource("3")]\n')
w("scenes/ui/pause_menu.tscn", '[gd_scene format=3]\n\n[node name="PauseMenu" type="Control"]\n'); w("scripts/pause_menu.gd", "extends Control\n"); w("sounds/jump.wav", "x")
P = lambda name, now, kind, **k: dict(dict(name=name, now=now, type=kind, hint=0, about="", own=False), **k)


class Godot:
    """The helper's side. It keeps values and names, and every change is one step that can be taken back."""
    PID = 4242
    key_location = True

    def __init__(self):
        self.box = ROOT / ".godot/terppilot"; self.box.mkdir(parents=True, exist_ok=True); self.over = False
        self.marker = self.box / f"{self.PID}.here"
        self.on_version({})
        body = lambda x, y, layer, mask: dict(position=P("position", [x, y], 5), scale=P("scale", [1.0, 1.0], 5), visible=P("visible", True, 1), modulate=P("modulate", [1, 1, 1, 1], 20), rotation=P("rotation", 0.0, 3), collision_mask=P("collision_mask", mask, 2), collision_layer=P("collision_layer", layer, 2))
        self.nodes = {".": dict(kind="Node2D", v={}), "Player": dict(kind="CharacterBody2D", script="res://scripts/player.gd", v=body(100, 280, 2, 1) | dict(speed=P("speed", 220.0, 3, own=True), jump_velocity=P("jump_velocity", -400.0, 3, own=True))),
                      "Player/Sprite2D": dict(kind="Sprite2D", v={}), "Player/CollisionShape2D": dict(kind="CollisionShape2D", v={}, shape="RectangleShape2D", off=False), "Enemy": dict(kind="CharacterBody2D", script="res://scripts/enemy.gd", v=body(420, 280, 4, 1) | dict(speed=P("speed", 60.0, 3, own=True))),
                      "Enemy/CollisionShape2D": dict(kind="CollisionShape2D", v={}, shape="RectangleShape2D", off=False), "Coin": dict(kind="Area2D", scene="res://scenes/coin.tscn", v=body(220, 280, 8, 2)), "Coin2": dict(kind="Area2D", scene="res://scenes/coin.tscn", v=body(260, 280, 8, 2)),
                      "Door": dict(kind="Area2D", v=body(560, 290, 1, 1)), "Door/Sprite2D": dict(kind="Sprite2D", v={}), "SpawnTimer": dict(kind="Timer", v=dict(wait_time=P("wait_time", 1.0, 3), autostart=P("autostart", False, 1), one_shot=P("one_shot", False, 1)))}
        self.chosen, self.steps, self.actions, self.errors, self.asked, self.open_ = ["Player"], [], {"jump": ["Space - Physical"], "move_left": ["A - Physical"]}, [], [], None
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        ask = self.box / f"{self.PID}.ask"
        while not self.over:
            time.sleep(.003)
            try: d = json.loads(ask.read_text("utf-8")); ask.unlink()
            except (OSError, ValueError): continue
            self.asked.append(d); out = getattr(self, "on_" + d["act"], lambda d: dict(wrong="this helper is too old for that"))(d); new = self.box / "tmp"; new.write_text(json.dumps(out)); os.replace(new, self.box / f"{d['id']}.say")

    def did(self, back, **more): self.steps.append(back); return dict(history=1, step=len(self.steps), **more)
    def on_version(self, d):
        version = dict(pid=self.PID, digest=engine.helper_digest())
        self.marker.write_text(json.dumps(version))
        return version
    def on_look(self, d):
        nodes = []
        for path, n in self.nodes.items():
            x = dict(path=path, kind=n["kind"], **{k: n[k] for k in ("script", "scene", "shape", "off", "where") if k in n})
            if "collision_layer" in n["v"]: x.update(layer=n["v"]["collision_layer"]["now"], mask=n["v"]["collision_mask"]["now"])
            nodes.append(x)
        return dict(scene="res://scenes/main.tscn", root="Main", nodes=nodes, chosen=self.chosen, playing="", script="res://scripts/player.gd", main="res://scenes/main.tscn", project="Coin Cave", actions=self.actions, key_location=self.key_location, layers={"2d": {"1": "world", "2": "player", "3": "enemies", "4": "pickups"}, "3d": {}}, version=dict(major=4, minor=8))
    def on_kinds(self, d): return dict(kinds="Node Node2D Node3D Timer Button Label Camera2D Camera3D Sprite2D Sprite3D Area2D CollisionShape2D CollisionShape3D CharacterBody2D AudioStreamPlayer PointLight2D ProgressBar".split(), own={})
    def on_properties(self, d): return dict(of={p: list(self.nodes[p]["v"].values()) for p in d["nodes"] if p in self.nodes})
    def on_set(self, d):
        p = self.nodes[d["node"]]["v"][d["property"]]; was, p["now"] = p["now"], d["to"]
        return self.did(lambda: p.update(now=was), was=was, now=d["to"])
    def on_change(self, d):
        values = [(self.nodes[c["node"]]["v"][c["property"]], c) for c in d["changes"]]
        if any(p["now"] != c["expect"] for p, c in values):
            return dict(wrong="changed during edit")
        for p, c in values:
            p["now"] = c["to"]
        return self.did(lambda: [p.update(now=c["expect"]) for p, c in values],
                        changes=[dict(was=c["expect"], now=p["now"]) for p, c in values])
    def on_undo(self, d):
        if len(self.steps) != d["step"]: return dict(left=True)
        self.steps.pop()(); return dict(left=False)
    def on_defaults(self, d):
        if d.get("scene"):
            return dict(kind="Area2D", properties=[P("position", [0, 0], 5)])
        return dict(properties=[P("text", "", 4)] if d["kind"] in ("Label", "Button") else [])
    def on_add_many(self, d):
        groups = [self.on_add(g) for g in d["groups"]]
        back = [self.steps.pop() for _ in groups]
        return self.did(lambda: [undo() for undo in back], groups=groups)
    def on_add(self, d):
        made = []
        for _ in range(d["count"]):
            path, i = ("" if d["under"] == "." else d["under"] + "/") + d["name"], 2
            while path in self.nodes: path = re.sub(r"\d*$", "", path) + str(i); i += 1
            self.nodes[path] = dict(kind=d["kind"] or "Area2D", v={}, **({"scene": d["scene"]} if d["scene"] else {})); made.append(path)
            for prop in self.on_defaults(d)["properties"]:
                self.nodes[path]["v"][prop["name"]] = prop
            for change in d.get("initial", []):
                self.nodes[path]["v"][change["property"]]["now"] = change["to"]
        return self.did(lambda: [self.nodes.pop(p) for p in made], made=made)
    def on_rename(self, d):
        n = self.nodes.pop(d["node"]); self.nodes[d["to"]] = n
        return self.did(lambda: self.nodes.update({d["node"]: self.nodes.pop(d["to"])}), was=d["node"], now=d["to"])
    def on_remove(self, d): gone = {p: self.nodes.pop(p) for p in d["nodes"]}; return self.did(lambda: self.nodes.update(gone), gone=list(gone))
    def on_errors(self, d): return dict(errors=self.errors, playing=False)
    def on_open(self, d):
        self.open_ = d
        if d["path"].endswith(".tscn") and not d.get("show"): return dict(scene=d["path"])
        return dict(script=d["path"], line=d.get("line", -1), file=d["path"])
    def on_action(self, d):
        had = d["name"] in self.actions; before = self.actions.get(d["name"], [])
        if d.get("back"): self.actions.pop(d["name"]) if not d.get("had") else self.actions.update({d["name"]: [x["key"] + " - Physical" for x in d["events"]]}); return dict(saved=True)
        def label(x): return ("", "Left ", "Right ")[x.get("location", 0)] + x["key"] + " - Physical"
        off = {label(x) for x in d.get("off", [])}
        self.actions[d["name"]] = ([] if d.get("only") else [x for x in before if x not in off]) + [label(x) for x in d["events"]]
        return dict(had=had, before=[dict(key=x.split()[0]) for x in before], now=self.actions[d["name"]], saved=True)
    def on_script(self, d):
        if d.get("text"): w(d["path"].removeprefix("res://"), d["text"])
        self.nodes[d["node"]]["script"] = d["path"]; return self.did(lambda: None, now=d["path"])
    def on_back(self, d): return dict(what=self.steps and (self.steps.pop()(), "Rename Node")[1] or "")
    def on_scan(self, d): return dict(over=True)
    def on_save(self, d):
        self.dirty.clear()
        return {}
    def on_save_scene(self, d):
        self.dirty.discard("main")
        return dict(scene="res://scenes/main.tscn")


god = Godot(); yes, cards, said = [True], [], []
engine.project = lambda pid: ("godot", str(ROOT), "godot.exe") if pid == Godot.PID else None
native.titles = lambda: [(1, Godot.PID, "main.tscn - Coin Cave - Godot Engine"), (2, 77, "Inbox - Mail")]
past = undo.Past(); host = Fake(terppilot=Fake(past=past, window=None), approve=lambda what, *a, **k: cards.append(what) or yes[0], say=said.append, addons={}, asked="", goal="", desktop=None)
E = engine.Engine(host); front = Fake(app="Godot_v4.8-stable_win64.exe", at=dict(pid=Godot.PID, window_id=1)); mail = Fake(app="outlook.exe", at=dict(pid=77, window_id=2))


def ask(text, window=front, chosen=None):
    """(the step, what he is told) as his words go through the app."""
    past.begin()
    god.chosen = chosen or god.chosen; host.asked = text; step = E.quick(text, window)
    if not step: return None, ""
    try: return step, E.serve(step, window)
    except (pc.Trouble, undo.Left) as e: return step, "TROUBLE " + str(e)


def back(): return undo.take(Fake(past=past, goal="", told=[], host=host, serve=None, check=lambda: None, emit=lambda *a, **k: None, halted=False), {})
def tried(f, **k):
    try: return f(**k)
    except pc.Trouble as e: return e
val = lambda node, name: god.nodes[node]["v"][name]["now"]
# ---- his words, and what is not about the game
for text in ("Rename this function to check_score", "In this script, add a check for an empty inventory",
             "Change the return value here to 12"):
    got = E.quick(text, front)
    check(f"one script edit: {text}", got and got.get("act") == "edit", got)
    check(f"no script elsewhere: {text}", E.quick(text, mail) is None)
for text in ["Open YouTube.", "Open my email.", "Play some music.", "Set a timer for ten minutes.", "Rename this file to notes.", "Close this window.", "Make this window bigger", "Turn off the lights", "Move it to the left monitor", "Send this to Sam.", "Delete this line.", "Select all.", "Add an order for Ada", "What's wrong with my printer?", "Show me my downloads.", "Turn the volume down.", "Tell Sam the game is ready.", "Set the alarm to seven.", "Set the timer to ten minutes.", "Rename the folder to holiday.", "Copy that.", "Turn that thing off.", "Stop it."]:
    host.asked = text; got = E.quick(text, front); check(f"left alone: {text}", got is None, got)
for text, act in {"Just run this scene.": "run", "Kill the game.": "stop", "Export it for Windows.": "export", "Take your helper out of this project": "leave", "Dupe this one.": "copy", "Put a collision shape on that, a circle.": "add"}.items():
    got = E.quick(text, front); check(f"what the page says: {text}", got and got.get("act") == act, got)
def there(x, kind="Sprite2D"): return dict(kind=kind, where=[x, 280], v=dict(position=P("position", [x, 280], 5), scale=P("scale", [1.0, 1.0], 5), material=P("material", None, 24)))
for text in ("Set the viewport size to 640 by 360", "Make the player sprite scale from the left edge", "Create a new scene called dungeon 04 from the template"):
    host.asked = text; got = E.quick(text, front); check(f"not a thing in the scene, so it is left to the brain: {text}", got is None, got)
w("materials/copper.tres", '[gd_resource type="CanvasItemMaterial" format=3]\n')
usual, god.nodes = god.nodes, god.nodes | {"Wall": there(40), "Gate": there(700), "Door": there(560, "Area2D"), "Sparks": dict(kind="GPUParticles2D", v=dict(amount=P("amount", 8, 2), speed_scale=P("speed_scale", 1.0, 3)))}; del god.nodes["Player/Sprite2D"], god.nodes["Door/Sprite2D"]         # a scene with what these sentences name
for text in ("Make the leftmost sprite a bit bigger and move it up 5 pixels.", "Double Player's speed and halve Enemy's speed.", "Make Gate the same size as the other sprite.", "Copy the material from Wall to Gate.", "Apply the Copper material to Door.", "Instantiate the Coin scene.",
             "Create a button called Retry and make it say Try Again.", "Make Sparks play twice as fast.", "Set the particle count of Sparks to 40.", "Instantiate the Coin scene as Bonus at 50, 80.", "Run just the open scene."):
    host.asked = text; got = E.quick(text, front); check(f"what the pages say, without a model: {text}", got, got)
god.nodes = usual
check("another program in front: only what names the game", ask("Rename this to boss.", mail)[0] is None and E.quick("Run the game.", mail)["act"] == "run")
n = len(god.asked); hasty = Fake(app=front.app, at=front.at, hasty=True); check("his ears get an answer without a question to Godot", E.quick("Hide this for now.", hasty) and len(god.asked) == n)
for text, want in {"minus two and a half": -2.5, "a hundred and twenty": 120, "one point five": 1.5, "three hundred": 300, "forty five": 45, "one thousand two hundred": 1200, "three fifty": 350, "two twenty five": 225, "the door": None, "two doors": None, "ten fifty": None, "point five": .5}.items():
    check(f"number: {text}", enginewords.number(text) == want, enginewords.number(text))
check("decimals and signs survive", [enginewords.steps(x)[0]["to"] for x in ("Set the zoom to 1.5", "Set x to -20", "Set the volume to minus 6.5")] == [1.5, -20, -6.5], [enginewords.steps(x) for x in ("Set the zoom to 1.5", "Set x to -20")])
for text, want in {"I need a sprite and a collision shape on this.": [dict(act="add", kind="sprite", to="this"), dict(act="add", kind="collision shape", to="this")], "Make four copies of this.": [dict(act="copy", of="this", count=4)], "This needs a circle collider.": [dict(act="add", kind="collider", to="this", shape="circle")], "Quit the game, I wanna fix something.": [dict(act="stop")], "Bump his speed up a little.": [dict(act="set", of="his speed", times=1.25)], "Give him five health.": [dict(act="set", of="health", on="him", to=5)],
                   "Make E the interact key.": [dict(act="key", name="interact", keys=[dict(key="E")])], "This guy's huge, make him half the size.": [dict(act="size", of="him", times=.5)], "Scoot this left like 50 pixels.": [dict(act="move", of="this", way="left", by=50)], "Show me where it broke.": [dict(act="error", go=True)],
                   "Drop another enemy in there.": [dict(act="add", kind="enemy", more=True)], "Run the player scene by itself.": [dict(act="run", scene="player")], "Let's see it run.": [dict(act="run")]}.items(): check(f"understood: {text}", enginewords.steps(text) == want, enginewords.steps(text))
for text in ("What's the weather?", "What's his name?", "What is the capital of France?", "Tell me a joke", "I need a break and a coffee", "Give me five minutes"): host.asked = text; got = E.quick(text, front); check(f"left alone: {text}", got is None, got)
for text in ("Check why the sprite is blurry at native resolution.", "What's the latest release of Godot?", "Show me how to add a camera.", "Copy this sentence to the document.", "Set texture scale of the background to two.", "Set the speed to blazing.", "Run it in the editor and tell me if the tests pass.", "Select the absent gate.", "What is the player's speed?"):
    host.asked = text
    check("no guess with a live helper: " + text, E.quick(text, front) is None and E.quick(text, hasty) is None)
from unittest.mock import patch

def local_picker():
    import gameplay
    editor = Fake(pid=42, exe="Godot.exe", folder=ROOT)
    main = (1, 42, "main.tscn - Coin Cave - Godot Engine")
    dialog = (2, 42, "Select Scene")
    result = (1, 42, "coin.tscn - Coin Cave - Godot Engine")
    w("extra/deeper/coin.tscn", "[gd_scene format=3]")
    try:
        with patch.object(engine.Engine, "choose") as choose, patch.object(E, "waited", return_value=False):
            why = tried(E.do_open, e=engine.Editor("godot", ROOT, editor.exe, editor.pid), s=dict(name="coin scene"))
            check("ask which scene even if one is nearer the project root",
                  not choose.called and "Which" in str(why) and "extra/deeper/coin.tscn" in str(why) and "scenes/coin.tscn" in str(why), why)
    finally:
        (ROOT / "extra/deeper/coin.tscn").unlink()
    w("scenes/level_10.tscn", "[gd_scene format=3]")
    try:
        with patch.object(engine.Engine, "choose") as choose, patch.object(E, "waited", return_value=False):
            why = tried(E.do_open, e=engine.Editor("godot", ROOT, editor.exe, editor.pid), s=dict(name="level_1 scene"))
            check("no near match for level_1", not choose.called and isinstance(why, pc.Unmatched), why)
    finally:
        (ROOT / "scenes/level_10.tscn").unlink()
    for case in ("focus returned", "already open", "his key", "different program", "another dialog", "background tab",
                 "extension read separately", "different row", "highlight clips suffix", "late selection",
                 "wrong selection", "input during paste", "input during read", "space appeared", "space on disk"):
        spaced = case in ("extension read separately", "different row", "space on disk", "space appeared", "highlight clips suffix", "late selection")
        if case == "space on disk":
            w("scenes/coin .tscn", "[gd_scene format=3]")
        rows, keys, fg, stamp = [main], [], [1], [10]
        if case == "already open":
            rows.append(dialog)
        watch = Fake(serial=1, ready=True)
        reads = []
        def act(step, window):
            keys.append((window.at["window_id"], step["keys"]))
            if step["keys"] == "ctrl+shift+o":
                rows.append(dialog)
                if case == "different program":
                    fg[0] = 9
            elif step["keys"] == "ctrl+v" and case == "input during paste":
                watch.serial += 1
            elif step["keys"] == "enter":
                rows[:] = [result]
                fg[0] = 9 if case == "background tab" else 1
        def at(info):
            def look():
                if case == "his key":
                    stamp[0] += 1
                if case == "another dialog":
                    rows[:] = [main, (2, 43, "Select Scene")]
                if (2, "ctrl+v") in keys:
                    reads.append(True)
                    if case == "space appeared":
                        w("scenes/coin .tscn", "[gd_scene format=3]")
                    if case == "input during read":
                        watch.serial += 1
                    if case in ("highlight clips suffix", "late selection"):
                        window.rows = {3: dict(label="coin.tsc")}
                    if case == "wrong selection" or case == "late selection" and len(reads) == 1:
                        window.ocr = "coin.tscn\nres://scenes/other_coin.tscn"
                    elif case == "late selection":
                        window.ocr = "res://scenes/coin .tscn"
            label = "other_coin.tscn" if case == "different row" else "coin.tscn"
            window = Fake(at=info, look=look, read=lambda: None, rows={3: dict(label=label)},
                          ocr="res://scenes/coin .tscn" if spaced else "res://scenes/coin.tscn")
            return window
        part = engine.Engine.__new__(engine.Engine)
        part.host = Fake(desktop=Fake(at=at), terppilot=Fake(act=act, activity=watch))
        pending = []
        def wait(test, seconds):
            if result := test():
                return result
            if pending:
                fg[0] = pending.pop()
            return test()
        part.window, part.waited = None, wait
        with patch.object(native, "titles", side_effect=lambda: list(rows)), patch.object(native, "title", side_effect=lambda h: next((n for x, p, n in rows if x == h), "")), \
                patch.object(native.u, "GetForegroundWindow", side_effect=lambda: fg[0]), patch.object(native.u, "SetForegroundWindow", side_effect=lambda h: pending.append(h) or True), \
                patch.object(native.u, "IsWindow", side_effect=lambda h: any(x == h for x, p, n in rows)), patch.object(gameplay, "last_input", side_effect=lambda: stamp[0]), \
                patch("borrow.Clip"), patch.object(engine, "read", return_value='open_scenes=["res://scenes/coin.tscn"]'):
            try:
                opened = part.open_local(editor, "res://scenes/coin.tscn", -1)
            except (pc.Trouble, pc.PutBack):
                opened = ""
            if case in ("focus returned", "extension read separately", "highlight clips suffix", "late selection"):
                check(case, opened and keys == [(1, "ctrl+shift+o"), (2, "ctrl+v"), (2, "enter")]
                      and (case != "late selection" or len(reads) >= 2), keys)
            elif case.startswith("input during"):
                check(case, not opened and keys[-1] == (2, "ctrl+v"), keys)
            elif spaced or case == "wrong selection":
                check(case, not opened and (2, "enter") not in keys, keys)
            else:
                check(case, not opened and (case == "background tab" or not any(h == 2 for h, _ in keys)), keys)
    (ROOT / "scenes/coin .tscn").unlink()
local_picker()

with patch.object(engine.Editor, "ask", side_effect=pc.Trouble("no answer")):
    check("a stale marker isn't a helper", E.quick("Add a camera to this.", front) is None and E.quick("Add a camera to this.", hasty) is None)
# An old file stamped within the export window is not a build. Nor is a new one with a script error.
with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, APPDATA=folder), patch.object(engine, "engine_version", return_value="4.5.stable"):
    project = Path(folder) / "Harbor"
    project.mkdir()
    (project / "project.godot").write_text('config/name="Harbor"\n')
    template = Path(folder) / "Godot/export_templates/4.5.stable/linux_release.x86_64"
    template.parent.mkdir(parents=True)
    template.touch()
    artifact = project / "build/linux/Harbor.x86_64"
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes(b"old")
    for content, log in ((None, ""), (b"broken", "SCRIPT ERROR: Parse Error: expected an expression"), (b"fresh", "Exporting res://error.gd")):
        def exporting(*args, **kwargs):
            if content:
                Path(args[0][-1]).write_bytes(content)
            return Fake(stdout=log, stderr="", returncode=0)
        past.begin()
        with patch.object(engine.subprocess, "run", exporting):
            result = tried(E.do_export, e=Fake(folder=project, exe="godot"), s=dict(to="linux"))
        check("another export keeps the old build even on failure", artifact.read_bytes() == b"old")
        if content == b"fresh":
            check("a new build can contain a file called error", isinstance(result, str) and "Harbor.x86_64" in result, result)
        else:
            check("a script failure is not a release" if content else "a recent but untouched export is not a release",
                  isinstance(result, pc.Trouble) and (not content or "expected an expression" in str(result)), result)
# ---- values
before = len(god.steps)
_, answer = ask("Double Player's speed and move it left by 5.")
check("mixed Inspector and movement share an undo", val("Player", "speed") == 440 and val("Player", "position") == [95, 280] and len(god.steps) == before + 1, answer)
if len(god.steps) > before:
    back()
check("one undo restores both", val("Player", "speed") == 220 and val("Player", "position") == [100, 280])
_, answer = ask("Make Enemy three times faster.", chosen=["Door"])
check("specified multiplier, not a vague speed bump", val("Enemy", "speed") == 180 and val("Player", "speed") == 220, answer)
if len(god.steps) > before:
    back()
_, answer = ask("Copy the speed from this to Enemy.", chosen=["Player"])
check("copy from the initial selection to a different node", val("Enemy", "speed") == 220 and val("Player", "speed") == 220, answer)
if len(god.steps) > before:
    back()
_, answer = ask("Make Player as fast as Enemy.", chosen=["Door"])
check("read from one node and write to another", val("Player", "speed") == 60 and val("Enemy", "speed") == 60, answer)
if len(god.steps) > before:
    back()
god.chosen = ["Player"]
_, answer = ask("Hide Coin and Coin 2.")
check("both targets named, not just the second", not val("Coin", "visible") and not val("Coin2", "visible") and val("Player", "visible"), answer)
if len(god.steps) > before:
    back()
check("both names restored together", val("Coin", "visible") and val("Coin2", "visible"))
_, answer = ask("Transfer Enemy's speed to Player.", chosen=["Coin"])
check("explicit source before target", val("Player", "speed") == 60 and val("Enemy", "speed") == 60 and len(god.steps) == before + 1, answer)
if len(god.steps) > before:
    back()
god.chosen = ["Player"]
_, answer = ask("Add a label called Score and make it say Try Again.")
check("label and its words together", "Player/Score" in god.nodes and god.nodes["Player/Score"]["v"].get("text", {}).get("now") == "Try Again" and len(god.steps) == before + 1, answer)
if len(god.steps) > before:
    back()
check("one undo removes the new label", "Player/Score" not in god.nodes)
_, answer = ask("Hide both of these.", chosen=["Player", "SpawnTimer"])
check("no partial edit when one selected node lacks the field", val("Player", "visible") and len(god.steps) == before, answer)
if len(god.steps) > before:
    back()
god.chosen = ["Player"]
_, answer = ask("Instantiate the Coin scene as Bonus at 50, 80.")
check("scene instance and placement together", "Bonus" in god.nodes and god.nodes["Bonus"].get("scene") == "res://scenes/coin.tscn" and val("Bonus", "position") == [50, 80] and len(god.steps) == before + 1, answer)
if len(god.steps) > before:
    back()
check("one undo removes the placed instance", "Bonus" not in god.nodes)
host.asked = "Please put the existing Coin scene under Main, name it Bonus, and move it to 80, 60."
for wrong in (dict(kind="Timer"), dict(kind="Enemy", scene=True)):
    past.begin()
    why = tried(E.serve, step=dict(do="engine", act="add", name="Bonus", **wrong), window=front)
    check("a named scene cannot be substituted by " + wrong["kind"],
          isinstance(why, pc.Unmatched) and "Coin" in str(why) and len(god.steps) == before, why)
    if len(god.steps) > before:
        back()
_, answer = ask("I need a sprite and a collision shape on this.", chosen=["Coin"])
check("two additions share one undo", {"Coin/Sprite2D", "Coin/CollisionShape2D"} <= god.nodes.keys() and len(god.steps) == before + 1, answer)
if len(god.steps) > before:
    back()
check("one undo removes both new nodes", {"Coin/Sprite2D", "Coin/CollisionShape2D"}.isdisjoint(god.nodes))
god.chosen = ["Player"]
check("a value of what is selected", ask("Set the speed to 300.")[1] == "Player: speed is 300, it was 220." and val("Player", "speed") == 300 and val("Enemy", "speed") == 60)
check("undo that", (back(), val("Player", "speed"))[1] == 220, val("Player", "speed"))
check("three fifty is a number", ask("Make his speed three fifty.", chosen=["Enemy"])[1] and val("Enemy", "speed") == 350 and (back(), val("Enemy", "speed"))[1] == 60, val("Enemy", "speed")); god.chosen = ["Player"]
check("he takes it back in the same breath", ask("Jump's too weak, make the jump velocity minus 450. No wait, minus 500.")[1] and val("Player", "jump_velocity") == -500, val("Player", "jump_velocity"))
check("two things in one sentence, one of them somewhere else", ask("Set the spawn timer to two and a half seconds and make it autostart.", chosen=["Door"])[1] and (val("SpawnTimer", "wait_time"), val("SpawnTimer", "autostart")) == (2.5, True), ask("Set the spawn timer to two and a half seconds and make it autostart.", chosen=["Door"]))
check("twice as big", ask("Make it twice as big.", chosen=["Door"])[1] and val("Door", "scale") == [2, 2])
check("up is a smaller y", ask("Move it up a bit.", chosen=["Coin"])[1] == "Moved Coin up by 16 pixels." and val("Coin", "position") == [220, 264], val("Coin", "position"))
check("hidden, and shown again", ask("Hide this for now.", chosen=["Player"])[1] == "Player is hidden now." and ask("Show it again.")[1] and val("Player", "visible") is True, (ask("Hide this for now."), ask("Show it again."), god.chosen))
check("a colour", ask("Make this guy green.", chosen=["Enemy"])[1] == "Enemy is green now." and val("Enemy", "modulate")[1] > val("Enemy", "modulate")[0])
was = val("Player", "speed"); check("faster is more of its speed", ask("Make him faster.", chosen=["Player"])[1] and val("Player", "speed") > was)
check("what a value is", ask("What's his jump velocity?")[1] == "Player: jump velocity is -500.", ask("What's his jump velocity?"))
was = val("Player", "jump_velocity"); ask("The jump is too weak, raise it by fifty.", chosen=["Player"]); check("what the remark was about", val("Player", "jump_velocity") == was - 50, val("Player", "jump_velocity"))
check("a place in numbers", ask("Move it to 300 200.", chosen=["Door"])[1] and val("Door", "position") == [300, 200]); check("both", ask("Hide both of these.", chosen=["Coin", "Coin2"])[1] and (val("Coin", "visible"), val("Coin2", "visible")) == (False, False))
check("what is selected", ask("What's selected right now?", chosen=["Door"])[1] == "Selected: Door, an Area2D.", ask("What's selected right now?"))
check("a wish for a script that does something is not an empty script", E.quick("Write a script for the door that opens when the player touches it.", front) is None)
check("the player's speed while something else is selected", ask("Set the player's speed to 250.", chosen=["Door"])[1] and val("Player", "speed") == 250)
step, told = ask("Set the speed to 10.", chosen=["Door"]); check("two could be meant: nothing is changed", val("Player", "speed") == 250 and val("Enemy", "speed") == 60, told)
god.chosen = ["Player"]; check("a sentence with two parts stays whole, and one about something else does not", E.whole("Set the spawn timer to two seconds and make it autostart.", front) and not E.whole("Set a timer for ten minutes and play some music.", front) and E.whole("The jump is too weak, raise it by fifty.", front))
# ---- the same, as a model writes it
do = lambda **s: (past.begin(), E.serve(dict(s, do="engine"), front))[1]
check("a model's names: wait_time, a node by its path, a list, a colour in numbers", do(act="set", of="wait_time", on="SpawnTimer", to=3) and val("SpawnTimer", "wait_time") == 3 and do(act="set", of="position", on="Door", to=[1, 2]) and val("Door", "position") == [1, 2]
      and do(act="set", of="modulate", on="Door", to=dict(color=[1, 0, 0])) and val("Door", "modulate") == [1, 0, 0, 1] and do(act="add", kind="Camera2D", to="Player", name="Cam") and "Player/Cam" in god.nodes)
was = val("Player", "jump_velocity"); do(act="set", of="jump_velocity", on="Player", plus=-50); check("a model's sum is taken as it stands", val("Player", "jump_velocity") == was - 50)
check("a value of the wrong kind changes nothing", [x for x in (dict(of="speed", on="Player", to="fast"), dict(of="visible", on="Player", to=3), dict(of="position", on="Player", to=[1, 2, 3])) if not isinstance(tried(do, act="set", **x), pc.Trouble)] == [])
# ---- nodes
check("a class by its everyday name, under what is selected", ask("Add a camera to this.", chosen=["Player"])[1].startswith("Added Camera2D under Player") and god.nodes["Player/Camera2D"]["kind"] == "Camera2D")
check("its name in the same sentence", ask("Give it a timer and call it attack timer.", chosen=["Enemy"])[1] and god.nodes["Enemy/AttackTimer"]["kind"] == "Timer")
ask("Put a collision shape on that, a rectangle.", chosen=["Door/Sprite2D"]); check("a collision shape goes to the body, not to its picture", "Door/CollisionShape2D" in god.nodes and god.asked[-1]["shape"] == "rectangle", list(god.nodes))
ask("Add three more coins.", chosen=["Player"]); check("more of his own scene: beside the last one, not inside the player", {"Coin3", "Coin4", "Coin5"} <= set(god.nodes) and god.asked[-1]["beside"] == "Coin2", god.asked[-1])
check("a new name, with his second thought", ask("Call this one slime... no, actually, call it big slime.", chosen=["Enemy"])[1].startswith("Enemy is BigSlime now") and "BigSlime" in god.nodes)
back(); check("and back", "Enemy" in god.nodes, list(god.nodes))
yes[0] = False; cards.clear(); step, told = (E.quick("Get rid of that one.", front) and None, ""); god.chosen = ["Coin2"]
try: E.serve(E.quick("Get rid of that one.", front), front); told = "done"
except pc.Declined: told = "declined"
check("removing asks, and a no is a no", told == "declined" and cards and "Coin2" in cards[0] and "Coin2" in god.nodes, (told, cards))
yes[0] = True; ask("Get rid of that one.", chosen=["Coin2"]); check("after a yes it is gone, once", "Coin2" not in god.nodes and "Coin" in god.nodes and len(cards) == 2, cards)
god.steps.append(lambda: None); r = back(); check("he did something himself since: undo leaves it", "Coin2" not in god.nodes, r)
god.chosen = []; step = E.quick("Rename this to boss.", front)
why = tried(do, act="rename", of="this", to="boss")
check("nothing selected: hand back without renaming, tell the planner why", step is None and isinstance(why, pc.Unmatched) and "nothing is selected" in str(why), (step, why))
n = len(god.steps); check("undo that, when the last step there was his own", ask("Undo that.")[1] == "Took back: Rename Node." and len(god.steps) == n - 1)
# ---- files
check("the scene, not its script", ask("Open the pause menu.")[1] == "Opened pause_menu.tscn.")
check("a script at a line", ask("Go to line 20 in the enemy script.")[1] and god.open_["path"] == "res://scripts/enemy.gd" and god.open_["line"] == 20, god.open_)
check("where a sound is", ask("Where's that jump sound?")[1].startswith("jump.wav is in sounds."))
check("what uses it", ask("Which scenes use the coin?")[1] == "coin.tscn is used by main.tscn (2 times).", ask("Which scenes use the coin?"))
check("a script from the project", ask("Stick the coin script on this.", chosen=["Door"])[1] == "coin.gd is on Door now." and god.nodes["Door"]["script"] == "res://scripts/coin.gd")
ask("Make a new script for this, call it door.", chosen=["Door"]); check("a new one, beside the others", (ROOT / "scripts/door.gd").read_text().startswith("extends Area2D"))
# ---- errors
god.errors = [dict(kind="listed", text="A warning about something", stack=[["res://scripts/player.gd", 3, ""]]), dict(kind="stopped", text="Invalid assignment of property or key 'flip_h' with value of type 'bool' on a base object of type 'null instance'.", stack=[["res://addons/x/y.gd", 1, "z"], ["res://scripts/enemy.gd", 4, "look"]])]
told = ask("Why did it crash?")[1]; check("the error in plain words, with the likely slip", "enemy.gd, line 4" in told and "$Sprite isn't there" in told and "Sprite2D" in told, told)
check("and to its line", ask("Take me to that line.")[1].startswith("enemy.gd, line 4") and (god.open_["path"], god.open_["line"]) == ("res://scripts/enemy.gd", 4))
sent = []; host.addons = dict(playtest=Fake(fix=lambda words, folder, facts, files: sent.append((words, folder, facts, files)) or "Sent."))
check("to his agent: the error, the lines and the right files", ask("Give this error to Claude and have it fix it.")[1] == "Sent." and any("flip_h" in f for f in sent[0][2]) and any(f.endswith("enemy.gd") for f in sent[0][3]) and any(f.endswith("enemy.tscn") for f in sent[0][3]) and sent[0][1] == str(ROOT), sent)
god.errors = []; check("no error is said as it is", ask("Read me the error.")[1].startswith("I see no errors"))
# ---- keys and layers
before = dict(god.actions)
host.order = "Add right control to jump."
for god.key_location in (False, True):
    past.begin()
    answer = tried(E.serve, step=dict(do="engine", act="key", name="jump", keys=[dict(key="Ctrl")]), window=front)
    if god.key_location:
        check("one side of the keyboard, not both", god.actions == {**before, "jump": ["Space - Physical", "Right Ctrl - Physical"]} and "Right Ctrl" in str(answer), answer)
    else:
        check("an older helper cannot bind the opposite side too", isinstance(answer, pc.Trouble) and god.actions == before, answer)
    if god.actions != before:
        back()
for order, action, key, label in (
    ("Map jump to the Control key found on my left.", "jump", "Ctrl", "Left Ctrl"),
    ("Put jump on Shift, the one on the right.", "jump", "Shift", "Right Shift"),
    ("Bind jump to the Alt key over on the left.", "jump", "Alt", "Left Alt"),
    ("Put jump on the right-hand Shift key right now.", "jump", "Shift", "Right Shift"),
    ("Put jump on Shift right now.", "jump", "Shift", "Shift"),
    ("Put jump on Shift right away.", "jump", "Shift", "Shift"),
    ("Put jump on Shift, all right?", "jump", "Shift", "Shift"),
    ("Alt for jump, that's right.", "jump", "Alt", "Alt"),
    ("Put jump on Shift, that's the right key for it.", "jump", "Shift", "Shift"),
    ("Bind jump to Control for going left.", "jump", "Ctrl", "Ctrl"),
    ("Bind jump to the left or right Shift key.", "jump", "Shift", None),
    ("Not the left Shift, put jump on the right one.", "jump", "Shift", None),
    ("Give move left the RShift key.", "move_left", "Shift", "Right Shift"),
    ("Bind move left to Alt.", "move_left", "Alt", "Alt"),
    ("Bind jump to both left and right Shift.", "jump", "Shift", None),
):
    past.begin()
    host.order = host.asked = order
    answer = tried(E.serve, step=dict(do="engine", act="key", name=action, keys=[dict(key=key)]), window=front)
    want = {**before, action: [*before[action], label + " - Physical"]} if label else before
    check("distinguish action and key sides: " + order, god.actions == want and isinstance(answer, pc.Trouble) == (label is None), answer)
    if god.actions != before:
        back()
for arrow in ("Left", "Right"):
    host.order = f"Put jump on Ctrl and {arrow} arrow."
    with patch.object(god, "on_action", wraps=god.on_action) as write:
        _, answer = ask(host.order)
    check("direction belongs to the arrow: " + host.order,
          write.call_count == 1 and write.call_args.args[0]["events"] == [dict(key=arrow, ctrl=True)]
          and god.actions["jump"] == [*before["jump"], arrow + " - Physical"], answer)
    if god.actions != before:
        back()
god.actions["jump"] = ["Left Shift - Physical", "Right Shift - Physical"]
host.order = "Take left shift off jump."
_, answer = ask(host.order)
check("take only one side off an action", god.actions["jump"] == ["Right Shift - Physical"] and "Right Shift" in answer, answer)
god.actions = dict(before)


# A helper can report a successful save while losing the key side.
def refused_binding(what, order, step, reply):
    past.begin()
    host.order = host.asked = order
    unexpected = dict(had=True, before=[], now=["A (Physical)"], saved=True)
    with patch.object(god, "on_action", return_value=reply or unexpected) as write:
        result = tried(E.serve, step=dict(do="engine", **step), window=front)
    check(what + ": " + order, isinstance(result, pc.Trouble) and write.call_count == int(reply is not None), result)


for side, opposite in (("left", "Right"), ("right", "Left")):
    for modifier in ("Ctrl", "Shift", "Alt"):
        step = dict(act="key", name="jump", keys=[dict(key=modifier)])
        order = f"Bind jump to the {side}-hand {modifier} key."
        for label in (modifier, f"{opposite} {modifier}"):
            refused_binding("reject readback " + label, order, step,
                            dict(had=True, before=[], now=["Space", label + " (Physical)"], saved=True))
        refused_binding("reject another action", f"Bind jump to {modifier} on the {side}.",
                        dict(step, name="move_left"), None)
        refused_binding("reject an extra side", order, step,
                        dict(had=True, before=[], now=["Space", f"Left {modifier}", f"Right {modifier}"], saved=True))
host.order = ""
_, answer = ask("Add K as a binding for the existing jump action in the input map.")
check("a binding is not a new action name", god.actions == {**before, "jump": ["Space - Physical", "K - Physical"]}, answer)
if god.actions != before:
    back()
_, answer = ask("Map the existing fly action to Q.")
check("no invented action for an unknown binding", god.actions == before, answer)
if god.actions != before:
    back()
told = ask("Add a dash button, put it on shift.")[1]; check("a new action, and what a script needs for it", god.actions.get("dash") == ["Shift - Physical"] and 'is_action_just_pressed("dash")' in told, told)
back(); check("the action goes back", "dash" not in god.actions, god.actions)
check("one more key, the old one stays", ask("Let me jump with W too.")[1] == "Jump is on Space and W now." and god.actions["jump"] == ["Space - Physical", "W - Physical"], god.actions)
check("which key", ask("What key is jump on?")[1] == "Jump is on Space and W.")
check("one key off, another on", ask("Take space off jump and use up arrow instead.")[1] == "Jump is on W and Up now.", god.actions)
check("on another layer", ask("Put this on layer three.", chosen=["Player"])[1] == "Player is on enemies (layer 3) now, and on no other." and val("Player", "collision_layer") == 4); god.nodes["Player"]["v"]["collision_layer"]["now"] = 2
told = ask("What does this collide with?", chosen=["Player"])[1]; check("layers of the object", "layer 2" in told and "world (layer 1)" in told and "collides with nothing" in told, told)
check("said the other way round", E.quick("He keeps falling through the floor, why?", front) == dict(do="engine", act="layers", of="he", why="the floor"))
told = ask("Why does he walk right through the enemies?")[1]; check("why it goes through", "does not look for enemies (layer 3)" in told, told)
ask("Make it hit the enemies too."); check("the mask gets that layer, and keeps the others", val("Player", "collision_mask") == 5, val("Player", "collision_mask"))
god.nodes["Enemy/CollisionShape2D"]["off"] = True
told = ask("What does this collide with?", chosen=["Player"])[1]
check("a matching mask is not a collision with a disabled shape", "Enemy" in told and "disabled" in told and "collides with Enemy" not in told, told)
god.nodes["Enemy/CollisionShape2D"]["off"] = False
god.nodes["Player/CollisionShape2D"]["off"] = True
told = ask("Why does he walk right through the enemies?")[1]
check("a disabled shape needs enabling, not a duplicate", "disabled" in told and "add a collision" not in told and "Player/CollisionShape2D" in told, told)
god.nodes["Player/CollisionShape2D"]["off"] = False
ask("Make it stop colliding with the enemies."); check("and loses it again", val("Player", "collision_mask") == 1, val("Player", "collision_mask"))
god.nodes["Enemy/CollisionShape2D"]["shape"] = ""; check("an empty shape is the reason", "still empty" in ask("Why does he walk right through the enemies?")[1])
# ---- a pickup's sound belongs to the named instance, not to a similar file
god.nodes["Coin/Chime"] = dict(kind="AudioStreamPlayer", v=dict(stream=P("stream", None, 24, about="AudioStream")))
def sound(name):
    return tried(E.serve, step=dict(do="engine", act="set", on="Coin/Chime", of="stream", to=name), window=front)
past.begin()
told = sound("jump.wav")
check("a sound by its file name on the pickup", val("Coin/Chime", "stream") == "res://sounds/jump.wav", told)
if val("Coin/Chime", "stream"):
    back()
w("more/jump.wav", "x")
told = sound("jump")
check("two sounds of the same name change neither", isinstance(told, pc.Trouble) and val("Coin/Chime", "stream") is None, told)
told = sound("res://more/jump.wav")
check("an explicit project path picks the intended sound", val("Coin/Chime", "stream") == "res://more/jump.wav", told)
told = sound("res://missing/jump.wav")
check("a missing sound path cannot fall back to a namesake", isinstance(told, pc.Trouble) and val("Coin/Chime", "stream") == "res://more/jump.wav", told)
# ---- a folder into the project
kit = ROOT.parent / "Downloads/pixel-kit"; (kit / "sfx").mkdir(parents=True); (kit / "gem.png").write_bytes(b"x"); (kit / "sfx/break.wav").write_bytes(b"y"); (kit / "setup.exe").write_bytes(b"MZ"); (kit / "license.txt").write_text("CC0")
import system; system.places = lambda: dict(downloads=[ROOT.parent / "Downloads"], desktop=[], documents=[])
told = ask("Import the pixel kit folder from my downloads.")[1]; have = sorted(p.name for p in (ROOT / "pixel_kit").rglob("*") if p.is_file())
check("copied, without the program in it", have == ["break.wav", "gem.png", "license.txt"] and (kit / "gem.png").exists() and "1 picture, 1 sound and 1 other file" in told, (told, have))
check("never over what is there", "already" in ask("Import the pixel kit folder from my downloads.")[1])
z = io.BytesIO()
with zipfile.ZipFile(z, "w") as f: f.writestr("top/a.png", "a"); f.writestr("../../evil.png", "e"); f.writestr("top/run.bat", "b"); f.writestr("C:/evil2.png", "e")
(ROOT.parent / "Downloads/dungeon tiles.zip").write_bytes(z.getvalue()); real, busy = os.rename, [1, 1, 1]
w("dungeon_tiles.tmp/precious.txt", "mine")
def scanned(a, b):
    if Path(b) == ROOT / "dungeon_tiles" and busy: busy.pop(); raise PermissionError(13, "Access is denied")
    return real(a, b)
with patch.object(os, "rename", scanned):
    told = ask("Import the dungeon tiles zip from my downloads.")[1]
check("a virus scanner still reads what was unpacked: it waits a moment for that", not busy and "are in dungeon_tiles now" in told, (busy, told))
check("import keeps an existing sibling working folder separate",
      (ROOT / "dungeon_tiles.tmp/precious.txt").is_file() and not (ROOT / "dungeon_tiles/precious.txt").exists())
check("a zip: nothing lands outside", [p.name for p in (ROOT / "dungeon_tiles").rglob("*") if p.is_file()] == ["a.png"] and not list(ROOT.parent.glob("evil*")) and not list(ROOT.parent.parent.glob("evil*")), [str(p) for p in (ROOT / "dungeon_tiles").rglob("*")])
told = tried(do, act="add", kind="Timer", name="Interval", to=".")
check("a dot puts a child at the scene root, not under the selection", "Interval" in god.nodes, told)
back()
host.by_phone = False
host.terppilot.check = lambda: None
host.order = host.goal = "Make a new scene named Moon based on coin.tscn."
source, copy = ROOT / "scenes/coin.tscn", ROOT / "scenes/Moon.tscn"
original = source.read_bytes()
yes[0] = False
told = tried(do, act="duplicate_scene")
check("declining a scene copy makes no file", isinstance(told, pc.Declined) and not copy.exists(), told)
yes[0] = True
told = tried(do, act="duplicate_scene", to="elsewhere.tscn")
check("copy uses his name and a fresh resource identity", copy.is_file() and copy.read_bytes() == original.replace(b' uid="uid://abc1"', b'') and source.read_bytes() == original and god.open_["path"] == "res://scenes/Moon.tscn", told)
w("scenes/Moon.tscn", "his later edits")
told = tried(do, act="duplicate_scene")
check("never replace an existing scene", isinstance(told, pc.Trouble) and copy.read_text() == "his later edits", told)
copy.unlink()
host.terppilot.guest = False
host.private = lambda: None
host.desktop = Fake(current=lambda: front)
host.order = host.goal = "In main.tscn change the speed from 220 to 300 using player.gd."
check("a scene and its named script are not a scene literal", not E.quick(host.goal, front))
with patch.object(engine.privacy.names, "shut", return_value=False):
    before = len(cards)
    host.order = host.goal = "In main.tscn add a function to greet me using pause_menu.gd."
    told = tried(do, act="edit")
    check("a script that exists but is not attached isn't offered for editing", isinstance(told, pc.Unmatched) and len(cards) == before, told)
    host.order = host.goal = "In main.tscn change the speed to 300 using player.gd."
    w("other/player.gd", "extends Node\n")
    told = tried(do, act="edit")
    check("a script name shared by two folders needs a choice", "other/player.gd" in str(told) and "scripts/player.gd" in str(told) and len(cards) == before, told)
    (ROOT / "other/player.gd").unlink()
host.order = host.goal = ""
god.dirty = {"main", "draft"}
host.asked = "Save this scene."
told = tried(E.serve, step=dict(do="engine", act="save", all_scenes=True), window=front)
check("saving a scene leaves a different tab unsaved even if the plan says all", god.dirty == {"draft"} and "main.tscn" in str(told), told)
host.asked = "Save all scenes."
told = tried(E.serve, step=dict(do="engine", act="save"), window=front)
check("save all scenes includes the other tab", not god.dirty and not isinstance(told, pc.Trouble), told)
host.asked = "Run enemy.tscn."
with patch.object(E, "games", side_effect=[[], [51]]), patch.object(god, "on_run", create=True, return_value=dict(playing=True)) as play:
    told = tried(E.serve, step=dict(do="engine", act="run", scene="enemy.tscn"), window=front)
    check("play the named scene, not the project", play.called and play.call_args.args[0]["scene"] == "res://scenes/enemy.tscn", told)
w("scenes/sewer.scn", "binary scene")
with patch.object(E, "games", side_effect=[[], [52]]), patch.object(god, "on_run", create=True, return_value=dict(playing=True)) as play:
    told = tried(do, act="run", scene="sewer")
    check("play a binary Godot scene by name", play.called and play.call_args.args[0]["scene"] == "res://scenes/sewer.scn", told)
# A plan may already be on the way when the user corrects it. Use the same
# live editor and an independent file for each save, without polling the mailbox.
def corrections():
    rng = random.Random(1849)
    prop = P("position", [0, 0, 0], 9)
    god.nodes["Tower"] = dict(kind="MeshInstance3D", v=dict(position=prop))
    disk = ROOT / "saved.json"
    failed = []
    def request(act, *args, **data):
        if act in ("save_scene", "save_checked"):
            disk.write_text(json.dumps(prop["now"]))
            while during:
                revise(during.pop())
            if corrupt:
                disk.write_text("[0, 0, 0]")
            return dict(scene="res://scenes/main.tscn", verified=json.loads(disk.read_text()) == prop["now"])
        return getattr(god, "on_" + act)(data)
    def revise(y):
        host.order = host.goal = host.goal + f" Use height {y} instead."
    def set_height(y):
        do(act="set", on="Tower", of="position", to=[2, y, -3])
    with patch.object(engine.Editor, "ask", side_effect=request):
        corrupt = False
        for _ in range(500):
            first = rng.randrange(1, 1000)
            host.order = host.goal = f"In main.tscn move the 3D Tower to position (2,{first},-3)."
            before, during, after = [], [], []
            for y in rng.sample(range(1001, 9000), rng.randint(1, 3)):
                rng.choice((before, during, after)).append(y)
            for y in before:
                revise(y)
            set_height(first)  # deliberately stale
            do(act="save")
            for y in after:
                revise(y)
                set_height(y)  # no second save in the plan
            expected = [2, int(host.goal.rsplit("height ", 1)[1].split()[0]), -3]
            if json.loads(disk.read_text()) != expected or prop["now"] != expected:
                failed.append((host.goal, disk.read_text(), prop["now"]))
        check("500 correction chains keep the last value live and on disk", not failed, (len(failed), failed[:1]))
        host.goal = host.order = "In main.tscn move Tower to position (2,4,-3). Use height 6 instead."
        set_height(4)
        corrupt = True
        check("a save acknowledgement is not a readback", isinstance(tried(do, act="save"), pc.Trouble))
        corrupt = False
        host.goal = host.order = "In main.tscn set Player's speed to 130. Actually make it 150 instead."
        do(act="set", on="Player", of="speed", to=130)
        check("a corrected scalar beats the first plan", val("Player", "speed") == 150)
        host.goal = host.order = "In main.tscn move Tower to position (2,4,-3). Use height 6 instead."
        told = tried(do, act="set", on="Player", of="speed", to=4)
        check("a corrected position cannot be applied to a different target", isinstance(told, pc.Trouble) and val("Player", "speed") == 150)
    del god.nodes["Tower"]
    host.goal = host.order = ""
corrections()

source = "extends Node\nvar count := 5\nfunc reset():\n    count = 5\n"
block = dict(first=3, last=4, new="func reset():\n    count = 0", say="Changed the reset value.")
def proposal(**changes):
    return engine.codepatch.proposal(source, json.dumps(block | changes), numbered=True)
edit = proposal()
check("a numbered script edit keeps the other 5 intact", isinstance(edit, tuple) and source.replace(edit[0], edit[1], 1) == source.replace("count = 5", "count = 0"), edit)
check("a line range cannot reach outside the reviewed buffer", not proposal(first=0) and not proposal(last=6) and not proposal(first=True))
check("no numbered edit outside the linked script flow", not engine.codepatch.proposal(source, json.dumps(block)))
check("a scene setting is not a saved file literal", not E.quick("In main.tscn change the Player speed to 300.", front))
check("an axis cannot apply to a different dimension", not engine.scene_value("In main.tscn move Player to (4,5). Use z 2 instead."))
check("never turn a negative into a numeric correction", not engine.scene_value("In main.tscn move Player to (4,5). Don't use x 2 instead."))
host.goal = host.order = "In main.tscn tint the Door blue."
do(act="set", of="modulate", on="Door", to=dict(color=[1, 0, 0, .35]))
do(act="set", of="modulate", on="Door", to=dict(color=[0, 0, 1]))
check("a tint preserves alpha in the save comparison", E.pending["checks"]["Door", "modulate"]["to"] == [0, 0, 1, .35])
nested = "func start():\n\tgo_home()\nfunc stop():\n\tif ready:\n\t\tgo_home()\n"
edit = engine.codepatch.proposal(nested, json.dumps(dict(first=2, last=2, new="\tresume()", say="Changed startup.")), numbered=True)
check("a whole line is not its deeper-indented suffix", isinstance(edit, tuple) and nested.replace(edit[0], edit[1], 1) == nested.replace("go_home()", "resume()", 1), edit)
edit = engine.codepatch.proposal("reset()\nnext()\nreset()", json.dumps(dict(first=3, last=3, new="resume()", say="Changed startup.")), numbered=True)
check("identical lines even at the start still need a choice", isinstance(edit, str) and "Which" in edit, edit)

def script_corrections():
    host.goal = host.order = "In main.tscn set the LIMIT constant to 15 using player.gd. Use 18 instead."
    doc = dict(file="res://scripts/player.gd", text="extends Node\nconst LIMIT := 12 # units\n", document="56", line=2, selection="")
    disk = ROOT / "reviewed.gd"
    reviews = []
    def editor(act, *args, **data):
        if act == "buffer":
            return doc.copy()
        if act == "patch":
            doc["text"] = doc["text"].replace(data["old"], data["new"], 1)
            return {}
        if act == "save_checked":
            disk.write_text(doc["text"])
            if len(reviews) == 1:
                host.goal = host.order = host.order + " Actually make it 21 instead."
            return dict(scene="res://scenes/main.tscn", verified=True)
        return getattr(god, "on_" + act)(data)
    with patch.object(engine.Editor, "ask", side_effect=editor), patch.object(engine.privacy.names, "shut", return_value=False), \
            patch.object(host, "approve", side_effect=lambda title, detail: reviews.append(detail) or True):
        told = tried(do, act="edit")
        if not isinstance(told, pc.Trouble):
            told = tried(do, act="save")
        check("a script correction during save needs its own review and replaces the saved value", len(reviews) == 2 and disk.exists() and disk.read_text() == doc["text"] == "extends Node\nconst LIMIT := 21 # units\n", told)
        host.goal = host.order = host.order + " Use 24 instead."
        told = tried(do, act="edit")
        check("a reviewed script correction after save persists without another save step", len(reviews) == 3 and disk.exists() and disk.read_text() == doc["text"] == "extends Node\nconst LIMIT := 24 # units\n", told)
    host.goal = host.order = ""
script_corrections()

w("props/Bell.glb", "mesh")
w("alternate/Bell.glb", "different")
past.begin()
def place_model(name):
    return tried(E.serve, step=dict(do="engine", act="add", kind=name, scene=True, to="Main/Coin", name="ChimeBell"), window=front)
told = place_model("Bell.glb")
check("two models with the same basename must not guess a scene", isinstance(told, pc.Trouble), told)
told = place_model("props/Bell.glb")
check("an exact model path instantiates that scene", god.nodes.get("Coin/ChimeBell", {}).get("scene") == "res://props/Bell.glb", told)
if not isinstance(told, pc.Trouble):
    back()
# ---- the helper itself
with tempfile.TemporaryDirectory() as d:
    project = Path(d) / "project.godot"
    prefix = '\ufeff[application]\r\nconfig/description="Title\n[editor_plugins]\nenabled=PackedStringArray()"\n; ' + engine.PLUGIN
    enabled = '\r\n[editor_plugins] ; active\r\n  enabled = PackedStringArray(\r\n "res://addons/a (1) [x]; \\"b\\"/plugin.cfg"'
    tail = ') ; keep this\r\n[other]\nenabled=PackedStringArray()\n  '
    before = (prefix + enabled + tail).encode()
    project.write_bytes(before)
    engine.put(project.parent); engine.put(project.parent)
    check("parentheses, quotes and multiline settings survive installing twice", project.read_bytes() == (prefix + enabled + f', "{engine.PLUGIN}"' + tail).encode())
    check("the copy is the exact project before installing", [f.read_bytes() for f in project.parent.glob("project.godot.*.bak")] == [before])
    project.write_bytes(before := (prefix + enabled).encode())
    try: engine.put(project.parent)
    except pc.Trouble: check("unfinished plugin list left intact", project.read_bytes() == before)
    else: check("should have refused an unfinished plugin list", False)
raw = (ROOT / "project.godot").read_text(); engine.put(ROOT); engine.put(ROOT); now = (ROOT / "project.godot").read_text()
check("switched on once, and the rest of the settings stays", now.count(engine.PLUGIN) == 1 and now.startswith(raw.rstrip()), now)
(ROOT / "project.godot").write_bytes(b'[a]\r\n\r\n[editor_plugins]\r\n\r\nenabled=PackedStringArray("res://addons/his/plugin.cfg")\r\n'); engine.put(ROOT); now = (ROOT / "project.godot").read_bytes().decode()
check("beside his own add-ons, with his line ends", f'PackedStringArray("res://addons/his/plugin.cfg", "{engine.PLUGIN}")\r\n' in now, now)
(god.box / f"{Godot.PID}.here").unlink(); yes[0] = False; cards.clear(); E.now = None; before = (ROOT / "project.godot").read_bytes(); (ROOT / "project.godot").write_bytes(before.replace(engine.PLUGIN.encode(), b"x")); before = (ROOT / "project.godot").read_bytes()
host.data = ROOT.parent / "pilot"
for text in ("Select all.", "What is on my calendar?", "Set a timer for half an hour.", "Copy the link.", "Add a camera to this.", "Set the player's speed to 310.", "Run it in the editor and tell me if the tests pass.", "Change visible to false in title.tscn.", "Add a guard to this function."):
    check("without a helper leave it to the planner: " + text, E.quick(text, front) is None and E.quick(text, hasty) is None)
def planned(text):
    host.asked = text
    check("the planner gets " + text, E.quick(text, front) is None)
    try: return do(**enginewords.steps(text)[0])
    except pc.Trouble as why: return str(why)
check("a read gives the contents, not just the folder", "var speed := 220" in planned("Read me the player script."))
check("a script extension isn't the end of a sentence", E.quick("Open player.gd.", front) == dict(do="engine", act="open", name="player script"))
check("a scene by its filename", E.quick("Open coin.tscn.", front) == dict(do="engine", act="open", name="coin scene"))
script = ROOT / "scripts/player.gd"; old = b"extends Node\r\n@export var speed := 220.0 # walk\r\n"; script.write_bytes(old)
check("read the saved value", "220" in planned("What is the speed in player.gd?"))
told = planned("Set speed in the player script to 310.")
check("change only the literal in his file", script.read_bytes() == old.replace(b"220", b"310"), told)
if script.read_bytes() != old: back()
check("undo the saved value", script.read_bytes() == old)
w("scenes/title.tscn", '[gd_scene format=3]\n[node name="Title" type="Control"]\nvisible = true\n')
told = planned("Change visible to false in title.tscn.")
check("a saved scene value", engine.read(ROOT / "scenes/title.tscn").endswith("visible = false\n"), told)
w("scenes/start.tscn", '[gd_scene format=3]\n[node name="Start" type="Label"]\ntext = "Ready"\n')
planned('Set text in start.tscn to "Go Now".')
check("quoted labels keep case", engine.read(ROOT / "scenes/start.tscn").endswith('text = "Go Now"\n'))
w("more/player.gd", "var speed = 30\n")
told = planned("Change speed in player.gd to 32.")
check("one question includes both project paths", "more/player.gd" in told and "scripts/player.gd" in told and told.count("?") == 1, told)
check("two scripts, neither one guessed", script.read_bytes() == old and engine.read(ROOT / "more/player.gd") == "var speed = 30\n")
(ROOT / "more/player.gd").unlink()
host.asked = "What is the speed in player.gd?"
tried(E.serve, step=dict(do="engine", act="set", file="player script", of="speed", to=17), window=front)
check("a planner cannot turn a question into a write", script.read_bytes() == old)
why = tried(do, act="set", of="speed", to=17)
check("a missing file name never triggers an Inspector install", isinstance(why, pc.Unmatched) and not cards)
tried(E.serve, step=dict(do="engine", act="error"), window=front)
check("none of those need a helper, even without a log", not cards, cards)
cards.clear()
step = dict(do="engine", act="add", kind="camera", to="this")
told = tried(E.serve, step=step, window=front)
check("no returns control to the planner", isinstance(told, pc.ByHand), told)
check("without the helper it asks first, and a no changes nothing", len(cards) == 1 and "helper" in cards[0] and (ROOT / "project.godot").read_bytes() == before, (step, told, cards))
why = tried(engine.Engine(host).serve, step=step, window=front)
check("after a no, even across starts use the ordinary editor instead", len(cards) == 1 and isinstance(why, pc.Unmatched), (cards, why))
check("after a no the project file search still works", "scripts" in planned("Where is the player script?"))
w("scripts/player.gd", "var speed = 1 + 2\n")
planned("Set speed in player.gd to 30.")
check("expressions are not literals", engine.read(script) == "var speed = 1 + 2\n")
w("scripts/player.gd", "var speed = 20\n")
planned("Set speed in player.gd to 30.")
w("scripts/player.gd", "var speed = 42\n")
try: back()
except undo.Left: pass
check("undo never overwrites a subsequent edit", engine.read(script) == "var speed = 42\n")
check("one question names the changed script", len(cards) == 2 and "player.gd" in cards.pop(), cards)
# Another project: a yes here must carry the same request through the restart.
other = ROOT.parent / "other"; other.mkdir(); (other / "project.godot").write_text(raw)
prior = engine.Editor("godot", other, "godot.exe", 10)
started = engine.Editor("godot", other, "godot.exe", Godot.PID)
started.box = god.box
def restart(argv, **opts):
    if engine.PLUGIN not in engine.read(other / "project.godot"): raise AssertionError("restart without the helper")
    god.on_version({})
yes[0] = True
with patch.object(engine, "editors", return_value=[started]), patch.object(E, "near", return_value=prior), patch.object(engine.psutil, "pid_exists", return_value=False), patch.object(engine.subprocess, "Popen", restart):
    E.serve(dict(do="engine", act="add", kind="camera", name="new view", to="root"), front)
check("an offer is per project, and yes continues the original request", len(cards) == 2 and "NewView" in god.nodes and "small helper" in cards[-1], cards)
funcs = re.findall(r"(?m)^(?:static )?func (\w+)", engine.HELPER.read_text("utf-8")); check("Godot refuses a script with the same function twice", len(funcs) == len(set(funcs)) > 20, sorted(f for f in set(funcs) if funcs.count(f) > 1))
check("the helper runs nothing that comes in", not re.search(r"\b(?:Expression|str_to_var|source_code|set_source_code|OS\.execute|create_process|shell_open|TCPServer|HTTPRequest)\b", engine.HELPER.read_text("utf-8")))
# A live editor from an earlier release still has the old mailbox and a previous install answer.
plugin = other / "addons/terppilot/plugin.gd"
old_helper = b"@tool\nextends EditorPlugin\n## TerpPilot's helper\n"
plugin.write_bytes(old_helper)
god.marker.write_text(json.dumps(dict(pid=Godot.PID, version=1)))
cards.clear()
def renew_camera():
    return tried(E.serve, step=dict(do="engine", act="add", kind="camera", name="My camera", to="root"), window=front)
with patch.object(engine, "editors", return_value=[started]), patch.object(E, "near", return_value=started):
    def changed(*args):
        plugin.write_bytes(old_helper + b"# my change\n")
        return True
    with patch.object(host, "approve", changed):
        why = renew_camera()
    check("a changed helper is neither replaced nor used", isinstance(why, pc.Trouble) and plugin.read_bytes().endswith(b"# my change\n") and "MyCamera" not in god.nodes, why)
    plugin.write_bytes(old_helper)
    why = renew_camera()
    check("a single update question and the original edit in the open scene", len(cards) == 1 and "Update" in cards[0] and "MyCamera" in god.nodes and "NewView" in god.nodes and plugin.read_bytes() == engine.HELPER.read_bytes(), (cards, why))
    god.marker.write_text("unknown")
    plugin.write_bytes(old_helper)
    yes[0] = False
    why = renew_camera()
    again = renew_camera()
    check("declining a helper update leaves it alone across requests", isinstance(why, pc.Declined) and isinstance(again, pc.Unmatched) and len(cards) == 2 and plugin.read_bytes() == old_helper and "MyCamera2" not in god.nodes, (cards, why, again))
# ---- Unity and Unreal, from the logs their makers document
log = ROOT.parent / "local/Unity/Editor"; log.mkdir(parents=True); os.environ["LOCALAPPDATA"] = str(ROOT.parent / "local")
(log / "Editor.log").write_text("Refreshing\nNullReferenceException: Object reference not set to an instance of an object\n  at Enemy.Update () [0x00000] in <0>:0 \n  at Enemy.Update () (at Assets/Scripts/Enemy.cs:31)\n\nAssets/Scripts/Door.cs(12,9): error CS0103: The name 'opn' does not exist in the current context\n\n", "utf-8")
u = engine.Editor("unity", ROOT, "Unity.exe", 5); got = engine.logged(u); check("Unity's log", [(x["stack"][0][0], x["stack"][0][1]) for x in got] == [("Assets/Scripts/Enemy.cs", 31), ("Assets/Scripts/Door.cs", 12)], got)
check("said with file and line", "Door.cs, line 12" in E.do_error(u, {}), E.do_error(u, {}))
w("Saved/Logs/Cave.log", "[2026.12.30-09.00.00:000][  0]LogInit: Display: ok\n[2026.12.30-09.00.01:000][  1]LogScript: Error: Accessed None trying to read property Target\n")
check("Unreal's log", engine.logged(engine.Editor("unreal", ROOT, "x", 5))[-1]["text"].startswith("Accessed None"))
god.over = True; print("FAILED: " + ", ".join(bad) if bad else "all good"); sys.exit(bool(bad))
