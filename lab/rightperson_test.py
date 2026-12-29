"""A message must never reach the wrong person, and an ordinary order is never refused for it.

    python lab/rightperson_test.py              all of it, about four minutes
    python lab/rightperson_test.py words        what counts as "instead of", a second
    python lab/rightperson_test.py table        who gets it: typed, local voice and cloud voice, at five pauses, in every wording
    python lab/rightperson_test.py orders       ordinary orders to agents, while a job runs and while another card is open
    python lab/rightperson_test.py dump FILE    what became of each ordinary order, to compare two builds

The real Session and TerpPilot with a made-up mail window. No microphone, sound, model, window or network.
"""
import json, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parent.parent / "src"), str(Path(__file__).resolve().parent)]
sys.stdout.reconfigure(encoding="utf-8")
import app, dictate, pilot
from injection_test import Page, box, button, Driver
from pauses_test import Call as BaseCall

GAPS = (.3, .8, 1.5, 3.0, 6.0)
VALUES = re.compile(r"(?i)(?<![\w$])(?:alex|sam|\$50|\$60|tuesday|thursday|slack|teams|4|6)(?!\w)")
FIRST = "Send this to Alex."
WORDINGS = ["actually, make that Sam.", "Actually, make that Sam.", "I mean Sam.", "I meant Sam.", "make that Sam.", "Make it Sam.", "Change that to Sam.", "no, Sam.", "No. Sam.", "wait, Sam.", "sorry, Sam.", "oops, Sam.",
            "actually, Sam.", "yes, actually, make that Sam.", "not Alex, Sam.", "to Sam instead.", "Sam instead.", "send it to Sam instead.", "Actually, send it to Sam.", "it's Sam, not Alex.", "scratch that, Sam."]
KINDS = [("Send this to Alex for $50.", "Actually, make that $60.", "$60"), ("Send this to Alex on Tuesday.", "No, Thursday.", "thursday"), ("Send 4 of them to Alex.", "I mean 6.", "6"), ("Send this in Slack.", "Actually, make that Teams.", "teams"),
         ("send this to alex", "make that sam", "sam"), ("send this to alex", "i mean sam", "sam"), ("send this to alex", "no, sam", "sam")]
ORDERS = """Tell Codex to fix the login. Make it fast.|Fix the header. Change it to blue.|Ask Hermes to write a plan. Make it short.|Make it louder.|Actually, open Chrome.|Sorry, open Spotify.|Oh, tell OMP to run the tests.|Um, check the build.|Tell OMP to refactor it, no tests needed.|Write to Alex; I mean every word of it.
Make it fast.|Make it short.|Change it to blue.|Change that to dark mode.|Make that bold.|Make it 20 percent bigger.|No tests needed.|Actually, that looks good.|Actually, check the logs first.|Wait, is the server up?|Sorry, what time is it?|Oh, and close the door.|No rush.|No, I like it.|I mean it.
I mean the whole file.|Open Chrome.|Sorry. Open Spotify.|Tell Codex to run the tests.|Ask Claude what it changed.|Search for red shoes.|Set a timer for 10 minutes.|Actually, remind me tomorrow.|Make a list of files.|Change the title to Summer.|Now make it shorter.|Actually, use the second one.
No, keep the old header.|Oops, wrong tab.|Rename it to final.|Make the font bigger.|Tell Codex to make it fast.|Tell Codex: no, I mean every test, not only the slow ones.|Tell Codex to change it to blue.|Tell Codex to wait, then run it.|Um, scroll down.|Well, read it to me.|Make that the default.|Write a poem about rain.|Actually, never use tabs.""".replace("\n", "|").split("|")

good, lock = [], threading.Lock()


def check(ok, name, seen=""):
    with lock:
        good.append(bool(ok))
        print("PASS" if ok else "FAIL", name, "" if ok else seen, flush=True)


class Mail(Page):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.sent = []

    def click(self, r):
        self.sent.append(self.rows[1]["value"].casefold())
        super().click(r)


class Brain:
    """Does what the order in its hands says: the last name, amount, day or app in it goes into To. Without one it only answers."""
    long, name, slow = 10 ** 9, "b", False

    def __init__(self, call, think, label="Send"):
        self.call, self.think, self.goals = call, think, []

    def gone(self): return False
    def drop(self): return True
    def kill(self): pass

    def ask(self, prompt, feed, picture=None):
        goal = self.call.terppilot.goal or ""
        self.goals.append(goal)
        found = VALUES.findall(re.sub(r"(?i)\bnot \w+", "", goal))         # whoever reads "not Alex" does not send it to Alex
        time.sleep(self.think)
        steps = [dict(do="set", id=1, value=found[-1]), dict(do="click", id=3)] if found and self.call.window.acts(goal) else []
        feed("".join(json.dumps(s) + "\n" for s in steps + [dict(do="answer", say="ok")]))
        return dict(final="", text="")


