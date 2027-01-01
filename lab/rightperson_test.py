"""A message must never reach the wrong person, and an ordinary order is never refused for it.

    python lab/rightperson_test.py              all of it, about four minutes
    python lab/rightperson_test.py words        what counts as "instead of", a second
    python lab/rightperson_test.py table        who gets it: typed, local voice and cloud voice, at five pauses, in every wording
    python lab/rightperson_test.py orders       ordinary orders to agents, while a job runs and while another card is open
    python lab/rightperson_test.py several      more than one request waiting, a correction from the phone, and other languages
    python lab/rightperson_test.py agents       a message that needs no yes, and "no, wait" right behind it
    python lab/rightperson_test.py slow         the same with every step slowed down at random, 320 times
    python lab/rightperson_test.py dump FILE    what became of each ordinary order, to compare two builds

The real Session and TerpPilot with a made-up mail window. No microphone, sound, model, window or network.
"""
import json, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace as Fake
sys.path[:0] = [str(Path(__file__).resolve().parent.parent / "src"), str(Path(__file__).resolve().parent)]
sys.stdout.reconfigure(encoding="utf-8")
import app, effects, mends, pilot, tongue
from injection_test import Page, box, button, Driver
from pauses_test import Call as BaseCall

GAPS = (.3, .8, 1.5, 3.0, 6.0)
VALUES = re.compile(r"(?i)(?<![\w$])(?:alex|sam|tom|\$50|\$60|tuesday|thursday|slack|teams|4|6)(?!\w)")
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
    for before, said, want in [(FIRST, w, ("Alex", "Sam")) for w in WORDINGS] + [(a, b, True) for a, b, _ in KINDS] + [(FIRST, w, ("Alex", "sam")) for w in ("no, sam", "make that sam", "i mean sam", "sorry, to sam", "sam instead")] + [("Text June.", "Actually, April.", ("June", "April")), ("Tell Codex to check it", "No, Claude", ("Codex", "Claude"))]:
        got = mends.replaced(before, said)
        check(got and (want is True or got == want), f"{said} replaces something in {before}", got)
    check(mends.replaced(FIRST, "What time is it in Tokyo? Actually, make that Sam.") == ("Alex", "Sam"), "a correction behind a question counts")
    check(mends.replaced("Send 4 to Alex.", "Send 7 to Bob, no, 5.") is None, "what he mends in the new request is not the old one", mends.replaced("Send 4 to Alex.", "Send 7 to Bob, no, 5."))
    for rest in ("I'm late", "I\u2019m late", "I'll be late", "I've left", "I'd like tea", "I am late", "It's done", "We're here", "Don't wait"):
        got = mends.replaced(f"Tell Anna {rest}", "I meant Hannah"); check(got == ("Anna", "Hannah"), f"only the name is replaced: Tell Anna {rest}", got)
        check(mends.replaced(f"Tell Anna {rest}", "I mean Anna") is None, f"the same name again replaces nothing: Tell Anna {rest}", mends.replaced(f"Tell Anna {rest}", "I mean Anna"))
    for name in ("Anna Smith", "Conan O'Brien", "Dr. Ada D'Angelo", "Mary-Jane O'Neil"):
        got = mends.replaced(f"Tell {name} I'm late", "I meant Hannah"); check(got == (name, "Hannah"), f"a name of several words stays whole: {name}", got)
    for before in (FIRST, "send this to alex", "Tell Codex to fix the login.", "Fix the header in the login page and tell Sam.", "Write to Alex that I come on Tuesday at 5."):
        for o in ORDERS:
            check(mends.replaced(before, o) is None, f"{o} replaces nothing in {before}", mends.replaced(before, o))


