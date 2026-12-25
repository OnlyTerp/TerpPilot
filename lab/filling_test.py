"""How much sound the speech model is given for a phrase: his words and some silence, not thirty seconds of filling. No model and no microphone.    python lab/filling_test.py"""
from here import ROOT
import sys; sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import ears


class Model:
    """Only remembers how much it was given."""
    def __init__(self): self.given = []
    def encode(self, features): self.given.append(features.shape[-1]); self.last = features; return features


def phrase(seconds): f = np.zeros((80, 3000), np.float32); f[:, :int(100 * seconds)] = -1.5; f[:, 50:60] = 0; return f          # a stretch of zeros inside is no end


bad = []
m = Model(); ears.brisk(m)
for seconds, most in ((.6, 1000), (2, 1000), (7.9, 1000), (9, 1100), (14, 1600), (27.9, 3000), (30, 3000)):
    f = phrase(seconds); m.encode(f); got = m.given[-1]
    if got != most or not np.array_equal(m.last, f[:, :got]) or f[:, got:].any(): bad.append(f"{seconds} s: given {got}, not {most}")
m.encode(np.zeros((80, 3000), np.float32)); m.given[-1] == 1000 or bad.append("nothing at all was said")
for odd in (np.zeros((80, 500), np.float32), np.zeros((1, 80, 3000), np.float32)):         # the start phrase cuts it by itself, and several at once are left alone
    m.encode(odd); m.given[-1] == odd.shape[-1] or bad.append(f"{odd.shape} was cut")
for b in bad: print("WRONG", b)
print("good" if not bad else "not good"); sys.exit(bool(bad))
