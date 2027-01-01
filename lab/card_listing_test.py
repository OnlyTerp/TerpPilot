"""Windows screen data at the model boundary. Synthetic rows, picture, driver and model."""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import page
import pilot

CARD = "4111 1111 1111 1111"
ORDER = "4111 1111 1111 1112"


class CardListing(unittest.TestCase):
    def setUp(self):
        self.asked, self.actions = [], []

        def call(tool, **args):
            self.actions.append((tool, args))
            return dict(ok=True, ms=1, text="", data={})

        self.hands = SimpleNamespace(call=call)

    def window(self, value="", label="Details", text="", web=False):
        w = (page.Page if web else pilot.Window)(self.hands, 1, 0)
        w.title, w.options, w.snapshot = "Order desk", {}, "snap"
        w.rows = {7: dict(role="Edit", label="Reference", value=value, enabled=True),
                  23: dict(role="Button", label=label, enabled=True)}
        w.labels = [text] if text else []
        w.text = "\n".join([value, label, text])
        if web:
            w.body = [dict(id=12, role="Text", label=text, value="", focused=False, at=(0, 0, 100, 20))]
            w.rows = {}
        w.read = w.recent = lambda: w
        w.known = lambda: []
        return w

    def ask(self, w, goal="Describe this order", step=None):
        def ask(prompt, feed, picture=None):
            self.asked.append((prompt, picture))
            feed((json.dumps(step) if step and len(self.asked) == 1 else '{"do":"fail","say":"stop"}') + "\n")
            return dict(text="", final="")

        brain = SimpleNamespace(long=10**9, sees=True, ask=ask)
        with patch.object(pilot.native, "press", return_value=False):
            pilot.TerpPilot(self.hands, brain, lambda *a: False).run(goal, w, turns=2)
        return self.asked[0]

    def test_row_value(self):
        w = self.window(value=CARD)
        prompt, _ = self.ask(w)
        self.assertNotIn(CARD, prompt)
        self.assertIn("****1111", prompt)
        self.assertEqual(w.rows[7]["value"], CARD)

    def test_page_text(self):
        prompt, _ = self.ask(self.window(text="Paid with 5555-5555-5555-4444", web=True))
        self.assertNotIn("5555-5555-5555-4444", prompt)
        self.assertIn("Paid with ****4444", prompt)

    def test_order_number(self):
        prompt, _ = self.ask(self.window(value=ORDER))
        self.assertIn(ORDER, prompt)

    def test_picture(self):
        for value, expected in ((ORDER, "pixels"), (CARD, None)):
            with self.subTest(value=value):
                self.asked.clear()
                w = self.window(value=value)
                w.eyes, w.see, w.blind = True, lambda: True, True
                w.painted = {1010: dict(role="Text", label="Receipt")}
                w.sight = SimpleNamespace(reads=1, drawn=lambda rows: "pixels", told=lambda rows: None)
                self.assertEqual(self.ask(w)[1], expected)

    def test_dictated_number(self):
        prompt, _ = self.ask(self.window(text="Previous: " + CARD), "Type " + CARD, dict(do="type", text=CARD))
        self.assertIn("Type " + CARD, prompt)
        self.assertIn("Previous: ****1111", prompt)
        self.assertEqual([args["text"] for tool, args in self.actions if tool == "type_text"], [CARD])

    def test_row_id_and_press(self):
        w = self.window(label="Details 4111111111111111")
        prompt, _ = self.ask(w, "Press Details", dict(do="click", id=23))
        self.assertNotIn("4111111111111111", prompt)
        self.assertIn('"id":23,"role":"Button","name":"Details ****1111"', prompt)
        self.assertEqual(w.rows[23]["label"], "Details 4111111111111111")
        self.assertEqual([args["element_token"] for tool, args in self.actions if tool == "click"], ["snap:23"])


if __name__ == "__main__":
    unittest.main()
