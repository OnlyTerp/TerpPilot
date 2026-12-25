"""How much sound the speech model is given for a phrase: his words and some silence, not thirty seconds of filling, and no more threads than cores. No model and no microphone.    python lab/filling_test.py"""
from here import ROOT
import sys; sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
from types import SimpleNamespace as Fake
import ears, likely, wake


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


class Net:
    """As ctranslate2 does it: more frames than it was given are an error, and one of its frames is two of these."""
    def align(self, sound, start, texts, frames):
        if frames[0] > 2 * sound.shape[1]: raise ValueError(f"Invalid num_frames value ({frames[0]}): expected at most {2 * sound.shape[1]}")
        return [Fake(text_token_probs=[.9], alignments=[(0, 0)])]


for wide, room in ((3000, 1000), (3000, 3000), (500, 500)):        # the start phrase with a graphics card, with a model that is left alone, and without a card
    p = wake.Phrase.__new__(wake.Phrase); p.wide, p.model, p.tokens = wide, Fake(model=Net()), Fake(sot_sequence=[], encode=lambda t: [1])
    j = likely.Judge.__new__(likely.Judge); j.net, j.tokens, j.last = Net(), p.tokens, Fake(sound=np.zeros((1, room // 2, 8)))
    for name, ask in (("start phrase", lambda: p.weigh(j.last.sound, "Hey Terp")), ("names", lambda: j.weigh(["one"])), ("times", lambda: j.times(["one"], 28.0))):
        try: ask()
        except ValueError as e: bad.append(f"{name}, {wide} wide and {room} given: {e}")
was = ears.os.cpu_count
for cores, want in ((2, 2), (4, 4), (6, 6), (16, 6), (None, 6)):
    ears.os.cpu_count = lambda: cores; ears.hands_free() == want or bad.append(f"{cores} cores: {ears.hands_free()} threads, not {want}")
ears.os.cpu_count = was
for b in bad: print("WRONG", b)
print("good" if not bad else "not good"); sys.exit(bool(bad))
