"""A job over several programs: what one step hands to the next, and that nothing is changed that he did not name.

    python lab/gameparts_test.py

No Godot, no Blender, no model, no window: made.py, gameparts.py and the sentences of the Blender add-on. The real editors are tried in lab/engine_test.py (a stand-in for the helper) and by hand.
"""
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
sys.stdout.reconfigure(encoding="utf-8")
from PIL import Image, ImageDraw

import engine
import gameparts
import made
import pc
from addons.blender import spoken
from pc import Trouble


def sheet(path, cols, rows, cell=32, filled=None, gap=3, back=(0, 0, 0, 0)):
    im = Image.new("RGBA", (cols * cell, rows * cell), back)
    d = ImageDraw.Draw(im)
    for i in range(cols * rows if filled is None else filled):
        x, y = i % cols * cell, i // cols * cell
        d.rectangle((x + gap, y + gap, x + cell - 1 - gap, y + cell - 1 - gap), fill=(200, 10 * i % 255, 30, 255))
    im.save(path)
    return path


def node(path, kind="Node2D", **more):
    return dict(path=path, kind=kind, uid="1", **more)


class Ranges(unittest.TestCase):
    def test_a_later_range_counts_from_the_first_frame(self):
        for text, want in {"Play the new sheet and skip the blank first pose. Actually, use the old sheet instead, and only the first six frames, because the newer poses look wrong.": range(1, 7),
                           "Use frames 3 to 8. No, just the first four": range(1, 5), "Skip the first two. Actually only the last 3 frames please": range(6, 9),
                           "Make it loop with only the first five poses": range(1, 6), "Take the first two, actually the first three frames": range(1, 4)}.items():
            with self.subTest(text=text):
                self.assertEqual(gameparts.last_range(text, 8), list(want))

    def test_what_is_no_clear_range_is_left_to_the_planner(self):
        for text in ("Skip the first two frames", "Use all of it but the first six", "Only the first six, and skip the blank one", "Play the first four and then the last two", "Leave out the last three frames",
                     "The first ten frames", "Play the first two rows", "Not the first four frames", "Use the first two seconds of the clip", "Walk is the first four frames. Jump is the last three frames.", "Use the first four frames and back again"):
            with self.subTest(text=text):
                self.assertIsNone(gameparts.last_range(text, 8))

    def test_a_number_of_frames_is_no_number_of_things(self):
        for text in ("Forget the second row", "Use only the first six frames", "It has two rows and four across", "Skip the last frame too.", "Make it 3 metres tall", "Don't use the other two, only this one"):
            self.assertFalse(gameparts.besides(text), text)
        for text in ("Put two crates in", "Add another one", "One on each side", "Play the ding too.", "Put the ladder in as well"):
            self.assertTrue(gameparts.besides(text), text)


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="gameparts-"))
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def parts(self, order):
        pilot = Fake(guest=False, steps=[1], goal=order)
        return engine.Engine(Fake(terppilot=pilot, order=order, goal=order, asked=order, addons={}, desktop=None)), pilot


class Imports(Case):
    def setUp(self):
        super().setUp()
        self.eng, self.pilot = self.parts("Play chime when the Sparrow jumps in the game, through Speaker")
        root = self.dir / "game"
        root.mkdir()
        for name in ("chime.wav", "bird.glb"):
            (self.dir / name).write_bytes(b"from outside the project")
        self.calls = []
        self.look = dict(root="Park", scene="res://Park.tscn", actions=[], chosen=[],
                         nodes=[node("."), node("Sparrow", "CharacterBody2D"), node("Speaker", "AudioStreamPlayer")])
        self.editor = Fake(folder=root, pid=143, ask=self.ask)
        self.eng.helped = lambda e: e
        self.eng.look = lambda e: self.look
        self.eng.marked = lambda: []
        self.eng.own_folders = lambda: [self.dir]
        self.eng.kinds = {143: dict(kinds=[], own={})}
        self.eng.halt = False
        self.eng.it = []

    def ask(self, act, *args, **kw):
        self.calls.append(act)
        return dict(imported=not getattr(self, "scan_failed", False), target="Speaker", signals=["pressed"])

    def test_no_copy_on_a_bad_trigger_a_missing_second_sound_or_bad_gain(self):
        for step in (dict(event="jump", on="Speaker", play="chime.wav"),
                     dict(event="start", play=["chime.wav", "gone.wav"]),
                     dict(event="start", play="chime.wav", volume_db=100)):
            with self.subTest(step=step), self.assertRaises(Trouble):
                self.eng.do_when(self.editor, step)
            self.assertEqual(list(self.editor.folder.iterdir()), [])

    def test_invalid_sheet_plan_leaves_nothing_in_the_project(self):
        source = sheet(self.dir / "sparrow.png", 4, 2)
        for bad in (dict(count=9), dict(into="Speaker"), dict(fps=-1)):
            with self.subTest(bad=bad), self.assertRaises(Trouble):
                self.eng.do_animate(self.editor, dict(file=source.name, **bad))
            self.assertEqual(list(self.editor.folder.iterdir()), [])
        self.assertNotIn("scan", self.calls)

    def test_a_failed_sheet_scan_reports_the_surviving_copy(self):
        source = sheet(self.dir / "sparrow.png", 4, 2)
        self.scan_failed = True
        with self.assertRaisesRegex(Trouble, "could not read"):
            self.eng.do_animate(self.editor, dict(file=source.name, first=3, count=6))
        reply = dict(status="fail", say="Could not import.")
        self.eng.job().disclose(reply)
        self.assertIn("art/sparrow.png", reply["say"])
        self.assertEqual((self.editor.folder / "art/sparrow.png").read_bytes(), source.read_bytes())

    def test_a_trial_model_or_an_invalid_place_does_not_import(self):
        add = dict(act="add", scene=True, kind="bird.glb")
        self.assertTrue(self.eng.fits(self.editor, add, self.look))
        self.assertEqual(list(self.editor.folder.iterdir()), [])
        with self.assertRaises(Trouble):
            self.eng.do_add(self.editor, dict(add, beside="Missing"))
        self.assertEqual(list(self.editor.folder.iterdir()), [])

    def test_change_of_mind_at_the_copy_boundary_leaves_no_script_or_sound(self):
        def change():
            raise Trouble("other file instead")
        self.pilot.live_task = Fake(before_effect=change)
        with self.assertRaisesRegex(Trouble, "other file instead"):
            self.eng.do_when(self.editor, dict(event="jump", on="Sparrow", play="chime.wav"))
        self.assertEqual(list(self.editor.folder.iterdir()), [])

    def test_a_failed_scan_names_the_remaining_copy_and_leaves_the_original_alone(self):
        self.scan_failed = True
        with self.assertRaisesRegex(Trouble, "could not read"):
            self.eng.do_when(self.editor, dict(event="start", play="chime.wav"))
        copy = self.editor.folder / "audio/chime.wav"
        self.assertEqual(copy.read_bytes(), (self.dir / "chime.wav").read_bytes())
        for status in ("done", "unproven", "fail", "ask", "stopped"):
            reply = dict(status=status, say="What now?")
            self.eng.job().disclose(reply)
            self.assertIn("audio/chime.wav", reply["say"])
            self.assertIn("What now?", reply["say"])
        copy.unlink()
        reply = dict(status="stopped", say="")
        self.eng.job().disclose(reply)
        self.assertEqual(reply["say"], "")

    def test_no_guess_between_two_bodies_and_no_rewrite_of_their_shared_script(self):
        self.look["nodes"].append(node("Finch", "CharacterBody2D"))
        self.eng.host.order = self.eng.host.goal = self.eng.host.asked = "Play chime when a bird jumps"
        import small
        with self.assertRaisesRegex(small.Which, "Which"):
            self.eng.do_when(self.editor, dict(event="jump", on="Sparrow", play="chime.wav"))
        self.assertEqual(list(self.editor.folder.iterdir()), [])
        import filework
        script = self.editor.folder / "plays_when.gd"
        script.write_text(gameparts.SCRIPT, encoding="utf-8")
        with self.assertRaisesRegex(Trouble, "shared"):
            filework.Filework.not_in_godot(script)


