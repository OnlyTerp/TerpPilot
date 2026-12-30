"""A breath after "Hey". The real Wake.waits with stand-in sound and a stand-in for the speech model; what the model makes of it is measured apart."""
import unittest
import unittest.mock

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

    def request(self, *parts, texts=lambda n: "Hey Terp, close this window."):
        """What is handed over and after how many frames, for (loudness, frames) behind the phrase. texts: what the model writes in its nth reading."""
        w, handed, reads, n = self.w, [], [0], 0
        w.fresh(); w.talks = lambda frame: float(frame[0] > .001)
        w.kept, w.still, w.top = [np.full(wake.FRAME, .1, np.float32)] * 40, [False] * 40, .1
        w.mode, w.first, w.called, w.address, w.since = "said", True, "Hey Terp", "", wake.time.monotonic()
        w.hand = lambda text: handed.append((n, text))
        def read(*a, **k):
            reads[0] += 1
            return texts(reads[0])
        with unittest.mock.patch.object(wake.ears, "read", read):
            for level, count in parts:
                for _ in range(count):
                    n += 1
                    if not handed:
                        w.goes_on(np.full(wake.FRAME, level, np.float32))
        return handed

    def test_a_shot_now_and_then_does_not_keep_his_request_open(self):
        got = self.request((.1, 20), *[(0, 15), (.09, 2)] * 20)
        self.assertEqual([t for _, t in got], ["Close this window."])
        self.assertLess(got[0][0], 60)

    def test_a_song_far_behind_him_does_not_keep_it_open(self):
        got = self.request((.1, 20), (.035, 400))
        self.assertEqual([t for _, t in got], ["Close this window."])
        self.assertLess(got[0][0], 110)

    def test_he_goes_on_after_a_short_pause(self):
        """More words are more words, however short and soft: only the same ones again are none."""
        got = self.request((.1, 20), (0, 10), (.04, 3), (0, 60), texts=lambda n: "Hey Terp, open it." if n < 2 else "Hey Terp, open it up.")
        self.assertEqual([t for _, t in got], ["Open it up."])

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

    def over_video(self, theirs=False):
        """No pause between the video and him, nor the threefold rise of a close voice over a distant television."""
        w = self.w
        w.talks = lambda frame: 1.
        self.s.speakers = SimpleNamespace(path=(2, None), sounding=wake.time.perf_counter(), theirs=lambda *a: theirs)
        def hear(sound):
            first = int(np.argmax(sound > .06)) // wake.FRAME
            self.looks.append(first)
            return first <= 5 and (sound > .06).sum() >= 16 * wake.FRAME
        w.hears = hear
        for value, frames in ((.04, 43), (.08, 55)):
            for _ in range(frames):
                if not w.mode:
                    w.at = wake.time.perf_counter()
                    w.waits(np.full(wake.FRAME, value, np.float32))
        return w.mode

    def test_voice_begins_in_the_middle_of_the_game(self):
        self.assertEqual(self.over_video(), "said", self.looks)
        self.assertGreater(self.looks[0], 5)
        self.assertLessEqual(np.argmax(np.concatenate(self.w.kept) > .06), 5 * wake.FRAME)

    def test_even_the_second_window_must_not_be_the_video(self):
        self.assertFalse(self.over_video(True))
        self.assertEqual(self.looks, [])

    def test_one_extra_look_goes_to_the_new_voice_not_the_leading_game(self):
        # His first syllable is in the *second* window. The processor has time for only one extra look.
        w = self.w
        self.s.speakers = SimpleNamespace(path=(1, None), sounding=w.at, theirs=lambda *a: False)
        w.talks = lambda frame: 1.
        w.hears = wake.Wake.hears.__get__(w)
        def hear(sound):
            self.looks.append(len(sound))
            return (sound > .06).sum() >= 16 * wake.FRAME and np.any(sound[:6 * wake.FRAME] > .06)
        w.judge = SimpleNamespace(model=self.s.ears.model, phrase=w.told, code=wake.tongue.code, hears=hear, address="")
        with unittest.mock.patch.object(wake.ears, "own", return_value=self.s.ears.model), \
                unittest.mock.patch.object(wake.time, "process_time", side_effect=[0., .3, .4, .7]):
            for value, frames in ((.04, 64), (.08, 60)):
                for _ in range(frames):
                    if not w.mode:
                        w.waits(np.full(wake.FRAME, value, np.float32))
        self.assertEqual(w.mode, "said")
        self.assertEqual(len(self.looks), 2)

    def test_continuous_playback_cannot_spend_a_core_rechecking(self):
        w = self.w
        self.s.speakers = SimpleNamespace(path=(1, None), sounding=w.at, theirs=lambda *a: False)
        w.hears = wake.Wake.hears.__get__(w)
        w.judge = SimpleNamespace(model=self.s.ears.model, phrase=w.told, code=wake.tongue.code,
                                  hears=lambda sound: self.looks.append(len(sound)) or False)
        with unittest.mock.patch.object(wake.ears, "own", return_value=self.s.ears.model), \
                unittest.mock.patch.object(wake.time, "process_time", side_effect=[0., .3, .4, .7, .8, 1.1]):
            frame = np.full(wake.FRAME, .04, np.float32)
            for breath in range(2):
                w.fresh()
                w.talks = lambda frame: 1.
                for _ in range(300):
                    w.waits(frame)
        self.assertEqual(len(self.looks), 3)  # two first looks and one overlap, even across a reset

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

    def test_hermes_needs_a_greeting_or_words_like_the_address(self):
        p = wake.Phrase.__new__(wake.Phrase)
        p.slow, p.wide = True, 1000
        p.fits = lambda *a: ("hermes", "Hey Hermes", -6.)
        for said, want in (("integrate the changes", ""), ("Hey, homies", "hermes"), ("Pay Hermes", "hermes")):
            with self.subTest(said):
                self.assertEqual(p.named(None, None, said), want)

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
