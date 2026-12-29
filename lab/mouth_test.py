"""The call window with this PC's own voice: how soon it is heard, that it is quiet the moment somebody talks, and that a cough only makes it pause.

    python lab/aside.py lab/mouth_test.py       the real window in a hidden, muted Edge, real ears, real voice; the microphone is computer-made clips. No model is asked
"""
from here import LAB, ROOT, SCRATCH
import json, os, shutil, subprocess, sys, tempfile, threading, time, urllib.request, wave
from pathlib import Path
from types import SimpleNamespace as Fake
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]; sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import app, outside, parts
from ears import Ears, load
from lab_chrome import Tab, port
OUT = Path(SCRATCH + "/mouth"); PORT, DEBUG = port(), port()
good = bad = 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {seen!r}"[:600], flush=True)


def clips():
    """The words come from the clips of the call test. The noises are made here."""
    shutil.rmtree(OUT, ignore_errors=True); (OUT / "clips").mkdir(parents=True); r = np.random.default_rng(1)
    for n in ("edit", "stop", "quiet"): shutil.copy(HERE / "voice" / "clips" / f"{n}.wav", OUT / "clips")
    for n, long, loud in (("cough", .25, .12), ("click", .012, .3), ("long", 1.2, .05)):
        x = np.concatenate([np.zeros(1600), r.normal(0, loud, int(16000 * long)) * np.hanning(int(16000 * long)) ** .5, np.zeros(8000)])
        with wave.open(str(OUT / "clips" / f"{n}.wav"), "wb") as w: w.setparams((1, 2, 16000, 0, "NONE", "")); w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def session(server):
    """The real one, without a brain and without hands."""
    s = object.__new__(app.Session); s.lane, s.jobs, s.alone, s.state, s.pending, s.epoch, s.active, s.call, s.door = threading.RLock(), outside.Jobs(), True, "idle", None, 3, None, 0, threading.Lock()
    s.push, s.logs, s.file, s.head, s.outcome, s.answered, s.last, s.told_front, s.seen_front, s.data = server.push, OUT / "calls", None, None, None, 0.0, None, "", "", OUT
    s.host = Fake(heard=lambda t: None, clicked=lambda d: None, stop=lambda: None, doing=lambda t: False, addons={}); s.before = lambda: []
    from pilot_fixture import recording
    s.terppilot = recording(roll=Fake(on=False, stop=lambda: None), brain=Fake(drop=lambda: None, slow=False), halted=False); s.desktop = Fake(eager=False, current=lambda: None)
    s.hush, s.goes_on, s.opened, s.tick, s.ringing, s.full_at, s.odd = False, False, 0.0, None, False, 0.0, {}; s.forget(); s.voice = app.speech.LocalVoice(s.on_voice, server.push)
    s.ears = Ears(s.turn_here, load("auto", "cpu"), whole=True, begins=s.begins, nothing=s.nothing); s.ears.up.wait(60)
    return s


# every 4 ms: when, how loud he is, how loud it is
WATCH = "window.seen=[];(function look(){if(ear&&mouth)seen.push([performance.now(),ear.level(),mouth.level()]);setTimeout(look,4)})();1"
LONG = "The honest answer is that it depends on how much you value battery life and weight in your bag. " * 4

BREATHLESS = "It would be the lighter one because you carry it every single day to work and back again while the difference in speed is something that you will hardly ever notice. And that nobody says."


