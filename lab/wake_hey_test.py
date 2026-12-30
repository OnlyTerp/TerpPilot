"""A breath after "Hey". The real Wake.waits with stand-in sound and a stand-in for the speech model; what the model makes of it is measured apart."""
import unittest

import numpy as np

import agent_wake_test
import wake
from types import SimpleNamespace


class Hey(agent_wake_test.Proof):
    def setUp(self):
        super().setUp()
        self.s.speakers, self.looks = SimpleNamespace(theirs=lambda *a: False), []
        self.w.hears = self.judge

    def judge(self, sound):
        """Like Phrase.hears: the whole address is the phrase, "Hey" alone may be the start of it, the rest alone is nothing."""
        loud = np.abs(sound.reshape(-1, wake.FRAME)).max(1) > .01
        starts = np.flatnonzero(np.diff(np.concatenate(([0], loud.astype(int)))) == 1)
        self.looks.append((len(starts), int(loud.sum())))
        first = len(starts) and int(np.argmin(np.concatenate((loud[starts[0]:], [False]))))
        if len(starts) == 1:
            return None if first <= 12 else False
        return first <= 12 and int(loud.sum()) - first >= 25      # "use T3 Code" takes most of a second

    def speak(self, hey, pause, rest=60):
        self.looks.clear()
        self.frames(20)
        self.frames(hey, True)
        self.frames(pause)
        self.frames(rest, True)
        self.frames(12)
        woke, self.w.mode = self.w.mode == "said", ""
        self.w.fresh()
        return woke

    def test_pause_after_hey(self):
        for hey in (5, 7, 8, 12):                               # a quick one is a sixth of a second
            for pause in (4, 9, 10, 11, 20, 36, 50):
                with self.subTest(hey=hey, pause=pause):
                    self.assertTrue(self.speak(hey, pause), self.looks)

    def test_long_pause_is_two_breaths(self):
        for hey in (5, 12):
            with self.subTest(hey=hey):
                self.assertFalse(self.speak(hey, wake.HELD + 20))
                self.assertLessEqual(len(self.looks), 2)

    def test_soft_ending_cannot_turn_a_stop_or_no_into_yes(self):
        for early, final, expected in (("Yes.", "Stop.", "Stop."), ("Yes.", "No.", "No."),
                                       ("No.", "Stop.", "Stop."), ("Stop.", "Yes.", "Stop."),
                                       ("No.", "Yes.", "No."), ("Stop.", "", "Stop.")):
            with self.subTest(early=early, final=final):
                w, handed = self.w, []
                w.fresh()
                w.mode, w.first, w.since = "said", False, wake.time.monotonic()
                w.hand = lambda text: handed.append(text)
                self.text = early
                self.frames(12, True)
                self.frames(wake.EARLY)
                self.assertEqual(w.former, early)
                self.text = final
                for _ in range(wake.DONE - wake.EARLY):
                    w.goes_on(np.full(wake.FRAME, .015, dtype=np.float32))
                self.assertEqual(handed, [expected])

    def test_noise_costs_no_look(self):
        for loud in (3, 7):
            self.assertFalse(self.speak(loud, 100, 0))
            self.assertEqual(self.looks, [])

    def test_quiet_end_of_name_before_a_louder_request(self):
        """The voice detector stays on through a soft sound between words. The next word is not another speaker."""
        self.w.talks = lambda frame: float(frame[0] > 0)
        self.w.hears = lambda sound: float(sound.max()) > .075 and np.any(np.isclose(sound, .08))
        for level, count in ((.08, 9), (.006, 14), (.105, 12), (0, wake.REST)):
            for _ in range(count):
                self.w.waits(np.full(wake.FRAME, level, np.float32))
        self.assertEqual(self.w.mode, "said")

    def test_ordinary_talk_is_looked_at_once(self):
        self.assertFalse(self.speak(20, 15, 200))
        self.assertLessEqual(len(self.looks), 2)


if __name__ == "__main__":
    unittest.main(defaultTest=["Hey." + x for x in vars(Hey) if x.startswith("test_")])
