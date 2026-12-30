"""A stand-in for the speech model that says how sure it is, for unclear_test.py and unclear_stop_test.py."""
from types import SimpleNamespace as Fake

import numpy as np

import ears


class Model:
    """Writes down what it is told to, and says how sure it is of that."""
    many = False

    def __init__(self, said, sure, quiet=.02, fits=None):
        """fits: how well other words fit the sound, for likely.Judge.weigh()."""
        if fits is not None:
            self.judge = Fake(weigh=lambda words: (fits.get(" ".join(words), -20.0), []), slow=False)
        self.said, self.sure, self.quiet, self.model = said, sure, quiet, Fake(device="cpu")
        ears.keeping(self)

    def encode(self, sound):
        return np.zeros((1, 1000, 4), np.float32)

    def transcribe(self, sound, **k):
        self.encode(sound)
        return [Fake(text=" " + self.said, no_speech_prob=self.quiet, avg_logprob=self.sure, tokens=[1] * 5, end=1.0)], None