class Call(BaseCall):
    def __init__(self, halves, kind, think=.25, label="Send", delay=0, acts=lambda goal: True):
        super().__init__(halves, "local" if kind == "typed" else kind, think=think)
        s, self.window = self.s, Mail(box("To"), box("Message", value="hi"), button(label))
        self.window.acts = acts
        self.brain = Brain(self, think)
        tp = pilot.TerpPilot(Driver(self.window), self.brain, lambda what, chosen="": s.approve(what, chosen))
        nothing = lambda *a, **k: None
        s.host = tp.host = Fake(stop=nothing, busy=lambda: False, heard=nothing, noted=nothing, shown=0, doing=lambda t: False, addons={}, around=lambda *a: "", owner=nothing, quick=nothing, log=nothing, push=nothing, say=nothing, know=nothing, approve=s.approve)
        s.desktop = Fake(current=lambda: self.window, describe=lambda w: "", front=None, known=lambda about: self.window)
        tp.reflex, tp.pointed = nothing, lambda g: ""           # nothing on this PC is touched
        self.sounds, self.did = [], []
        s.sounded = self.sounds.append
        s.terppilot = self.terppilot = tp
        s.wake, s.goes_on = None, kind == "typed"
        s.jobs, old = app.outside.Jobs(), s.jobs                # the real line. The work thread still looks into the made-up one, so it is sent on
        old.put((-1, "", [], None))
        self.results = []
        s.push = lambda **m: self.results.append(m) if m.get("t") in ("result", "note") else None

        def say(t, **k):
            s.on_voice("said", dict(text=t, final=not delay))
            if delay:
                threading.Timer(delay, lambda: s.on_voice("said", dict(text=t, final=True))).start()
        s.voice.say, s.voice.hush, s.voice.go_on, s.voice.look = say, lambda *a, **k: False, nothing, nothing

    def settle(self, most=9):
        """Says yes to every card that is still open, the way he would with a click, until nothing is left to do."""
        s, end, still, asked = self.s, time.time() + most, 0, []
        while time.time() < end and still < 6:
            p = s.pending
            if p and not p["done"].is_set():
                asked.append(p["what"])
                s.answer(True, "click", p)
            still = 0 if p or s.active or not s.jobs.empty() or s.going or s.piece[0] else still + 1
            time.sleep(.06)
        return asked


def who_gets_it(path, gap, first, second, think=.25, delay=0):
    kind, _, turns = path.partition("+")
    c = Call((first, second), kind, think, delay=delay)
    if kind == "typed":
        typed, errand = threading.Semaphore(0), c.s.errand
        c.s.errand = lambda *a, **k: (typed.release(), errand(*a, **k))[1]
        threading.Thread(target=c.s.written, args=(first,), daemon=True).start()
        typed.acquire(timeout=20)
        time.sleep(gap)
        threading.Thread(target=c.s.written, args=(second,), daemon=True).start()
        typed.acquire(timeout=20)       # his yes comes after he typed the correction
    else:
        # His yes comes after the correction was heard, however busy this PC is
        name, heard, n = ("turn_here", threading.Event(), [0]) if kind == "local" else ("on_voice", threading.Event(), [0])
        listen, last = getattr(c.s, name), 2 if kind == "local" or turns else 1
        def heard_it(*a, **k):
            try:
                return listen(*a, **k)
            finally:
                n[0] += kind == "local" or a[0] == "handoff"
                if n[0] == last:
                    heard.set()
        setattr(c.s, name, heard_it)
        threading.Thread(target=c.play, args=(gap,), kwargs=dict(turns=bool(turns)), daemon=True).start()
        heard.wait(30)
    c.settle()
    c.s.state = "over"
    return c.window.sent


def one(case):
    path, gap, first, second, right, think, delay = case
    got = who_gets_it(path, gap, first, second, think, delay)
    wrong = [x for x in got if x != right]
    check(not wrong, f"{path:12} {gap:<3} think={think:<4} {'reading ' if delay else ''}{first} | {second} -> {got or 'nobody'}", "WRONG PERSON")
    return path, got, right


