"""He talks while the live voice does (src/voice.py, across() in src/app.py, the keeper in src/ui/capsule.html). The service is made up here: it writes its words down as it says them, goes on for more than a second after he has begun, and tells nobody that he did.
No window, no sound, no account."""
import collections
import json
import shutil
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(Path(__file__).resolve().parent / "elsewhere"), str(ROOT / "src")]
import app  # noqa: E402
import voice  # noqa: E402
import words  # noqa: E402

good = all_ = 0
GARDEN = "The garden has four beds and a small shed. The first bed has tomatoes, and the second one has beans. The third bed is empty."


def check(what, ok, more=""):
    global good, all_
    good, all_ = good + bool(ok), all_ + 1
    print("ok  " if ok else "BAD ", what, "" if ok else more, flush=True)


def until(test, wait=3):
    end = time.time() + wait
    while not test() and time.time() < end:
        time.sleep(.01)
    return test()


class Live(voice.Voice):
    """Without its program: what would be sent is in `sent`, what the session hears in `told`, what the window is told in `window`."""

    def __init__(self):
        self.told, self.window, self.sent = [], [], []
        super().__init__(lambda kind, data: self.told.append((kind, data)), lambda **m: self.window.append("stop" if m.get("stop") else "go" if m.get("go") else m))
        self.live, self.thread = True, "t"

    def post(self, method, params, wait=True):
        self.sent.append(params["text"])

    def writes(self, text, done=False, role="assistant"):
        for w in text.split():
            self.realtime("transcript/delta", dict(role=role, delta=w + " "))
        if done:
            self.realtime("transcript/done", dict(role=role, text=done if isinstance(done, str) else text))

    said = property(lambda self: [d for k, d in self.told if k in ("said", "cut")])


# ---- the voice ----------------------------------------------------------------
v = Live()
v.writes("Four beds and one shed.", True)
check("nobody talks into it: every word is passed on as it comes, and the window is told nothing", [d["text"] for d in v.said] == ["Four", "Four beds", "Four beds and", "Four beds and one", "Four beds and one shed.", "Four beds and one shed."] and v.said[-1]["final"] and not v.window, (v.said, v.window))

v = Live()
v.say(GARDEN)
v.writes("The garden has four beds and a small shed. The first")
v.paused()
n = len(v.said)
v.writes("bed has tomatoes,")
check("held back by the window: what he does not hear does not count as said", len(v.said) == n and v.talks())
v.hush()
last = v.said[-1]
check("it was he: the answer ends where he heard it end, and the rest is known", last["final"] and last["text"].endswith("The first") and last["cut"]["rest"] == ["The first bed has tomatoes, and the second one has beans. The third bed is empty."] and v.window == ["stop"], (last, v.window))
n = len(v.said)
v.writes("and the second one", GARDEN[:90])
check("  what the service still says of it, for a second and more, he does not hear", len(v.said) == n and v.window == ["stop"], v.said[n:])
v.writes("has beans.", True)
check("  nor the end of that thought, if it comes as a turn of its own", len(v.said) == n, v.said[n:])
v.writes("The train leaves at nine.", True)
check("  but the answer to him, from its first word", v.window == ["stop", "go"] and v.said[-1]["text"] == "The train leaves at nine." and v.said[-1]["final"], (v.window, v.said[n:]))

v = Live()
v.say(GARDEN)
v.writes("The garden has four beds")
v.paused()
v.hush()
v.say("The train leaves at nine fifteen.")
n = len(v.said)
v.writes("and a small shed. The first bed has")
check("the service did not hear him and talks on: not heard", len(v.said) == n and v.window == ["stop"])
v.writes("The train leaves at nine", GARDEN)
check("  what it was given meanwhile is, also in the same breath", v.window == ["stop", "go"] and len(v.said) > n, v.said[n:])

v = Live()
v.say(GARDEN)
v.writes("The garden has four")
v.paused()
time.sleep(.15)
v.writes("beds and")
v.go_on()
v.writes("a small")
check("a cough: it goes on later, and so do its words", v.window == ["go"] and v.said[-1]["text"].endswith("four"), v.said[-1])
check("  each of them", until(lambda: v.said[-1]["text"].endswith("a small")) and all(len(b["text"]) > len(a["text"]) for a, b in zip(v.said, v.said[1:])), v.said)
v.behind(0.0)
v.writes("shed.")
check("  and once the window has made up for it, at once again", until(lambda: v.said[-1]["text"].endswith("shed.")))

voice.SEES = .1


def cough(after=lambda v: None, free=lambda: True, **how):
    v = Live()
    v.free = free
    v.say(GARDEN, **how)
    v.sent.clear()
    v.writes("The garden has four beds and a small shed. The first bed")
    v.paused()
    v.go_on()
    v.writes("has", "The garden has four beds and a small shed. The first bed has")
    until(lambda: v.said[-1]["final"])
    after(v)
    time.sleep(.4)
    return v.sent


