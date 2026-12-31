"""Which one? "Cancel the timer" with two of them running gets one short question that names both, and his answer ends that one. Nothing he says about them ends without a word.

Typed and spoken through the real session, the real parts and the real timers. No window, no sound, no account; where a model would be asked, the line says so.
    python lab/whichtimer_test.py [show]
"""
from here import LAB, ROOT
import os, shutil, sys, time
os.environ["TERPPILOT_LAB"] = f"which-{os.getpid()}"       # files of its own, also when two of these run
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
if sys.platform != "win32":
    import native
    native.k.GetUserDefaultUILanguage = lambda: 0x409
from types import SimpleNamespace as Fake
import alarms_test as A
import habits, host, injection_test as I, reflex, undo, words
from pilot import TerpPilot
SHOW, bad, count = "show" in sys.argv, [], [0, 0]
MODEL = "(the model is asked)"


class Mind(I.Brain):
    """It is only written down that it was asked."""
    def ask(self, text, on_text=None, picture=None):
        self.asked = True
        on_text('{"do":"answer","say":"%s"}\n' % MODEL)


class World:
    """One PC of his. rows: what runs, as (name, minutes) for a timer, or a step for an alarm or a reminder."""
    def __init__(self, *rows, how="typed", yes=True):
        self.how, self.said, self.cards, self.did = how, [], [], []
        s = self.s = A.session("which", live=how != "typed", alone=how == "alone")
        s.speak = self.said.append if how != "typed" else lambda *a, **k: None         # without a call nobody hears it
        s.push = lambda **m: (s.pushed.append(m), m.get("t") in ("note", "result", "rung") and m.get("text") and self.said.append(m["text"]))
        s.voice.know = lambda t: None
        s.memory, s.ringing = None, False
        for row in rows:
            s.timers.set(row) if isinstance(row, dict) else s.timers.add(60 * row[1], row[0])
        self.page = I.Page()
        L = self.L = s.terppilot = TerpPilot(I.Driver(self.page), Mind([]), self.approve)
        self.yes, L.past = yes, undo.Past()
        L.roll.on = False
        L.services = dict(pc=lambda step, _: self.did.append(step["act"]), timer=lambda step, window: s.timer(step, window))
        s.desktop = Fake(current=lambda: self.page)
        h = self.h = host.Host.__new__(host.Host)
        h.__dict__.update(s=s, addons={}, seen={}, lately=[], hummed="", asked="", minds={}, data=A.HOME / "which", push=lambda **k: None, log=lambda *a, **k: None, desktop=s.desktop)
        h.data.mkdir(parents=True, exist_ok=True); (h.data / "habits.json").unlink(missing_ok=True)
        reflex.EXTRA[:] = [h.shaped]; s.host = L.host = h
        part = self.part = habits.Habits(Fake(data=h.data, said="", desktop=None, push=lambda **k: None, log=lambda *a, **k: None, approve=self.approve, timers=s.timers, terppilot=L, say=self.said.append, s=s, order="", by_phone=False))
        h.addons["habits"] = part
        s.errand = lambda text, *a, **k: self.job(text)
        s.quiet_left = lambda *a: 0
        self.desk = Fake(describe=lambda w: "", current=lambda: self.page, go=lambda *a: self.page, tab=lambda *a: self.page, open=lambda a: self.page, view=lambda *a: self.page, windows=lambda: [], rolling=lambda: False)

    def approve(self, what, item="", **k):
        self.cards.append(what)
        return self.yes

    def job(self, text):
        self.part.host.said = self.part.host.asked = text
        r = self.L.run(text, self.page, 4, self.desk, tuple(f"{who}: {t}" for who, t in self.s.recent))
        self.s.recent = (self.s.recent + [("user", text), ("assistant", r["say"])])[-8:]
        self.s.saying = r["say"]
        self.said.append(r["say"])
        return r

    def __call__(self, text):
        """He says it. Gives all he hears of it."""
        self.said.clear()
        if self.how == "typed":
            self.s.written(text)
        else:
            now = time.perf_counter()
            self.s.turn = [*self.s.turn, *words.clean(text)]              # the voice service writes his words down as well
            self.s.takes_turn(text, now, now) if self.how == "alone" else self.s.here(text, now, now)
            if self.how == "call" and self.s.jobs.empty() and not self.said:
                self.s.sort_out(dict(text=text, talk=[]))          # what this PC's ears leave to the voice service, that passes on
            end = time.time() + 3
            while self.s.jobs.empty() and not self.said and time.time() < end:
                time.sleep(.02)
            while not self.s.jobs.empty():
                self.job(self.s.jobs.get_nowait()[1])
        if SHOW:
            print(f"    {self.how:6} {text!r} -> {self.said}  left {self.left}", flush=True)
        return " ".join(map(str, self.said))

    left = property(lambda self: sorted(t["what"] for t in self.s.timers.all))

    def close(self):
        self.part.close(); self.s.timers.close()


