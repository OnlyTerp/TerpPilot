"""He stops to think in the middle of a request. Is it still one request, whichever voice is on?

    python lab/pauses_test.py [names]

The real session and the real planner loop, with a brain that follows a script and a window that only counts what was done. What the microphone, this PC's
ears and the voice service would send comes at the times they really take. No sound, no model, no window. About a minute.
"""
import json, os, queue, sys, threading, time
from pathlib import Path
from types import SimpleNamespace as Fake
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src")); sys.stdout.reconfigure(encoding="utf-8")
import numpy as np
import app, ears, pilot, tongue, turns, words

EAR, LAG = .26, 1.1             # seconds from his last word until this PC's ears have it, and until the voice service has


class Brain:
    """Needs `think` seconds for its first step and `pace` for each one after it. The number of the control says what it was told: 1 for the first half alone, 2 for all of it, 3 for the rest alone."""
    long, name, slow = 10 ** 9, "b", False
    def __init__(b, call): b.call, b.asked, b.dropped = call, [], False
    def gone(b): return False
    def drop(b): b.dropped = True; return True
    def ask(b, prompt, feed, picture=None):
        b.asked.append(prompt); b.dropped, c = False, b.call
        has = [all(w in words.clean(c.terppilot.goal) for w in words.clean(x)) for x in c.halves]
        for n in range(c.steps if prompt.startswith("Problem: that was one part of the job") else 0, c.steps + 1):          # reminded of the rest, it says again that it is through
            end = time.perf_counter() + (c.pace if n else c.think)
            while time.perf_counter() < end and not b.dropped: time.sleep(.01)
            if b.dropped: break
            step = dict(do=c.do, id=(1 if not has[1] else 2 if has[0] else 3), **(dict(value="coffee") if c.do == "set" else dict(way="down")))
            feed((json.dumps(step) if n < c.steps else '{"do":"answer","say":"ok"}') + "\n")
        return dict(final="", text="")


