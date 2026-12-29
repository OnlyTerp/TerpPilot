"""The last words of a sentence, soft or after a breath: they are heard, and no stop, no or yes waits for them. No model and no microphone.    python lab/hearsend_test.py"""
import os, sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src")); sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import ears, turns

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
got = Clip(["Send the invoice.", "", "Send the invoice to Karen."], asked=True).play((1, .1), (.8, 0), (.5, .1)); check("not while a question is open", [t for t, in got] == ["Send the invoice."], got)
for said, open_ in (("Stop.", False), ("No.", False), ("Yes.", True), ("Yes.", False), ("Yes, I told you.", True), ("Stop, I told you.", False), ("Never mind.", False), ("Bye.", False)):
    c = Clip([said], asked=open_); got = c.play((.7, .1), (.6, .012)); check(f"{said} is handed on as it was read, whatever goes on softly behind it", got and got[0][0] == said and c.asked[0] < 1.4 * 16000, (got, c.asked))
c = Clip(["Hm the", "Yes."], asked=True); got = c.play((.7, .1), (.6, .012)); check("while a question is open a soft voice holds up nothing at all", c.asked[0] < 1.4 * 16000 and got[0] == ("Hm the",), (got, c.asked))
c = Clip(["Open the", "Open the calculator."]); got = c.play((.7, .1), (.6, .012)); check("the soft end of an order is read with it", [t for t, in got] == ["Open the calculator."], (got, c.asked))

print(f"{sum(good)} of {len(good)}", "hearsend: all good" if all(good) else "good"); sys.stdout.flush(); os._exit(not all(good))
