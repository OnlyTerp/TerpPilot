"""How long is he waited for? No longer than needed after a whole sentence, longer after one that lacks something, and as long as he is used to.

    python lab/breath_test.py        no sound, no model, no window. Seconds
"""
import sys, time
from pathlib import Path
from types import SimpleNamespace as Fake
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import ears, pauses_test, tongue, words

WHOLE = "Send the invoice to Karen.|Send Karen the invoice.|Rename the file to budget draft.|Actually, make it blue.|Set a ten minute timer.|Put it next to the logo.|Tell Omar the keys are under the mat.|Remind me to water the plants.|What time is it?|Which one is cheaper?|Close the browser when the download is done.|If it rains, tell me.|Show me what you have.|Merge the pull request.|Switch the windows.|Turn the page.|Put these two windows side by side.|Send the reply now.|Call me when you can.|Until when can I hand in my expenses?"
LACK = "Send the invoice.|Rename the file.|Move the second card.|Put the meeting with Omar.|Tell Omar.|Tell Omar. The keys are|Remind me tomorrow.|Reply to Karen.|Write an email to Louise.|Add milk. Eggs.|Book the room.|If the price is under fifty.|I think we should|How many people|Which of these?|Post it with the caption,|Find the photo that|Search for a hotel near|Set the alarm before|Put the red card in|Move the card by"
AS_EVER = {"Look for the invoice in": 1.8, "Set the arm to": 3.0, "The mats arrived": 1.4, "I want five of those": .5, "No, not that one": .45, "Stop": .7, "Is there a train?": .5}
good = []
def check(name, ok, seen=""): good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else seen, flush=True)

bad = [(t, words.patience(t)) for t in WHOLE.split("|") if words.patience(t) > .1]; check("a whole sentence", not bad, bad)
bad = [(t, words.patience(t)) for t in LACK.split("|") if words.patience(t) < 1.1]; check("something has to follow", not bad, bad)
bad = [(t, words.patience(t)) for t, s in AS_EVER.items() if abs(words.patience(t) - s) > .01]; check("the others as ever", not bad, bad)
tongue.use("de"); check("another language as ever", words.patience("Schick Karen die Rechnung") == words.settles("Schick Karen die Rechnung"), ""); tongue.use("en")
check("a model for the sound", (words.patience("The mats arrived", .9), words.patience("Send it to Karen.", .1), words.patience("Set the arm to", .99)) == (.1, 1.4, 3.0))


def timed(name, once):
    """A busy PC runs everything late, so what is measured in tenths of a second gets three tries."""
    for _ in range(3):
        ok, seen = once()
        if ok: break
    check(name, ok, seen)


def call(**more):
    """A call with the local voice and the real planner loop. closed: when his request was."""
    c = pauses_test.Call(("zzz", "zzz"), "local", **more); c.closed = lambda: [t for t, kind, _ in c.log if kind == "heard"]; c.zero = time.perf_counter(); return c
def says(c, text, pause=0.0):
    """He said it a quarter of a second ago, after so many seconds of quiet."""
    time.sleep(pause); now = time.perf_counter(); c.s.turn_here(text, now - .26, now - .25); return now - c.zero

for think, least, most in ((.05, .05, .35), (2.0, .4, .7)):       # the brain is ready, or not: then closing it would win nothing
    def once():
        c = call(think=think); at = says(c, "Send the invoice to Karen."); time.sleep(.9); c.s.state = "over"; return c.closed() and least < c.closed()[0] - at < most, c.log
    timed(f"closed when that helps, {think} s", once)
def once():
    c = call(); says(c, "Send the invoice."); says(c, "To Karen.", .8); time.sleep(.9); c.s.state = "over"; return [k["text"] for _, kind, k in c.log if kind == "heard"] == ["Send the invoice. To Karen."], c.log
timed("waits for the rest", once)

def slow_speaker(before):
    """He always stops for a second in the middle. Closed after the first half, or did it wait?"""
    c = call(think=3.0); c.s.breaths.extend(before); says(c, "Copy the first three rows."); time.sleep(.8); c.s.ears.talking = True; time.sleep(.2); says(c, "into a new sheet."); c.s.ears.talking = False; time.sleep(1.3)
    c.s.state = "over"; return [k["text"] for _, kind, k in c.log if kind == "heard"], list(c.s.breaths)
def once():
    one = slow_speaker([]); two = slow_speaker(one[1] + [0.0]); three = slow_speaker(one[1] + [0.0] + two[1][-1:]); return [len(x[0]) for x in (one, two, three)] == [2, 2, 1] and three[0][0].endswith("into a new sheet."), (one, two, three)
