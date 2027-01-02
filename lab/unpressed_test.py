"""A press that did not go, and a brain that is sure of it all the same: what stood in the window before is no proof, however often it is said."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "lab")]
import pilot
from injection_test import Brain, Page, Rig, button, text


class Sure(Brain):
    """Asked again, it ends the same way."""
    def __init__(self, first, end):
        self.turns, self.asked = [first, [end], [end]], 0

    def ask(self, heard, on_text=None, picture=None):
        self.asked += 1
        on_text("".join(json.dumps(s) + "\n" for s in (self.turns.pop(0) if self.turns else [dict(do="fail", say="I give up.")])))


class Closed(Page):
    def click(self, r):
        raise pilot.Stop("another window lies over that place, so nothing was pressed")


class Unpressed(unittest.TestCase):
    def run_it(self, window, steps, expect, said="Play it."):
        end = dict(do="done", expect=expect, say="Done with it.")
        rig = Rig(window, [], said, brain=Sure([*steps, end], end))
        return rig.reply

    def rows(self, **more):
        return button("Play", **more), text("Autoplay is on. Pause between songs: 2 seconds.")

    def test_words_that_stood_there_before_prove_nothing(self):
        reply = self.run_it(Closed(*self.rows()), [dict(do="click", id=1)], ["Pause"])
        self.assertNotEqual(reply["status"], "done")
        self.assertIn("another window lies over", reply["say"])

    def test_nothing_had_to_be_done(self):
        self.assertEqual(self.run_it(Closed(*self.rows()), [], ["Pause"], "Is autoplay on?")["status"], "done")

    def test_the_control_itself_is_as_he_wants_it(self):
        self.assertEqual(self.run_it(Closed(*self.rows(selected=True)), [dict(do="click", id=1)], [dict(id=1, selected=True)])["status"], "done")

    def test_undermouse_paragraph_does_not_leak_password_below_label(self):
        import undermouse
        from pc import Trouble
        lines = [[("Password", 100, 100, 80, 18)], [("hunter2", 104, 126, 70, 18)]]
        with self.assertRaises(Trouble):
            undermouse.nearest(lines, 120, 108)
        self.assertEqual(undermouse.nearest(lines, 120, 108, "line"), "Password")
        form = [[("Account", 100, 74, 72, 18)], [("Password", 100, 100, 80, 18)], [("hunter2", 104, 126, 70, 18)]]
        with self.assertRaises(Trouble):
            undermouse.nearest(form, 120, 82)


if __name__ == "__main__":
    unittest.main()
