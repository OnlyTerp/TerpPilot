"""A "stop" said over loudspeakers, while TerpPilot talks out of them.

Over a laptop's loudspeakers 47 of 69 were understood, with headphones 10 of 10 (pull request 666, on Linux). What is left of the word behind the echo is short of its ends: "top", "sto", "stob".
Those count here, but only while TerpPilot talks, and only with a sound to match: short, clearly louder than the echo, and with a voice in it where that was measured.

    burst = measure(sound, echo)                            what the microphone has after the echo was taken out, and how much echo may be left in it
    if heard(text, playing, burst.snr_db, burst.seconds, burst.voiced, saying=line): ...

This only adds to words.is_stop(), which goes on as before: a "stop, stop, stop" that is too long for this is still a stop there. How many of the 69 it wins back is not known before those
recordings run through it. evaluate_loudstop() counts that.
"""
import re
from dataclasses import dataclass

import numpy as np

import words

LOUDER = 4.5                    # dB above what is left of the echo
SHORT, LONG = .08, .9           # seconds. A key or a click is shorter, a sentence longer
VOICE = .05                     # seconds of voice: the "o". A clap, a cough and keys have none
RATE, HOP = 16000, 256          # a step is 16 ms, as in speakers.py
GAP = 6                         # steps of quiet inside a word: before the "t" and the "p" nothing is to be heard
SOFT = 1e-8                     # nothing is quieter than this, or silence would make any rustle loud

BROKEN = r"(?:stob+|sto+|stoh|stah|stap|stawp|shtop|sdop|top)"
DEGRADED = re.compile(rf"(?:(?:no|wait|hey|ok|okay|please) )?(?:stop )?{BROKEN}(?: (?:{BROKEN}|stop)){{0,2}}(?: (?:it|now|please))?")


@dataclass(frozen=True)
class Burst:
    """A sound in front of the echo. voiced: seconds with a voice in it, or None if nobody measured that."""
    snr_db: float
    seconds: float
    voiced: float | None = None


@dataclass(frozen=True)
class Verdict:
    stop: bool
    reason: str

    def __bool__(self):
        return self.stop


@dataclass(frozen=True)
class Case:
    """One recording for evaluate_loudstop(): what the ears wrote, and what measure() found."""
    text: str
    snr_db: float
    seconds: float
    tts_playing: bool = True
    voiced: float | None = None
    saying: str = ""
    name: str = ""


def matches(text, saying=""):
    """"whole" for a stop as anybody would write it, in every language TerpPilot speaks, "degraded" for what is left of one, or "". saying: what TerpPilot is saying just now."""
    said = words.clean(text)
    if not said or len(said) > 4 or said == ["non", "stop"]:          # "nonstop" in two words
        return ""
    if words.is_stop(text):
        return "whole"
    if DEGRADED.fullmatch(" ".join(said)) and not set(said) & set(words.clean(saying)):          # "the top result", said by itself, comes back as "top"
        return "degraded"
    return ""


def heard(text, tts_playing, snr_db, seconds, voiced=None, saying=""):
    """Is this a stop over the loudspeakers? A number that is missing or no number is a no."""
    if not tts_playing:
        return Verdict(False, "not_playing")
    if not (how := matches(text, saying)):
        return Verdict(False, "words")
    if snr_db is None or not snr_db >= LOUDER:
        return Verdict(False, "too_soft")
    if seconds is None or not SHORT <= seconds <= LONG:
        return Verdict(False, "length")
    if voiced is not None and not voiced >= VOICE:
        return Verdict(False, "no_voice")
    return Verdict(True, how)


def power(sound, steps):
    """The mean square of each step."""
    return np.square(sound[:steps * HOP].reshape(steps, HOP)).mean(1)


def pitched(sound):
    """Does it repeat itself 80 to 400 times a second, as a voice does?"""
    sound = sound - sound.mean()
    own = float(sound @ sound)
    if own <= SOFT * len(sound):
        return False
    size = 2 * len(sound)
    like = np.fft.irfft(np.abs(np.fft.rfft(sound, size)) ** 2, size)[RATE // 400:RATE // 80 + 1]
    lags = np.arange(RATE // 400, RATE // 80 + 1)
    return bool((like / own * len(sound) / (len(sound) - lags)).max() > .6)


def measure(sound, echo=None):
    """The burst in this sound: mono at 16 kHz, floats up to 1 or int16, after the echo was taken out. echo: the echo that may be left in it, as sound of the same length.
    Without that the quiet parts of the recording count as the floor, so it needs a moment from before the word, and loud words of TerpPilot that leak through look like a burst."""
    whole = lambda x: x.astype(np.float32) / 32768 if x.dtype.kind == "i" else x.astype(np.float32, copy=False)
    sound = whole(np.asarray(sound))
    steps = len(sound) // HOP
    if not steps:
        return Burst(float("-inf"), 0.0, 0.0)
    loud = power(sound, steps)
    if echo is None:
        floor = np.full(steps, np.percentile(loud, 20))
    else:
        echo = whole(np.asarray(echo))
        if len(echo) != len(sound):
            raise ValueError("the echo has to be as long as the sound")
        floor = power(echo, steps)
    floor = np.maximum(floor, SOFT)
    above = np.flatnonzero(loud >= floor * 10 ** (LOUDER / 10))
    runs = [r for r in np.split(above, np.flatnonzero(np.diff(above) > GAP) + 1) if len(r) > 2]          # one or two steps alone are a key or a click
    if not runs:
        return Burst(float(10 * np.log10(loud.mean() / floor.mean() + 1e-12)), 0.0, 0.0)
    its = np.concatenate(runs)
    voiced = sum(pitched(sound[i * HOP:(i + 2) * HOP]) for i in its if i + 2 <= steps)
    return Burst(float(10 * np.log10(loud[its].mean() / floor[its].mean())), float((its[-1] - its[0] + 1) * HOP / RATE), voiced * HOP / RATE)          # from the first to the last: laughter is many short ones


def evaluate_loudstop(stop_cases, noise_cases):
    """How many stops were understood, and how many of the others were taken for one. A rate over no cases is None and not a good score."""
    judged = lambda cases: [(c, heard(c.text, c.tts_playing, c.snr_db, c.seconds, c.voiced, c.saying)) for c in cases]
    stops, noises = judged(stop_cases), judged(noise_cases)
    missed, false = [(c, v.reason) for c, v in stops if not v], [(c, v.reason) for c, v in noises if v]
    return dict(stops=len(stops), recalled=len(stops) - len(missed), recall=(len(stops) - len(missed)) / len(stops) if stops else None,
                noises=len(noises), false_stops=len(false), false_stop_rate=len(false) / len(noises) if noises else None, missed=missed, false=false)