class Call:
    def __init__(c, halves, kind="chatgpt", think=.9, steps=1, pace=.4, ears=True, do="click", ahead=True):
        c.do = do; c.halves, c.think, c.steps, c.pace, c.did, c.kind, c.log = halves, think, steps, pace, [], kind, []
        s = c.s = app.Session.__new__(app.Session)
        if ahead is not None:           # the timing tests exercise early planning; privacy_cases uses the real policy
            s.think_ahead = lambda: ahead
        s.odd, s.ringing = {}, False
        c.terppilot = pilot.TerpPilot(Fake(call=lambda *a, **k: dict(ok=True, data={}, image=None)), Brain(c), lambda *a: False)
        c.terppilot.act = lambda step, w, *_: (c.terppilot.check(), c.did.append((c.now(), step["id"], c.terppilot.goal)), c.terppilot.steps.append(dict(step, ms=1)))
        c.terppilot.reflex, c.terppilot.pointed = (lambda *a, **k: None), lambda g: ""
        window = Fake(at=dict(window_id=1), read=lambda: None, rows={}, text="", describe=lambda: "A window.", title="", app="x.exe")
        s.push, s.log, s.terppilot, s.desktop = (lambda **m: None), (lambda k, **f: c.log.append((c.now(), k, f))), c.terppilot, Fake(current=lambda: window, describe=lambda w: "")
        s.habit = turns.Habit(); s.voice = Fake(say=lambda t: None, know=lambda t: None, hush=lambda: False, go_on=lambda: None, kind=kind, sure=True); s.alone = kind == "local"
        s.jobs, s.pending, s.answered, s.active, s.state, s.epoch, s.goals, s.thinker = queue.Queue(), None, 0.0, None, "live", 1, 0, None
        s.ears = Fake(talking=False, since=0.0, level=.08, peak=.08, model=ears or None, hears_now=lambda: (s.ears.talking, time.perf_counter())); s.lane, s.asking, s.outcome, s.asked = threading.RLock(), threading.Lock(), None, (0.0, 0.0)
        s.host = Fake(stop=lambda: None, busy=lambda: False, heard=lambda t: None, noted=lambda g, r: None, shown=0, doing=lambda t: False, addons={}, around=lambda: "", owner=lambda do: None)
        s.quiet, s.moved, s.file, s.last, s.tell_front, s.head, s.mode, s.opened = None, 0, None, None, lambda: None, None, "", 0.0
        s.forget(); c.zero = time.perf_counter(); s.near = .08; c.ears = ears
        for f in (s.work, s.watch_orders): threading.Thread(target=f, daemon=True).start()

    def now(c): return round(time.perf_counter() - c.zero, 2)

    def play(c, gap, long=1.2, turns=False, level=.08, spelled=None, missed=False):
        """He says the first half, ending at 0, is quiet for `gap`, and says the second in `long` seconds. turns: the voice service takes each half for a turn of its own and passes it on by itself.
        missed: this PC's ears heard him talk and wrote nothing down, as with anything over seven seconds."""
        s, (first, second), local = c.s, c.halves, c.kind == "local"
        c.zero, end = time.perf_counter(), gap + long; at = lambda t: c.zero + t; whole = (spelled or first).rstrip(".") + " " + second
        def talk(on):
            if on: s.ears.since, s.ears.level = time.perf_counter(), level
            if c.ears: s.ears.talking = on
            if on: s.ear, s.heard_from = None, time.perf_counter()
        heard = lambda text, final: s.on_voice("heard", dict(text=text, final=final)); hand = lambda text: s.on_voice("handoff", dict(id="x", text=text, talk=[], at=0))
        listen = lambda text, a, b: (s.turn_here if local else s.here)(text, at(a), at(b))
        ev = [(gap + .06, lambda: talk(True)), (end + EAR + .02, lambda: talk(False)), (.3, lambda: setattr(s, "ear", time.perf_counter())), (end + .3, lambda: setattr(s, "ear", time.perf_counter()))]
        if c.ears: ev += [(EAR, lambda: listen(first, -1.5, 0)), (end + EAR, lambda: missed or listen(second, gap, end))]
        if not local:
            said = (spelled or first).split(); n = len(second.split())
            ev += [(max(0, LAG - .2 - 1.5 + 1.5 * (k + 1) / len(said)), lambda k=k: heard(" ".join(said[:k + 1]), False)) for k in range(len(said))]
            start = "" if turns else " ".join(said) + " "
            if turns: ev += [(LAG, lambda: heard(spelled or first, True)), (LAG + .02, lambda: hand(spelled or first))]
            ev += [(max(LAG + .1, gap + long * (k + 1) / n + LAG - .2), lambda k=k: heard(start + " ".join(second.split()[:k + 1]), False)) for k in range(n)]
            ev += [(end + LAG, lambda: hand(second if turns else whole)), (end + LAG + .1, lambda: heard(start + second, True))]
        for t, f in sorted(ev, key=lambda x: x[0]): time.sleep(max(0, at(t) - time.perf_counter())); f()
        time.sleep(max(1.5, c.think + 1) + c.steps * c.pace); c.end = end; s.state = "over"; return c


SAYS = [("Draw a chart that shows why somebody who loses his savings should not.", "try to win it back by betting."), ("Search on YouTube.", "Just like a jazz song."), ("Put on Golden Hour.", "by the brass band."), ("Find me a", "cheap flight to Oslo.")]
good, lock = [], threading.Lock()
def check(name, ok, seen=""):
    with lock: good.append(bool(ok)); print("PASS" if ok else "FAIL", name, "" if ok else seen, flush=True)
ids = lambda c: [i for _, i, _ in c.did]


def one_request(kind, gap, turns, halves, **more):
    c = Call(halves, kind, **more).play(gap, turns=turns); check(f"{kind}{', passed on in two' if turns else ''}, {gap} s: {halves[0][:18]} | {halves[1][:18]}", ids(c) == [2] and c.s.jobs.empty() and words.clean(c.did[0][2]) == words.clean(" ".join(halves)), (c.did, c.log))