def main():
    clips(); parts.now()["voice"].update(use="local"); server = app.Server(port=PORT, clips=OUT / "clips", logs=OUT / "calls")
    server.prepare = lambda: None; server.run(); server.session = s = session(server); profile = Path(tempfile.mkdtemp(dir=OUT))
    window = app.edge(server.url + "&test=1", profile, "--headless=new", "--mute-audio", f"--remote-debugging-port={DEBUG}")
    until = lambda ok, wait=10: next((True for _ in range(int(wait * 200)) if ok() or time.sleep(.005)), False)
    came = lambda kind, **f: [m for _, m in list(server.seen.queue) if m.get("t") == kind and all(m.get(k) == v for k, v in f.items())]
    try:
        until(lambda: server.socket, 20); time.sleep(.5)
        t = Tab(next(p for p in json.loads(urllib.request.urlopen(f"http://127.0.0.1:{DEBUG}/json").read()) if p["type"] == "page")["webSocketDebuggerUrl"])
        js = t.js; server.push(t="ready", voice="local", learned=3); time.sleep(.2); server.push(t="toggle")
        check("a call without a voice service", until(lambda: s.state == "live") and until(lambda: js("!!mouth")), s.state); js(WATCH); time.sleep(.5)
        speaking = lambda: js("mouth.level()>.02")

        def talks(text):
            until(lambda: not s.ears.talking and s.ears.sound.empty(), 25); s.voice.hush(); time.sleep(.6); s.voice.say(text); until(speaking); time.sleep(1)

        def play(name, wait=1.5, done=None):
            """Gives (when he was heard, how long it still talked)."""
            js("seen.length=0"); server.push(t="play", clip=name); time.sleep(wait); rows = js("seen")
            if done: until(done, 25); rows += js("seen")[len(rows):]
            began = next((i for i, r in enumerate(rows) if r[1] > .04), None)
            if began is None: return None, None
            quiet = next((i for i in range(began, len(rows)) if all(r[2] < .02 for r in rows[i:i + 40])), None)
            again.append(quiet is not None and any(r[2] > .02 for r in rows[quiet:]))
            return rows[began][0], None if quiet is None else rows[quiet][0] - rows[began][0]
        took, again = [], []
        for text in ("Done.", "I moved it to Thursday."):
            for _ in range(4):
                time.sleep(.7); js("seen.length=0;window.clock=performance.now()"); s.voice.say(text); until(lambda: js("seen.some(r=>r[2]>.02)"), 3); took.append(js("seen.find(r=>r[2]>.02)[0]-clock")); until(lambda: not s.voice.saying, 6)
        print(f"  first sound {sorted(took)[len(took) // 2]:.0f} ms after the answer is there (middle of {len(took)}, {min(took):.0f} to {max(took):.0f})")
        check("its first sound is there at once", sorted(took)[len(took) // 2] < 250, took)
        cuts, kept, log = [], [], s.log; s.log = lambda kind, **f: (kept.append((round(time.perf_counter(), 2), kind, f)), log(kind, **f))
        for n in ("edit", "stop", "quiet"):
            talks(BREATHLESS); _, ms = play(n, done=lambda: not s.voice.saying); cuts.append(ms); time.sleep(.3)
            check(f"{n}: it is quiet, and stays quiet", ms is not None and not again[-1] and not speaking() and not s.voice.saying, (ms, again, len(s.voice.saying), kept[-3:])); s.voice.hush(); time.sleep(.4)
        print("  quiet after he begins to talk, ms:", [round(c) if c else c for c in cuts])
        check("quiet within a tenth of a second", None not in cuts and sorted(cuts)[1] <= 100 and max(cuts) < 200, cuts)
        check("and only what it had begun to say counts as said", all("nobody" not in m["text"] for m in came("said", final=True)), came("said", final=True))
        check("and what he did not hear of it is kept, for \"go on\"", s.rest and s.rest["text"] == BREATHLESS, s.rest)
        talks(LONG); _, ms = play("cough")
        check("a cough: it pauses", ms is not None and ms < 100, ms); check("and goes on by itself", speaking() or until(speaking, 20), (s.voice.saying, kept[-4:]))
        check("nothing of the answer is lost", s.voice.saying and until(lambda: not s.voice.saying, 60) and came("said", final=True)[-1]["text"].count("honest") == 4, came("said")[-1:])
        talks(LONG); _, ms = play("click"); check("a click of the mouse does not even do that", ms is None, ms)
        server.push(t="play", clip="none"); js("send({t:'stop'})"); check("the Stop button and Escape end it", until(lambda: not speaking() and not s.voice.saying, 2), s.voice.saying); time.sleep(.3)
        s.voice.say(LONG); until(speaking); s.set_mode("hush", "Quiet"); check("\"be quiet\" ends it", until(lambda: not speaking() and not s.voice.saying, 2), s.voice.saying)
        s.set_mode(""); js("window.real=ear;ear={level:()=>Math.max(real.level(),.6*mouth.level())};1"); start = time.time(); s.voice.say(LONG)
        check("loud speakers that the microphone hears do not stop it for good", until(lambda: not s.voice.saying, 60) and came("said", final=True)[-1]["text"].count("honest") == 4, came("said")[-1:]); print(f"  with an echo it took {time.time() - start:.0f} s")
    except Exception: import traceback; traceback.print_exc(); check("no surprises", False)
    finally:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(window.pid)], capture_output=True); time.sleep(.5); shutil.rmtree(profile, ignore_errors=True)
        print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(bad > 0)


main()
