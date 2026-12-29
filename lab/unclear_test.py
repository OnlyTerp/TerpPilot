"""What the speech model is not sure of does not vanish behind a request to an app: a stop counts, and for anything else he is told. The real ears, Session and Agents, with stand-ins for
the speech model, the three programs and the sound.

    python lab/unclear_test.py        no sound, no model, no window. Seconds
"""
import sys, threading, time
from types import SimpleNamespace as Fake
from unittest.mock import patch

import numpy as np

import rightperson_test as R
from recall_test import Talk
import addressed, ears, wake
from parts import now

check = R.check
SAID = "Say that again, please."


class Model:
    """Writes down what it is told to, and says how sure it is of that."""
    many = False

    def __init__(self, said, sure, quiet=.02):
        self.said, self.sure, self.quiet, self.model = said, sure, quiet, Fake(device="cpu")
        ears.keeping(self)

    def encode(self, sound):
        return np.zeros((1, 1000, 4), np.float32)

    def transcribe(self, sound, **k):
        self.encode(sound)
        return [Fake(text=" " + self.said, no_speech_prob=self.quiet, avg_logprob=self.sure, tokens=[1] * 5, end=1.0)], None


def hears(t, written, sure, quiet=.02, loud=22):
    """From the microphone to the session, at the usual pace."""
    s = t.s
    with patch.object(ears, "voices", lambda: lambda frame: float(np.abs(frame).max() > .01)):
        with patch.object(ears.threading, "Thread", lambda **k: Fake(start=lambda: None)):
            e = s.new_ears(dict(now(), voice=dict(use="local")))
        e.names, e.model, e.whose = None, Model(written, sure, quiet), None
        frame = np.full(ears.FRAME, .05, np.float32) * np.where(np.arange(ears.FRAME) % 2, 1, -1).astype(np.float32)
        frames = [0 * frame] * 14 + [frame] * loud + [0 * frame] * 14
        start = time.perf_counter() - len(frames) * ears.FRAME / ears.RATE
        for n, x in enumerate(frames):
            e.sound.put((start + n * ears.FRAME / ears.RATE, x))
        e.sound.put(None)
        s.ears = e
        e.listen()
    e.hears_now = lambda: (False, time.perf_counter())
    assert not e.failed, e.failed


def request(wait=2.5, to="Hermes"):
    t = Talk(wait)
    t.told = []
    real = t.s.speak
    t.s.speak = lambda text, *a, **k: (t.told.append(text), real(text, *a, **k))[1]
    t.logged = []
    log = t.s.log
    t.s.log = lambda kind, **k: (t.logged.append((kind, k)), log(kind, **k))[1]
    t.hear(f"Hey {to}, draft a test plan.")
    t.until(lambda: t.s.active)
    time.sleep(.3)
    return t


for text in ("Cancel that", "Stop", "No, wait"):
    t = request(); hears(t, text, -1.1); t.wait()
    check(not t.sink, f"{text!r}, and the model is not sure of it: Hermes gets nothing", t.seen())

t = request(); hears(t, "PORTUMISAT", -1.4); t.wait()
check(t.told.count(SAID) == 1, "words that nobody can read: he is told, once", (t.told, t.seen()))
check(t.apps_got() == ["hermes"], "  and Hermes gets the request", t.seen())
check(("unclear" in [k for k, _ in t.logged]), "  and it stands in the log", t.logged)

t = request(); hears(t, "Star", -1.2, loud=6); t.wait()
check(t.told.count(SAID) == 1, "a short word, perhaps a stop: he is told as well", (t.told, t.seen()))

t = request(wait=0, to="T3 Code"); hears(t, "Cancer", -1.4); time.sleep(2.2)
check(not t.sink, "the request waits while he is asked to say it again", t.seen())
t.hear("Cancel that."); t.wait()
check(not t.sink, "  and what he says then still counts", t.seen())

t = request(); hears(t, "Cancel that", -1.1, quiet=.8); t.wait()
check(t.apps_got() == ["hermes"] and SAID not in t.told, "nobody spoke, says the model: that is no stop, and nothing is said about it", (t.told, t.seen()))

t = request(); hears(t, "Pause the music", -1.1); t.wait()
check(t.apps_got() == ["hermes"] and t.told.count(SAID) == 1, "a command that it is not sure of is not carried out: he is told", (t.told, t.seen()))

t = Talk(); told = []; t.s.speak = lambda text, *a, **k: told.append(text); hears(t, "PORTUMISAT", -1.4); hears(t, "Cancel that", -1.1)
check(not told, "with no request on its way nothing is said about a noise", told)

for wrote, want in (("Hey Hermes, draft a test plan. Stop. //", "Hey Hermes, draft a test plan. Stop."), ("Look in src/app.py", "Look in src/app.py"), ("Stop.", "Stop.")):
    check(ears.read(Model(wrote, -.2), np.zeros(32000, np.float32)) == want, f"signs that nobody says are not part of his words: {wrote}", ears.read(Model(wrote, -.2), np.zeros(32000, np.float32)))

w = wake.Wake.__new__(wake.Wake)
w.__dict__.update(told="Hey Hermes", judge=Fake(address="hermes"), quiet=3, spare=-.5, s=Fake(brief=lambda: None, push=lambda **k: None))
w.woke()
check(w.spare > 0, "he has just called: the next time it looks again, and is not deaf for half a minute", w.spare)

print(f"{sum(R.good)} of {len(R.good)}", "unclear: all good" if all(R.good) else "unclear: NOT good", flush=True)
R.app.os._exit(not all(R.good))
