"""A long job says now and then how far it is: what it says, and when it must keep quiet. No model, no window, no sound; the waits are cut short.
    python lab/longjob_test.py"""
import json, os, shutil, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
from here import LAB, ROOT, SCRATCH
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
import app, narrate, privacy, sent, silent, tongue
HOME = Path(SCRATCH + "/longjob"); HOME.mkdir(parents=True, exist_ok=True)
REAL = narrate.AFTER; narrate.AFTER, narrate.STEADY, narrate.LOOKS = (.3, .6, .9), .1, .01
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:500], flush=True)


class Meeting:
    now = None
    def others(self): return self.now


def session(alone=True, every=False):
    """The real session's steps and the real add-on. Only the voice, the windows and the job are made up."""
    s = app.Session.__new__(app.Session); now = time.perf_counter(); (HOME / "settings.json").write_text(json.dumps(dict(steps=every)), "utf-8")
    s.said, s.at, s.logs = [], [], []; s.alone, s.state, s.mode, s.active, s.pending, s.hush, s.secrets, s.trying = alone, "live", "", "do the long thing", None, False, [], None
    s.speaking = s.pondering = s.away = s.ringing = False; s.piece, s.ear, s.heard_from, s.stilled, s.wrote, s.asked = ("", 0.0), None, 0.0, 0.0, now, (now, now)
    s.asking, s.dictation, s.did, s.job = threading.Lock(), Fake(on=False), "", (1, "do the long thing", [], None); s.ears = Fake(talking=False, model="x" if alone else None)
    s.voice = Fake(kind="local" if alone else "chatgpt", say=lambda text: (s.said.append(text), s.at.append(time.perf_counter()))); s.push = lambda **m: None; s.log = lambda kind, **k: s.logs.append((kind, k))
    s.meeting, s.memory = Meeting(), Fake(told=lambda step: "Looked it up")
    s.terppilot = Fake(guest=None, halted=False, unseen=False, clock=[{}], window=None)
    s.host = Fake(s=s, data=HOME, shown=0.0, busy=lambda: False, log=s.log, push=s.push, addons={"meetings": s.meeting}); s.n = s.host.addons["narrate"] = narrate.Narrate(s.host); return s


def step(s, do="click", name="Add", ok=True, **k): s.on_step("step", step=dict(do=do, **{x: k.pop(x) for x in ("value", "text", "app") if x in k}), name=name, ok=ok, ms=1, **k)
def over(s): s.active = None; s.n.noted("goal", dict(status="done", say="ok", steps=[]))
def wait(n): time.sleep(n)
def heard(s, n=.8): wait(n); return list(s.said)


def said():
    s = session(); check("the real waits: about 15 seconds first, each one longer, three at most", REAL[0] == 15 and list(REAL) == sorted(set(REAL)) and len(REAL) <= 3, REAL)
    begun = time.perf_counter(); step(s); wait(.2); check("not at once", not s.said, s.said); got = heard(s, .5); check("after a while of quiet: the last finished step", got == ["[read] Still on it. Last finished: clicked Add."] and s.at[0] - begun >= .29, got)
    got = heard(s, 1.2); check("nothing new is finished: not the same again", len(got) == 1, got)
    step(s, name="Next"); got = heard(s, .4); check("something new: said", got[1:] == ["[read] Still on it. Last finished: clicked Next."], got)
    step(s, name="Three"); wait(.4); check("  the wait after that one is longer", len(s.said) == 2, s.said); wait(.8)
    for n in range(6): step(s, name=f"Step{n}"); wait(.25)
    wait(1); check("three times in all, however long it goes on", len(s.said) == 3, s.said); over(s)
    check("the talk that the brain gets is without it, and so is \"say that again\"", app.answers(s, "Still on it. Last finished: clicked Next. The lamp is there.") == "The lamp is there." and not s.lastly, s.lastly)
    s = session(); step(s); over(s); got = heard(s); check("a job that is over says nothing", not got, got)
    s = session(); step(s); s.job = (1, "the next one", [], None); got = heard(s); check("nor one that another came after", not got, got); over(s)
    s = session(False); step(s); got = heard(s); check("the live voice gets it to read out word for word", got == ["[read] Still on it. Last finished: clicked Add."], got); over(s)
    s = session(); step(s); s.on_step("doing", step=dict(do="open", app="Discord"), name="Discord"); got = heard(s); check("and what it is on now, if that has begun", got == ["[read] Still on it. Last finished: clicked Add. Now opening Discord."], got); over(s)
    s = session(); step(s); s.on_step("doing", step=dict(do="open", app="Discord"), name="Discord"); s.terppilot.clock.append({}); got = heard(s); check("  it did not open and the brain was asked again: then not", got == ["[read] Still on it. Last finished: clicked Add."], got); over(s)


