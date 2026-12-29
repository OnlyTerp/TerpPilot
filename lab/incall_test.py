"""An address inside a call, when the speech model wrote something else for it. The real ears and the real way through the session, with stand-ins for the speech model and its scores.
What a real model makes of real sound is measured apart.

    python lab/incall_test.py        no sound, no model, no window. Seconds
"""
import sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import addressed, ears, turns_test, wake
from parts import now
good = []
def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else seen, flush=True)


class Model:
    """Writes down what it is told to, and takes in the sound for that like the real one."""
    many = False

    def __init__(self, said, sure=-.2):
        self.said, self.sure, self.model = said, sure, Fake(device="cpu")
        ears.keeping(self)

    def encode(self, sound):
        return np.zeros((1, 1000, 4), np.float32)

    def transcribe(self, sound, **k):
        self.encode(sound)
        return [Fake(text=" " + self.said, no_speech_prob=.1, avg_logprob=self.sure, tokens=[1] * 5, end=1.0)], None


class Judge(wake.Phrase):
    """scores: how well "Hey OMP" fits beside the written words, by how much better than any other name, and by itself. again: what is written behind the address."""
    scores, again, asked = (-20, -5, -25), "", 0

    def __init__(self, model, phrase):
        self.model, self.phrase, self.slow = model, phrase, True
        self.heads = [(app, head, None) for app, heads in addressed.HEADS.items() for head in heads]
        self.others = [("", x, None) for x in (phrase, *wake.ALIKE)]

    def compared(self, taken, said, wide):
        Judge.asked += 1
        lead, over, alone = Judge.scores
        return [lead if head == "Hey OMP" else -40 for _, head, _ in self.heads] + [lead - over] * len(self.others), [alone] * (len(self.heads) + len(self.others))

    def request(self, sound, first):
        return Judge.again


def session():
    s = turns_test.session()
    s.voice, s.ringing, s.said, s.logged = Fake(kind="local", hush=lambda: None, go_on=lambda: None), False, [], []
    s.push = lambda *a, **k: None
    s.log = lambda kind, **k: s.logged.append((kind, k))
    s.later = lambda *a: None
    s.speak = lambda text, *a, **k: s.said.append(text)
    s.speakers = Fake(required=False, failed=None, on=True, theirs=lambda *a: False, surely=lambda *a: False)
    s.ears = Fake(talking=False, level=.05, peak=.05, sure=None)
    s.wake = Fake(own_phrase="Hey Terp", spoken=False)
    return s


def says(s, written, scores=(-20, -5, -25), again="", loud=60, on=False, ago=6, sure=-.2):
    """on: he goes on after this. Else he is quiet for long enough."""
    got = speaks(s, written, scores, again, loud, ago, sure)
    if not on and s.piece[0] and (addressed.parts(s.piece[0])[0] and s.address_maybe):
        s.turn_over(*s.piece, s.epoch)
    return got


def speaks(s, written, scores, again, loud, ago, sure):
    """He says something: from the microphone to the session, and what it was passed on as."""
    Judge.scores, Judge.again, Judge.asked = scores, again, 0
    with patch.object(wake, "Phrase", Judge), patch.object(ears, "voices", lambda: lambda frame: float(np.abs(frame).max() > .01)):
        with patch.object(ears.threading, "Thread", lambda **k: Fake(start=lambda: None)):
            e = s.new_ears(dict(now(), voice=dict(use="local")))
        start, model = time.perf_counter() - ago, Model(written, sure)
        frames = [np.zeros(ears.FRAME, np.float32)] * 20 + [np.full(ears.FRAME, .05, np.float32) * np.where(np.arange(ears.FRAME) % 2, 1, -1).astype(np.float32)] * loud + [np.zeros(ears.FRAME, np.float32)] * 20
        e.names, e.model, was = None, model, s.ears
        e.want = dict(e.want, use="auto")
        for n, frame in enumerate(frames):
            e.sound.put((start + n * ears.FRAME / ears.RATE, frame))
        e.sound.put(None)
        s.ears = e
        got = []
        def turn(text, began, ended, *, capture=None):
            got.append((text, s.takes_turn(text, began, ended)))
        with patch.object(s, "turn_here", turn):
            e.listen()
        assert not e.failed, e.failed
        s.ears = was
    return got


CERTAIN, UNSURE, NONE = (-4, 9, -6), (-9, 2, -11), (-9, -4, -11)
brain = lambda s: s.piece[0]

