"""He talks while the program does (src/beside.py). All of the sound here is made up: hummed syllables as voices, and rooms from dying noise. No microphone, no model."""
import importlib
import queue
import sys
import threading
import types
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent / "elsewhere"), str(Path(__file__).resolve().parents[1] / "src")]
import beside  # noqa: E402
import words  # noqa: E402

RATE, good, all_ = beside.RATE, 0, 0


def check(what, ok, more=""):
    global good, all_
    good, all_ = good + bool(ok), all_ + 1
    print("ok  " if ok else "BAD ", what, "" if ok else more)


def voice(seconds, pitch, seed):
    """Hummed syllables, each with its own pitch and colour."""
    g, out = np.random.default_rng(seed), []
    while sum(map(len, out)) < seconds * RATE:
        n = int(g.uniform(.12, .3) * RATE)
        t, f = np.arange(n) / RATE, pitch * g.uniform(.8, 1.3)
        tops = g.uniform(300, 3000, 3)
        s = sum(np.sin(2 * np.pi * f * k * t + g.uniform(0, 6)) * sum(np.exp(-((f * k - top) / 250) ** 2) for top in tops) for k in range(1, int(7000 / f)))
        out += [(s + .15 * g.standard_normal(n)) * np.hanning(n), np.zeros(int(g.uniform(.02, .08) * RATE))]
    x = np.concatenate(out)[:int(seconds * RATE)]
    return (.08 * x / np.sqrt(np.mean(x ** 2))).astype(np.float32)


def room(delay, seed):
    """The way from the loudspeaker to the microphone: so many ms, and then it dies away."""
    g, n = np.random.default_rng(seed), int(.2 * RATE)
    h = g.standard_normal(n) * np.exp(-np.arange(n) / RATE * 30) * .1
    h[0] = 1
    return np.concatenate((np.zeros(int(delay * RATE / 1000)), h)).astype(np.float32)