def true():
    s = session(); step(s, ok=False); got = heard(s); check("a step that failed is not finished", not got, got); step(s, name="Next"); step(s, name="Broken", ok=False); got = heard(s); check("  the one before it still is", got == ["[read] Still on it. Last finished: clicked Next."], got); over(s)
    s = session(); step(s, name="Save", saving=True); got = heard(s); check("\"Save\" is pressed and nobody knows yet whether it is saved", not got, got); over(s)
    s = session(); s.terppilot.unseen = True; step(s, name="Send"); got = heard(s); check("an answer came back that nobody has read yet", not got, got); over(s)
    s = session(); s.on_step("doing", step=dict(do="open", app="Discord"), name="Discord"); got = heard(s); check("nothing is finished yet: quiet", not got, got); over(s)
    s = session(); step(s, "set", "Letter", value="Dear Priya"); got = heard(s); check("what it wrote is not said, only where", got == ["[read] Still on it. Last finished: filled in Letter."], got); over(s)
    s = session(); step(s, "set", "results for blue shoes", value="blue shoes"); got = heard(s); check("a search", got == ["[read] Still on it. Last finished: searched."], got); over(s)


def quiet():
    ways = dict(quiet=lambda s: setattr(s, "mode", "hush"), hold=lambda s: setattr(s, "mode", "hold"), dictating=lambda s: setattr(s.dictation, "on", True), question=lambda s: setattr(s, "pending", dict(put=None)), a_question_on_its_way=lambda s: s.asking.acquire(),
                he_talks=lambda s: setattr(s.ears, "talking", True), he_is_not_done=lambda s: setattr(s, "piece", ("and then", 1.0)), it_talks=lambda s: setattr(s, "speaking", True), it_thinks=lambda s: setattr(s, "pondering", True), no_internet=lambda s: setattr(s, "away", True),
                stopped=lambda s: setattr(s.terppilot, "halted", True), no_call=lambda s: setattr(s, "state", "idle"), live_on_stream=lambda s: setattr(s.meeting, "now", ("live", "OBS")), in_a_call=lambda s: setattr(s.meeting, "now", ("call", "Zoom")), a_guide=lambda s: setattr(s.host, "busy", lambda: True),
                something_to_look_at=lambda s: setattr(s.host, "shown", time.time() + 60), another_program=lambda s: setattr(s.terppilot, "guest", Fake()), forgotten=lambda s: s.n.forget(0))
    for name, do in ways.items():
        s = session(); step(s) if name != "another_program" else None; do(s); step(s) if name == "another_program" else None; got = heard(s, .6); check(f"keeps quiet: {name.replace('_', ' ')}", not got, got); over(s)
    s = session(False); step(s); s.heard_from = time.perf_counter(); got = heard(s, .6); check("keeps quiet: the live voice, and only the window hears that he talks", not got, got); s.ear = time.perf_counter(); got = heard(s, .6); check("  and goes on once he is done", len(got) == 1, got); over(s)
    s = session(); s.ears.talking = True; step(s); wait(.5); s.ears.talking = False; wait(.2); check("his last word counts, not the start of the job", not s.said, s.said); wait(.3); check("  then it is said", len(s.said) == 1, s.said); over(s)
    s = session(); silent.on = True; step(s); got = heard(s, .6); silent.on = False; over(s); check("keeps quiet: Silent", not got, got)
    s = session(every=True); step(s); got = heard(s, .6); check("with every step out loud it says those, and no second line about them", not any("Still on it" in x for x in got), got); over(s)


def private():
    s = session(); keep = sent.BOOK; sent.BOOK = Fake(here=lambda within=10: True)
    try: step(s, name="My secret page"); step(s, name="Another secret"); got = heard(s)
    finally: sent.BOOK = keep
    check("a private window: only how many", got == ["[read] Still on it, 2 steps are done."], got); over(s)
    s = session(); s.hush = True; step(s, name="Clipboard thing"); got = heard(s); check("what stays out of the log is not said either", got == ["[read] Still on it, one step is done."], got); over(s)
    s = session(); s.secrets = [(time.time(), {"clicked", "blue", "flowerpot"})]; step(s, name="blue flowerpot"); got = heard(s); check("nor what stood in his notifications", got == ["[read] Still on it, one step is done."], got); over(s)
    s = session(); was = privacy.names.hides; privacy.names.hides = lambda app="", title="", url="": "Chase" in title; step(s, "open", "Chase", app="Chase"); got = heard(s); privacy.names.hides = was
    check("nor an app he said never to look at", got == ["[read] Still on it, one step is done."], got); over(s)
    for code in ("es", "de", "fr", "pt", "it"):
        tongue.use(code)
        try: s = session(); step(s); step(s); got = heard(s, .5); check(f"in {code}", len(got) == 1 and "2" in got[0] and "Still" not in got[0] and "Add" not in got[0], got); over(s)
        finally: tongue.use("en")


try:
    for f in (said, true, quiet, private):
        try: f()
        except Exception: import traceback; check(f.__name__ + ": no surprises", False, traceback.format_exc())
finally: shutil.rmtree(HOME, True)
print(f"{good} passed, {bad} failed", flush=True); os._exit(bool(bad))
