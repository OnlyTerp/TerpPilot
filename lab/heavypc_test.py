"""Late controls and receipts. No live UI, speech service or model."""
import queue
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import injection_test as desk
import page
import pilot
import proof
import saves
import settled


class Clock:
    now = 100.
    time = staticmethod(time.time)

    def perf_counter(self):
        return self.now

    monotonic = perf_counter

    def sleep(self, seconds):
        self.now += seconds


class Waiting(unittest.TestCase):
    def test_button(self):
        clock = Clock()
        class Button:
            CurrentIsEnabled = property(lambda self: clock.now >= 101.15)
        w = SimpleNamespace(quit=lambda: False)
        with patch.object(page, "time", clock):
            self.assertTrue(page.Page.awake(w, dict(el=Button())))
            self.assertLess(clock.now, 101.2)
            w.quit = lambda: True
            self.assertFalse(page.Page.awake(w, dict(el=Button())))

    def test_native_readiness_tracks_the_original_control(self):
        clock = Clock()
        w = desk.Page(desk.button("Create"))
        w.rows[1]["enabled"] = False
        job = pilot.TerpPilot(desk.Driver(w), desk.Brain([]), None)
        def read():
            if clock.now > 101:
                w.rows = {1: dict(w.rows[1], label="Delete", enabled=True), 2: dict(w.rows[1], id=2, label="Create", enabled=True)}
        w.read = read
        with patch.object(pilot, "time", clock), patch.object(pilot, "wait_for_change", lambda *args: clock.sleep(.1)):
            step = job.ready(desk.click(), w, ("Button", "Create"))
            self.assertEqual(step["id"], 2)
            self.assertLess(clock.now, 101.2)

    def panel(self, delay):
        clock = Clock()
        w = desk.Page(desk.button("Overview"), desk.text(""), desk.text(""))
        job = pilot.TerpPilot(desk.Driver(w), desk.Brain([]), None)
        job.goal, job.window = "Show me the Overview panel.", w
        job.pressed = proof.Press(desk.click(), "Overview", w)
        w.click(w.rows[1])
        w.rows[2] = dict(w.rows[2], label="Overview panel")
        def read():
            w.rows[3] = dict(w.rows[3], label="Processing..." if clock.now < 100 + delay else "")
            return w
        w.read = read
        with patch.object(pilot, "time", clock), patch.object(proof, "time", clock), patch.object(pilot, "wait_for_change", lambda *args: clock.sleep(.1)):
            try:
                self.assertEqual(job.shows(w, [dict(shows="Overview panel")]), [])
            finally:
                self.assertEqual(w.did, ["click Overview"])
                self.assertLess(clock.now, 135)
        self.assertGreaterEqual(clock.now, 100 + delay)

    def test_heading_is_not_completion(self):
        self.panel(20)

    def test_never_finished(self):
        with self.assertRaisesRegex(settled.Unsettled, "still working"):
            self.panel(90)

    def test_repeat_while_in_flight(self):
        w = desk.Page(desk.button("Overview"), desk.text("Processing fee"))
        press = proof.Press(desk.click(), "Overview", w)
        w.rows[2] = dict(w.rows[2], label="Processing...")
        self.assertTrue(press.again(desk.click(), w.rows[1], w))
        w.rows[2] = dict(w.rows[2], label="Processing charge")
        self.assertFalse(press.again(desk.click(), w.rows[1], w))

    def test_local_advice_once_after_repeated_delays(self):
        import app
        session, notes, heard = app.Session.__new__(app.Session), [], []
        session.push = lambda **fields: notes.append(fields["text"])
        session.turn_here = lambda text, *args, **kw: heard.append(text)
        session.room = session.pending = None
        with patch.object(app, "Ears", lambda heard, **kwargs: SimpleNamespace(heard=heard)):
            session.ears = session.new_ears(dict(voice=dict(use="local"), ears=dict(use="auto")))
        class Planner(desk.Brain):
            warmed = "http://localhost"
            reads_ahead = False

            def ask(self, *args, **kwargs):
                super().ask(*args, **kwargs)
                return dict(first=self.first)

        brain = Planner([])
        job = pilot.TerpPilot(desk.Driver(None), brain, None, session.on_step)
        for seconds in (8, 8, 8, .5, 8, 8, 8):
            session.ears.took = seconds
            session.ears.heard("Next", 10, 11)
            brain.first = seconds * 1000
            brain.reads_ahead = len(heard) > 2       # first two were routed, not on this PC
            lines = queue.Queue()
            job.think("Next", lines)
            self.assertEqual(lines.get_nowait()[0], "step")
            self.assertEqual(lines.get_nowait()[0], "end")
            if len(heard) == 5:
                self.assertEqual(len(notes), 1)
                self.assertIn("typing", notes[0])
        self.assertEqual(heard, ["Next"] * 7)
        self.assertEqual(len(notes), 2)
        self.assertIn("typing", notes[0])
        self.assertIn("smaller model", notes[1])

    def test_save_across_outage(self):
        clock = Clock()
        w = desk.Page(desk.button("Save"), desk.text(""))
        with patch.object(saves, "time", clock):
            save = saves.Save("Save", proof.Press(desk.click(), "Save", w), w)
            w.click(w.rows[1])
            def read():
                w.rows[2] = dict(w.rows[2], label="Saving..." if clock.now < 120 else "Saved")
                return w
            w.read = read
            self.assertEqual(save.look(), "yes")
            self.assertGreaterEqual(clock.now, 120 + saves.SURE)
            self.assertEqual(w.did, ["click Save"])


if __name__ == "__main__":
    unittest.main()