class Sheets(Case):
    def test_the_grid_is_read_off_the_picture(self):
        for cols, rows, filled, want in ((6, 2, None, (6, 2, 12)), (4, 4, 14, (4, 4, 14)), (5, 1, None, (5, 1, 5)), (3, 3, 7, (3, 3, 7))):
            with self.subTest(cols=cols, rows=rows):
                self.assertEqual(gameparts.grid(sheet(self.dir / "a.png", cols, rows, filled=filled)), want)
        self.assertEqual(gameparts.grid(sheet(self.dir / "b.png", 4, 2, back=(255, 0, 255, 255))), (4, 2, 8))

    def test_frames_that_touch_say_nothing(self):
        self.assertIsNone(gameparts.grid(sheet(self.dir / "a.png", 6, 2, gap=0)))

    def test_the_end_names_the_frames_used_after_a_skipped_start(self):
        sheet(self.dir / "crab.png", 6, 2, filled=10)
        eng, _ = self.parts("Loop the crab sheet without its first two poses.")
        look = dict(scene="res://Beach.tscn", nodes=[node(".")], step=1)
        e = Fake(folder=self.dir, ready=lambda: True, ask=lambda act, **kw: dict(made=["Crab"]))
        eng.ask = lambda e, act: look
        eng.do_animate(e, dict(file="crab.png", first=3))
        saved = eng.do_save(e, {})
        steps = [dict(do="engine", came=saved)]
        end = eng.job().with_summary("The crab loops.", steps)
        self.assertIn("frames 3 to 10", end)
        self.assertIn("The crab loops.", end)
        self.assertEqual(eng.job().with_summary(end, steps), end)
        eng.do_animate(e, dict(file="crab.png", frames=[4, 2, 6]))
        eng.do_save(e, {})
        self.assertEqual(eng.job().with_summary("Changed it.", steps), "Changed it.")

    def test_a_guessed_grid_is_not_taken_and_his_own_is(self):
        sheet(self.dir / "crab.png", 6, 2)
        guess = dict(columns=12, rows=1)
        got = self.parts("Cut up the crab sheet and let it walk in the game")[0].cells(self.dir / "crab.png", guess)
        self.assertEqual(got[:3], (6, 2, 12))
        got = self.parts("Cut up the crab sheet, twelve across and one row, and let it walk in the game")[0].cells(self.dir / "crab.png", guess)
        self.assertEqual(got[:2], (12, 1))
        sheet(self.dir / "solid.png", 6, 2, gap=0)
        with self.assertRaises(Trouble):
            self.parts("Cut up the crab picture and let it walk in the game")[0].cells(self.dir / "solid.png", guess)