def privacy_cases():
    """Count calls at the model boundary, including any empty prompt with a draft picture."""
    old = app.parts.NOW
    try:
        for kind, use, choice, route, allowed in [
            ("chatgpt", "chatgpt", None, "normal", True), ("chatgpt", "claude", None, "normal", True),
            ("local", "claude", None, "normal", True), ("local", "local", None, "normal", True),
            ("local", "claude", True, "normal", True), ("chatgpt", "chatgpt", False, "normal", False),
            ("chatgpt", "claude", False, "split", False), ("local", "claude", False, "shortcut", False),
        ]:
            setup = dict(voice=dict(use=kind), brain=dict(use=use, model="test"))
            if choice is not None:
                setup["privacy"] = dict(think_ahead=choice)
            app.parts.NOW = app.parts.read(said=setup)
            halves = ("Click Add.", "in the other window.") if route == "shortcut" else ("Set the item to coffee.", "with cream.")
            c = Call(halves, kind, think=.55, pace=.02, do="set", ahead=None)
            asked, brain = [], c.terppilot.brain
            send = brain.ask
            def ask(prompt, feed, picture=None):
                asked.append((c.now(), c.terppilot.goal, picture is not None))
                return send(prompt, feed, picture)
            brain.ask = ask
            if not allowed and kind == "local":
                brain.reads_ahead = True
                c.s.rests()
                c.s.begins()
            c.play(.72, long=.6, turns=route == "split")
            early = [t for t, _, _ in asked if t < c.end]
            complete = [words.clean(goal) == words.clean(" ".join(halves)) for _, goal, _ in asked]
            check(f"{kind} -> {use}, choice={choice}, {route}: {len(early)} calls before last word",
                  bool(early) == allowed and any(complete) and (allowed or all(complete)), (asked, c.log))
        app.parts.NOW = app.parts.read(said={})
        c = Call(("Click Add.", "in the other window."), ahead=None)
        c.s.preview_credit = 10
        now = time.perf_counter()
        c.s.here(c.halves[0], now - 1, now - EAR)
        time.sleep(.4)
        check("automatic does not preview a missed live shortcut for another company", not c.terppilot.brain.asked)
        c.s.state = "over"
        app.parts.NOW = app.parts.read(said=dict(privacy=dict(think_ahead=False)))
        c = Call(("Set the item to coffee.", "with cream."), ahead=None)
        s = c.s
        h = s.going = app.Head(c.halves[0])
        h.begun, h.ended = True, time.perf_counter() - 1.5
        added = s.adds(c.halves[1], h.ended + .7, h.ended + 1.24)
        check("a reread for work in progress still waits for the rest", added and s.unfinished(h))
        s.state = "over"
    finally:
        app.parts.NOW = old


def pauses():
    """The brain is still at it when he goes on. What happens when it was faster than he is comes further down."""
    jobs = [threading.Thread(target=one_request, args=(kind, gap, turns, halves), kwargs=dict(think=max(1.6, gap + .2))) for kind, turns in (("chatgpt", False), ("chatgpt", True), ("api", False), ("local", False)) for gap in (.4, .8, 1.2, 1.8) for halves in SAYS]
    [t.start() for t in jobs]; [t.join() for t in jobs]


def two_orders():
    """What stands by itself stays by itself."""
    for kind in ("chatgpt", "api"):
        for turns in (False, True):
            c = Call(("Add an order for a lamp.", "Open the calculator for me."), kind, think=1.6).play(1.5, turns=turns); check(f"{kind}: two orders are two, each done once", ids(c) == [1, 3], (c.did, c.log))