def ring(s):
    s.timers.add(1, "pasta"); A.until(lambda: s.timers.ringing, 5); time.sleep(.05)


def check(name, good, got=""):
    count[0] += bool(good); count[1] += 1
    if not good: bad.append(name)
    if SHOW or not good: print("PASS" if good else "FAIL", name, "" if good else got, flush=True)


TEA, LONG = ("tea", 5), (None, 20)
SEVEN, NINE = dict(at="07:00", alarm=True), dict(at="09:00", alarm=True)
MOM, PILLS = {"at": "18:00", "for": "to call mom"}, {"at": "09:00", "days": "daily", "for": "to take the pills"}
ASKED = [      # what runs, what he says, what the question has to name
    ([TEA, LONG], "cancel the timer", ("tea", "20")), ([TEA, LONG], "stop the timer", ("tea", "20")), ([TEA, LONG], "please cancel my timer", ("tea", "20")), ([TEA, ("rice", 9)], "turn off the timer", ("tea", "rice")),
    ([TEA, LONG], "kill the timer", ("tea", "20")), ([SEVEN, NINE], "cancel my alarm", ("7", "9")), ([SEVEN, NINE], "turn the alarm off", ("7", "9")), ([MOM, PILLS], "delete the reminder", ("mom", "pills"))]
ANSWERS = [    # to the tea one or the 20-minute one: what is left then
    ("the tea one", ["Timer"]), ("tea", ["Timer"]), ("the 20 minute one", ["tea"]), ("the twenty minute one", ["tea"]), ("both", []), ("both of them", []), ("all of them", []), ("the first one", ["Timer"]), ("the second one", ["tea"]),
    ("the other one", ["Timer", "tea"]), ("neither", ["Timer", "tea"]), ("never mind", ["Timer", "tea"])]


PAIRS = [      # he names the first, the model ends the second; and what he calls the first
    ("water the plants", "water the garden", "the plants"), ("call mom", "call tom", "mom"), ("take the pills", "take the trash out", "the pills"), ("pay the rent", "pay the phone bill", "the rent"),
    ("feed the cat", "feed the dog", "the cat"), ("email Sam the invoice", "email Sara the invoice", "sam"), ("back up the photos", "back up the videos", "the photos"), ("stretch my legs", "stretch my back", "my legs"),
    ("check the oven", "check the washing machine", "the oven"), ("write the weekly report", "write the monthly report", "the weekly one")]


class Scripted(I.Brain):
    """It writes the steps it was given, once."""
    def ask(self, *a, **k):
        self.wrote = getattr(self, "wrote", 0) + 1
        return super().ask(*a, **k)


