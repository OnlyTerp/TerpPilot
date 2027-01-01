"""The people, the page and the model of the stories in orders_test.py: the real session and the real planner loop, with a made-up page that writes down what was done to it and when."""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
import orders
orders.install()            # before anything of the program is imported
import collections, copy, json, queue, tempfile, threading, time
from types import SimpleNamespace as Fake
import injection_test as I
import app, door, host as hosts, line, native, outside, pilot, speech, tongue
native.locked, app.window_owner, pilot.owner = lambda: False, lambda hwnd: 1, lambda hwnd: 1
line.reaches = lambda *a, **k: not (orders.now and orders.now.s.brain.gone)
app.gaming.games = Fake(at=lambda *a: None)
app.agentlog.answered = lambda *a, **k: None
HOME = Path(tempfile.mkdtemp(prefix="orders-"))


class Page(I.Page):
    """Each press is written down with its number, so that a second one shows."""
    def __init__(self, story, *rows, **k): super().__init__(*rows, **k); self.story, self.did, self.when = story, [], []
    def note(self, what): self.did.append(what); self.when.append((time.perf_counter(), what)); self.story.happened.append((self.story.step, "did", what)); time.sleep(.02)          # from here on nobody can call it back, and it takes a moment
    def click(self, r): self.note("click " + r["label"])
    def set(self, r, text): self.note(f"set {r['label']} to {text}"); r["value"] = text; [x.update(focused=x is r) for x in self.body]
    def key(self, k): self.note("key " + k)
    chord = key
    def read(self): return self
    steady = filled = glance = settle = read


class Brain:
    """A model that takes its time, writes its steps one after the other, and ends early when nobody waits any more."""
    long, name, slow = 10 ** 9, "made-up", False
    def __init__(self, story, wants): self.story, self.wants, self.number, self.unwanted, self.asked = story, wants, 0, -1, []          # wants(goal): the steps for it. What is done already, it sees, and leaves out
    gone = False                # the internet is not there
    dropped = property(lambda s: 0 < s.number == s.unwanted)
    def kill(self): pass
    def drop(self): self.unwanted = self.number; return True
    def ask(self, text, on_text=None, picture=None):
        self.number += 1; n = self.number; self.asked.append(text)
        L = self.story.s.terppilot; steps = [x for x in copy.deepcopy(self.wants(L.goal)) if not (x["do"] == "click" and "click " + self.story.page.rows[x["id"]]["label"] in [w for t, w in self.story.page.when if t > L.began])] or [dict(do="answer", say="All right.")]
        for s in steps:
            end = time.perf_counter() + .8
            while time.perf_counter() < end:
                if self.unwanted == n: return ""
                if self.gone: raise line.Away(("Claude", "127.0.0.1", 1))
                time.sleep(.2)
            on_text and on_text(json.dumps(s) + "\n")
        return ""


class Player:
    """The window's part of the voice: plays one sentence after the other, says when each begins and ends, and is quiet at once when it has to be."""
    def __init__(self, story): self.story, self.line, self.cut, self.on = story, queue.Queue(), 0, None
    def push(self, m):
        if m.get("go"): return
        if m.get("stop"):
            self.cut += 1
            if self.on: self.story.s.voice.paused(self.on[0], min(1, (time.perf_counter() - self.on[1]) / self.on[2]))
        else: self.line.put((self.cut, m["n"]))
    def play(self):
        v = self.story.s.voice
        while True:
            cut, n = self.line.get()
            if cut != self.cut: continue
            text = next((x[1] for x in v.saying if x[0] == n), ""); long = max(.3, .06 * len(text)); self.on = n, time.perf_counter(), long
            v.spoke(n, False); self.story.told.append(text); self.story.happened.append((self.story.step, "says", text)); end = time.perf_counter() + long
            while time.perf_counter() < end and cut == self.cut: time.sleep(.1)
            self.on = None
            if cut == self.cut: v.spoke(n, True)


speech.choose = lambda *a, **k: Fake(least=0, english=True, title="made-up", speaks=lambda code: True, wav=lambda line, whole=False: b"RIFF" + bytes(20) + (16000).to_bytes(4, "little") + (32000).to_bytes(4, "little") + bytes(12) + b"\x10\x20" * int(960 * len(line)))


