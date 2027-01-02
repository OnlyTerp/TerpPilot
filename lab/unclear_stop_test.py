"""While it works, a word that may have been "stop" holds the hands at once and he is asked, whichever ears wrote it down and however sure they were. The real ears, Session and typing, with stand-ins for
the speech model, ElevenLabs and the driver.

    python lab/unclear_stop_test.py        no sound, no model, no window. Seconds
"""
import sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
from unittest.mock import patch
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import ears, pilot
from parts import now
from stop_scope_test import session
from unclear_model import Model

bad = []
def check(name, ok, seen=""): ok or bad.append(name); print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:300], flush=True)


class Cloud:
    """ElevenLabs: gives its words without saying how sure it is, or nothing at all."""
    language = "en"
    def __init__(self, said): self.said = said
    def begin(self, *a): pass
    def more(self, *a): pass
    def drop(self): pass
    def close(self): pass
    def trouble(self): return ""
    def end(self): return self.said


def hears(s, wrote, sure=-1.1, quiet=.02, cloud=None, service=False, loud=7, fits=None):
    """From the microphone to the session. cloud: what ElevenLabs makes of it; service: ChatGPT is the voice of the call."""
    s.alone = not service
    s.log, s.voice.kind = lambda kind, **k: s.logged.append((kind, k)), "chatgpt" if service else "local"
    with patch.object(ears, "voices", lambda: lambda frame: float(np.abs(frame).max() > .01)):
        with patch.object(ears.threading, "Thread", lambda **k: Fake(start=lambda: None)):
            e = s.new_ears(dict(now(), voice=dict(use="chatgpt" if service else "local")))
        e.names, e.model, e.whose = None, Model(wrote, sure, quiet, fits), None
        e.far = Cloud(cloud) if cloud is not None else None
        frame = np.full(ears.FRAME, .08, np.float32) * np.where(np.arange(ears.FRAME) % 2, 1, -1).astype(np.float32)
        frames = [0 * frame] * 14 + [frame] * loud + [0 * frame] * 14
        start = time.perf_counter() - len(frames) * ears.FRAME / ears.RATE
        for n, x in enumerate(frames): e.sound.put((start + n * ears.FRAME / ears.RATE, x))
        e.sound.put(None); s.ears = e; e.listen()
    assert not e.failed, e.failed


def held(s): return s.terppilot.halted or not s.terppilot.clear.is_set()
def busy(work="type the long letter"): s = session(work); s.logged = []; s.state = "live"; return s


for wrote, more in (("Stop", {}), ("Stop.", {}), ("Top", {}), ("Step", {}), ("Stock", {}), ("Stop stop", dict(loud=14)), ("or stop.", dict(loud=12))):
    s = busy(); hears(s, wrote, **more)
    check(f"{wrote!r}, and the model is not sure: it holds, and he is asked", held(s) and s.told == ["Stop it?"], (s.told, s.logged)); s.stop()
for service in (False, True):
    who = "with ChatGPT's voice" if service else "with the voice of this PC"
    s = busy(); hears(s, "Stop", sure=-1.1, cloud="", service=service); check(f"ElevenLabs hears nothing in it, this PC an unsure stop, {who}: it holds", held(s) and s.told == ["Stop it?"], (s.told, s.logged)); s.stop()
    s = busy(); hears(s, "Stop", sure=-.2, cloud="", service=service); check(f"  and a sure one, {who}: it stops or holds", held(s), (s.told, s.logged)); s.stop()
    s = busy(); hears(s, "?", cloud="Top.", service=service); check(f"ElevenLabs writes \"Top.\", {who}: it holds", held(s) and s.told == ["Stop it?"], (s.told, s.logged)); s.stop()
s = busy(); hears(s, "Stop"); s.turn_here("No, go on.", time.perf_counter(), time.perf_counter() + .1); check("\"No, go on\": it goes on", not held(s), s.told); s.stop()
s = busy(); hears(s, "Stop"); s.turn_here("Yes.", time.perf_counter(), time.perf_counter() + .1); check("\"Yes\": it stops", s.terppilot.halted, s.told)
# "No." to "Stop it?" means: do not stop. He may still be about to say more, and a no from before he heard the question is about the job
def says(s, text, wait=0.0, **k): time.sleep(wait); at = time.perf_counter(); s.turn_here(text, at, at + .1)
def goes_on(s, most=4.0):
    end = time.perf_counter() + most
    while held(s) and time.perf_counter() < end: time.sleep(.02)
    return not held(s)
