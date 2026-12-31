"""He stops to think behind the start phrase: "Hey Terp, look up the price ... of a new microphone" is one request, as in a call. No microphone, model or window: the words are given.
python lab/phrase_pause_test.py"""
import os, sys, threading, time
from types import SimpleNamespace as Fake
sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")]
import numpy as np
import soak_test as S
import ears, hisvoice
FRAME, RATE = ears.FRAME, ears.RATE
bad = []
def check(what, got, want=True):
    ok = got == want; bad.append(what) if not ok else None
    print("good" if ok else "BAD ", what, "" if ok else f"\n     got  {got!r}\n     want {want!r}", flush=True)
def until(true, t=6):
    end = time.time() + t
    while not true() and time.time() < end: time.sleep(.01)
    return true()
rng = np.random.default_rng(1)
noise = lambda t, loud=.1: (rng.normal(0, loud, int(t * RATE)) * 32768).clip(-32768, 32767).astype(np.int16).tobytes()
ears.voices = lambda: None                      # loudness decides who talks
heard = [""]; ears.read = lambda model, sound, names=None, **k: heard[0]
speaker = (np.ones(192, np.float32) / np.sqrt(192), 1.5)
hisvoice.place = lambda sound: speaker          # as with the words, each piece is from the same speaker

def session():
    s = S.session("chatgpt"); s.ears.close(); s.names.look = lambda: None; kept = []
    s.onlyhis.voices = hisvoice.Voices(); s.onlyhis.voices.learn(speaker)
    s.ears = Fake(model="m", up=Fake(is_set=lambda: True), feed=lambda d, at=None: None, talking=False, since=0.0, level=1.0, close=lambda: None, keep=lambda *a: kept.append(a), once_more=lambda began: "")
    s.wake.hears = lambda sound: True; s.wake.judge = Fake(phrase="Hey Terp", address="", alone=False, again=False); s.wake.use(True, "Hey Terp"); s.wake.look(); until(lambda: s.wake.sound.empty())
    done, begun = [], []
    def run(goal, window, *a, late=None, **k):          # a brain that needs two seconds for its first step, and asks before it takes it whether he went on
        s.terppilot.halted = False
        while True:
            begun.append(goal); end = time.time() + 2.2
            while time.time() < end and not (s.terppilot.halted or s.terppilot.gone()): time.sleep(.01)
            if s.terppilot.halted or s.terppilot.gone(): return dict(status="stopped", say="", steps=[], calls=1)
            more = late() if late else ""
            if more is None: return dict(status="stopped", say="", steps=[], calls=1)
            if not more: break
            goal = more
        done.append(goal); return dict(status="answer", say="Fine.", steps=[], calls=1)
    s.terppilot.run = run; return s, done, begun, kept
def says(s, first, pause, second):
    def hear(sound):                            # at the pace of a microphone: the pause is what this is about
        t = time.perf_counter()
        for i in range(0, len(sound), 2 * FRAME):
            s.sound(sound[i:i + 2 * FRAME]); t += FRAME / RATE; time.sleep(max(0, t - time.perf_counter()))
    hear(noise(.5, .0001)); heard[0] = first; hear(noise(1.8)); hear(noise(pause, .0001)); heard[0] = second; second and hear(noise(1.0)); hear(noise(1.2, .0001))

for first, second, whole in (("Look up the price.", "Of a new microphone.", "of a new microphone"), ("Type hello everyone.", "And then press enter.", "and then press enter"), ("Type a long letter to Ada.", "But don't send it.", "but don't send it")):
    s, done, begun, kept = session(); says(s, "Hey Terp, " + first, 1.4, second); until(lambda: done); time.sleep(.6)
    check(f"{first} ... {second}: one request, all of it", (len(done), done and whole in done[0].lower(), done and done[0].lower().startswith(first.lower()[:12])), (1, True, True))
    check("   and the sound of both halves is there to be read as one", len(kept), 2); s.end("", s.call)
