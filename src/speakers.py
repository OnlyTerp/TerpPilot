"""Knows what this PC is playing, so that a video, a call or a stream gives no orders and answers no question.

While a call with TerpPilot is open, Windows hands over what the other programs play, before it reaches the loudspeaker. Of that only the loudness
in 24 bands is looked at: the same loudness, a moment later and a little changed by the room, is found again in the microphone and taken out there before anything listens
for words. While something plays, the last 36 seconds of it and of the microphone are kept as well, to tell his words from the PC's when he talks over it (hiswords.py). All of that is
in memory only and gone when the microphone closes: nothing on the disk, nothing sent. TerpPilot's own voice is not part of it: Windows leaves out the program it comes from.
What TerpPilot plays again of a video (hearsay.py) is put in here by hand.
"""
import os
import threading
import time

import numpy as np

import hiswords

RATE, HOP, WIDE = 16000, 256, 512           # a step is 16 ms
KEEP, BANDS = 512, 24                       # steps remembered, eight seconds
LATEST = 45                                 # steps from the loudspeaker to what the microphone hands over: 0.7 s, for Bluetooth
SOFT = 3e-4                                 # of full loudness: nobody hears less than that
WAIT = .8                                   # seconds to wait for sound of the PC that is still on its way
SURE = .6                                   # so alike are the two if one is the echo of the other. Two different voices stay under .5
MORE = 3.0                                  # so many times what is expected can still be the loudspeaker
WINDOW = np.sqrt(np.hanning(WIDE + 1)[:-1]).astype(np.float32)
MIXERS = "elgato.wavelink.exe", "wavelink.exe"      # these make no sound of their own, see Sources
LAB = bool(os.environ.get("TERPPILOT_LAB") or os.environ.get("TERPPILOT_LAB"))        # what he plays while somebody runs a test is not the test's business