def session(story, page, wants, live=False, service=False):
    """The real Session without its windows, ears and programs."""
    s = app.Session.__new__(app.Session); story.s, story.page, story.happened, story.pushed, story.told, story.logged = s, page, [], [], [], []
    player = Player(story)
    def tell(**m):
        if m["t"] == "speak": return player.push(m)
        story.pushed.append((story.step, dict(m))); story.happened.append((story.step, m["t"], ": ".join(str(m[k]) for k in ("status", "text", "what", "yes") if m.get(k) is not None)))
    s.push, s.log = tell, lambda kind, **f: story.logged.append((story.step, kind, f))
    s.voice = speech.LocalVoice(lambda kind, data: s.on_voice(kind, data), tell); s.voice.live = live
    if service: s.voice = Service(story)
    s.brain = Brain(story, wants)
    s.terppilot = L = pilot.TerpPilot(I.Driver(page), s.brain, s.approve, s.on_step); L.mend = s.mend
    s.jobs, s.pending, s.answered, s.active, s.state, s.epoch = outside.Jobs(), None, 0.0, None, "live" if live else "idle", 1
    s.ears = Fake(talking=False, since=0.0, level=.08, peak=.08, here=lambda: False, model="made-up", hung_up=-1.0); s.ears.feed = lambda data: data is None and setattr(s.ears, "hung_up", time.perf_counter()); s.lane, s.outcome, s.asked = door.Lane(), None, (0.0, 0.0)
    s.showing, s.asking, s.door = threading.Lock(), threading.Lock(), threading.Lock()
    s.alone, s.drafting, s.drafted, s.quiet, s.moved, s.last, s.head, s.did, s.pondering, s.hush, s.goes_on, s.goals, s.offered, s.call = not service, False, -9.0, None, 0, None, None, "", False, False, False, 0, None, 1
    s.saves, s.thinker, s.searcher, s.limited, s.switches, s.fell = False, None, None, None, None, ("", 0.0)
    s.new_brain = lambda setup=None: s.brain; s.renew = lambda: None
    s.refresh = s.tell_front = s.rests = lambda: None
    s.speech_window = lambda: (7, 1)
    s.desktop = Fake(describe=lambda w: "", current=lambda: page, known=lambda hwnd: page, go=lambda url, *a: page, tab=lambda *a: page, open=lambda a: page, view=lambda *a: page, windows=lambda: [], rolling=lambda: False, front=page, listed=None, typing=lambda: False, has=lambda name: False)
    s.hands, s.data = L.hands, HOME; s.host = L.host = hosts.Host(s); s.host.shell = lambda *a, **k: None
    s.outside = Fake(now=None, about=lambda j: "")
    s.file = s.memory = s.notes = s.logs = s.shell_pid = None; s.full_at, s.odd, s.opened, s.tick, s.own, s.pictures, s.real, s.ringing, s.told_front, s.seen_front = 0.0, {}, 0.0, None, set(), 0, False, False, "", ""
    s.held_back, s.spare = collections.deque(maxlen=40), Fake(gave_up=lambda what, e, old: e, could=lambda *a: False, planner=lambda *a: None, tick=lambda *a: None)
    s.forget(); s.near = .08                    # he has said something in this call before, so it knows how loud he is
    door.FREE.clear(); tongue.asked = False
    threading.Thread(target=player.play, daemon=True, name="window").start(); threading.Thread(target=s.work, daemon=True, name="worker").start(); s.mouth_free = threading.Lock()
    return s


def types(s, text):
    """He types it in the bar. The bar's own thread waits for what comes of it, as Server.asks does."""
    s.written(text, submitted=s.epoch, entered=time.perf_counter_ns())


def says(s, text, handed=None, begins=None, slow=.07):
    """He says it, and this PC's ears hand it over as one phrase, once he has been quiet for a moment. One phrase after the other: he has one mouth, and there is one pair of ears."""
    with s.mouth_free:
        began = time.perf_counter(); s.ears.talking, s.ears.since = True, began; begins and begins(); s.begins()
        time.sleep(slow * len(text)); s.ears.talking = False; ended = time.perf_counter(); time.sleep(.35)
        if began <= s.ears.hung_up: return          # as the real ones do
        handed and handed(); s.turn_here(text, began, ended, capture=s.voice_capture())


def calls(s, text, handed=None, begins=None, slow=.07, lag=.3, late=.25):
    """The same in a call with a voice service: it writes his words down while he talks and passes the request on, and this PC's ears hear him as well."""
    with s.mouth_free:
        began = time.perf_counter(); s.ears.talking, s.ears.since, all_ = True, began, text.split(); begins and begins()
        for n in range(1, len(all_)):
            time.sleep(slow * len(all_[n - 1])); s.on_voice("heard", dict(text=" ".join(all_[:n]), final=False))
        time.sleep(slow * len(all_[-1])); s.ears.talking = False; ended = time.perf_counter()
        def ears():
            time.sleep(late); began <= s.ears.hung_up or s.here(text, began, ended, capture=s.voice_capture())
        threading.Thread(target=ears, name="this PC's ears").start(); time.sleep(lag)
        handed and handed(); s.on_voice("heard", dict(text=text, final=True)); time.sleep(.05); s.on_voice("handoff", dict(id=str(began), text=text, talk=[], at=time.perf_counter()))


class Service:
    """The voice of a service: it says what it is given, and tells what it says while it does."""
    kind, sure, hears = "chatgpt", True, False
    def __init__(self, story): self.story, self.cut = story, 0
    def say(self, text, **_):
        cut = self.cut
        def talk():
            time.sleep(.3)
            if cut != self.cut: return
            self.story.told.append(text); self.story.happened.append((self.story.step, "says", text)); self.story.s.on_voice("said", dict(text=text[:12], final=False)); time.sleep(.05 * len(text))
            if cut == self.cut: self.story.s.on_voice("said", dict(text=text, final=True))
        threading.Thread(target=talk, daemon=True, name="service").start()
    def hush(self): self.cut += 1
    def know(self, text): pass
    go_on = hang_up = lambda self: None
    def lost(self, *a): return False


def clicks(s, yes, wait=1.0):
    """He reads the card that the bar shows now, and presses a button on it."""
    shown = [m for _, m in orders.now.pushed if m["t"] in ("hold", "held")]
    if not shown or shown[-1]["t"] != "hold": return None
    card = shown[-1]; time.sleep(wait); s.clicked(yes, card["of"]); return card