def fast_steps():
    c = Call(("Set the item to coffee.", "no, the other one."), "local", think=.05, pace=.9, do="set")
    s, p = c.s, c.terppilot
    p.window = w = s.desktop.current()
    w.rows = {1: dict(role="Edit", label="Draft"), 2: dict(role="Edit", label="Notes"),
              3: dict(role="Button", label="Send"), 4: dict(role="Button", label="Play"),
              5: dict(role="Edit", label="Password", is_password=True), 6: dict(role="Button", label="Submit")}
    h = s.going = app.Head(c.halves[0])
    h.ended = time.perf_counter() - .4
    for step in (dict(do="set", id=1, value="coffee"), dict(do="click", id=4), dict(do="open", name="Notes"), dict(do="answer")):
        check(f"{step} need not wait", s.missing(h, step) == 0)
    for step in (dict(do="click", id=3), dict(do="click", id=6), dict(do="click", id=99), dict(do="set", id=5),
                 dict(do="type", id=1, text="foo\n"), dict(do="close"), dict(do="key", keys="enter")):
        h.ended = time.perf_counter() - .4      # each from the same moment, however slow the PC is
        check(f"{step} waits even after drafting", s.missing(h, step) > .4)
    s.going = None
    values = {1: "first", 2: "second"}
    p.past.add("text", "earlier work", lambda: values.clear())
    act = p.act
    def change(step, w, *_):
        act(step, w)
        i = step["id"]
        prev, values[i] = values[i], "coffee"
        p.past.add("text", w.rows[i]["label"], lambda: values.update({i: prev}))
    p.act = change
    c.play(.85, long=.4)
    check("the draft starts early and only its own change goes back before the corrected edit",
          ids(c) == [1, 2] and c.did[0][0] < .85 and values == {1: "first", 2: "coffee"}
          and "Put back Draft" in p.brain.asked[-1], (c.did, values, p.brain.asked[-1]))
    c = Call(("Set the item to coffee.", "no, the other one."), "local", think=.05, pace=.03, do="set")
    p, w, values = c.terppilot, c.s.desktop.current(), {1: "first", 2: "second", 3: "third"}
    w.rows = {i: dict(role="Edit", label=name) for i, name in values.items()}
    act, p.act = p.act, change
    c.play(.85, long=.4)
    check("a correction just after completion still retracts the first draft",
          ids(c) == [1, 3] and values == {1: "first", 2: "second", 3: "coffee"}
          and "Put back first" in p.brain.asked[-1], (c.did, values, p.brain.asked[-1]))


def after_the_first_step():
    """Some of it is done already when he goes on. Nothing is done twice, and the brain is told all of it."""
    for kind in ("chatgpt", "api", "local"):
        c = Call(("Add an order for Ada Lovelace.", "no, the other one."), kind, think=.4, steps=5, pace=1.0).play(1.5)
        check(f"{kind}: he goes on while it works", ids(c)[0] == 1 and set(ids(c)[1:]) == {2} and len(c.terppilot.brain.asked) == 2 and "went on talking" in c.terppilot.brain.asked[1] and "click" in c.terppilot.brain.asked[1].split("already ran")[1][:80], (c.did, c.terppilot.brain.asked, c.log))


def breaks_off():
    """The brain breaks off just after he went on. What he added must not be lost with that answer."""
    c = Call(("Add an order for Ada Lovelace.", "with two brass gears."), think=.4, steps=3, pace=1.0); b = c.terppilot.brain; ask, c.terppilot.mend = b.ask, lambda e: b
    def broken(prompt, feed, picture=None):
        n = []
        def some(x):
            feed(x); n.append(x)
            if len(n) == 3 and len(b.asked) == 1: raise RuntimeError("the line is gone")
        return ask(prompt, some)
    b.ask = broken; c.play(1.5); time.sleep(2); check("the brain breaks off after he went on", ids(c)[0] == 1 and set(ids(c)[1:]) == {2}, (c.did, c.log))


def open_question():
    """A question is open while he goes on: that is no yes, and what he is asked about does not change under it."""
    c = Call(("Send Priya the report.", "with two brass gears."), think=.3); do = c.terppilot.act
    def act(step, w, *_):
        if not c.s.approve("Press Send", "the report"): raise PermissionError("Press Send: no")
        do(step, w)
    c.terppilot.act = act; c.play(1.0); p = c.s.pending; check("a question stays open while he goes on", p and not p["yes"] and not p["done"].is_set() and ids(c) == [] and not c.s.going.added, (c.did, c.log)); c.s.answer(False, "card")


def after_the_end():
    """It is done with the first half when he goes on: the rest is a request, and it is told what it belongs to."""
    for kind in ("chatgpt", "local"):
        for turns in (False, True)[:1 + (kind != "local")]:
            c = Call(("Put on Golden Hour.", "by the brass band."), kind, think=.2, pace=.05).play(2.0, turns=turns)
            check(f"{kind}: the rest comes when it is done", ids(c) == [1, 3] and "goes on after a pause" in c.terppilot.brain.asked[-1], (c.did, c.terppilot.brain.asked, c.log))


