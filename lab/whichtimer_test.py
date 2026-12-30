"""Which one? "Cancel the timer" with two of them running gets one short question that names both, and his answer ends that one. Nothing he says about them ends without a word.

Typed and spoken through the real session, the real parts and the real timers. No window, no sound, no account; where a model would be asked, the line says so.
    python lab/whichtimer_test.py [show]
"""
from here import LAB, ROOT
import sys, time
sys.path[:0] = [ROOT, LAB]; sys.stdout.reconfigure(encoding="utf-8")
if sys.platform != "win32":
    import native
    native.k.GetUserDefaultUILanguage = lambda: 0x409
from types import SimpleNamespace as Fake
import alarms_test as A
import habits, host, injection_test as I, pc, reflex, undo, words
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
        L.services = dict(pc=lambda step, _: self.did.append(step["act"]))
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


def main():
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
    sys.exit(bool(bad))
