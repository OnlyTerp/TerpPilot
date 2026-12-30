"""The last words of a sentence, soft or after a breath: they are heard, and no stop, no or yes waits for them. No model and no microphone.    python lab/hearsend_test.py"""
import os, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src")); sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import ears, turns, wake

good = []
def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else seen, flush=True)

# ---- the end of a sentence that is nothing by itself
for had, both, want in (("Send the invoice.", "Send the invoice to Karen.", "to Karen."), ("Copy the first three rows.", "Copy the first three rows into a new sheet.", "into a new sheet."), ("Open the calculator.", "Open the calculator.", ""), ("Open the calculator.", "Thank you for coming tonight everybody.", ""),
                        ("Send the invoice.", "Send the invoice. Yes.", ""), ("Send the invoice.", "Send the invoice. No.", ""), ("Send the invoice.", "Send the invoice. Stop.", ""), ("Send the invoice.", "Send the invoice, um.", ""), ("", "to Karen", ""), ("Send it.", "Send it " + "and more " * 9, "")):
    check(f"{had!r}, then {both[:40]!r}: {want!r}", turns.rest(had, both) == want, turns.rest(had, both))
a = np.ones(1600, np.float32); check("a phrase soon after another is heard behind it", len(turns.joined((a, "x", 10.0, .1), a, 10.5)) == 3200 + 8000 and turns.joined((a, "x", 10.0, .1), a, 13) is a and turns.joined(None, a, 1) is a)

# ---- the ears
class Clip:
    """Loudness says what is a voice here, and the words are told by how long the sound is."""
    def __init__(c, reads, asked=False):
        c.got, c.asked, c.reads = [], [], list(reads); ears.voices = lambda: lambda frame: float(np.abs(frame).mean() > .004)
        ears.read = lambda model, sound, likely=None: (c.asked.append(len(sound)), c.reads.pop(0) if c.reads else "")[1]
        c.e = ears.Ears(lambda text, *_: c.got.append((text,)), Fake(), whole=True); c.e.approving = lambda: asked; c.e.up.wait(5)
    def play(c, *parts):
        rng = np.random.default_rng(3); s = np.concatenate([rng.normal(0, 1, int(t * 16000)) * loud for t, loud in ((.6, 0), *parts, (.9, 0))])
        c.e.feed((s * 32767).clip(-32768, 32767).astype(np.int16).tobytes()); c.e.sound.put(None); end = time.time() + 5
        while not c.e.sound.empty() and time.time() < end: time.sleep(.01)
        time.sleep(.2); return c.got
got = Clip(["Send the invoice.", "", "Send the invoice to Karen."]).play((1, .1), (.6, 0), (.5, .1)); check("two words that are nothing alone are read behind the rest", [t for t, in got] == ["Send the invoice.", "to Karen."], got)
for long in (.3, .7, 1.3):
    c = Clip(["Bye."]); c.play((long, .1)); check(f"{long} s of voice: so many frames are counted", abs(c.e.spoke - long * 16000 / 512) < 3, c.e.spoke)
got = Clip(["Send the invoice.", "", "Send the invoice to Karen."], asked=True).play((1, .1), (.8, 0), (.5, .1)); check("not while a question is open", [t for t, in got] == ["Send the invoice."], got)
for said, open_ in (("Stop.", False), ("No.", False), ("Yes.", True), ("Yes.", False), ("Yes, I told you.", True), ("Stop, I told you.", False), ("That's enough.", False), ("Never mind.", False), ("Bye.", False)):
    c = Clip([said], asked=open_); got = c.play((.7, .1), (.6, .012)); check(f"{said} is handed on as it was read, whatever goes on softly behind it", got and got[0][0] == said and c.asked[0] < 1.4 * 16000, (got, c.asked))
c = Clip(["Hm the", "Yes."], asked=True); got = c.play((.7, .1), (.6, .012)); check("while a question is open a soft voice holds up nothing at all", c.asked[0] < 1.4 * 16000 and got[0] == ("Hm the",), (got, c.asked))
c = Clip(["Open the calculator.", ""]); got = c.play((.7, .1), (.6, .012)); check("all of it read again is nothing: what was heard at first still counts", got == [("Open the calculator.",)] and len(c.asked) > 1, (got, c.asked))
c = Clip(["Oh dear. Stop.", ""]); got = c.play((.7, .1), (.6, .012)); check("a stop at the end of it is not held up either", got and got[0] == ("Oh dear. Stop.",) and c.asked[0] < 1.4 * 16000 and len(c.asked) < 3, (got, c.asked))
c = Clip(["Open the calculator.", "", ""]); got = c.play((.7, .1), (.6, .012), (.9, 0), (.5, .1)); check("and is not said a second time with the next phrase", got == [("Open the calculator.",)], (got, c.asked))
c = Clip(["Open the calculator.", "And the notes."]); got = c.play((.7, .1), (.4, .012), (.8, .7)); check("a much louder voice right behind it: what was heard is handed on, and then the other", [t for t, in got] == ["Open the calculator.", "And the notes."], (got, c.asked))
for both, alone, want in (("", "Stop.", ["Oh dear me.", "Stop."]), ("Oh dear me.", "Stop.", ["Oh dear me.", "Stop."]), ("Oh dear me.", "No.", ["Oh dear me.", "No."]), ("Oh dear me shop.", "Stop.", ["Oh dear me.", "Stop."]), ("Oh dear me. Stop.", "Stop.", ["Oh dear me.", "Stop."]), ("Oh dear me. Know any Lauren.", "No, I mean Lauren.", ["Oh dear me.", "No, I mean Lauren."]), ("Oh dear me guess.", "Yes.", ["Oh dear me.", "Yes."]), ("Oh dear meat.", "eat", ["Oh dear meat."]), ("Oh dear me and you.", "and you", ["Oh dear me and you."])):
    c = Clip(["Oh dear me.", both, alone]); got = c.play((.7, .1), (.3, .012), (.4, .1)); check(f"read together {both!r}, the end alone {alone!r}: {want}", [t for t, in got] == want, (got, c.asked))
