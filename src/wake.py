"""Starts a call without a hand on the bar: he says a phrase, or he holds the call key down while he talks. Both are off until he switches them on.

While it waits for the phrase the microphone is open, and the bar shows the phrase the whole time. The sound stays in memory on this PC for the
length of one breath, is looked at by the speech model that is here anyway, and is gone. Nothing of it is written down, logged or sent, and behind
the lock screen it does not listen. What he says in the same breath, or before the call is up, is done like something he typed: so it can never be a yes.
"""
import collections
import os
import queue
import re
import threading
import time

import numpy as np

import addressed
import ears
import hiswords
import likely
import native
import onlyhis
import recall
import tongue
import turns
import words
from ears import FRAME, RATE

REST = 10               # quiet frames, a third of a second, after which a breath is over: "Pilot, wake up" has a pause in it
HELD = 60               # so long, almost two seconds, the first word of a phrase waits for the rest: "Hey, ... use T3 Code"
WORD = 14               # frames of voice that may be one quick word such as "Hey", whatever the model makes of it alone
SOFT = 40               # frames that are kept from before anybody was noticed. Of a "Hey" out of the quiet the voice detector is not sure at first
GAP = 8                 # so much of a pause, a quarter of a second, is left in what the model looks at: a longer one makes it lose the words around it
FURTHER = 16            # frames more, and that up to three times, before it is decided about what may be the name of an app
BLIP = 3                # frames of something like a voice that are no word yet: a shot in a game, a drum
DONE = 22               # and after which he has said what he wanted
EARLY = 6               # and after which it is read already, so that the words are there when he is done
LATE = .35              # seconds after he lets go of the key in which a word from before that may still come in, as in dictate.py
LONG = 28 * RATE // FRAME       # frames the speech model can read in one go
PATIENCE = 8            # seconds he has to go on after the phrase, if no call comes up
SHARE = .015            # of the whole processor, at most, for looking at what is said while a television is on
FITS = -6.8             # how much less likely than the first words the phrase may be, as a logarithm. "Hey the user" came out at -6.1 or better, but for one voice that swallows it, and "Hey Trip" at -7.6

# "Hater, compare this price" and "Hey, Kurt, send the invoice" were his phrase as well: the model would rather write a word that it knows. So what each of them would weigh without
# any sound is taken off, and only the sound is left. Of the phrase itself that was 12 to 27, in a quiet room, across it, and in a game or music, and beside the written words -1 at worst: a name that was really said, "Hey Trip", is
# 2 to 9 better than the phrase. One word in the place of the whole phrase is less likely to be what he said, and may be better by 4
SOUNDS, BESIDE, BESIDE_ONE, LEAST = 10.5, -2, -5, -12.5
LARGE = 8               # so much more it takes with a large model: that one writes names down as they are said, and the phrase is even less likely to it without any sound
ALONE_FRAMES = 42       # frames of voice, with the start of the breath, that the phrase alone takes at most
ALIKE_SOUND = .7        # how far the written words may be from the phrase, by the letters, for that to be asked

# An app's name after "Hey" is often written down wrong: "Hey homies", "8, use T3 code". So the model is also asked how well the address itself fits the sound, beside the words it
# wrote for the same moment, as a logarithm. In six hours of meetings, reading, videos and noise nothing came above -12, and nothing above -14 for T3 Code. What sounds alike gets far more, see ALIKE
SURE = dict(hermes=-8, omp=-9, t3=-11.5)
CLOSE = 4               # so near to it a second, better look is taken, and the middle of both counts
SURER = 1.5             # and so much above that for one to three words alone: "Hey, oh my, please be careful" is written "Hey OMP, please be careful", at -7.8 and below
NAMELY = dict(hermes=42, omp=47, t3=65)      # frames of voice, with the start of the breath, that the name alone takes at most. Slow speakers, 300 names
FASTEST = 25            # letters in a second. What the model makes up out of a breath is a single long "Bzzzz"
ALIKE = "Hey Herman", "Hey, oh, empty"       # what fits such a sound better than the name of an app is not one
MAYBE = -15             # a bit more sound may tell. So far down as -20 where the first word looks like a "Hey" that was cut off
HEYISH = re.compile(r"(?i)\W*(?:hey|hay|hi|heh|h|a|at|and|hate|hail|hair|pay|8|18|80|83)\b")
PLAIN = -4              # beyond any doubt
NAMED = -14             # enough where the name itself is written down, only not the "Hey"
UNLIKE = 2              # so much more it takes where the words that were written do not even sound like the address

# In a call the model has the whole sentence, and the same question is asked of that. For small.en: how well the address has to fit, and by how much better than his own phrase or a friend's name.
# In between he is asked: "For OMP?"
CERTAIN, PERHAPS = (-9, 7, -13), (-11, 0, -14)
ALIKE_WRITTEN = .65     # how far the written words may be from an address, by the letters, to be worth a look: that is every fourth sentence, and nineteen of twenty addresses
NEAR = 200              # so much of the sound, four seconds, is looked at. All of it would take seven times as long
SHORTEST = 1.35         # seconds that a request takes with the name in front of it. What the model finds behind a shorter one it makes up

HISS = np.random.default_rng(1).normal(0, .001, 30 * RATE).astype(np.float32)


def preference(text):
    """Require an explicit instruction about listening between calls."""
    match = re.fullmatch(r"(?i)(?:please[ ,]+)?turn (on|off) (?:my )?start phrase listening(?: between calls)?[.!]?", " ".join(text.split()))
    return match[1].lower() == "on" if match else None


def usable(phrase):
    """Why this cannot be the phrase, or nothing. A short one is said all day, and a stop or a yes has to stay what it is."""
    if len(likely.sound(phrase)) < 5 or len(phrase.split()) < 2:
        return "Too short to be safe. Take two or three words"
    if len(phrase) > 40 or len(phrase.split()) > 6:
        return "Too long. Take two or three words"
    if likely.short(phrase) and not set(words.clean(phrase)) <= words.FILLER:         # "Hey the user" is nothing by itself
        return "That already means something. Take other words"


VERB = re.compile(r"(?i)(?:turn|type|tap|tell|try|take|play|open|close|put)$")      # "Hey, turn it up" is his phrase with half of it lost, and what he wants begins at "turn"
TURNS = re.compile(r"(?i)(?!turn\b)|turn (?:(?:it|this|that|these|those|them|the|my|off|on|up|down|left|right|to|back|around|over|everything|all)\b|(?!(?:turn|scroll|put|pile|page|tell|what)\b).*\b(?:on|off|up|down)(?:,? please)?\W*$)")     # "Hey, turn open Discord" and "Hey, turn stop" is the whole phrase, written down wrong
AGAIN = .2              # how far the phrase may be off where it is only looked for a second time: "Hey Terp! Hey Turb, what time is it?"


def monitor_ready(monitor, began, *, verified_hold=False):
    """Was this monitor running when the sound began? No audio comparison here."""
    if getattr(monitor, "failed", None):
        return False
    if not getattr(monitor, "required", False):
        return True
    since = getattr(monitor, "monitor_since", None)
    return (monitor.on or verified_hold) and since is not None and began >= since