s = session(); got = says(s, "Hail on paycheck. to build.", CERTAIN, "Hey OMP, check the build.")
check("certain: the address stands in the words before anything looks at them", got and got[0][0] == "Hey OMP, check the build." and brain(s) in ("", "Hey OMP, check the build.") and not s.said, (got, brain(s), s.said))

s = session(); got = says(s, "Hail on paycheck. to build.", UNSURE, "Hey OMP, check the build.")
check("not certain: he is asked, and the brain gets nothing", s.said == ["For OMP?"] and not brain(s) and s.jobs.empty(), (s.said, brain(s)))
got = says(s, "Yes.")
check("a yes sends it to that app", brain(s) == "Hey OMP, check the build.", (got, brain(s)))

s = session(); says(s, "Hail a cab to the station.", UNSURE, "Hey OMP, to the station."); says(s, "No.")
check("a no gives the words as they were written", brain(s) == "Hail a cab to the station.", brain(s))
s = session(); says(s, "Hail on paycheck. to build.", UNSURE, "Hey OMP, check the build."); says(s, "Open YouTube.")
check("anything else is a request of its own", brain(s) == "Open YouTube.", brain(s))

s = session(); says(s, "Eh, homies.", UNSURE, "Hey Hermes", 20, on=True, ago=9); quiet_so_far = not s.said; says(s, "a list of everything that is still open", ago=7.4)
check("only the name, and he goes on: he is asked once he has said all of it", quiet_so_far and s.said == ["For OMP?"], (quiet_so_far, s.said))
says(s, "in the shop.", ago=4.6); check("what he says over the question belongs to it, and he is asked again", s.said == ["For OMP?"] * 2 and s.address_doubt and not brain(s), (s.said, brain(s)))
kept = s.address_doubt; says(s, "Yes.", ago=2); check("and a yes sends all of it", brain(s) == "Hey OMP, a list of everything that is still open in the shop.", brain(s))
s.address_doubt = kept; s.piece = ("", 0.0); says(s, "No.", ago=2); check("a no gives all of it to this PC", brain(s) == "Eh, homies. a list of everything that is still open in the shop.", brain(s))
s = session(); addressed.sent(s, "Hey Hermes, draft a test plan", time.perf_counter() - 7); says(s, "Hail on paycheck. to build.", UNSURE, "Hey OMP, check the build.")
check("it is not taken for the rest of what Hermes got just before", s.said == ["For OMP?"] and s.address_sent.body == "draft a test plan", (s.said, s.address_sent and s.address_sent.body))

s = session(); got = says(s, "Hey Herman, how was the game?", NONE, "Hey OMP, how was the game?")
check("what fits another name better stays as it is", got[0][0] == "Hey Herman, how was the game?" and not s.said, (got, s.said))
for lead, over, alone in ((-4, 9, -25), (-12, 9, -6)):
    s = session(); got = says(s, "Hail a cab.", (lead, over, alone), "Hey OMP, tomorrow.")
    check(f"what hardly fits stays as it is {lead, over, alone}", got[0][0] == "Hail a cab." and Judge.asked and not s.said, (got, s.said))
s = session(); says(s, "He Hermes", UNSURE, "Hey Hermes")
check("\"He Hermes\" is no talk about Hermes: he is asked", s.said == ["For Hermes?"], s.said)
s = session(); says(s, "Hermes was a Greek god.", UNSURE, "Hey OMP, was a Greek god.")
check("and talk about Hermes asks nothing", not s.said and Judge.asked, s.said)
s = session(); got = says(s, "Pay Hermes. Search for flights to Rome.", CERTAIN, "Hey OMP, search for flights to Rome.")
check("another name was understood than the sound says: he is asked about the one that is written", s.said == ["For Hermes?"], (got, s.said))
for text in ("Remind me tomorrow at nine.", "Search for cheap flights to Rome.", "Hey Terp, open the calendar.", "Stop.", "Yes.", "No.", "Hey Hermes, stop."):
    s = session(); got = says(s, text, CERTAIN, "Hey OMP, check the build.")
    check(f"{text} is not even looked at", got[0][0] == text and not Judge.asked, (got, Judge.asked))