def odd_timing():
    """Long and short second halves, no ears on this PC, three parts, a short command, and a name the voice service spells its own way."""
    for name, how, turns, more in (("a long second half that this PC's ears leave out", {}, True, dict(long=7.6, missed=True)), ("a long second half in one turn", {}, False, dict(long=7.6, missed=True)),
                                   ("without ears on this PC", dict(ears=False), True, {}), ("a short second half while it thinks", dict(think=2.4), False, dict(long=.4)), ("a short second half, in turns", dict(think=2.4), True, dict(long=.4))):
        c = Call(SAYS[0], **how).play(.9, turns=turns, **more); check(name, ids(c) == [2] and words.clean(c.did[0][2]) == words.clean(" ".join(SAYS[0])), (c.did, c.log))
    c = Call(("Put on Golden Hour.", "by the brass band.")); s, z = c.s, time.perf_counter(); c.zero = z
    for wait, text, a, b in ((.26, "Put on Golden Hour.", -1, 0), (1.0, "by the brass", .8, 1.3), (.9, "band from Leeds.", 2.0, 2.4)):
        s.ears.talking, s.ears.since = True, z + a; time.sleep(max(0, z + b + EAR - time.perf_counter())); s.here(text, z + a, z + b); s.ears.talking = False
        time.sleep(max(0, z + {0: .8, 1.3: 2.0}.get(b, b) - time.perf_counter()))
    time.sleep(2); check("in three parts", [g for _, _, g in c.did] == ["Put on Golden Hour. by the brass band from Leeds."], (c.did, c.log))
    c = Call(("Write a mail to Priya.", "but don't send it."), think=1.6).play(1.0); check("what he does not want is part of it", ids(c) == [2], (c.did, c.log))
    c = Call(("Add an order for a lamp.", "Louder.")).play(1.0); check("a short command is no part of it", 2 not in ids(c), (c.did, c.log))


def other_spelling():
    s = Call(("a", "b")).s; s.state = "live"; s.jobs, s.handed = queue.Queue(), words.clean("draw a chart of why ann loses")
    s.on_voice("heard", dict(text="should never win it back", final=False)); s.on_voice("handoff", dict(id="", text="Draw a chart of why Anne loses should never win it back", talk=[]))
    s2 = [j[1] for j in list(s.jobs.queue)]; check("the rest is not thrown away as a repeat", s2 == ["should never win it back"] or s.active == "should never win it back" or "should never win it back" in s.terppilot.goal, (s2, s.active))


def noise():
    """A television after his order holds nothing up for long, and is no part of it."""
    c = Call(("Add an order for a lamp.", "the committee met on Tuesday."), think=.6); c.s.on_voice = lambda *a: None; c.play(.9, long=5, level=.015)
    check("somebody far away is not waited for", ids(c)[:1] == [1] and c.did[0][0] < 2.1 and 2 not in ids(c), (c.did, c.log))
    c = Call(("Add an order for a lamp.", "the committee met on Tuesday."), think=.6); c.s.on_voice = lambda *a: None; whole = c.s.whole
    c.s.whole = lambda *a: (time.sleep(max(0, c.zero + 1.2 - time.perf_counter())), whole(*a)); c.play(.9, long=5, level=.015)
    check("nor when the television is on before the order has begun", ids(c)[:1] == [1] and c.did[0][0] < 2.5 and 2 not in ids(c), (c.did, c.log))
    c = Call(("Add an order for a lamp.", ""), think=.6); c.s.here, here = (lambda text, *a: text and here(text, *a)), c.s.here; c.s.on_voice = lambda *a: None; c.play(.9, long=6)
    check("a noise without words does not hold it up", c.did and c.did[0][0] < 4, (c.did, c.log))