def bands():
    """How much of each frequency belongs to which band, from 120 to 7,600 Hz, narrow ones below and wide ones above."""
    mel = lambda f: 1127 * np.log(1 + f / 700)
    mid = np.linspace(mel(120), mel(7600), BANDS + 2)
    return np.maximum(0, 1 - np.abs(mel(np.arange(WIDE // 2 + 1) * RATE / WIDE) - mid[1:-1, None]) / (mid[1] - mid[0])).astype(np.float32)


SHARE = bands()
SPREAD = SHARE / np.maximum(1e-6, SHARE.sum(0))
SILENT = np.zeros(WIDE // 2 + 1, np.complex64), np.zeros(BANDS, np.float32)


def ringing(loud):
    """The room holds on to every step for a moment."""
    out = loud.copy()
    for i in range(1, len(out)):
        out[i] += .5 * out[i - 1]
    return out


def sounds(loud):
    """The steps in which something is to be heard."""
    size = loud.sum(1)
    return size > max(1e-9, .03 * np.percentile(size, 95))


def match(mic, loud):
    """How alike the two are, how many steps the microphone is behind, and how much of each band arrives there. loud begins LATEST steps earlier."""
    n, weigh = len(mic), np.sqrt(mic.sum(1))
    weigh = np.minimum(weigh, np.percentile(weigh, 90))[:, None]
    weigh /= max(1e-9, float(weigh.sum()))
    level = lambda x: x - (weigh * x).sum(0)
    m, every, best = level(np.log(mic + 1e-3)), np.log(loud + 1e-3), (0.0, 0)
    size = float((weigh * m * m).sum())
    for late in range(LATEST + 1):
        x = level(every[LATEST - late:LATEST - late + n])
        best = max(best, (float((weigh * m * x).sum()) / np.sqrt(size * float((weigh * x * x).sum()) + 1e-9), late))
    there = loud[LATEST - best[1]:][:n]
    on = sounds(there)
    return *best, np.median(mic[on] / (there[on] + 1e-6), 0) if on.any() else np.zeros(BANDS, np.float32)


def echo(mic, loud, sure=False):
    """Is that sound the loudspeaker and nothing else? sure: is there no doubt?"""
    alike, late, share = match(mic, loud)
    size = mic.sum(1)
    words = size > .1 * np.percentile(size, 95)
    his = words & (size > MORE * (loud[LATEST - late:][:len(mic)] @ share))
    if sure:
        return alike > SURE + .2 and his.sum() < .15 * words.sum()
    return alike > SURE + .2 or alike > SURE and his.sum() < .15 * words.sum()


class Track:
    """The loudness of one stream, step by step, on the PC's own clock."""

    def __init__(self, late=3.0):
        """late: if sound comes so many seconds behind, what is missing never came. Sooner than that it is only late."""
        self.late, self.lost = late * RATE, np.zeros(KEEP, bool)
        self.power, self.at = np.zeros((KEEP, BANDS), np.float32), 0           # at: the number of the next step
        self.rest, self.end = np.zeros(WIDE - HOP, np.float32), -1e18          # end: when the last of it was made, in samples
        self.least, self.since = 1e18, 0

    def put(self, x, at):
        """x: new sound, of which the last bit came in just now. Gives the steps it completes, as (number, spectrum, power)."""
        now, self.end = at * RATE, self.end + len(x)
        if now - self.end > self.late:          # or it has only begun
            self.end = now
        # On a busy PC sound comes late, by a second and more, and then all at once. It is never early, so what came with the least delay in half a second tells the time
        self.end = min(self.end, now)
        if self.least == 1e18:                  # the half second begins with sound that is here: a standstill never makes it up by itself
            self.since = now
        self.least = min(self.least, now - self.end)
        if now - self.since > RATE / 2:
            self.end, self.least = self.end + self.least, 1e18
        self.rest, out = np.concatenate((self.rest, x)), []
        while len(self.rest) >= WIDE:
            k, frame = int((self.end - len(self.rest)) / HOP), self.rest[:WIDE]
            if frame.any():
                f = np.fft.rfft(frame * WINDOW)
                power = (SHARE @ (f.real ** 2 + f.imag ** 2)).astype(np.float32)
            else:                               # digital silence still counts as received, unlike a missing step
                f, power = SILENT
            if k >= self.at:
                for i in range(max(self.at, k - KEEP + 1), k):      # steps in between that never came
                    self.power[i % KEEP], self.lost[i % KEEP] = 0, True
                self.power[k % KEEP], self.lost[k % KEEP], self.at = power, False, k + 1
            out.append((k, f, power))
            self.rest = self.rest[HOP:]
        return out

    def last(self, first, end):
        """The steps from first to end, and nothing where they are gone or not there yet."""
        i = np.arange(first, end)
        out = self.power[i % KEEP]
        out[(i >= self.at) | (i < self.at - KEEP)] = 0
        return out


class Sources:
    """Which programs make the sound of this PC. A mixer, like Elgato's Wave Link, only hands on what others play, and his microphone too: it plays that to a
    device other programs can listen to. So while nothing but a mixer plays, that is he himself or TerpPilot's own voice once more, and nobody else."""

    def __init__(self, skip):
        self.skip, self.known, self.mixer, self.meters, self.alone = skip, {}, False, [], False
        self.looked = self.asked = self.other = -1e9        # when the list was made, when it was last asked how loud they are, and when another program was heard

    def look(self):
        """Every program that has sound open, on any device. Takes 10 ms."""
        import psutil
        from pycaw.api.audiopolicy import IAudioSessionControl2, IAudioSessionManager2
        from pycaw.api.endpointvolume import IAudioMeterInformation
        from pycaw.utils import AudioUtilities
        found, places = [], AudioUtilities.GetDeviceEnumerator().EnumAudioEndpoints(0, 1)
        for i in range(places.GetCount()):
            there = places.Item(i).Activate(IAudioSessionManager2._iid_, 23, None).QueryInterface(IAudioSessionManager2).GetSessionEnumerator()
            for one in map(there.GetSession, range(there.GetCount())):
                found.append((one.QueryInterface(IAudioSessionControl2).GetProcessId(), one.QueryInterface(IAudioMeterInformation)))
        self.known = {pid: self.known.get(pid) or self.kind(psutil, pid) for pid in {pid for pid, _ in found}}
        self.mixer, self.meters = "mixer" in self.known.values(), [m for pid, m in found if self.known[pid] == "other"]

    def kind(self, psutil, pid):
        try:
            p = psutil.Process(pid)
            if p.name().lower() in MIXERS:
                return "mixer"
            # Who only listens is on that list too, as loud as what it hears: this program does. A recorder does as well, and then everything counts
            return "own" if pid == os.getpid() or self.skip in (pid, *(x.pid for x in p.parents())) else "other"
        except psutil.Error:                    # it has just ended
            return "other"

    def loud(self):
        return any(m.GetPeakValue() > SOFT / 3 for m in self.meters)

    def handed_on(self, x, at):
        """Does this sound come from a mixer alone? No when in doubt, for then it could be a video."""
        if at - self.asked < .1 or not len(x) or np.abs(x).max() < SOFT:
            return self.alone
        self.asked = at
        try:
            known = self.mixer and self.loud()
            if not known and at - self.looked > (.35 if self.mixer else 5):         # a program that has only just begun?
                self.looked = at
                self.look()
                known = self.mixer and self.loud()
        except Exception:                       # a device was unplugged just now
            known, self.meters = True, []
        if known:
            self.other = at
        self.alone = self.mixer and at - self.other > .5
        return self.alone


class Speakers:
    """Until start() it knows of nothing, and every sound is his."""

    def __init__(self):
        self.lock, self.shut, self.on, self.failed = threading.Lock(), threading.Event(), False, None
        self.calls = threading.Lock()           # more than one thread asks during a call
        self.talking = -1e9                     # when somebody was last heard. Kept when the sound card changes in the middle of a call
        self.forget()

    def forget(self):
        with self.lock:
            self.mic, self.loud = Track(), Track(.1)        # what the PC played while this program stood still is gone: Windows keeps 30 ms of it
            self.path = None                    # (steps late, how much of each band arrives), once that is known
            self.sounding = self.learned = -1e9     # when something else on this PC was last heard, and when that was compared
            self.piece, self.run, self.his, self.tail, self.out = np.zeros(0, np.float32), 0, 0, None, 0
            self.held = {}                      # the last steps that came from a mixer alone
            self.tapes, self.stash, self.his_words = None, [], {}   # the microphone and what the PC played, sample by sample, see hiswords.py; and the last of that that came from a mixer alone

    # ---- what the PC plays -------------------------------------------------
    def start(self, skip, wanted, tell=lambda why: None, tap=None, sources=None):
        """skip: the program whose sound is TerpPilot's own voice. wanted: is the microphone open?"""
        self.skip = skip                        # another one after its windows crashed
        if tap or not LAB:
            self.required = True
            threading.Thread(target=self.keep, args=(wanted, tell, tap, sources), daemon=True).start()

    def keep(self, wanted, tell, tap, sources):
        from ears import voices                 # both take a while, so not when a call opens
        self.talks = voices()
        if not tap:
            from listen import Tap as tap
            sources = Sources
        while not self.shut.wait(.1):
            if not wanted():
                continue
            ear = None
            try:
                skip = self.skip
                ear, who = tap(skip), sources and sources(skip)
                if who:                         # the first list takes longest, so not when he already talks
                    who.handed_on(np.ones(1, np.float32), time.perf_counter())
                self.monitor_since = time.perf_counter()
                self.on, self.failed = True, None
                while wanted() and skip == self.skip and not self.shut.is_set():
                    x, at = ear.take(), time.perf_counter()
                    self.played(x, at, bool(who) and who.handed_on(x, at))
            except Exception as e:              # no sound card right now, or a Windows too old for this
                if not self.failed:
                    tell(f"cannot tell what the PC plays: {e!r}"[:200])
                self.failed = repr(e)
                self.shut.wait(5)
            finally:
                self.on = False
                self.forget()
                if ear:
                    try:
                        ear.close()
                    except Exception:
                        pass

    talks = None
    drift = None                                # how much the clocks of loudspeaker and microphone run apart, see hiswords.py. Looked at once, when something has played for a while; not known until then
    clock_at, clock_wait = 0.0, 5
    nobody_at = -1e9, 0.0, False                # when nobody() was looked at, since when that was meant, and what came of it
    own = None                                  # [sound, when it began, in a loop?, how much of it was put in]

    def again(self, sound=None, loop=False):
        """TerpPilot plays somebody else's talk again. None: not any more."""
        self.own = None if sound is None or not len(sound) else [sound, time.perf_counter(), loop, 0]

    def mixed(self, x, own, at):
        sound, began, loop, given = own
        due = int((at - began) * RATE) - given
        if due > max(len(x), RATE // 10):       # where nothing else plays Windows may hand over nothing at all, so the clock says how much is due
            x, given = np.concatenate((np.zeros(due - len(x), np.float32), x))[-KEEP * HOP:], given + due
        else:
            given += len(x)
        own[3], i = given, np.arange(given - len(x), given)
        return x + (sound[i % len(sound)] if loop else sound[np.minimum(i, len(sound) - 1)] * (i < len(sound))).astype(np.float32)

    def played(self, x, at, handed_on=False):
        """The next bit of it. handed_on: it comes from a mixer alone, so nobody plays it."""
        if own := self.own:
            x, handed_on = self.mixed(x, own, at), False
        with self.lock:
            new = self.loud.put(x, at)
            self.tape(x, at, handed_on)
            if not handed_on and self.held:     # another program is noticed a moment after it began, so what came in that moment is its sound
                for k, power in self.held.items():
                    self.loud.power[k % KEEP] = power
                self.held = {}
            for k, _, power in new if handed_on else ():
                self.held[k], self.loud.power[k % KEEP] = power, 0
                self.held = {i: p for i, p in self.held.items() if i > k - 32}         # half a second, also when steps are missing
        if handed_on:
            self.piece, self.run = self.piece[:0], 0
            return
        self.piece = np.concatenate((self.piece, x)) if len(self.piece) else x
        while len(self.piece) >= WIDE:
            frame, self.piece = self.piece[:WIDE].astype(np.float32, copy=False), self.piece[WIDE:]
            level = float(np.sqrt(np.mean(frame * frame)))
            if level > SOFT:
                self.sounding = at
                self.run = self.run + 1 if not self.talks or self.talks(frame * min(100, .05 / level)) > .5 else 0
                if self.run >= 3:
                    self.talking = at
        if at - self.learned > .25 and at - self.sounding < 1:
            self.learned = at
            self.learn()
            if self.drift is None and self.path and self.tapes and at > self.clock_at and self.tapes[1].end - self.tapes[1].began > 15 * RATE:
                self.clock_at, self.clock_wait = at + self.clock_wait, min(600, 2 * self.clock_wait)        # it costs a second of one core
                threading.Thread(target=self.clocks, daemon=True).start()

    def tape(self, x, at, handed_on):
        """Kept from the first sound on until two seconds after the last. handed_on: as above. Another program is noticed a moment after it began, so what came in that moment is kept for as long."""
        if handed_on or not self.tapes and not (len(x) and np.abs(x).max() > SOFT / 3) or self.tapes and at - self.sounding > 2 and not np.any(x):
            self.stash = [p for p in self.stash if p[1] > at - .5] + ([(x, at, self.loud.end)] if handed_on else [])
            return
        self.tapes = self.tapes or (hiswords.Tape(), hiswords.Tape())
        for piece in (*self.stash, (x, at, self.loud.end)):
            self.tapes[1].put(*piece)
        self.stash = []

    def follow(self, at, n, who="wake"):
        """What takes the PC's sound out of the microphone, sample by sample, set to begin n samples back from now. None: nothing played just before. who: each thread that asks has its own."""
        with self.lock:
            tapes = self.on and at - self.sounding < 1.5 and self.tapes
        if not tapes:
            return None
        his = self.his_words.get(who)
        if not his or his.pc is not tapes[1]:
            his = self.his_words[who] = hiswords.His(self)
        his.begin(at, n)
        return his

    def his_part(self, text, began, ended, model):
        """The words of a phrase in a call that are his, see hiswords.sift(). All of them where nobody can tell more than theirs() can."""
        with self.calls:
            his, over = self.over(began, ended)
            return hiswords.sift(his, over, text, began, ended, model) if his else text

    def over(self, began, ended):
        """What tells him from the PC in a call, and how far each frame of that time stands above what the PC plays. None: nothing plays, or it cannot be told."""
        n = int(max(0.0, ended - began) * RATE) // hiswords.FRAME + 1
        his = self.follow(ended, n * hiswords.FRAME, "call") if ended - self.sounding < 1 else None
        return (his, his.take(n)[1]) if his and his.certain else (None, [])

    def nobody(self, since):
        """Is it only the PC that the ears hear now, since that time? Looked at three times a second at most, and only the last two seconds of it."""
        now = time.perf_counter()
        if not self.tapes or now - self.sounding > 1:
            return False
        with self.calls:
            if now - self.nobody_at[0] > .3 or since > self.nobody_at[1]:
                his, over = self.over(max(since, now - 2), now)
                self.nobody_at = now, since, bool(his) and not hiswords.runs(over).any()
            return self.nobody_at[2]

    def clocks(self):
        with self.lock:
            tapes = self.tapes
        if tapes:
            self.drift = hiswords.His(self).clocks(max(tapes[0].end - 20 * RATE, tapes[1].began), tapes[0].end)

    def wait_for(self, end):
        """On a busy PC what it plays is handed over late."""
        until = time.perf_counter() + .1
        while self.on and self.tapes and self.tapes[1].end < end and time.perf_counter() - self.sounding < .3 and time.perf_counter() < until:
            time.sleep(.005)

    def learn(self):
        """Where the loudspeaker is in the microphone, from the last six seconds."""
        with self.lock:
            end = min(self.loud.at, self.mic.at)
            mic, loud = self.mic.last(end - 375, end), ringing(self.loud.last(end - 375 - LATEST, end))
        there = np.flatnonzero(mic.sum(1))
        if len(there) < 40:
            return
        mic, loud = mic[there[0]:], loud[there[0]:]
        alike, late, share = match(mic, loud)
        if alike > SURE:
            self.path = late, share
        elif self.path:                         # he turned it down, or put his headphones on: less arrives than it did
            late, share = self.path
            mic, loud = mic[-190:], loud[LATEST - late:][:len(mic)][-190:]
            on = sounds(loud)
            if on.sum() > 20:
                self.path = late, np.minimum(share, 1.5 * np.percentile(mic[on] / (loud[on] + 1e-6), 30, axis=0))

    # ---- what the microphone hears -----------------------------------------
    def clean(self, data, at=None):
        """The next bit of the microphone, without what the loudspeaker adds to it. While nothing else plays it stays as it is, and no later."""
        if not self.on:
            return data
        x = np.frombuffer(data, np.int16).astype(np.float32) / 32768
        with self.lock:
            return self.less(data, x, time.perf_counter() if at is None else at)

    def less(self, data, x, at):
        held, steps, path = self.mic.rest, self.mic.put(x, at), self.path
        if self.tapes and at - self.sounding < 2:
            self.tapes[0].put(x, at, self.mic.end)
        if not path or at - self.sounding > 1:
            if self.tail is None:
                return data
            self.tail = None
            return whole(np.concatenate((held, x)))         # half a window was still held back
        if self.tail is None:
            self.tail, self.out = np.zeros(HOP, np.float32), len(held)          # that much is out already
        late, share = path
        got = [np.zeros(0, np.float32)]
        for k, f, power in steps:
            theirs = share * ringing(self.loud.last(k - late - 9, k - late + 2))[-3:].max(0)
            self.his = 9 if np.maximum(0, power - MORE * theirs).sum() > .12 * power.sum() else max(0, self.his - 1)
            # Nothing is left where only the loudspeaker is heard. While he talks, and for a moment after, it is only made softer: words with holes in them are misheard
            left = np.sqrt(np.clip(1 - 2 * theirs / (power + 1e-9), .05, 1)) @ SPREAD if self.his else 0
            y = np.fft.irfft(f * left).astype(np.float32) * WINDOW
            got.append(self.tail + y[:HOP])
            self.tail = y[HOP:]
        got = np.concatenate(got)
        gone = min(self.out, len(got))
        self.out -= gone
        return whole(got[gone:])

    def theirs(self, began, ended):
        """Was what the microphone heard in that time nothing but the loudspeaker? None: something played, and too much of it is forgotten or never came, so nobody can tell."""
        return self.same(began, ended)

    def surely(self, began, ended):
        """The same, asked for a stop: his has to count over a loud video too, so here there may be no doubt at all."""
        return self.same(began, ended, True)

    def same(self, began, ended, sure=False):
        if not self.on or ended - self.sounding > 2:
            return False
        end = int(ended * RATE / HOP) + 2
        first = max(min(int(began * RATE / HOP) - 2, end - 24), end - KEEP + LATEST + 20)
        self.wait(end, WAIT / 4 if sure else WAIT)          # a stop does not wait for long
        with self.lock:
            late = (self.path or [0])[0]
            came, gaps = self.loud.at + late, self.loud.lost[np.arange(first - late - 30, end) % KEEP].any()
            mic, loud = self.mic.last(first, end), ringing(self.loud.last(first - LATEST - 9, end))[9:]
            mic[self.loud.lost[(np.arange(first, end) - late) % KEEP]] = 0        # nobody knows what played then, so that moment says nothing
            mic[np.arange(first, end) >= came] = 0          # nor what is still on its way
            gone = first < max(self.mic.at, self.loud.at + LATEST) - KEEP
        no = None if gone or not mic.any() else False
        if not mic.any() or not loud.any() or sure and came < end - 8:
            return no
        full = .1 * np.percentile(mic.sum(1), 95)
        if len(mic) < 160:
            alike = echo(mic, loud, sure)
            if alike or sure or not gaps:
                return bool(alike) or no
            # On a busy PC a piece of what it played is lost, and until its clock is right again the rest does not fit in one go. So a word at a time, and three of four are enough
            parts = [echo(mic[i:i + 24], loud[i:i + 24 + LATEST]) for i in {*range(0, len(mic) - 24, 8), len(mic) - 24} if mic[i:i + 24].sum(1).max() > full]
            return sum(map(bool, parts)) >= .75 * len(parts) > 0 or no
        # A word or two of his are easily lost in a long piece of a video, so that is looked at second by second
        last = len(mic) - 64
        parts = [(mic[i:i + 64], loud[i:i + 64 + LATEST]) for i in (*range(0, last, 32), last)]
        return all(echo(m, l, sure) for m, l in parts if m.sum(1).max() > full) or no

    def wait(self, end, most=WAIT):
        """On a busy PC what it plays is handed over late, and until then a video would pass for him."""
        until = time.perf_counter() + most
        while self.on and self.loud.at < end - (self.path or [0])[0] - 6 and time.perf_counter() < until:
            time.sleep(.01)

    def above(self, began, ended):
        """Was somebody clearly louder at the microphone than what this PC played then? Nothing if that cannot be told."""
        if not self.on or ended - self.sounding > 2:       # nothing plays here: it may come out of a television
            return None
        first, end = int(began * RATE / HOP), int(ended * RATE / HOP) + 2
        self.wait(end)
        with self.lock:
            if not self.path:                   # headphones: it has played for a while, and none of it came to the microphone
                return True if (self.loud.last(self.loud.at - KEEP, self.loud.at).sum(1) > 1e-6).sum() > 300 else None
            late, share = self.path
            if self.loud.at < end - late - 6 or self.loud.lost[np.arange(first - late, end - late) % KEEP].any():
                return None                     # nobody knows what played then
            size, theirs = self.mic.last(first, end).sum(1), ringing(self.loud.last(first - late - 9, end - late))[9:] @ share
        talks = size > .1 * np.percentile(size, 95)
        return bool((talks & (size > MORE * theirs)).sum() > .4 * talks.sum())

    def others(self, back=8.0):
        """Could somebody be heard from this PC in the last seconds? People stop between two sentences, so it takes a while until nobody can."""
        return time.perf_counter() - self.talking < back

    def close(self):
        self.shut.set()


def whole(x):
    return (np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes()