c = Clip(["Open the", "Open the calculator."]); got = c.play((.7, .1), (.6, .012)); check("the soft end of an order is read with it", [t for t, in got] == ["Open the calculator."], (got, c.asked))

# ---- while the model is loaded anew
def loading(seconds, whole=True, fails=False):
    """He talks for so long while another model is being loaded, and it is there half a second after that."""
    ready, said, told = threading.Event(), [], []; load, ears.load = ears.load, lambda *a, **k: (ready.wait(5), 1 / 0 if fails else Fake())[1]
    ears.voices = lambda: lambda frame: float(np.abs(frame).mean() > .004); ears.read = lambda model, sound, likely=None: (said.append(len(sound) / 16000), "Open the calculator.")[1]
    e = ears.Ears(lambda *a: None, Fake(), whole=whole, want=dict(use="auto", device="cpu"), tell=lambda *a: told.append(a)); e.up.wait(5); e.model = Fake(); e.anew(); rng, now = np.random.default_rng(4), time.perf_counter
    zero = now(); ears.time = Fake(perf_counter=lambda: zero + at[0], sleep=time.sleep); at = [0.]
    for i in range(int(seconds * 16000 / 512)): at[0] += .032; e.feed((rng.normal(0, .1 if i > 9 else 0, 512) * 32767).astype(np.int16).tobytes())
    kept = e.sound.qsize(); ready.set(); e.up.wait(5)
    for _ in range(20): at[0] += .032; e.feed(bytes(1024))
    end = time.time() + 10
    while not fails and whole and (e.sound.qsize() or e.talking) and time.time() < end: time.sleep(.02)
    time.sleep(.4); ears.time, ears.load = time, load; left = e.sound.qsize(); e.close(); return kept, said, told, left
kept, said, told, left = loading(1.6); check("what he says while the speech model is loaded is heard once it is there", said and said[0] > 1.2 and not told, (kept, said, told))
kept, said, told, left = loading(40); check("too much for that: the newest half minute is kept, and he is told once", 900 < kept < 960 and len(told) == 1 and told[0][1], (kept, told))
kept, said, told, left = loading(1.6, whole=False); check("with a voice service, which hears him itself, nothing waits here", not kept and not said, (kept, said))
kept, said, told, left = loading(1.6, fails=True); check("no model came of it: nothing of the sound is kept", kept and not left and not said, (kept, left, said))

# ---- the key he talks with
def held(late, after=30, speech=.1):
    """He says 1.28 s and lets go; so many blocks of it come in only then, and then the quiet of the room."""
    read = []; ears.read = lambda model, sound, names=None, prompt=False: read.append(len(sound)) or "words"
    s = Fake(push=lambda **k: None, ears=Fake(model=object(), feed=lambda d: None), state="idle", names=Fake(look=lambda: None), survive=lambda w, e: read.append(repr(e)), speakers=None)
    w = wake.Wake(s); handed = threading.Event(); w.hand = lambda text: handed.set() or True; ears.voices = lambda: lambda frame: float(np.abs(frame).mean() > .01)
    rng = np.random.default_rng(5); block = lambda loud: (rng.normal(0, loud, 512) * 32767).clip(-32768, 32767).astype(np.int16).tobytes(); w.press(); time.sleep(.05)
    for _ in range(40 - late): w.takes(block(.1))
    w.release(True); let_go = time.perf_counter(); took = None
    for i in range(late + after):
        time.sleep(.032); w.takes(block(speech if i < late else .0002)); took = took or handed.is_set() and time.perf_counter() - let_go
        if took: break
    took = took or handed.wait(1) and time.perf_counter() - let_go; w.close(); return read, took
for late in (0, 1, 2, 4, 8): read, took = held(late); check(f"the last {late * 32} ms come in after he let go: they are read, in {took:.2f} s", read and read[-1] >= 40 * 512 and took < .55, (read, took))
read, took = held(0, after=0); check("the microphone is closed at once: he waits no longer than a third of a second", read and read[-1] == 40 * 512 and took < .5, (read, took))
read, took = held(60, after=0); check("somebody goes on and on: that is not waited for", took and took < .6, (read, took))
print(f"{sum(good)} of {len(good)}", "hearsend: all good" if all(good) else "good"); sys.stdout.flush(); os._exit(not all(good))
