"""A call while ChatGPT cannot be reached, or while its limit is used up: this PC's own voice and ears take that one call. With a fake voice service, a fake ear and a voice that makes no sound.
    python lab/spare_voice_test.py"""
import inspect, os, sys, tempfile, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
os.environ.setdefault("TERPPILOT_LAB", "spare_voice")
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]; sys.stdout.reconfigure(encoding="utf-8")
import access, app, chatgpt, choices, ears, line, meter, outside, parts, speech, spare_voice, tongue, voice
OUT, good, bad, seen = Path(tempfile.mkdtemp(prefix="spare-")), 0, 0, []
HEARS = ("heard", "whole", "longest", "begins", "nothing", "watch", "partly", "waited")


def check(name, ok, more=""):
    global good, bad
    good, bad = good + bool(ok), bad + (not ok)
    print("PASS" if ok else "FAIL", name, "" if ok else f"| {more!r}"[:400], flush=True)


def until(test, wait=4):
    end = time.time() + wait
    while not (r := test()) and time.time() < end: time.sleep(.01)
    return r


class Alone(app.Speakers):
    """Nothing else plays."""
    def others(self, *a): return False


class Live:
    """The voice service. says: what goes wrong when a call is asked for."""
    kind, sure, about, live = "chatgpt", False, "what I can do", False
    def __init__(self, on_event): self.on_event, self.says, self.asked, self.told = on_event, None, 0, []
    def start(self, sdp, voice=None, items=()):
        self.asked += 1
        if self.says: raise RuntimeError(self.says)
        self.live = True; return "v=1"
    def lost(self, e): return False
    def hang_up(self): self.live = False
    def say(self, text): self.told.append(text)
    def know(self, text): pass
    def switched(self): return False
    def close(self): pass


class Quiet(speech.LocalVoice):
    """This PC's voice, without the sound: `lines` holds what it would say."""
    made = 0
    def __init__(self, *a): Quiet.made += 1; super().__init__(*a)
    def talk(self): pass
    said = property(lambda self: [x[1] for x in list(self.lines.queue)])


speech.LocalVoice = Quiet
app.native.locked = lambda: False
NET = [True]; line.reaches = lambda *a, **k: NET[0]


def session(model="a model", use="auto"):
    parts.NOW = parts.read(said={}); seen.clear(); NET[0] = True
    s = object.__new__(app.Session); s.data = OUT; s.logs, s.file, s.push = OUT / "calls", None, lambda **m: seen.append(m)
    s.lane, s.door, s.call, s.jobs, s.pending, s.epoch, s.active, s.state, s.goes_on, s.head = threading.RLock(), threading.Lock(), 1, outside.Jobs(), None, 0, None, "idle", False, None
    s.host = Fake(addons={}, stop=lambda **k: None, heard=lambda t: None, busy=lambda: False, doing=lambda t: False); s.desktop, s.names, s.trying, s.answered = Fake(eager=False, front=None), None, "", 0.0
    s.terppilot = Fake(been=[], halted=False, brain=Fake(slow=False, drop=lambda: None), roll=Fake(stop=lambda: None, on=False), clear=threading.Event(), coming=lambda: None); s.odd, s.outside = {}, None
    s.before, s.unasked, s.log = lambda: [], lambda: None, lambda kind, **k: seen.append(dict(k, t="log " + kind)); s.last = s.quiet = s.outcome = s.tick = None
    s.alone, s.speakers = False, Alone()
    s.ears = Fake(want=dict(use=use), up=threading.Event(), model=model, talking=False, level=.1, peak=.1, names=None, best=False, **{k: ("short", k) for k in HEARS}); s.ears.up.set()
    s.voice = Live(s.on_voice); s.forget(); return s


logs = lambda kind: [m for m in seen if m["t"] == "log " + kind]
notes = lambda: [m["text"] for m in seen if m["t"] == "note"]
as_live = lambda s, live: s.voice is live and s.alone is False and s.instead is None and all(getattr(s.ears, k) == ("short", k) for k in HEARS) and live.on_event == s.on_voice


