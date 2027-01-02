"""What he says behind his start phrase, or while he holds the key, is read while he is quiet, not after that. The real Wake with stand-in ears; no speech model, no sound.    python lab/wakeahead_test.py"""
from here import ROOT
import math, queue, sys; sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
from types import SimpleNamespace as Fake
import numpy as np
import ears, wake, words

FRAME, bad = ears.FRAME, []
VOICE, SOFT, QUIET = .1, .011, .0001        # SOFT: a voice, but far below the loudest moment
ears.voices = lambda: lambda frame: float(np.abs(frame).max() > .01)


def said(*parts, words=None):
    """[(frame when it was read, how much of it)], and at which frame it was handed over. parts: (loudness, frames) behind the phrase."""
    now, reads, handed = [0], [], []
    ears.read = lambda model, sound, names=None: reads.append((now[0], len(sound) // FRAME)) or (f"Hey Terp, words {len(reads)}." if words is None else words[now[0] > 20 + wake.EARLY and len(words) > 1])       # words: what the model makes of it up to his first pause, and of more of the room
    s = Fake(ears=Fake(model="m", feed=lambda d: None), names=None, state="over", voice=Fake(kind="chatgpt"), push=lambda **k: None, brief=lambda: None, survive=lambda *a: bad.append(repr(a)))
    w = wake.Wake.__new__(wake.Wake); w.s, w.mode, w.told, w.at = s, "", "Hey Terp", 0.0; w.fresh(); w.hand = lambda text: handed.append((now[0], text)) or True
    w.judge = Fake(phrase=w.told, address="", rest=lambda sound: "")
    w.kept, w.levels = [np.full(FRAME, VOICE, np.float32)] * 30, []; w.top = VOICE; w.woke()
    for level, many in parts:
        for _ in range(many): now[0] += 1; w.goes_on(np.full(FRAME, level, np.float32))
    return reads, handed


def check(name, got, want):
    if got != want: bad.append(name); print(f"WRONG {name}\n   got  {got}\n   want {want}")


check("read after a fifth of a second of quiet, handed over at the end of it", said((VOICE, 20), (QUIET, 30)), ([(26, 56)], [(42, "Words 1.")]))
check("he goes on after a pause: all of it counts", said((VOICE, 20), (QUIET, 12), (VOICE, 20), (QUIET, 30)), ([(26, 56), (58, 88)], [(74, "Words 2.")]))
check("a last word said softly is not lost", said((VOICE, 20), (QUIET, 8), (SOFT, 5), (QUIET, 30)), ([(26, 56), (39, 69), (42, 72)], [(55, "Words 2.")]))
check("a television behind him: read four times, not at every moment", (len((tv := said((VOICE, 20), (SOFT, 90)))[0]), tv[1][0][0] <= 20 + ears.SOFT + wake.DONE), (4, True))
# With more of the room behind a short word the model often writes nothing, or something else: a stop, a yes and a no that were read once are not lost, and a stop is no later than it was
SOFTLY = (VOICE, 20), (SOFT, 12), (QUIET, 40)
for first, later in (("Stop.", ""), ("Stop.", "Top."), ("No.", ""), ("No.", "Now."), ("Yes.", "")):
    check(f"{first} and then {later!r}", [t for _, t in said(*SOFTLY, words=["Hey Terp, " + first, later and "Hey Terp, " + later])[1]], [first])
check("a stop with a breath behind it comes at the old moment", said(*SOFTLY, words=["Hey Terp, stop."])[1][:1], [(20 + wake.DONE, "Stop.")])
check("what he does go on to say counts", [t for _, t in said(*SOFTLY, words=["Hey Terp, no.", "Hey Terp, no, the third one."])[1]], ["No, the third one."])
check("the next breath", said((VOICE, 20), (QUIET, 30), (VOICE, 20), (QUIET, 30))[1], [(42, "Words 1."), (92, "Hey Terp, words 2.")])


# The words say that more is coming, as in a call: he gets the time for it, and all of it is one request. A whole one, and a stop, are over as soon as ever
def pause(first, both, quiet): return said((VOICE, 20), (QUIET, quiet), (VOICE, 20), (QUIET, 130), words=[f"Hey Terp, {first}", f"Hey Terp, {both}"])[1]
for first, both, quiet in (("send the invoice to...", "send the invoice to Karen.", 69), ("set a timer.", "set a timer for ten minutes.", 44), ("write it down and", "write it down and read it back.", 60), ("send the invoice too.", "send the invoice to Karen.", 69), ("change the colour of the button too.", "change the colour of the button to green.", 69), ("remember that my locker.", "remember that my locker is number 42.", 50), ("open the", "open the calculator.", 60), ("play something with", "play something with drums.", 60), ("open.", "open Notepad.", 38)):
    check(f"{first} {quiet * 32} ms {both}", [t for _, t in pause(first, both, quiet)], [both[0].upper() + both[1:]])
for first, both in (("what time is it in", "what time is it in Chicago?"), ("what's the weather like in?", "what's the weather like in Miami?"), ("set a timer for s-", "set a timer for six minutes."), ("open the ca-", "open the calendar.")):
    check(f"he pauses after {first}", [t for _, t in pause(first, both, 55)], [both[0].upper() + both[1:]])
for sound in ("um", "ummm", "UHH", "erm", "ermmm"):
    first, both = f"Open Notepad, {sound}.", f"Open Notepad, {sound}, and type hello."
    check(f"{sound} keeps both halves in one request", pause(first, both, 80), [(40 + 80 + wake.DONE, both)])
    check(f"{sound} gets the usual time and no more", said((VOICE, 20), (QUIET, 130), words=["Hey Terp, " + first])[1],
          [(20 + math.ceil(words.OPEN_END * ears.RATE / FRAME), first)])
for whole in ("No.", "Yes.", "Stop, uhh.", "No, ummm.", "What is this for?", "Open Forum.", "Open notes.erm", "Open, ummm, Notepad.",
              'Type "um".', 'Type "the erm".', "Type “ummm”.", "Say uhh."):
    check(f"{whole} ends at the normal pause", said((VOICE, 20), (QUIET, 130), words=["Hey Terp, " + whole])[1], [(20 + wake.DONE, whole)])
for whole in ("What are you waiting for", "Who is she talking to", "Turn it on", "Log me in", "What is this for", "What city is it in?", "What time is the meeting at?", "Zoom in."):
    check(f"{whole} is complete", said((VOICE, 20), (QUIET, 130), words=["Hey Terp, " + whole])[1], [(20 + wake.DONE, whole)])
for whole in ("Open Notepad.", "What time is it?", "Play some music.", "Stop.", "Pause.", "Next.", "Set a timer for ten minutes.", "Open that too.", "Send it to Karen too.", "Close the other tab too.", "Remember that my car broke."):
    check(f"{whole} is not held up", said((VOICE, 20), (QUIET, 130), words=["Hey Terp, " + whole])[1], [(20 + wake.DONE, whole)])
at = said((VOICE, 20), (QUIET, 130), words=["Hey Terp, send the invoice to..."])[1]; check("nothing more comes: it goes on its way after some three seconds", (len(at), 95 < at[0][0] - 20 < 110), (1, True))


# ---- the held key ---------------------------------------------------------
def held(*parts):
    """[how much was read each time], and the words that were handed over when the key came up."""
    reads, handed = [], []
    ears.read = lambda model, sound, names=None: reads.append(len(sound) // FRAME) or f"words {len(reads)}"
    w = wake.Wake.__new__(wake.Wake); w.sound = queue.Queue(); w.s = Fake(ears=Fake(model="m", feed=lambda d: None), names=None, state="over", push=lambda **k: None); w.told, w.at, w.pressed = "", 1.0, 0.0
    w.fresh(); w.mode = "held"; w.hand = handed.append
    for level, many in parts:
        for _ in range(many): w.take((1.0, (np.full(FRAME, level) * 32767).astype(np.int16).tobytes()))
    w.take("release"); return reads, handed


check("he stops, then lets go: read once, before the key is up", held((VOICE, 20), (QUIET, 9)), ([26], ["words 1"]))
check("he lets go in the middle of a word", held((VOICE, 20), (QUIET, 3)), ([23], ["words 1"]))
check("he goes on after a pause: all of it is read when he lets go", held((VOICE, 20), (QUIET, 12), (VOICE, 20)), ([26, 52], ["words 2"]))
check("two pauses", held((VOICE, 20), (QUIET, 12), (VOICE, 20), (QUIET, 9)), ([26, 58], ["words 2"]))
check("a last word said softly", held((VOICE, 20), (QUIET, 8), (SOFT, 5), (QUIET, 9)), ([26, 42], ["words 2"]))
ears.voices = lambda: lambda frame: 0.0 if np.abs(frame).max() < .05 else 1.0
check("something that may not be a voice, but is loud enough for one", held((VOICE, 20), (QUIET, 8), (.04, 3), (QUIET, 9)), ([26, 40], ["words 2"]))
check("a long talk in two pieces", held((VOICE, wake.LONG), (VOICE, 20), (QUIET, 9)), ([wake.LONG, 26], ["words 1 words 2"]))
check("a pause at the end of a full piece belongs to that piece only", held((VOICE, wake.LONG - 8), (QUIET, 8), (VOICE, 20)), ([wake.LONG - 2, 20], ["words 1 words 2"]))
# ---- what he wants behind the phrase, and what the ears of the call get after that
def behind(*parts, room=0.0):
    """How many frames each reading had, the requests, and how much of a voice was passed on to the call's ears, and of that how much had been read already."""
    reads, handed, fed = [], [], []; ears.voices = lambda: lambda frame: float(np.abs(frame).max() > .001 + room)
    marks = iter(range(1, 10 ** 6)); read = set()
    def look(model, sound, names=None): reads.append(len(sound) // FRAME); read.update(np.round(sound[::FRAME] * 32767).astype(int).tolist()); return "open the notes"
    ears.read = look; w = wake.Wake.__new__(wake.Wake); w.sound = queue.Queue(); w.hung_up = -1.0; w.request = Fake(); w.judge = Fake(rest=lambda sound: "")
    w.s = Fake(ears=Fake(model="m", feed=lambda data, at=None: fed.append(np.frombuffer(data, np.int16))), names=None, state="live", push=lambda **k: None, voice=Fake(kind="local"), address_sent=None); w.told, w.at, w.pressed = "", 1.0, 0.0
    w.fresh(); w.mode, w.called, w.address, w.first, w.since, w.top = "said", "Hey Terp", "", True, 0.0, VOICE; w.hand = lambda text: handed.append(text) or True
    for level, many in parts:
        for _ in range(many):
            if w.mode: x = np.full(FRAME, level * 32767).astype(np.int16); x[0] = next(marks) % 30 if level < .001 else x[1]; w.take((1.0, x.tobytes()))
    voiced = [f for x in fed for f in x[:len(x) // FRAME * FRAME].reshape(-1, FRAME) if np.abs(f[1:]).max() > 40 + 32767 * room]; return reads, handed, len(voiced)


TAIL = .012                                     # far below a quarter of his loudest moment, and still his voice
one = behind((VOICE, 30), (TAIL, 24), (QUIET, 60)); check("the end of a request said softly: one request with all of it, and nothing of it goes to the call as well", (one[0][-1] >= 54 + 6, one[1], one[2]), (True, ["Open the notes"], 0))
one = behind((VOICE, 30), (QUIET, 5), (TAIL, 14), (QUIET, 60)); check("and after a short breath", (one[0][-1] >= 49 + 6, one[1], one[2]), (True, ["Open the notes"], 0))
one = behind((VOICE, 30), (QUIET, 60)); check("a plain request is over as soon as ever", (one[0], one[1], one[2]), ([30 + wake.EARLY], ["Open the notes"], 0))
one = behind((VOICE, 30), (TAIL, 200)); check("a television goes on behind him: that holds nothing up for long", (one[1], sum(one[0][-1:]) <= 30 + ears.SOFT + wake.DONE + 2), (["Open the notes"], True))


# "Hey Hermes, check the build. No wait, ask OMP instead.", with the last words said softly. The no in it is no answer: until he is quiet, nothing is handed over, and no word of it is lost
def request(short, whole, *parts):
    """What is handed over, and how much of a voice the ears of the call get. short: what the model writes as long as the soft words are not in the sound."""
    loud = sum(many for level, many in parts if level == VOICE)
    handed, fed = [], []; ears.voices = lambda: lambda frame: float(np.abs(frame).max() > .001)
    ears.read = lambda model, sound, names=None: "Hey Hermes, " + (whole if len(sound) // FRAME >= loud + SOFTS - 2 else short)
    w = wake.Wake.__new__(wake.Wake); w.sound = queue.Queue(); w.hung_up = -1.0; w.request = Fake(); w.judge = Fake(rest=lambda sound: "")
    w.s = Fake(ears=Fake(model="m", feed=lambda data, at=None: fed.append(np.frombuffer(data, np.int16))), names=None, state="live", push=lambda **k: None, log=lambda *a, **k: None, voice=Fake(kind="local"), address_sent=None)
    w.told, w.at, w.pressed, w.judge = "Hey Hermes", 1.0, 0.0, Fake(alone=False, lead=1, request=lambda *a: "")
    w.fresh(); w.mode, w.called, w.address, w.first, w.since, w.top = "said", "Hey Hermes", "hermes", True, 0.0, VOICE; w.hand = lambda text: handed.append(text) or True
    for level, many in parts:
        for _ in range(many):
            if w.mode: w.take((1.0, np.full(FRAME, level * 32767).astype(np.int16).tobytes()))
            elif level > .001: fed.append(np.full(FRAME, level * 32767, np.int16))
    return handed, sum(len(x) // FRAME for x in fed if len(x) and np.abs(x).max() > 40)


SOFTS = 28
for short, whole in (("check the bill. No wait, Asco.", "check the build. No wait, ask OMP instead."), ("draft a letter with no jokes", "draft a letter with no jokes and no emojis."), ("tell them no", "tell them no, and say why.")):
    check(f"a no in a request is no answer: {whole}", request(short, whole, (VOICE, 60), (TAIL, SOFTS), (QUIET, 60))[0], ["Hey Hermes, " + whole])
check("a stop behind the name still waits for nothing", request("stop.", "stop.", (VOICE, 30), (TAIL, 12), (QUIET, 60))[0], ["Hey Hermes, stop."])
import results as _results
check("price before non-range suffix like 4K keeps its value", [(p["value"], p["upto"]) for p in _results.prices("$299 - 4K")], [(299.0, None)])
check("valid scaled range still scales both ends", [(p["value"], p["upto"]) for p in _results.prices("$38-45k a year")], [(38000.0, 45000.0)])
print("good" if not bad else "not good"); sys.exit(bool(bad))
