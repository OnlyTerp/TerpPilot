"""Started on a train: no internet, or a model server that is not up yet. Short commands work at once, the rest is answered honestly, and the brain joins by itself. No model, no window, no sound, no internet.
    python lab/offline_test.py [part ...]        parts: words train hotel starting signin choose other"""
import copy, json, os, socket, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src")]
import parts; where = parts.where          # the real one, before the other test puts its own there
import soak_test as soak
from soak_test import accounts, app, ask, check, how, later, texts, until
import choices, offline
OUT, SLOW, seen = soak.OUT, soak.SLOW, soak.seen


class Net(soak.Net):
    """The same port again a moment later. Only Linux has to be asked for that, and Windows would let two programs have it."""
    def on(self):
        self.s = socket.socket(); os.name == "nt" or self.s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); self.s.bind(("127.0.0.2", self.port)); self.port = self.s.getsockname()[1]; self.s.listen(50)
        threading.Thread(target=self.take, args=(self.s,), daemon=True).start()
net = Net(); CLAUDE, parts.VOICE = ("Claude", "127.0.0.2", net.port), ("ChatGPT", "127.0.0.2", net.port); parts.where = lambda m: CLAUDE if m["use"] == "claude" else where(m)
cards = lambda: [m for m in seen if m["t"] == "limited"]
warm = lambda: [m for m in soak.got("claude")] if os.path.exists(f"{soak.MODE}.log") else []


def setup(voice="none", **more):
    how(); parts.NOW = parts.read("none"); parts.NOW["voice"]["use"], parts.NOW["ears"]["use"], parts.NOW["addons"]["use"] = voice, "off", ["none"]
    for table, new in more.items(): parts.NOW[table].update(new)
    seen.clear()
def server(voice="none", **more):
    """The program's own way to start, up to the point where the bar is ready."""
    setup(voice, **more); sv = app.Server(port=soak.free(), logs=OUT / "data/calls"); push = sv.push; sv.push = lambda **m: (seen.append(m), push(**m)); sv.ahead(); t = time.time(); sv.prepare(); sv.took = time.time() - t; return sv
def session(): return app.Session(soak.push, set(), OUT / "data/calls", None, app.missing())
def quick(s, text="set a timer for ten minutes"): return ask(s, text)


def words():
    was = parts.NOW; s = Fake(limited=None, terppilot=None)
    try:
        setup(); x = offline.Limited(s); check("a plan: it names it and promises no more than is so", x.text() == "I cannot reach Claude, so only short commands work now. The rest works again by itself once it is back.", x.text()); check("the bar says it shorter", x.card()["text"] == "No connection to Claude" and x.card()["fix"] == "", x.card())
        at = lambda address: setup(brain=dict(use="local", address=address, model="m")) or (x.text(), x.card())
        said, card = at("http://localhost:11434/v1"); check("a server on this PC goes by its name, and he hears that he has to start it", said.startswith("Ollama does not answer") and "Start it" in said and "Start Ollama, or pick another model" in card["sub"], (said, card))
        said, card = at("http://127.0.0.1:5999/v1"); check("one without a name goes by its port", said.startswith("The model server on port 5999 does not answer") and "Start it," in card["sub"], (said, card)); said, _ = at("http://192.0.2.7:11434/v1"); check("one on another PC is not called this PC's", said.startswith("I cannot reach 192.0.2.7:11434"), said)
        gone = [CLAUDE]; setup(); check("a sign-in that needs the connection waits for it, any other does not", offline.later("claude", "out", gone) and not offline.later("claude", "missing", gone) and not offline.later("claude", "out", []) and not offline.later("chatgpt", "out", [("x", "y", 1)]))
        setup(thinker=dict(use="local", address="http://127.0.0.1:1234/v1")); check("only the one for hard questions is not there: that is said", offline.lacks(s, [parts.where(parts.NOW["thinker"])]) == "LM Studio does not answer, so hard questions have to wait", offline.lacks(s, [parts.where(parts.NOW["thinker"])])); check("nothing is missing: nothing is said", offline.lacks(s, []) == "")
    finally: parts.NOW = was