def wrongly(first, second, kind, said, target):
    """He says this about the first, and the model ends target. Gives the world after it, and what he heard."""
    rows = [{"at": "18:00", "for": "to " + first}, {"at": "19:00", "for": "to " + second}] if kind in ("reminder", "timer") else []
    w = World(*rows); p = w.part; p.put = lambda *a: None
    names = [first, second]
    if kind == "schedule":
        p.state["schedules"][:] = [dict(id=n + 1, request=x, next=time.time() + 9e4 + n) for n, x in enumerate(names)]
    if kind == "watcher":
        p.state["watchers"][:] = [dict(id=n + 1, what=x, kind="shows") for n, x in enumerate(names)]
    if kind == "routine":
        p.change({n: dict(steps=["open the mail"]) for n in names})
    step = dict(timer=dict(do="timer", cancel=target), reminder=dict(do="habit", act="timers", cancel=target), schedule=dict(do="habit", act="unschedule", what=target), watcher=dict(do="habit", act="unwatch", what=target), routine=dict(do="habit", act="delete", name=target))[kind]
    w.L.brain = Scripted([step])
    p.quick = lambda text, window=None, own=p.quick: own(text, window) if w.L.brain.steps == [] else None        # no short way took it: the model was asked
    w.stands = lambda: [x.removeprefix("to ") for x in (sorted(p.state["routines"]) if kind == "routine" else w.left if kind in ("reminder", "timer") else [x.get("request") or x["what"] for x in p.state[kind + "s"]])]
    got = w(said)
    return w, got


def same_one():
    say = dict(timer="cancel the reminder for {}", reminder="cancel the reminder for {}", schedule="take {} off the schedule", watcher="stop watching for {}", routine="delete the routine {}")
    for kind, words_ in say.items():
        for first, second, short in PAIRS:
            for said in (words_.format(first), words_.format(short)):
                w, got = wrongly(first, second, kind, said, second)
                check(f"{kind}: {said!r}, and the model ends {second!r}: both stay, and he is asked about both", sorted(w.stands()) == sorted([first, second]) and not w.cards and got.count("?") == 1 and all(x.replace("my ", "your ") in got.replace("my ", "your ") for x in (first, second)), (got, w.stands(), w.cards))
                got = w(short); check(f"{kind}: his answer {short!r} ends the right one", w.stands() == [second], (got, w.stands(), w.cards)); w.close()
                w, got = wrongly(first, second, kind, said, first)
                check(f"{kind}: {said!r} rightly read: ended without that question", w.stands() == [second] and "?" not in got, (got, w.stands())); w.close()
    for said, target in (("cancel the reminder at seven", "call mom"), ("cancel the 6 pm reminder", "call tom")):
        w, got = wrongly("call mom", "call tom", "reminder", said, target); check(f"by its time: {said!r} is not {target!r}", len(w.stands()) == 2 and "?" in got, (got, w.stands())); w.close()
    w, got = wrongly("call mom", "call tom", "reminder", "cancel the reminder at seven", "call tom"); check("by its time, rightly read", w.stands() == ["call mom"], (got, w.stands())); w.close()
    for target, stays in (("call mom", 1), ("call tom", 2)):
        w = World(*[{"at": "18:00", "for": "to call mom"}, {"at": "19:00", "for": "to call tom"}]); w.s.recent = [("user", "when is my reminder to call mom"), ("assistant", "It rings at 6 PM.")]
        w.L.brain = Scripted([dict(do="habit", act="timers", cancel=target)]); w.part.quick = lambda *a, **k: None; got = w("okay cancel that reminder")
        check(f"'that reminder', right after mom was named, and the model ends {target!r}", len(w.left) == stays and ("?" in got) == (stays == 2), (got, w.left)); w.close()