class Names(Case):
    LOOK = dict(root="Dock", chosen=[], nodes=[node("."), node("Props"), node("Barrel", "MeshInstance3D"), node("Lantern", "MeshInstance3D"), node("Player", "CharacterBody2D"), node("Player/Voice", "AudioStreamPlayer")])

    def why(self, order, path, *mine):
        e, pilot = self.parts(order)
        for m in mine:
            made.of(pilot).note("node", m)
        return e.linked(self.LOOK, next(n for n in self.LOOK["nodes"] if n["path"] == path))

    def test_only_what_he_named_or_this_job_made(self):
        order = "Put the crate model from Blender into the scene next to the barrel"
        self.assertIn("did not name Barrel", self.why(order, "Barrel"))          # a place, and nothing happens to it
        self.assertIn("did not name Lantern", self.why(order, "Lantern"))
        self.assertEqual(self.why(order, "Lantern", "Lantern"), "")
        self.assertEqual(self.why("Put the boing sound on the player in the game", "Player"), "")
        self.assertEqual(self.why("Put the boing sound into the game on the speaker", "Player/Voice"), "")
        self.assertIn("left alone", self.why("Put the model into the game under the lantern. Don't touch the player.", "Player"))

    def test_a_node_of_the_open_scene_tells_that_it_is_about_the_game(self):
        self.addCleanup(made.opened, [])
        said = "Use the bounce sound I just marked for when the Hero jumps"
        self.assertFalse(made.crosses(said))
        made.opened(["Main", "Hero", "Table"])
        self.assertTrue(made.crosses(said))
        self.assertFalse(made.crosses("Put the files for the table on my desktop"))
        made.opened(["Main"], other=True)
        self.assertTrue(made.crosses("Make the teapot cream and put it on the floor in the scene"))          # Blender is in front
        self.assertFalse(made.crosses("Make the teapot cream"))

    def test_a_model_stands_on_the_floor_by_itself(self):
        look = dict(nodes=[dict(path=".", kind="Node3D"), dict(path="World", kind="Node3D"), dict(path="Hero", kind="CharacterBody3D"), dict(path="Hero/Hand", kind="Node3D")])
        part = Fake(words_=lambda: "Put the barrel from Blender into the level")
        on = lambda path, scene="res://models/Barrel-1.glb", **s: gameparts.Parts.on_floor(part, s, scene, path, look)
        self.assertTrue(on("Barrel") and on("World/Barrel") and on("World/Barrel", beside="Hero"))
        self.assertFalse(on("Hero/Hand/Barrel") or on("Hero/Barrel") or on("Barrel", position=[0, 3, 0]) or on("Barrel", ground=False) or on("Barrel", "res://coin.tscn"))
        part.words_ = lambda: "Hang the lantern from the ceiling in the level"
        self.assertFalse(on("Lantern"))

    def test_the_place_is_checked_before_anything_is_added(self):
        job = made.Made()
        job.note("file", "Skep-1.glb", size="0.9 metres tall, 0.7 wide, 0.7 deep")
        part = Fake(job=lambda: job, sizes_said=lambda: [1.5], which=lambda name, look: dict(path=name))
        spot = lambda s, scene="res://models/Skep-1.glb": gameparts.Parts.spot(part, s, {}, scene)
        self.assertEqual(spot(dict(size=dict(height=1.5), upon="Table")), (dict(height=1.5), "", "Table", None))
        step = dict(size=dict(height=.9))
        self.assertEqual(spot(step)[0], {})          # that is how big it is anyway
        self.assertNotIn("size", step)
        with self.assertRaisesRegex(Trouble, "nothing was added"):
            spot(dict(size=dict(height=2)))

    def test_only_terppilot_says_that_a_copy_is_for_the_game(self):
        self.addCleanup(made.opened, [])
        pilot = Fake(guest=None, goal="The big saguaro in my Blender file, I want that standing in the arena as my cactus")
        words = lambda said: (step := dict(do="blender", words=said), made.meant(pilot, step))[0]["words"]
        self.assertEqual(words("export a copy of Saguaro as glb for godot in Props"), "export a copy of Saguaro as glb in Props")
        made.opened(["Arena", "Cactus"])
        self.assertEqual(words("export a copy of Saguaro as glb in Props"), "export a copy of Saguaro as glb for godot in Props")
        self.assertEqual(spoken.parse(words("export a copy of Saguaro as glb in Props"))["folder"], "Props")

    def test_a_change_of_mind_belongs_to_the_order(self):
        first = "Put the soldier from Blender into the Godot scene, two metres tall."
        for more in (" Actually, make it three metres tall", " no wait, three metres", " Make it green instead"):
            self.assertTrue(made.corrects(first + more, more), more)
        self.assertFalse(made.corrects(first + " Actually, delete the soldier", " Actually, delete the soldier"))          # that is asked about
        self.assertFalse(made.corrects(first + " What time is it?", " What time is it?"))
        self.assertFalse(made.corrects("Write Tom that I am late. Actually, delete the mail", " Actually, delete the mail"))

    def test_an_order_inside_the_editor_alone_is_as_before(self):
        self.assertEqual(self.why("Move it left", "Lantern"), "")


