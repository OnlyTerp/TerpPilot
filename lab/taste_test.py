"""What he says about the thing that was just made: which property, how much, and only that thing. And his wishes about the answer."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as Fake

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import made
import taste

SAID = {
    "hm, that looks way too big, honestly": ("size", .5), "That's too big.": ("size", 2 / 3), "it's a bit too big": ("size", .85), "that looks too small": ("size", 1.5), "It is way too tiny": ("size", 2),
    "okay, that's a little too tall though": ("size", .85), "that looks much too huge": ("size", .5), "this one is slightly too small": ("size", 1 / .85), "it still looks too big": ("size", 2 / 3), "ugh, that came out way too large": ("size", .5),
    "still a bit too big": ("size", .85), "way too big": ("size", .5), "Too small.": ("size", 1.5), "that's too loud": ("loudness", -6), "it sounds way too loud": ("loudness", -12), "that's a bit too loud, honestly": ("loudness", -3), "it's too quiet": ("loudness", 6), "hmm it is a tad too quiet": ("loudness", 3), "that sounds much too quiet": ("loudness", 12),
    "that's too dark": ("light", 1.5), "it looks way too dark": ("light", 2), "that is a bit too bright": ("light", .85), "it's too bright now": ("light", 2 / 3), "it seems a little too dim": ("light", 1 / .85),
    "it plays too fast": ("speed", 2 / 3), "that runs way too fast": ("speed", .5), "it's a bit too slow": ("speed", 1 / .85), "that goes too slow": ("speed", 1.5), "it moves way too slow I think": ("speed", 2),
    "it's too far left": ("place", "right"), "that sits too far right": ("place", "left"), "it's a bit too high": ("place", "down"), "that stands too low": ("place", "up")}
OTHER = ["is that too big", "that is too big to read", "this file is too big", "my mum is too loud", "the game is too fast for him", "too much", "that's not too big", "it's too late", "that's too expensive", "it was too big yesterday, now it is fine",
         "make it bigger", "tell Tom it's too loud", "that's too big a risk", "it's too bright outside", "write that it is too dark"]


class Remarks(unittest.TestCase):
    def test_what_and_how_much(self):
        for text, (what, much) in SAID.items():
            with self.subTest(text=text):
                t = taste.said(text)
                self.assertEqual(t and t.what, what)
                self.assertAlmostEqual(t.way if what == "place" else t.decibels if what == "loudness" else t.times, much, delta=.01) if what != "place" else self.assertEqual(t.way, much)

    def test_what_is_no_such_remark(self):
        for text in OTHER:
            with self.subTest(text=text):
                self.assertIsNone(taste.said(text))

    def job(self, *steps, last=None):
        pilot = Fake(guest=None, steps=list(steps), goal="")
        made.of(pilot).last = last
        made.over(pilot)
        pilot.steps = []
        return pilot

    def test_only_the_thing_that_was_made_last(self):
        godot, blender, word = (Fake(app=x) for x in ("Godot_v4.5.exe", "blender.exe", "winword.exe"))
        sound = self.job(dict(do="engine", act="when"), dict(do="engine", act="save"), last=("Hero/Boing", "AudioStreamPlayer"))
        self.assertEqual(taste.step(made.before(sound), "that's way too loud", godot), dict(do="engine", act="set", on="Hero/Boing", of="volume_db", plus=-12))
        self.assertIsNone(taste.step(made.before(sound), "that's way too bright", godot))        # a sound has no light: the brain is told what he means
        self.assertIsNone(taste.step(made.before(sound), "that's way too loud", word))
        prop = self.job(dict(do="blender", words="make this matte red"))
        self.assertEqual(taste.step(made.before(prop), "that looks way too big", blender)["words"], "scale this by 0.5")
        gone = self.job(dict(do="blender", words="make this matte red"), dict(do="set", value="x"))          # something else was done since
        self.assertIsNone(taste.step(made.before(gone), "that looks way too big", blender))
        self.assertIsNone(taste.step(made.before(Fake(guest=None, steps=[])), "that looks way too big", blender))

    def test_a_question_between_leaves_it(self):
        pilot = self.job(dict(do="engine", act="add"), last=("Props/Barrel", "Node3D"))
        pilot.steps = [dict(do="sys", act="find")]
        made.over(pilot)
        self.assertEqual(made.before(pilot).node, "Props/Barrel")

    def test_the_brain_hears_what_that_is(self):
        pilot = self.job(dict(do="slides", act="picture", came="Put the logo on slide 2, 300 wide"))
        made.begin(pilot, False)
        pilot.goal = "that's way too big"
        self.assertRegex(made.told(pilot), "Put the logo on slide 2.*50 percent.*Do not ask")
        pilot.goal = "what is on slide 2"
        self.assertEqual(made.told(pilot), "")


class Answers(unittest.TestCase):
    def test_no_file_names(self):
        said = "Saved Sword-1.glb in TerpPilot Exports. The hero.tscn is saved."
        self.assertEqual(taste.answered("Put the sword in, and don't name the file", said), "Saved it in TerpPilot Exports. The file is saved.")
        self.assertEqual(taste.answered("Put the sword in", said), said)
        self.assertEqual(taste.answered("Don't name the file rock.png, call it stone.png", "Version 4.5.1 is 1.5 metres."), "Version 4.5.1 is 1.5 metres.")

    def test_short_but_never_without_what_went_wrong(self):
        said = "The sword is 1.5 metres tall in the scene. It is saved. I could not check the colour."
        self.assertEqual(taste.answered("Put the sword in, keep it short", said), "The sword is 1.5 metres tall in the scene. I could not check the colour.")
        self.assertEqual(taste.answered("Write Tom a mail and keep it short", said), said)


if __name__ == "__main__":
    unittest.main()
