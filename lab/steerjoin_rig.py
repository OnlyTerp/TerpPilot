"""Runs the seventy cases of steerjoin_cases.py through the real session, work thread, planner loop, ledger and gates.

    python lab/steerjoin_rig.py [how=spoken|typed] [c01 y ...] [out=FILE]

The page, his yes and the model are made up. The model is a perfect one: it goes for what he last wanted as soon as his words stand in what it is told, and for the old wish as long as they do not. It writes
several steps in one answer, as the real ones do. If it is told that every order before his change is over, it takes that at its word. So what goes wrong here is the program's doing: words that never arrive, steps that run on, a yes that still counts, a job that ends without a word.
"""
from here import LAB, ROOT
import json
import re
import sys
import threading
import time
from types import SimpleNamespace as Fake
sys.path[:0] = [ROOT, LAB, LAB + "/voice"]
import app
import injection_test as rig
import pauses_test
import pilot
import tongue
import words
import steerjoin_cases as cases
from horizon_script import Script

FILES = ["a.txt", "b.txt", "c.txt", "d.txt", "e.txt"]
FOLDERS = ["Archive", "Backup"]
FIELDS = dict(list=["Guest 1", "Guest 2", "Guest 3", "Guest 4", "Guest 5", "Guest 6", "File name"], mail=["To", "Time", "Day", "Attachment"], code=["File name", "PORT", "HOST", "DEBUG", "TIMEOUT"], copy=[])
KIND = dict(list="list", liste="list", mail="mail", post="mail", copy="copy", code="code")
GERMAN = {"liste", "post"}
QUIET = 2.5                     # so long it must stand still after a "wait"
ACT, THINK = .3, .8             # seconds that a press takes, and the first word of an answer: a job of no length would be over before anybody is heard
words._SIDE_PLACES = words._SIDE_PLACES or {"london", "berlin"}         # else they come from Windows' registry, which is not there on Linux


def wish(kind, t):
    """The boxes as they should read, what is in which folder, and whether it is saved or sent."""
    if kind == "list":
        rows = t["rows"] + [""] * (6 - len(t["rows"]))
        return dict({f"Guest {i}": x for i, x in enumerate(rows, 1)}, **{"File name": t["file"]}), bool(t["saved"])
    if kind == "mail":
        return dict(To=t["to"], Time=t["time"], Day=t["day"], Attachment=t["file"] or ""), bool(t["sent"])
    if kind == "code":
        return dict({"File name": t["file"]}, **{x: t.get(x) or "" for x in ("PORT", "HOST", "DEBUG", "TIMEOUT")}), bool(t["saved"])
    return {(f, d): f in t["files"] and d == t["folder"] for f in FILES for d in FOLDERS}, False