class End(Case):
    def test_in_blender_the_open_scene_is_known_by_its_own_name_and_things(self):
        eng, _ = self.parts("")
        eng.near = lambda w: Fake(engine="godot", ready=lambda: True, ask=lambda *a, **k: dict(root="Stage", nodes=[node("."), node("Floor", "MeshInstance3D"), node("BigBed", "MeshInstance3D")], scene="res://Stage.tscn"))
        eng.at = lambda w: None
        self.addCleanup(made.opened, [])
        for text, want in (("Grab the Crate and drop it into the Stage, reddish brown", True), ("Make the teddy a metre tall next to the big bed", True), ("Make this cube red", False), ("What a stage this is", False)):
            made.opened([])
            eng.scan(text, Fake(app="blender.exe"))
            self.assertEqual(made.crosses(text), want, text)
        made.opened([])
        eng.scan("Make the teddy a metre tall next to the big bed", Fake(app="winword.exe"))
        self.assertFalse(made.crosses("Make the teddy a metre tall next to the big bed"))

    def test_what_the_planner_is_told_arrives_whole(self):
        """pilot.py passes on 200 letters of a reason."""
        pilot = Fake(guest=False, steps=[1], goal="Put the crate from Blender into my game")
        with self.assertRaises(Trouble) as e:
            made.meant(pilot, dict(do="blender", words="make this red"))
        host = Fake(terppilot=pilot, addons=dict(blender=1), desktop=Fake(windows=lambda: [dict(app_name="blender.exe")]))
        for said in (str(e.exception), *(made.past_blender(host, ["blender", "--python", "a.py"], x) for x in ("bpy.ops.wm.save_mainfile()", "bpy.ops.export_scene.gltf(filepath='a.glb')", "print(1)"))):
            self.assertTrue(said and len(said) <= 200, (len(said), said))
        pilot.goal = "Make the kite the same height as the ball and put both into my game"             # the number is in Blender, and he is not asked for it
        self.addCleanup(made.opened, [])
        made.opened(["Field", "KiteA"])
        with self.assertRaisesRegex(Trouble, "list the objects") as e:
            made.meant(pilot, dict(do="blender", words="select Kite"))
        for said in (str(e.exception), made.past_blender(host, ["blender", "--python", "a.py"], "bpy.ops.wm.save_mainfile()")):
            self.assertLessEqual(len(said), 200, said)

    def test_an_order_for_the_game_leaves_the_blender_scene_alone(self):
        pilot = Fake(guest=False, steps=[1], goal="Put the crate from Blender into my game, reddish brown")
        for words in ("list the objects", "export a reddish brown copy of Crate as glb"):
            made.meant(pilot, dict(do="blender", words=words))
        for _ in range(3):
            with self.assertRaisesRegex(Trouble, "gets a copy"):
                made.meant(pilot, dict(do="blender", words="make this matte reddish brown"))
        self.addCleanup(made.opened, [])
        made.opened(["Ward", "Teddy"], other=True)                                              # only a name of the open scene speaks for the game: he may mean Blender after all
        pilot = Fake(guest=False, steps=[1], goal="Make the teddy twice as big")
        with self.assertRaises(Trouble):
            made.meant(pilot, dict(do="blender", words="scale this by 2"))
        made.meant(pilot, dict(do="blender", words="scale this by 2"))
        made.meant(Fake(guest=False, steps=[1], goal="Make this cube red"), dict(do="blender", words="make this red"))
        for goal in ("In Blender, make the crate twice as big for my game", "Make the crate in my game's Blender file bigger, just in the Blender file", "Now make it bigger, only in Blender, the game can wait", "Make the crate red in Blender and put it into my game"):
            made.meant(Fake(guest=False, steps=[1], goal=goal), dict(do="blender", words="scale this by 2"))
        with self.assertRaises(Trouble):                                                    # where it was made is not where it is changed
            made.meant(Fake(guest=False, steps=[1], goal="The crate I made in Blender is too big for my game, shrink it"), dict(do="blender", words="scale this by 0.5"))
        for step in (dict(do="blender", more=True), dict(do="blender", words="build a treasure chest that opens"), dict(do="blender", words="make a chest")):      # something new is no change of his scene
            made.meant(Fake(guest=False, steps=[1], goal="Build a treasure chest for my game in Blender"), step)

    def test_a_script_leaves_nothing_beside_his_files(self):
        eng, pilot = self.parts("Put the crate from Blender into my game")
        eng.host.addons["blender"], eng.host.desktop = 1, Fake(windows=lambda: [dict(app_name="blender.exe")])
        ask = lambda script: made.past_blender(eng.host, ["blender", "--python", "a.py"], script)
        made.of(pilot).sent = True                                  # the first try was sent to the step for it already
        for script in ("bpy.ops.export_scene.gltf(filepath='Crate.glb')", "shutil.copy2('props.blend', 'props.blend.bak')", "bpy.ops.render.render(write_still=True)"):
            self.assertRegex(ask(script), "beside his")
        self.assertEqual(ask("bpy.ops.export_scene.gltf(filepath='/out/TerpPilot Exports/Crate.glb')"), "")
        self.assertEqual(ask("print(1)"), "")
        self.addCleanup(made.opened, [])
        made.opened(["Field", "KiteA"])                             # the game editor is in front, and no word of his is about another program
        for pilot.goal in ("Put the kite and the ball into the field scene, on the ground next to KiteA", "Stand the kite next to KiteA"):
            self.assertRegex(ask("bpy.ops.export_scene.gltf(filepath='Kite.glb')"), "beside his")
        pilot.goal = "Export the crate as a glb into my props folder and put it in the game"
        self.assertEqual(ask("bpy.ops.export_scene.gltf(filepath='Crate.glb')"), "")

    def test_a_change_in_blender_goes_to_the_game_or_he_hears_of_it(self):
        eng, pilot = self.parts("Make the teddy bigger in the scene")
        models = ["models/Teddy-349e25.glb", "models/Barrel_2.glb"]
        eng.host.addons.update(engine=eng, blender=Fake(real=Fake(touched="Teddy")))
        pilot.host = eng.host
        with patch.object(engine, "editors", lambda: [Fake(engine="godot", folder=self.dir)]), patch.object(engine, "files", lambda folder: models):
            made.begin(pilot, False)
            made.opened(["Ward", "Teddy"], other=True)                                          # Blender is in front, his game behind it
            self.addCleanup(made.opened, [])
            made.heard(pilot, dict(do="blender", words="scale this by 2"), "Scaled the mesh.")
            self.assertRegex(made.missing(dict(do="done"), pilot, []), "Teddy was changed in Blender only")
            self.assertEqual(made.missing(dict(do="done"), pilot, []), "")                     # said once
            self.assertRegex(made.behind(pilot), "^The game still has the old Teddy")
            pilot.steps = []
            made.over(pilot)
            pilot.goal, pilot.made = "Now put it in the game", None                             # as the sentence says
            made.opened(["Ward", "Teddy"], other=True)
            self.assertRegex(made.told(pilot), "export a copy of Teddy as glb")
            made.begin(pilot, False)
            made.heard(pilot, dict(do="blender", words="scale this by 2"), "Scaled the mesh.")
            made.of(pilot).note("file", "Teddy-aaaaaa.glb", of="Teddy")["used"] = True          # the new one went in
            self.assertEqual(made.behind(pilot), "")
            made.over(pilot)
            made.begin(pilot, False)
            self.assertEqual(made.told(pilot), "")                                              # it is there now
            eng.host.addons["blender"].real.touched = "Lamp"                                    # the game has none
            made.heard(pilot, dict(do="blender", words="scale this by 2"), "Scaled the mesh.")
            self.assertEqual(made.behind(pilot), "")
            made.begin(pilot, False)
            made.scripted(pilot, "o = bpy.data.objects['Barrel']\no.scale *= 2\nbpy.ops.wm.save_mainfile()")
            self.assertRegex(made.behind(pilot), "old Barrel")

    def test_what_a_script_left_in_the_exports_is_of_this_job(self):
        out = self.dir / "TerpPilot Exports"
        out.mkdir()
        for name, age in (("Old.glb", 900), ("Lion.glb", 0), ("note.txt", 0)):
            (out / name).write_bytes(b"x")
            os.utime(out / name, (time.time() - age,) * 2)
        eng, pilot = self.parts("Put the lion from Blender into my game")
        with patch.object(Path, "home", lambda: self.dir):
            made.scripted(pilot, "import bpy", time.time() - 5)
        self.assertEqual([x["name"] for x in made.of(pilot)], ["Lion.glb"])
        self.assertEqual([x["path"] for x in made.of(pilot).file("lion")], [str(out / "Lion.glb")])          # so the next step finds it by its name

    def test_two_in_one_order_are_two_and_a_change_of_mind_is_one(self):
        def second(order, more="", name="barrel", half=False):
            eng, pilot = self.parts(order)
            job = eng.job()
            job.note("node", "A", of=f"{name}.glb", half=half)
            pilot.goal = (order + " " + more).strip()
            eng.host.goal = pilot.goal
            made.of(pilot).note("node", "B", of=f"{name}.glb")
            gone = []
            eng.look = lambda e: dict(nodes=[node("A"), node("B")])
            eng.instead_of(Fake(ask=lambda what, nodes: gone.extend(nodes) or {}), f"res://models/{name}.glb", "B")
            return gone
        for order in ("Put barrel.glb next to the house and barrel.glb next to the well", "Put a barrel by the door and a barrel by the window", "Put a barrel by the gate, then another at the pond", "Put barrels by the door and the window",
                      "Put a barrel in each corner"):
            self.assertEqual(second(order), [], order)
        self.assertEqual(second("Put a barrel by the door", "Also put one by the window"), [])
        self.assertEqual(second("Put a barrel by the door and a barrel by the window", "Actually, make the music quieter"), [])
        self.assertEqual(second("Put the barrel by the door", "Actually, make it two metres tall"), ["A"])
        self.assertEqual(second("Put the barrel by the door"), ["A"])                           # the planner's second try
        self.assertEqual(second("Put a barrel by the door and a barrel by the window", half=True), ["A"])          # that one had failed

    def test_a_copy_from_before_his_last_word_about_its_size_does_not_go_in(self):
        eng, pilot = self.parts("Put the yeti into my game, two metres tall")
        eng.job().note("file", "Yeti-1a2b3c.glb", path="x", of="Yeti")
        eng.fresh_enough("Yeti-1a2b3c.glb")
        pilot.goal += " Actually forget the two metres, keep it at the size it has in Blender."
        for kind in ("Yeti-1a2b3c.glb", "res://models/Yeti-1a2b3c.glb"):
            with self.assertRaisesRegex(Trouble, "export a copy of Yeti as glb") as why:
                eng.fresh_enough(kind)
            self.assertLessEqual(len(str(why.exception)), 200)
        eng.job().note("file", "Yeti-4d5e6f.glb", path="x", of="Yeti")
        eng.fresh_enough("Yeti-4d5e6f.glb")
        pilot.goal += " And play the music."
        eng.fresh_enough("Yeti-4d5e6f.glb")

    def test_nothing_of_his_is_saved_along(self):
        eng, pilot = self.parts("Put the teddy from Blender into my game scene")
        pilot.order, pilot.host = pilot.goal, eng.host
        eng.host.addons["engine"] = eng
        now = dict(scene="res://Ward.tscn", step=1, top="")
        save = dict(do="engine", act="save")
        with patch.object(engine, "editors", lambda: [Fake(engine="godot", pid=7, ready=lambda: True, ask=lambda *a: now)]):
            def ours(step=2):
                eng.changed(Fake(pid=7), dict(now))
                now.update(step=step, top="Add Teddy (TerpPilot)")
                eng.job().step = step
            ours()
            self.assertTrue(made.saves(pilot, save))
            for order in ("leave the saving to me", "I'll save it myself", "I want to look at it before anything is saved", "just to try it, then take it out again", "not saved yet please", "ask me before you save", "without saving"):
                pilot.goal = f"{pilot.order}, {order}"
                self.assertFalse(made.saves(pilot, save), order)
            pilot.goal = pilot.order
            now.update(step=3, top="Move Wall")                                                # he did something himself
            self.assertFalse(made.saves(pilot, save))
            ours(4)                                                                             # and a later change of ours does not hide it
            self.assertFalse(made.saves(pilot, save))
            pilot.made, now["step"], now["top"], eng.stored = None, 5, "Move Wall", (7, "res://Ward.tscn", 5, "Add Teddy (TerpPilot)")
            ours(6)                                                                             # the same number as at our last save, but he took one back and made another
            self.assertFalse(made.saves(pilot, save))

    def test_a_new_export_takes_the_place_of_the_older_one(self):
        for name in ("Teddy-349e25.glb", "models/Teddy-65300566.glb", "Teddy-349e25_2.glb", "res://a/teddy.glb"):          # as both ways out of Blender name it
            self.assertEqual(gameparts.Parts.thing(name), "teddy")
        self.assertEqual(gameparts.Parts.thing("Oak-tree.glb"), "oak-tree")
        eng, pilot = self.parts("Put the teddy into the game again, it is bigger now")
        made.of(pilot).note("file", "Teddy-aaaaaa.glb", path="x", of="Teddy")
        old = node("Teddy", "Node3D", scene="res://models/Teddy-349e25.glb")
        look = dict(nodes=[node(".", "Node3D"), old, node("Crate", "Node3D", scene="res://models/Crate.glb")], root="Ward", chosen=[])
        request = dict(scene="res://models/Teddy-aaaaaa.glb", count=1)
        inside = dict(his=[], groups=0)
        eng.near, helper = None, Fake(ask=lambda what, **k: dict(inside))
        self.assertEqual(eng.older(helper, look, request), old)
        inside.update(his=["HitBox", "Growl"])
        with self.assertRaisesRegex(Trouble, "HitBox, Growl"):                               # his own nodes would go with it
            eng.older(helper, look, request)
        inside.update(his=[])
        self.assertIsNone(eng.older(helper, look, dict(request, count=2)))
        self.assertIsNone(eng.older(helper, dict(look, nodes=look["nodes"] + [dict(old, path="Teddy2")]), request))          # which one?
        self.assertIsNone(eng.older(helper, dict(look, nodes=[dict(old, script="res://bear.gd")]), request))
        for words in ("Put another teddy into the game", "Put the teddy into the game too."):
            eng, pilot = self.parts(words)
            made.of(pilot).note("file", "Teddy-aaaaaa.glb", path="x", of="Teddy")
            self.assertIsNone(eng.older(helper, look, request), words)

    def test_the_end_is_held_against_the_list(self):
        pilot = Fake(guest=False, steps=[1, 2], goal="Put the crate from Blender into the game")
        done = dict(do="done", say="Done.")
        self.assertEqual(made.missing(done, pilot, []), "")
        made.heard(pilot, dict(do="blender"), "Copy of Crate, 1 metre tall, scale applied. Saved and reopened Crate-94b677.glb in TerpPilot Exports. Kept the original.")
        self.assertEqual([x["name"] for x in made.of(pilot)], ["Crate-94b677.glb"])
        self.assertIn("Crate-94b677.glb", made.told(pilot))
        self.assertIn("in no scene yet", made.missing(done, pilot, []))
        self.assertEqual(made.missing(done, pilot, [2]), "")                     # it was told that already and says it again
        made.of(pilot).used("res://models/Crate-94b677.glb")
        self.assertEqual(made.missing(done, pilot, []), "")
        made.of(pilot).unsaved = "Dock.tscn"
        self.assertIn("not saved", made.missing(done, pilot, []))
        self.assertEqual(made.missing(dict(do="fail", say="No."), pilot, []), "")

    def test_the_planner_cannot_omit_the_saved_size(self):
        eng, pilot = self.parts("Put the vase in my level")
        eng.current_edit = lambda e: None
        eng.ask = lambda e, act: {"scene": "res://Garden.tscn"}
        eng.job().note("node", "Vase", scene="res://Garden.tscn", dimensions=[.2, .5, .2], size="0.5 m tall", does="solid")
        saved = eng.do_save(None, {})
        self.assertIn("Vase: 0.5 m tall, solid.", eng.job().with_summary("It is beside the pot."))
        self.assertEqual(eng.job().with_summary(saved), saved)
        steps = [dict(do="blender"), dict(do="engine", came=saved)]
        self.assertEqual(eng.job().with_summary("I haven't put it there yet.", steps), saved)
        self.assertIn("I also opened the reference.", eng.job().with_summary("I also opened the reference.", steps + [dict(do="open")]))
        eng.job().unsaved = "Garden.tscn"
        self.assertEqual(eng.job().with_summary("Changed again."), "Changed again.")
        made.begin(pilot, False)
        self.assertEqual(eng.job().with_summary("Next."), "Next.")

    def test_a_new_job_begins_with_nothing(self):
        pilot = Fake(guest=False, steps=[], goal="x")
        made.of(pilot).note("node", "Crab")
        made.begin(pilot, True)
        self.assertEqual(len(made.of(pilot)), 1)
        made.begin(pilot, False)
        self.assertEqual(len(made.of(pilot)), 0)


