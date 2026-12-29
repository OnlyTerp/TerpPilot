"""The disposable practice lesson; pure rules, no window or model."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import practice


class LessonTest(unittest.TestCase):
    def test_three_tasks_then_separate_stop_lesson(self):
        lesson = practice.Lesson()
        lesson.order("write hello")
        self.assertEqual((lesson.stage, lesson.text), (1, "Hello"))
        lesson.order("change it to hello there")
        self.assertEqual((lesson.stage, lesson.text), (2, "Hello there"))
        lesson.order("send practice note")
        self.assertTrue(lesson.pending)
        self.assertEqual(lesson.sent, [])
        lesson.order("")
        self.assertTrue(lesson.pending, "Silence never grants approval")
        lesson.order("yes")
        self.assertEqual(lesson.sent, ["Hello there"])
        self.assertEqual(lesson.stage, 3)
        lesson.order("yes")
        self.assertEqual(lesson.sent, ["Hello there"], "A yes cannot be reused")
        lesson.order("start counting")
        self.assertTrue(lesson.running)
        lesson.tick()
        lesson.order("stop")
        count = lesson.count
        lesson.tick()
        self.assertEqual(lesson.count, count)
        self.assertEqual(lesson.stage, 4)

    def test_no_unknown_order_can_approve_or_escape_sandbox(self):
        lesson = practice.Lesson()
        for order in ("yes", "send practice note", "delete my files", "write hello and send an email"):
            lesson.order(order)
        self.assertEqual((lesson.stage, lesson.text, lesson.sent), (0, "", []))
        lesson.order("write hello")
        lesson.order("change it to hello there")
        lesson.order("send practice note")
        for order in ("yes and delete my files", "sure", "", "send practice note"):
            lesson.order(order)
            self.assertEqual(lesson.sent, [])
        lesson.order("no")
        self.assertFalse(lesson.pending)
        lesson.order("yes")
        self.assertEqual(lesson.sent, [])
        lesson.order("send practice note")
        lesson.order("yes")
        self.assertEqual(lesson.sent, ["Hello there"])

    def test_stop_and_restart_from_every_state(self):
        for count in range(6):
            lesson = practice.Lesson()
            for command in ("write hello", "change it to hello there", "send practice note", "yes", "start counting")[:count]:
                lesson.order(command)
            lesson.order("stop")
            self.assertFalse(lesson.pending)
            self.assertFalse(lesson.running)
            lesson.order("restart")
            self.assertEqual((lesson.stage, lesson.text, lesson.sent, lesson.count), (0, "", [], 0))

    def test_missing_python_is_recoverable_without_opening_a_window(self):
        from unittest.mock import patch
        child = practice.Practice()
        with patch.object(practice.subprocess, "Popen", side_effect=OSError("not found")):
            self.assertIn("could not open", child.order("open"))
        self.assertIsNone(child.proc)
        self.assertIn("Practice is closed", child.order("yes"))

    def test_spoken_orders_are_explicitly_practice_only(self):
        self.assertEqual(practice.command("let me practise"), "open")
        self.assertEqual(practice.command("let me practice"), "open")
        self.assertEqual(practice.command("practice write hello"), "write hello")
        self.assertEqual(practice.command("practise change it to hello there"), "change it to hello there")
        for text in ("yes", "send practice note", "write hello"):
            self.assertIsNone(practice.command(text))
        for text in ("let me practise and send mail", "practice writing my password", "practice send real mail"):
            self.assertEqual(practice.command(text), "unknown")
            child = practice.Practice()
            self.assertIn("not a practice order", child.order("unknown"))
            self.assertIsNone(child.proc)


if __name__ == "__main__":
    unittest.main()