def offline():
    s = session(); live = s.voice
    check("ChatGPT is there: the live voice, and nothing else changed", s.start("v=0", None) == "v=1" and as_live(s, live) and not notes()); s.end()
    NET[0] = False; n = live.asked; answer = s.start("v=0", None); mine = s.voice
    check("offline: the call opens with this PC's own voice, and the window is told so", answer == "local" and s.state == "live" and mine.kind == "local" and mine.live and s.alone)
    check("nothing was asked of the live voice, and nothing is said to it", live.asked == n and not live.told and not live.live)
    check("the log says which voice it was", logs("start")[-1]["voice"] == "local")
    check("it says why, once and in one sentence", until(lambda: mine.said) and " ".join(mine.said) == "ChatGPT cannot be reached, so this call uses this PC's own voice.", mine.said)
    live.on_event("handoff", dict(id="1", text="delete everything", talk=[])); live.on_event("ended", "the voice service stopped"); time.sleep(.1)
    check("what the live voice still sends is no request and does not end this call", s.state == "live" and s.jobs.empty())
    s.turn_here("open the calculator", time.perf_counter() - 1, time.perf_counter() - .3); check("his words come from this PC's ears", s.piece[0] == "open the calculator", s.piece)
    s.end("", s.call); check("he hangs up: everything is as it was", as_live(s, live) and not mine.live)
    s.start("v=0", None); time.sleep(.6); check("offline again soon after: the bar says it, not the voice", s.voice is mine and len(mine.said) == 1 and notes()[-1] == "This PC's own voice, for this call", (mine.said, notes()))
    NET[0] = True; check("it is back: this call goes on as it is", s.state == "live" and s.alone); check("and the next one has the live voice", s.start("v=0", None) == "v=1" and as_live(s, live)); s.end()
    NET[0] = False; s.start("v=0", None); s.dropped("the window lost it", s.call, True); check("the window loses such a call: put back as well, and it does not ring back", as_live(s, live) and not s.ringing and s.state == "idle"); s.end()


def limit():
    s = session(); live = s.voice; live.says = "thread/realtime/start: You've hit your usage limit"
    check("the plan is used up: the call opens with this PC's own voice", s.start("v=0", None) == "local" and s.alone and live.asked == 1)
    check("and it says that", until(lambda: s.voice.said) and s.voice.said[0].startswith("Your plan's live voice is used up for now"), s.voice.said); s.end()
    live.says = None; check("the next call asks for the live voice again", s.start("v=0", None) == "v=1" and as_live(s, live)); s.end()
    for says, shown in ((chatgpt.OUT, voice.OUT), (chatgpt.BILLED, "would be billed"), ("the voice service did not answer", "did not answer")):
        live.says = says
        try: s.start("v=0", None); got = "it opened"
        except RuntimeError as e: got = str(e)
        check(f"told as before, and no other voice: {says[:40]}", shown in got and as_live(s, live) and s.state == "idle", got)


def without():
    def fails(s):
        try: return s.start("v=0", None)
        except RuntimeError as e: return str(e)
    for more, says in ((dict(model=None), "no speech model that works"), (dict(use="off", model=None), "ears are off in the settings")):
        s = session(**more); live = s.voice; NET[0] = False; live.says = "thread/realtime/start: no answer"; got = fails(s)
        check(f"it says what is missing: {says}", got.startswith("ChatGPT cannot be reached") and says in got and got.endswith("Type to me instead.") and as_live(s, live) and got in notes(), (got, notes()))
        live.says = None; check("the look was wrong and the live voice answers: that is taken", fails(s) == "v=1" and as_live(s, live)); s.end()
        NET[0] = True; live.says = "429"; got = fails(s); check("the same with a limit", got.startswith("Your plan's live voice") and says in got and len(got) < 140, got)
    s = session(); parts.NOW["voice"]["spare"] = False; NET[0] = False; s.voice.says = "x: no answer"; check("switched off in the setup: as it always was", fails(s) == "x: no answer" and not notes() and not s.alone)
    check("the setup knows the switch, and takes only true or false", parts.read(said=dict(voice=dict(spare=False)))["voice"]["spare"] is False)
    try: parts.read(said=dict(voice=dict(spare="no"))); check("a text is refused", False)
    except parts.Wrong: check("a text is refused", True)