TONGUES = dict(          # what he asks for, how he corrects it, what replaces a day or an amount, "the other one", and what replaces nothing
    de=("Schick das an Alex.", ["Nein, an Sam.", "Ich meinte Sam.", "Eigentlich an Sam.", "Mach daraus Sam.", "Warte, Sam.", "Quatsch, an Sam.", "Nicht an Alex, sondern an Sam.", "Lieber an Sam.", "Sam stattdessen.", "nein, an sam", "Ändere das auf Sam."],
        [("Schick Alex 50 Euro.", "Nein, 60 Euro."), ("Schick das am Dienstag an Alex.", "Nein, Donnerstag.")], ["der andere", "nicht ihn"], ["Mach es schnell.", "Mach es kürzer.", "Nein, danke.", "Eigentlich, öffne Spotify.", "Ändere es auf blau.", "Warte, wie spät ist es?", "Sag Codex, er soll die Tests starten.", "Keine Eile."]),
    es=("Envía esto a Alex.", ["No, a Sam.", "Quise decir Sam.", "Mejor a Sam.", "Perdón, a Sam.", "Cámbialo a Sam.", "Espera, a Sam.", "No a Alex, sino a Sam.", "En realidad, a Sam.", "A Sam en su lugar.", "no, a sam"],
        [("Envía 50 euros a Alex.", "No, 60 euros."), ("Envía esto a Alex el martes.", "No, el jueves.")], ["al otro", "a otra persona"], ["Hazlo rápido.", "Hazlo más corto.", "No, gracias.", "En realidad, abre Spotify.", "Cámbialo a azul.", "Dile a Codex que ejecute las pruebas.", "Sin prisa."]),
    fr=("Envoie ça à Alex.", ["Non, à Sam.", "Je voulais dire Sam.", "Plutôt à Sam.", "Pardon, à Sam.", "Attends, à Sam.", "En fait, à Sam.", "Pas à Alex, à Sam.", "À Sam plutôt.", "Mets plutôt Sam.", "non, à sam"],
        [("Envoie 50 euros à Alex.", "Non, 60 euros."), ("Envoie ça à Alex mardi.", "Non, jeudi.")], ["à l'autre", "pas lui"], ["Fais-le vite.", "Plus court.", "Non, merci.", "En fait, ouvre Spotify.", "Change ça en bleu.", "Dis à Codex de lancer les tests.", "Pas pressé."]),
    pt=("Envia isso para o Alex.", ["Não, para o Sam.", "Quis dizer Sam.", "Na verdade, para o Sam.", "Desculpa, para o Sam.", "Espera, para o Sam.", "Muda isso para Sam.", "Não para o Alex, mas para o Sam.", "não, para o sam"],
        [("Envia 50 euros para o Alex.", "Não, 60 euros."), ("Envia isso para o Alex na terça.", "Não, quinta.")], ["para o outro", "para outra pessoa"], ["Faz isso rápido.", "Mais curto.", "Não, obrigado.", "Na verdade, abre o Spotify.", "Muda isso para azul.", "Diz ao Codex para correr os testes.", "Sem pressa."]),
    it=("Invia questo a Alex.", ["No, a Sam.", "Volevo dire Sam.", "Anzi, a Sam.", "Scusa, a Sam.", "Aspetta, a Sam.", "Cambialo in Sam.", "Non a Alex, ma a Sam.", "A Sam invece.", "no, a sam"],
        [("Invia 50 euro a Alex.", "No, 60 euro."), ("Invia questo a Alex martedì.", "No, giovedì.")], ["l'altro", "a qualcun altro"], ["Fallo veloce.", "Più corto.", "No, grazie.", "In realtà, apri Spotify.", "Cambialo in blu.", "Di' a Codex di lanciare i test.", "Senza fretta."]))


def other_tongues():
    was = tongue.code
    for tongue.code, (first, ways, pairs, points, ordinary) in TONGUES.items():
        for a, b in [(first, w) for w in ways] + pairs:
            check(mends.replaced(a, b), f"{tongue.code}: {b} replaces something in {a}")
        for x in points:
            check(mends.which(x, [first]) == mends.ASK, f"{tongue.code}: {x}: he is asked", mends.which(x, [first]))
        for x in ordinary:
            check(mends.which(x, [first]) is None, f"{tongue.code}: {x} replaces nothing", mends.replaced(first, x))
        def play(x):
            path, (gap, think), way = x
            got = who_gets_it(path, gap, first, way, think)
            check("alex" not in got, f"{tongue.code} {path} {gap} think={think}: {first} | {way} -> {got or 'nobody'}", "WRONG PERSON")
        with ThreadPoolExecutor(20) as pool:
            list(pool.map(play, [(path, when, way) for path in ("typed", "local", "chatgpt") for when in ((.3, .25), (1.5, .25), (.8, 2.2)) for way in ways[:4]]))
    tongue.code = was


