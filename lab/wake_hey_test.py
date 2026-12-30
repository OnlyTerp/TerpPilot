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


class Written(unittest.TestCase):
    """The phrase was said and the model wrote a word that it knows, or a name that sounds like it was said. What small.en gave for recordings: how likely "Hey Terp" and
    the written words are for the sound, and what each of them is worth without any."""
    WAS = (("Hater, compare this price", "Hater,", -8.6, -1.7, -27.9, -19.8), ("Hater, rename this file.", "Hater,", -14.8, -2.9, -27.8, -19.7), ("Ater, write down.", "Ater,", -13.0, -3.1, -27.8, -22.3),
           ("Hey, Kurt, send the invoice.", "Hey, Kurt,", -10.2, -2.6, -27.8, -21.3), ("Okay, turn the volume down.", "Okay, turn", -7.9, -1.5, -25.8, -13.5))
    WAS_NOT = (("Hey Trip, play dead!", "Hey Trip,", -9.4, -2.1, -27.8, -24.0), ("Hey Turk, set up the tent.", "Hey Turk,", -9.6, -.8, -27.8, -23.7), ("Hey there, long time no see.", "Hey there,", -15.7, -1.1, -27.8, -13.4),
               ("Hey Kurt, send the invoice to Karen", "Hey Kurt,", -15.2, -.8, -27.8, -21.4), ("Haters are going to hate.", "Haters", -24.7, -.8, -25.8, -16.9))

    def hears(self, text, heard, fits, beside, silent, silent_heard, large=False):
        import re
        import likely
        p = wake.Phrase.__new__(wake.Phrase)
        p.large, p.model, p.phrase, p.wide, p.names, p.starts = large, SimpleNamespace(many=False), "Hey Terp", 3000, likely.Sounds(["Hey Terp"]), likely.Sounds(["Hey"])
        bare = lambda t: re.sub(r"\W+", " ", t).strip()
        p.writes, p.named = lambda *a: ("sound", text), lambda *a: ""
        p.weigh = lambda taken, t: fits if bare(t) == "Hey Terp" else beside if bare(t) == bare(heard) else -40
        p.silent = lambda t: silent if bare(t) == "Hey Terp" else silent_heard
        return p.hears(np.zeros(16000, np.float32))

    def test_his_phrase_written_as_another_word(self):
        for row in self.WAS:
            with self.subTest(row[0]):
                self.assertTrue(self.hears(*row))

    def test_another_name_that_was_said(self):
        for row in self.WAS_NOT:
            with self.subTest(row[0]):
                self.assertFalse(self.hears(*row))

    def test_large_model(self):
        """What distil-large-v3 gave."""
        self.assertTrue(self.hears("Hey, Curr, send the invoice.", "Hey, Curr,", -13.2, -3.0, -37.0, -17.8, True))
        self.assertFalse(self.hears("Hey, Trip, play Dad!", "Hey, Trip,", -11.2, -1.7, -37.0, -22.7, True))

    def test_what_he_wants_is_read_behind_the_phrase(self):
        """"Hey, Kurt, send the invoice" is what the model writes once more when it reads all of it."""
        w = wake.Wake.__new__(wake.Wake); w.s = SimpleNamespace(ears=SimpleNamespace(model=None), names=None); w.fresh()
        w.mode, w.first, w.called, w.kept, w.still = "said", True, "Hey Terp", [np.zeros(wake.FRAME, np.float32)] * 60, [False] * 60
        asked = []; w.judge = SimpleNamespace(rest=lambda sound: asked.append(1) or "Hey Terp, send the invoice.")
        read, wake.ears.read = wake.ears.read, lambda *a, **k: said
        try:
            for said, want, times in (("Hey, Kurt, send the invoice.", "Hey Terp, send the invoice.", 1), ("", "Hey Terp, send the invoice.", 1), ("Hey Turb, send it.", "Hey Turb, send it.", 0), ("Hater, send it.", "Hater, send it.", 0), ("Hey, TerpType hello.", "Hey, Terp Type hello.", 0), ("Hey Terps, look.", "Hey Terps, look.", 0)):
                with self.subTest(said):
                    asked.clear(); self.assertEqual((w.heard(), len(asked)), (want, times))
        finally:
            wake.ears.read = read


if __name__ == "__main__":
    unittest.main(defaultTest=["Hey." + x for x in vars(Hey) if x.startswith("test_")] + ["Written"])