def greetings():
    c = Call(("Hey, Terp.", "Put a green shade on the lamp."), "local", think=.05).play(.6)
    check("a greeting before the request does not spend a planner turn",
          len(c.terppilot.brain.asked) == 1 and ids(c) == [2], (c.terppilot.brain.asked, c.did))
    c = Call(("Hey Terp.", "Stop."), "local", think=.05).play(.6)
    check("Stop after the greeting cancels before planning", not c.terppilot.brain.asked and not c.did, c.terppilot.brain.asked)
    c = Call(("Set a timer for 25 minutes.", "Stop."), "local", think=.05).play(.6)
    check("a known timer is neither sent to the planner nor started before Stop", not c.terppilot.brain.asked and not c.did, c.terppilot.brain.asked)
    c = Call(("Set a timer for 25 minutes", "and put a green shade on the lamp."), "local", think=.05).play(.6)
    first, *more = c.terppilot.brain.asked          # this brain forgets the timer: it is reminded, and does not do the lamp twice
    check("the timer did not swallow the second request", "timer for 25 minutes and put a green shade" in str(first) and len(more) == 1 and "Problem: that was one part of the job" in str(more) and "Set a timer" in str(more) and ids(c) == [2],
          (c.terppilot.brain.asked, c.did))


def nothing_on_half():
    """The brain is faster than he is. What cannot be taken back waits until he has been quiet for a second, and then it is done once, with all of his words."""
    for kind in ("local", "chatgpt"):
        for gap in (.4, .6, .8, .9, 1.0):
            for halves in (("Add an order for a lamp.", "with a green shade."), ("Write to Karen about the party.", "and ask what she brings.")):
                c = Call(halves, kind, think=.05).play(gap); check(f"{kind}: a quick brain, {gap} s: {halves[0]}", ids(c) == [2] and c.did[0][2] == " ".join(halves), (c.did, c.log))
    for halves in (("Send a message to Karen.", "that I am on my way."), ("Rename the folder to", "old invoices."), ("Copy the address.", "and put it on the map.")):
        c = Call(halves, "local", think=.05).play(1.5); check(f"these words promise more: {halves[0]}", ids(c) == [2] and c.did[0][2] == " ".join(halves), (c.did, c.log))
    c = Call(("Add an order for a lamp.", "Stop."), "local", think=.05).play(.6); check("a stop while it waits: nothing is done", ids(c) == [], (c.did, c.log))
    c = Call(("Add an order for a lamp please.", "with a blue shade."), "local", think=.05).play(.8)
    check("even a polite ending leaves time for a correction", ids(c) == [2], c.did)


def free_at_once():
    """Scrolling changes nothing, so it need not wait. A click does, but not for much longer than a second."""
    for do, least, most in (("scroll", 0, .75), ("click", 1.0, 1.5)):
        took = []
        for _ in range(3):
            c = Call(("Put the lamps into a nice order.", "zzz"), "local", think=.05, do=do); s = c.s; c.zero = time.perf_counter(); time.sleep(EAR); s.turn_here(c.halves[0], c.zero - 1.5, c.zero); time.sleep(1.8); took.append(c.did[0][0] if c.did else 9); s.state = "over"
        check(f"{do}: {sorted(took)[1]:.2f} s after the last word", least < sorted(took)[1] < most, took)


def read_as_one():
    """When he goes on, the ears read all of the sound again, and that counts, as long as it is the same request."""
    for said, used in (("Send the invoice to Karen Bell.", True), ("Send the invoice.", False), ("Stop.", False), ("Yes.", False), ("", False)):
        c = Call(("Send the invoice.", "to care and bell."), "local", think=.05); asked = []
        c.s.ears.once_more = lambda began, said=said: asked.append(began - c.zero) or said
        c.play(.6); check(f"read as one: {said!r}", c.did and c.did[-1][2] == (said if used else "Send the invoice. to care and bell.") and asked and abs(asked[0] + 1.5) < .1, (c.did, asked))
    c = Call(("Change the date.", "to the ninth of April."), "local", think=1.0); slow = lambda began: (time.sleep(.5), "Change the date to the ninth of April.")[1]
    c.s.ears.once_more, c.s.whose = slow, Fake(one_voice=lambda: True, doubt=lambda *a: ""); c.play(.45, level=.018, long=.3)
    check("the first half is not passed on while all of it is read again", [g for _, _, g in c.did] == ["Change the date to the ninth of April."], (c.did, c.log))
    listen, ears.Ears.listen = ears.Ears.listen, lambda self: None
    try: e = ears.Ears(lambda *a: None, object(), whole=True, want=dict(use="auto", device="cpu"))
    finally: ears.Ears.listen = listen
    a = lambda n: np.full(n, .1, np.float32); e.took = .1; got = []; real, ears.read = ears.read, lambda model, sound, names=None: got.append(len(sound)) or "all of it"
    try:
        for n, began in ((16000, 1.0), (8000, 3.0), (4000, 5.0)): e.keep(a(n), began, began + 1)
        check("the ears put together what was said since then, and nothing before it", e.once_more(3.0) == "all of it" and got == [12000] and e.once_more(5.0) == "" and e.once_more(2.0) == "", got)
        e.took = .8; check("not on a PC that needs long for it", e.once_more(1.0) == "" and len(got) == 1, got)
        e.took = .1
        e.keep(a(29 * 16000 + 9000), 7.0, 36.0)
        e.keep(a(3200), 36.1, 36.3)
        check("a short last word still belongs to a 29 second request", e.once_more(7.0) == "all of it" and got[-1] == 29 * 16000 + 12200 and len(e.said) == 2, [x[1:] for x in e.said])
    finally: ears.read = real