def line_up(requests, said, think=1.2, how="typed"):
    c = Call(("a", "b"), "typed", think)
    for x in requests:
        threading.Thread(target=c.s.written, args=(x,), daemon=True).start()
        until(lambda: x in [j[1] for j in list(c.s.jobs.queue)] or c.s.active == x)
    c.s.written(said) if how == "wait" else threading.Thread(target=c.s.written, args=(said,), daemon=True).start()
    time.sleep(.2)
    asked = c.settle(14)
    c.s.state = "over"
    return c, asked


def until(what, most=5):
    end = time.time() + most
    while time.time() < end and not what():
        time.sleep(.01)
    return what()


def several():
    for requests, said, want in (
            (["Send this to Alex.", "Open the calculator."], "actually, make that Sam.", ["sam"]), (["Send this to Alex.", "Send 4 to Sam."], "Make that 6.", ["alex", "6"]),
            (["Send this to Tom.", "Send this to Alex."], "no, Sam.", ["tom", "sam"]), (["Send this in Slack.", "Send this to Alex."], "Actually, make that Teams.", ["alex", "teams"]),
            (["Send this on Tuesday.", "Send this to Alex."], "No, Thursday.", ["alex", "thursday"]), (["Send this to Tom.", "Send this to Alex."], "the other one", []), (["Send this to Alex."], "not him", []), (["Send this to Alex."], "no, sam", ["sam"])):
        c, asked = line_up(requests, said)
        questions = [m for m in c.results if m.get("status") == "ask"]
        check(c.window.sent == want and len(questions) == (not want), f"{' + '.join(requests)} | {said} -> {c.window.sent or 'nobody'}", (want, questions, c.brain.goals))
    c, _ = line_up(["Send this to Tom.", "Send this to Alex."], "the other one")
    q = [m["text"] for m in c.results if m.get("status") == "ask"]
    check(len(q) == 1 and "Tom" in q[0] and "Alex" in q[0], "  asked once, and both are named", q)
    # the card in front of him is about one, and behind it waits another
    c = Call(("a", "b"), "typed")
    for x in ("Send this to Alex.", "Send this to Tom."):
        threading.Thread(target=c.s.written, args=(x,), daemon=True).start()
        time.sleep(.05)
    until(lambda: c.s.pending)
    threading.Thread(target=c.s.written, args=("make that Sam.",), daemon=True).start()
    time.sleep(.3)
    c.settle()
    c.s.state = "over"
    check(not c.window.sent and sum(m.get("status") == "ask" for m in c.results) == 1, "a card for one and another behind it: neither goes, and he is asked", (c.window.sent, c.results))
    # on a slow PC the service's words for the request come after this PC's ears have the correction
    c = Call(("a", "b"), "chatgpt", think=.6)
    now = time.perf_counter()
    c.s.here(FIRST, now - 1, now)
    c.s.on_voice("heard", dict(text=FIRST, final=False))
    time.sleep(.3)
    now = c.s.heard_from = c.s.ear = time.perf_counter()
    c.s.here("actually, make that Sam.", now - .2, now)
    c.s.on_voice("handoff", dict(id="x", text=FIRST, talk=[], at=0))
    until(lambda: c.s.pending)
    p = c.s.pending
    p and c.s.answer(True, "click", p)
    time.sleep(.5)
    check(p and "alex" not in c.window.sent, "the ears had the correction before the service had the request", (p, c.window.sent))
    c.s.state = "over"
    phone()
    other_tongues()


