"""Whose voice is that: his, somebody's whom he let in, or nobody's he knows? For orders. A yes to a card has rules of its own (whose.py), and none of them gets easier by this.

A small network by the 3D-Speaker project (his_voice.onnx, Apache 2.0) turns a phrase into 192 numbers, which lie close together for one voice. Only such numbers are kept, never a sound:
in one file, locked by Windows to his account. They are never sent, never logged, and "forget my voice" deletes them.

He is learned only from what surely is his: "Hey Terp" said while his hand is on this PC, an order after which he clicked Yes, or three sentences that he read out. Never from whoever happens to
speak first, and never from a phrase only because it was let through. Two voices that both were learned so stay two, and the one with more behind it is he.
"""
import functools
import hashlib
import json
from pathlib import Path
import threading
import time

import light                                    # noqa: F401  numpy with less memory
import numpy as np

import pc
import voiceprint

FILE = "his-voice.bin"
SHA = "26a8a3dc09c2373b29051d9fc1f72203333455c00da2a39634e35fa6be86ac5c"
RATE = 16000
LEAST, MOST = .35, 3.0                          # seconds of a voice: less says nothing, and more does not say more
LENGTH = .06                                    # a short phrase is less alike than a long one, also his own
# As alike as this and it is he. How alike his own samples are says where that begins for him: made voices are .8, people in a room .65. With one or two samples
# nobody knows that yet. Chosen on 18 made voices, so that 1 in 100 orders of the others gets through. On 18 others it was .3 to .7, and 1 to 2.5 in 100 of his were asked for again, from 3 metres and in noise
FIRST, UNDER, LATER, LOW, HIGH, ENOUGH, MANY = .42, .31, .28, .38, .50, 3, 12
GAP, WIDER = .19, .24                           # so much below that it surely is somebody else. In between nobody knows. WIDER: as long as there are only one or two samples
FOLLOWS = .50                                   # his own phrases that are as alike as this are added, for half: a cold, another chair
SAME = .34                                      # two samples of one person
KNOWN = 3.0                                     # so much has to be behind a second group before it can be he as well
WORTH = dict(phrase=1.0, click=2.0, read=4.0)   # how much each kind of sample says
KEEP, LATELY = 24, 24                           # samples that were surely his, and later ones that followed them


@functools.cache
def network():
    """sound -> its place among all voices. One thread is enough: 30 ms for an order of 1.7 s on a rented PC."""
    import onnxruntime as ort
    data = Path(__file__).with_name("his_voice.onnx").read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA:
        raise OSError("his_voice.onnx is not the file that belongs here")
    how = ort.SessionOptions()
    how.intra_op_num_threads, how.inter_op_num_threads, how.log_severity_level = 1, 1, 3
    run = ort.InferenceSession(data, how, providers=["CPUExecutionProvider"])
    name = run.get_inputs()[0].name
    return lambda sound: run.run(None, {name: voiceprint.features(sound)[None]})[0][0]


fault = ""                                      # what lacks() found last


def lacks(*, probe=False):
    """Why voices cannot be told apart here, or nothing. Then nobody is surely he, so what changes something waits for "Hey Terp" or a click. It looks again each time: the file may be back."""
    global fault
    try:
        run = network()
        if probe:                               # before giving an assurance: loading the session is not the same as running it
            run(np.zeros(RATE, np.float32))
        fault = ""
    except Exception as e:                      # no onnxruntime, a file that is missing or another one
        fault = str(e)[:200] or type(e).__name__
    return fault


def sound(data):
    """What the microphone gave, as numbers between -1 and 1."""
    return np.frombuffer(data, np.int16).astype(np.float32) / 32768


def voiced(sound):
    """How many seconds of it are words and not the quiet around them."""
    n = len(sound) // 160
    if not n:
        return 0.0
    loud = np.sqrt(np.square(sound[:n * 160].reshape(n, 160)).mean(1))
    return float((np.convolve(loud > .12 * np.percentile(loud, 95), np.ones(11), "same") > 0).sum()) / 100


def place(sound):
    """(its 192 numbers, how many seconds of voice they are from), or nothing: too short, or the network does not run here."""
    if lacks():
        return None
    long = voiced(sound)
    if long < LEAST:
        return None
    global fault
    try:
        got = network()(sound[:int(MOST * RATE)])
    except Exception as e:                      # ONNX providers can also fail on first use
        fault = str(e)[:200] or type(e).__name__
        return None
    size = float(np.linalg.norm(got))
    return (got / size, min(long, MOST)) if size else None


def alike(numbers, v, long):
    size = np.linalg.norm(numbers)
    return float(numbers @ v / size) - LENGTH * float(np.log(np.clip(long, .3, MOST))) if size else -1.0


def one(places):
    """Several phrases as one: the longer ones count for more."""
    places = [p for p in places if p]
    if not places:
        return None
    whole = sum(v * long for v, long in places)
    return whole / np.linalg.norm(whole), sum(long for _, long in places)


class Voice:
    """One group of samples that sound alike: (numbers, seconds) each."""

    def __init__(self, sure=(), late=(), proof=0.0):
        self.sure, self.late = ([(np.asarray(v, np.float32), float(long)) for v, long in some] for some in (sure, late))
        self.proof = proof
        self.reckon()

    def reckon(self):
        """His middle, and where he begins."""
        self.sum = np.sum([v for v, _ in self.sure] + [.5 * v for v, _ in self.late], 0) if self.sure else np.zeros(192, np.float32)
        self.limit, self.gap = FIRST, WIDER
        if len(self.sure) + len(self.late) >= ENOUGH:
            each = [alike(self.sum - v, v, long) for v, long in self.sure] + [alike(self.sum - .5 * v, v, long) for v, long in self.late]
            self.gap = GAP
            self.limit = float(np.clip(np.mean(each) - (UNDER if len(each) < MANY else LATER), LOW, HIGH))

    def like(self, got):
        return alike(self.sum, *got)

    def add(self, got, worth):
        self.sure, self.proof = [*self.sure, got][-KEEP:], self.proof + worth
        self.reckon()

    def follow(self, got):
        self.late = [*self.late, got][-LATELY:]
        self.reckon()