for mode in ("dictate", "hold", "count"):
    s = session(); s.mode = mode; says(s, "Hail on paycheck. to build.", CERTAIN, "Hey OMP, check the build.")
    check(f"nothing is looked at in mode {mode}", not Judge.asked, Judge.asked)
s = session(); s.pending = dict(question="Send it?", said="", done=threading.Event()); says(s, "Hail on paycheck. to build.", CERTAIN, "Hey OMP, check the build.")
check("nor while a question is open", not Judge.asked, Judge.asked)
s = session(); s.speakers = Fake(required=False, failed=None, on=True, theirs=lambda *a: True, surely=lambda *a: True); says(s, "Hail on paycheck. to build.", UNSURE, "Hey OMP, check the build.")
check("what this PC played itself asks nothing", not s.said and not brain(s), (s.said, brain(s)))

def over_it(text, voice_from, voice_to, sent=8.0, more=lambda s: None):
    """He says that while or after this program talks: seconds before now, and he began 6 seconds ago."""
    s, t = session(), time.perf_counter(); s.near = .05
    if sent: addressed.sent(s, "Hey Hermes, draft a test plan", t - sent); s.address_sent.left = True
    s.saying, s.spoke, s.speaking, s.stilled = "Working on it.", t - voice_from, voice_to is None, t - (voice_to or 99)
    s.hears_now = lambda: (False, time.perf_counter())
    more(s); says(s, text); time.sleep(.15); return s
s = over_it("You check the belt.", 6.2, 5.35)
check("its own voice was first and hid his beginning: nothing goes to Hermes or the brain, he is asked to say it again", s.said == ["Say that again?"] and not brain(s) and s.address_sent.body == "draft a test plan", (s.said, brain(s), s.address_sent.body))
s = over_it("On P, check the build.", 6.2, None); check("the same while it still talks", s.said == ["Say that again?"] and not brain(s) and s.address_sent.body == "draft a test plan", (s.said, brain(s)))
s = over_it("and check the spelling", 4.5, None); check("he was first: that is whole and goes with the request", s.said == [] and s.address_sent.body + s.address_sent.rest == "draft a test planand check the spelling", (s.said, s.address_sent.body, s.address_sent.rest))
s = over_it("You check the belt.", 6.2, None, more=lambda s: setattr(s, "broke_off", time.perf_counter() - 6.1)); check("it had stopped for him before that: whole", s.said == [], s.said)
def named(s): s.piece = "Hey, use T3 Code", time.perf_counter() - 6.3
s = over_it("Sort the import lines.", 6.2, 5.35, more=named); check("the name was heard just before: that is the beginning, and nothing is asked", s.said == [] and brain(s) == "Hey, use T3 Code, Sort the import lines.", (s.said, brain(s)))
def long_ago(s): s.piece = "Hey, use T3 Code", time.perf_counter() - 9
s = over_it("Sort the import lines.", 6.2, 5.35, more=long_ago); check("but not one of long before", s.said == ["Say that again?"], (s.said, brain(s)))
s = over_it("You check the belt.", 9, 7); check("its voice was over before he began: whole", s.said == [], s.said)
s = over_it("You check the belt.", 6.2, 5.35, sent=0); check("he has not talked to an app: as ever", s.said == [] and brain(s) == "You check the belt.", (s.said, brain(s)))
s = over_it("You check the belt.", 6.2, 5.35, sent=80); check("nor lately", s.said == [], s.said)
for text in ("Stop.", "Yes.", "No.", "Open YouTube.", "Hey OMP, check the build.", "Hey Terp, what did I say?"):
    s = over_it(text, 6.2, 5.35); check(f"{text} over its voice counts as ever", "Say that again?" not in s.said, s.said)

def unread(sent=8.0, times=1, then=None, **more):
    s = session(); s.near = .05; addressed.sent(s, "Hey Hermes, draft a test plan", time.perf_counter() - sent); s.address_sent.left = True
    for k, v in more.items(): setattr(s, k, v)
    s.hears_now = lambda: (False, time.perf_counter() if not then else 0.0)
    for _ in range(times): says(s, "Hail them", sure=-.95); time.sleep(.15)
    early = list(s.said)
    if then:
        says(s, then, ago=4); early += s.said; s.hears_now = lambda: (False, time.perf_counter() + 9); time.sleep(.15)
    return s, early
