"""The voice of this PC keeps the first word when it talks fast. No model, no sound: only what it is given to say.

    python lab/fast_voice_test.py
"""
import sys, unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import speech


class FastVoice(unittest.TestCase):
    def said(self, speed):
        given = []
        voice = speech.Kokoro.__new__(speech.Kokoro)
        voice.speed, voice.name = speed, "af_heart"
        voice.made = SimpleNamespace(create=lambda text, **how: given.append(text) or (np.zeros(10, np.float32), 24000))
        voice.sound("The report is saved.")
        return given[0]

    def test_fast_it_gets_something_to_swallow_before_the_first_word(self):
        for speed in (1.5, 1.75, 2.0):
            self.assertRegex(self.said(speed), r"^\W+The report is saved\.$")

    def test_at_ordinary_speeds_the_text_stays_as_it_is(self):
        for speed in (.5, 1.0, 1.25, 1.4):
            self.assertEqual(self.said(speed), "The report is saved.")


if __name__ == "__main__":
    unittest.main()