def train():
    (OUT / "data").mkdir(exist_ok=True); (OUT / "data/timers.json").write_text(json.dumps([dict(at=time.time() - 5, what="to call Sam", kind="reminder")]), "utf-8")
    net.off(); n = len(warm()); sv = server(voice="chatgpt"); s = sv.session; kinds = [m["t"] for m in seen]
    check("no internet: it starts all the same, and soon", s and "ready" in kinds and "broken" not in kinds and sv.took < 12 * SLOW, (f"{sv.took:.1f} s", kinds)); check("the bar says why, after it is ready", cards() and cards()[-1]["on"] and cards()[-1]["text"] == "No connection to Claude" and kinds.index("limited") > kinds.index("ready"), cards())
    check("nothing was asked of a model that is not there", len(warm()) == n, len(warm()) - n); check("a reminder that was due while it was closed comes up", until(lambda: any("call Sam" in x for x in texts("ring")), 5) and [m["t"] for m in seen].index("limited") < max(i for i, m in enumerate(seen) if m["t"] == "ring"), texts("ring"))
    r = quick(s); check("a short command works", r[0] == "done" and s.timers.list and r[2] < 3 * SLOW, r)
    r = ask(s, "write a poem about trains"); check("what needs the model: the truth, within moments", r[0] == "error" and r[1].startswith("I cannot reach Claude, so only short commands") and r[2] < 5 * SLOW, r)
    ask(s, "write another poem"); r = quick(s, "set a timer for five minutes"); check("and the next short command does not wait behind it", r[0] in ("done", "answer") and r[2] < 3 * SLOW, r); check("no process piles up from failed requests", len(warm()) == n and not soak.kids("claude"), len(warm()) - n)
    box = []; threading.Thread(target=lambda: box.append(s.errand("sum up my morning", 60, waits=True)), daemon=True).start(); until(lambda: any("planned for now" in x for x in texts("result")), 8); check("something planned is due: it is kept, not failed", not box and any("planned for now" in x for x in texts("result")), (box, texts("result")))
    r = quick(s); check("and holds nothing up", r[0] == "done", r)
    try: s.start("v=0", None); talk = "opened"
    except Exception as e: talk = str(e)
    net.on(); t = time.time(); check("the internet is back: the brain joins by itself", until(lambda: not s.limited, 15) is True and not isinstance(s.terppilot.brain, offline.Absent), (f"{time.time() - t:.1f} s", talk)); check("the bar says so", cards()[-1]["on"] is False and "again" in cards()[-1]["text"], cards()[-1])
    check("what was planned is done now, once", until(lambda: box, 10) and box[0]["say"] == "Fine." and sum("sum up my morning" in m["what"] for m in warm()) == 1, box); check("and he can ask again", ask(s)[1] == "Fine."); check("the one for hard questions came as well", until(lambda: s.thinker, 10) and not s.thinker.gone())
    until(lambda: s.voice.p, 5); check("and the live voice", s.voice.p is not None and s.start("v=0", None) and s.state == "live", s.state); s.end("", s.call); return s


def hotel():
    """Something answers there and it is still no use."""
    setup(); how(claude="drops"); s = session(); check("the first question fails: it starts limited", s.limited and until(lambda: s.limited and s.limited.failed, 10)); r = ask(s, "write a poem"); check("he hears it at once, not after ten minutes", r[0] == "error" and "cannot reach Claude" in r[1] and r[2] < 5 * SLOW, r)
    check("a short command works", quick(s)[0] == "done"); check("he is not told again and again", len(cards()) <= 1, cards()); how(claude="limit"); ask(s, "write a poem"); until(lambda: s.limited.why, 40); r = ask(s, "write a poem"); check("the plan is used up: then that is what he hears", "resets 3pm" in r[1] and "only short commands" in r[1], r)
    how(); ask(s, "write a poem"); check("it works again: it joins", until(lambda: not s.limited, 10) is True and ask(s)[1] == "Fine."); until(lambda: s.thinker, 10); return s


def starting():
    """It is back, and the planner needs a while: a request waits for that one, and no second one is started."""
    net.off(); setup(); s = session(); made, new, go = [], s.new_brain, threading.Event(); s.new_brain = lambda *a, **k: made.append(1) or go.wait(20) and new(*a, **k); net.on(); until(lambda: made, 10); r = later(s, "write a poem"); time.sleep(2.5)
    check("he is told that it is just starting", any("just starting" in x for x in texts("step")), texts("step")); go.set(); r = r(20); check("the request goes on with the planner that was on its way", r and r[1] == "Fine." and len(made) == 1, (r, made))
    until(lambda: s.thinker, 10); s.warming.join(10); s.close(); net.off(); setup(); s = session(); made.clear(); go.clear(); new = s.new_brain; s.new_brain = lambda *a, **k: made.append(1) or go.wait(20) and new(*a, **k); net.on(); until(lambda: made, 10); r = later(s, "write a poem"); time.sleep(.5); s.stop(); t = time.time(); r = r(5)
    check("Stop ends that waiting", r and r[0] == "stopped" and time.time() - t < 2 * SLOW, r); s.close(); go.set(); time.sleep(1); check("closed while it starts: no planner is left over", until(lambda: not soak.kids("claude"), 5), len(soak.kids("claude")))