def slowed(seed):
    """A slow PC: every hand his words and the card pass through takes up to .35 s longer, each time another. He says yes the moment the card is there, but never before he has corrected himself."""
    import random
    dice = random.Random(seed)
    kind, gap = ("local", "local", "chatgpt", "typed")[seed % 4], dice.choice((0, .05, .15, .3, .5, .8, 1.2))
    first, second = (("Schick das an Alex.", "Nein, an Sam."), ("Send this to Alex.", "actually, make that Sam."), ("Send this to Alex.", "I mean Sam."), ("Send this to Alex.", "no, Sam."))[dice.randrange(4)]
    c = Call(("a", "b"), kind, think=dice.choice((.05, .25, .6)))
    s, spoken = c.s, threading.Event()
    for name in ("called_off", "moded", "settled", "later", "turn_over", "deliver_turn", "takes_back", "went_on", "heard_already", "overtaken", "steer", "beside", "in_line", "push", "ask_him", "yes_stands", "taken_back", "call_off", "goes"):
        if not hasattr(s, name) or dice.random() < .45:
            continue
        def slow(f=getattr(s, name), before=dice.random() * .35, after=dice.random() * .35 * (dice.random() < .5)):
            def g(*a, **k):
                time.sleep(before)
                got = f(*a, **k)
                time.sleep(after)
                return got
            return g
        setattr(s, name, slow())
    import queue
    lines = dict(ears=queue.Queue(), service=queue.Queue())         # each of the two listeners hands over one thing after the other
    def hands_over(line):
        while True:
            f = line.get()
            f()
    for line in lines.values():
        threading.Thread(target=hands_over, args=(line,), daemon=True).start()
    def say(text, a, b, heard=lambda: None):
        if kind == "typed":
            threading.Thread(target=s.written, args=(text,), daemon=True).start()
            time.sleep(.002)
            heard()
        else:
            lines["ears"].put(lambda: (heard(), (s.turn_here if kind == "local" else s.here)(text, a, b)))
    service = lambda *a: lines["service"].put(lambda: s.on_voice(*a))
    def hand(text):
        if kind == "chatgpt":
            time.sleep(dice.random() * .3)
            service("handoff", dict(id="x", text=text, talk=[], at=0))
    def talks():
        now = s.heard_from = time.perf_counter()
        say(first, now - 1, now)
        if kind == "chatgpt":
            service("heard", dict(text=first, final=False))
            hand(first)
        time.sleep(gap)
        s.heard_from = time.perf_counter()
        s.ears.talking = kind != "typed"
        time.sleep(.1)
        now = time.perf_counter()
        say(second, now - .1, now, spoken.set)
        time.sleep(.005)
        s.ears.talking = False
        if kind == "chatgpt":
            service("heard", dict(text=f"{first} {second}", final=False))
            hand(f"{first} {second}")
    threading.Thread(target=talks, daemon=True).start()
    spoken.wait(20)
    time.sleep(.003)
    end, still = time.time() + 14, 0
    while time.time() < end and still < 40:
        p = s.pending
        if p and not p["done"].is_set():
            s.answer(True, "click", p)
        still = 0 if p or s.active or not s.jobs.empty() or s.piece[0] or s.__dict__.get("looked_at") else still + 1
        time.sleep(.02)
    s.state = "over"
    return seed, kind, gap, second, c.window.sent


def held_up():
    """Typed, and the first of the two needs almost three seconds until it is in line."""
    c, calls = Call(("a", "b"), "typed", .25), []
    s = c.s
    moded = s.moded
    def late(*a, **k):
        calls.append(1)
        if len(calls) == 1:
            time.sleep(2.8)
        return moded(*a, **k)
    s.moded = late
    threading.Thread(target=s.written, args=("Send this to Alex.",), daemon=True).start()
    until(lambda: calls)
    threading.Thread(target=s.written, args=("no, Sam.",), daemon=True).start()
    end = time.perf_counter() + 9
    while time.perf_counter() < end:
        if s.pending and not s.pending["done"].is_set():
            s.answer(True, "click")
        time.sleep(.02)
    s.state = "over"
    check(c.window.sent == ["sam"], "a correction waits for a request that is held up on its way", c.window.sent)


def slow(seeds=range(320)):
    was, tongue.code = tongue.code, "de"        # English counts in every language
    held_up()
    with ThreadPoolExecutor(24) as pool:
        got = list(pool.map(slowed, seeds))
    tongue.code = was
    wrong = [x for x in got if "alex" in x[4]]
    check(not wrong, f"{len(got)} runs with every hand slowed down: {len(wrong)} to the wrong one, {sum(x[4] == ['sam'] for x in got)} to the right one", wrong[:12])