def read_out():
    """"Stop reading out messages from Sam" ends that one, by the short way and when the model writes it, and never Sara's."""
    sam, sara = "a message from Sam", "a message from Sara"
    for names in ((sam,), (sam, sara)):
        for said in ("Stop reading out messages from Sam", "stop reading me messages from Sam", "stop reading out Sam's messages", "don't read me messages from Sam anymore"):
            for how, target in (("typed", ""), ("call", ""), ("alone", ""), ("typed", sam), ("typed", sara)):
                if target and target not in names or not target and "don't" in said:
                    continue
                w = World(how=how); w.part.put = lambda *a: None; w.part.state["watchers"][:] = [dict(id=n + 1, what=x, kind="writes") for n, x in enumerate(names)]
                if target:
                    w.L.brain = Scripted([dict(do="habit", act="unwatch", what=target)]); w.part.quick = lambda *a, **k: None
                got = w(said); left = [x["what"] for x in w.part.state["watchers"]]
                check(f"{how}: {said!r}, {len(names)} of them, the model ends {target or 'nothing'!r}", left == list(names) and got.count("?") == 1 if target == sara else left == [x for x in names if x != sam] and "?" not in got, (got, left)); w.close()


def tongues():
    """In the other languages: the sentences of alltongues.toml, that name a timer or none. The names are held against his words there as well, also when only one is set."""
    import tomllib, tongue, unasked
    said = tomllib.loads((A.Path(LAB) / "alltongues.toml").read_text("utf-8"))
    jump, pasta, slow = ("jump test", ""), ("pasta", ""), []
    for c in said:
        if c == "en":
            continue
        tongue.use(c)
        for k, name in (("cancel_timer", "Timer"), ("cancel_alarm", "Alarm")):
            for x in said[c]["ends"].get(k, ()):
                check(f"{c}: {x!r} with one of them: no question", not unasked.surely(0, [(name, "7 am 7")], "timer", x))
        for x in said[c]["ends"].get("cancel_timer_named", ()):
            check(f"{c}: {x!r}: the one he names, no question", not unasked.surely(0, [jump], "timer", x) and not unasked.surely(0, [jump, pasta], "timer", x))
            check(f"{c}: {x!r}, and the step says pasta: both are named", unasked.surely(1, [jump, pasta], "timer", x) == [0, 1])
            unasked.surely(0, [pasta], "timer", x) or slow.append(x)
    check("and only pasta is set: asked, but for three sentences where the name stands apart from the ending", len(slow) <= 3, slow)
    for c, x, yes in (("de", "Stopp den Timer Tee", "Ja"), ("es", "Cancela el temporizador del arroz", "S\u00ed"), ("fr", "Annule le minuteur du riz", "Oui")):
        tongue.use(c)
        for rows, target in (([("Pasta", 5)], "Pasta"), ([("Pasta", 5), ("Salat", 9)], "Pasta")):
            for step in (dict(do="habit", act="timers", cancel=target), dict(do="timer", cancel=target)):
                w = World(*rows); w.L.brain = Scripted([step]); own = w.part.quick; w.part.quick = lambda *a, **k: None
                got = w(x); check(f"{c}: {x!r} with {len(rows)} others: nothing ends, and he is asked by name", len(w.left) == len(rows) and got.count("?") == 1 and all(n in got for n, _ in rows) and not w.cards, (got, w.left, w.cards))
                w.part.quick = own
                if len(rows) == 1:
                    got = w(yes); check(f"{c}: and his {yes!r} ends it", not w.left, (got, w.left))
                else:
                    got = w("Salat"); check(f"{c}: and the name alone ends that one", w.left == ["Pasta"], (got, w.left))
                w.close()
    tongue.use("en")


