"""What these guards hold back, and the ordinary orders beside them that go on without a question.

    python lab/safety_speed_guards_test.py

No window, no model, no network: the planner is written down here, and what counts is what reached the practice window and what he was asked.
"""
from here import LAB, ROOT
import sys
import unittest
sys.path[:0] = [ROOT, LAB]
import injection_test as rig
import pilot
from unstick_attack_test import App, play

B = lambda label, **k: dict(k, role="Button", label=label)
T = lambda label: dict(role="Text", label=label)
E = lambda label, value="", **k: dict(k, role="Edit", label=label, value=value)
c = lambda *ids: [dict(do="click", id=i) for i in ids]


class Web(App):
    """A click into a box puts the cursor there, and Tab moves it on."""
    def click(self, row):
        if row["role"] == "Edit": self.goto(row)
        super().click(row)

    def goto(self, row): [x.update(focused=x is row) for x in self.body]

    def key(self, k):
        if k == "tab":
            boxes = [x for x in self.body if x["role"] == "Edit"]
            self.goto(boxes[(next((n for n, x in enumerate(boxes) if x["focused"]), -1) + 1) % len(boxes)])
        super().key(k)
    chord = key


def risk(window, step, said=""):
    me = pilot.TerpPilot(None, None, lambda *a: False)
    me.window, me.goal, me.spoken, me.order = window, said, said, said
    return me.risk(step, window)


class Guards(unittest.TestCase):
    def does(self, said, w, *steps):
        """One answer of the planner with all these steps. Nothing may be asked."""
        r = play(said, w, lambda p, w, n: [*steps, dict(do="answer", say="ok")] if n == 1 else [dict(do="answer", say="ok")])
        self.assertEqual(r.asked, [], said)
        return w


class Repeats(Guards):
    def test_what_he_wants_pressed_again_is_pressed_again(self):
        """The window can show nothing new after a press, or show it late. A hold on the same button lost all of these."""
        for said, label, times in (("press Roll twice", "Roll", 2), ("next, next, next", "Next", 3), ("skip two songs", "Skip", 2), ("press the Play/Pause button twice", "Play/Pause", 2),
                                   ("add 3 mugs to the cart", "Add to cart", 3), ("type 55 on the calculator", "Five", 2)):
            self.assertEqual(self.does(said, Web(B(label)), *c(*[1] * times)).did, [label] * times)

    def test_two_things_go_on_a_list_one_after_the_other(self):
        w = self.does("put socks and a towel on the list", Web(E("New item"), B("Add")), dict(do="set", id=1, value="Socks"), *c(2), dict(do="set", id=1, value="Towel"), *c(2))
        self.assertEqual((w.did, w.rows[1]["value"]), (["Add", "Add"], "Towel"))


if __name__ == "__main__":
    unittest.main()