s, done, begun, kept = session(); says(s, "Hey Terp, look up the price of gold.", 1.4, "Tell me who won the game last night."); until(lambda: len(done) == 2)
check("another order stays another order", [x.lower()[:12] for x in done], ["look up the ", "tell me who "])
s, done, begun, kept = session(); says(s, "Hey Terp, look up the price of gold.", 1.0, "Stop."); time.sleep(1.5)
check("a stop is no part of it, and ends it", done, [])
s, done, begun, kept = session(); threading.Timer(3.6, lambda: s.start("v=0", None)).start(); says(s, "Hey Terp, look up the price of gold.", .2, ""); until(lambda: done)
check("the call comes up while it is thought about: it is done all the same", (s.state, done), ("live", ["Look up the price of gold."])); s.end("", s.call)
s, done, begun, kept = session(); says(s, "Hey Terp, look up the price of gold.", 5.0, "And of silver."); time.sleep(1.5)
check("long after it is done nothing is joined to it", done[:1], ["Look up the price of gold."])
# a step that can be taken back does not wait for the end of his sentence, see TerpPilot.reversible(). What he adds or corrects belongs to it all the same, and nothing is done twice
import undo
def early(second, thinks, pause=1.4):
    """The first step, opening a page, is taken after half a second, and the brain is done so long after that. What it was given, what it knew of the beginning then, and what was taken back."""
    s, _, _, _ = session(); jobs, back = [], []
    def run(goal, window, turns, desktop, talk, *a, late=None, **k):
        s.terppilot.halted, s.terppilot.provisional = False, None
        jobs.append([goal, " ".join(map(str, talk))]); time.sleep(.5); s.terppilot.upcoming = dict(do="open", app="notepad"); more = late(); s.terppilot.upcoming = None
        end = time.time() + thinks
        while not more and time.time() < end and more is not None: time.sleep(.02)
        more = more or late()
        if more: jobs[-1][0] = more
        return dict(status="done", say="", steps=[dict(do="open", app="notepad")], calls=1)
    s.terppilot.run = run; kept, undo.withdraw = undo.withdraw, lambda hands, *at: back.append(at) or "Taken back."
    try:
        says(s, "Hey Terp, open the notes of the meeting.", pause, second); until(lambda: not s.active and s.jobs.empty()); time.sleep(.3)
    finally:
        undo.withdraw = kept
    s.end("", s.call); return jobs, back
jobs, back = early("And add a line about sales.", 3)
check("the first step is done, and he goes on while it works: the same request", ([x[0] for x in jobs], back), (["Open the notes of the meeting. And add a line about sales."], []))
jobs, back = early("And add a line about sales.", 0)
check("it is done before he goes on: the rest is told what is done already", ([x[0] for x in jobs], "carried out already" in jobs[-1][1], back), (["Open the notes of the meeting.", "And add a line about sales."], True, []))
jobs, back = early("No, the ones from Monday.", 0)
check("and a correction takes that back, once", ([x[0] for x in jobs], len(back), "Taken back." in jobs[-1][1]), (["Open the notes of the meeting.", "No, the ones from Monday."], 1, True))
# what it says about a request that has left for an app waits while the end of that may still come: "Hey Hermes, look at the login page and ... find out why it is slow"
import queue
import addressed, app
worth = []
def told_after(talks=lambda t: False, then=lambda s, t: None):
    """Seconds after his last word until it would be told that the request has left. talks: is he talking so long after it; then: what happens meanwhile."""
    now = time.perf_counter(); last = addressed.Sent("Hey Hermes", "look at the login page", now); s = Fake(alone=True, address_sent=last, jobs=queue.Queue(), lastly="")
    s.hears_now = lambda: (then(s, time.perf_counter() - now), (talks(time.perf_counter() - now), 0.0))[1]
    s.jobs.empty = lambda: (then(s, time.perf_counter() - now), not s.jobs.qsize())[1]
    worth.append(app.Session.lets_him_finish(s)); return round(time.perf_counter() - now, 1)
check("he says nothing more: told when the end can no longer come", told_after(), addressed.RIGHT_BEHIND)
check("he is still saying it: not into that", 3.8 <= told_after(lambda t: 2 < t < 3.9) <= 4.1)
check("the end of it is there, as a request of its own", told_after(then=lambda s, t: t > .5 and s.jobs.qsize() < 1 and s.jobs.put(1)) <= .7)
check("a stop in between holds nothing up", told_after(then=lambda s, t: t > .5 and setattr(s, "address_sent", None)) <= .7)
check("all of that is still worth telling", worth, [True] * 4); told_after(then=lambda s, t: t > .5 and setattr(s, "lastly", "Hermes already has it. Should OMP get it as well?"))
check("he was told about it meanwhile: not once more behind the question", worth[-1], False)
check("nothing broke off in a thread", S.died, [])
print("\nall good" if not bad else f"\n{len(bad)} bad"); os._exit(bool(bad))