for first, no in (("No, wait.", "No."), ("Stop", "Nope."), ("No, wait.", "No, no.")):
    s = busy(); hears(s, first) if first == "Stop" else says(s, first); says(s, no, .8); still = held(s) and not s.terppilot.halted; check(f"{first!r}, then {no!r} to the question: it goes on after a moment", still and goes_on(s), (still, s.terppilot.halted, s.told)); s.stop()
s = busy(); says(s, "No, wait."); says(s, "No.", .8); says(s, "Go on.", .3); check("\"No.\" ... \"Go on.\": at once", not held(s), s.told); s.stop()
s = busy(); says(s, "No, wait."); says(s, "No.", .8); says(s, "Stop.", .4); check("\"No.\" ... \"Stop.\": it stops", s.terppilot.halted, s.told)
s = busy(); says(s, "No, wait."); says(s, "No.", .8); s.ears.talking = True; time.sleep(2); on = held(s); s.ears.talking = False; check("\"No.\", and he is still talking: it waits for that", on and goes_on(s), on); s.stop()
s = busy(); says(s, "No, wait."); says(s, "No!", .1); check("a second no before he can have heard the question: it stops", s.terppilot.halted, s.told)
s = busy(); says(s, "No, wait."); time.sleep(.8); s.pause_doubt("No", time.perf_counter(), preview=True); time.sleep(2); check("\"No\" as a tentative piece neither stops nor lets go", held(s) and not s.terppilot.halted, s.told); s.stop()
s = busy(); at = time.perf_counter(); s.alone, s.usual, s.voice.times = True, [], Fake(between=lambda *a: ""); s.under = Fake(covers=lambda *a: True, too_new=lambda t: False, nobody=lambda t: False, echo=Fake(there=True)); s.over_its_voice("Stop.", at, at + .1); s.under.covers = lambda *a: False; says(s, "No.", .8); check("a stop over its own voice, then a no in the silence: that no is heard", held(s) and not s.terppilot.halted and goes_on(s), s.told); s.stop()
s = busy(); at = time.perf_counter(); s.alone, s.usual, s.voice.times = True, [], Fake(between=lambda *a: ""); s.under = Fake(covers=lambda *a: True, too_new=lambda t: False, nobody=lambda t: False, echo=Fake(there=True)); s.over_its_voice("Stop.", at, at + .1)
check("a stop over its own voice: it holds and asks", held(s) and not s.terppilot.halted, s.told); s.over_its_voice("Stop.", at, at + .1); check("  the same one written down twice is still one", not s.terppilot.halted); s.over_its_voice("Stop!", at + 1, at + 1.2); check("  said again, over the question itself: it stops", s.terppilot.halted, s.told)
s = busy(); says(s, "No, wait."); says(s, "Yes.", .8); check("\"Yes.\": it stops", s.terppilot.halted, s.told)
s = busy(); says(s, "No, wait."); time.sleep(6.6); check("no answer: it stops", s.terppilot.halted, s.told)

# The scores are of real clips, small.en and base.en: "Stop" that was written down as something else, and other short words
for wrote, sure, fits in (("So", -.3, {"So": -.1, "Stop.": -4.4}), ("Scott.", -.2, {"Scott.": -2.7, "Stop.": -3.9}), ("God.", -1.2, {"God.": -1.4, "Stop.": -2.6}), ("Hansel that.", -.4, {"Hansel that.": -2.0, "Cancel that.": -3.2}), ("No way.", -.4, {"No way.": -1.1, "No, wait.": -3.6})):
    for service, cloud in ((False, None), (True, None), (True, wrote)):
        s = busy(); hears(s, wrote, sure=sure, fits=fits, service=service, cloud=cloud); check(f"{wrote!r}, but the sound fits a stop{', with ChatGPT as the voice' * service}{' and ElevenLabs as the ears' * bool(cloud)}: it holds", held(s) and s.told == ["Stop it?"], (s.told, s.logged)); s.stop()
for wrote, fits in (("Go ahead.", {"Go ahead.": -.6, "Stop.": -8.0}), ("Skip.", {"Skip.": -.2, "Stop.": -5.4}), ("Pause the music.", {"Pause the music.": -.5, "Stop.": -7.6, "Cancel that.": -12.6})):
    s = busy(); hears(s, wrote, sure=-.2, fits=fits); check(f"{wrote!r} is no stop", not held(s) and not s.told, (s.told, s.logged)); s.stop()