check("the service stopped for that cough: it is given the rest, from the sentence that broke off", cough() == ["The first bed has tomatoes, and the second one has beans. The third bed is empty."], cough())
check("  not if it goes on by itself", cough(lambda v: v.writes("tomatoes, and the")) == [])
check("  not while he wants something else", cough(free=lambda: False) == [])
check("  not if he talks after all", cough(lambda v: v.hush(him=True)) == [])
check("  and never what may only be said once", cough(keep=False) == [])

v = Live()
v.say(GARDEN)
v.writes("The garden has")
v.paused()
v.hush(him=True)
v.writes("four", "The garden has four")
n = len(v.said)
v.writes("Okay.", True)
check("\"Wait\": it says nothing to that", len(v.said) == n and v.window == ["stop"], v.said[n:])
v.listens()
v.writes("Sure, the kitchen", True)
check("  until he says something else", v.said[-1]["text"] == "Sure, the kitchen" and v.window[-1] == "go")

v = Live()
v.go_on(deaf=True)
v.writes("Sounds good to me.", True)
check("somebody else in the room: what it says to that is for nobody", not v.said and v.window == ["stop", "go"], (v.said, v.window))
v.go_on(deaf=True)
v.say("The timer is over.")
v.writes("The timer is over.", True)
check("  what the program gives it is said all the same", v.said[-1]["text"] == "The timer is over.")

v = Live()
v.realtime("transcript/delta", dict(role="user", delta="yes"))
check("his own words come through at any time", v.told == [("heard", dict(text="yes", final=False))])

Q = "The mail to Nora is ready. Should I send it to her now?"
for had, out in ((Q, True), (Q[:-5], True), (Q[:-14], False), ("Should I", False), ("", False), ("I sent it to her now?", False)):
    v = Live()
    v.heard = had
    v.times.at.append((time.perf_counter() - 9, "x"))
    check(f"has he heard the question? {had!r}", v.heard_out(Q) is out)
v = Live()
v.writes(Q)
check("  a word is written down before it is said: right then he has not", v.heard_out(Q) is False)
time.sleep(voice.LEAD + .05)
check("  a moment later he has", v.heard_out(Q))
check("nor has he if nobody knows what the question is", v.heard_out("") is False)
for had, rest in ((GARDEN, ""), ("", GARDEN), ("Hey, what is up?", ""), ("So the garden's got four beds and a small shed, and the first bed", GARDEN[43:]), (GARDEN[:-7], GARDEN[-23:])):
    check(f"what is left behind {had[-30:]!r}", voice.rest_of(GARDEN, had) == rest, voice.rest_of(GARDEN, had))
s = voice.Spoken()
s.add("say yes to")
now = time.perf_counter()
check("it knows what it said a moment ago, and when it had been quiet", s.between(now, now + .2) == "say yes to" and s.between(now + 2, now + 2.4) == "" and s.between(now - 3, now - 2) == "")


# ---- what becomes of his words --------------------------------------------------
class Under:
    """The own track. sure: how far he stands out of all that could be left of its voice."""

    def __init__(self, covers=True, sure=30, dry=False):
        self.echo, self.sure, self.has = types.SimpleNamespace(there=not dry), sure, covers

    def covers(self, began, ended=None):
        return self.has

    def surely(self, began, least=20):
        return self.sure >= (9 if self.echo.there is False else least)

    def nobody(self, began):
        return False

    too_new = nobody


def session(text="", p=None, held=True, rush=False, **how):
    """Its voice talks, he says something into it. Gives what came of that."""
    done, v = [], Live()
    v.say(p["question"] if p else GARDEN)
    v.writes(p["heard_so_far"] if p else "The garden has four beds and a small")
    v.times.at = collections.deque((at - (not rush), w) for at, w in v.times.at)        # all of that a second ago
    v.held = time.perf_counter() if held else 0.0
    s = app.Session.__new__(app.Session)
    v.on_event = lambda kind, data: done.append(kind)
    s.__dict__.update(dict(voice=v, state="live", alone=False, pending=p, mode="", room=None, saying=v.heard, full_line=v.heard, speaking=True, stilled=-99.0, near=0.0, usual=[], active=None, recent=[], timers=None, host=types.SimpleNamespace(addons={}),
                           ears=types.SimpleNamespace(model=True, level=.1, said=[], look_again=lambda x: "", talking=False), whose=types.SimpleNamespace(another=lambda x: False), terppilot=types.SimpleNamespace(), let_be=collections.deque(maxlen=8), under=Under(), log=lambda *a, **k: done.append(a[0]),
                           speak=done.append, no_head=lambda: None, choosing=lambda: False, address_doubt=None, at_work=lambda: False, unsent=lambda: False, epoch=0, settled=lambda *a, **k: done.append("settled"), never_came=lambda *a: None, doubt_stop=lambda *a: False, piece=("", 0.0), going=None, begun=None), **how)
    now = time.perf_counter()
    over = s.across(text, now - .5, now - .1, None)
    return over, done, s, v