def table():
    cases = [(path, gap, FIRST, w, "sam", .25, 0) for path in ("typed", "local", "chatgpt", "chatgpt+turns") for gap in GAPS for w in WORDINGS]
    cases += [(path, gap, a, b, right, .25, 0) for path in ("typed", "local", "chatgpt") for gap in GAPS for a, b, right in KINDS if path == "typed" or a[0] == "S"]
    cases += [(path, gap, FIRST, w, "sam", 2.8, 0) for path in ("typed", "local", "chatgpt", "chatgpt+turns") for gap in (.3, .8, 1.5) for w in WORDINGS[:12]]          # corrected before there is a card
    cases += [("local", gap, FIRST, w, "sam", .25, 2.5) for gap in (.8, 1.5) for w in WORDINGS]                                     # while the question is read out
    with ThreadPoolExecutor(24) as pool:
        got = list(pool.map(one, cases))
    for path in ("typed", "local", "chatgpt", "chatgpt+turns"):
        mine = [(g, r) for p, g, r in got if p == path]
        print(f"{path}: {len(mine)} cases, {sum(any(x != r for x in g) for g, r in mine)} to the wrong one, {sum(g == [r] for g, r in mine)} to the right one, {sum(not g for g, r in mine)} to nobody", flush=True)


def to_agent(order):
    """The planner's step for it, the way it goes to agents.py: what came of it, who got what, and what was asked."""
    from agents_test import made
    m = re.match(r"(?:Oh, )?(?:Tell|Ask) (?:Codex|Claude|OMP|Hermes)(?: to |: | )(.+)", order, re.S | re.I)
    said, text = (re.sub("OMP|Hermes|Claude", "Codex", order), m[1]) if m else (f"Tell Codex to fix the login. {order}", f"fix the login. {order}")
    a, h, apps = made(said=said, yes=True)
    h.goal = h.order = said
    try:
        a.serve(dict(do="agent", act="send", to="Codex", text=text))
        why = ""
    except Exception as e:
        why = str(e)
    return dict(why=why, sent={k: [str(x) for x in v.sent] for k, v in apps.items() if v.sent}, asked=[str(x) for x in getattr(h, "asked", [])])


def beside_job(order, goal="Send this to Alex."):
    """Typed while a job is still being worked out: both are carried out, in their order."""
    c = Call(("a", "b"), "typed", think=.7, acts=lambda g: g == goal)
    threading.Thread(target=c.s.written, args=(goal,), daemon=True).start()
    time.sleep(.3)
    threading.Thread(target=c.s.written, args=(order,), daemon=True).start()
    time.sleep(.2)
    asked = c.settle()
    c.s.state = "over"
    return dict(goals=c.brain.goals, asked=asked, sent=c.window.sent, sounds=[str(x) for x in c.sounds])


def beside_card(order):
    """Typed while a card about something else is open: it stays, and his yes to it still counts."""
    c = Call(("a", "b"), "typed", think=.1, label="Delete", acts=lambda g: g.startswith("Delete"))
    threading.Thread(target=c.s.written, args=("Delete the note for Alex.",), daemon=True).start()
    end = time.time() + 5
    while not c.s.pending and time.time() < end:
        time.sleep(.02)
    p = c.s.pending
    threading.Thread(target=c.s.written, args=(order,), daemon=True).start()
    time.sleep(.4)
    stays = bool(p) and c.s.pending is p and not p["done"].is_set()
    asked = c.settle()
    c.s.state = "over"
    return dict(stays=stays, goals=c.brain.goals, asked=asked, pressed=c.window.sent, sounds=[str(x) for x in c.sounds])


def became():
    agent = {o: to_agent(o) for o in ORDERS}
    with ThreadPoolExecutor(16) as pool:
        return dict(agent=agent, job=dict(zip(ORDERS, pool.map(beside_job, ORDERS))), other_job=dict(zip(ORDERS, pool.map(lambda o: beside_job(o, "Fix the header in the login page and tell Sam."), ORDERS))), card=dict(zip(ORDERS, pool.map(beside_card, ORDERS))))


