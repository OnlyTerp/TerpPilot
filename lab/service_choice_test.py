"""Active call: a timer holding an older utterance must not answer a new choice."""
import sys
import threading
import unittest
from unittest.mock import patch

from queued_choice_test import Check, Complete


class Whole(Check):
    def heard(self, text):
        s = self.service(text)
        with patch.object(threading, "Timer") as timer:
            s.here(text, s.ear - 1, s.ear)
            s.on_voice("handoff", dict(text=text, talk=[("user", text)]))
            self.assertTrue(s.jobs.empty())
            _, callback, args = timer.call_args.args
            self.assertEqual(callback, s.whole)
            return lambda: callback(*args)

    def replaced(self, during):
        ad, s = self.apps["t3"], self.s
        ad.workspaces.append(dict(ad.workspaces[0], id="b", title="Moon"))
        self.enqueue("typed", "Hey use T3 Code and check the old build")
        with self.assertRaises(Complete):
            s.carry_out()
        self.assertIn("2: Moon", self.h.spoken[-1])
        fire = self.heard("second one")
        self.enqueue("typed", "Hey use T3 Code and check the new build")
        self.assertEqual(s.jobs.qsize(), 1)
        ad.workspaces.reverse()
        get = s.jobs.get

        def dequeue():
            job = get()
            if during:
                # After get(), but before carry_out marks the typed job active.
                fire()
            return job

        with patch.object(s.jobs, "get", side_effect=dequeue), self.assertRaises(Complete):
            s.carry_out()
        self.assertIn("2: Beacon", self.h.spoken[-1])
        if not during:
            fire()
        self.assertEqual(s.jobs.qsize(), 1)
        self.assertEqual(s.jobs.queue[0][1::2], ("second one", "whole"))
        with self.assertRaises(Complete):
            s.carry_out()
        self.assertEqual(self.sink, [])
        self.assertTrue(self.a.direct_pending())
        self.assertIn("before I asked", self.h.spoken[-1])
        self.heard("first one")()
        self.assertEqual(s.jobs.qsize(), 1)
        with self.assertRaises(Complete):
            s.carry_out()
        self.assertEqual(self.sink, [("t3", "b", "check the new build")])
        self.assertFalse(self.a.direct_pending())
        s.terppilot.run.assert_not_called()
        s.desktop.current.assert_not_called()

    def test_before_replacement(self):
        self.replaced(during=True)

    def test_after_replacement(self):
        self.replaced(during=False)


if __name__ == "__main__":
    suite = unittest.TestSuite(Whole(k) for k in vars(Whole) if k.startswith("test_"))
    sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())