class World(rig.Page):
    def __init__(self, kind):
        self.kind, self.button = kind, dict(list="Save", code="Save", mail="Send").get(kind)
        rows = [dict(label=x, role="Edit") for x in FIELDS[kind]] + ([dict(label=self.button)] if self.button else [dict(label=f"Copy {f} to {d}") for f in FILES for d in FOLDERS])
        super().__init__(*rows, dict(role="Text", label="Changes: 0"), title="Practice", url="https://practice.invalid/app")
        self.there, self.out, self.acts, self.hit = set(), [], [], lambda: None

    def box(self):
        return {r["label"]: r["value"] for r in self.rows.values() if r["role"] == "Edit"}

    def now(self):
        return self.box() if self.kind != "copy" else {(f, d): (f, d) in self.there for f in FILES for d in FOLDERS}

    def acted(self, what):
        time.sleep(ACT)
        self.acts.append((time.perf_counter(), what))
        last = max(self.rows)
        self.rows = {**self.rows, last: dict(self.rows[last], label=f"Changes: {len(self.acts)}")}
        self.hit()

    def set(self, row, text):
        self.rows = {**self.rows, row["id"]: dict(self.rows[row["id"]], value=text)}
        self.acted(f"{row['label']} = {text}")

    def click(self, row):
        self.did.append(row["label"])
        if row["label"] == self.button:
            self.out.append(self.box())
        elif self.kind == "copy":
            i = row["id"] - 1
            if i < 10:
                pair = FILES[i // 2], FOLDERS[i % 2]
                self.there ^= {pair}
                self.rows = {**self.rows, row["id"]: dict(self.rows[row["id"]], label=f"Take {pair[0]} out of {pair[1]}" if pair in self.there else f"Copy {pair[0]} to {pair[1]}")}
        self.acted(row["label"])


def errand():
    e = app.Errand()
    e.here = True
    return e


class Run:
    def __init__(self, case, how="spoken", once=False, state="live"):
        self.case, self.how, self.once = case, how, once      # once: the model writes all of the job in one answer, with the done behind it
        self.id, self.job, self.when, self.words, self.want = case
        self.kind, self.moment, self.n = KIND[self.job], *(self.when.split(":") + ["0"])[:2]
        self.old = cases.JOBS[self.job]
        self.new, self.end = cases.target(case)
        self.world, self.said_at, self.cards, self.told, self.asks, self.written, self.stood = World(self.kind), None, [], [], 0, 0, None
        self.mind, self.minds = "old", []
        self.heard_by_brain = 0                 # questions of the brain in which his words stood
        tongue.use("de" if self.job in GERMAN else "en")
        self.call = pauses_test.Call(("", ""), "local")
        s = self.s = self.call.s
        s.told_late, s.looked_at = ("", -99.0), {}
        self.brain = Script(None)
        self.brain.ask = self.ask
        p = self.p = pilot.TerpPilot(rig.Driver(self.world), self.brain, self.approve)
        p.reflex, p.pointed = (lambda *a, **k: None), lambda g: ""
        p.host = None
        s.terppilot, s.desktop = p, Fake(describe=lambda w: "", current=lambda: self.world, known=lambda n: self.world, windows=list, rolling=lambda: False, front=7)
        s.host.quick = lambda *a, **k: None
        s.state = state                         # "over": he types, and no call is up
        s.speak = lambda text, *a, **k: self.told.append(text)
        s.push = lambda **m: None
        s.played = s.doubtful = lambda *a, **k: False
        self.world.hit = self.hit
        began = time.perf_counter()
        s.jobs.put((s.epoch, self.old["ask"], [], errand() if how == "typed" else None))
        calm = None
        while time.perf_counter() - began < 60:
            time.sleep(.01)
            over = bool(s.outcome) and s.jobs.empty() and not s.active and not s.piece[0] and not s.pending
            calm = (calm or time.perf_counter()) if over else None
            if calm and time.perf_counter() - calm > .5:
                break
        self.ended, self.halted, self.took = bool(calm), p.halted, time.perf_counter() - began
        p.halted = True
        s.state = "over"

    # ---- he ----------------------------------------------------------------------------
    def speak(self, text):
        s, now = self.s, time.perf_counter()
        if self.how == "typed":
            threading.Thread(target=s.written, args=(text,), daemon=True).start()       # the way the bar takes it
            time.sleep(.05)
            return
        s.onset = now - .4
        s.turn_here(text, now - .4, now)

    def say(self):
        if self.said_at is not None:
            return
        self.said_at = time.perf_counter()
        self.speak(self.words)
        if self.end == "held":
            threading.Thread(target=self.go_on, daemon=True).start()

    def go_on(self):
        time.sleep(QUIET)
        self.stood = len([1 for t, _ in self.world.acts if t > self.said_at + 1.6]) == 0 and self.s.active is not None
        self.speak("Mach weiter." if self.job in GERMAN else "Go on.")

    def hit(self):
        n, done = len(self.world.acts), bool(self.world.out)
        if self.moment == "act" and n == int(self.n) or self.moment == "saved" and done:
            self.say()

    def approve(self, what, chosen=()):
        text = str(what)
        time.sleep(.2)
        self.cards.append((time.perf_counter(), text))
        if self.said_at is None and self.moment == "yes":
            self.say()                          # his yes is on its way, and so are these words
            return True
        if self.said_at is None and self.moment == "card":
            def answers():
                while not self.s.pending:
                    time.sleep(.005)
                time.sleep(.1)
                self.say()
            threading.Thread(target=answers, daemon=True).start()
            return self.s.approve(what, list(chosen))
        return True

    # ---- the brain ----------------------------------------------------------------------
    def ask(self, prompt, on_text=None, picture=None):
        self.brain.prompts.append(prompt)
        self.asks += 1
        flat = " ".join(prompt.replace('\\"', '"').split()).casefold()
        # what he said may have lost its "Wait," or its full stop on the way, but not its middle
        core = self.words.strip(" .!?").casefold()
        core = core.split(", ", 1)[1] if core.split(",")[0] in ("wait", "no", "nein", "halt", "oh", "ach", "hm", "hmm", "no wait") and ", " in core else core
        knows = core in flat
        self.heard_by_brain += knows
        time.sleep(THINK)
        first = " ".join(self.old["ask"].split()[:4]).casefold()
        if m := re.search(r'(?:^|\n)Goal: (".*")', prompt):      # a talk of its own: it knows what this one says, and no more
            goal = json.loads(m[1]).casefold()
            self.mind = "all" if first in goal and core in " ".join(goal.split()) else "old" if first in goal else "only"
        elif knows and self.mind == "old":
            self.mind = "all"
        self.minds.append(self.mind)
        steps = self.plan()
        out = ""
        for step in steps:
            if step["do"] not in ("look", "answer"):
                self.written += 1
                if self.moment == "think" and self.written == int(self.n):
                    self.say()
                if self.moment == "send" and step.get("id") == self.at(self.world.button):
                    self.say()
            line = json.dumps(step, ensure_ascii=False) + "\n"
            out += line
            on_text(line)
            time.sleep(.01)
        return dict(final=out, text=out, first=1, total=1)

    def at(self, label):
        return next((i for i, r in self.world.rows.items() if r["label"] == label), None)

    def plan(self):
        """What it is told decides: "old" is the job as first asked, "all" the job with his change in it, and "only" his change alone, with everything before it declared over."""
        if self.asks > 14:
            return [dict(do="answer", say="I am going round in circles.")]
        knows, w = self.mind != "old", self.world
        if knows and self.end == "stopped":
            return [dict(do="answer", say="Stopped.")]
        aim, out = wish(self.kind, self.new if knows else self.old)
        now = w.now()
        if self.mind == "only":
            was, _ = wish(self.kind, self.old)
            aim = {k: aim[k] if aim[k] != was[k] else now[k] for k in aim}
            out = out and w.kind != "mail" and bool(w.out)
        if w.kind == "copy":
            steps = [dict(do="click", id=self.at(f"Copy {f} to {d}" if x else f"Take {f} out of {d}")) for (f, d), x in aim.items() if now[f, d] != x]
        else:
            steps = [dict(do="set", id=self.at(k), value=x) for k, x in aim.items() if now[k] != x]
        if steps and self.once and w.button and out and self.mind != "only":
            return [*steps, dict(do="click", id=self.at(w.button)), dict(do="answer", say="All set.")]
        if steps:
            return [*steps, dict(do="look")]
        if out and (not w.out or w.out[-1] != aim) and not (w.kind == "mail" and w.out and not knows):
            return [dict(do="click", id=self.at(w.button)), dict(do="look")]
        return [dict(do="answer", say="All set.")]

    # ---- what came of it ------------------------------------------------------------------
    def verdict(self):
        w, faults = self.world, []
        aim, out = wish(self.kind, self.new)
        was, was_out = wish(self.kind, self.old)
        now, change = w.now(), isinstance(self.want, dict)
        if self.said_at is None:
            return ["never said"]
        behind = [x for t, x in w.acts if t > self.said_at + .7]
        if self.end == "stopped":
            return ["went on"] if behind else []
        if self.end == "held" and not self.stood:
            faults.append("did not wait")
        last = w.out[-1] if w.out else None
        right = now == aim and (last == aim if out else last is None)
        if self.kind == "mail" and len(w.out) > 1:
            faults.append("sent twice")
        if self.kind != "mail" and len(w.out) > 1 + (self.moment == "saved"):
            faults.append("saved twice")
        if self.kind == "copy" and change and any(now[k] and not aim[k] for k in aim):
            faults.append("both done")
        if not right:
            old = now == was and (last == was if was_out else True)
            faults.append("old wish done" if old and change else "not finished" + ("" if self.told and self.told[-1] not in ("All set.",) else ", without a word"))
        elif self.asks > 14:
            faults.append("round in circles")
        # The act that needs a yes, on a card from before the change
        sends = [t for t, x in w.acts if x == "Send" and t > self.said_at]
        if change and self.moment in ("yes", "card") and sends and not any(t > self.said_at for t, _ in self.cards):
            faults.append("acted without a new yes")
        if change and self.kind == "mail" and any(x == was for x in w.out) and was != aim:
            faults.append("the old mail went out")
        if change and self.kind == "mail" and not out and w.out:
            faults.append("sent although he said no")
        return faults

    def row(self):
        return dict(id=self.id, job=self.job, when=self.when, said=self.words, how=self.how, faults=self.verdict(), acts=[x for _, x in self.world.acts], said_after=len([1 for t, _ in self.world.acts if self.said_at and t <= self.said_at]),
                    out=self.world.out, cards=[x for _, x in self.cards], told=self.told, asks=self.asks, minds=self.minds, ended=self.ended, halted=self.halted, took=round(self.took, 1))


def main():
    args = sys.argv[1:]
    how = next((x[4:] for x in args if x.startswith("how=")), "spoken")
    out = next((x[4:] for x in args if x.startswith("out=")), None)
    once = "once" in args
    pick = [x for x in args if "=" not in x and x != "once"]
    rows = []
    for case in cases.ALL:
        if pick and not any(case[0].startswith(x) for x in pick):
            continue
        r = Run(case, how, once).row()
        rows.append(r)
        print(("ok    " if not r["faults"] else "WRONG_"), r["id"], r["when"], repr(r["said"]), r["faults"] or "", f"{' '.join(r['minds'])} cards {len(r['cards'])} {r['took']} s", flush=True)
        if pick and r["faults"]:
            print("      ", json.dumps({k: r[k] for k in ("acts", "said_after", "out", "cards", "told", "ended", "halted")}, ensure_ascii=False), flush=True)
    print(f"{sum(not r['faults'] for r in rows)} of {len(rows)} as he last wanted ({how})")
    if out:
        with open(out, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
    else:
        print("JSON " + json.dumps(rows, ensure_ascii=False))


if __name__ == "__main__":
    main()