def softly():
    """The end of a sentence is often said far more softly. It is his if the words go together and the voice is the same, and a television still is nobody."""
    for first, second, same, his in (("Change the date to", "the ninth of April.", True, True), ("Change the date.", "to the ninth of April.", True, True), ("Change the date to", "the ninth of April.", False, False), ("Add an order for a lamp.", "the committee met on Tuesday.", True, False)):
        c = Call((first, second), "local", think=.05); c.s.whose = Fake(one_voice=lambda same=same: same, doubt=lambda *a: ""); c.play(.8, level=.018)
        check(f"softly: {first} {second} {'' if same else '(another voice)'}", (words.clean(c.did[-1][2]) == words.clean(first + " " + second)) == his and len(c.did) == 1, (c.did, c.log))


def his_own_pauses():
    """It learns how long he stops to think, within limits, and forgets it."""
    h = turns.Habit(); usual = h.rest(); h.went_on(1.6); h.went_on(1.6); one = h.rest()
    for _ in range(3): h.went_on(1.6)
    more = h.rest()
    for _ in range(9): h.went_on(3.5)
    check("one or two long pauses prove nothing, more of them do, and there is a limit", one == usual == words.QUIET and usual < more <= h.MOST and h.rest() == h.MOST, (usual, one, more, h.rest()))
    for _ in range(24): h.whole()
    check("and it comes back when he speaks without them", h.rest() == usual, h.rest())
    for _ in range(6): h.went_on(1.6)
    h.kept = ears.collections.deque(((t - 86400, p) for t, p in h.kept), maxlen=24); check("yesterday does not count", h.rest() == usual and not h.kept, h.kept)
    for _ in range(6): h.went_on(1.6)
    h.forget(); check("Forget empties it", h.rest() == usual and not h.kept, h.kept)
    c = Call(("Add an order for a lamp.", "with a green shade."), "local", think=.05); [c.s.habit.went_on(1.4) for _ in range(5)]; c.play(1.3); check("so the next pause like that is waited for", ids(c) == [2], (c.did, c.log))


def stops():
    c = Call(("Add an order for Ada Lovelace.", "Stop."), think=1.6).play(1.0); check("stop is a stop", ids(c) == [], (c.did, c.log))
    c = Call(("Add an order for Ada Lovelace.", "Stop."), think=1.6); c.s.whole = lambda *a: None; c.play(1.0)          # on a busy PC the order can still wait when the stop is there. The voice service passes both on afterwards
    check("a stop before the order was passed on: it is not done when the voice service passes it on", ids(c) == [] and not c.s.head, (c.did, c.log))
    c = Call(("Add an order for Ada Lovelace.", "Yes, do it."), think=1.6).play(1.0); check("a yes is no part of it", 2 not in ids(c), (c.did, c.log))