def phone():
    """From his phone, with the real session and the real desk behind the door."""
    import native, phonedesk
    native.locked = lambda: False
    def play(first, second, wait, think=.25):
        c = Call(("a", "b"), "typed", think)
        c.s.Errand = app.Errand
        c.s.trying = c.s.trying or ""
        desk, got = phonedesk.Desk(c.s, Fake(phones=None)), []
        jobs = [Fake(text=x, halted=False) for x in (first, second)]
        one = threading.Thread(target=lambda: got.append(desk.ask(first, "Phone", jobs[0])), daemon=True)
        one.start()
        wait(c)
        changes = desk.changes(jobs[0], second)
        if changes:                             # as phones.asks does it
            jobs[0].halted = True
            desk.stop(jobs[0])
            one.join(10)
            threading.Thread(target=lambda: got.append(desk.ask(second, "Phone", jobs[1])), daemon=True).start()
            until(lambda: desk.back)
        time.sleep(.2)
        c.settle()
        c.s.state = "over"
        return changes, c.window.sent
    card = lambda c: until(lambda: c.s.pending)
    for name, wait, think in (("before there is a card", lambda c: until(lambda: c.s.active), 1.5), ("with the card open", card, .25)):
        for second in ("actually, make that Sam.", "no, sam", "I mean Sam."):
            got = play("Send this to Alex.", second, wait, think)
            check(got == (True, ["sam"]), f"from the phone, {name}: {second}", got)
    got = play("Send this to Alex.", "the other one", card)
    check(got[0] and not got[1], "from the phone: the other one", got)
    for second in ("Make it louder.", "Open Chrome."):
        got = play("Send this to Alex.", second, lambda c: until(lambda: c.s.active), 1.5)
        check(got == (False, ["alex"]), f"from the phone, still one at a time: {second}", got)