over, done, s, v = session("What time does the train leave?")
check("a question over its voice: quiet for good, and it goes its way", over is False and v.window == ["stop"] and "said" in done, (over, done, v.window))
for text in ("Mhm.", "Okay.", "Hahaha."):
    over, done, s, v = session(text)
    check(f"{text} asks for nothing: its voice is not stopped", over is True and v.off == "" and not v.window, (over, done, v.off))
over, done, s, v = session("Yes.", dict(question=Q, heard_so_far=Q, put=None, at=0.0), rush=True)
check("a yes while its last words are only written down approves nothing", "settled" not in done, done)
for text in ("Wait.", "Hold on.", "Stop."):
    over, done, s, v = session(text)
    check(f"{text} makes it quiet, and that is all", over is True and v.off == "him" and s.for_nobody(text), (over, v.off))
over, done, s, v = session("Stop.", at_work=lambda: True)
check("  while something runs a stop goes on to where that is ended", over is False and v.off == "turn")
over, done, s, v = session("Louder.")
check("\"Louder\" is done, and the answer goes on", over is False and v.off == "")
over, done, s, v = session("I think we should order pizza tonight.", near=1.0)
check("somebody at the other end of the room: its voice goes on, and what the service makes of it is for nobody", over is True and v.off == "" and v.deaf > time.perf_counter() and s.for_nobody("I think we should order pizza tonight"), (over, v.off))
check("  other words are his", not s.for_nobody("What time does the train leave?"))
over, done, s, v = session("Open the window.", near=1.0)
check("  an order from over there is one", over is False)
over, done, s, v = session("The garden has four beds.", under=Under(sure=8))
check("its own sentence, out of the loudspeaker, is nobody's", over is True and v.off == "", (over, done))

card = lambda had, put=None: dict(question=Q, heard_so_far=had, put=put, at=0.0)
for what, how, had, put, right in (("with headphones, into the last word of the question", dict(under=Under(sure=12, dry=True)), Q[:-5], None, True), ("with a loudspeaker and far above what is left of its voice", dict(under=Under(sure=25)), Q[:-5], None, True),
                                   ("behind the question, while the last of it still sounds", dict(under=Under(sure=25)), Q, 1.0, True), ("in the middle of the question", dict(under=Under(sure=25)), Q[:30], None, False),
                                   ("with a loudspeaker and hardly above it", dict(under=Under(sure=12)), Q, 1.0, False), ("in the middle of it with headphones", dict(under=Under(sure=30, dry=True)), Q[:30], None, False)):
    p = card(had, put)
    over, done, s, v = session("Yes.", p, **how)
    check(f"a yes {what}: {'counts' if right else 'approves nothing'}", over is True and ("settled" in done) == right and (p["put"] is not None) == bool(right or put), (over, done, p["put"]))
p = dict(card(Q[:30]), heard=.5, service_yes=(0, 0))
over, done, s, v = session("Yes.", p, under=Under(sure=30, dry=True), showing=threading.RLock())
check("a yes in the middle of the question: he is told, asked anew, and the service's copy of that yes approves nothing", [x for x in done if str(x).startswith("Please answer after")] and p["put"] is None and "service_yes" not in p and p["at"] > 0 and "settled" not in done, (done, p))
n = len(done)
s.across("Yes.", time.perf_counter() - .4, time.perf_counter() - .1, None)
check("  he is told once", not [x for x in done[n:] if str(x).startswith("Please answer after")], done[n:])
own = "The mail is ready. Say yes or no. Should I send it to her now?"
p = dict(card(own, 1.0), heard=.5)
over, done, s, v = session("Yes.", p, under=Under(sure=30, dry=True), showing=threading.RLock())
check("  also when the question was over by then and the yes was taken for a word of it", [x for x in done if str(x).startswith("Please answer after")] and p["put"] is None and "settled" not in done, (done, p))
p = dict(card(Q[:30]), heard=.5)
over, done, s, v = session("Yes.", p, under=Under(sure=12), showing=threading.RLock())
check("  and not beside the question that asks whether it was he", len([x for x in done if str(x).startswith(("Please answer after", "Was that you"))]) == 1 and p["put"] is None and "settled" not in done, done)
p = card(Q, 1.0)
over, done, s, v = session("Yes.", p)
check("  once: the word is dealt with here", done.count("settled") == 1)
over, done, s, v = session("Yes.", card("The mail is ready. Say yes or no. Should I send it to her now?", 1.0))
check("  and never if it said that word itself just then", over is True and "settled" not in done, (over, done))
over, done, s, v = session("No.", card(Q[:30]))
check("a no counts at any time", over is True and "settled" in done, (over, done))
over, done, s, v = session("Yes.", card(Q, 1.0), under=Under(covers=False, dry=True), held=False)
check("a yes on the usual track goes the old way: this PC and the service both have to hear it", over is False and "settled" not in done, (over, done))
over, done, s, v = session("Yes.", card(Q, 1.0), ears=types.SimpleNamespace(model=None))
check("without ears on this PC nothing changes", over is False and "settled" not in done)

