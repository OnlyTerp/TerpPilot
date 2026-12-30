"""Somebody talks while this program does. The window takes its own voice out of the microphone, and with that whatever he says over it, a quick "stop" as well. So for just as long as it
talks a second track comes in as the microphone hears it, together with what is being played, and here the program's own voice is taken out of that: what stays is he, or nobody.

How its voice arrives is worked out from the sound itself, loudspeaker, room and the way through the sound card in one: the best filter for the last three seconds (least squares). That is right after half a
second already, and backwards as well. With headphones nothing comes back, and then nothing is taken away. Nothing here costs anything while it is quiet.
"""
import collections
import queue
import threading

import numpy as np

RATE = 16000
PAIR = 2048             # bytes: 512 samples of the microphone as it is, and 512 of what is played
TAPS = 6400             # an echo may last 0.4 s
MOVE = 4800             # and up to 0.3 s more is only the way there, once that is known
FRONT = TAPS - 1 + MOVE
KEPT = 3 * RATE         # so much is looked at, after each LOOK
LOOK, GLANCE = 4096, 1024        # with headphones on there is nothing to work out, and whether he has begun is looked at more often: he waits for it to be quiet
STEPS = 30
HOP, WIN = 128, 512
SHAPE = np.sqrt(np.hanning(WIN + 1)[:-1]).astype(np.float32)
BANDS = np.unique(np.round(np.geomspace(4, 224, 19)).astype(int))       # 125 Hz to 7 kHz
LOUDER, RUN = 6.0, 4    # dB over all that could be left of its own voice, for so many frames of 32 ms with a voice in them: 1 in 100 of its own sentences got there, and of his 88
FRESH = 9.0             # as long as it does not know the room yet
HIS, BOTH = 20.0, 10.0  # and so far over it even a yes is his; or over the second, if the other track has it as well
SAME, SURELY = 10.0, 14.0      # see alike(): of 6000 looks at two people 60 get over the first and 1 over the second
BEFORE = 6400           # so much from before he was noticed goes along: a soft first sound
AFTER = .6              # seconds after its last sound in which it still rings in the room
LATER = 1.5             # and so long he is looked for: the window stops its voice for him at once, and his beginning is found only then