class GameModel(Case):
    def export(self, order, name="Prop-123.glb", details=""):
        eng, pilot = self.parts(order)
        made.heard(pilot, dict(do="blender"), f"Copy of Prop, 2 metres tall, 1 wide, 1 deep. Y up, -Z forward, bottom centre. {details}Saved and reopened {name} in TerpPilot Exports.")
        return eng, dict(scene=True, kind=name), dict(root="World", scene="res://Level.tscn")

    def test_an_incomplete_or_repeated_add_is_not_another_model(self):
        eng, step, look = self.export("Put this Blender model into Godot, solid")
        with self.assertRaises(Trouble):
            eng.model_options(None, step, look)
        eng.job().used(step["kind"])
        with self.assertRaises(Trouble):
            eng.model_options(None, dict(step, solid=True), look)

    def test_permission_to_export_does_not_open_a_game(self):
        eng, step, look = self.export("Export this for Roblox", "Prop.gltf", "Roblox Studio: not imported. ")
        self.assertNotIn("in no scene yet", made.told(eng.host.terppilot))
        with self.assertRaises(Trouble):
            eng.model_options(None, step, look)

    def test_walk_requires_review_before_the_copy(self):
        eng, step, look = self.export("Bring this Blender model into Godot with Walk_A on W", details="Rig with Walk_A. ")
        eng.ask = lambda e, act: {"source": "extends Node"}
        reviews = []
        eng.host.approve = lambda title, text: reviews.append(text) or False
        with self.assertRaises(pc.Declined):
            eng.model_options(None, dict(step, walk="Walk_A"), look)
        self.assertIn("extends Node", reviews[0])
        self.assertFalse(eng.job()[0]["used"])

    def test_the_size_is_not_a_kit_count_and_a_protected_object_is_not_a_neighbour(self):
        eng, step, look = self.export("Put one kit of 10 trees from Blender into Godot, 3 meters tall, beside Barn. Keep Lamp unchanged.")
        eng.which = lambda name, state: {"path": name}
        for count, beside in ((3, "Barn"), (1, "Barn"), (10, "Lamp")):
            with self.subTest(count=count, beside=beside), self.assertRaises(Trouble):
                eng.model_options(None, dict(step, kit=True, count=count, beside=beside), look)

    def test_each_one_refers_to_a_piece_not_the_count(self):
        eng, step, look = self.export("Put this Blender kit of ten trees into Godot, each one 3 meters tall.")
        eng.ask = lambda e, act: {"source": ""}
        self.assertTrue(eng.model_options(None, dict(step, kit=True, count=10), look)["model"]["kit"])

    def test_no_invented_destination_or_selection(self):
        for order in ("Move the camera in Godot", "Don't export this from Blender for Godot", "How do I export this selection for Godot?"):
            with self.subTest(order=order), self.assertRaises(RuntimeError):
                spoken.selection_copy(order, "export selection for Godot")

    def test_everyday_orders_bind_the_selection_not_a_planners_guess(self):
        for order, target, name in (("Put the taxi in my level next to the house", "Godot", "taxi"),
                                   ("The mage should walk when I press W", "Godot", "mage"),
                                   ("Ten of those trees along the path", "Godot", "trees"),
                                   ("Give me that for Roblox", "Roblox", "")):
            with self.subTest(order=order):
                cmd = spoken.selection_copy(order, "export selection for " + target)
                self.assertEqual((cmd["expected"], cmd["kit"]), (name, name == "trees"))
        for order in ("How do I get the taxi in my level?", "Don't put that taxi next to the house",
                      "Put this in Unity next to the house", "Why can I walk through it?", "Tell me about my game",
                      "Put my email in the game", "Give me that for Roblox"):
            with self.subTest(order=order), self.assertRaises(RuntimeError):
                spoken.selection_copy(order, "export selection for Godot")

    def test_the_named_subject_is_not_the_landmark(self):
        for order, name in (("Put the taxi in my Godot level", "taxi"),
                            ("Put this model from Blender in Godot beside the chair", ""),
                            ("Export the taxi for Roblox", "taxi"),
                            ("Put the model called Coral Fan in the level", "coral fan"),
                            ("Now put the windmill in my Godot level, next to the house.", "windmill"),
                            ("Okay, get that torch into my level in Godot, next to the house.", "torch"),
                            ("Bring the West Sluice.002 into Godot beside the lamp", "west sluice.002"),
                            ("Put it in my level next to the crate", ""),
                            ("Put that model in the game by the tree", ""),
                            ("Work with the selected Far Beacon in Blender. Put it only in Godot.", "far beacon"),
                            ("Oh, the west dam, yes, put it in the level beside House", "west dam"),
                            ("By the west dam, put it in my Godot level", ""),
                            ("Export it only for Godot", ""),
                            ("Take Taxi.001 into my level", "taxi.001")):
            target = "Roblox" if "Roblox" in order else "Godot"
            with self.subTest(order=order):
                cmd = spoken.selection_copy(order, "export selection for " + target)
                self.assertEqual(cmd["expected"], name)

    def test_creation_and_unrelated_requests_do_not_export_the_selection(self):
        for words in ("Make a tree near the house", "I'd love a chair for my game", "Move the camera in Godot",
                      "Build a windmill for my level", "Put my email in the game"):
            self.assertFalse(spoken.transfer(words), words)

    def test_place_uses_the_checked_file_and_a_unique_neighbour(self):
        eng, _, look = self.export("Put the prop beside the tower")
        eng.look = lambda e: dict(look, nodes=[node("."), node("Tower"), node("Spare/Lamp")])
        added = []
        eng.do_add = lambda e, step: added.append(step)
        eng.do_save = lambda e, step: "Saved."
        eng.halt = False
        self.assertEqual(eng.do_place_model(None, {}), "Saved.")
        self.assertEqual((added[0]["kind"], added[0]["beside"]), ("Prop-123.glb", "Tower"))
        eng.look = lambda e: dict(look, nodes=[node("."), node("Tower"), node("Tower/Tower"), node("Tower/Tower/Tower Door")])         # an imported model has a part of its own name
        self.assertEqual(eng.do_place_model(None, {}), "Saved.")
        self.assertEqual(added.pop()["beside"], "Tower")
        for order in ("Alright, drop that prop into the level, over by the house would be perfect.", "Put the prop in the level, next to the house is fine", "Put the prop in the level next to the house please"):          # what follows the place is no part of its name
            other, _, _ = self.export(order)
            other.look, other.do_add, other.do_save, other.halt = (lambda e: dict(look, nodes=[node("."), node("House"), node("Tower"), node("House Fine")])), eng.do_add, eng.do_save, False
            with self.subTest(order):
                self.assertEqual(other.do_place_model(None, {}), "Saved.")
                self.assertEqual(added.pop()["beside"], "House")
        eng.look = lambda e: dict(look, nodes=[node("Tower"), node("Dock/Tower")])
        with self.assertRaises(Trouble):
            eng.do_place_model(None, {})
        self.assertEqual(len(added), 1)

    def test_place_does_not_choose_another_file_or_silently_save(self):
        for order, step in (("Put the prop in my level but don't save it", {}),
                            ("Put the prop in my level", {"kind": "Other.glb"}),
                            ("Put the prop in my level", {"solid": False})):
            eng, _, _ = self.export(order)
            eng.do_add = lambda *args: self.fail("No permission to place this")
            with self.subTest(order=order, step=step), self.assertRaises(Trouble):
                eng.do_place_model(None, step)

    def test_blocking_is_the_default_for_a_prop_but_not_a_walkthrough(self):
        for words, solid in (("", True), (", without collision", False), (", let me walk through it", False)):
            eng, step, look = self.export("Put the chair in my level" + words, details="Static prop. ")
            eng.ask = lambda e, act: {"source": ""}
            self.assertEqual(eng.model_options(None, step, look)["model"]["solid"], solid)

    def test_a_neighbour_he_named_stays_one_after_a_question(self):
        """His answer speaks of a second place, and "the Lamp block" is no wish for a wall."""
        first = "Put the lantern from Blender on the floor right next to the Lamp block"
        for order, talk, beside, works in (("Stand it beside the Lamp there, or else next to the Rail in the Blender file", [first], "Lamp", True), ("Yes, the one in the scene", [first], "Lamp", True),
                                           ("Stand it beside the Lamp there, or else next to the Rail in the Blender file", [first], "Chair", False), ("Yes, the one in the scene", [], "Lamp", False)):
            eng, step, look = self.export(order)
            eng.host.terppilot.talk = [x for t in talk for x in ("user: " + t, "assistant: Which Lamp?")]
            eng.host.terppilot.order = order
            look["nodes"] = [node("."), node("Lamp"), node("Chair")]
            eng.ask = lambda e, act: {"source": ""}
            with self.subTest(order=order, beside=beside):
                if works:
                    self.assertEqual(eng.model_options(None, dict(step, beside=beside), look), {})
                else:
                    self.assertRaises(Trouble, eng.model_options, None, dict(step, beside=beside), look)

    def test_casual_walk_uses_the_action_blender_actually_sent(self):
        eng, step, look = self.export("Make the mage walk when I hit W", details="Rig with Walking_C. ")
        eng.ask = lambda e, act: {"source": "extends Node"}
        eng.host.approve = lambda title, detail: "Walking_C" in title and "on W" in title
        self.assertEqual(eng.model_options(None, dict(step, walk="Walk"), look)["model"]["walk"], "Walking_C")

    def test_one_word_is_not_permission_to_resize_an_unrelated_node(self):
        eng, _ = self.parts("smaller")
        self.assertIsNone(eng.quick("smaller", Fake(app="Blender.exe")))
        self.assertIsNone(eng.quick("why can I walk through it?", Fake(app="Blender.exe")))
        self.assertEqual(eng.model_reply("That's way too big!"), "smaller")
        self.assertEqual(eng.model_reply("Bigger"), "bigger")
        self.assertEqual(eng.model_reply("Why can I walk through it?"), "why")
        self.assertEqual(eng.model_reply("How come I can just walk right through that?"), "why")
        for order in ("no smaller than this", "Don't make it solid", "bigger and move it", "smaller by 3"):
            self.assertIsNone(eng.model_reply(order))

    def test_final_size_and_axis(self):
        for words, value, axis in (("5 studs tall", 1.4, "height"), ("length of 220 cm", 2.2, "longest"), ("2 meters wide, no, 3 meters wide", 3, "width")):
            cmd = spoken.selection_copy(f"Export this selection for Roblox at a {words}", "export selection for Roblox")
            self.assertAlmostEqual(cmd["value"], value)
            self.assertEqual(cmd["axis"], axis)