def no_later():
    """A plain order starts a quarter of a second after its first step is there: heard after .26 s, thought about for .9 s."""
    took = []
    for _ in range(5):
        c = Call(("Add an order for Ada Lovelace.", "zzz")); s = c.s; c.zero = time.perf_counter(); time.sleep(EAR); s.here(c.halves[0], c.zero - 1.5, c.zero)
        time.sleep(.6); part = lambda: s.on_voice("heard", dict(text=c.halves[0], final=False)); part(); time.sleep(1); took.append(c.did[0][0] if c.did else 9); s.state = "over"
    check(f"a plain order is not held up ({sorted(took)[2]:.2f} s after the last word)", sorted(took)[2] < 1.6, took)


def rule():
    more = ["and make it urgent", "No, make that five.", "with four shelves", "the red one", "Actually, make it 6.", "for Priya", "but only the first two", "but don't send it", "Not that one.", "do not save it", "Don't send it. Save it as a draft."]
    alone = ["Open the calculator.", "Then open the calculator.", "Is Priya in that list?", "And what time is it?", "Never mind.", "Never mind, go back.", "Cancel that and go home.", "Thanks.", "Yes.", "No.", "No, don't.", "Yes, do it.", "Okay.", "Mhm.", "Um.", "Stop.", "I'm back.", ""]
    bad = [x for x in more if not words.goes_on("Add an order for a lamp.", x)] + [x for x in alone if words.goes_on("Add an order for a lamp.", x)] + [x for x in ("red lamp", "who won the race", "open door") if not words.goes_on("Search for the", x)]
    bad += [t for t in ("Hold on, don't close it.", "Hang on, do not save it.", "Hold on a second, don't send it.") if not (words.corrects(t) and words.goes_on("Finish the form.", t))]
    check("what belongs to the sentence before", not bad, bad)


def promises():
    """Which words say that there is more to come. The rest of them wait no longer than everything does."""
    said = dict(en=("Rename the folder to", "Search for", "So", "I think that", "Buy milk, eggs,", "He wrote \"I am", "Tell Mrs.", "Reply to him.", "Send a message to Anna.", "Could you check?", "Look at this table."), de=("Such nach", "Öffne die Datei mit dem Namen", "Schreib Anna eine Nachricht.", "Kopiere die Adresse."),
                es=("Abre el archivo que se llama", "Escríbele a Ana.", "Busca"), fr=("Ouvre le fichier qui s'appelle", "Écris à Anne.", "Cherche"), it=("Apri il file che si chiama", "Scrivi ad Anna.", "Cerca"), pt=("Abre o arquivo chamado", "Escreve para a Ana.", "Procura"))
    whole = dict(en=("Close this window.", "Send the invoice to Karen.", "Set a timer for fifteen minutes.", "What is this for?", "Turn it on.", "Copy the address and open the map.", "Yes.", "Stop."), de=("Mach den Tab zu.", "Schreib Anna eine Nachricht, dass ich komme.", "Öffne den Rechner."),
                 es=("Cierra la ventana.", "Busca un hotel tranquilo."), fr=("Ferme la fenêtre.", "Cherche un hôtel calme."), it=("Chiudi la finestra.", "Cerca un albergo tranquillo."), pt=("Fecha a janela.", "Procura um hotel tranquilo."))
    try:
        bad = [(l, x) for table, more in ((said, True), (whole, False)) for l, each in table.items() for x in each if (tongue.use(l), bool(words.promises(x)))[1] != more]
    finally: tongue.use("en")
    check("words that promise more", not bad, bad)


if __name__ == "__main__":
    parts = [rule, promises, fast_steps, greetings, nothing_on_half, free_at_once, read_as_one, softly, his_own_pauses, pauses, two_orders, after_the_first_step, breaks_off, open_question, after_the_end, odd_timing, other_spelling, noise, stops, no_later]
    if not sys.argv[1:] or "privacy_cases" in sys.argv[1:]:
        privacy_cases()
    todo = [f for f in parts if not sys.argv[1:] or "turns" in sys.argv[1:] or f.__name__ in sys.argv[1:]]
    for f in (promises, pauses):            # the first one speaks other languages, and there is one for the whole program
        if f in todo: f(); todo.remove(f)
    crew = [threading.Thread(target=f) for f in todo]; [t.start() for t in crew]; [t.join() for t in crew]
    print(f"{sum(good)} of {len(good)}", "pauses: all good" if all(good) else "good"); sys.stdout.flush(); os._exit(not all(good))
