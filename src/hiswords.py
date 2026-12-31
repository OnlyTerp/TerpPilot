"""Which words are his while this PC talks. A game, a video or a stream goes on under "Hey Terp, ...", and what the microphone hears then is both at once.

What this PC plays is known sample by sample: speakers.py keeps the last seconds of it and of the microphone, only while something plays and in memory only. So how it arrives in the microphone can be worked out
and taken away, as beside.py does it for TerpPilot's own voice. What is left over is weighed against all that could be left of the PC's sound: moments that stand above that are his, and nothing else is read.
Where that cannot be told for certain, what the PC played is written down as well, on this PC and never anywhere else, and words that stand in both are the PC's. What is left is still in doubt then: see sift().
Nothing here runs unless another program is heard at the same time.
"""
import collections
import difflib
import time

import numpy as np

import addressed
import beside
import ears
import effects
import proof
import words
from beside import BANDS, FRONT, HOP, WIN, RATE

FRAME = 512
ALIGNED = 480           # samples, 30 ms, that the clock may tremble
KEEP = 36               # seconds kept of both: the longest request, and what came before it
BACK = 6 * RATE         # so much from before he was noticed tells how the PC's sound arrives
FIT = 3 * RATE          # and so much of the latest is looked at each time
EVERY = RATE            # which is that often, while he talks
NEAR = 4000             # samples: a way longer than that, as with Bluetooth, is taken off first
OVER = 3.0              # dB above all that can be left of the PC's sound, in three of four frames: that is he. Of the PC's talk 1 frame in 50 gets there, of his voiced ones 6 to 8 in 10
MAY = .5                # dB, over a third of a second, that may still be he where he was just heard
AROUND = 10             # frames before and after such a moment that are his as well: soft first and last sounds, a third of a second
SURE = .6               # so well the PC's sound has to be foretold, or there is doubt
FASTEST = 25            # letters in a second. More words than his moments have room for are not all his
SAME_TIME = 1.2         # seconds that the same word may be apart in the two tracks. Both times are only worked out from how long the words are
WHICH = np.clip(np.searchsorted(BANDS, np.arange(WIN // 2 + 1), "right") - 1, 0, len(BANDS) - 2)          # the band of each pitch
BETWEEN = np.array([np.sinc(np.arange(-3, 5) - k / 64) * np.cos(np.pi * (np.arange(-3, 5) - k / 64) / 10) ** 2 for k in range(64)], np.float32)         # the sound between two samples, in 64 steps
CLOUDED = "I couldn't tell whether that was you. Please say it again."


class Tape:
    """The last seconds of one stream, by the PC's own clock."""

    def __init__(self, seconds=KEEP):
        self.x, self.end, self.came = np.zeros(seconds * RATE, np.int16), 0, collections.deque(maxlen=4096)      # end: the number of the next sample; came: when which of them came in
        self.began = 0
        self.jumps = collections.deque(maxlen=64)       # where something is missing: [the first sample behind it, how much]

    def put(self, x, at, end):
        """end: where the last sample belongs by the clock. Pieces that follow each other are laid end to end: the clock trembles, and the way from the loudspeaker must not."""
        off = int(end) - len(x) - self.end if self.end else 0
        if not self.end:
            self.began = self.end = int(end) - len(x)
        elif off > ALIGNED:                     # nothing came for a while
            self.lay(np.zeros(min(off, len(self.x)), np.int16), self.end + off)
            self.end += off
            self.jumps.append([self.end, off])
        elif off < 0 and self.jumps and self.end - self.jumps[-1][0] < 2 * RATE:       # it was only late, and now it comes all at once: what was laid behind the gap belongs where the gap is
            jump = self.jumps[-1]
            if back := min(-off, jump[1]):
                tail = self.cut(jump[0], self.end)
                self.lay((tail * 32768).astype(np.int16), self.end - back)
                self.came = collections.deque(((t, e - back if e >= jump[0] else e) for t, e in self.came), maxlen=self.came.maxlen)
                jump[0], jump[1] = jump[0] - back, jump[1] - back
                if not jump[1]:
                    self.jumps.pop()
                self.end -= back
        self.end += len(x)
        self.lay((np.clip(x[-len(self.x):], -1, 1) * 32767).astype(np.int16), self.end)
        self.came.append((at, self.end))

    def broken(self, first, end):
        """Is something missing there?"""
        return any(size > ALIGNED and first < at and at - size < end for at, size in list(self.jumps))

    def lay(self, x, end):
        i = (end - len(x)) % len(self.x)
        n = min(len(x), len(self.x) - i)
        self.x[i:i + n] = x[:n]
        self.x[:len(x) - n] = x[n:]

    def upto(self, at):
        """The number of the sample behind the last one that was there at that time."""
        return next((end for then, end in reversed(list(self.came)) if then <= at), 0)

    def cut(self, first, end):
        """Those samples, and silence where they are gone or not there yet."""
        out = np.zeros(end - first, np.float32)
        a, b = max(first, self.end - len(self.x), 0), min(end, self.end)
        if b > a:
            out[a - first:b - first] = self.x[np.arange(a, b) % len(self.x)] / 32768
        return out


def runs(over):
    """In which frames somebody stands above the PC's sound: three of four in a row."""
    loud = np.concatenate((np.zeros(3, bool), np.asarray(over) > OVER, np.zeros(3, bool)))
    many = np.lib.stride_tricks.sliding_window_view(loud, 4).sum(1) >= 3          # the window that begins at each frame, three earlier ones first
    return np.lib.stride_tricks.sliding_window_view(many, 4).any(1) & loud[3:-3]


def around(his, more=AROUND):
    """The same with so many frames before and after."""
    return np.convolve(his, np.ones(2 * more + 1), "same") > 0 if len(his) > 2 * more else np.full(len(his), bool(np.any(his)))


def moments(over):
    """The frames that are his: every such moment with what is around it, and on from there as long as something is above the PC's sound at all. A soft word at the end of his sentence stands out less than the others."""
    sure = around(runs(over))
    if not sure.any() or len(over) < 9:
        return sure
    may = np.convolve(np.clip(over, -6, 12), np.ones(9) / 9, "same") > MAY
    both, out = np.concatenate(([False], sure | may, [False])), sure.copy()
    for a, b in np.flatnonzero(both[1:] != both[:-1]).reshape(-1, 2):
        out[a:b] = sure[a:b].any()
    return out


class His:
    """He, over what the PC plays. guard: speakers.Speakers, whose tapes these are. What was learned stays for as long as those do."""

    def __init__(self, guard):
        self.guard, (self.mic, self.pc) = guard, guard.tapes
        self.echo = beside.Echo()
        self.way = max(0, int((guard.path or [0])[0] * 256) - NEAR)
        self.at, self.fitted, self.gaps, self.talks = 0, 0, False, None
        self.trusts = collections.deque(maxlen=8)       # how well the PC's sound was foretold lately. While he talks over it that is seen less well
        self.usual = self.slope = guard.drift or 0.0           # how much the two clocks run apart: usually, on this PC, and as it is seen here
        self.since, self.off, self.seen = 0.0, 0.0, collections.deque(maxlen=24)
        self.doubt = RATE                       # a slope needs time to be seen: so many samples of it go with what is usual
        self.weighed = False
        self.share, self.noise = np.full(len(BANDS) - 1, .3), None     # for each band: how much of the PC's sound is still there when it was taken out, at most; and what is there without it

    def begin(self, at, n):
        """The next frame is the one that lies n samples back from the newest sound, which came in at that time. One more in truth: the last window needs what comes after it."""
        newest = self.mic.upto(at)
        self.at, self.gaps, self.talks = newest - n - FRAME, False, None
        if newest - self.fitted > FIT:
            self.fitted = 0
        self.learn(max(0, newest - (FIT if self.trusts and self.fitted else BACK)), newest)

    def both(self, first, end):
        """The microphone from first to end, and what the PC played, with FRONT samples more in front."""
        return self.mic.cut(first, end), self.runs_apart(first - FRONT, end)

    def runs_apart(self, first, end):
        """What the PC played, by the microphone's clock. Loudspeaker and microphone have a clock each, and one second of the one is up to a ten-thousandth longer than of the other: after a few seconds the way learned would not fit any more."""
        at = first - self.way - (self.slope * (first - self.since) + self.off)
        if not self.slope and not self.off:
            return self.pc.cut(first - self.way, end - self.way)
        a = int(np.floor(at))
        there = at - a - self.slope * np.arange(end - first)
        whole = np.floor(there).astype(int)
        x = self.pc.cut(a + int(whole.min()) - 3, a + end - first + int(whole.max()) + 5)
        i, part = np.arange(end - first) + whole - int(whole.min()), ((there - whole) * len(BETWEEN)).astype(int)
        return np.einsum("ij,ij->i", np.lib.stride_tricks.sliding_window_view(x, 8)[i], BETWEEN[part])

    def drifts(self, first, end):
        """By how many samples the way has changed since it was learned, seen in the stretch between these two."""
        for again in range(3):
            mic, ours = self.both(first, end)
            y = self.echo.of(ours)
            slant = np.gradient(y)
            size = float(slant @ slant)
            if size < 1e-6 * len(y):
                return
            left = mic - y * float(np.clip(mic @ y / (y @ y + 1e-9), .3, 4))
            off = float(np.clip(-(left @ slant) / size, -2, 2))
            middle = (first + end) / 2
            if again:
                self.seen.pop()
            self.seen.append((middle, self.slope * (middle - self.since) + self.off + off, size / (float(left @ left) + 1e-9)))
            t, d, w = np.array(self.seen).T
            self.since = float(np.average(t, weights=w))
            doubt = w.sum() * self.doubt ** 2
            wide = float(w @ (t - self.since) ** 2) + doubt
            self.off = float(np.average(d, weights=w))
            self.slope = float(np.clip((w * (t - self.since)) @ (d - self.off) / wide + self.usual * doubt / wide, -4e-4, 4e-4))
            if abs(off) < .1:
                break

    def clocks(self, first, end):
        """How much the two clocks run apart, from a longer stretch: the way is learned once, at its beginning. None: that cannot be told. It belongs to his two devices, so once is enough."""
        self.doubt = RATE / 4
        self.learn(first, first + FIT)
        if not self.echo.there:
            return None
        for at in range(first + FIT + EVERY, end + 1, EVERY):
            self.drifts(at - 3 * EVERY // 2, at)
        if len(self.seen) < 9:
            return None
        t, d, w = np.array(self.seen).T
        return self.slope if np.average((d - self.off - self.slope * (t - self.since)) ** 2, weights=w) < .25 else None         # half a sample

    def learn(self, first, end):
        """How the PC's sound arrives, from what came between these two and was not looked at yet."""
        at = self.fitted or first
        self.since = self.since or float(end)
        while at < end:
            was, at = at, min(end, at + (EVERY if self.fitted else FIT))
            begin = max(first, at - FIT)
            mic, ours = self.both(begin, at)
            if np.abs(ours).max() > 1e-4 and mic.any() and len(mic) > 4 * WIN:
                if self.trusts and self.echo.there:
                    self.drifts(max(begin, was - EVERY // 2), at)
                    mic, ours = self.both(begin, at)
                self.echo.learn(mic, ours, min(at - was, len(mic)))
                self.trusts.append(self.echo.trust if self.echo.there else 0.0)
            self.fitted = at
        begin = max(first, at - BACK if self.noise is None else at - FIT)
        mic, ours = self.both(begin, at)
        if ours.any() and len(mic) > 8 * WIN:
            self.weigh(mic, ours)

    def apart(self, mic, ours):
        """What the PC adds, and what is there without it. A microphone that turns itself up when he pauses turns the PC up as well, so that is followed."""
        y = self.echo.of(ours) * (self.echo.there is not False)
        both, his = (beside.smooth(x, 1600) for x in (mic * y, y * y))
        y = y * np.clip(both / (his + 1e-9), .5, 4).astype(np.float32)
        return mic - y, y

    @staticmethod
    def bands(e, y):
        """The loudness of both in each band, for every HOP. What the PC played rings on a little."""
        E, Y = beside.spectra(e), beside.spectra(y)
        P, Q = (np.stack([x[:, a:b].mean(1) for a, b in zip(BANDS, BANDS[1:])], 1) for x in (np.abs(E) ** 2, np.abs(Y) ** 2))
        return E, P, np.maximum.reduce([np.concatenate((np.zeros((k, Q.shape[1]), Q.dtype), Q[:len(Q) - k])) * .6 ** k for k in range(6)])

    def over(self, P, Q):
        return 10 * np.log10(np.maximum(P / (self.share * Q + self.noise), .1)).mean(1)

    def weigh(self, mic, ours):
        """How much of the PC's sound is left when it was taken out, seen where nobody talks over it."""
        e, y = self.apart(mic, ours)
        _, P, Q = self.bands(e, y)
        there = P.sum(1) > 1e-7                 # not from before the tape began, nor a silence that only a computer makes
        if there.sum() < 60:
            return
        still = 4 * np.percentile(P[there], 10, 0) + 1e-9
        self.noise = still if self.noise is None else .5 * (self.noise + still)
        on = Q.sum(1) > 10 * self.noise.sum()
        if on.sum() < 60:
            return
        ratio = P / (Q + 1e-9)
        first = not self.weighed
        if first:
            self.share = np.clip(3 * np.percentile(ratio[on], 30, 0), 1e-4, 2)
        his = np.repeat(around(runs(self.over(P, Q)[:len(P) // 4 * 4].reshape(-1, 4).mean(1))), 4)
        his = np.concatenate((his, np.ones(len(P) - len(his), bool)))
        free = on & ~his
        if free.sum() > 40:
            new = np.clip(1.5 * np.percentile(ratio[free], 75, 0), 1e-4, 2)
            self.share = new if first else .5 * self.share + .5 * new
            self.weighed = True

    def take(self, n, at=None, held=0):
        """The next n frames without the PC's sound, and how far each stands above what could be left of it, in dB. at, held: as above, to stay in step when the microphone skipped a piece."""
        if at is not None:
            due = self.mic.upto(at) - held - (n + 1) * FRAME
            self.at = due if abs(due - self.at) > RATE // 10 else self.at
            if self.at + 2 * FRAME - self.fitted > EVERY:
                self.learn(self.at + 2 * FRAME - FIT, self.at + 2 * FRAME)
        first, end, lead = self.at, self.at + n * FRAME, 4 * WIN         # lead: what rings on from before
        self.guard.wait_for(end + WIN - self.way)
        self.gaps = self.gaps or self.pc.broken(first - self.way - RATE // 4, end - self.way)
        self.at = end
        e, y = self.apart(*self.both(first - lead, end + WIN))
        E, P, Q = self.bands(e, y)
        noise = self.noise if self.noise is not None else np.full(P.shape[1], 1e-9)
        self.noise = noise
        gain = np.sqrt(np.maximum(.1, 1 - .5 * (self.share * Q + noise) / (P + 1e-12)))
        gain = gain[:, WHICH]
        sound = np.zeros(len(e) + WIN, np.float32)
        for i, part in enumerate(np.fft.irfft(E * gain, axis=1).astype(np.float32) * beside.SHAPE):
            sound[i * HOP:i * HOP + WIN] += part
        sound, over = sound[lead:lead + n * FRAME] / 2, self.over(P, Q)[lead // HOP:(lead + n * FRAME) // HOP]
        sound = [sound[i:i + FRAME] for i in range(0, len(sound), FRAME)]
        self.talks = self.talks or ears.voices() or (lambda frame: 1.0)
        return sound, [float(x) if self.talks(f) > .35 else min(0.0, float(x)) for f, x in zip(sound, over.reshape(n, -1).mean(1))]        # only a voice can be his

    @property
    def certain(self):
        """Is it known how the PC's sound arrives, so that what stands above it is he and nobody else? Also if none of it arrives, as with headphones."""
        echo = self.echo
        return not self.gaps and (not self.guard.path if echo.there is False else echo.there is True and self.guard.drift is not None and max(*self.trusts, echo.told, 0) > SURE)

    def played(self, began, ended):
        """What the PC played in that time."""
        end = self.mic.upto(ended)
        return self.pc.cut(end - int((ended - began) * RATE) - self.way - RATE // 4, end - self.way)


class Clear:
    """Has nobody but the PC talked since some moment? For what cannot be taken back: all of the time is looked at, up to now, and in doubt somebody has."""
    seen = 0.0, 0.0                             # from when until when that is known already

    def nobody(self, guard, since):
        first, until = self.seen
        now, known = time.perf_counter(), first <= since <= until
        begin = max(since, until - 1) if known else since
        if not guard.tapes or now - begin > KEEP - 4:
            return False
        with guard.calls:
            his, over = guard.over(begin, now)
        if not his or not over or runs(over).any() or max(over[-3:]) > OVER:        # the last ones: he may have just begun
            return False
        self.seen = first if known else since, now
        return True


def fits(text, over):
    """Have his moments room for so many words? An abbreviation or a number is written shorter than it is said, never longer."""
    return sum(map(len, words.clean(text))) <= FASTEST * around(runs(over), 3).sum() * FRAME / RATE


def without(text, seconds, theirs, length):
    """The words of his that the PC did not say at the same time. theirs: what was read of the PC's track, which is so many seconds long."""
    clean = lambda rows: [(" ".join(words.clean(w)), (a + b) / 2, i) for i, (w, a, b) in enumerate(rows)]
    said, other = clean(ears.spread(text, 0, seconds)), clean(ears.spread(theirs, 0, length)) if theirs.strip() else []
    gone = set()
    for i, j, n in difflib.SequenceMatcher(None, [w for w, *_ in said], [w for w, *_ in other], autojunk=False).get_matching_blocks():
        some = [k for k in range(n) if abs(said[i + k][1] - other[j + k][1]) < SAME_TIME]
        if len(some) > 1 or some and said[i + some[0]][0] not in words.SMALL:
            gone.update(said[i + k][2] for k in some)
    return " ".join(w for i, w in enumerate(text.split()) if i not in gone), len(gone)


def sift(his, over, text, began, ended, model, phrase=0):
    """The words of that phrase that are his. over: how far each of its frames stands above the PC's sound. "": none of them. None: that is in doubt, and too much to be done on a doubt.
    phrase: so many frames the start phrase takes at most, which stood before these words. model: gives this PC's own. What the PC plays is never sent to a speech service."""
    loud = np.flatnonzero(runs(over))
    if not len(loud) or phrase and (ears.NOTHING.fullmatch(text) or words.verdict(text) is None and set(words.clean(text)) <= words.SMALL):      # "You", "I": what the model writes for a breath behind the phrase
        return ""
    if loud[-1] - loud[0] > phrase and fits(text, over) and (his.certain or his.guard.above(began, ended)):       # or what plays is far below him: then its way here is hard to work out, and need not be known
        return text
    sound, model = his.played(began, ended), model()
    theirs = " ".join(p.text for p in ears.take(model, sound)[0]) if model and np.abs(sound).max() > 1e-3 else ""
    left, gone = without(text, ended - began, theirs, len(sound) / RATE)
    if not words.clean(left) or gone > .5 * len(text.split()):
        return ""
    return None if weighty(text) or addressed.wake_target(text) else left


def weighty(text):
    """Is that more than a look or a question: does it send, delete, buy or agree to something? Read generously, for he only has to say it once more."""
    return bool(effects.wants(text) or proof.COMMITS.search(text) or effects.TALKS.search(text) or words.verdict(text) is not None and words.only_answer(text))