def smooth(x, n):
    c = np.cumsum(np.concatenate((np.zeros(n // 2 + 1), x, np.zeros(n - n // 2 - 1))))
    return ((c[n:] - c[:-n]) / n)[:len(x)]


def spectra(x):
    return np.fft.rfft(x[np.arange(WIN)[None] + HOP * np.arange(max(0, (len(x) - WIN) // HOP + 1))[:, None]] * SHAPE, axis=1).astype(np.complex64)


def alike(mic, ours):
    """How far one delay stands out when both are laid over each other. ours has FRONT samples more in front. Two people: 5, and 99 in 100 under 10. An echo: over 20, and over 10.6 also while its delay jumps and he talks."""
    n = 1 << (len(ours) - 1).bit_length()
    both = np.conj(np.fft.rfft(mic, n)) * np.fft.rfft(ours, n)
    size = np.abs(both)
    peaks = np.fft.irfft(both / (size + .02 * size.mean() + 1e-12), n)[:FRONT + 1]
    return float(np.abs(peaks).max() / (peaks.std() + 1e-12))


class Echo:
    """How its own voice arrives in the microphone. What was learned stays for the next sentence."""

    def __init__(self):
        self.fresh()

    def fresh(self):
        self.w, self.shift, self.known = np.zeros(TAPS, np.float32), 0, False       # shift: samples that only the way takes
        self.came, self.since = False, 0.0          # there was an echo; and so many seconds of its voice ago
        self.alike, self.dry = 0.0, False       # dry: nothing of it comes back, he has headphones. That stays until something does
        self.trust = self.told = self.long = 0.0          # how well it foretells what comes in next; how much it explains; and in how many seconds of its own voice

    @property
    def there(self):
        """Does it come back at all? None: nobody can tell yet, or it comes in a way that this cannot take out (a wireless loudspeaker that jumps). Then the other track stays."""
        return True if self.trust > .3 or self.told > .4 and self.long > .4 and self.alike > SAME else False if self.dry else None

    def of(self, ours):
        """The echo of it. ours has FRONT samples more in front."""
        ours = ours[MOVE - self.shift:len(ours) - self.shift]
        n = 1 << (len(ours) + TAPS - 2).bit_length()
        return np.fft.irfft(np.fft.rfft(ours, n) * np.fft.rfft(self.w, n), n)[TAPS - 1:len(ours)].astype(np.float32)

    def learn(self, mic, ours, new):
        """The last stretch of both. new: so many samples of it were not there the last time."""
        whole = ours
        if self.known:
            y, m = self.of(ours[-new - FRONT:]), mic[-new:]
            if (power := float(y @ y)) > 0:
                self.trust = .6 * self.trust + .4 * float(np.clip(2 * float(m @ y) / (power + .1 * float(m @ m) + 1e-9), 0, 1))
        ours = ours[MOVE - self.shift:len(ours) - self.shift]
        n, cut = 1 << (len(ours) + TAPS - 2).bit_length(), slice(TAPS - 1, len(ours))
        X = np.fft.rfft(ours, n).astype(np.complex64)
        S, room = np.abs(X) ** 2, np.zeros(n, np.float32)
        real = lambda F: np.fft.irfft(F, n).astype(np.float32)
        heard_as = lambda v: real(X * np.fft.rfft(v, n))[cut]

        def back(s):
            room[cut] = s
            return real(np.conj(X) * np.fft.rfft(room))[:TAPS]
        power = smooth(ours[cut] ** 2, 800)
        for _ in range(1 if self.known else 3):
            e = mic - heard_as(self.w)
            usual = float(mic @ mic) / len(mic) + 1e-9
            weight = (usual / (smooth(e * e, 800) + .03 * usual) if self.known else np.ones(len(mic))).astype(np.float32)       # what is loud and not explained is somebody else, and is not learned from
            size = smooth(self.w ** 2, 160)
            stiff = (1e-3 * float(weight @ power) * (1 / (size / size.max() + .02) if size.max() > 0 else np.ones(TAPS)) + 1e-9).astype(np.float32)     # where the filter was small it stays small: that costs none of his words
            most = S * float(weight.mean()) + float(stiff.mean())
            easy = lambda g: real(np.fft.rfft(g, n) / most)[:TAPS]
            g = back(weight * e)
            z = d = easy(g)
            gz, x = float(g @ z), np.zeros(TAPS, np.float32)
            for _ in range(STEPS):
                if gz <= 1e-12:
                    break
                q = back(weight * heard_as(d)) + stiff * d
                a = gz / float(d @ q)
                x, g = x + a * d, g - a * q
                z = easy(g)
                new_gz = float(g @ z)
                d, gz = z + new_gz / gz * d, new_gz
            self.w, self.known = (self.w + x).astype(np.float32), True
        on = smooth(ours[cut] ** 2, 3200) > 1e-6
        heard, left = float((mic[on] ** 2).sum()) + 1e-9, float(((mic - heard_as(self.w))[on] ** 2).sum())
        if not left <= heard:                   # it went astray
            self.fresh()
            return
        self.long = on.sum() / RATE
        self.told = 1 - left / heard - min(1.0, 1500 / (on.sum() + 1))          # a filter of that length explains a bit of anything
        if self.trust <= .3 and self.long > .4:
            self.alike = alike(mic, whole)
        if self.trust > .3 or self.alike > SURELY:
            self.dry, self.came, self.since = False, True, 0.0
        elif self.long > .4:
            self.since += new / RATE * bool(np.abs(whole[-new:]).max() > 1e-3)
            self.dry = self.dry or self.alike <= SAME and self.long > .6 and on[:-MOVE - 1600].sum() > .3 * RATE and (not self.came or self.since > 3)         # it may still be on its way; and after an echo one poor look is no headphones
            self.came = self.came and not self.dry
        size = smooth(self.w ** 2, 80)
        first = int(np.argmax(size > .05 * size.max())) - 240
        if self.told > .5 and self.long > .7 and (first > 480 or first < 0 and self.shift):
            move = int(np.clip(first, -self.shift, MOVE - self.shift))
            self.shift += move
            self.w = np.roll(self.w, -move)
            self.w[TAPS - move if move > 0 else 0:None if move > 0 else -move] = 0


class Rest:
    """What is left of its voice after that: a loudspeaker distorts, and no filter is perfect. For each pitch the usual share of the echo that stays."""

    def __init__(self):
        self.share, self.noise = np.full(WIN // 2 + 1, .3), None

    def out(self, e, y, learn=True):
        """The sound without that rest, and for each hop how much louder something is than all that could be left, in dB."""
        E = spectra(e)
        P, Q = np.abs(E) ** 2, np.abs(spectra(y)) ** 2
        Q = np.maximum.reduce([np.concatenate((np.zeros((k, Q.shape[1])), Q[:len(Q) - k])) * .6 ** k for k in range(6)])          # it rings on a little
        if learn:
            still = 2 * np.percentile(P, 10, 0) + 1e-9
            self.noise = still if self.noise is None else np.minimum(1.5 * self.noise, still)
            on = Q.sum(1) > 20 * self.noise.sum()
            if on.sum() > 30:
                self.share = np.clip(2 * np.percentile(P[on] / (Q[on] + 1e-9), 30, 0), 1e-4, 1)
        most = 2 * self.share * Q + 2 * (self.noise if self.noise is not None else 1e-9)
        gain = np.sqrt(np.maximum(.1, 1 - .5 * most / (P + 1e-12)))
        gain[1:-1] = (gain[:-2] + gain[1:-1] + gain[2:]) / 3
        parts, sound = np.fft.irfft(E * gain, axis=1).astype(np.float32) * SHAPE, np.zeros(len(e) + WIN, np.float32)
        for i, part in enumerate(parts):
            sound[i * HOP:i * HOP + WIN] += part
        band = lambda p: np.stack([p[:, a:b].mean(1) for a, b in zip(BANDS, BANDS[1:])], 1)
        return sound[:len(e)] / 2, 10 * np.log10(np.maximum(band(P) / band(most), .1)).mean(1)


class Beside:
    """One thread, and it sleeps while nothing is played. found(since): somebody talks beside the program's voice. gives(sound, at, anew): what the ears get from then on, in place of the other track. anew: with the first of it, since when its own voice was in that one.
    voices: makes a function that hears whether there is a voice in 32 ms. near: how loud he usually is on the other track."""

    def __init__(self, found=None, gives=None, voices=None, near=lambda: 0.0):
        self.found, self.gives, self.voices, self.near = found, gives, voices, near
        self.ratio = 0.0                        # how much louder he is on the other track. 0: not known
        self.gain = 1.0
        self.spans, self.seen = collections.deque(maxlen=8), collections.deque(maxlen=400)       # from when to when the ears had it from here; and what each 32 ms looked like, for nobody()
        self.echo, self.rest, self.pairs = Echo(), Rest(), queue.Queue()
        self.on = False                         # do the ears get their sound from here
        self.sure = 0.0                         # by how much it was somebody else, the last time
        self.came = -99.0                       # and when that one began
        self.thread = None
        self.done = 0.0                         # up to there the ears have had it, from here or before its voice began: that is not looked at twice
        self.born = 0.0                         # when it heard its own voice for the first time
        self.forget()

    on = False

    def forget(self):
        if self.on:
            self.enough()
        self.mic, self.ours = np.zeros(0, np.float32), np.zeros(FRONT, np.float32)
        self.new, self.end, self.last, self.given, self.on, self.calm = 0, 0.0, -99.0, 0, False, 0      # given: how far the ears have it, counted from the end

    def feed(self, data, at):
        """512 samples of the microphone and as many of what is played."""
        if not self.thread:
            self.thread = threading.Thread(target=self.work, daemon=True)
            self.thread.start()
        self.pairs.put((data, at))

    def covers(self, began, ended=None):
        """Was that phrase heard here, and so with its beginning? With ended: any part of it."""
        return any(a - .1 <= (began if ended is None else max(began, ended)) and began <= b + .1 for a, b in list(self.spans))

    def surely(self, began, least=HIS):
        """Is it this very phrase that was noticed, and far louder than all that could be left of its own voice? Then it is his, whatever he says. With headphones on there is nothing left of it.
        Never in the first second of its voice: before it knew the room, 25 dB were left of "Done." once."""
        return (self.echo.there is False or not self.born - .15 <= began < self.born + 1) and self.sure >= (min(least, FRESH) if self.echo.there is False else least) and abs(self.came - began) < .5

    def nobody(self, began):
        """Did its own voice come out of a loudspeaker when that began, with nobody beside it? Then the words are what was left of it. False as well if that cannot be told."""
        if self.echo.there is not True:
            return False
        there = [s for t, s in list(self.seen) if began - .15 <= t <= began + .5]
        return len(there) > 8 and sum(there) < 2

    def too_new(self, began):
        """Was that in the first second of its voice, when it did not know the room yet, and nobody stood out clearly?"""
        return self.echo.there is not False and 0 < self.born and self.born - .15 <= began < self.born + 1 and not (self.covers(began) and self.sure >= FRESH)

    def close(self):
        """The call is over."""
        self.pairs.put((None, 0.0))

    def work(self):
        talks = None
        while True:
            data, at = self.pairs.get()
            if data is None:
                self.forget()
                continue
            try:
                talks = talks or self.voices()
                self.take(np.frombuffer(data, np.int16).astype(np.float32) / 32768, at, talks)
            except Exception:                   # the ears have the other track
                self.forget()
                self.echo.fresh()
                self.born = 0.0

    talks = calm = None

    def take(self, both, at, talks):
        self.talks = self.talks or self.voices()
        mic, ours = both[:len(both) // 2], both[len(both) // 2:]
        if at - self.end > .5:                  # a pause in which nothing came
            self.forget()
        self.mic, self.ours = np.concatenate((self.mic, mic))[-KEPT:], np.concatenate((self.ours, ours))[-KEPT - FRONT:]
        self.new, self.given, self.end = self.new + len(mic), self.given + len(mic), at
        if np.abs(ours).max() > 1e-3:
            if at - self.last > 1:              # what he said before that is on the other track, and was heard there
                self.done = max(self.done, at - len(ours) / RATE)
            self.last, self.born = at, self.born or at
        if self.new >= LOOK:
            self.look(talks)
        elif not self.on and self.new % GLANCE == 0 and self.echo.there is False and self.end - self.last < AFTER and self.pairs.qsize() < 4:
            self.look(talks, glance=True)
        elif self.on and self.given >= 2048 + WIN:
            self.give()

    def look(self, talks, glance=False):
        ringing = self.end - self.last < AFTER
        if ringing and not glance and self.pairs.qsize() < 24:                # it cannot keep up on this PC: then with what it knows
            self.echo.learn(self.mic, self.ours, self.new)
        new, self.new = self.new, self.new if glance else 0
        if self.on:
            self.give()
            return
        if self.end - self.last > LATER or self.echo.there is None:
            return
        y = self.echo.of(self.ours) * bool(self.echo.there)
        sound, lead = self.rest.out(self.mic - y, y, not glance)
        first = max(0, len(sound) - (RUN + 4) * WIN if glance else len(sound) - RATE - LOOK, len(self.mic) - int((self.end - self.done) * RATE)) // WIN * WIN
        voice = [(a, talks(sound[a:a + WIN]) > .5, float(lead[a // HOP:a // HOP + 4].mean()) if a // HOP < len(lead) else -9.0) for a in range(first, len(sound) - WIN + 1, WIN)]
        self.seen.extend((self.end - (len(self.mic) - a) / RATE, v and l > LOUDER / 2) for a, v, l in voice if not glance and a >= len(sound) - new - WIN and self.echo.there)
        need = LOUDER if self.echo.trust > .3 or self.echo.there is False else FRESH
        for k in range(len(voice) - RUN + 1):
            if all(v and l > need for _, v, l in voice[k:k + RUN]):
                till = min(len(self.mic), voice[k + RUN - 1][0] + WIN + LOOK)
                if alike((self.mic - y)[max(0, till - RATE):till], self.ours[max(0, till - RATE):till + FRONT]) > SAME:         # its own voice again: the way from the loudspeaker has just changed, or he took the headphones off
                    self.echo.dry, self.echo.came, self.echo.since = False, True, 0.0
                    return
                self.sure, self.on = min(l for _, _, l in voice[k:k + RUN]), True
                since = max(0, voice[k][0] - BEFORE)
                self.given = len(self.mic) - since
                level = float(np.sqrt(np.mean(sound[voice[k][0]:voice[k + RUN - 1][0] + WIN] ** 2))) + 1e-6
                self.gain = min(30.0, self.ratio or max(1.0, (self.near() or .05) / level))
                at = self.end - (len(self.mic) - voice[k][0]) / RATE
                self.spans.append((self.end - (len(self.mic) - since) / RATE, self.end + 60))
                self.came = at
                self.found(at)
                self.give(min(self.done, self.spans[-1][0]))
                return

    def give(self, anew=0.0):
        """What came since the last time. The last half window waits for the rest of it."""
        start = max(0, len(self.mic) - self.given)
        lead = max(0, start - 2 * WIN)
        y = self.echo.of(self.ours[lead:]) * bool(self.echo.there)
        sound, _ = self.rest.out(self.mic[lead:] - y, y, False)
        sound = sound[start - lead:len(sound) - WIN]
        if len(sound):
            self.gives(np.clip(sound * self.gain, -1, 1), self.end - WIN / RATE, anew)
            self.given = WIN
        self.calm = 0 if self.talks(sound[-WIN:]) > .35 else self.calm + 1
        if self.end - self.last > AFTER and (self.calm > 1 or self.end - self.last > 4):         # its voice is over and he is between two words: the other track again
            self.enough()

    def enough(self):
        self.on, self.done = False, self.end
        self.spans[-1] = self.spans[-1][0], self.end