def clear_source(monitor, began, ended):
    """A disconnected monitor cannot certify silence, even during a restart."""
    return monitor_ready(monitor, began) and monitor.theirs(began, ended) is False and monitor_ready(monitor, began)


ALONE = re.compile(r"(?i)\W*(?:please )?(?:open|launch|open up|show me)\W*")


def unglued(text, phrase):
    """"Hey, TerpType hello everyone": the phrase and his first word, written as one."""
    own = r"\W*".join(map(re.escape, phrase.split()))
    return re.sub(rf"^(\W*(?i:{own}))(?=[A-Z][a-z])(?!Pilot)", r"\1 ", text)


def begins(text, phrase):
    """Do the written words begin with something like his phrase?"""
    one, said = likely.Sounds([phrase]), text.split()
    return any(one.near(likely.sound(" ".join(said[:k])))[0] <= .45 for k in range(1, min(len(said), len(phrase.split()) + 2) + 1))


def behind(text, phrase):
    """What he said after the phrase, however the model wrote the phrase down."""
    one, said = likely.Sounds([phrase]), text.split()
    for most in (.45, AGAIN):                   # some say it twice. But the first time it is known to be there, and "heat up the soup" behind it is a request
        far, n = min(((float(one.near(likely.sound(" ".join(said[:k])))[0]), k) for k in range(1, min(len(said), len(phrase.split()) + 2) + 1) if not words.is_stop(" ".join(said[:k]))), default=(1, 0))       # a stop is never part of it: "Hey Stella, hey, stop"
        if far > most:
            break
        tail = said[n:]
        last = said[n - 1]
        if last.lower() == "turn," and tail and not VERB.match(tail[0]) and TURNS.match("turn " + tail[0]):
            last = last[:-1]
        if far > AGAIN and tail and VERB.match(last) and TURNS.match(" ".join([last] + tail)):
            tail.insert(0, last)
        said = tail
    rest = re.sub(r"^\W+", "", " ".join(said))
    return rest[:1].upper() + rest[1:]