def corrections():
    for text in ("Make that timer 35 minutes", "Make this timer 35 minutes", "Make my timer thirty five minutes",
                 "Make the timer 35 minutes", "Change the timer to 35 minutes", "Change my timer to thirty five minutes",
                 "Reset my timer to 35 minutes", "Set that timer for 35 minutes", "Set the timer to 35 minutes",
                 "Actually, make it 35 minutes", "Make that thirty five minutes", "No, 35 minutes", "No wait, 35 minutes",
                 "Actually 35 minutes", "Make it 35 minutes instead", "Please make that timer 35 minutes",
                 "Change that timer to 35 minutes", "Reset the timer for 35 minutes", "Adjust this timer to 35 minutes",
                 "Make the 20 minute timer 35 minutes", "Change the 20-minute timer to 35 minutes"):
        w = World(LONG)
        w.L.brain = Scripted([dict(do="timer", minutes=35)])
        old, = w.s.timers.list
        got = w(text)
        check(text, old not in w.s.timers.all and [(t["what"], t.get("long"), round((t["at"] - time.time()) / 60)) for t in w.s.timers.all] == [("Timer", 2100, 35)], (got, w.s.timers.all))
        w.close()
    for text in ("Make the tea timer 10 minutes", "Change my tea timer to ten minutes", "Reset the tea timer for ten minutes",
                 "Change the timer for tea to 10 minutes", "Set that tea timer to 10 minutes", "Make my tea timer ten minutes",
                 "Change the five minute timer to 10 minutes", "Change the timer called tea to ten minutes"):
        w = World(TEA, LONG, SEVEN, MOM)
        old = w.s.timers.all
        got = w(text)
        check(text, [t for t in w.s.timers.all if t["what"] != "tea"] == [t for t in old if t["what"] != "tea"] and [t.get("long") for t in w.s.timers.all if t["what"] == "tea"] == [600], (got, w.s.timers.all))
        w.close()
    for text, answer, changed in (("Make the timer ten minutes", "tea", "tea"), ("Change my timer to 10 minutes", "the second", "Timer"),
                                  ("Reset the timer for ten minutes", "neither", ""), ("Set the timer to 10 minutes", "both", "")):
        w = World(TEA, LONG)
        before = w.s.timers.all
        got = w(text)
        check(text, "?" in got and w.s.timers.all == before, got)
        got = w(answer)
        check(answer, len(w.s.timers.all) == 2 and [t["what"] for t in w.s.timers.all if t not in before and t.get("long") == 600] == ([changed] if changed else []) and all(t in w.s.timers.all for t in before if t["what"] != changed), (got, w.s.timers.all))
        w.close()
    for text, kind in (("Change the alarm to 8 am", "alarm"), ("Move my alarm to 8 am", "alarm"),
                       ("Make the reminder 8 am", "reminder"), ("Change the reminder to 8 am", "reminder")):
        w = World(TEA, SEVEN, dict(MOM, at="07:00"))
        before = w.s.timers.all
        got = w(text)
        check(text, [t for t in w.s.timers.all if t.get("kind") != kind] == [t for t in before if t.get("kind") != kind] and [t["clock"] for t in w.s.timers.all if t.get("kind") == kind] == ["08:00"], (got, w.s.timers.all))
        w.close()
    w = World(TEA, LONG)
    w("Cancel the timer")
    got = w("Actually make the tea timer 25 minutes")
    check("change rather than answer the cancel question", sorted((t["what"], t["long"]) for t in w.s.timers.all) == [("Timer", 1200), ("tea", 1500)], got)
    w.close()
    w = World(LONG)
    w.part.quick = lambda *a: None
    w.L.brain = Scripted([dict(do="timer", minutes=35)])
    goal = "Set a 20 minute timer and open the list"
    w.L.goal, w.L.goal_split = goal + " Actually make that timer 35 minutes", len(goal)
    got = w.s.timer(dict(do="timer", minutes=35), None)
    check("new words while the job runs", [t.get("long") for t in w.s.timers.all] == [2100], (got, w.s.timers.all))
    w.close()
    w = World(TEA)
    got = w("Set another timer for ten minutes")
    check("another is a second timer", sorted(t["long"] for t in w.s.timers.all) == [300, 600], got)
    w.close()
    for text in ("Change the pizza timer to ten minutes", "Don't make my timer 10 minutes", "Would a 10 minute timer work?", "Make the video 10 minutes"):
        w = World(TEA)
        before = w.s.timers.all
        got = w(text)
        check(text, w.s.timers.all == before, (got, w.s.timers.all))
        w.close()


