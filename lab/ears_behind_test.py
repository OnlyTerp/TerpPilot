"""A PC that reads more slowly than he talks. What came in during the last reading is taken in before the next one begins, so a reading that would be thrown away is left out. What is heard stays the same.

    python lab/ears_behind_test.py          no sound, no model, and a pretend clock. Seconds

The recogniser here gives back a fingerprint of the very sound it got, and takes as long as it is told. The real listen() runs in this one thread, and the sound arrives by the pretend clock.
"""
import hashlib, sys, threading
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import ears, tongue

F, FRAME = ears.FRAME, ears.FRAME / ears.RATE
good = []
def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else seen, flush=True)
def printed(sound): return hashlib.md5(sound.tobytes()).hexdigest()[:8]
def talk(*frames, seed=1):
    """He talks and is quiet in turn, for so many frames each. Quiet comes first. A pair: how many, and how loud."""
    r = np.random.default_rng(seed); return np.concatenate([r.normal(0, loud, n * F) for i, x in enumerate(frames) for n, loud in [x if isinstance(x, tuple) else (x, .1 if i % 2 else .0001)]])


def hears(sound, cost, piece=F, text=lambda sound: "this " + printed(sound), hangs=(), far=None, **more):
    """What comes of it on a PC that takes so many seconds for one reading."""
    now, told, reads, waiting = [0.0], [], [], []
    pcm = (sound * 32767).clip(-32768, 32767).astype(np.int16)
    for i in range(0, len(pcm), piece): at = min(i + piece, len(pcm)) / ears.RATE; waiting.append((at, pcm[i:i + piece].astype(np.float32) / 32768))
    waiting = sorted(waiting + [(at, np.zeros(0, np.float32)) for at in hangs], key=lambda x: x[0]); taken = [0]
    def upto(at):
        now[0] = max(now[0], at)
        e.hung_up = max([e.hung_up] + [h for h in hangs if h <= now[0]])
    def get():
        if taken[0] == len(waiting): return None
        taken[0] += 1; upto(waiting[taken[0] - 1][0]); return waiting[taken[0] - 1]
    def read(model, what, *_, **__):
        reads.append(Fake(at=now[0], sound=printed(what), long=len(what) // F)); upto(now[0] + cost); return text(what)
    def note(kind): return lambda *a: told.append(Fake(at=now[0], kind=kind, what=a, taken=taken[0], sound=reads[-1].sound if reads else ""))
    with patch.multiple(ears, read=read, voices=lambda: lambda frame: float(frame.std() > .003), time=Fake(perf_counter=lambda: now[0]),
                        threading=Fake(Thread=lambda **_: Fake(start=lambda: None), Event=threading.Event)):
        e = ears.Ears(note("heard"), Fake(), whole=True, nothing=note("nothing"), begins=note("begins"), partly=note("look"), want=dict(use="auto", device="cpu"), **more)
        e.sound, e.when, e.far = Fake(get=get, qsize=lambda: sum(x[0] <= now[0] for x in waiting[taken[0]:])), note("when"), far
        e.approving = lambda: approving
        if far: far.end = lambda: read(None, np.zeros(F))
        e.listen()
    assert not e.failed, e.failed
    return Fake(told=told, reads=reads, heard=[x for x in told if x.kind == "heard"])
approving = False


# ---- the same words, whatever a reading takes ----
odd = []; left = 0
for n in range(120):
    r = np.random.default_rng(n); way = [10] + [int(x) for _ in range(12) for x in (r.integers(2, 70), r.choice([2, 3, 4, 5, 6, 7, 8, 9, 14, 21, 30, 90]))] + [40]; sound = talk(*way, seed=n)
    approving = n % 4 == 0; text = (lambda sound: ("Yes." if int(printed(sound), 16) % 2 else "this ") + ("" if int(printed(sound), 16) % 2 else printed(sound))) if approving else lambda sound: "this " + printed(sound)
    fast, slow = (hears(sound, cost, int(r.choice([F, F, 320, 1600])) if cost else F, text) for cost in (0, float(r.choice([.05, .4, 1, 2, 4]))))
    said = lambda x: [(y.kind, y.what) for y in x.told if y.kind in ("heard", "nothing", "begins")]; times = lambda x: {y.sound: y.what for y in x.told if y.kind == "when"}
    near = lambda a, b: len(a) == len(b) and all(k == l and u[:1] == v[:1] and all(abs(p - q) < .101 for p, q in zip(u[1:], v[1:])) for (k, u), (l, v) in zip(a, b))
    all_, some = times(fast), times(slow); left += len(fast.reads) - len(slow.reads)
    if not near(said(fast), said(slow)) or not all(k in all_ and all(a[0] == b[0] and abs(a[1] - b[1]) < .101 and abs(a[2] - b[2]) < .101 for a, b in zip(v[0], all_[k][0])) for k, v in some.items()): odd.append(n)
approving = False
check("the same words in the same order as on a fast PC, and each word at the same time", not odd and left > 50, (odd, left))
sound = talk(10, 30, 5, 30, 6, 30, 4, 30, 40); a, b = (hears(sound, cost) for cost in (0, 2)); words = lambda x: [y.what for y in x.told if y.kind == "when"][-1]
check("he pauses three times: the times of his words are those of a fast PC, to the last digit", words(a) == words(b), (words(a), words(b)))
check("and no more sound is taken than on a fast PC when his words go on: the rest may be for a dictation", [x.taken for x in a.heard] == [x.taken for x in b.heard], ([x.taken for x in a.heard], [x.taken for x in b.heard]))

# ---- behind ----
way = [10] + [30, 5] * 12 + [30, 40]; end = (sum(way) - 40) * FRAME; sound = talk(*way); r = hears(sound, 2)
check("a long sentence with twelve breaths, two seconds for a reading: his words are there after two readings at most, and not after thirteen", len(r.heard) == 1 and r.heard[0].at - end < 4.1 and len(r.reads) < 9, (r.heard[0].at - end, len(r.reads)))
way = [10] + [30, 5] * 8 + [30, 20, 12, 40]; end = (sum(way) - 40) * FRAME; r = hears(talk(*way), 2, text=lambda sound: "Stop." if len(sound) < 30 * F else "this")
check("a stop behind it: two readings later", [x.what[0] for x in r.heard] == ["this", "Stop."] and r.heard[1].at - end < 5, [(x.what[0], x.at - end) for x in r.heard])
r, s = (hears(talk(10, 30, 5, 30, 40), 35.6 * FRAME, piece) for piece in (F // 2, F))          # the first reading ends when half a frame waits
check("half a frame waits, which shows nothing yet: it is not waited for, and he is heard no later", abs(r.heard[0].at - s.heard[0].at) < 1e-6, (r.heard[0].at, s.heard[0].at))
way = 10, (30, .02), 5, (30, .02), (0, 0), (6, .2), 40; r, s = (hears(talk(*way), cost, text=lambda sound: "Stop." if len(sound) < 25 * F else "this") for cost in (0, 2))
check("a stop right on top of the voice of the PC is read by itself, behind or not", [x.what[0] for x in r.heard] == [x.what[0] for x in s.heard] == ["this Stop."], ([x.what for x in r.heard], [x.what for x in s.heard]))

odd, stops = [], 0
for n in range(60):          # his voice became soft, he paused, and then came something short of its own: the pause itself decides that these are two phrases, so it is read
    r = np.random.default_rng(n); one = lambda: [(int(r.integers(12, 40)), .1), (int(r.integers(1, 5)), .0001), (int(r.integers(6, 12)), .01), (int(r.integers(4, 9)), .0001), (int(r.integers(1, 4)), float(r.choice([.01, .1]))), (int(r.integers(3, 7)), .0001), (int(r.integers(1, 5)), .01), (int(r.choice([9, 20, 40])), .0001)]
    sound, approving = talk((10, .0001), *(x for _ in range(r.integers(1, 4)) for x in one()), (60, .0001), seed=n), n % 4 == 0
    fast, slow = ([(x.kind, x.what[:1]) for x in hears(sound, cost, text=lambda sound: "Stop." if len(sound) < 26 * F else "this " + printed(sound)).told if x.kind in ("heard", "nothing")] for cost in (0, 2)); stops += fast.count(("heard", ("Stop.",)))
    if fast != slow: odd.append((n, fast, slow))
approving = False
check("a stop behind a soft ending: the same phrases as on a fast PC", not odd and stops > 60, (len(odd), odd[:1], stops))

# ---- a PC that keeps up ----
r = hears(talk(10, 30, 5, 30, 6, 30, 40), .05); pauses = [(10 + 30 + 4) * FRAME, (10 + 65 + 4) * FRAME, (10 + 101 + 4) * FRAME]
check("a PC that keeps up reads at each pause, an eighth of a second into it", np.allclose([x.at for x in r.reads], pauses), ([x.at for x in r.reads], pauses))
check("and his words are there after a quarter of a second", abs(r.heard[0].at - (10 + 101 + 8) * FRAME) < 1e-6, r.heard[0].at)

# ---- a yes ----
approving = True; text = lambda sound: "Yes." if len(sound) < 40 * F else "Yes, no, cancel that."
for cost in (.05, 2):
    r = hears(talk(10, 60, 30, 12, 21, 12, 40), cost, text=text); check(f"{cost} s for a reading, a yes, and a no two thirds of a second later: never a yes alone", [x.what[0] for x in r.heard][1:] == ["Yes, no, cancel that."], [x.what for x in r.heard])
    r = hears(talk(10, 60, 30, 12, 40), cost, text=text); check(f"{cost} s for a reading: a yes counts after 22 quiet frames, no sooner", [x.taken for x in r.heard][1:] == [10 + 60 + 30 + 12 + ears.CONFIRM], [x.taken for x in r.heard])
approving = False

# ---- who is left as it was ----
was = tongue.pick, tongue.code
try:
    tongue.pick = "any"; r = hears(talk(*[10] + [30, 5] * 6 + [30, 40]), 2)
    check("any language: every pause is read, for each reading may tell the language of the next", len(r.reads) == 7, len(r.reads))
finally: tongue.pick, tongue.code = was
far = Fake(begin=lambda *_: None, more=lambda _: None, drop=lambda: None, trouble=lambda: "", language="en", close=lambda: None)
r = hears(talk(*[10] + [30, 5] * 6 + [30, 40]), 2, far=far); check("ElevenLabs is asked at every pause", len(r.reads) == 7, len(r.reads))

# ---- he hangs up, and the program talks ----
r = hears(talk(10, 30, 5, 30, 20, 30, 40), 2, hangs=[(10 + 30 + 5 + 30 + 10) * FRAME])
check("he hangs up while sound still waits: nothing of it comes any more, and the next call is heard whole", len(r.heard) == 1 and r.heard[0].what[1] > 95 * FRAME - .1 and r.reads[-1].long > 33, ([x.what for x in r.heard], [(x.at, x.long) for x in r.reads]))
r = hears(talk(10, 16, 5, 60, 40), 1, watch=lambda: True); looks = [x for x in r.told if x.kind == "look"]
check("the time that is saved does not go into a third look while the program talks: his words would come later", len(looks) == 2 and r.heard[0].at < 4.77, ([x.at for x in looks], r.heard[0].at))

print(f"{sum(good)} of {len(good)}", "ears_behind: all good" if all(good) else "good"); sys.stdout.flush(); __import__("os")._exit(not all(good))