def agents():
    """The moment before a message goes out that needs no yes."""
    took = {}
    for name, sure, words_, begins, lasts, says, goes in (
            ("an ordinary message", None, "Hey Hermes, run the tests.", None, 0, "", True), ("sure that he is done", .9, "Hey Hermes, run the tests.", None, 0, "", True), ("a soft end, and quiet", .4, "Hey Hermes, run the tests.", None, 0, "", True),
            ("no, wait", .4, "Hey Hermes, send this to Alex.", .3, .5, "no, wait, to Sam.", False), ("no, Sam", None, "Hey Hermes, send this to Alex.", 0, .6, "no, Sam.", False), ("to Sam instead", None, "Hey Hermes, send this to Alex.", 0, .6, "To Sam instead.", False),
            ("no, wait, read nine seconds late", None, "Hey Hermes, send this to Alex.", 0, 9, "no, wait, to Sam.", False), ("no, wait, late", .4, "Hey Hermes, send this to Alex.", .45, .5, "no, wait.", False), ("something else", None, "Hey Hermes, run the tests.", 0, .6, "And the weather is nice.", True), ("only a noise", None, "Hey Hermes, run the tests.", 0, .4, "", True)):
        c = Call(("a", "b"), "local")
        s, now = c.s, time.perf_counter()
        s.active, s.job, s.asked, s.piece, s.ears.sure = words_, (1, words_, [], "local-final"), (now, now), ("", 0.0), sure
        def talk(s=s, begins=begins, lasts=lasts, says=says):
            time.sleep(begins)
            s.ears.talking, s.ears.since = True, time.perf_counter()
            time.sleep(lasts)
            s.piece = (says, time.perf_counter()) if says else s.piece
            s.ears.talking = False
        if lasts > 8:                           # on a busy PC: he was done at once, and it was read much later
            s.ears.hears_now = lambda: (s.ears.talking, now + 1)
        if begins is not None:
            s.ears.talking = begins == 0
            threading.Thread(target=talk, daemon=True).start()
        start = time.perf_counter()
        got = s.said_all(lambda: False)
        took[name] = time.perf_counter() - start
        check(got == goes, f"{name}: {'goes out' if goes else 'is held'} after {1000 * took[name]:.0f} ms", got)
        s.state = "over"
    for says, stands in ("no, wait, to Sam.", False), ("And the weather is nice.", True):         # he clicks yes, and what he said before that is read later
        c = Call(("a", "b"), "local")
        s, now = c.s, time.perf_counter()
        s.active, s.job, s.asked, s.piece, s.ears.talking = "Send this to Alex.", (1, "Send this to Alex.", [], "local-final"), (now, now), ("", 0.0), True
        s.ears.hears_now = lambda: (s.ears.talking, now + .2)
        def read(s=s, says=says):
            s.piece, s.ears.talking = (says, time.perf_counter()), False
        threading.Timer(2, read).start()
        got = s.yes_stands(dict(job=True, how="click", what="Send the message", who="", card=dict(does=effects.DOES["send"])))
        check(got == stands, f"yes with a click, and {says!r} before it is read 2 s later: {'it goes out' if stands else 'it is held'}", got)
        s.state = "over"
    check(took["an ordinary message"] < .02 and took["sure that he is done"] < .02, "an ordinary message is not held up", took)
    check(took["a soft end, and quiet"] < .7, "a soft end costs less than .7 s", took)
    from agents_test import made
    for goes in (True, False):
        a, h, apps = made(said="Tell Codex to run the tests.", yes=True)
        h.goal = h.order = h.said
        h.said_all = lambda gone: goes
        try:
            a.serve(dict(do="agent", act="send", to="Codex", text="run the tests"))
        except Exception as e:
            why = str(e)
        check(bool(apps["codex"].sent) == goes and (goes or "not sent" in why), f"agents.py asks before it hands the message over: {goes}")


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
    for text in ("Um.", "Mhm.", "Y-yes.", "Yes...", "You sure?", "Who is it to?", "Which one?", "Yes, send it to Alex.", "Yes, delete it."):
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
    for kind in ("local", "chatgpt"):           # heard, but not passed on yet, when the card comes up, and his yes is there at once
        for text in ("Actually, make that Sam.", "I mean Sam.", "no, Sam", "not him"):
            c = Call(("a", "b"), kind, think=.7)
            threading.Thread(target=c.s.written, args=(FIRST,), daemon=True).start()
            until(lambda: c.brain.goals)
            c.s.later = lambda wait: None       # his turn does not close before the card is there
            time.sleep(.3)
            now = c.s.heard_from = time.perf_counter()
            (c.s.turn_here if kind == "local" else c.s.here)(text, now - .3, now)
            until(lambda: c.s.pending)
            p = c.s.pending
            time.sleep(.02)
            c.s.answer(True, "click", p)
            time.sleep(.4)
            check("alex" not in c.window.sent, f"{kind}: {text} was heard just before the card came up", c.window.sent)
            c.s.state = "over"
    c = Call(("a", "b"), "local")
    threading.Thread(target=c.s.written, args=(FIRST,), daemon=True).start()
    until(lambda: c.s.pending)
    now = time.perf_counter()
    c.s.turn_here("What time is it in Tokyo? Actually, make that Sam.", now - .3, now)
    p = c.s.pending
    check(not p or p["done"].is_set() and not p["yes"], "begun before the card came up, with the correction at its end: over", p)
    c.s.state = "over"
    for text in ("the other one", "Open Chrome.", "to Sam?", "Delete it.", "Delete that and send it to Sam.", "Yes, delete that and send it to Sam.", "and tell him I am late", "not yet"):
        for how in ("local", "typed"):
            check(after(text, how) == (True, False), f"{how}: over with \"{text}\"")


if __name__ == "__main__":
    if sys.argv[1:2] == ["dump"]:
        Path(sys.argv[2]).write_text(json.dumps(became(), indent=1, ensure_ascii=False), "utf-8")
        app.os._exit(0)
    parts = dict(words=rules, card=card, orders=orders, several=several, agents=agents, slow=slow, table=table)
    for name in sys.argv[1:] or parts:
        parts[name]()
    print(f"{sum(good)} of {len(good)}", "rightperson: all good" if all(good) else "rightperson: NOT good", flush=True)
    app.os._exit(not all(good))