timed("used to his pauses after two of them", once)
c = call(); [c.s.breaths.append(x) for x in (0, 0, .9, 0, 0)]; check("one long pause changes nothing", c.s.slowly() <= 0, c.s.breaths); c.s.state = "over"

for name, step, soon in (("the brain knows what to do about it", '{"do":"click","id":1}', True), ("it only has an answer", '{"do":"answer","say":"I see."}', False)):
    def once():
        c = call(); feed = c.terppilot.brain; feed.ask = lambda prompt, tell, picture=None, step=step: (time.sleep(.2), tell(step + "\n"), dict(final="", text=""))[2]
        at = says(c, "The total in the last row looks wrong."); time.sleep(1.9); wait = c.closed()[0] - at if c.closed() else 9; c.s.state = "over"; return .6 < wait < 1.0 if soon else 1.3 < wait < 1.9, (wait, c.log)
    timed(name, once)

ears.read, ears.voices, got, given = lambda model, sound, likely=None: "Open it", lambda: None, [], []       # the place for that model: it gets the phrase, and its word is there with the text
for judge, want in ((lambda sound: (given.append(len(sound)), .8)[1], .8), (lambda sound: 1 / 0, None)):
    e = ears.Ears(lambda *a: got.append(e.sure), Fake(), whole=True, ending=judge); e.up.wait(5); noise = np.random.default_rng(1).normal(0, .1, 16000); sound = np.concatenate((np.zeros(8000), noise, np.zeros(16000)))
    e.feed((sound * 32767).clip(-32768, 32767).astype(np.int16).tobytes()); time.sleep(.6); check("the ears ask it" if want else "it breaks, and he is heard all the same", got == [want] and (not want or given and 16000 < given[0] < 24000), (got, given, e.failed)); got.clear(); e.close()

def gone(*_): raise RuntimeError("CUDA failed with error unknown")        # after a sleep, on a PC that has only the model for the graphics card
had, ears.read, ears.load, over = (ears.read, ears.load), gone, gone, []; e = ears.Ears(lambda *a: over.append("heard"), Fake(), whole=True, nothing=lambda: over.append("nothing")); e.up.wait(5)
for i in range(0, len(sound), 512): e.feed((sound[i:i + 512] * 32767).clip(-32768, 32767).astype(np.int16).tobytes())
end = time.time() + 5
while time.time() < end and (e.model or e.talking): time.sleep(.01)
check("the model is gone in the middle of a sentence: he does not count as talking for ever", (e.model, e.talking, over) == (None, False, ["nothing"]), (e.model, e.talking, over)); ears.read, ears.load = had

def hung_up():
    """He hangs up, or the line drops, in the middle of a sentence: no quiet comes after it, the microphone is just gone."""
    was, ears.read, heard = ears.read, lambda model, sound, likely=None: str(round(len(sound) / 16000, 1)), []        # what it hears is how long it was
    c = call(); s = c.s; s.ears = e = ears.Ears(lambda text, *t: heard.append((s.state, float(text))), Fake(), whole=True, nothing=lambda: None); e.up.wait(5); talk, calm = ((x * 32767).astype(np.int16) for x in (noise[:12800], np.zeros(8000)))
    s.stop, s.push, s.log, s.file, s.dictation, s.voice, s.speakers, s.wake = lambda **k: None, lambda **k: None, lambda *a, **k: None, None, Fake(on=False), Fake(hang_up=lambda: None), Fake(clean=lambda data: data), None
    s.desktop.eager, s.held = False, 0.0
    def mic(*what):
        for x in np.array_split(np.concatenate(what), 9): s.sound(x.tobytes())
        time.sleep(.4)
    s.state = "live"; mic(calm, talk); before = e.talking; s.finish("he hung up"); time.sleep(.4); after = e.talking
    s.state = "live"; mic(talk, calm); s.state = "over"; e.close(); ears.read = was; new = [n for state, n in heard if state == "live"]
    return before and not after and len(new) == 1 and new[0] < 1.4, (before, after, heard)
timed("he hangs up in the middle of a sentence: it is not the beginning of the next call", hung_up)

c = call(think=.05); c.s.ears.sure = .1; at = says(c, "The total looks wrong."); time.sleep(.9); check("the sound says that more is coming", not c.closed(), c.log); c.s.state = "over"

print(f"{sum(good)} of {len(good)}", "breath: all good" if all(good) else "good"); sys.stdout.flush(); __import__("os")._exit(not all(good))