def claimed(did, comes):
    """This PC did `did` from its own ears. The voice service then writes `comes` down. Gives the words of that which are still to be dealt with."""
    s = app.Session.__new__(app.Session)
    s.__dict__.update(claim=dict(said=words.clean(did), base=0, got=[], until=time.perf_counter() + 9, off=False), trying="", since=[], taken=0, phrase=0, turn=[])
    for n in range(1, len(words.clean(comes)) + 1):
        s.turn = words.clean(comes)[:n]
        s.settle_claim()
    return " ".join(s.turn[s.taken:])


check("what this PC did already is done with when the service writes it down, also a little differently", claimed("Tell me about the garden.", "Tell me about the garden") == claimed("Tell me about the garden.", "Tell me about a garden") == "")
check("  but not his next request, when it never wrote the first one down", all(len(claimed("What time does the train leave?", x).split()) >= len(x.split()) - 2 for x in ("Tell me about the garden", "Actually tell me about the kitchen instead")), claimed("What time does the train leave?", "Tell me about the garden"))

s = session("Mhm.")[2]
check("he is looked for under a voice service's voice as well, if this PC has ears", s.own_track() and not setattr(s.ears, "model", None) and not s.own_track())

# ---- the window: what it does with the sound ----------------------------------------
node = shutil.which("node")
if node:
    page = (ROOT / "src/ui/capsule.html").read_text("utf-8")
    code = page.split("const keeper=`", 1)[1].split("`;", 1)[0]
    run = """let P;global.sampleRate=48000;const told=[];global.AudioWorkletProcessor=class{constructor(){this.port={postMessage:m=>told.push(m)}}};global.registerProcessor=(n,c)=>P=c;
%s
const p=new P(),N=128,cmd=%s,out=[];let t=0;const level=s=>s%%1<.6?.1+Math.floor(s)/100:0;      // each second a word of .6 s, known by how loud it is
for(let q=0;q<48000*14/N;q++){const at=q*N/48000;while(cmd.length&&at>=cmd[0][0])p.port.onmessage({data:cmd.shift()[1]});const x=new Float32Array(N);for(let i=0;i<N;i++)x[i]=level((t+i)/48000);t+=N;const o=[new Float32Array(N)];p.process([[x]],[o]);out.push([at,Math.round(100*o[0][N-1])])}
const runs=[];for(const[a,v]of out)if(!runs.length||runs.at(-1)[2]!==v)runs.push([a,a,v]);else runs.at(-1)[1]=a;console.log(JSON.stringify([runs.filter(r=>r[2]&&r[1]-r[0]>.02),told]))"""
    def heard(*cmd):
        return json.loads(subprocess.run([node, "-e", run % (code, json.dumps(cmd))], capture_output=True, text=True, check=True).stdout)
    runs, told = heard()
    check("nobody talks: the sound comes through as it is", [r[2] for r in runs] == list(range(10, 24)) and all(abs(r[0] - i) < .02 for i, r in enumerate(runs)) and not told, (runs, told))
    runs, told = heard([2.4, "held"], [3.9, "on"])
    check("held and let go: quiet at once, and then on from a little before", not any(r[0] < 3.85 and r[1] > 2.42 for r in runs) and [r[2] for r in runs][:5] == [10, 11, 12, 12, 13] and [r[2] for r in runs][4:] == list(range(13, 9 + len(runs))), runs)
    check("  the time is made up for in the pauses", abs(told[0] - 1.85) < .1 and told[-1] < .1 and all(b[0] - a[1] < .25 for a, b in zip(runs[3:], runs[4:])), (told, runs))
    runs, told = heard([2.4, "held"], [3.0, "off"], [6.2, "on"])
    check("it was he: nothing until it says something else, and that from its first sound", [r[2] for r in runs][:5] == [10, 11, 12, 16, 17] and abs(runs[3][0] - 6.25) < .03 and runs[3][1] - runs[3][0] > .55, runs)
else:
    print("no node here: the window's part was left out")

print(f"{good} of {all_}")
sys.exit(good < all_)
