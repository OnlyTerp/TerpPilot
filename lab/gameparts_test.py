"""A job over several programs: what one step hands to the next, and that nothing is changed that he did not name.

    python lab/gameparts_test.py

No Godot, no Blender, no model, no window: made.py, gameparts.py and the sentences of the Blender add-on. The real editors are tried in lab/engine_test.py (a stand-in for the helper) and by hand.
"""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
sys.stdout.reconfigure(encoding="utf-8")
from PIL import Image, ImageDraw

import engine
import gameparts
import made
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


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="gameparts-"))
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)

    def parts(self, order):
        pilot = Fake(guest=False, steps=[1], goal=order)
        return engine.Engine(Fake(terppilot=pilot, order=order, goal=order, asked=order, addons={}, desktop=None)), pilot


class Sheets(Case):
    def test_the_grid_is_read_off_the_picture(self):
        for cols, rows, filled, want in ((6, 2, None, (6, 2, 12)), (4, 4, 14, (4, 4, 14)), (5, 1, None, (5, 1, 5)), (3, 3, 7, (3, 3, 7))):
            with self.subTest(cols=cols, rows=rows):
                self.assertEqual(gameparts.grid(sheet(self.dir / "a.png", cols, rows, filled=filled)), want)
        self.assertEqual(gameparts.grid(sheet(self.dir / "b.png", 4, 2, back=(255, 0, 255, 255))), (4, 2, 8))

    def test_frames_that_touch_say_nothing(self):
        self.assertIsNone(gameparts.grid(sheet(self.dir / "a.png", 6, 2, gap=0)))

    def test_a_guessed_grid_is_not_taken_and_his_own_is(self):
        sheet(self.dir / "crab.png", 6, 2)
        e = Fake(folder=self.dir)
        guess = dict(columns=12, rows=1)
        got = self.parts("Cut up the crab sheet and let it walk in the game")[0].cells(e, "res://crab.png", guess)
        self.assertEqual(got[:3], (6, 2, 12))
        got = self.parts("Cut up the crab sheet, twelve across and one row, and let it walk in the game")[0].cells(e, "res://crab.png", guess)
        self.assertEqual(got[:2], (12, 1))
        sheet(self.dir / "solid.png", 6, 2, gap=0)
        with self.assertRaises(Trouble):
            self.parts("Cut up the crab picture and let it walk in the game")[0].cells(e, "res://solid.png", guess)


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
        on = lambda path, scene="res://models/Barrel-1.glb", **s: gameparts.Parts.stands(part, s, scene, path, look)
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

    def test_a_new_job_begins_with_nothing(self):
        pilot = Fake(guest=False, steps=[], goal="x")
        made.of(pilot).note("node", "Crab")
        made.begin(pilot, True)
        self.assertEqual(len(made.of(pilot)), 1)
        made.begin(pilot, False)
        self.assertEqual(len(made.of(pilot)), 0)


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
        spoken.check_copy("the vase into the scene, 2 metres tall. Actually 1.5 metres instead of 2 metres", spoken.parse("export a copy of Vase 1.5 meters tall as glb"))
        third = "Drop the bird from Blender into the zoo scene, half the size. Actually, a third of the Blender size, and a darker bronze"
        for words in ("0.333 times its size", "a third of its size"):
            command = spoken.parse(f"export a dark bronze copy of Bird {words} as glb")
            spoken.check_copy(third, command)
            self.assertAlmostEqual(command["times"], 1 / 3, delta=.001)
        with self.assertRaises(RuntimeError):
            spoken.check_copy(third, spoken.parse("export a copy of Bird 0.4 times its size as glb"))
        r, g, b = spoken.shade("pale sandy")
        self.assertTrue(.95 > r > g > b > .3, (r, g, b))         # and not white
        spoken.check_copy("the teapot into the scene, about a third of a metre tall", spoken.parse("export a copy of Teapot a third of a metre tall as glb"))
        late = spoken.parse("export a copy of Vase 1.5 meters tall in dark green as glb in Props")
        self.assertEqual((late["name"], late["color"], late["value"], late["folder"]), ("Vase", "dark green", 1.5, "Props"))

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