def played(ours, his=None, at=0.0, way=None, loud=1.0, seconds=5.0):
    """Puts it through, block by block. Gives what it found, when, and what the ears got."""
    n = int(seconds * RATE) // 512 * 512
    o, mic = np.zeros(n, np.float32), .0003 * np.random.default_rng(1).standard_normal(n).astype(np.float32)
    o[RATE // 2:][:len(ours)] = ours[:n - RATE // 2]
    if way is not None:
        mic += loud * np.convolve(o, way)[:n].astype(np.float32)
    if his is not None:
        a = RATE // 2 + int(at * RATE)
        mic[a:a + len(his)] += his[:n - a]
    found, got = [], []
    b = beside.Beside(found.append, lambda sound, end, anew: got.append((sound, end, anew)), lambda: lambda x: float(np.sqrt(np.mean(x ** 2)) > .004) if len(x) else 0.0, lambda: .08)
    talks, now = b.voices(), 100.0
    for i in range(0, n, 512):
        now = 100 + (i + 512) / RATE
        b.take(np.concatenate((mic[i:i + 512], o[i:i + 512])), now, talks)
    return b, [t - 100.5 for t in found], got


ours, his = voice(3, 190, 1), voice(.8, 110, 2)
for delay in (20, 120, 300):
    b, found, got = played(ours, his, 1.8, room(delay, delay))
    check(f"he is found over its voice, {delay} ms away", len(found) == 1 and abs(found[0] - 1.8) < .3, found)
    first = got[0] if got else (np.zeros(1), 0, False)
    check("  and the ears get it anew, from before he began", first[2] and first[1] - len(first[0]) / RATE < 102.3 and not any(anew for _, _, anew in got[1:]), first[1:])
    check("  so that phrase has its beginning", b.covers(102.3) and not b.nobody(102.3) and not b.covers(100.2))
    b, found, got = played(ours, None, 0, room(delay, delay))
    check("  and its own voice alone is nobody", not found and not got and (b.nobody(102.3) or delay == 300), (found, [(round(t - 100.5, 2), bool(x)) for t, x in b.seen if x], b.echo.there, len(b.seen)))
b, found, _ = played(ours, his, 1.8)
check("with headphones he is found as well", len(found) == 1 and abs(found[0] - 1.8) < .3 and b.echo.there is False, (found, b.echo.there))
new = beside.Beside()
new.echo.dry, new.sure, new.came, new.born = False, 30.0, 100.4, 100.0
check("in the first second of its voice nothing is surely his, unless he has headphones on", not new.surely(100.4))
new.came = 101.5
check("  later it is", new.surely(101.5))
new.came, new.echo.dry = 100.4, True
check("  and with headphones", new.surely(100.4))
check("  and surely, but only that phrase", b.surely(102.3) and not b.surely(103.2) and not b.surely(100.8))
check("  and nothing is called its own", not b.nobody(102.3) and not b.too_new(100.6))
jumps = np.convolve(np.concatenate((np.zeros(8000), ours, np.zeros(32000))), room(280, 9))[:80000]
for at in range(8000, 80000, 6000):
    jumps[at:at + 6000] = np.roll(jumps, 317 * (at // 6000 % 5))[at:at + 6000]
b = beside.Beside(lambda since: found.append(since), lambda *a: None, lambda: lambda x: 1.0, lambda: .08)
found, own = [], np.concatenate((np.zeros(8000), ours, np.zeros(32000)))[:80000]
for i in range(0, 79872, 512):
    b.take(np.concatenate((jumps[i:i + 512], own[i:i + 512])).astype(np.float32), 100 + (i + 512) / RATE, b.voices())
check("an echo whose way keeps changing is not taken for him, nor for headphones", not found and b.echo.there is not False, (found, b.echo.there, b.echo.alike))
b, found, _ = played(np.concatenate((ours[:RATE], np.zeros(4 * RATE, np.float32), ours[:RATE // 4])), voice(.5, 110, 2), 5.05, seconds=7)
check("with headphones that is still known at the next sentence, however short", len(found) == 1 and b.echo.there is False, (found, b.echo.there))
b.take(np.zeros(1024, np.float32), 120.0, b.voices())
way, both = room(60, 5), np.concatenate((ours, ours))
for i in range(0, 5 * RATE // 512 * 512, 512):
    o = both[i:i + 512]
    b.take(np.concatenate((np.convolve(both[:i + 512], way)[i:i + 512].astype(np.float32), o)), 121 + (i + 512) / RATE, b.voices())
check("  until he takes them off, and then it is not taken for him either", len(found) == 1 and b.echo.there is True, (found, b.echo.there))
b, found, _ = played(ours, voice(.4, 110, 2), 3.2, seconds=6)
check("a word at the end of its voice is found once, and then the other track is used again", len(found) == 1 and not b.on, (found, b.on))
b, found, _ = played(np.concatenate((ours, np.zeros(2 * RATE, np.float32), ours[:RATE])), voice(.6, 110, 2), 4.35, seconds=8)
check("what he said just before its voice began is not found again", found == [], found)
b, found, _ = played(ours, .4 * his, 1.8, room(60, 5), .5)
check("a softer voice", len(found) == 1, found)
b, _, _ = played(ours, None, 0, room(60, 5))
check("the first second of its voice is too new", b.too_new(100.8) and not b.too_new(102.3) and not b.too_new(100.0))

b = beside.Beside()
check("nothing runs before it talks", b.thread is None and not b.on and not b.covers(1.0) and not b.nobody(1.0) and not b.too_new(1.0))

check("words out of what it said", words.within("No.", "No, that is not possible.") and not words.within("Stop.", "No, that is not possible.") and not words.within("", "No."))

app = importlib.import_module("app")


def session(**how):
    s = app.Session.__new__(app.Session)
    s.pushed, s.fed = [], []
    s.__dict__.update(dict(state="live", alone=True, pending=None, mode="", saying="No, that is not possible.", dictation=types.SimpleNamespace(on=False), speakers=types.SimpleNamespace(on=True, sounding=-99.0),
                           held_back=app.collections.deque(maxlen=40), push=lambda **m: s.pushed.append(m), log=lambda *a, **k: None,
                           under=types.SimpleNamespace(on=False, sure=12.0, nobody=lambda t: False, too_new=lambda t: False, covers=lambda t: False, feed=lambda d, t: s.fed.append(d), close=lambda: s.fed.append(None))), **how)
    return s


s = session()
s.heard_beside(0.0)
check("its voice is held, not thrown away", s.pushed == [{"t": "speak", "hold": True}], s.pushed)
s.sound(bytes(beside.PAIR))
check("both tracks are looked at in a call", s.fed == [bytes(beside.PAIR)])
for what, how in (("while he dictates", dict(dictation=types.SimpleNamespace(on=True))), ("on hold", dict(mode="hold")), ("outside a call", dict(state="off")), ("with a voice service and no ears on this PC", dict(alone=False, voice=types.SimpleNamespace(kind="chatgpt"), ears=types.SimpleNamespace(model=None))),
                  ("while another program plays", dict(speakers=types.SimpleNamespace(on=True, sounding=app.time.perf_counter())))):
    s = session(**how)
    s.both(b"x")
    check("but not " + what, s.fed == [], s.fed)

s = session(alone=False, voice=types.SimpleNamespace(kind="chatgpt"), ears=types.SimpleNamespace(model="small.en"))
s.both(b"x")
check("with the live voice as well, if this PC has ears", s.fed == [b"x"], s.fed)
now = app.time.perf_counter()
s = session(speakers=types.SimpleNamespace(on=True, sounding=now - .6))
s.both(b"x")
check("nor right after that", s.fed == [], s.fed)
s.speakers.sounding = now - 1.5
s.both(b"y")
check("but nothing that came since is lost", s.fed == [b"x", b"y"], s.fed)

s = session(ears=types.SimpleNamespace(feed=lambda d: s.fed.append(d)), listening=None, wake=None)
s.speakers.clean = lambda d: d
s.under.on, s.under.end = True, app.time.perf_counter()
s.sound(b"a")
check("while the ears have him from there, the other track waits", s.fed == [], s.fed)
s.under.end -= 1
s.under.close = lambda: setattr(s.under, "on", False)
s.sound(b"b")
check("and is there again as soon as nothing comes from there", s.fed == [b"b"], s.fed)

s = session()
check("his stop counts", not s.its_own("Stop.", 1.0) and not s.its_own("No.", 1.0))
s.under.too_new = lambda t: True
check("its own first word does not, nor a yes nobody asked for", s.its_own("No.", 1.0) and s.its_own("Yes.", 1.0))
check("a stop that it did not say counts there too", not s.its_own("Stop.", 1.0))
s.pending = {"at": 0}
check("a yes to a question goes on to where it is asked for again", not s.its_own("Yes.", 1.0))
s = session()
s.under.nobody = lambda t: True
check("what was left of its own voice is nobody's words", s.its_own("Okay.", 1.0))

s = session(full_line="OMP in the main window says: Here is what I found. There is more.", voice=types.SimpleNamespace(times=types.SimpleNamespace(between=lambda a, b: "what i found" if a < 50 else "")))
s.under.covers, s.under.echo, s.under.surely = lambda t: t < 5 or t > 50, types.SimpleNamespace(there=True), lambda t: t == 2.0
check("its own sentence is not his, also when he broke it off", s.repeats("MP and the main window says", 1.0, 1.9) and s.repeats("Here is what I", 6.0, 6.9))
check("  his own words are, and a stop always is", not s.repeats("Will it rain in Chicago tomorrow?", 1.0, 1.9) and not s.repeats("Stop.", 1.0, 1.9) and not s.repeats("MP and the main window says", 9.0, 9.9))
check("  and so is what sounds like it but is far louder, or came when it had been quiet for a while", not s.repeats("Here is what I need", 2.0, 2.9) and not s.repeats("Here is what I need", 60.0, 60.9))
s.under.echo.there = False
check("  or with headphones on", not s.repeats("Here is what I need", 1.0, 1.9))

s = session(near=.1, ears=types.SimpleNamespace(level=1.0))
s.under.covers = lambda t: t < 5
s.placed("Open the first file.", 1.0)
s.ears.level = .1
check("after he talked over its voice his normal voice is not far away", not s.far(), s.near)
s.ears.level = .2
s.placed("Open the first file.", 9.0)
check("  and how loud he is, is still learned from the usual track", abs(s.near - .15) < 1e-9, s.near)

import speech  # noqa: E402
import struct  # noqa: E402

line, rate = "Should I send it? No, wait, there is one more message from Ann.", 16000
sound = np.concatenate([np.concatenate((.3 * np.ones(int(.06 * rate * (len(w) + 1))), np.zeros(rate // 50))) for w in words.clean(line)])
wav = b"RIFF" + bytes(18) + struct.pack("<HIIHH", 1, rate, 2 * rate, 2, 16) + b"data" + bytes(4) + (sound * 32767).astype("<i2").tobytes()
t = speech.Times()
t.sound(4, line, wav)
t.begins(4)
at, long = t.played[-1][1], len(sound) / rate
check("it knows its words and their times", len(wav) - 44 == 2 * len(sound) and t.between(at, at + .3).startswith("should i") and "ann" not in t.between(at, at + .3) and t.between(at + long - .1, at + long).endswith("ann"), t.between(at, at + .3))
check("  and says nothing about later", t.between(at + long + 2, at + long + 3) == "")
t.ends(4)
t.played[-1][3] = at + .5
check("  nor about what he cut off", "ann" not in t.between(at, at + 9), t.between(at, at + 9))
check("behind a sentence that broke off the echo still counts, behind a whole one a quick yes is his", t.between(at + .8, at + .8, .15) != "")
t.played[-1][3] = at + long
check("  that is the whole one", t.between(at + long + .3, at + long + .3, .15) == "" and t.between(at + long + .3, at + long + .3) != "")
check("the same word, and what comes back garbled for a yes", words.same_words("No.", "no wait there") and words.same_words("Hold it!", "on it") is (words.verdict("Hold it!") is True and True))
check("  and any yes for a yes of its own", words.same_words("Yeah, yeah.", "say yes to send it") and not words.same_words("Stop.", "say yes to send it"))
check("  but no other stop", not words.same_words("Stop.", "the top one") and not words.same_words("Yes.", "one more message"))


def gate(text, own="", raw=True, usual="", during="", dry=None, sure=False, out=False, **how):
    """What becomes of these words over its voice: what the gate says, and what was done."""
    done = []
    s = session(voice=types.SimpleNamespace(heard_out=lambda question='': out, times=types.SimpleNamespace(between=lambda a, b, late=.65: own if late > .5 else during), hush=lambda: done.append("quiet")), speak=lambda t: done.append(t), no_head=lambda: None, piece=("", 0.0),
                choosing=lambda: False, timers=None, address_doubt=None, verdict=lambda p, t: words.verdict(t), doubt_stop=lambda *a: done.append("held") or s.job, job=False, **how)
    s.under.covers = lambda a, b=None: raw
    s.under.echo = types.SimpleNamespace(there=False if dry else True)
    s.under.too_new = lambda t: False
    s.under.surely = lambda t, least=20: sure * 20 >= least
    s.usual, s.ears = [(1.1, bytes(1024))], types.SimpleNamespace(look_again=lambda x: usual if len(x) == 512 else "?")
    return s.over_its_voice(text, 1.0, 1.4), done, s


ASK, card = "Was that you? Please say it again.", {"put": .5}
for yes in ("Yes.", "Yeah.", "Yes, send it.", "Do it!", "Sure."):
    got, done, s = gate(yes, pending=card)
    check(f"{yes} over its voice approves nothing: it is quiet and asks once", got is True and done == ["quiet", ASK], (got, done))
    check("  the second time it only listens", s.over_its_voice(yes, 1.0, 1.4) is True and done == ["quiet", ASK, "quiet"], done)
    check("  on the usual track the usual rules hold", gate(yes, raw=False, pending=card)[:2] == (None, []))
check("a yes that stands far out of all that could be left of its voice counts", gate("Yes.", sure=True, pending=card)[:2] == (None, []) and gate("Stop.", sure=True, pending=card)[:2] == (None, []))
check("  so does one that stands out half as far, if the other track has it as well", gate("Yes.", sure=.5, usual="Yes", pending=card)[:2] == (None, []) and gate("Yes.", sure=.5, usual="Yet", pending=card)[0] is True)
check("  not if it said that itself then, nor while the question is still being read", gate("Yes.", "say yes", sure=True, pending=card)[:2] == (False, []) and gate("Yes.", sure=True, pending={"put": None})[:2] == (False, []))
check("  into its very last word it counts, if it is so clearly his", gate("Yes.", sure=True, out=True, pending={"put": None})[:2] == (None, []) and gate("Yes.", out=True, pending={"put": None})[:2] == (False, []))
s = session(speaking=True, mode="", far=lambda: False, doing=lambda: "", unsent=lambda: False)
check("a Wait that was hardly read makes it quiet while it only talks", s.unsure("Wait") and not s.unsure("Weight"))
s.doing = lambda: "tidy the desk"
check("  while a job runs that is asked, as before", not s.unsure("Wait"))
check("the usual track says the same: then a stop and a no count at once", gate("Stop.", usual="Stop!")[:2] == (None, []) and gate("No.", usual="No.", pending=card)[:2] == (None, []))
check("  not if it says something else", gate("Stop.", usual="Yes.", pending=card)[0] is True)
check("  and never a yes", gate("Yes.", usual="Yes.", pending=card)[0] is True)
check("  on the usual track not either while the loudspeaker talks", gate("Yes.", raw=False, during="to alex", pending=card)[1] == ["quiet", ASK])
check("  but right behind the question, with headphones, and any stop, as ever", all(gate(*x, raw=False, pending=card, **k)[:2] == (None, []) for x, k in ((("Yes.",), {}), (("Yes.",), dict(during="to alex", dry=True)), (("Stop.",), dict(during="to alex")))))
check("nobody asked for a yes: its voice goes on", gate("Yes.")[:2] == (False, []))
check("a question that is still being read is read to its end", gate("Yes.", pending={"put": None})[:2] == (False, []))
got, done, s = gate("Stop.")
check("a stop with nothing going on is only quiet", got is True and done == ["held", "quiet"], (got, done))
got, done, s = gate("Stop.", pending=card)
check("a stop over a question is asked for again, and answers nothing", got is True and ASK in done, done)
check("a goodbye does not hang up", gate("Goodbye.")[0] is True)
check("its own word at that moment is nobody's, on either track", gate("No.", "no wait", raw=False)[:2] == (False, []) and gate("No.", "no wait")[:2] == (False, []))
check("an order goes on as ever", gate("Hey Hermes, call the folder summer trip.")[0] is None and gate("No, call Ann instead.")[0] is None)

held = []
s = session(active="tidy the desk", epoch=1, speech_cut=0, showing=threading.RLock(), his_part=lambda: "",
            terppilot=types.SimpleNamespace(roll=types.SimpleNamespace(on=False), hold=lambda o, why, timeout: held.append(o) or True, release=lambda o: held.remove(o)))
was, app.threading = app.threading, types.SimpleNamespace(Timer=lambda secs, do: types.SimpleNamespace(start=lambda: held.append(do)))
check("a job is held for that, and not ended", s.doubt_stop("Stop.", 1.0, 1.4) and s._stop_doubt and len(held) == 2, held)
held.pop()()
app.threading = was
check("  and goes on by itself when it was nobody", s._stop_doubt is None and held == [], held)

import ears  # noqa: E402
e = ears.Ears.__new__(ears.Ears)
e.model, e.sound = True, queue.Queue()
e.instead(np.full(512, .5, np.float32), 7.0, True)
at, sound, *anew = e.sound.get_nowait()
check("the ears get it with its time, and begin anew", at == 7.0 and anew == [True] and len(sound), (at, anew))



class Two:
    """Writes down which of two loudnesses is in the sound: what he said before its voice began, and what he said over it."""
    many, model = False, types.SimpleNamespace(device="cpu")

    def __init__(self):
        ears.keeping(self)

    def encode(self, sound):
        return np.zeros((1, 1000, 4), np.float32)

    def transcribe(self, sound, **k):
        got = " ".join(w for w, a in (("before", .08), ("over", .04)) if (abs(np.abs(sound) - a) < .004).sum() > 3 * ears.FRAME)
        return [types.SimpleNamespace(text=" " + got, no_speech_prob=.02, avg_logprob=-.1, tokens=[1] * 5, end=1.0)], None


def switched(pre, new, own, tail=30):
    """The usual track, then the better one from 6 frames before its end. own: how many frames before that end its own voice had begun."""
    said, tone = [], lambda a: (a * np.where(np.arange(ears.FRAME) % 2, 1, -1)).astype(np.float32)
    was, ears.voices = ears.voices, lambda: lambda frame: float(np.abs(frame).max() > .01)
    held, ears.threading.Thread = ears.threading.Thread, lambda **k: types.SimpleNamespace(start=lambda: None)
    try:
        e = ears.Ears(lambda text, began, ended: said.append(text), whole=True, want=dict(use="on", device="cpu"))
        e.model, at, step = Two(), app.time.perf_counter() - 9, ears.FRAME / RATE
        for a in pre:
            at += step
            e.sound.put((at, tone(a)))
        own_at, end = at - own * step, at + (len(new) - 6) * step
        e.instead(np.concatenate([tone(a) for a in new]), end, own_at)
        for i in range(tail):
            e.sound.put((end + (i + 1) * step, tone(0)))
        e.sound.put(None)
        take, e.waits = e.sound.get, None
        def get():
            got = take()
            e.waits = e.talking if got is None else None      # just before the end, which lets go of everybody
            return got
        e.sound.get = get
        e.listen()
    finally:
        ears.voices, ears.threading.Thread = was, held
    return " ".join(said).split(), e


got, _ = switched([0] * 14 + [.08] * 20, [.04] * 20, 3)
check("he was in the middle of a sentence when its voice began: the first half of it stays", got == ["before", "over"], got)
got, _ = switched([0] * 14 + [.08] * 12 + [0] * 6, [0] * 6 + [.04] * 14, 6)
check("  and so does what he had just said, and nobody has sent off yet", got == ["before", "over"], got)
got, _ = switched([0] * 14 + [.08] * 20, [.04] * 20, 22)
check("  but not what came in while its voice was on: that is a rest of its own", got == ["over"], got)
_, e = switched([0] * 14 + [.08] * 20, [0] * 20, 22)
check("no words in it after all: nobody waits for him to finish", e.waits is False, e.waits)

print(f"{good} of {all_}")
sys.exit(good != all_)