class Voices:
    def __init__(self, folder=None, lock=None):
        """lock(data, back=False): Windows' own, for this account. Without it nothing is written down."""
        self.path, self.box, self.guard = folder and Path(folder) / FILE, lock, threading.RLock()
        if folder:                              # a quarter of a second, and not with his first words
            threading.Thread(target=place, args=(np.random.default_rng(0).normal(0, .1, RATE).astype(np.float32),), daemon=True).start()
        self.people, self.saved = {"": []}, 0.0         # "" is he; others by the name he gave them. Each has groups of samples
        self.read()

    # ---- the file ----------------------------------------------------------
    def read(self):
        if not (self.path and self.box):
            return
        try:
            kept = json.loads(self.box(self.path.read_bytes(), True))
            self.people = {str(n): [Voice(g["sure"], g["late"], float(g["proof"])) for g in groups] for n, groups in kept["people"].items()}
            self.people.setdefault("", [])
        except (OSError, ValueError, KeyError, TypeError, AttributeError):          # none yet, one from another account, or a damaged one: he is learned anew
            self.people = {"": []}

    def write(self):
        if not (self.path and self.box):
            return False
        some = lambda samples: [(np.round(v, 4).tolist(), round(long, 2)) for v, long in samples]
        with self.guard:
            kept = dict(v=1, people={n: [dict(sure=some(g.sure), late=some(g.late), proof=g.proof) for g in groups] for n, groups in self.people.items()})
            try:
                pc.keep(self.path, self.box(json.dumps(kept).encode()))
            except (OSError, AttributeError, pc.Trouble):           # what is learned holds until the program ends
                return False
            self.saved = time.monotonic()
            return True

    def forget(self, name=None):
        """One of them, or all of it. A file that cannot be deleted now is an error, and not a silence."""
        with self.guard:
            if name is None:
                self.people = {"": []}
                if self.path:
                    self.path.unlink(missing_ok=True)
                    self.path.with_name(FILE + ".new").unlink(missing_ok=True)
                return True
            if not self.people.get(name):
                return False
            self.people[name] = []
            if name:
                del self.people[name]
            return self.write() or not self.path

    # ---- who is it ---------------------------------------------------------
    def known(self, name=""):
        return bool(self.people.get(name))

    def firm(self):
        """Is it known how alike his own phrases are?"""
        return any(len(g.sure) + len(g.late) >= ENOUGH for g in self.looks(""))

    def names(self):
        return [n for n, groups in self.people.items() if n and groups]

    def looks(self, name):
        """The groups that are this person: the one with the most behind it, unless two have as much, and those not unlike it that have something behind them as well. A cold or a headset can make a second one."""
        groups = sorted(self.people.get(name, []), key=lambda g: -g.proof)
        if not groups or len(groups) > 1 and groups[1].proof >= groups[0].proof:
            return []
        first = groups[0]
        return [first] + [g for g in groups[1:] if g.proof >= KNOWN and alike(g.sum, first.sum / np.linalg.norm(first.sum), 1.0) > first.limit - first.gap]

    def says(self, got, others=False):
        """"his", "other", "unsure", or "" if nothing is known of him or nothing was heard. others: those whom he let in may order too."""
        with self.guard:
            if not got or not self.known():
                return ""
            groups = self.looks("") + [g for n in (self.names() if others else ()) for g in self.looks(n)]
            if not groups:
                return "unsure"                 # two voices with as much behind each
            best = [(g.like(got) - g.limit, g.gap) for g in groups]
            return "his" if max(best)[0] >= 0 else "other" if all(far < -gap for far, gap in best) else "unsure"

    def nearly(self, got):
        """For half a second of voice. A bare "Stop." is too short to be surely anybody's: of his, one in three was not. With this it is 2 to 6 in 100, and 3 to 5 in 100 of the others' get through."""
        with self.guard:
            return bool(got) and max((g.like(got) - g.limit for g in self.looks("")), default=-1) > -.12

    def far(self, got):
        """More like somebody else than like him, though not surely so."""
        with self.guard:
            return bool(got) and max((g.like(got) - g.limit for g in self.looks("")), default=0) < -GAP / 2

    # ---- what is learned ---------------------------------------------------
    def learn(self, got, how="phrase", name=""):
        """A sample that surely is this person's."""
        if not got:
            return False
        with self.guard:
            groups = self.people.setdefault(name, [])
            best = max(groups, key=lambda g: g.like(got), default=None)
            if best is None or best.like(got) < SAME:
                groups.append(best := Voice())
                groups.sort(key=lambda g: -g.proof)
                del groups[4:-1]
            best.add(got, WORTH[how])
            return self.write() or True

    def follow(self, got):
        """He, as far as his voice tells, and very clearly so: how he sounds lately."""
        with self.guard:
            groups = self.looks("")
            if not (got and groups):
                return
            best = max(groups, key=lambda g: g.like(got))
            if best.like(got) >= max(FOLLOWS, best.limit + .04):
                best.follow(got)
                if time.monotonic() - self.saved > 60:
                    self.write()