def signin():
    was, how_ = accounts.state, ["out"]; accounts.state = lambda who: how_[0]
    try:
        net.off(); sv = server(); s = sv.session; check("signed out and offline: short commands work", s and s.limited and quick(s)[0] == "done"); net.on(); check("online again: the bar offers the sign-in, once", until(lambda: cards()[-1]["fix"] == "claude", 10) and "Sign in" in cards()[-1]["text"] and len(cards()) == 2, cards())
        r = ask(s, "write a poem"); check("and a request says it too", "Sign in to Claude" in r[1], r); how_[0] = "in"; check("signed in: it goes on by itself", until(lambda: not s.limited, 10) is True and ask(s)[1] == "Fine." and cards()[-1]["fix"] == ""); until(lambda: s.thinker, 10); return s
    finally: accounts.state = was


def choose():
    """He changes something on the settings page while the model is away."""
    net.off(); setup(); s = session(); new = copy.deepcopy(parts.NOW); new["addons"]["use"] = ["none", "lists"]; swap, _ = choices.refit(s, new, threading.Event()); parts.NOW = new; swap(); check("an add-on is switched on, without a planner", "lists" in s.host.addons and s.limited and isinstance(s.terppilot.brain, offline.Absent))
    r = quick(s, "add milk to my shopping list"); check("and works", r[0] in ("done", "answer") and "ilk" in r[1], r); one = Fake(close=lambda: None, kill=lambda: None, drop=lambda: True, gone=lambda: False, long=9e9, ask=lambda text, heard=None, picture=None: heard('{"do":"answer","say":"From here."}') or dict(text="", final="", first=0, total=0)); made = s.new_brain
    s.new_brain = lambda setup=None, addons=None: one if (setup or parts.NOW)["brain"]["use"] == "local" else made(setup, addons); s.new_thinker = lambda setup=None: one; new = copy.deepcopy(new); new["brain"] = new["thinker"] = dict(use="local", address="http://127.0.0.1:1/v1", model="m", context=32768, sees=False, effort="", extra={}); s.warm_search = lambda: None
    swap, _ = choices.refit(s, new, threading.Event()); parts.NOW = new; swap(); check("he picks another model: that one takes over, and nobody waits for the old one", until(lambda: not s.limited, 5) is True and s.terppilot.brain is one and cards()[-1:] and cards()[-1]["on"] is False, cards()); r = ask(s, "write a poem"); check("and it answers", r[1] == "From here.", r); net.on(); return s


def other():
    """What is no matter of the connection still ends the start, and an ordinary start is as it was."""
    setup(); s = app.Session(soak.push, set(), OUT / "data/calls"); check("everything is there: nothing is limited, and nothing is said", not s.limited and not cards() and ask(s)[1] == "Fine."); s.close(); setup(); how(claude="limit")
    try: app.Session(soak.push, set(), OUT / "data/calls").close(); why = ""
    except RuntimeError as e: why = str(e)
    check("the plan is used up at the start: that is said as before", "resets 3pm" in why, why); net.off(); setup(); s = session(); w = s.limited; s.close(); net.on(); check("closed meanwhile: nobody goes on looking", until(lambda: not any(t.name == "offline" for t in threading.enumerate()), 8) and w.absent())


ALL = dict(words=words, train=train, hotel=hotel, starting=starting, signin=signin, choose=choose, other=other)
if __name__ == "__main__":
    for name in sys.argv[1:] or ALL:
        print("==", name, flush=True); how(); s = None
        try: s = ALL[name]()
        except Exception as e: import traceback; traceback.print_exc(); check(f"{name} ran", False, repr(e))
        if net.s is None: net.on()
        w = getattr(s, "warming", None); w and w.join(10); s and s.close(); (OUT / "data/timers.json").unlink(missing_ok=True)
    check("no thread died", not soak.died, soak.died); soak.clear_up()
    print("FAILED: " + ", ".join(soak.failed) if soak.failed else "offline: all good", flush=True); os._exit(bool(soak.failed))