class Copies(unittest.TestCase):
    def test_sentences(self):
        got = spoken.parse("export a dark slate copy of Sea Rock 0.9 meters wide as glb")
        self.assertEqual((got["action"], got["name"], got["value"], got["axis"], got["color"]), ("gamecopy", "Sea Rock", .9, "width", "dark slate"))
        self.assertEqual(spoken.parse("export a copy of Crate as glb")["value"], 0)
        self.assertEqual(spoken.parse("export a blue copy 1.5 meters tall as glb in Props"), dict(action="gamecopy", color="blue", value=1.5, folder="Props"))
        self.assertIsNone(spoken.parse("export a sparkling copy of Crate as glb"))
        self.assertEqual(spoken.parse("export a bronze #8a6a3a copy of Idol 2.4 meters tall as glb")["rgb"], spoken.shade("#8a6a3a"))
        self.assertIsNone(spoken.parse("make this a silver spoon"))              # his own words go through this as well
        self.assertIsNone(spoken.parse("make it slow"))

    def test_sizes_as_people_say_them(self):
        for said in ("make the vase about one and a half metres tall in the game", "the vase into the scene, 150 centimeters", "the vase into the scene, one point five meters high"):
            with self.subTest(said=said):
                spoken.check_copy(said, spoken.parse("export a copy of Vase about 1.5 meters tall as glb"))
        for said, value in (("a metre and a half tall", 1.5), ("two metres and a quarter tall", 2.25), ("two and a half metres tall", 2.5)):
            self.assertEqual(spoken.selection_copy(f"Put the crate in my game level, {said}", "export selection for godot")["value"], value, said)
            self.assertIn(value, gameparts.Parts.sizes_said(Fake(words_=lambda: said)), said)
        spoken.check_copy("the vase into the scene, 2 metres tall. Actually 1.5 metres instead of 2 metres", spoken.parse("export a copy of Vase 1.5 meters tall as glb"))
        third = "Drop the bird from Blender into the zoo scene, half the size. Actually, a third of the Blender size, and a darker bronze"
        for words in ("0.333 times its size", "a third of its size"):
            command = spoken.parse(f"export a dark bronze copy of Bird {words} as glb")
            spoken.check_copy(third, command)
            self.assertAlmostEqual(command["times"], 1 / 3, delta=.001)
        with self.assertRaises(RuntimeError):
            spoken.check_copy(third, spoken.parse("export a copy of Bird 0.4 times its size as glb"))
        self.assertEqual(spoken.parse("export a copy of Bird twice as big as glb")["times"], 2)
        r, g, b = spoken.shade("pale sandy")
        self.assertTrue(.95 > r > g > b > .3, (r, g, b))         # and not white
        spoken.check_copy("the teapot into the scene, about a third of a metre tall", spoken.parse("export a copy of Teapot a third of a metre tall as glb"))
        late = spoken.parse("export a copy of Vase 1.5 meters tall in dark green as glb in Props")
        self.assertEqual((late["name"], late["color"], late["value"], late["folder"]), ("Vase", "dark green", 1.5, "Props"))

    def test_a_fraction_off_the_height_is_not_a_fraction_of_the_original(self):
        for change, target in (("a third shorter", 2), ("a quarter taller", 3.75), ("half as tall", 1.5)):
            comparison = "as" if " as " in change else "than"
            order = f"Put the vase from Blender in my level, three metres tall. Actually make it {change} {comparison} that."
            with self.subTest(change=change):
                self.assertAlmostEqual(spoken.selection_copy(order, "export selection for godot")["value"], target)
                cmd = spoken.parse(f"export a copy of Vase {target} meters tall as glb")
                spoken.check_copy(order, cmd)
                for size in ("3 meters tall", "1 meter tall", "0.333 times its size"):
                    with self.assertRaises(RuntimeError):
                        spoken.check_copy(order, spoken.parse(f"export a copy of Vase {size} as glb"))

    def test_a_size_correction_needs_one_clear_reference(self):
        cmd = spoken.parse("export a copy of Vase 1 metre tall as glb")
        for extra in ("Actually don't make it a third shorter than that.", "Make the pot a third shorter than that.",
                      "Make it a third shorter than the table.", "Put it by a 2 metre shelf. Make it a third shorter than that."):
            with self.subTest(extra=extra), self.assertRaises(RuntimeError):
                spoken.check_copy("Put the vase in the game, 150 cm tall. " + extra, cmd)

    def test_only_his_size_and_his_last_colour(self):
        order = "Put the sea rock into the game, tan, no, dark slate, and 90 centimeters wide"
        ok = spoken.parse("export a dark slate copy of SeaRock 0.9 meters wide as glb")
        spoken.check_copy(order, ok)
        for bad in ("export a tan copy of SeaRock 0.9 meters wide as glb", "export a dark slate copy of SeaRock 1.2 meters wide as glb", "export a red copy of SeaRock as glb", "export a copy of SeaRock 2 times its size as glb"):
            with self.subTest(bad=bad), self.assertRaises(RuntimeError):
                spoken.check_copy(order, spoken.parse(bad))
        with self.assertRaises(RuntimeError):
            spoken.check_copy("Make this one dark slate", spoken.parse("export a dark slate copy as glb"))


if __name__ == "__main__":
    unittest.main()