class Phrase:
    """The speech model, asked one thing: does this sound begin with his phrase?"""

    def __init__(self, model, phrase):
        from faster_whisper.tokenizer import Tokenizer
        self.heads = [(app, head, likely.Sounds([head])) for app, heads in addressed.HEADS.items() for head in heads]
        self.others = [("", x, likely.Sounds([x])) for x in (phrase, *ALIKE)]
        self.address, self.head, self.lead, self.again = "", "", -99.0, False       # the app that was named, how, how sure that is (0: the model wrote it down by itself), and whether a bit more sound would tell
        self.alone = False                      # was it only the name
        self.expects, self.nothing = {}, None   # see silent()
        self.large = len(model.feature_extractor.mel_filters) > 80
        self.model, self.phrase, self.names, said = model, phrase, likely.Sounds([phrase]), phrase.split()
        self.starts = likely.Sounds([" ".join(said[:k]) for k in range(1, len(said))])
        self.code = tongue.code
        self.tokens = Tokenizer(model.hf_tokenizer, model.model.is_multilingual, task="transcribe", language=tongue.code if getattr(model, "many", False) else "en")
        self.start = self.tokens.sot_sequence + [self.tokens.no_timestamps]
        self.slow = model.model.device == "cpu"
        self.wide = 1000 if self.slow else 3000         # without a graphics card it gets ten seconds instead of the usual thirty: a third of the work, and the first words are the same. With five a short "Hey OMP" is often lost

    def hears(self, sound):
        """True, False, or None: that may be the start of it, and he paused. "Pilot, wake up" is said like that."""
        self.address, self.head, self.lead, self.again = "", "", -99.0, False
        taken, said = self.writes(sound, self.wide)
        said = unglued(said, self.phrase)
        # Only while wake listening is already enabled. The settled, longer transcription has to name the same app, or the address has to fit all of the sound.
        self.address = addressed.wake_target(said)
        if self.address:
            self.head, self.lead = addressed.parts(said)[0], 0.0
        elif not getattr(self.model, "many", False):
            self.address = self.named(sound, taken, said)
        self.alone = bool(self.address) and not self.lead and not addressed.parts(said)[1]
        if self.address:
            return True
        said = said.split()
        heard = words.clean(" ".join(said))
        said = said[:1] if len(set(heard)) == 1 else said         # the small model writes a single word twice
        far, n = min(((float(self.names.near(likely.sound(" ".join(said[:k])))[0]), k) for k in range(1, min(len(said), len(self.phrase.split()) + 1) + 1)), default=(1, 0))
        if n == len(said) < len(self.phrase.split()) and self.starts.near(likely.sound(" ".join(said))).min() < min(.45, far):       # "Pilot, wakeup" is two words and yet all of it
            return None
        if far > ALIKE_SOUND or not n:
            return False
        heard = " ".join(said[:n])                      # it sounds alike. How well does the phrase itself fit the sound, beside these words?
        own = self.phrase + re.search(r"\W*$", heard)[0]
        fits, beside = self.weigh(taken, own), self.weigh(taken, heard)
        if far <= .45 and fits - beside > FITS:
            return True
        if fits - beside < LEAST or (sounds := fits - self.silent(own)) < SOUNDS:
            return False
        return sounds - beside + self.silent(heard) > (BESIDE if n > 1 else BESIDE_ONE) + LARGE * self.large

    def silent(self, text):
        """How likely the model thinks these words are at the start of a sentence, whatever it hears."""
        if (text, self.wide) not in self.expects:
            if len(self.expects) > 300:
                self.expects.clear()
            if self.nothing is None or self.nothing[0] != self.wide:
                from faster_whisper.audio import pad_or_trim
                self.nothing = self.wide, self.model.encode(pad_or_trim(self.model.feature_extractor(HISS[:2 * RATE])[:, :-1], self.wide))
            self.expects[text, self.wide] = self.weigh(self.nothing[1], text)
        return self.expects[text, self.wide]

    def writes(self, sound, wide):
        """What the model takes in of the sound, and its first words."""
        from faster_whisper.audio import pad_or_trim
        if self.slow:                           # after perfect silence, which only noise suppression makes, the small model loses the first words
            sound = sound + HISS[:len(sound)]
        taken = self.model.encode(pad_or_trim(self.model.feature_extractor(sound)[:, :-1], wide))
        got = self.model.model.generate(taken, [self.start], beam_size=1, max_length=len(self.start) + max(14, 4 * len(self.phrase.split()) + 6))[0]
        return taken, self.tokens.decode(got.sequences_ids[0]).strip()

    def compared(self, taken, said, wide):
        """How well each address fits the sound beside the words the model wrote, those of the apps first; and how well by itself."""
        said, every = [" ".join(said.split()[:k]) for k in range(1, min(6, len(said.split())) + 1)], [*self.heads, *self.others]
        beside = [min(((float(sounds.near(likely.sound(x))[0]), n) for n, x in enumerate(said)), default=(1, -1)) for _, _, sounds in every]
        weight = self.weighs(taken, [head for _, head, _ in every] + said, wide)
        return [weight[i] - (weight[len(every) + n] if said else 0.0) - UNLIKE * (far >= .6) for i, (far, n) in enumerate(beside)], weight[:len(every)]

    def fits(self, taken, said, wide):
        """The app whose address fits the sound best, that address, and how well."""
        leads, _ = self.compared(taken, said, wide)
        best = max(range(len(self.heads)), key=leads.__getitem__, default=-1)
        return (self.heads[best][0] if leads[best] > max(leads[len(self.heads)], max(leads[len(self.heads) + 1:]) - 1.5) else "", self.heads[best][1], leads[best]) if self.heads else ("", "", -99.0)         # or it is his own phrase, or a friend

    def named(self, sound, taken, said):
        """Does it begin with "Hey" and the name of an app, though the model wrote something else?"""
        app, self.head, self.lead = self.fits(taken, said, self.wide)
        if self.lead > NAMED and (loose := addressed.loosely(said)):
            self.head = addressed.parts(loose)[0]
            return addressed.wake_target(loose)
        if self.slow and app and SURE[app] >= self.lead > SURE[app] - CLOSE:      # with all of its room the model hears a little better, and that is rarely needed
            app, self.head, more = self.fits(*self.writes(sound, 3000), 3000)
            self.lead = (self.lead + more) / 2
        if app and self.lead > SURE[app]:
            # A long, unlikely sentence can lose to "Hey Hermes" in the comparison without sounding anything like it: "integrate ..." in a meeting. "Hey, homies" and a run-together address stay
            return "" if app == "hermes" and not HEYISH.match(said) and not begins(said, self.head) else app
        self.again = self.lead > (MAYBE - 5 if HEYISH.match(said) else MAYBE)
        return ""

    def called(self, taken, said):
        """In a call: the app whose name the sentence begins with, though the model wrote something else, and is that certain? taken: what the model took in when it wrote it."""
        leads, alone = self.compared(np.ascontiguousarray(np.array(taken)[:, :NEAR]) if self.slow else taken, said, 3000)
        best = max(range(len(self.heads)), key=leads.__getitem__)
        fits = leads[best], leads[best] - max(leads[len(self.heads):]), alone[best]
        self.address, self.head, _ = self.heads[best]
        self.lead = min(-.01, leads[best])
        enough = [all(x > y for x, y in zip(fits, limits)) for limits in (CERTAIN, PERHAPS)]
        return self.address if enough[1] else "", enough[0]

    def request(self, sound, first):
        """All of it, read behind the address that fitted the start, for when the model writes something else in its place. Nothing if that does not fit after all. first: its first seconds."""
        if not self.lead:                       # it was written down plainly the first time, and now it is not: it has to fit as well
            found, head, lead = self.fits(*self.writes(first, self.wide), self.wide)
            if not found or lead <= SURE[found]:
                return ""
            self.head, self.lead = head, lead
        said = self.reads(sound, self.head)
        return said if addressed.wake_target(said) else ""

    def reads(self, sound, head):
        """The words, when it is known that they begin with these."""
        short = getattr(self.model, "short", None)
        if short:
            short.on = True
        try:
            got = list(self.model.transcribe(sound, language=tongue.code if getattr(self.model, "many", False) else "en", beam_size=1, without_timestamps=True, condition_on_previous_text=False, temperature=0, prefix=head if "use" in head else head + ",")[0])
        finally:
            if short:
                short.on = False
        if not got or min(p.avg_logprob for p in got) < ears.MIN_LOGPROB:
            return ""
        return ears.clean(ears.unlooped(" ".join(p.text.strip() for p in got), len(sound) / RATE))

    def rest(self, sound):
        """All of it, read behind his phrase, for when the model wrote something else in its place."""
        got = self.reads(sound, self.phrase)
        return got if begins(got, self.phrase) else ""

    def weigh(self, taken, text):
        return self.weighs(taken, [text], self.wide)[0]

    def weighs(self, taken, texts, wide):
        """How likely each of them is for this sound, as a logarithm."""
        long, text, start = min(wide // 2, 2 * taken.shape[1]), [self.tokens.encode(" " + x) for x in texts], self.tokens.sot_sequence         # ears.brisk() may have left filling out, and it refuses to look further than the sound goes
        if self.slow and len(texts) > 1:        # all at once is five times as quick on the processor
            from ctranslate2 import StorageView
            got = self.model.model.align(StorageView.from_array(np.repeat(np.array(taken), len(texts), 0)), start, text, [long] * len(texts))
        else:
            got = [self.model.model.align(taken, start, [x], [long])[0] for x in text]
        return [float(np.log(np.maximum(x.text_token_probs, 1e-9)).sum()) for x in got]


class Called:
    """In a call: "Hail on paycheck, to build" was "Hey OMP, check the build". One of these belongs to one pair of ears, and only their thread asks it."""

    def __init__(self, session):
        self.s, self.judge = session, None
        self.names = [likely.Sounds([head]) for heads in addressed.HEADS.values() for head in heads]

    def like(self, wrote):
        """Do the written words begin a little like an address? That costs next to nothing, and most sentences do not."""
        some = [likely.sound(" ".join(wrote.split()[:k])) for k in range(1, min(6, len(wrote.split())) + 1)]
        return bool(HEYISH.match(wrote)) or any(one.near(x)[0] <= ALIKE_WRITTEN for one in self.names for x in some)

    def __call__(self, model, sound, text):
        """The words, with the address in its usual spelling if there is one for certain. And if there may be one, what they would be then.
        No words: what the model wrote was too uncertain to count. With an address it does, and otherwise it stays nothing."""
        kept = getattr(model, "kept", None)
        taken, wrote = getattr(kept, "sound", None), getattr(kept, "wrote", None)
        if taken is None or not wrote or addressed.wake_target(text) or addressed.mine(self.s, text or wrote) or turns.settled(text or wrote) or not self.like(wrote):
            return text, ""
        own = getattr(self.s.wake, "own_phrase", "") or Wake.own_phrase
        if not self.judge or self.judge.model is not model or self.judge.phrase != own:
            self.judge = Phrase(model, own)
        app, certain = self.judge.called(taken, wrote)
        if app and (written := addressed.wake_target(addressed.loosely(wrote))) and written != app:         # the name itself was understood
            app, certain = written, False
        if not app or not certain and not re.match(r"(?i)\W*he\b", wrote) and not HEYISH.match(wrote) and addressed.mentions(text or wrote):         # "Hermes was a Greek god": that he said it is known
            return text, ""
        head = self.judge.head = addressed.HEADS[app][0]
        body = addressed.parts(self.judge.request(sound, sound[:5 * RATE // 2]))[1]
        if len(sound) / RATE < SHORTEST + ears.READ * FRAME / RATE:
            if words.clean(body) == words.clean(wrote):
                body = ""                       # only the name
            elif body and words.clean(body)[-1] not in words.clean(wrote):
                certain = False                 # a word behind the name, or it made one up
        elif not body:                          # his words behind it do not read well: he is asked, and they are not lost
            body, certain = behind(wrote, head), False
        full = addressed.plain(f"{head}, {body}" if body else head)
        return (full, "") if certain else (text or full, full)


class Wake:
    """One thread takes in the sound, so that what he does and what he says come in the order in which they happened."""

    hung_up = -1.0
    monitor_wanted = False
    own_phrase = "Hey Terp"                      # what the phrase is or would be, switched on or not

    def __init__(self, session):
        self.s, self.sound, self.phrase, self.told = session, queue.Queue(), "", None
        self.spoken = False                     # what the program is given now he has said, and not typed
        self.request = threading.local()        # a delayed spoken request must not cancel an unrelated typed one
        self.reading = self.handing = False     # is it at work on a piece of sound just now; or on what came of it
        self.mode = ""                          # "said": the phrase was heard, "held": the key is down. Until that is over, no other ears get the sound
        self.judge, self.spare, self.looked, self.renewed = None, 1.0, time.monotonic(), -999
        self.at = self.began = self.pressed = 0.0          # when the newest sound came in, the first of what was read last, and when the key went down
        self.fresh()
        threading.Thread(target=self.run, daemon=True).start()

    # ---- from outside ------------------------------------------------------
    def use(self, on, phrase):
        self.phrase, self.own_phrase = phrase if on else "", phrase
        self.look()

    def look(self):
        """Should it wait for the phrase now? Asked every two seconds; the bar opens and closes the microphone."""
        model = getattr(self.s.ears, "model", None)
        want = self.phrase if self.phrase and model and not getattr(model, "lacks", False) and native.locked() is False else ""
        # The monitor must start and retry while the microphone is still closed.
        self.monitor_wanted = bool(want)
        if want and not monitor_ready(self.s.speakers, time.perf_counter()):
            want = ""
        if not want and not self.mode:
            self.judge = None                   # it holds on to the model, and with it to the memory on the graphics card
        if want != self.told:
            if self.told and self.mode != "held":
                # Discard captured speech and queued requests even if wake is immediately re-enabled.
                self.hang_up()
            self.told = want
            self.s.push(t="wait", phrase=want, on=bool(self.phrase))
            if want:
                self.sound.put("ready")

    def listens(self):
        return bool(self.mode or self.told)

    def takes(self, data):
        """The microphone. True when the sound is for here and for nobody else."""
        if self.mode or self.told and self.s.state != "live":
            self.sound.put((time.perf_counter(), data))
            return True

    def press(self):
        """The key went down. Without a call his words are kept here until he lets go, because the call needs a second or two to come up."""
        if self.s.state != "live" and getattr(self.s.ears, "model", None) and not self.mode:
            self.pressed = time.perf_counter()
            self.catch("held", "Let go when done")
            self.sound.put("press")
            self.s.names.look()

    def release(self, held):
        if self.mode == "held":
            self.sound.put("release" if held else "tap")

    def hang_up(self):
        """He hung up in the middle of the request behind his phrase. What comes next needs a phrase of its own."""
        # It can still be looking for the start phrase, before mode is set.
        self.hung_up = time.perf_counter()
        self.sound.put((self.hung_up, b""))

    def close(self):
        self.sound.put(None)

    def hears_now(self):
        """Is he talking, or are his words being read? And how far has the sound been heard: this can be seconds behind the clock."""
        return self.handing or self.mode == "said" and self.loud > 0 and self.quiet < DONE + self.more(), self.at if self.reading or not self.sound.empty() else time.perf_counter()

    # ---- in the thread -----------------------------------------------------
    def run(self):
        while (x := self.sound.get()) is not None:
            self.reading = True
            try:
                self.take(x)
            except Exception as e:              # it goes on listening, and a call that is waiting for this gets its sound
                self.s.survive("wake", e)
                self.over()
                if self.s.state != "live" and time.monotonic() - self.renewed > 600 and getattr(self.s.ears, "model", None):
                    self.renewed, self.judge = time.monotonic(), None        # after a sleep the graphics card may have forgotten the model, and without a call nobody else would notice
                    self.s.ears.anew()
                    self.look()  # Withdraw the listener while the replacement model loads.
            self.reading = self.handing = False

    def fresh(self):
        self.before, self.kept, self.rest = collections.deque(maxlen=SOFT), [], np.zeros(0, np.float32)
        self.loud, self.quiet, self.usual, self.close_by, self.deaf, self.said = 0, 0, 0.0, 0, False, []
        self.former, self.stale = "", False     # what was read in the first pause behind his last loud word; is there more sound since
        self.softly, self.unread, self.room = 0, 0, 0.0      # frames since his last loud one; those that came after his words were read; how loud it was before he began
        self.guess, self.ahead, self.voiced = None, False, False      # what he has said up to this pause; was it read ahead in this one; was the last frame a voice, however soft
        self.extra_name = self.opened = self.lead = 0
        self.behind = self.faint = self.calm = 0        # frames far below his loudest word, and how many of them were quiet in a row; and those that may be a voice, but not a loud one, since his words were read
        self.wrote = [], 0, 0                   # what was read in his last pause, how much of a voice there was by then, and where that pause began
        self.caller, self.lead_in = [], 0       # the sound of the phrase itself, and how much of what is kept that is
        self.sounded = []                       # the sound of what he has said last, without the quiet behind it
        self.still, self.parts, self.onset, self.address = [], [], None, ""       # which frames of what is kept are quiet; what is read already of a very long request, and when that began; the app it is for
        self.talks, self.top, self.lately = None, 0.0, collections.deque(maxlen=4)       # the loudest moment of this breath, as in ears.py
        self.hushed = 0
        self.was_read = None, ""                # see heard()
        self.unnamed = False                    # was his phrase nowhere in what was written down of his request
        self.his, self.overs, self.stood = None, [], 0          # something plays under his request: what takes that out, see hiswords.py; how far each frame of what is kept stands above it; and frames since he was last heard over it

    def catch(self, mode, sub=""):
        self.mode = mode
        self.s.push(t="catch", on=True, sub=sub)

    def over(self, tail=()):
        """The usual ears take it from here, with everything that came in meanwhile. tail: the last quiet moment, in which his next word may begin."""
        if len(tail):                           # a voice that was read already is not passed on: the end of his own sentence, heard once more by itself, came out as "Yeah."
            calm = next((n for n, still in enumerate(reversed(self.still)) if not still), len(self.still))
            keep = max(calm, self.unread)
            tail = [*tail[max(0, len(tail) - keep):], self.rest]
        live = self.s.state == "live"
        self.fresh()
        if live and len(tail):
            self.s.ears.feed((np.concatenate(tail) * 32768).astype(np.int16).tobytes(), self.at)
        for self.mode in (self.mode, ""):       # once more after the door is shut, for what came in between
            while live and not self.sound.empty():
                x = self.sound.get()
                if x is None:                   # the end of it all
                    return self.sound.put(x)
                if isinstance(x, tuple) and x[0] > self.hung_up:
                    self.s.ears.feed(x[1], x[0])
        self.s.push(t="catch", on=False)

    def take(self, x):
        if x == "ready":                        # with a speech server as his ears, this PC's own model is loaded only now
            if self.s.ears.model and not ears.own(self.s.ears.model):
                self.s.push(t="note", text="The start phrase needs a speech model on this PC, and there is none")
                self.look()  # Loading local speech marked this model unavailable.
            return
        if x == "press":
            return self.fresh()
        if x in ("release", "tap"):
            if self.mode == "held":
                if x == "release":
                    self.still_coming()
                    if text := self.read():
                        self.hand(text)
                self.over()
            return
        was, (self.at, x) = self.at, x
        if self.at <= self.hung_up:
            if self.at == self.hung_up and self.pressed <= self.hung_up:
                self.over() if self.mode else self.fresh()
            return
        if not self.mode and self.kept and self.at - was > 1:       # a call or a dictation had the microphone meanwhile: what he began before it is no part of what he says now
            self.fresh()
        if self.mode == "held" and self.at < self.pressed:      # from before the key, and still here because this PC's own model took long to load. Read in one go, it would reach his speech server
            return
        samples = np.frombuffer(x, np.int16).astype(np.float32)
        samples /= 32768
        self.rest = np.concatenate((self.rest, samples)) if len(self.rest) else samples
        while len(self.rest) >= FRAME and self.at > self.hung_up:
            frame, self.rest = self.rest[:FRAME], self.rest[FRAME:]
            if self.mode == "held":
                self.holds(frame)
            elif self.mode == "said":
                self.goes_on(frame)
            elif self.told and self.s.state != "live":
                self.waits(frame)

    def still_coming(self):
        """He let go. The last bit of what he said before that is still on its way from the microphone: until a tenth of a second without a voice has come in, or for LATE."""
        until, calm, later = time.perf_counter() + LATE, 0, []
        while calm < 3 and self.mode and self.at > self.hung_up and (left := until - time.perf_counter()) > 0:
            try:
                x = self.sound.get(timeout=left)
            except queue.Empty:
                break
            if isinstance(x, tuple):
                self.take(x)
                calm = calm + 1 if self.quiet and not self.voiced else 0
            else:
                later.append(x)
        for x in later:
            self.sound.put(x)

    def read(self):
        """Everything he has said since the key went down or the phrase began."""
        self.began = self.since_first() if self.onset is None else self.onset
        if self.guess is not None:
            self.said.append(self.guess)
        elif self.kept:
            self.said.append(self.heard())
        return " ".join(x for x in self.said if x)

    def holds(self, frame):
        """While the key is down. People stop talking a moment before they let go: that moment is enough to read what he said, and if nothing more comes it need not be read again."""
        self.kept.append(frame)
        on, level = self.talking(frame)
        self.loud, self.quiet = self.loud + on, 0 if on else self.quiet + 1
        if on or self.voiced or level > .25 * self.top:         # anything that may be a word, or is only a bump: then all of it is read when he lets go
            self.guess = None
        self.ahead = self.ahead and not on      # once for each pause
        if len(self.kept) >= LONG:
            self.said = [self.read()]
            self.kept, self.guess, self.ahead, self.loud = [], None, False, 0
        elif not self.ahead and self.quiet >= EARLY and self.loud > 3:
            self.ahead = True
            self.guess = ears.read(self.s.ears.model, np.concatenate(self.kept), self.s.names)

    def since_first(self):
        return self.at - len(self.kept) * FRAME / RATE

    def talking(self, frame):
        level = float(np.sqrt(np.mean(frame * frame)))
        self.lately.append(level)
        # Below the onset floor a frame cannot begin a phrase. After a quiet
        # second park the detector in its fresh state (as in ears.voices).
        # waits still keeps the lead-in. Never skip inside a breath or a key hold.
        if not self.mode and not self.kept and not self.deaf and level <= .002:
            if self.hushed == 32:
                self.voiced = False
                return False, level
            self.hushed += 1
        else:
            self.hushed = 0
        if not self.talks or self.hushed == 32:
            self.talks = ears.voices() or (lambda frame: float(np.sqrt(np.mean(frame * frame)) > .01))
        # Far behind this voice a video or a television goes on: that does not keep his request open. Nor the breath before it, but of the phrase itself every sound counts
        sure = self.talks(frame)
        self.voiced = sure > .35
        on = sure > (.35 if self.kept else .4) and level > max(.002, .25 * self.top if self.mode or self.deaf else 0)
        self.top = max(self.top if self.kept or self.deaf else 0.0, min(self.lately)) if on else self.top
        return on, level

    def waits(self, frame):
        """Only the first moment of every breath is looked at, once. So a television costs a look at each sentence, and a quiet room nothing."""
        on, level = self.talking(frame)
        if not self.kept:
            self.before.append(frame)
            if self.deaf:                       # the rest of a breath that did not begin with it. Somebody much closer may talk over that
                self.quiet = 0 if on else self.quiet + 1
                self.close_by = self.close_by + 1 if on and level > 3 * self.usual else 0
                if self.quiet < REST and self.close_by < 3:
                    return
                self.deaf, self.loud = False, 0
            self.loud = self.loud + 1 if on else 0
            if self.loud >= 2:
                self.kept, self.quiet, self.levels, self.close_by = self.onset_of(list(self.before)), 0, [], 0
                self.still = [False] * len(self.kept)
                self.room = float(np.median([np.sqrt(np.mean(x * x)) for x in list(self.before)[:-3]] or [0.0]))
                self.extra_name = self.opened = self.lead = 0      # opened: loud frames of a first word that is held; lead: frames up to where he goes on, which take nothing from the look at the rest
            return
        self.kept.append(frame)
        calm = not (on or self.voiced or level > max(.002, .25 * self.top))        # "Hermes" behind a pause: loud enough, and the voice detector does not know yet what it is
        self.still.append(calm)
        self.loud, self.quiet = self.loud + on, 0 if on or self.opened == self.loud and not calm else self.quiet + 1
        # The detector can stay on through a quiet syllable and bring the median far down. Before throwing away the start, the new voice must
        # stand out from the earlier sustained loudness too. Only at the start of the rise: on the fourth frame top already includes the new voice.
        nearer = on and len(self.levels) > 8 and (self.close_by or level > 3.5 * self.top) and level > 3.5 * ears.usual(self.levels)
        self.close_by = self.close_by + 1 if nearer else 0
        if self.close_by == 4:                  # somebody much closer talks over what was going on behind: the breath is his, from here. In one voice, too, a word is louder than the last, but not so much
            self.kept, self.still, self.levels, self.loud, self.close_by, self.opened, self.lead = self.kept[-9:], self.still[-9:], [], 4, 0, 0, 0
        if on:
            self.levels.append(level)
        if self.opened == self.loud:            # nothing more yet
            self.lead = len(self.kept)
            if self.quiet > HELD or self.lead > 4 * HELD:
                self.kept = []
                self.before.clear()
            return
        full = len(self.kept) - self.lead > 24 + 3.5 * len(self.phrase) + self.more() + self.extra_name
        if self.quiet == REST or full:
            if self.over_it(24 + 3.5 * len(self.phrase)):
                return
            # A video on this PC does not begin a call. That is asked before the look, which can take seconds on a busy PC: what was playing is only remembered for eight. And where nobody can tell, he says it again
            if not full and not self.opened and self.loud <= 7:
                self.opened, self.lead = self.loud, len(self.kept)      # too short to look at, but a quick "Hey" is no longer than that. Only what follows gets it looked at
                return
            heard = self.loud > 7 and self.source() and self.affords() and self.finds()
            if self.at <= self.hung_up or self.s.state == "live" or self.mode:
                return                          # Talk, Stop or hang-up while the model was looking
            if heard and monitor_ready(self.s.speakers, self.since_first()):
                return self.woke()
            again = getattr(self.judge, "again", False)
            if full and again and self.extra_name < 3 * FURTHER:
                self.extra_name += FURTHER
                return
            if (heard is None or again or self.loud <= WORD) and not full and len(self.kept) < 4 * HELD:
                self.opened, self.lead = self.loud, len(self.kept)
                return
            unknown = not self.his and self.at - getattr(getattr(self.s, "speakers", None), "sounding", -99.0) < 1        # that was what plays, before it is known how it arrives: he may begin over it at any moment
            self.usual, self.deaf, self.close_by = max(.7 * self.usual, ears.usual(self.levels) if self.levels else 0.0), not unknown, 0       # the loudest of the last few
            self.kept = []
            self.before.clear()

    def source(self):
        """Did what is kept come from somebody in the room? Where he stands above all that this PC plays, that is known."""
        return monitor_ready(self.s.speakers, self.since_first()) if self.his else clear_source(self.s.speakers, self.since_first(), self.at)

    @staticmethod
    def onset_of(before):
        """The frames from the start of a breath: the last eight, and what stands out from the room just before them."""
        levels, n = [float(np.sqrt(np.mean(f * f))) for f in before], 8
        floor = max(.002, 4 * sorted(levels)[len(levels) // 4])
        for k in range(9, len(levels) + 1):
            if levels[-k] > floor and k <= n + 6:
                n = min(k + 2, len(levels))
        return before[-n:]

    def finds(self):
        """Does what is kept begin with it? Behind a word that stood alone, such as a cough or "Okay", it may begin there."""
        heard = self.hears(self.tight(0))
        if heard is False and self.opened and self.lead < len(self.kept) - 8:
            if heard := self.hears(self.tight(at := max(0, self.lead - 8))):
                self.kept, self.still = self.kept[at:], self.still[at:]
        return heard

    def tight(self, at):
        """What is kept from there on, with every long pause cut to a short one."""
        some, calm = [], 0
        for frame, still in zip(self.mine()[at:], self.still[at:]):
            calm = calm + 1 if still else 0
            if calm <= GAP:
                some.append(frame)
        return np.concatenate(some)

    def affords(self):
        """Without a graphics card a look costs the processor half a second, so there are only so many of them. Somebody clearly louder than the television always gets one."""
        now = time.monotonic()
        self.spare, self.looked = min(1.0, self.spare + SHARE * (now - self.looked)), now
        return self.spare > 0 or bool(self.levels) and ears.usual(self.levels) > 1.5 * self.usual

    def hears(self, sound):
        model, start = ears.own(self.s.ears.model), time.process_time()
        if not model:
            return False
        judge = self.judge
        if not judge or judge.model is not model or (judge.phrase, judge.code) != (self.told, tongue.code):
            judge = self.judge = Phrase(model, self.told)
        yes = judge.hears(sound)
        self.spare = max(-.5, self.spare - (time.process_time() - start) / (os.cpu_count() or 4))      # one slow look on a busy PC does not make it deaf for minutes
        return yes

    def woke(self):
        self.catch("said")
        self.called = self.told
        self.caller, self.lead_in = list(self.kept), len(self.kept)
        self.address = getattr(self.judge, "address", "")
        self.since, self.first, self.quiet, self.loud = time.monotonic(), True, min(self.quiet, REST), 0
        self.guess, self.ahead = None, False
        self.overs, self.his = [99.0] * len(self.kept), None
        if self.apart(len(self.kept)):          # something plays, and he was found in it: from here on every sample of that is taken out, also behind his phrase
            self.kept, self.overs = self.his.take(len(self.kept))
            self.top = max((float(np.sqrt(np.mean(f * f))) for f, on in zip(self.kept, hiswords.runs(self.overs)) if on), default=self.top)
            self.quiet = min(next((n for n, on in enumerate(reversed(hiswords.runs(self.overs))) if on), 0), REST)
        self.spare = 1.0                        # that was no television. On a slow PC the looks at a few requests in a row would else make it deaf for the next one
        self.s.brief()
        self.s.push(t="woke")

    def apart(self, n):
        """Does another program play under the last n frames? Then what takes its sound out is there from now on."""
        if not self.his and (follow := getattr(getattr(self.s, "speakers", None), "follow", None)):
            self.his = follow(self.at, len(self.rest) + n * FRAME)
        return self.his

    def over_it(self, enough):
        """Before a look, while another program is heard: is he in there, and where does he begin? True: there is nothing to look at yet. enough: so many frames a look needs, if he goes on."""
        self.his = None
        if self.at - getattr(getattr(self.s, "speakers", None), "sounding", self.at) > 1 or not self.apart(len(self.kept)):
            return False
        if not self.his.certain:                # nobody can tell, or not yet: then as it always was
            self.his = None
            return False
        clean, self.overs = self.his.take(len(self.kept))
        runs = np.flatnonzero(hiswords.runs(self.overs))
        first = max(0, int(runs[0]) - hiswords.AROUND) if len(runs) else len(clean) - hiswords.AROUND
        if first > 0:                           # only what plays, up to there
            self.kept, self.still, self.levels = self.kept[first:], self.still[first:], self.levels[-len(runs):] if len(runs) else []
            clean, self.overs = clean[first:], self.overs[first:]
            self.loud, self.opened, self.lead, self.close_by, self.extra_name = len(runs), 0, 0, 0, 0
            self.top = max((float(np.sqrt(np.mean(clean[i - first] ** 2))) for i in runs), default=0.0)
        if not len(runs) or first > 0 and self.quiet < REST and len(self.kept) < enough:
            if not len(runs) and self.quiet >= REST:
                self.kept = []
            return True
        self.kept = clean
        return False

    def mine(self):
        """What is kept, and only his moments of it. Between them nothing is left of what plays: the model would write that down as well, however soft it is."""
        if not self.his:
            return self.kept
        over = self.overs[-len(self.kept):]
        his = hiswords.moments(over)
        return [f if on else HISS[:FRAME] for f, on in zip(self.kept, his)]

    def more(self):
        """Quiet frames that he gets on top, if he asked for more time to speak."""
        return round(words.extra() * RATE / FRAME)

    def stops(self):
        """A stop does not wait for his longer pause to be over. The words are looked at once more then, and dropped here."""
        self.said, text = [], self.read()
        self.said = []
        return words.is_stop(behind(text, self.called) if self.first else text)

    def words_of(self, text):
        text = behind(text, self.called) if self.first and not self.address else text
        return addressed.parts(text)[1] if self.address else text

    def answer(self, text):
        """A stop, a yes or a no, and nothing else: a no in the middle of a request, "check the build. No wait, ask OMP instead", is part of what he wants."""
        said = self.words_of(text)
        return "stop" if words.is_stop(said) else words.verdict(said) if words.only_answer(said) else None

    def surest(self, text):
        """More of the quiet behind a word can make the model write nothing at all, or something else. What it wrote at his first pause is not lost by that, least of all a stop, a yes or a no."""
        if not self.former or text == self.former:
            return text
        final = self.words_of(text)
        said = words.clean(final)
        if not said:
            return self.former
        # Two readings of one breath disagree. A stop takes precedence over
        # either answer, and a refusal over a yes, whichever came first.
        early = self.answer(self.former)
        if early is None or words.is_stop(final):
            return text
        if words.verdict(final) is False and early != "stop":
            return text
        if early is not True and words.only_answer(final) or not set(words.clean(self.words_of(self.former))) & set(said):
            return self.former
        return text

    def heard(self):
        """What he has said so far. Over a video that is not read again if he did not stand above it since the last time: each reading makes him wait."""
        if not self.his:
            return self.reads()
        loud = np.flatnonzero(hiswords.runs(self.overs))
        last = int(loud[-1]) if len(loud) else -1, len(self.overs) - len(self.kept)       # his last moment, and where what is kept begins
        if self.was_read[0] != last or not self.was_read[1]:
            self.was_read = last, self.reads()
        return self.was_read[1]

    def reads(self):
        """All of it read in one go. The address that called keeps its place, also where the model writes it down as something else now."""
        sound, calling = np.concatenate(self.mine()), self.mode == "said" and self.first and self.address and not self.parts
        voiced = sum(not x for x in self.still)
        goes_on = calling and (self.loud > 7 or voiced > NAMELY[self.address])        # a short request is often over before it wakes, and loud counts from there
        if calling and not self.loud and self.judge.alone and not goes_on:
            return addressed.HEADS[self.address][0]             # nothing came behind it yet
        text = "" if calling and 0 > self.judge.lead > PLAIN else ears.read(self.s.ears.model, sound, self.s.names)        # the name was written down as something else before, and will be again
        if not calling:
            text = unglued(text, self.called) if self.mode == "said" and self.first else text
            if self.mode == "said" and self.first and not self.address and not self.parts and (not begins(text, self.called) if text else voiced > ALONE_FRAMES):
                text = self.judge.rest(sound) or text       # "Hey, Kurt, send the invoice": the sound was his phrase, and only what is behind it is what he wants. Or it was too unsure of all of it
            return text
        if not addressed.wake_target(text) and addressed.wake_target(loose := addressed.loosely(text)) == self.address:
            text = loose
        named = addressed.wake_target(text)
        if named and named != self.address:
            text = ""                           # two different names in the same words: he is asked
        elif not named or goes_on and addressed.salutation(text):
            again = self.judge.request(sound, self.tight(0)[:5 * RATE // 2])
            head, body = addressed.parts(again)
            text = (again if self.loud or self.said_so(body, voiced) else head) or (text if named else "")
        return addressed.plain(text) if text else addressed.HEADS[self.address][0]

    def said_so(self, body, voiced):
        """Did he say these words behind the name, or did the model make them up out of a breath, or the name out of other words? A stop always counts."""
        letters = len(re.sub(r"\W", "", body))
        return (len(words.clean(body)) > 3 or words.is_stop(body)
                or 2 < letters <= FASTEST * voiced * FRAME / RATE and "*" not in body and self.judge.lead > SURE[self.address] + SURER)

    def half(self, text):
        """Is there more to come: only the address yet, or a sentence that breaks off? Then he gets the time that he gets everywhere else."""
        head, body = addressed.parts(text)
        calm = self.quiet * FRAME / RATE - words.extra()
        if not self.address:                    # his own phrase: only what he wants counts, and "Open." is no more than a beginning
            body = behind(text, self.called)
            return calm < (words.HALF if ALONE.fullmatch(body) else words.promises(body)) and bool(words.clean(body))
        one = len(words.clean(body)) == 1 and not self.loud and not words.is_stop(body)        # "Check." may be all that has come of it so far
        return calm < (addressed.OPENING_WAIT if not body or one else words.promises(body))

    def goes_on(self, frame):
        """After the phrase: what he wants, in the same breath or the next one, until the call is up and he is quiet."""
        over = 99.0
        if self.apart(1):
            (frame,), (over,) = self.his.take(1, self.at, len(self.rest))
        self.kept.append(frame)
        self.overs.append(over)
        on, level = self.talking(frame)
        if self.his:
            self.stood = 0 if hiswords.runs(self.overs[-4:]).any() else self.stood + 1
            still = self.stood < EARLY or self.stood < ears.BEHIND and np.clip(self.overs[-9:], -6, 12).mean() > hiswords.MAY
            on, self.voiced = on and still, self.voiced and still       # what plays is no word of his, however loud
        self.calm = 0 if self.voiced or level > .25 * self.top else self.calm + 1
        self.behind = self.behind + 1 if self.calm < EARLY and sum(list(self.lately)[-3:]) < 3 * .45 * self.top else 0
        on = on and self.behind < ears.BEHIND       # a game or a song that goes on far behind him does not keep his request open, as in ears.py. But behind a pause he may go on more softly
        self.still.append(not (on or self.voiced))
        self.softly, self.unread = 0 if on else self.softly + 1, self.unread + 1
        soft = self.loud and self.voiced and max(self.softly, self.behind) <= ears.SOFT and level > max(.0007, .03 * self.top, 1.2 * self.room)       # his last words, said far more softly, as in ears.py. Longer than that it is somebody else
        self.loud, self.quiet = self.loud + on, 0 if on or soft else self.quiet + 1
        self.faint = 0 if on else self.faint + self.voiced
        if on or self.faint > BLIP:             # he goes on, or says a last word softly: then all of it is read once more
            self.guess = None
        if on:
            self.former, self.stale = "", False
        elif self.voiced and self.softly > EARLY:
            self.stale = True                   # there is more sound than was read
        self.ahead = self.ahead and not (on or soft)      # once for each pause, or a television would have it read all the time
        if (not self.ahead and self.quiet >= EARLY or self.softly == EARLY > self.quiet and not self.his) and (self.first or self.loud > 3):      # over a video he sinks below it in the middle of a word, and every reading makes him wait. What comes in meanwhile waits in the queue
            self.ahead = True
            self.guess, self.faint = self.heard(), 0
            if self.softly == EARLY:
                self.former = self.guess
            if self.first and not self.parts and self.quiet == EARLY:
                same = words.clean(self.guess) == self.wrote[0] != [] and self.loud - self.wrote[1] <= BLIP
                self.wrote = words.clean(self.guess), self.loud, self.wrote[2] if same else len(self.kept) - self.quiet
                self.quiet = len(self.kept) - self.wrote[2]         # not a word more: that was a shot or a beat, and he has been quiet all the time
        halt = False
        if self.softly == DONE > self.quiet and not self.parts and (self.first or self.loud > 3):     # somebody still says something softly. A stop, a yes and a no do not wait for that
            self.former = self.surest(self.heard()) if self.stale else self.former
            kind = self.answer(self.former)
            if halt := kind == "stop" or kind is not None and not self.more():
                self.guess = self.former
        if self.first and not halt and not self.parts and len(self.kept) < LONG and self.quiet >= DONE + self.more():
            if self.guess is None:
                self.guess, self.faint = self.heard(), 0
            if self.half(self.surest(self.guess)):      # what would go out, and that can be the earlier reading
                return
        if self.first and self.address and (len(self.kept) >= LONG or self.ahead and self.quiet == EARLY and len(self.kept) > .7 * LONG):       # a long one is read in pieces and goes on its way as one
            self.onset = self.since_first() if self.onset is None else self.onset
            self.parts.append(self.heard() if self.guess is None else self.guess)
            self.kept, self.loud, self.guess = [], 0, None
            return
        if halt or self.quiet >= DONE + self.more() and (self.first or self.loud > 3) or len(self.kept) >= LONG or self.more() and self.quiet == DONE and self.loud > 3 and self.stops():
            self.said, self.handing = self.parts, True
            text = self.read() if self.parts else self.surest(self.read())
            if self.first and not self.address:
                self.unnamed = not begins(text, self.called)
                text = behind(text, self.called)
            if not text and not self.first and (wrote := ears.vague(self.s.ears.model)):       # behind the request, and no call is up yet
                text = wrote if self.s.unsure(wrote) else self.s.unclear_words(wrote, self.began) or ""
            if not text:
                self.s.log("lost", why="nothing was read in it", seconds=round(len(self.kept) * FRAME / RATE, 1))
            self.sounded = self.mine()[:len(self.kept) - max(0, self.quiet - GAP)]
            self.lead_in = self.lead_in if self.first else 0
            self.first, self.kept, self.loud, self.guess, self.said, self.parts, self.onset, self.former = False, self.kept[-8:], 0, None, [], [], None, ""
            self.stale = False
            if addressed.parts(text)[1] if addressed.wake_target(text) else text:
                self.unread = 0                 # otherwise nothing came of that sound, and the ears of the call get what they always got
            if text and self.hand(text):
                self.since = time.monotonic()
                if self.s.voice.kind == "none" and not self.s.address_sent:         # no call will come: that was it
                    return self.over()
            self.handing = False
        if not self.first and not self.loud and self.quiet >= DONE:
            if self.s.state == "live" or time.monotonic() - self.since > (PATIENCE if self.s.voice.kind != "none" else addressed.RIGHT_BEHIND) + 2 * words.extra():
                return self.over(self.kept[-12:])
            self.kept = self.kept[-12:]

    def sifted(self, text, began, at):
        """The words of this request that are his, while something plays. "": none of them. None: that is in doubt, and too much to be done on a doubt."""
        over = self.overs[-round((at - began) * RATE / FRAME) - 1:]
        loud = np.flatnonzero(hiswords.runs(over))
        if self.unnamed and not self.address and len(loud) and loud[-1] - loud[0] <= ALONE_FRAMES - 8:
            return ""                           # "HATE UP": that was the phrase itself, written down wrong, and he said no more
        return hiswords.sift(self.his, over, text, began, at, lambda: ears.own(self.s.ears.model), 0 if self.address else ALONE_FRAMES - 8)

    def hand(self, text):
        """His words go the way of what he types. An answer is no request: the question is put again, and only what he says after that counts."""
        s, at, began = self.s, self.at, self.began
        text = addressed.plain(text)
        only = getattr(s, "onlyhis", None)      # a stand-in has none
        follow = self.mode == "said" and not self.lead_in and self.caller
        if only and only.on and (follow or self.mode == "said" and only.voices.known()) and at > self.hung_up and not words.is_stop(text) and not s.played(text, began, at):
            # Neither the wake phrase nor the previous request identifies the person saying these words.
            sound = np.concatenate(self.sounded[self.lead_in:]) if self.sounded[self.lead_in:] else np.empty(0, np.float32)
            m = only.heard(sound, text, began, at - self.quiet * FRAME / RATE, True)
            only.woke = m.who
            if m.who != "his":
                if onlyhis.brakes(text):
                    s.bar(text, began)
                if only.holds_pieces(text, [m]):
                    return True
        if at > self.hung_up and not s.played(text, began, at) and recall.of(s).take(text, began):      # "No, wait": about what he has just asked of an app
            return True
        text = addressed.joined(s, recall.of(s).opening() or text, not s.pending)
        if at <= self.hung_up or not words.clean(text) or words.is_um(text) or words.is_goodbye(text) and s.state != "live" or s.played(text, began, at):
            s.log("lost", why="from before, no words, or its own voice")
            return False
        checked = self.mode == "said" or addressed.candidate(s, text)
        monitor = s.speakers if checked else None
        if checked and self.his and self.mode == "said":
            text = self.sifted(text, began, at) if monitor_ready(monitor, began) else ""
            if text is None:                    # it would send, delete, buy or agree to something, and may not be his
                s.log("unclear", why="something played at the same time")
                s.speak(hiswords.CLOUDED)
                return True
        if checked and (not text if self.his and self.mode == "said" else not clear_source(monitor, began, at)):
            s.log("lost", why="something played at the same time")
            return False
        # Releasing Talk can close an already verified capture. A restart invalidates it.
        held, recheck = self.mode == "held", checked and not words.is_stop(text)
        def still():
            return at > self.hung_up and (not recheck or (
                monitor is s.speakers and monitor_ready(monitor, began, verified_hold=held)))
        if not still():
            s.log("lost", why="what this PC plays could not be told any more")
            return False
        p = s.pending
        if p and words.only_answer(text) and not words.is_stop(text):
            s.speak(p["question"])
            return True
        ended = at - self.quiet * FRAME / RATE
        rest = None if s.pending else addressed.follows(s, text, began)
        if rest == "":                          # it goes with the beginning, which has not left yet
            addressed.reaches(s, ended)
            return True
        if rest is False:
            s.speak(addressed.doubt(s, text))
            return True
        text = rest or text
        said = self.mode == "said" and (began, ended)
        plays = began - getattr(getattr(s, "speakers", None), "sounding", -1e9) < 2
        if only and not follow and not (only.on and only.voices.known()):
            only.woke = ""
        if only and not follow and said and self.sounded[self.lead_in:] and self.caller and not words.is_stop(text):
            if plays and not onlyhis.one_voice(np.concatenate(self.caller), np.concatenate(self.sounded[self.lead_in:])):
                s.log("lost", why="another voice than the one that said the phrase, and this PC plays something")
                return False
            if only.on and not only.voices.known():
                threading.Thread(target=only.by_phrase, args=(np.concatenate(self.caller if plays else self.sounded), plays or s.whose.aside(text, began), only.hands()), daemon=True).start()
        if said and self.sounded:               # he may go on, and then all of it is read again as one
            s.ears.keep(np.concatenate(self.sounded), began, ended)
            if not s.pending and s.adds_behind(text, began, ended):         # and that is what this is: the beginning is being thought about
                return True
        s.log("woke", how=self.mode)
        addressed.sent(s, text, ended)
        given = s.address_sent

        def does():
            if not still():
                return
            self.request.still = still          # checked again when it gets its turn in the queue
            self.request.said = said
            # The last captured frame predates recognition and any wait for this thread.
            self.request.entered = int(at * 1_000_000_000)
            self.spoken = True
            try:
                s.written(text[:4000])
            finally:
                self.spoken = False
                addressed.handed(s, given)
            s.moved = time.time()               # quiet begins after his work: he hears first how it went
        threading.Thread(target=does, daemon=True).start()
        return True
