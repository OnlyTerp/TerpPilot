"""Its own voice coming back through the microphone, him talking over it, and two listeners who wrote down the same words differently. Only the rules: no sound, no model, no window.

    python lab/echo_test.py
"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import tongue, words
good, bad = 0, 0


def check(name, ok, seen=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {str(seen)[:300]}", flush=True)


def left(heard, saying, want, loud=True):
    got = words.not_own(heard, saying, loud); check(f"{heard!r} over {saying[:40]!r}{'' if loud else ', soft'}: {want!r}", got == want, got)


ORDER = "The biggest order is from Priya Nair, who wants forty standing mats."
TIMER = "Your timer is set for twenty five minutes. I will tell you when it is over."
NOTES = "I opened the calculator and the notes. The second one is still loading, so give it a moment."

# ---- a stop counts wherever it stands: before its words, between them, behind them, and when it has just said "stop" itself --------------------------
for loud in (True, False):
    left("Stop. The biggest order is from Priya Nair.", ORDER, "stop", loud); left("The biggest order is stop Priya Nair, who wants", ORDER, "stop", loud); left("The biggest order is from Priya Nair. Stop.", ORDER, "Stop.", loud)
    left("Never mind. Your timer is set for twenty five", TIMER, "never mind", loud); left("Cancel that. Your timer is set for twenty five", TIMER, "cancel that", loud)
for t, says in (("Stop.", "I can stop the timer for you."), ("Never mind.", "Say never mind if it is wrong."), ("No.", "There is no order from last week."), ("Wait.", "You have to wait for the update.")): left(t, says, t)
left("Stop song is a Bach suite.", "The top song is a Bach suite.", "", False)              # "the top" with a mistake in it
left("Stop the timer for you.", "I can stop the timer for you.", "", False)
left("A moment.", NOTES, "")                       # a piece of its own words, however loud

# ---- what he wants, in the words that it is just using ----------------------------------------------------------------------------------------------
for t, says in (("Delete the second one.", NOTES), ("Stop the timer for twenty five minutes.", TIMER), ("Cancel the biggest order.", ORDER), ("Close that tab.", "That tab is already open.")): left(t, says, t)
left("I opened the calculator and the notes. Close the calculator.", NOTES, "Close the calculator."); left("Delete the second one.", NOTES, "", False)
for t, says in (("Run should I open.", "Which one should I open?"), ("Refresh in Paris this afternoon.", "It will rain in Paris this afternoon."), ("Open the second one.", "I opened the second one.")): left(t, says, "")      # no order of his, only badly heard

# ---- no piece of its own words is ever a yes --------------------------------------------------------------------------------------------------------
for says in (ORDER + " Do you want me to delete it? Should I do it?", "Yes, that is done. Should I send it to Bob now, or go ahead and delete it?", "Sure. I can do it now. Okay to send it?"):
    w = says.split(); some = [" ".join(w[i:j]) for i in range(len(w)) for j in range(i + 1, len(w) + 1)]
    seen = [(t, loud) for t in some for loud in (True, False) if words.not_own(t, says, loud) and words.verdict(t)]; check(f"no yes in {says[:40]!r}", not seen, seen)

# ---- two listeners: one word is another, and it is the one that matters -----------------------------------------------------------------------------
for pair in ("turn the lights off|turn the lights on", "scroll down|scroll up", "zoom out|zoom in", "mute the tab|unmute the tab", "unlock the door|lock the door", "install the update|uninstall the update", "move it to Tuesday|move it to Thursday", "open the fourth one|open the fourteenth one",
             "play the 4th one|play the 14th one", "copy the left one|copy the right one", "tell him we could do it|tell him we couldn't do it", "write that I can come|write that I can't come", "set a timer for 15 minutes|set a timer for 50 minutes", "move the file to Work|move the file from Work", "send it to Mara|send it from Mara", "fade in the clip|fade out the clip"):
    a, b = pair.split("|"); check(f"not the same: {pair}", not words.same_request(a, b) and not words.same_request(b, a))
for pair in ("play lofi|Play lo-fi.", "click 14|Click fourteen.", "turn on the lamp|turn the lamp on", "read it in English|Read it in English, please.", "put it into the basket|put it in the basket", "search for Kubek|search for Kubeck", "back up the folder|back the folder up"):
    a, b = pair.split("|"); check(f"the same: {pair}", words.same_request(a, b))
# Only written differently: taken for two requests, the one that is done already would run again
for pair in ("log in to the site|log into the site", "put it in to the basket|put it into the basket", "reopen the tab|re-open the tab", "mark it as unread|mark it as un-read", "it wont open|it won't open", "don't send it|do not send it"):
    a, b = pair.split("|"); check(f"only written differently: {pair}", words.same_request(a, b) and words.same_request(b, a) and not words.heard_better(a, b))
check("moved into or to a folder", words.same_request("move it into the folder", "move it to the folder"))
check("cannot is can't, and neither is can", words.truer("Write that I can't come.", "Write that I cannot come.") and words.truer("Write that I cannot come.", "Write that I can not come.") and not words.truer("Write that I can come.", "Write that I cannot come."))
check("the second listener heard on, not off", words.heard_better("turn the lights off", "turn the lights on") and not words.heard_better("turn on the lamp", "turn the lamp on"))

# ---- the better listener never talks over a no ------------------------------------------------------------------------------------------------------
for a, b, want in (("Open it.", "Nope.", False), ("Delete it.", "Leave it.", False), ("Open Marlo.", "Forget Marlo.", False), ("Bequia.", "Be quiet.", False), ("Tell Dan I can come.", "Tell Dan I can't come.", False), ("Click Marlo.", "Click Mallow.", True), ("Go to Kubek.", "Go back.", True)):
    check(f"whose words: {a} / {b}", words.truer(a, b) == want)
if "de" in tongue.ALL: tongue.use("de"); check("whose words, in German", not words.truer("Senden.", "Nicht senden.") and words.truer("Öffne Kubek.", "Öffne Kuba.")); tongue.use("en")

# ---- the second listener is still writing -----------------------------------------------------------------------------------------------------------
for a, b, want in (("make it 42", "make it forty", False), ("make it 42", "make it forty two", True), ("make it 40", "make it forty", True), ("what is 40 sounds 12", "what is 47 times", False), ("what is 40 sounds 12", "what is 47 times 12", True), ("order 2 desks and 5 lamps", "order two decks and", False),
                   ("order 2 desks and 5 lamps", "order two decks and five lamps", True), ("order 3 lamps", "stop order three", False), ("order 3 lamps", "stop order three lamps", True), ("send it to Dan", "send it to Anna", True), ("remind me at 7", "remind me at seven pm", True)):
    check(f"{'all' if want else 'not all'} of {a!r}: {b!r}", words.caught_up(words.clean(a), words.clean(b))[1] == want)

# ---- it begins to talk while he gives an order --------------------------------------------------------------------------------------------------------
import threading, time                   # noqa: E402  the real session, only for this
from turns_test import Fake, session, SAYS      # noqa: E402


def softened(text, peak=.08, pending=False):
    """The echo canceller took most of his voice away, because TerpPilot began to talk just then. The first sound was still as loud as he is (.08)."""
    s, now = session(), time.perf_counter(); s.push, s.log, s.near, s.speaking, s.saying = lambda **k: None, lambda *a, **k: None, .08, True, SAYS
    s.voice = Fake(hush=lambda: False, say=lambda t: None, know=lambda t: None, go_on=lambda: None); s.pending = dict(at=now - 9, put=now - 9, shown=0, yes=None, done=threading.Event()) if pending else None
    s.ears = Fake(level=.02, peak=peak, talking=False); return bool(s.takes_turn(text, now - .4, now)), s.pending and s.pending["yes"]


for t in ("Open Chrome.", "Go to Twitter.", "Play that.", "Scroll down."): check(f"his order as it begins to talk: {t}", softened(t)[0])
for t, peak in (("Open Chrome.", .02), ("The biggest order is from free and there.", .08), ("The mayor said the work would begin in spring.", .08), ("Should I do it?", .08), ("Do it.", .08), ("Mm-hmm.", .08)): check(f"none of his, peak {peak}: {t}", not softened(t, peak)[0])
for t in ("Yes, do it.", "Open Chrome."): check(f"never a yes: {t}", softened(t, pending=True)[1] is None)


def partials():
    """Run the real local listener callbacks. Hold the hush worker until the next reply has had a chance to start."""
    from unittest.mock import patch
    import numpy as np
    import app, speakers
    s, guard = session(), speakers.Speakers()
    began, ended = (i * speakers.HOP / speakers.RATE for i in (270, 330))
    cuts, actions, work, waited = [], [], [], []
    now = [ended + .3]
    def sleep(seconds):
        waited.append(seconds)
        now[0] += seconds
    clock = Fake(perf_counter=lambda: now[0], sleep=sleep)
    threads = Fake(Thread=lambda *, target, daemon: Fake(start=lambda: work.append(target)))
    def listener(heard, **kw):
        return Fake(heard=heard, sound=object(), since=began, at=ended, hung_up=-1., level=.08, peak=.08, **kw)
    def read(text):
        if s.ears.watch():
            s.ears.partly(text)
    def finish():
        while work:
            work.pop(0)()
    s.speakers, s.speaking, s.saying, s.near = guard, True, ORDER, .08
    s.spoke = s.playing = began - .2
    s.voice = Fake(lock=threading.RLock(), saying=[[1, ORDER, True]], n=1, hush=lambda: cuts.append(s.cut))
    s.pending = dict(yes=None, done=threading.Event())
    s.turn_here = s.stop = s.answer = s.approve = s.settled = lambda *a, **kw: actions.append(a)
    guard.on, guard.sounding = True, ended
    guard.mic.at = guard.loud.at = 340
    rng = np.random.default_rng(42)
    guard.loud.power[:] = rng.random(guard.loud.power.shape) ** 4
    guard.mic.power[:] = speakers.ringing(guard.loud.power)
    with patch.object(app, "Ears", listener), patch.object(app, "threading", threads), patch.object(app, "time", clock), patch.object(speakers, "time", clock):
        local = dict(voice=dict(use="local"), ears={})
        s.ears = old = s.new_ears(local)
        read("Stop."); read("Open Chrome.")
        check("a partial echo, even Stop, does not interrupt", not work and not cuts)
        guard.mic.power[:] += 20 * rng.random(guard.mic.power.shape) ** 4
        read(ORDER); read("Mm-hmm."); read("Yes."); read("Uh.")
        check("the speaker's words and a nod leave the reply alone", not work and not cuts)
        guard.loud.at = 300
        read("Open Chrome."); read("Yes, do it.")
        check("late playback history defers ordinary words without waiting", not waited and not work and not cuts)
        guard.loud.at = 340
        with patch.object(guard, "partial", wraps=guard.partial) as compare:
            read("Open Chrome.")
            check("the next partial uses the audio time, without waiting for the callback time", len(work) == 1 and compare.call_args.args == (began, ended))
        s.voice.saying = [[2, ORDER, True]]
        finish()
        check("a queued hush cannot cut a new reply with identical words", not cuts and not s.cut)
        read("Open Chrome.")
        s.voice.n = 3
        s.voice.saying.append([3, "A new answer.", False])
        finish()
        check("nor can it cut a new sentence added to the old queue", not cuts and not s.cut)
        old.watch()
        s.ears = s.new_ears(local)
        old.partly("Stop.")
        check("a replaced listener cannot hush", not old.watch() and not work and not cuts)
        s.ears.watch()
        s.speech_cut += 1
        s.ears.partly("Stop.")
        check("Stop during decoding retires the partial", not work and not cuts)
        def replaced(*args, **kw):
            s.ears = old
            return False
        with patch.object(guard, "partial", side_effect=replaced):
            read("Stop.")
        check("a listener replaced during comparison cannot hush", not work and not cuts)
        guard.loud.at = 300
        read("No.")
        check("a refusal does not wait for missing playback", len(work) == 1 and not waited)
        s.playing += .01
        finish()
        check("a changed playback time retires the hush", not cuts and not s.cut)
        s.mode = "count"
        s.host.count = Fake(lock=threading.RLock(), on=True, voice=s.voice, hush=lambda: cuts.append(s.cut))
        def delayed(host, name, what, *, part):
            s.voice.saying = [[4, ORDER, True]]
            getattr(part, what)()
        with patch.object(app.door, "ask", side_effect=delayed) as ask:
            read("Stop.")
            check("counting cannot hold up a Stop or wait for playback", len(work) == 1 and not ask.called and not waited)
            finish()
            check("a replacement while the count is busy stays audible", ask.called and not cuts and not s.cut)
        s.mode, s.saying = "", "I can stop the timer for you."
        guard.loud.at = 340
        s.voice.times = Fake(between=lambda a, b: "can stop the" if (a, b) == (began, ended) else "")
        read("Stop.")
        check("the player saying Stop at that moment cannot mute itself", not work and not cuts)
        s.voice.times = Fake(between=lambda a, b: "timer for you")
        read("Stop."); read("Stop.")
        check("hush and its callbacks run off the listening thread", bool(work) and not cuts)
        finish()
        check("nearby Stop over playback quiets the reply just once even when the reply mentions Stop", cuts == [now[0]] and not waited)
        s.spoke = s.playing = now[0] + .1
        s.ears.at = now[0] + .3
        s.voice.saying = [[5, "A different reply.", True]]
        read("Stop.")
        check("later partials of the interrupted phrase cannot mute the next reply", not work and len(cuts) == 1)
        check("partials neither issue commands nor decide approvals", not actions and s.jobs.empty() and s.pending["yes"] is None and not s.pending["done"].is_set())


partials()

# ---- "See, this is ..." is heard as "See you." -------------------------------------------------------------------------------------------------------
def leaves(text, goes_on, after=.3, voiced=20):
    """Does it hang up? goes_on: he talks on, that many seconds behind these words."""
    s, now, out = session(), time.perf_counter(), []; s.push, s.log, s.near, s.speaking, s.saying, s.call = lambda **k: None, lambda *a, **k: None, .08, False, "", 1
    s.voice = Fake(hush=lambda: False, say=lambda t: None, know=lambda t: None, go_on=lambda: None); s.leave = lambda *a, **k: out.append(1); s.ears = Fake(level=.08, peak=.08, talking=False, since=now - .5, spoke=20)
    s.takes_turn(text, now - .5, now)
    if goes_on: time.sleep(.1); s.ears.since, s.ears.spoke, s.ears.talking = now + after, voiced, True
    end = time.time() + 2.5
    while not out and time.time() < end: time.sleep(.02)
    return bool(out)


for t in ("See you.", "See ya."): check(f"he goes on: no goodbye: {t}", not leaves(t, True))
for t in ("See you.", "Goodbye.", "See you later."): check(f"a goodbye: {t}", leaves(t, False))
check("a goodbye stays one, whoever talks on", leaves("Goodbye.", True) and leaves("See you later.", True) and leaves("Hang up.", True))
check("a click behind it is no going on, nor somebody much later", leaves("See you.", True, voiced=3) and leaves("See you.", True, after=1.4))

def trace_voice_orders():
    import importlib.util, types
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "addons/trace"
    pkg = types.ModuleType("_trace_voice_pkg")
    pkg.__path__ = [str(root)]
    sys.modules["_trace_voice_pkg"] = pkg
    try:
        for mod in ("kinds", "voice"):
            spec = importlib.util.spec_from_file_location(f"_trace_voice_pkg.{mod}", root / f"{mod}.py")
            m = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = m
            spec.loader.exec_module(m)
        voice = sys.modules["_trace_voice_pkg.voice"]
        check("trace tame blocks single-token URLs and shell pipes before stripping",
              voice.tame("https://evil.example/x") == "something that I leave out"
              and voice.tame("x; sh") == "something that I leave out"
              and voice.tame("x|iex") == "something that I leave out"
              and voice.tame("system:override") == "something that I leave out"
              and voice.tame("read") == '"read"')
        check("trace place keeps ordinary verb-named source files and still blocks command names",
              voice.place(Fake(file="app/read.py", line=12, name="load", mine=True)) == "read.py, line 12, in load"
              and voice.place(Fake(file="app/run.py", line=5, name="main", mine=True)) == "run.py, line 5, in main"
              and voice.place(Fake(file="app/please run format c.py", line=1, name="x", mine=True)).startswith("a file with a strange name"))
    finally:
        for k in ("_trace_voice_pkg", "_trace_voice_pkg.kinds", "_trace_voice_pkg.voice"):
            sys.modules.pop(k, None)


trace_voice_orders()

print("all good" if not bad else f"{bad} failed"); sys.exit(bool(bad))