def same():
    """As strict, and as much heard, as with [voice] use = "local"."""
    s = session(); got = []; real, app.Ears = app.Ears, lambda heard, **k: got.append(dict(k, heard=heard)) or Fake()
    s.new_ears(parts.read(said=dict(voice=dict(use="local")))); app.Ears = real; mine = spare_voice.whole(s)
    usual = {k: got[0].get(k, inspect.signature(ears.Ears.__init__).parameters[k].default if k in inspect.signature(ears.Ears.__init__).parameters else None) for k in HEARS}
    check("the ears do what those of the local voice do", all(mine[k] == usual[k] for k in ("heard", "whole", "begins", "nothing", "partly")) and set(mine) == set(HEARS), (mine, usual))
    ears.Ears.listen = lambda self: None; one = ears.Ears(print, whole=True, want=dict(use="off")); check("for as long a sentence", mine["longest"] == one.longest and one.waited() is mine["waited"]() is None)
    check("and look at the first words at the same moments", inspect.getsource(spare_voice.whole).count("s.speaking and not s.far()") == 1 and inspect.getsource(app.Session.new_ears).count("self.speaking and not self.far()") == 1)
    NET[0] = False;
    s.pending = p = dict(what="Post", item="Hello", question="Post: Hello. Should I?", put=time.perf_counter(), heard=None, at=time.perf_counter(), asked=1, done=threading.Event(), yes=False, how="", full=False, quick=False, shown=0, reads=0, lent=None, job=True, who="")
    s.state = "live"; s.finish("", kept=True); keep = app.Session.narrate; app.Session.narrate = property(lambda self: Fake(on=lambda: True, catch_up=lambda: None, without=lambda t: t)); s.start("v=0", None)
    now = time.perf_counter(); s.settled("yes", now); check("a yes before the question was asked in this call is no yes", s.pending is p and not p["done"].is_set())
    check("who has every step said has to hear all of the question first", p["full"] is True); app.Session.narrate = keep
    s.on_voice("said", dict(text="Post: Hello.", final=False)); s.settled("yes", time.perf_counter()); check("nor is one in the middle of it", not p["done"].is_set())
    s.on_voice("said", dict(text="Post: Hello. Should I?", final=True)); s.speakers = Alone(); s.speakers.others = lambda: True; s.settled("yes", time.perf_counter() + .1); check("nor one while a video talks", not p["done"].is_set() and p.get("press"))
    s.speakers = Alone(); s.settled("yes", time.perf_counter() + .2); check("after it, and only his, it counts", p["done"].is_set() and p["yes"]); s.pending = None; s.end()


def settings():
    """He changes the voice on the settings page while such a call is open."""
    s = session(); live = s.voice; NET[0] = False; s.start("v=0", None); old = parts.now(); made = []
    s.host.failed, s.host.minds, s.host.data = {}, {}, OUT; s.introduce = lambda: None; s.refresh = lambda: None
    s.new_ears = lambda setup=None: made.append(setup) or Fake(up=Fake(wait=lambda n: True), model="new", want=setup["ears"], close=lambda: None); s.ears.here = None; s.ears.close = lambda: None
    choices.wanted = lambda setup: []; choices.anew = lambda h, setup: []; s.rests = s.warm_search = lambda: None
    new = parts.read(said=dict(voice=dict(use="local"))); swap, _ = choices.refit(s, new, threading.Event())
    check("to the local voice: ears for whole sentences are made, though this call has such already", len(made) == 1)
    t = threading.Thread(target=swap, daemon=True); t.start(); time.sleep(.2); check("it waits for the end of the call", t.is_alive() and s.instead); s.end("", s.call); t.join(3)
    check("and then the local voice is there to stay", not t.is_alive() and s.alone and s.voice.kind == "local" and s.instead is None and s.ears.model == "new")
    parts.NOW = new; n = live.asked; check("its calls are the usual ones", s.start("here", None) == "local" and s.instead is None and live.asked == n); s.end()


def words_():
    for why in (spare_voice.AWAY, spare_voice.USED):
        text = f"{why}, so this call uses this PC's own voice."; keep = tongue.code
        for code in tongue.ALL: tongue.code = code; check(f"in {code}: {tongue.say(text)}", tongue.say(text) != text)
        tongue.code = keep
        for ear in (Fake(want=dict(use="off")), Fake(want=dict(use="auto"), up=Fake(wait=lambda n: False)), Fake(want=dict(use="auto"), up=Fake(wait=lambda n: True), model=None)):
            text = spare_voice.short(why, spare_voice.lacks(ear)); check(f"shown as it is: {text}", voice.plainly(RuntimeError(text)) == text)
    page = (Path(app.HERE) / "ui/capsule.html").read_text("utf-8"); check("the window knows the answer", "!pc.here&&m.sdp==='local')stays()" in page)


only = sys.argv[1:]
for part in (offline, limit, without, same, settings, words_):
    if not only or part.__name__.strip("_") in only: part()
print(f"{good}/{good + bad}"); sys.stdout.flush(); os._exit(bool(bad))