s = busy(); hears(s, "Now the login page has", sure=-.2, fits={"Stop.": -3.0}, loud=40); check("a whole sentence is not weighed", not held(s) and not s.told, s.told); s.stop()
# what stood in the log of 90 real runs, and was no stop
for wrote in ("Thank you.", "Yeah", "Right.", "Oh.", "me", "new", "So", "note", "BAH", "Say, too!", "That.", "Because it", "Pause the music", "What the fuck?", "...", "\u53e4", "fine", "P"):
    s = busy(); hears(s, wrote); check(f"{wrote!r} is none: it goes on", not held(s) and not s.told, (s.told, s.logged)); s.stop()
s = busy(); hears(s, "Stop", quiet=.8); check("nobody spoke, says the model: it goes on", not held(s) and not s.told, s.told); s.stop()
s = busy(""); hears(s, "Stop"); check("nothing is being done: nobody is asked", not s.told, s.told)
s = busy(); s.near = 1.0; hears(s, "Stop"); check("somebody at the other end of the room: it goes on", not held(s) and not s.told, s.told); s.stop()

# ---- a long text on its way to the driver: a hold is no use if all of it is one call
TEXT = "".join(f"Line {n} of a long letter \U0001f600.\r\n" for n in range(60))
class Driver:
    def __init__(self): self.got, self.parts = "", 0
    def call(self, tool, text="", **k): time.sleep(len(text) * .0008); self.got += text; self.parts += 1; return dict(ok=True, text="", ms=1, data={}, image=None)
d = Driver(); p = pilot.TerpPilot(d, None, lambda *a, **k: True); p.gone = lambda: False
w = Fake(at=dict(pid=1, window_id=0), rows={}, term=None)
with patch.object(pilot.deaf, "deliver", lambda me, window, tool, args: d.call(tool, **args)), patch.object(pilot.deaf, "way", lambda *a: ""), patch.object(pilot.chords, "focus", lambda hwnd: 7):
    out = []; t = threading.Thread(target=lambda: out.append(p.type_out(w, TEXT) if hasattr(p, "type_out") else p.send(w, "type_text", **w.at, text=TEXT)), daemon=True); t.start()
    time.sleep(.2); p.hold("ears", "uncertain stop", timeout=5); time.sleep(.3); n = len(d.got); time.sleep(.3)
    check("a long text is held in the middle", 0 < n < len(TEXT) and len(d.got) == n, (n, len(d.got), len(TEXT)))
    p.release("ears"); t.join(5); check("  and goes on where it was, every letter once", d.got == TEXT and out and out[0]["ok"], (len(d.got), out))
    d.got, d.parts = "", 0; p.type_out(w, "Hello there.") if hasattr(p, "type_out") else p.send(w, "type_text", **w.at, text="Hello there."); check("a short one is one call as before", (d.got, d.parts), ("Hello there.", 1))

# ---- Lesson.due spreads unmatched shapes over the beat instead of drawing all at word 0
import draw as _draw
_beat = dict(opening=False, say="Heat turns liquid into rising vapor that cools into clouds overhead now.", shapes=[
    dict(k="thing", text="Sun"),
    dict(k="arrow", **{"from": "sun", "to": "sky"}),
    dict(k="thing", text="Sky"),
    dict(k="thing", text="Vapor"),
])
_count = len(_draw.plain_words(_beat["say"]))
check("unmatched arrow in Lesson.due waits its spread slot", abs(_draw.Lesson.due(_beat, 1, _count) - min(1.7 * 1, .55 * _count * 1 / 4)) < 1e-6, _draw.Lesson.due(_beat, 1, _count))
check("unmatched short label in Lesson.due waits its spread slot", abs(_draw.Lesson.due(_beat, 2, _count) - min(1.7 * 2, .55 * _count * 2 / 4)) < 1e-6, _draw.Lesson.due(_beat, 2, _count))
check("matched label in Lesson.due still draws when named", _draw.Lesson.due(_beat, 3, _count) == 3.5, _draw.Lesson.due(_beat, 3, _count))
print("unclear_stop: all good" if not bad else "FAILED: " + ", ".join(bad), flush=True); sys.stdout.flush()
import os; os._exit(bool(bad))