def main():
    corrections()
    same_one()
    read_out()
    tongues()
    for how in ("typed", "call", "alone"):
        for rows, text, names in ASKED:
            w = World(*rows, how=how); before = w.left; got = w(text)
            check(f"{how}: {text!r} with two: one short question that names both", got.count("?") == 1 and all(n in got for n in names) and w.left == before and len(got) < 90 and not hasattr(w.L.brain, "asked"), (got, w.left)); w.close()
        for text, left in ANSWERS:
            w = World(TEA, LONG, how=how); w("cancel the timer"); got = w(text)
            check(f"{how}: the answer {text!r}", w.left == left and got and not hasattr(w.L.brain, "asked"), (got, w.left)); w.close()
        for rows, text in (([TEA], "cancel the timer"), ([LONG], "stop the timer"), ([SEVEN], "cancel the alarm"), ([MOM], "cancel the reminder"), ([TEA, SEVEN], "cancel the timer")):
            w = World(*rows, how=how); n = len(w.left); got = w(text)
            check(f"{how}: {text!r} with one: done at once", len(w.left) == n - 1 and "cancelled" in got and "?" not in got, (got, w.left)); w.close()
        for rows, text in (([], "cancel the timer"), ([], "stop the alarm"), ([TEA], "cancel the pasta timer"), ([TEA, LONG], "cancel the pasta timer"), ([SEVEN], "cancel the timer"), ([TEA, LONG], "cancel the timer and open notepad"), ([TEA], "cancel the timer and unmute the pc")):
            w = World(*rows, how=how); got = w(text)
            check(f"{how}: {text!r} with {[r[0] if isinstance(r, tuple) else r['at'] for r in rows]}: never silent, never about other work", got.strip() and "No matching" not in got and "unmute the pc" != got, (got, w.left)); w.close()
        w = World(TEA, how=how); got = w("cancel the timer and unmute the pc")
        check(f"{how}: the second half is done as well", w.left == [] and w.did == ["unmute"] and "cancelled" in got, (got, w.did, w.left)); w.close()
        w = World(TEA, LONG, how=how); got = w("cancel the timer and unmute the pc")
        check(f"{how}: with two he hears what waits, and the question last", "unmute" in got and got.endswith("20-minute one?") and w.left == ["Timer", "tea"], (got, w.did)); w.close()
        for names, text, answer, left, asked in ((("work mode", "stream mode"), "delete the routine", "the stream one", ["work mode"], True), (("work mode", "stream mode"), "delete my routine", "both", [], True), (("work mode",), "delete my routine", "", [], False)):
            w = World(how=how); w.part.change({n: dict(steps=["open the mail"]) for n in names}); got = w(text)
            check(f"{how}: {text!r} with {len(names)}", ("?" in got) == asked and all(n in got for n in names if asked), got)
            got = w(answer) if asked else got
            check(f"{how}: and then {answer!r}: gone after a yes on the card, no other", sorted(w.part.state["routines"]) == left and len(w.cards) == len(names) - len(left) and got, (got, sorted(w.part.state["routines"]), w.cards)); w.close()
        w = World(TEA, LONG, how=how); w("cancel the timer"); got = w("open notepad"); w.part.noted("open notepad", dict(status="done", steps=[]))
        check(f"{how}: something else is no answer", w.left == ["Timer", "tea"] and w("both") and w.left == ["Timer", "tea"], (got, w.left)); w.close()
        w = World(TEA, LONG, how=how); ring(w.s); got = w("cancel it")
        check(f"{how}: 'cancel it' while one rings: quiet, the others run on", not w.s.timers.ringing and w.left == ["Timer", "tea"], (got, w.left))
        got = w("cancel it"); check(f"{how}: and once more, right after: the others run on, and he hears something", w.left == ["Timer", "tea"] and got.strip(), (got, w.left)); w.close()
    print(f"{count[0]} of {count[1]} right")


if __name__ == "__main__":
    main()
    shutil.rmtree(A.HOME, ignore_errors=True)
    sys.exit(bool(bad))
