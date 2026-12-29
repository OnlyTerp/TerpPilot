"""One synthetic planner turn, no real app, model, network or sound."""
from here import LAB, ROOT
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch
sys.path[:0] = [ROOT, LAB]
sys.dont_write_bytecode = True
import course
import injection_test as rig


class PlanPreview(unittest.TestCase):
    def test_known_long_request_announces_before_first_action(self):
        events = []
        class Window(rig.Page):
            def click(self, row):
                events.append("click")
                super().click(row)
        original = rig.host.Host.say
        def say(host, text, exact=False, of=None):
            events.append(text)
            return original(host, text, exact, of)
        with patch.object(rig.host.Host, "say", say):
            run = rig.Rig(Window(rig.button("Adjust")), [rig.click()], "Update all 12 rows")
        self.assertTrue(run.did, run.reply)
        self.assertIn("let me do it", events[0])
        self.assertEqual(events[1], "click")
        self.assertEqual(len(run.said_aloud), 1)

    def test_short_request_never_announces(self):
        run = rig.Rig(rig.Page(rig.button("Adjust")), [rig.click()], "Adjust this row")
        self.assertEqual(run.said_aloud, [])
        self.assertTrue(run.did, run.reply)

    def test_form_size_and_goal_both_required(self):
        many = SimpleNamespace(rows={i: dict(role="Edit", enabled=True) for i in range(8)})
        few = SimpleNamespace(rows={1: dict(role="Edit", enabled=True)})
        self.assertTrue(course.plan_for("Fill in this form", many))
        self.assertFalse(course.plan_for("Fill in this form", few))
        self.assertFalse(course.plan_for("Read this form", many))
        self.assertFalse(course.plan_for("Write 'update all 12 rows' in the title", many))
        self.assertTrue(course.plan_for("Go through all 40 rows in budget.xlsx and update the status column.", many))
        self.assertTrue(course.plan_for("Complete the entire travel request using the details in my resume.", many))
        self.assertFalse(course.plan_for("Find the cheapest flight to Berlin across 5 pages.", many))

    def test_stopping_during_preview_prevents_action(self):
        def say(host, text, **kwargs):
            host.terppilot.halted = True
        window = rig.Page(rig.button("Adjust"))
        with patch("pilot.pc.news", side_effect=say):
            run = rig.Rig(window, [rig.click()], "Update all 12 rows")
        self.assertEqual(run.reply["status"], "stopped")
        self.assertEqual(window.did, [])


if __name__ == "__main__":
    unittest.main()