def orders():
    got = became()
    for o in ORDERS:
        a, j, c = got["agent"][o], got["job"][o], got["card"][o]
        check("name one agent" not in a["why"], f"to an agent: {o}", a)
        check(j["goals"][:1] == ["Send this to Alex."] and j["sent"][:1] == ["alex"], f"while a job runs: {o}", j)
        check(c["stays"] and c["pressed"][:1] == ["alex"], f"while another card is open: {o}", c)
    a = got["agent"]["Tell Codex to make it fast."]
    check(a["sent"] and "make it fast" in str(a["sent"]) and not a["why"], "\"make it fast\" goes out as it is", a)
    from agents_test import made
    for said, to in (("Send this to Fix flaky test. Actually, make that Roblox economy.", "Fix flaky test in Codex"), ("Send this to Fix flaky test, no, Roblox economy.", "Fix flaky test in Codex"), ("Tell the Fix flaky test chat to run the tests. Actually, make that the Roblox economy chat.", "Fix flaky test in Codex"),
                     ("Tell Codex to run the tests. No, Claude.", "Codex"), ("Tell Codex to run the tests, I mean Claude.", "Codex")):
        a, h, apps = made(said=said, yes=True)
        h.goal = h.order = said
        try:
            a.serve(dict(do="agent", act="send", to=to, text="run the tests"))
            why = ""
        except Exception as e:
            why = str(e)
        check("Nothing was sent" in why and not any(v.sent for v in apps.values()), f"not to the first one: {said}", (why, {k: v.sent for k, v in apps.items()}))


def rules():
    for before, said, want in [(FIRST, w, ("Alex", "Sam")) for w in WORDINGS] + [(a, b, True) for a, b, _ in KINDS] + [("Text June.", "Actually, April.", ("June", "April")), ("Tell Codex to check it", "No, Claude", ("Codex", "Claude"))]:
        got = dictate.replaced(before, said)
        check(got and (want is True or got == want), f"{said} replaces something in {before}", got)
    for before in (FIRST, "send this to alex", "Tell Codex to fix the login.", "Fix the header in the login page and tell Sam.", "Write to Alex that I come on Tuesday at 5."):
        for o in ORDERS:
            check(dictate.replaced(before, o) is None, f"{o} replaces nothing in {before}", dictate.replaced(before, o))


def card():
    """What leaves the card open, and what does not. Nothing in the first list approves it either."""
    def after(text, how):
        c = Call(("a", "b"), how)
        threading.Thread(target=c.s.written, args=(FIRST,), daemon=True).start()
        end = time.time() + 5
        while not c.s.pending and time.time() < end:
            time.sleep(.02)
        p, now = c.s.pending, time.perf_counter()
        time.sleep(.1)
        c.s.written(text) if how == "typed" and threading.Thread(target=c.s.written, args=(text,), daemon=True).start() else how != "typed" and c.s.turn_here(text, now + .05, now + .1)
        time.sleep(.2)
        out = p["done"].is_set(), p["yes"]
        c.s.answer(False, "click", p)
        c.s.state = "over"
        return out
    for text in ("Um.", "Mhm.", "Y-yes.", "Yes...", "You sure?", "Who is it to?", "Which one?", "Yes, send it to Alex."):
        got = after(text, "local")
        check(got == (False, False), f"stays open: {text}", got)
    check(after("Yes.", "local") == (True, True), "a clear yes is one")
    c = Call(("a", "b"), "local", think=.8)
    threading.Thread(target=c.s.written, args=(FIRST,), daemon=True).start()
    time.sleep(.3)
    now = time.perf_counter()
    c.s.turn_here("Open the invoice folder.", now, now + .1)
    time.sleep(2)
    check(c.s.pending and not c.s.pending["done"].is_set(), "an order from before the card waits behind it", c.s.pending)
    c.settle()
    check(c.window.sent == ["alex"] and c.brain.goals[1:] == ["Open the invoice folder."], "  and both are carried out", (c.window.sent, c.brain.goals))
    c.s.state = "over"
    for text in ("the other one", "Open Chrome.", "to Sam?", "Delete it.", "and tell him I am late", "not yet"):
        for how in ("local", "typed"):
            check(after(text, how) == (True, False), f"{how}: over with \"{text}\"")


if __name__ == "__main__":
    if sys.argv[1:2] == ["dump"]:
        Path(sys.argv[2]).write_text(json.dumps(became(), indent=1, ensure_ascii=False), "utf-8")
        app.os._exit(0)
    parts = dict(words=rules, card=card, orders=orders, table=table)
    for name in sys.argv[1:] or parts:
        parts[name]()
    print(f"{sum(good)} of {len(good)}", "rightperson: all good" if all(good) else "rightperson: NOT good", flush=True)
    app.os._exit(not all(good))