s, _ = unread(times=2); check("he talked after a request and no word of it can be trusted: he is asked, and not twice", s.said == ["Say that again?"], s.said)
s, early = unread(then="Open the calendar."); check("he goes on: he is not interrupted, and the rest alone goes to nobody", not early and s.said == ["Say that again?"] and not brain(s) and s.address_sent.body == "draft a test plan", (early, s.said, brain(s)))
s, early = unread(then="Hey OMP, check the build."); check("he says it whole: nothing is asked", s.said == [] and brain(s) == "Hey OMP, check the build.", (s.said, brain(s)))
check("not long after it, nor when he is quiet", not unread(sent=90)[0].said and not unread(mode="hush")[0].said)
check("nor when this PC may have played it", unread(speakers=Fake(required=False, failed=None, on=True, theirs=lambda *a: None, surely=lambda *a: False))[0].said == [])

s = session(); s.speakers = Fake(required=False, failed=None, on=True, theirs=lambda *a: None, surely=lambda *a: False); s.local_address = lambda text: True; got = says(s, "Hey OMP, check the build.")
check("nobody can tell whether this PC played it: nothing goes out, and he hears so", not brain(s) and len(s.said) == 1 and any(k == "unclear" for k, _ in s.logged), (s.said, brain(s)))

s = session(); got = says(s, "Hey homies.", CERTAIN, "Hey Hermes, you", loud=20)
check("only the name: nothing is made up behind it", got[0][0] == "Hey OMP", got)
s = session(); got = says(s, "Hey, homies.", CERTAIN, "Hey OMP, check", loud=20, on=True)
check("a short word behind the name that was written as something else: he is asked", s.address_maybe and brain(s) == "Hey OMP, check", (s.address_maybe, brain(s)))
s = session(); got = says(s, "Hail on P-chick!", CERTAIN, "Hey OMP, check the build.", sure=-.9)
check("words that the model is too unsure of count with an address", got and got[0][0] == "Hey OMP, check the build.", got)
s = session(); got = says(s, "Hail on P-chick!", UNSURE, "Hey OMP, check the build.", sure=-.9); check("if that is not certain he is asked", s.said == ["For OMP?"] and not brain(s), (s.said, brain(s)))
says(s, "No."); check("and a no leaves nothing of them", brain(s) in ("", "No."), brain(s))
for text, scores in (("Hail a cab to the station.", NONE), ("Stop.", CERTAIN), ("Yes.", CERTAIN)):
    s = session(); got = says(s, text, scores, "Hey OMP, check the build.", sure=-.9); check(f"without an address they stay nothing: {text}", not got and not brain(s) and not s.said, (got, brain(s)))
s = session(); got = says(s, "Hail on Pete, sort the list by date and tell me what is new", CERTAIN, "")
check("the rest does not read well: he is asked, and it is not lost", s.said == ["For OMP?"] and addressed.told(s, "Yes.").startswith("Hey OMP, "), (s.said, got))

# ---- a louder word, a soft ending, a stop, and more: the place of the louder word was counted from a beginning that is gone, and the ears ended in the middle of the call ----
model, heard = Model("Open the calendar."), []
with patch.object(ears, "voices", lambda: lambda frame: float(np.abs(frame).max() > .008)):
    with patch.object(ears.threading, "Thread", lambda **k: Fake(start=lambda: None)):
        e = ears.Ears(lambda text, *a: heard.append(text), model, whole=True, want=dict(now()["ears"], use="auto"))
    level = [0.] * 20 + [.02] * 40 + [.1] * 7 + [.015] * 10 + [.05] * 8 + [0.] * 5 + [.05] * 5 + [0.] * 20
    start, reads = time.perf_counter() - 6, iter(["Open the calendar.", "Open the calendar. Stop.", "Stop."])
    def said(*a):
        model.said = next(reads, "Stop.")
        return transcribe(*a, language="en")
    transcribe, model.transcribe = model.transcribe, lambda sound, **k: said(sound)
    for n, x in enumerate(level + [0.] * 40 + [.05] * 30 + [0.] * 20):
        e.sound.put((start + n * ears.FRAME / ears.RATE, np.where(np.arange(ears.FRAME) % 2, x, -x).astype(np.float32)))
    e.sound.put(None)
    try:
        e.listen()
    except ValueError as broke:
        heard = repr(broke)
check("the ears go on after a louder word, a soft ending and a stop", type(heard) is list and len(heard) == 3, heard)

print(f"{sum(good)} of {len(good)}")
sys.exit(not all(good))
